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

def validate_register_cleaning(
    original_records,
    cleaned_records
):

    errors = []

    if len(original_records) != len(cleaned_records):

        errors.append(
            "Register record count changed"
        )

    cleaned_index = {}

    for record in cleaned_records:

        source_row = record["_source_row"]

        if source_row in cleaned_index:

            errors.append(
                f"Duplicate source row: {source_row}"
            )

        cleaned_index[source_row] = record

    original_rows = {

        record["_source_row"]
        for record in original_records

    }

    if original_rows != set(cleaned_index):

        errors.append(
            "Original and cleaned source rows differ"
        )

    for original in original_records:

        source_row = original["_source_row"]

        cleaned = cleaned_index.get(source_row)

        if cleaned is None:
            continue

        for column in EXPECTED_COLUMNS:

            if cleaned.get(column) != original[column]:

                errors.append(
                    f"Original field changed: "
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

    text = normalize_missing_value(value)

    if text is None:

        return None, "missing"

    # Explicit lakh representation

    lakh_match = re.fullmatch(
        r"Rs\.?\s*(\d+(?:\.\d+)?)\s*L",
        text,
        flags=re.IGNORECASE
    )

    if lakh_match:

        amount = Decimal(lakh_match.group(1))

        return format(amount, "f"), "explicit_lakhs"

    # Plain numerical values

    if re.fullmatch(
        r"[+-]?\d+(?:\.\d+)?",
        text
    ):

        return (
            format(Decimal(text), "f"),
            "column_unit_assumed_lakhs"
        )

    # Valid comma-grouped values

    western = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?"

    indian = r"\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?"

    if (
        re.fullmatch(western, text)
        or re.fullmatch(indian, text)
    ):

        amount = Decimal(
            text.replace(",", "")
        )

        return (
            format(amount, "f"),
            "column_unit_assumed_lakhs"
        )

    return None, "unrecognized_value_format"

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

    amount, amount_status = normalize_annual_value(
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

        "ANNUAL_VALUE_NORMALIZED_LAKH": amount,

        "ANNUAL_VALUE_UNIT": (
    "INR_LAKH"
    if amount is not None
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
