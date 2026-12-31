import csv
import hashlib
import io
import re
from collections import Counter
from datetime import datetime
from pathlib import Path, PurePosixPath

from ingest import HANDOVER, ROOT, ingest
from profiling import decode_text, detect_encoding


LEDGER_FILENAME = "ledger_extract_FY2025-26.csv"
REGISTER_PATH = ROOT / "data" / "clean" / "register" / "normalized_register.csv"
SOURCE_COLUMNS = [
    "TXN_ID",
    "POSTING_DATE",
    "AGR_REF",
    "PARTY",
    "NARRATION",
    "AMOUNT",
    "CURRENCY",
    "DR_CR",
    "BENEFICIARY_ACCOUNT",
    "BANK_CODE",
    "PAYMENT_REF",
    "ENTERED_BY",
]
SENSITIVE_COLUMNS = {
    "BENEFICIARY_ACCOUNT": "beneficiary_account",
    "BANK_CODE": "bank_code",
    "PAYMENT_REF": "payment_reference",
    "ENTERED_BY": "personnel",
}
MISSING_MARKERS = {"", "na", "n/a", "null", "none", "not captured"}
DATE_FORMATS = {
    "iso": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "slash": re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$"),
}
TEXTUAL_MONTH_PATTERN = re.compile(
    r"^\d{1,2}[- ](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
    r"[a-z]*[- ,]+\d{4}$",
    re.IGNORECASE
)
AGREEMENT_REFERENCE_PATTERN = re.compile(
    r"^\s*AGR[- ]?(\d{4})\s*$",
    re.IGNORECASE
)


def extract_ledger_file(archive_path=HANDOVER):
    candidates = [
        file
        for file in ingest(archive_path)
        if (
            file["filename"].casefold() == LEDGER_FILENAME.casefold()
            and "finance" in {
                part.casefold()
                for part in PurePosixPath(file["source_path"]).parts[:-1]
            }
        )
    ]
    if len(candidates) != 1:
        raise ValueError(
            f"Expected exactly one finance ledger, found {len(candidates)}"
        )
    return candidates[0]


def load_register_id_counts(register_path=REGISTER_PATH):
    register_path = Path(register_path)
    if not register_path.is_file():
        raise FileNotFoundError(
            f"Normalized register reference is missing: {register_path}"
        )
    with register_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        reader = csv.DictReader(file)
        if "AGR_ID" not in (reader.fieldnames or []):
            raise ValueError("Normalized register does not contain AGR_ID")
        return Counter(
            (row.get("AGR_ID") or "").strip().upper()
            for row in reader
            if (row.get("AGR_ID") or "").strip()
        )


def decode_ledger_file(ledger_file):
    encoding, method = detect_encoding(ledger_file["raw_bytes"])
    text, status = decode_text(ledger_file["raw_bytes"], encoding)
    return {
        "encoding": encoding,
        "encoding_method": method,
        "decode_status": status,
        "text": text,
    }


def detect_ledger_delimiter(text):
    for delimiter in (",", ";", "\t", "|"):
        try:
            first_row = next(csv.reader(
                io.StringIO(text, newline=""),
                delimiter=delimiter,
                strict=True
            ))
        except (csv.Error, StopIteration):
            continue
        if [value.strip() for value in first_row] == SOURCE_COLUMNS:
            return delimiter
    raise ValueError("Ledger header does not match the expected source schema")


def parse_ledger_csv(text, delimiter=","):
    reader = csv.DictReader(
        io.StringIO(text, newline=""),
        delimiter=delimiter,
        strict=True
    )
    if reader.fieldnames is None:
        raise ValueError("Ledger CSV is empty")
    fieldnames = [name.strip() for name in reader.fieldnames]
    if fieldnames != SOURCE_COLUMNS:
        raise ValueError("Ledger header/schema mismatch")

    records = []
    malformed_rows = []
    try:
        for row in reader:
            row_number = reader.line_num
            if None in row or any(value is None for value in row.values()):
                malformed_rows.append(row_number)
                continue
            record = {column: row[column] for column in SOURCE_COLUMNS}
            record["_source_row_number"] = row_number
            records.append(record)
    except csv.Error:
        malformed_rows.append(reader.line_num)
    return {
        "records": records,
        "malformed_rows": malformed_rows,
        "header": fieldnames,
    }


def is_missing(value):
    return value is None or value.strip().casefold() in MISSING_MARKERS


def profile_missing_values(records):
    return {
        column: sum(is_missing(record[column]) for record in records)
        for column in SOURCE_COLUMNS
    }


def detect_exact_duplicate_records(records):
    counts = Counter(
        tuple(record[column] for column in SOURCE_COLUMNS)
        for record in records
    )
    return sum(count - 1 for count in counts.values() if count > 1)


def profile_date_format(value):
    if is_missing(value):
        return "missing"
    text = value.strip()
    if DATE_FORMATS["iso"].fullmatch(text):
        return "iso"
    if DATE_FORMATS["slash"].fullmatch(text):
        return "slash"
    if TEXTUAL_MONTH_PATTERN.fullmatch(text):
        return "textual_month"
    return "other"


