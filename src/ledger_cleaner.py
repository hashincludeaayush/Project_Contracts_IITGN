import csv
import json
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ledger_profiling import (
    HANDOVER,
    REGISTER_PATH,
    ROOT,
    SOURCE_COLUMNS,
    is_missing,
    load_register_id_counts,
    profile_ledger_source,
)


OUTPUT_PATH = ROOT / "data" / "clean" / "finance" / "normalized_ledger.csv"
DERIVED_COLUMNS = [
    "SOURCE_PATH",
    "SOURCE_SHA256",
    "SOURCE_ROW_NUMBER",
    "POSTING_DATE_NORMALIZED",
    "POSTING_DATE_STATUS",
    "FY_VALIDATION_STATUS",
    "AGR_REF_NORMALIZED",
    "REFERENCE_STATUS",
    "PARTY_NORMALIZED",
    "NARRATION_NORMALIZED",
    "AMOUNT_NORMALIZED",
    "AMOUNT_STATUS",
    "CURRENCY_NORMALIZED",
    "DR_CR_NORMALIZED",
    "NET_DEBIT_AMOUNT",
    "SENSITIVE_DATA_TYPES",
    "VALIDATION_STATUS",
]
OUTPUT_COLUMNS = SOURCE_COLUMNS + DERIVED_COLUMNS
AMOUNT_NUMBER_PATTERN = re.compile(
    r"[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})|\d+)"
    r"(?:\.\d+)?"
)
AMOUNT_PREFIX_PATTERN = re.compile(r"^(?:Rs\.?|INR|₹)\s*", re.IGNORECASE)
LAKH_SUFFIX_PATTERN = re.compile(r"\s*(?:lakhs?|l)\s*$", re.IGNORECASE)
AGREEMENT_REFERENCE_PATTERN = re.compile(
    r"^\s*AGR[- ]?(\d{4})\s*$",
    re.IGNORECASE
)
IFSC_PATTERN = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.IGNORECASE)
ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d{9,18}(?!\d)")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?91[- ]?)?[6-9]\d{9}(?!\d)")
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PAYMENT_REFERENCE_PATTERN = re.compile(
    r"\b(?:UTR|NEFT|RTGS|IMPS|PAYMENT\s*REF(?:ERENCE)?)\b",
    re.IGNORECASE
)


def _decimal_text(value):
    normalized = value.normalize()
    if normalized == 0:
        return "0"
    return format(normalized, "f")


def normalize_posting_date(value):
    if is_missing(value):
        return "", "missing_date"
    text = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        formats = (("%Y-%m-%d", "normalized_iso"),)
    elif re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", text):
        try:
            day, month, _ = [int(part) for part in text.split("/")]
        except ValueError:
            return "", "invalid_date"
        assumption = (
            "normalized_day_first_ambiguous"
            if day <= 12 and month <= 12
            else "normalized_day_first_unambiguous"
        )
        formats = (("%d/%m/%Y", assumption),)
    else:
        formats = (
            ("%d-%b-%Y", "normalized_textual_month"),
            ("%d %b %Y", "normalized_textual_month"),
            ("%d %B %Y", "normalized_textual_month"),
            ("%b %d, %Y", "normalized_textual_month"),
            ("%B %d, %Y", "normalized_textual_month"),
        )
    for date_format, status in formats:
        try:
            parsed = datetime.strptime(text, date_format).date()
            return parsed.isoformat(), status
        except ValueError:
            continue
    return "", "invalid_date"


def financial_year_status(normalized_date):
    if not normalized_date:
        return "not_validated"
    if "2025-04-01" <= normalized_date <= "2026-03-31":
        return "within_fy_2025_26"
    return "outside_fy_2025_26"


def normalize_agreement_reference(value, register_id_counts):
    if is_missing(value):
        return "", "missing_reference"
    match = AGREEMENT_REFERENCE_PATTERN.fullmatch(value)
    if match is None:
        return "", "invalid_format"
    agreement_id = f"AGR-{match.group(1)}"
    count = register_id_counts.get(agreement_id, 0)
    if count == 0:
        return agreement_id, "unknown_reference"
    if count > 1:
        return agreement_id, "duplicate_register_id_ambiguity"
    return agreement_id, "unique_register_match"


def _amount_number(value):
    if not AMOUNT_NUMBER_PATTERN.fullmatch(value):
        raise InvalidOperation
    return Decimal(value.replace(",", ""))


