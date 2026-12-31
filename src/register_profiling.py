from ingest import HANDOVER, ingest

import csv
import io
import re
import hashlib

from collections import Counter

def find_register_file(files):

    candidates = [
        file
        for file in files
        if file["filename"]
        == "agreement_register_export.csv"
    ]

    if len(candidates) != 1:

        raise ValueError(
            f"Expected one register file, "
            f"found {len(candidates)}"
        )

    return candidates[0]

def decode_register(raw_bytes):

    encodings = [
        "utf-8-sig",
        "cp1252"
    ]

    for encoding in encodings:

        try:

            text = raw_bytes.decode(
                encoding,
                errors="strict"
            )

            if "\x00" in text:
                continue

            return text, encoding

        except UnicodeDecodeError:

            continue

    raise ValueError(
        "Register decoding failed"
    )

def detect_delimiter(text):

    sniffer = csv.Sniffer()

    try:

        dialect = sniffer.sniff(
            text,
            delimiters=";,\t"
        )

        return dialect.delimiter

    except csv.Error:

        # The preamble and footer can confuse
        # automatic delimiter detection.

        delimiters = [";", ",", "\t"]

        for delimiter in delimiters:

            rows = list(
                csv.reader(
                    io.StringIO(text),
                    delimiter=delimiter
                )
            )

            for row in rows:

                if (
                    len(row) == 12
                    and row[0].strip() == "AGR_ID"
                ):

                    return delimiter

        raise ValueError(
            "Unable to detect register delimiter"
        )

EXPECTED_COLUMNS = [
    "AGR_ID",
    "PARTY_A",
    "PARTY_B",
    "AGR_TYPE",
    "AGR_DATE",
    "GOV_LAW",
    "ANNUAL_VALUE_INR_LAKH",
    "OWNER",
    "OWNER_EMAIL",
    "OWNER_PHONE",
    "FILE_REF",
    "REMARKS"
]

def parse_register(text, delimiter):

    reader = csv.reader(
        io.StringIO(text, newline=""),
        delimiter=delimiter,
        strict=True
    )

    records = []

    preamble_rows = []

    footer_rows = []

    malformed_rows = []

    header_found = False
    footer_found = False

    header_row_number = None
    declared_count = None

    for row_number, row in enumerate(
        reader, start=1
    ):

        normalized_header = [
            value.strip()
            for value in row
        ]

        # Locate actual header

        if not header_found:

            if normalized_header == EXPECTED_COLUMNS:

                header_found = True
                header_row_number = row_number

            else:

                preamble_rows.append(row_number)

            continue

        # Detect known report footer

        if len(row) == 1:

            match = re.fullmatch(
                r"\*\*\* END OF REPORT\s*[–-]\s*"
                r"(\d+)\s+rows\s*\*\*\*",
                row[0].strip(),
                flags=re.IGNORECASE
            )

            if match and not footer_found:

                declared_count = int(
                    match.group(1)
                )

                footer_rows.append(row_number)

                footer_found = True
                continue

        # Do not accept unexpected rows

        if (
            footer_found
            or len(row) != len(EXPECTED_COLUMNS)
        ):

            malformed_rows.append({
                "row_number": row_number,
                "column_count": len(row)
            })

            continue

        # Preserve every original field value

        record = dict(
            zip(EXPECTED_COLUMNS, row)
        )

        record["_source_row"] = row_number

        records.append(record)

    if not header_found:

        raise ValueError(
            "Expected register schema not found"
        )

    return {
        "records": records,
        "columns": EXPECTED_COLUMNS,
        "header_row": header_row_number,
        "preamble_rows": preamble_rows,
        "footer_rows": footer_rows,
        "declared_count": declared_count,
        "malformed_rows": malformed_rows
    }

def profile_missing_values(records):

    missing_counts = {}

    missing_markers = {
        "",
        "na",
        "n/a",
        "null",
        "none",
        "not captured"
    }

    for column in EXPECTED_COLUMNS:

        count = sum(

            record[column].strip().lower()
            in missing_markers

            for record in records
        )

        missing_counts[column] = count

    return missing_counts

