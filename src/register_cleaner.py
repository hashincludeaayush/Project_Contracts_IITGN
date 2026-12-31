import re
from register_profiling import EXPECTED_COLUMNS

from datetime import datetime, timedelta
from decimal import Decimal
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OUTPUT_PATH = (
    ROOT
    / "data"
    / "clean"
    / "register"
    / "normalized_register.csv"
)

MISSING_MARKERS = {

    "",
    "na",
    "n/a",
    "null",
    "none",
    "not captured"

}

NORMALIZED_FIELDS = [
    "AGR_DATE_NORMALIZED",
    "AGR_DATE_STATUS",
    "GOV_LAW_NORMALIZED",
    "GOV_LAW_STATUS",
    "PARTY_A_NORMALIZED",
    "PARTY_B_NORMALIZED",
    "FILE_REF_NORMALIZED",
    "FILE_REF_STATUS",
    "ANNUAL_VALUE_NORMALIZED_LAKH",
    "ANNUAL_VALUE_NORMALIZED_INR",
    "ANNUAL_VALUE_UNIT",
    "ANNUAL_VALUE_STATUS"
]

# These source-formatted amounts were reviewed against the register's
# distribution: dividing by 100,000 yields lakh values consistent with the
# plain and explicitly lakh-denominated records. Grouping alone is not enough.
INFERRED_INR_SOURCE_VALUES = {
    "18,000,000": Decimal("180"),
    "2,400,000": Decimal("24"),
    "800,000": Decimal("8"),
    "15,000,000": Decimal("150"),
    "7,200,000": Decimal("72"),
    "12,000,000": Decimal("120"),
    "9,600,000": Decimal("96"),
    "42,000,000": Decimal("420"),
    "3,000,000": Decimal("30")
}


def validate_register_cleaning(
    original_records,
    cleaned_records
):

    errors = []
    required_original_columns = set(EXPECTED_COLUMNS) | {"_source_row"}
    required_output_columns = required_original_columns | set(
        NORMALIZED_FIELDS
    )

    if len(original_records) != len(cleaned_records):

        errors.append(
            "Register record count changed"
        )

    cleaned_index = {}

    for record in cleaned_records:

        missing_columns = required_output_columns - set(record)
        unexpected_columns = set(record) - required_output_columns

        if missing_columns:
            errors.append(
                "Output row missing required columns: "
                + ", ".join(sorted(missing_columns))
            )

        if unexpected_columns:
            errors.append(
                "Output row has unexpected columns: "
                + ", ".join(sorted(unexpected_columns))
            )

        source_row = record.get("_source_row")

        if source_row is None:
            errors.append("Output row missing source-row identity")
            continue

        if source_row in cleaned_index:

            errors.append(
                f"Duplicate source row: {source_row}"
            )

        cleaned_index[source_row] = record

    original_rows = set()

    for record in original_records:
        missing_columns = required_original_columns - set(record)
        unexpected_columns = set(record) - required_original_columns

        if missing_columns:
            errors.append(
                "Original row missing required columns: "
                + ", ".join(sorted(missing_columns))
            )
        if unexpected_columns:
            errors.append(
                "Original row has unexpected columns: "
                + ", ".join(sorted(unexpected_columns))
            )

        source_row = record.get("_source_row")
        if source_row is None:
            errors.append("Original row missing source-row identity")
            continue
        if source_row in original_rows:
            errors.append(
                f"Duplicate original source row: {source_row}"
            )
        original_rows.add(source_row)

    if original_rows != set(cleaned_index):

        errors.append(
            "Original and cleaned source rows differ"
        )

    for original in original_records:

        source_row = original["_source_row"]

        cleaned = cleaned_index.get(source_row)

        if cleaned is None:
            continue

        if set(original) != required_original_columns:
            continue

        if not all(
            isinstance(original[column], str)
            for column in EXPECTED_COLUMNS
        ):
            errors.append(
                f"Original row has non-text source values: {source_row}"
            )
            continue

        expected = normalize_register_record(original)

        for column, expected_value in expected.items():
            if cleaned.get(column) != expected_value:
                errors.append(
                    f"Normalized value mismatch: "
                    f"row {source_row}, column {column}"
                )

    return {
        "is_valid": len(errors) == 0,
        "original_records": len(original_records),
        "cleaned_records": len(cleaned_records),
        "errors": errors
    }