def normalize_amount(value, direction):
    if is_missing(value):
        return "", "missing_amount", None

    text = value.strip()
    parenthesized = text.startswith("(") and text.endswith(")")
    if text.startswith("(") != text.endswith(")"):
        return "", "invalid_format", None
    if parenthesized:
        text = text[1:-1].strip()

    text = AMOUNT_PREFIX_PATTERN.sub("", text, count=1).strip()
    explicit_lakhs = bool(LAKH_SUFFIX_PATTERN.search(text))
    if explicit_lakhs:
        text = LAKH_SUFFIX_PATTERN.sub("", text).strip()
    if any(character.isspace() for character in text):
        return "", "invalid_format", None

    try:
        parsed = _amount_number(text)
    except (InvalidOperation, ValueError):
        return "", "invalid_format", None

    sign_is_explicit = parenthesized or text.startswith(("-", "+"))
    explicit_sign = -1 if parenthesized or text.startswith("-") else 1
    direction = direction.strip().upper()
    expected_sign = {"DR": 1, "DEBIT": 1, "CR": -1, "CREDIT": -1}.get(direction)
    conflict = (
        sign_is_explicit
        and expected_sign is not None
        and explicit_sign != expected_sign
    )

    magnitude = abs(parsed)
    if explicit_lakhs:
        magnitude *= Decimal("100000")

    base_status = "explicit_lakhs" if explicit_lakhs else (
        "parenthesized" if parenthesized else "normalized"
    )
    statuses = [base_status]
    if parenthesized and explicit_lakhs:
        statuses.append("parenthesized")
    if conflict:
        statuses.append("direction_conflict")
    return _decimal_text(magnitude), ";".join(statuses), magnitude


def normalize_direction(value):
    direction = " ".join((value or "").split()).upper()
    return {
        "DR": "DR",
        "DEBIT": "DR",
        "CR": "CR",
        "CREDIT": "CR",
    }.get(direction, direction)


def normalize_narration_whitespace(value):
    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    lines = [
        re.sub(r"[ \t\f\v]+", " ", line).strip()
        for line in normalized.split("\n")
    ]
    return "\n".join(lines).strip()


def _narration_sensitive_types(value):
    if not value:
        return []
    categories = []
    if ACCOUNT_PATTERN.search(value):
        categories.append("narration_account_number")
    if IFSC_PATTERN.search(value):
        categories.append("narration_bank_code")
    if PAYMENT_REFERENCE_PATTERN.search(value):
        categories.append("narration_payment_reference")
    if EMAIL_PATTERN.search(value) or PHONE_PATTERN.search(value):
        categories.append("narration_contact_information")
    return categories


def sensitive_data_types(record):
    types = [
        category
        for column, category in (
            ("BENEFICIARY_ACCOUNT", "beneficiary_account"),
            ("BANK_CODE", "bank_code"),
            ("PAYMENT_REF", "payment_reference"),
            ("ENTERED_BY", "personnel"),
        )
        if not is_missing(record[column])
    ]
    types.extend(_narration_sensitive_types(record["NARRATION"]))
    return sorted(set(types))


def _validation_status(
    record,
    date_status,
    fy_status,
    reference_status,
    amount_status,
    direction,
    currency,
):
    review_reasons = []
    if date_status in {"missing_date", "invalid_date"}:
        review_reasons.append(date_status)
    if fy_status == "outside_fy_2025_26":
        review_reasons.append(fy_status)
    if reference_status != "unique_register_match":
        review_reasons.append(reference_status)
    if "invalid_format" in amount_status or "missing_amount" in amount_status:
        review_reasons.append(amount_status)
    if "direction_conflict" in amount_status:
        review_reasons.append("direction_conflict")
    if direction not in {"DR", "CR"}:
        review_reasons.append("invalid_direction")
    if currency not in {"INR", "USD"}:
        review_reasons.append("unsupported_currency")
    if is_missing(record["PARTY"]):
        review_reasons.append("missing_party")
    return "valid" if not review_reasons else "review_required"


