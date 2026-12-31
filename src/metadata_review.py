import csv
import json
import argparse
import hashlib

from collections import Counter
from datetime import date

from extract_metadata import (
    PRIMARY_DIR,
    PARTIAL_DIR,
    RESULTS_DIR,
    load_contracts
)



METADATA_PATH = RESULTS_DIR / "contract_metadata.json"

REVIEW_PATH = RESULTS_DIR / "metadata_review.csv"

REVIEWED_PATH = (
    RESULTS_DIR / "reviewed_contract_metadata.json"
)

FIELDS = [
    "agreement_date",
    "effective_date",
    "governing_law",
    "parties"
]

import re

def locate_evidence(text, evidence):

    # Attempt 1: Exact matching
    start = text.find(evidence)

    if start != -1:

        return start, start + len(evidence), "exact"

    # Attempt 2: Whitespace-tolerant matching
    tokens = evidence.split()

    if not tokens:
        return None

    pattern = r"\s+".join(
        re.escape(token)
        for token in tokens
    )

    matches = list(
        re.finditer(pattern, text)
    )

    if len(matches) == 1:

        match = matches[0]

        return (
            match.start(),
            match.end(),
            "whitespace_normalized"
        )

    return None

def load_metadata():

    return json.loads(
        METADATA_PATH.read_text(encoding="utf-8")
    )

def generate_review_rows(records):

    rows = []

    metadata_hash = hashlib.sha256(
        METADATA_PATH.read_bytes()
    ).hexdigest()

    for record in records:

        for field in FIELDS:

            result = record[field]

            selected = [
                candidate["evidence"]
                for candidate in result["candidates"]
                if candidate["value"] == result["value"]
            ]

            rows.append({

                "filename": record["filename"],

                "source_path": record["source_path"],

                "clean_sha256": record["clean_sha256"],

                "metadata_sha256": metadata_hash,

                "corpus_type": record["corpus_type"],

                "field": field,

                "extraction_status": result["status"],

                "extracted_value": json.dumps(
                    result["value"],
                    ensure_ascii=False
                ),

                "reviewed_value": json.dumps(
                    result["value"],
                    ensure_ascii=False
                ),

                "evidence": json.dumps(
                    selected if result["value"] is not None else [],
                    ensure_ascii=False
                ),

                "candidates": json.dumps(
                    result["candidates"],
                    ensure_ascii=False
                ),

                "review_status": "pending",

                "review_reason": ""
            })

    return rows

def export_review_csv(rows):

    if REVIEW_PATH.exists():

        raise FileExistsError(
            "Review worksheet already exists. "
            "Do not overwrite existing review decisions."
        )

    with REVIEW_PATH.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()

        writer.writerows(rows)

    print("Review entries generated:", len(rows))

    print("Review worksheet:", REVIEW_PATH)

def load_review_rows():

    with REVIEW_PATH.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))

def validate_reviewed_value(field, value):

    if field in ["agreement_date", "effective_date"]:

        if not isinstance(value, str):

            raise ValueError("Date must be a string")

        normalized = date.fromisoformat(value).isoformat()

        if normalized != value:

            raise ValueError("Expected YYYY-MM-DD")

    elif field == "governing_law":

        if not isinstance(value, str) or not value.strip():

            raise ValueError("Invalid governing law")

    elif field == "parties":

        if not isinstance(value, list):

            raise ValueError("Parties must be a list")

        if len(value) < 2:

            raise ValueError(
                "Expected at least two contracting parties"
            )

        if not all(
            isinstance(party, str) and party.strip()
            for party in value
        ):

            raise ValueError("Invalid party name")

def validate_review_evidence(evidence_list, text):

    if not isinstance(evidence_list, list):

        raise ValueError("Evidence must be a JSON list")

    validated = []

    for evidence in evidence_list:

        if not isinstance(evidence, str) or not evidence.strip():

            raise ValueError("Empty or invalid evidence")

        located = locate_evidence(text, evidence)

        if located is None:

            raise ValueError(
                f"Evidence not found in cleaned document: "
                f"{evidence[:150]}"
            )

        start, end, method = located

        # Preserve the actual cleaned-document excerpt.
        actual_evidence = text[start:end]

        validated.append({

            "review_evidence": evidence,

            "evidence": actual_evidence,

            "start": start,

            "end": end,

            "match_method": method
        })

    return validated

def investigate_review_evidence(review_rows, documents):

    document_lookup = {

        document["source_path"]: document

        for document in documents

    }

    failures = []

    total_evidence = 0

    distribution = Counter()

    for row in review_rows:

        text = document_lookup[
            row["source_path"]
        ]["text"]

        evidence_list = json.loads(
            row["evidence"]
        )

        for evidence in evidence_list:

            total_evidence += 1

            located = locate_evidence(
                text,
                evidence
            )

            if located is None:

                failures.append({

                    "filename": row["filename"],

                    "field": row["field"],

                    "evidence": evidence
                })

                distribution["not_found"] += 1

            else:

                distribution[located[2]] += 1

    print("\nREVIEW EVIDENCE INVESTIGATION")

    print("Total evidence excerpts:", total_evidence)

    for status, count in distribution.items():

        print(status, count)

    print("\nUnresolved evidence mismatches:", len(failures))

    for failure in failures:

        print("\nDocument:", failure["filename"])

        print("Field:", failure["field"])

        print("Evidence:", repr(failure["evidence"]))

        print("-" * 60)

    return failures