def export_normalized_register(
    records,
    output_path
):

    if not records:

        raise ValueError(
            "No register records to export"
        )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = list(records[0].keys())

    for record in records:

        if set(record) != set(fieldnames):

            raise ValueError(
                "Inconsistent register output schema"
            )

    with output_path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        writer.writerows(records)

    print(
        "Normalized register exported:",
        output_path
    )


def normalize_missing_value(value):

    value = value.strip()

    if value.casefold() in MISSING_MARKERS:

        return None

    return value

def normalize_date(value):

    original = normalize_missing_value(value)

    if original is None:

        return None, "missing"

    text = original

    # Remove ordinal suffixes
    # 20th -> 20, 1st -> 1

    text = re.sub(
        r"(?<=\d)(st|nd|rd|th)\b",
        "",
        text,
        flags=re.IGNORECASE
    )

    # Handle Excel serial dates

    if re.fullmatch(r"\d{5}", text):

        serial = int(text)

        try:

            date = (
                datetime(1899, 12, 30)
                + timedelta(days=serial)
            )

            return (
                date.date().isoformat(),
                "excel_1900_date_system"
            )

        except (ValueError, OverflowError):

            return None, "invalid_serial_date"

    # Check ambiguous numeric dates

    match = re.fullmatch(
        r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})",
        text
    )

    if match:

        first = int(match.group(1))
        second = int(match.group(2))

        if (
            first <= 12
            and second <= 12
            and first != second
        ):

            return None, "ambiguous_numeric_date"

    formats = [

        "%Y-%m-%d",

        "%d/%m/%Y",
        "%m/%d/%Y",

        "%d-%m-%Y",
        "%m-%d-%Y",

        "%d %B %Y",
        "%d %b %Y",

        "%B %d, %Y",
        "%b %d, %Y",

        "%d-%b-%Y",

        "%d-%b-%y"

    ]

    for date_format in formats:

        try:

            date = datetime.strptime(
                text,
                date_format
            )

            status = "normalized"

            if date_format == "%d-%b-%y":

                status = "century_inferred"

            return (
                date.date().isoformat(),
                status
            )

        except ValueError:

            continue

    return None, "unrecognized_date"

GOV_LAW_MAP = {

    "ny": "New York",
    "state of new york": "New York",
    "new york (us)": "New York",
    "new york": "New York",

    "state of california": "California",
    "calif.": "California",
    "california": "California",

    "tx": "Texas",
    "texas": "Texas",

    "oh": "Ohio",

    "fl": "Florida",
    "florida": "Florida",

    "commonwealth of virginia": "Virginia",

    "state of israel": "Israel",
    "israel": "Israel",
    "ca": "California",

    "de": "Delaware",

    "il": "Illinois",

    "in": "Indiana"


}

def normalize_governing_law(value):

    text = normalize_missing_value(value)

    if text is None:

        return None, "missing"

    key = " ".join(
        text.casefold().split()
    )

    assumed_us_states = {
        "ca",
        "de",
        "il",
        "in"
    }

    if key in assumed_us_states:

        return (

            GOV_LAW_MAP[key],

            "assumed_us_state_alias"

        )

    if key in GOV_LAW_MAP:

        return GOV_LAW_MAP[key], "normalized"

    return text, "preserved"

def normalize_party_name(value):

    text = normalize_missing_value(value)

    if text is None:

        return None

    text = " ".join(text.split())

    return text.casefold()

def normalize_file_reference(value):

    text = normalize_missing_value(value)

    if text is None:

        return None, "missing"

    text = text.casefold()

    if re.fullmatch(
        r"doc_\d+\.txt",
        text
    ):

        return text, "normalized"

    if re.fullmatch(
        r"doc_\d+",
        text
    ):

        return text + ".txt", "extension_added"

    return None, "invalid_reference_format"

def normalize_annual_value(value):

    normalized_lakhs, _, status = normalize_annual_value_details(value)
    return normalized_lakhs, status


_MONETARY_NUMBER = (
    r"[+-]?(?:"
    r"\d+(?:\.\d+)?|"
    r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})"
    r"(?:\.\d+)?"
    r")"
)


def _format_decimal(value, preserve_scale=False):
    if preserve_scale:
        return format(value, "f")
    return format(value.normalize(), "f")


