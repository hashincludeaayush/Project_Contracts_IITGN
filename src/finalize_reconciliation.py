import csv
import json

from pathlib import Path
from collections import Counter


ROOT = Path(__file__).resolve().parents[1]

RESULTS_DIR = ROOT / "results"

AUDIT_PATH = (
    RESULTS_DIR / "reconciliation_audit.csv"
)

REVIEWED_PATH = (
    RESULTS_DIR / "reconciliation_reviewed.csv"
)

REGISTER_CHECK_PATH = (
    RESULTS_DIR / "register_check.csv"
)

def load_reconciliation_audit():

    with AUDIT_PATH.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))

CONFIRMED_FIELDS = {

    ("AGR-5905", "doc_8983.txt", "file"),

    ("AGR-9805", "doc_3142.txt", "law"),

    ("AGR-8446", "doc_7140.txt", "law"),

    ("AGR-9881", "doc_9132.txt", "law"),

    ("AGR-3503", "doc_2200.txt", "law"),

    ("AGR-3022", "doc_5116.txt", "date"),

    ("AGR-5305", "doc_1707.txt", "date"),

    ("AGR-6768", "doc_6744.txt", "date"),

    ("AGR-3169", "doc_7003.txt", "date"),

    ("AGR-4789", "doc_8527.txt", "party"),

    ("AGR-1591", "doc_4861.txt", "party")
}

SWAPPED_REFERENCES = {

    ("AGR-9075", "doc_3617.txt"):
        "doc_9159.txt",

    ("AGR-8142", "doc_9159.txt"):
        "doc_3617.txt"
}

PARTY_ALIAS_MATCHES = {

    ("AGR-4934", "doc_3322.txt"):
        "Apostrophe variation and reversed party order.",

    ("AGR-8490", "doc_7384.txt"):
        "Co. and Company are equivalent in this context.",

    ("AGR-5619", "doc_3147.txt"):
        "Punctuation and LLC formatting variations.",

    ("AGR-3993", "doc_4468.txt"):
        "Execution block confirms both Inc. legal names."
}

def review_comparisons(rows):

    reviewed = []

    seen_decisions = set()

    for original in rows:

        row = dict(original)

        agreement_id = row["agreement_id"]

        filename = row["file_ref"]

        field = row["field"]

        pair_key = (
            agreement_id,
            filename
        )

        field_key = (

            agreement_id,

            filename,

            field
        )

        original_status = row["comparison_status"]

        row["review_status"] = original_status

        row["review_reason"] = ""

        row["recommended_file_ref"] = ""

        # Rule 1: Swapped file references.
        if pair_key in SWAPPED_REFERENCES:

            if field == "file":

                if original_status != "match":

                    raise ValueError(
                        f"Unexpected baseline status: {field_key}"
                    )

                row["review_status"] = (
                    "confirmed_contradiction"
                )

                row["recommended_file_ref"] = (
                    SWAPPED_REFERENCES[pair_key]
                )

                row["review_reason"] = (
                    "Register date, law and parties match "
                    "the other referenced contract."
                )

            else:

                if original_status != "contradiction_candidate":

                    raise ValueError(
                        f"Unexpected swap comparison: {field_key}"
                    )

                row["review_status"] = (
                    "secondary_file_reference_error"
                )

                row["review_reason"] = (
                    "Mismatch is explained by incorrect "
                    "document mapping."
                )

            seen_decisions.add(field_key)

        # Rule 2: Confirmed field contradictions.
        elif field_key in CONFIRMED_FIELDS:

            if original_status not in [

                "contradiction_candidate",

                "missing_document"

            ]:

                raise ValueError(
                    f"Unexpected baseline status: {field_key}"
                )

            row["review_status"] = (
                "confirmed_contradiction"
            )

            row["review_reason"] = (
                "Register claim conflicts with available "
                "contract or archive evidence."
            )

            seen_decisions.add(field_key)

        # Rule 3: Equivalent party names.
        elif (

            field == "party"

            and pair_key in PARTY_ALIAS_MATCHES

        ):

            if original_status != "review_required":

                raise ValueError(
                    f"Unexpected party review: {field_key}"
                )

            row["review_status"] = "match"

            row["review_reason"] = (
                PARTY_ALIAS_MATCHES[pair_key]
            )

            seen_decisions.add(field_key)

        # Rule 4: Amendment date.
        elif field_key == (

            "AGR-5619",

            "doc_3147.txt",

            "date"

        ):

            row["review_status"] = "review_required"

            row["review_reason"] = (
                "Register date 2018-10-01 is the Second "
                "Amendment Effective Date; original agreement "
                "date is 2017-07-01. Register date role unclear."
            )

            seen_decisions.add(field_key)

        # Unknown contradiction candidates must not be
        # automatically converted into final contradictions.
        elif original_status == "contradiction_candidate":

            row["review_status"] = "review_required"

            row["review_reason"] = (
                "Additional contradiction review required."
            )

        reviewed.append(row)

    if not CONFIRMED_FIELDS.issubset(seen_decisions):

        raise ValueError(
            "Some reviewed decisions were not found "
            "in the current reconciliation audit."
        )

    return reviewed

def export_reviewed_reconciliation(rows):

    with REVIEWED_PATH.open(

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

    print("Reviewed reconciliation:", REVIEWED_PATH)

def export_register_check(rows):

    contradictions = [

        row

        for row in rows

        if row["review_status"] == "confirmed_contradiction"
    ]

    fields = [

        "agreement_id",

        "field",

        "file_ref",

        "register_value",

        "contract_value",

        "recommended_file_ref",

        "evidence",

        "review_reason"
    ]

    unique_checks = {

        (row["agreement_id"], row["field"])

        for row in contradictions
    }

    if len(unique_checks) != len(contradictions):

        raise ValueError(
            "Multiple confirmed results share the same "
            "agreement ID and field; review duplicate IDs."
        )

    with REGISTER_CHECK_PATH.open(

        "w",

        encoding="utf-8",

        newline=""

    ) as file:

        writer = csv.DictWriter(

            file,

            fieldnames=fields,

            extrasaction="ignore"
        )

        writer.writeheader()

        writer.writerows(contradictions)

    print("Register check exported:", REGISTER_CHECK_PATH)

    print("Confirmed contradictions:", len(contradictions))

def print_final_summary(rows):

    print("\nFINAL RECONCILIATION SUMMARY")

    print("Total comparisons:", len(rows))

    status_counts = Counter(

        row["review_status"]

        for row in rows
    )

    for status, count in status_counts.items():

        print(status, count)

    print("\nConfirmed contradictions by field")

    field_counts = Counter(

        row["field"]

        for row in rows

        if row["review_status"] == "confirmed_contradiction"
    )

    for field, count in field_counts.items():

        print(field, count)

def main():

    rows = load_reconciliation_audit()

    reviewed = review_comparisons(rows)

    assert len(rows) == len(reviewed)

    export_reviewed_reconciliation(reviewed)

    export_register_check(reviewed)

    print_final_summary(reviewed)


if __name__ == "__main__":

    main()