def profile_amount_format(value):
    if is_missing(value):
        return "missing"
    text = value.strip()
    parenthesized = text.startswith("(") and text.endswith(")")
    if parenthesized:
        text = text[1:-1].strip()
    if re.search(r"\b(?:lakhs?|l)\b", text, re.IGNORECASE):
        return "parenthesized" if parenthesized else "lakh"
    text = re.sub(r"^(?:Rs\.?|INR|₹)\s*", "", text, flags=re.IGNORECASE)
    if "," in text:
        return "parenthesized" if parenthesized else "comma_grouped"
    if re.fullmatch(r"[+-]?\d+\.\d+", text):
        return "parenthesized" if parenthesized else "plain_decimal"
    if re.fullmatch(r"[+-]?\d+", text):
        return "parenthesized" if parenthesized else "integer"
    return "invalid"


def profile_agreement_reference(value, register_id_counts=None):
    if is_missing(value):
        return "missing_reference"
    match = AGREEMENT_REFERENCE_PATTERN.fullmatch(value)
    if match is None:
        return "invalid_format"
    if register_id_counts is None:
        return "format_supported"
    agreement_id = f"AGR-{match.group(1)}"
    count = register_id_counts.get(agreement_id, 0)
    if count == 0:
        return "unknown_reference"
    if count > 1:
        return "duplicate_register_id_ambiguity"
    return "unique_register_match"


def normalize_posting_date_for_profile(value):
    if is_missing(value):
        return None, "missing"
    text = value.strip()
    formats = (
        ("%Y-%m-%d", "iso"),
        ("%d/%m/%Y", "slash_day_first"),
        ("%d-%b-%Y", "textual_month"),
        ("%d %b %Y", "textual_month"),
        ("%d %B %Y", "textual_month"),
        ("%b %d, %Y", "textual_month"),
        ("%B %d, %Y", "textual_month"),
    )
    for date_format, status in formats:
        try:
            return datetime.strptime(text, date_format).date().isoformat(), status
        except ValueError:
            continue
    return None, "invalid"


def _date_within_financial_year(value):
    parsed, _ = normalize_posting_date_for_profile(value)
    return parsed is not None and "2025-04-01" <= parsed <= "2026-03-31"


def profile_ledger_records(records, register_id_counts=None):
    transaction_ids = [
        record["TXN_ID"].strip()
        for record in records
        if not is_missing(record["TXN_ID"])
    ]
    transaction_counts = Counter(transaction_ids)
    reference_statuses = Counter(
        profile_agreement_reference(record["AGR_REF"], register_id_counts)
        for record in records
    )
    return {
        "record_count": len(records),
        "missing_values": profile_missing_values(records),
        "exact_duplicate_count": detect_exact_duplicate_records(records),
        "duplicate_transaction_ids": sum(
            count - 1 for count in transaction_counts.values() if count > 1
        ),
        "date_formats": dict(Counter(
            profile_date_format(record["POSTING_DATE"])
            for record in records
        )),
        "fy_2025_26_valid_count": sum(
            _date_within_financial_year(record["POSTING_DATE"])
            for record in records
        ),
        "amount_formats": dict(Counter(
            profile_amount_format(record["AMOUNT"])
            for record in records
        )),
        "currency_counts": dict(Counter(
            record["CURRENCY"].strip().upper()
            for record in records
            if not is_missing(record["CURRENCY"])
        )),
        "direction_counts": dict(Counter(
            record["DR_CR"].strip().upper()
            for record in records
            if not is_missing(record["DR_CR"])
        )),
        "agreement_reference_statuses": dict(reference_statuses),
        "sensitive_column_nonempty_counts": {
            column: sum(
                not is_missing(record[column]) for record in records
            )
            for column in SENSITIVE_COLUMNS
        },
    }


def profile_ledger_source(
    ledger_file=None,
    register_id_counts=None,
    archive_path=HANDOVER
):
    ledger_file = ledger_file or extract_ledger_file(archive_path)
    decoded = decode_ledger_file(ledger_file)
    if decoded["decode_status"] != "success":
        raise ValueError("Ledger source failed strict decoding")
    delimiter = detect_ledger_delimiter(decoded["text"])
    parsed = parse_ledger_csv(decoded["text"], delimiter)
    profile = profile_ledger_records(parsed["records"], register_id_counts)
    return {
        "filename": ledger_file["filename"],
        "source_path": ledger_file["source_path"],
        "sha256": hashlib.sha256(ledger_file["raw_bytes"]).hexdigest(),
        "encoding": decoded["encoding"],
        "encoding_method": decoded["encoding_method"],
        "decode_status": decoded["decode_status"],
        "delimiter": delimiter,
        "header": parsed["header"],
        "records": parsed["records"],
        "malformed_rows": parsed["malformed_rows"],
        "profile": profile,
    }


def print_profile_summary(source_profile):
    profile = source_profile["profile"]
    print("Ledger profiling summary")
    print(f"record_count: {profile['record_count']}")
    print(f"column_count: {len(source_profile['header'])}")
    print(f"encoding: {source_profile['encoding']}")
    print(f"delimiter: {repr(source_profile['delimiter'])}")
    print(f"malformed_row_count: {len(source_profile['malformed_rows'])}")
    for key in (
        "missing_values",
        "exact_duplicate_count",
        "duplicate_transaction_ids",
        "date_formats",
        "fy_2025_26_valid_count",
        "amount_formats",
        "currency_counts",
        "direction_counts",
        "agreement_reference_statuses",
        "sensitive_column_nonempty_counts",
    ):
        print(f"{key}: {profile[key]}")


def main():
    register_id_counts = load_register_id_counts()
    source_profile = profile_ledger_source(
        register_id_counts=register_id_counts
    )
    print_profile_summary(source_profile)


if __name__ == "__main__":
    main()
