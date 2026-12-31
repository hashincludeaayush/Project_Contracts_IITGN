import csv
import json
import re
import unicodedata

from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher


ROOT = Path(__file__).resolve().parents[1]

RESULTS_DIR = ROOT / "results"

REGISTER_PATH = (
    ROOT / "data" / "clean" / "register"
    / "normalized_register.csv"
)

METADATA_PATH = (
    RESULTS_DIR / "reviewed_contract_metadata.json"
)

REFERENCE_PATH = (
    RESULTS_DIR / "reference_validation.csv"
)

def load_csv(path):

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))

def load_reconciliation_data():

    register = load_csv(REGISTER_PATH)

    references = load_csv(REFERENCE_PATH)

    metadata = json.loads(
        METADATA_PATH.read_text(encoding="utf-8")
    )

    return register, metadata, references

def build_metadata_lookup(metadata):

    lookup = {}

    for record in metadata:

        filename = record["filename"].strip().casefold()

        if filename in lookup:

            raise ValueError(
                f"Duplicate metadata filename: {filename}"
            )

        lookup[filename] = record

    return lookup

def build_reference_lookup(references):

    lookup = {}

    for row in references:

        filename = row[
            "FILE_REF_NORMALIZED"
        ].strip().casefold()

        status = row["reference_status"]

        if filename in lookup:

            if lookup[filename] != status:

                raise ValueError(
                    f"Conflicting reference status: {filename}"
                )

        lookup[filename] = status

    return lookup

def compare_dates(register_date, agreement_date, effective_date):

    if not register_date:

        return "missing_register_value"

    contract_dates = {

        field["value"]

        for field in [
            agreement_date,
            effective_date
        ]

        if field["status"] in ["verified", "corrected"]

        and field["value"] is not None
    }

    if not contract_dates:

        return "insufficient_evidence"

    if register_date in contract_dates:

        return "match"

    return "contradiction_candidate"

def law_comparison_key(value):

    if not value:

        return ""

    value = value.casefold().strip()

    value = re.sub(
        r"\b(?:state|commonwealth|province)\s+of\s+",
        "",
        value
    )

    value = re.sub(
        r"\s*\((?:us|usa|u\.s\.)\)\s*",
        "",
        value
    )

    value = " ".join(value.split())

    aliases = {

        "ny": "new york",

        "ca": "california",

        "tx": "texas",

        "fl": "florida",

        "de": "delaware",

        "tn": "tennessee",

        "federal republic of germany": "germany"

    }

    return aliases.get(value, value)

def compare_governing_law(register_law, contract_law):

    if not register_law:

        return "missing_register_value"

    if contract_law["status"] not in [

        "verified",

        "corrected"

    ]:

        return "insufficient_evidence"

    register_key = law_comparison_key(
        register_law
    )

    contract_key = law_comparison_key(
        contract_law["value"]
    )

    if register_key == contract_key:

        return "match"

    # Compound jurisdiction requires contextual comparison.
    if contract_key == "united states and florida":

        if register_key == "florida":

            return "match"

        return "review_required"

    return "contradiction_candidate"

def normalize_party_for_comparison(value):

    if not value:

        return ""

    value = unicodedata.normalize(
        "NFKC",
        value
    )

    value = value.casefold()

    value = re.sub(r"[.,]", "", value)

    value = " ".join(value.split())

    suffix_aliases = {

        "incorporated": "inc",

        "corporation": "corp",

        "limited": "ltd"

    }

    words = value.split()

    if words and words[-1] in suffix_aliases:

        words[-1] = suffix_aliases[
            words[-1]
        ]

    return " ".join(words)

def party_similarity(first, second):

    first = normalize_party_for_comparison(first)

    second = normalize_party_for_comparison(second)

    return SequenceMatcher(

        None,

        first,

        second

    ).ratio()

def compare_parties(
    register_party_a,
    register_party_b,
    contract_parties
):

    if not register_party_a or not register_party_b:

        return "missing_register_value"

    if contract_parties["status"] not in [

        "verified",

        "corrected"

    ]:

        return "insufficient_evidence"

    contract_values = contract_parties["value"]

    if not contract_values or len(contract_values) != 2:

        return "review_required"

    register_pair = [

        normalize_party_for_comparison(register_party_a),

        normalize_party_for_comparison(register_party_b)
    ]

    contract_pair = [

        normalize_party_for_comparison(value)

        for value in contract_values
    ]

    # Ignore ordering when comparing party identities.
    if sorted(register_pair) == sorted(contract_pair):

        return "match"

    direct = [

        party_similarity(
            register_party_a,
            contract_values[0]
        ),

        party_similarity(
            register_party_b,
            contract_values[1]
        )
    ]

    reverse = [

        party_similarity(
            register_party_a,
            contract_values[1]
        ),

        party_similarity(
            register_party_b,
            contract_values[0]
        )
    ]

    best_similarity = max(

        min(direct),

        min(reverse)
    )

    if best_similarity >= 0.85:

        return "review_required"

    return "contradiction_candidate"