def normalize_ledger_record(
    record,
    source_path,
    source_sha256,
    register_id_counts
):
    normalized_date, date_status = normalize_posting_date(record["POSTING_DATE"])
    fy_status = financial_year_status(normalized_date)
    agreement_id, reference_status = normalize_agreement_reference(
        record["AGR_REF"],
        register_id_counts
    )
    direction = normalize_direction(record["DR_CR"])
    amount, amount_status, magnitude = normalize_amount(
        record["AMOUNT"],
        direction
    )
    currency = " ".join(record["CURRENCY"].split()).upper()
    if magnitude is None or direction not in {"DR", "CR"}:
        net_amount = ""
    else:
        signed_amount = magnitude if direction == "DR" else -magnitude
        net_amount = _decimal_text(signed_amount)

    normalized = {column: record[column] for column in SOURCE_COLUMNS}
    normalized.update({
        "SOURCE_PATH": source_path,
        "SOURCE_SHA256": source_sha256,
        "SOURCE_ROW_NUMBER": str(record["_source_row_number"]),
        "POSTING_DATE_NORMALIZED": normalized_date,
        "POSTING_DATE_STATUS": date_status,
        "FY_VALIDATION_STATUS": fy_status,
        "AGR_REF_NORMALIZED": agreement_id,
        "REFERENCE_STATUS": reference_status,
        "PARTY_NORMALIZED": " ".join(record["PARTY"].split()),
        "NARRATION_NORMALIZED": normalize_narration_whitespace(
            record["NARRATION"]
        ),
        "AMOUNT_NORMALIZED": amount,
        "AMOUNT_STATUS": amount_status,
        "CURRENCY_NORMALIZED": currency,
        "DR_CR_NORMALIZED": direction,
        "NET_DEBIT_AMOUNT": net_amount,
        "SENSITIVE_DATA_TYPES": json.dumps(
            sensitive_data_types(record),
            ensure_ascii=False,
            separators=(",", ":")
        ),
    })
    normalized["VALIDATION_STATUS"] = _validation_status(
        record,
        date_status,
        fy_status,
        reference_status,
        amount_status,
        direction,
        currency,
    )
    return normalized


def normalize_ledger_records(records, source_path, source_sha256, register_id_counts):
    return [
        normalize_ledger_record(
            record,
            source_path,
            source_sha256,
            register_id_counts
        )
        for record in records
    ]


def validate_normalized_records(
    source_records,
    normalized_records,
    source_path,
    source_sha256,
    register_id_counts
):
    if len(source_records) != len(normalized_records):
        raise ValueError("Normalized output changed the source transaction count")
    transaction_ids = [record["TXN_ID"] for record in source_records]
    if len(transaction_ids) != len(set(transaction_ids)):
        raise ValueError("Source transaction IDs are not unique")

    expected_rows = normalize_ledger_records(
        source_records,
        source_path,
        source_sha256,
        register_id_counts
    )
    for index, (source, actual, expected) in enumerate(
        zip(source_records, normalized_records, expected_rows),
        start=1
    ):
        for column in SOURCE_COLUMNS:
            if actual.get(column) != source[column]:
                raise ValueError(
                    f"Original field changed at output row {index}: {column}"
                )
        for column in DERIVED_COLUMNS:
            if actual.get(column) != expected[column]:
                raise ValueError(
                    f"Derived field failed recomputation at row {index}: {column}"
                )
    return True


def export_normalized_csv(records, output_path=OUTPUT_PATH):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=OUTPUT_COLUMNS,
            extrasaction="raise",
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\r\n",
        )
        writer.writeheader()
        writer.writerows(records)
    return output_path


def run_pipeline(
    register_path=REGISTER_PATH,
    output_path=OUTPUT_PATH,
    archive_path=HANDOVER,
):
    register_id_counts = load_register_id_counts(register_path)
    source = profile_ledger_source(
        register_id_counts=register_id_counts,
        archive_path=archive_path
    )
    if source["malformed_rows"]:
        raise ValueError(
            f"Ledger contains {len(source['malformed_rows'])} malformed rows"
        )
    if source["header"] != SOURCE_COLUMNS:
        raise ValueError("Ledger source schema is not the expected 12 columns")
    normalized_records = normalize_ledger_records(
        source["records"],
        source["source_path"],
        source["sha256"],
        register_id_counts
    )
    validate_normalized_records(
        source["records"],
        normalized_records,
        source["source_path"],
        source["sha256"],
        register_id_counts
    )
    output = export_normalized_csv(normalized_records, output_path)
    return source, normalized_records, output


def main():
    source, normalized, output = run_pipeline()
    print("Ledger normalization summary")
    print(f"original_records: {len(source['records'])}")
    print(f"normalized_records: {len(normalized)}")
    print(f"output: {output}")
    for field in (
        "POSTING_DATE_STATUS",
        "FY_VALIDATION_STATUS",
        "AMOUNT_STATUS",
        "CURRENCY_NORMALIZED",
        "DR_CR_NORMALIZED",
        "REFERENCE_STATUS",
        "VALIDATION_STATUS",
    ):
        print(f"{field.lower()}_counts: {dict(Counter(row[field] for row in normalized))}")
    sensitive_counts = Counter()
    for row in normalized:
        sensitive_counts.update(json.loads(row["SENSITIVE_DATA_TYPES"]))
    print(f"sensitive_data_category_counts: {dict(sensitive_counts)}")


if __name__ == "__main__":
    main()