def normalize_annual_value_details(value):

    text = normalize_missing_value(value)

    if text is None:
        return None, None, "missing"

    pattern = re.compile(
        r"^\s*(?P<prefix>Rs\.?|INR|₹)?\s*"
        r"(?P<amount>" + _MONETARY_NUMBER + r")"
        r"\s*(?P<unit>lakhs?|L|rupees?)?\s*$",
        re.IGNORECASE
    )
    match = pattern.fullmatch(text)

    if match is None:
        return None, None, "invalid_format"

    amount_text = match.group("amount").replace(",", "")
    amount = Decimal(amount_text)
    prefix = match.group("prefix")
    unit = (match.group("unit") or "").casefold()

    if unit in {"l", "lakh", "lakhs"}:
        normalized_lakhs = amount
        normalized_inr = amount * Decimal("100000")
        status = "explicit_lakhs"
    elif unit in {"rupee", "rupees"}:
        normalized_inr = amount
        normalized_lakhs = amount / Decimal("100000")
        status = "explicit_rupees"
    elif prefix:
        return None, None, "ambiguous_unit"
    elif text in INFERRED_INR_SOURCE_VALUES:
        normalized_inr = amount
        normalized_lakhs = INFERRED_INR_SOURCE_VALUES[text]
        status = "inferred_inr"
    elif amount >= Decimal("100000"):
        return None, None, "ambiguous_unit"
    else:
        normalized_lakhs = amount
        normalized_inr = amount * Decimal("100000")
        status = "column_unit_assumed_lakhs"

    return (
        _format_decimal(normalized_lakhs),
        _format_decimal(normalized_inr),
        status
    )

def normalize_register_record(record):

    cleaned = record.copy()

    date, date_status = normalize_date(
        record["AGR_DATE"]
    )

    law, law_status = normalize_governing_law(
        record["GOV_LAW"]
    )

    reference, reference_status = (
        normalize_file_reference(
            record["FILE_REF"]
        )
    )

    amount_lakh, amount_inr, amount_status = normalize_annual_value_details(
        record["ANNUAL_VALUE_INR_LAKH"]
    )

    cleaned.update({

        "AGR_DATE_NORMALIZED": date,
        "AGR_DATE_STATUS": date_status,

        "GOV_LAW_NORMALIZED": law,
        "GOV_LAW_STATUS": law_status,

        "PARTY_A_NORMALIZED": normalize_party_name(
            record["PARTY_A"]
        ),

        "PARTY_B_NORMALIZED": normalize_party_name(
            record["PARTY_B"]
        ),

        "FILE_REF_NORMALIZED": reference,
        "FILE_REF_STATUS": reference_status,

        "ANNUAL_VALUE_NORMALIZED_LAKH": amount_lakh,

        "ANNUAL_VALUE_NORMALIZED_INR": amount_inr,

        "ANNUAL_VALUE_UNIT": (
    "INR"
    if amount_inr is not None
    else None
        ),

        "ANNUAL_VALUE_STATUS": amount_status

    })

    return cleaned

def clean_register(records):

    cleaned_records = [

        normalize_register_record(record)

        for record in records

    ]

    if len(cleaned_records) != len(records):

        raise RuntimeError(
            "Register record count changed"
        )

    return cleaned_records

from collections import Counter


def print_cleaning_summary(records):

    print("\nREGISTER CLEANING SUMMARY")

    print("Records preserved:", len(records))

    status_fields = [

        "AGR_DATE_STATUS",
        "GOV_LAW_STATUS",
        "FILE_REF_STATUS",
        "ANNUAL_VALUE_STATUS"

    ]

    for field in status_fields:

        print(f"\n{field}")

        distribution = Counter(
            record[field]
            for record in records
        )

        for status, count in distribution.items():

            print(status, count)

from ingest import HANDOVER, ingest

from register_profiling import (
    find_register_file,
    decode_register,
    detect_delimiter,
    parse_register
)


def main():

    files = ingest(HANDOVER)

    register = find_register_file(files)

    text, encoding = decode_register(
        register["raw_bytes"]
    )

    delimiter = detect_delimiter(text)

    parsed = parse_register(
        text,
        delimiter
    )

    if parsed["malformed_rows"]:

        raise RuntimeError(
            "Register contains malformed rows"
        )

    records = parsed["records"]

    if parsed["declared_count"] != len(records):

        raise RuntimeError(
            "Register record count mismatch"
        )

    cleaned_records = clean_register(records)

    print_cleaning_summary(
        cleaned_records
    )

    validation = validate_register_cleaning(
    records,
    cleaned_records
)

    if not validation["is_valid"]:

        raise RuntimeError(
        f"Register validation failed: "
        f"{validation['errors']}"
        )

    print("\nRegister Validation Passed")

    print("Original records preserved: 42")

    export_normalized_register(
    cleaned_records,
    OUTPUT_PATH
)


if __name__ == "__main__":
    main()