def create_comparison(
    row,
    field,
    register_value,
    contract_value,
    status,
    evidence=None
):

    return {

        "agreement_id": row["AGR_ID"],

        "source_row": row.get("_source_row", ""),

        "file_ref": row["FILE_REF_NORMALIZED"],

        "field": field,

        "register_value": register_value,

        "contract_value": contract_value,

        "comparison_status": status,

        "evidence": evidence or []
    }

def reconcile_row(row, metadata_lookup, reference_lookup):

    filename = row[
        "FILE_REF_NORMALIZED"
    ].strip().casefold()

    reference_status = reference_lookup.get(
        filename,
        "unknown"
    )

    contract = metadata_lookup.get(filename)

    results = []

    if reference_status == "missing_document":

        results.append(

            create_comparison(

                row,

                "file",

                row["FILE_REF_NORMALIZED"],

                None,

                "missing_document"
            )
        )

    elif contract is not None and reference_status in [

        "primary_corpus",

        "partial_evidence"

    ]:

        results.append(

            create_comparison(

                row,

                "file",

                row["FILE_REF_NORMALIZED"],

                contract["filename"],

                "match"
            )
        )

    else:

        results.append(

            create_comparison(

                row,

                "file",

                row["FILE_REF_NORMALIZED"],

                None,

                "review_required"
            )
        )

    if contract is None:

        for field, value in [

            ("date", row["AGR_DATE_NORMALIZED"]),

            ("law", row["GOV_LAW_NORMALIZED"]),

            ("party", [
                row["PARTY_A_NORMALIZED"],
                row["PARTY_B_NORMALIZED"]
            ])

        ]:

            results.append(

                create_comparison(

                    row,

                    field,

                    value,

                    None,

                    "insufficient_evidence"
                )
            )

        return results

    # Date comparison
    date_status = compare_dates(

        row["AGR_DATE_NORMALIZED"],

        contract["agreement_date"],

        contract["effective_date"]
    )

    results.append(

        create_comparison(

            row,

            "date",

            row["AGR_DATE_NORMALIZED"],

            {

                "agreement_date":
                    contract["agreement_date"]["value"],

                "effective_date":
                    contract["effective_date"]["value"]
            },

            date_status,

            contract["agreement_date"]["evidence"]
            + contract["effective_date"]["evidence"]
        )
    )

    # Governing-law comparison
    law_status = compare_governing_law(

        row["GOV_LAW_NORMALIZED"],

        contract["governing_law"]
    )

    results.append(

        create_comparison(

            row,

            "law",

            row["GOV_LAW_NORMALIZED"],

            contract["governing_law"]["value"],

            law_status,

            contract["governing_law"]["evidence"]
        )
    )

    # Party comparison
    party_status = compare_parties(

        row["PARTY_A_NORMALIZED"],

        row["PARTY_B_NORMALIZED"],

        contract["parties"]
    )

    results.append(

        create_comparison(

            row,

            "party",

            [

                row["PARTY_A_NORMALIZED"],

                row["PARTY_B_NORMALIZED"]
            ],

            contract["parties"]["value"],

            party_status,

            contract["parties"]["evidence"]
        )
    )

    return results

def export_reconciliation(results):

    output = RESULTS_DIR / "reconciliation_audit.csv"

    rows = []

    for result in results:

        row = dict(result)

        for field in [

            "register_value",

            "contract_value",

            "evidence"

        ]:

            row[field] = json.dumps(

                row[field],

                ensure_ascii=False
            )

        rows.append(row)

    with output.open(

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

    print("Reconciliation audit:", output)

def print_reconciliation_summary(results):

    print("\nREGISTER RECONCILIATION SUMMARY")

    print("Total comparisons:", len(results))

    fields = ["file", "date", "law", "party"]

    for field in fields:

        print(f"\n{field.upper()}")

        distribution = Counter(

            result["comparison_status"]

            for result in results

            if result["field"] == field
        )

        for status, count in distribution.items():

            print(status, count)

    print("\nContradiction candidates and review cases")

    for result in results:

        if result["comparison_status"] in [

            "contradiction_candidate",

            "review_required",

            "missing_document"

        ]:

            print("\nAgreement ID:", result["agreement_id"])

            print("File:", result["file_ref"])

            print("Field:", result["field"])

            print("Register:", result["register_value"])

            print("Contract:", result["contract_value"])

            print("Status:", result["comparison_status"])

def main():

    register, metadata, references = (
        load_reconciliation_data()
    )

    metadata_lookup = build_metadata_lookup(
        metadata
    )

    reference_lookup = build_reference_lookup(
        references
    )

    results = []

    for row in register:

        results.extend(

            reconcile_row(

                row,

                metadata_lookup,

                reference_lookup
            )
        )

    assert len(results) == len(register) * 4

    export_reconciliation(results)

    print_reconciliation_summary(results)


if __name__ == "__main__":

    main()
    