def validate_review_evidence(evidence_list, text):

    if not isinstance(evidence_list, list):

        raise ValueError("Evidence must be a JSON list")

    validated = []

    for evidence in evidence_list:

        if not isinstance(evidence, str) or not evidence.strip():

            raise ValueError("Empty or invalid evidence")

        located = locate_evidence(text, evidence)

        if located is None:

            raise ValueError(
                f"Evidence not found in cleaned document: "
                f"{evidence[:150]}"
            )

        start, end, method = located

        # Preserve the actual cleaned-document excerpt.
        actual_evidence = text[start:end]

        validated.append({

            "review_evidence": evidence,

            "evidence": actual_evidence,

            "start": start,

            "end": end,

            "match_method": method
        })

    return validated


def apply_review_decisions(records, review_rows, documents):

    document_lookup = {
        document["source_path"]: document
        for document in documents
    }

    review_lookup = {}

    metadata_hash = hashlib.sha256(
        METADATA_PATH.read_bytes()
    ).hexdigest()

    for row in review_rows:

        key = (
            row["source_path"],
            row["field"]
        )

        if key in review_lookup:

            raise ValueError(
                f"Duplicate review entry: {key}"
            )

        if row["metadata_sha256"] != metadata_hash:

            raise ValueError(
                "Review worksheet belongs to an outdated "
                "metadata extraction."
            )

        review_lookup[key] = row

    expected_keys = {

        (record["source_path"], field)

        for record in records

        for field in FIELDS
    }

    if set(review_lookup) != expected_keys:

        raise ValueError("Review worksheet coverage mismatch")

    reviewed_records = []

    for record in records:

        source = record["source_path"]

        document = document_lookup[source]

        if record["clean_sha256"] != document["clean_sha256"]:

            raise ValueError(
                f"Outdated metadata: {record['filename']}"
            )

        reviewed_record = dict(record)

        for field in FIELDS:

            row = review_lookup[(source, field)]

            if row["clean_sha256"] != document["clean_sha256"]:

                raise ValueError(
                    f"Review hash mismatch: {record['filename']}"
                )

            status = row["review_status"].strip()

            if status not in {

                "verified",
                "corrected",
                "insufficient_evidence"

            }:

                raise ValueError(
                    f"Unresolved review: "
                    f"{record['filename']} - {field}"
                )

            value = json.loads(row["reviewed_value"])

            evidence = json.loads(row["evidence"])

            reason = row["review_reason"].strip()

            if not reason:

                raise ValueError(
                    f"Missing review reason: "
                    f"{record['filename']} - {field}"
                )

            if status == "insufficient_evidence":

                if value is not None:

                    raise ValueError(
                        "Insufficient evidence must use null"
                    )

            else:

                validate_reviewed_value(field, value)

                if not evidence:

                    raise ValueError(
                        "Verified metadata requires evidence"
                    )

            if status == "verified":

                if value != record[field]["value"]:

                    raise ValueError(
                        "Changed values require corrected status"
                    )

            verified_evidence = validate_review_evidence(
                evidence,
                document["text"]
            )

            reviewed_record[field] = {

                "value": value,

                "status": status,

                "evidence": verified_evidence,

                "review_reason": reason,

                "automatic_extraction": record[field]
            }

        reviewed_records.append(reviewed_record)

    return reviewed_records

def export_reviewed_metadata(records):

    REVIEWED_PATH.write_text(

        json.dumps(
            records,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    print("Reviewed metadata exported:", REVIEWED_PATH)

def print_review_summary(records):

    print("\nMETADATA REVIEW SUMMARY")

    print("Documents reviewed:", len(records))

    for field in FIELDS:

        print(f"\n{field.upper()}")

        distribution = Counter(

            record[field]["status"]

            for record in records
        )

        for status, count in distribution.items():

            print(status, count)

def test_evidence_matching():

    text = "This agreement is made effective Oct. 11, 1996"

    result = locate_evidence(
        text,
        "made effective Oct. 11, 1996"
    )

    assert result is not None

    assert result[2] == "exact"


def test_whitespace_evidence():

    text = "This agreement is made   effective\nOct. 11, 1996"

    result = locate_evidence(
        text,
        "made effective Oct. 11, 1996"
    )

    assert result is not None

    assert result[2] == "whitespace_normalized"


def test_incorrect_evidence():

    text = "This agreement is made effective Oct. 11, 1996"

    result = locate_evidence(
        text,
        "made effective Oct. 12, 1996"
    )

    assert result is None

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "action",

        choices=["prepare", "finalize"]
    )

    args = parser.parse_args()

    records = load_metadata()

    if args.action == "prepare":

        rows = generate_review_rows(records)

        export_review_csv(rows)

        return

    documents = (

        load_contracts(PRIMARY_DIR, "primary")

        + load_contracts(PARTIAL_DIR, "partial")

    )

    review_rows = load_review_rows()

    failures = investigate_review_evidence(
    review_rows,
    documents
    )

    if failures:

        print(
        "\nFinalization stopped. "
        "Resolve all evidence mismatches first."
        )

        return

    reviewed_records = apply_review_decisions(
        records,
        review_rows,
        documents
    )

    export_reviewed_metadata(reviewed_records)

    print_review_summary(reviewed_records)


if __name__ == "__main__":

    main()