def profile_register_duplicates(records):

    row_signatures = [
        tuple(
            record[column]
            for column in EXPECTED_COLUMNS
        )
        for record in records
    ]

    exact_counts = Counter(row_signatures)

    agreement_counts = Counter(
        record["AGR_ID"].strip()
        for record in records
        if record["AGR_ID"].strip()
    )

    reference_counts = Counter(
        record["FILE_REF"].strip()
        for record in records
        if record["FILE_REF"].strip()
    )

    return {

        "exact_duplicate_rows": sum(
            count - 1
            for count in exact_counts.values()
            if count > 1
        ),

        "duplicate_agreement_id_groups": sum(
            count > 1
            for count in agreement_counts.values()
        ),

        "duplicate_file_references": {
            reference: count
            for reference, count
            in reference_counts.items()
            if count > 1
        }
    }

def classify_date_format(value):

    value = value.strip()

    if value.lower() in {
    "",
    "na",
    "n/a",
    "null",
    "none",
    "not captured"
}:

        return "missing"

    if re.fullmatch(
        r"\d{4}-\d{1,2}-\d{1,2}",
        value
    ):

        return "iso_date"

    if re.fullmatch(
        r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}",
        value
    ):

        return "numeric_date"

    if re.fullmatch(
        r"\d{4,6}(?:\.0+)?",
        value
    ):

        return "possible_excel_serial_date"

    if re.search(
        r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|"
        r"Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
        r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|"
        r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b",
        value,
        re.IGNORECASE
    ):

        return "textual_date"

    return "unknown_format"

def profile_date_formats(records):

    return dict(
        Counter(
            classify_date_format(
                record["AGR_DATE"]
            )
            for record in records
        )
    )

def profile_reference_formats(records):

    distribution = Counter()

    for record in records:

        reference = record["FILE_REF"].strip()

        if not reference:

            distribution["missing"] += 1

        elif re.fullmatch(
            r"doc_\d+\.txt",
            reference,
            re.IGNORECASE
        ):

            distribution["standard_filename"] += 1

        elif re.fullmatch(
            r"doc_\d+",
            reference,
            re.IGNORECASE
        ):

            distribution["missing_extension"] += 1

        else:

            distribution["other_format"] += 1

    return dict(distribution)

def classify_value_format(value):

    value = value.strip()

    if not value:

        return "missing"

    if re.fullmatch(
        r"[+-]?\d+(?:\.\d+)?",
        value
    ):

        return "plain_numeric"

    if re.fullmatch(
        r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?",
        value
    ):

        return "western_comma_grouped"

    if re.fullmatch(
        r"[+-]?\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?",
        value
    ):

        return "indian_comma_grouped"

    return "other_format"

def profile_value_formats(records):

    return dict(
        Counter(
            classify_value_format(
                record["ANNUAL_VALUE_INR_LAKH"]
            )
            for record in records
        )
    )

def main():

    files = ingest(HANDOVER)

    register = find_register_file(files)

    raw_bytes = register["raw_bytes"]

    sha256 = hashlib.sha256(
        raw_bytes
    ).hexdigest()

    text, encoding = decode_register(
        raw_bytes
    )

    delimiter = detect_delimiter(text)

    parsed = parse_register(
        text, delimiter
    )

    records = parsed["records"]

    print("\nREGISTER PROFILING SUMMARY")

    print("Source:", register["source_path"])

    print("SHA-256:", sha256)

    print("Encoding:", encoding)

    print("Delimiter:", repr(delimiter))

    print("Header row:", parsed["header_row"])

    print("Columns:", len(parsed["columns"]))

    print("Actual records:", len(records))

    print("Declared records:", parsed["declared_count"])

    print("Preamble rows:", parsed["preamble_rows"])

    print("Footer rows:", parsed["footer_rows"])

    print("Malformed rows:", parsed["malformed_rows"])


    print("\nMissing Value Distribution")

    for column, count in profile_missing_values(
        records
    ).items():

        print(column, count)


    print("\nDuplicate Profiling")

    print(
        profile_register_duplicates(records)
    )


    print("\nDate Format Distribution")

    print(
        profile_date_formats(records)
    )


    print("\nFile Reference Format Distribution")

    print(
        profile_reference_formats(records)
    )


    print("\nAnnual Value Format Distribution")

    print(
        profile_value_formats(records)
    )


if __name__ == "__main__":

    main()

