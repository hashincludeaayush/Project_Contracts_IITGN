import json
import re

from extract_metadata import (
    PRIMARY_DIR,
    PARTIAL_DIR,
    RESULTS_DIR,
    load_contracts
)


def load_extracted_metadata():

    path = RESULTS_DIR / "contract_metadata.json"

    return json.loads(
        path.read_text(encoding="utf-8")
    )

def build_document_lookup():

    documents = (
        load_contracts(PRIMARY_DIR, "primary")
        + load_contracts(PARTIAL_DIR, "partial")
    )

    return {
        document["source_path"]: document
        for document in documents
    }

def find_unresolved_metadata(records, field):

    return [
        record
        for record in records
        if record[field]["status"] != "candidate_found"
    ]

LAW_INVESTIGATION_PATTERN = re.compile(
    r"\b(?:"
    r"governing\s+law|"
    r"applicable\s+law|"
    r"choice\s+of\s+law|"
    r"governed|"
    r"construed|"
    r"laws?\s+of|"
    r"jurisdiction|"
    r"judicial\s+decisions|"
    r"shall\s+apply"
    r")\b",
    re.IGNORECASE
)

def investigate_governing_law(records, documents):

    unresolved = find_unresolved_metadata(
        records,
        "governing_law"
    )

    print("\nGOVERNING LAW INVESTIGATION")

    for record in unresolved:

        text = documents[record["source_path"]]["text"]

        print("\nDocument:", record["filename"])

        matches = list(
            LAW_INVESTIGATION_PATTERN.finditer(text)
        )

        print("Potential markers:", len(matches))

        if not matches:

            print("No potential law markers detected.")

            continue

        for match in matches:

            start = max(0, match.start() - 100)

            end = min(len(text), match.end() + 180)

            context = text[start:end]

            print("Position:", match.start())

            print("Context:", " ".join(context.split()))

            print("-" * 60)

def find_unresolved_dates(records):

    unresolved = []

    for record in records:

        agreement_status = record[
            "agreement_date"
        ]["status"]

        effective_status = record[
            "effective_date"
        ]["status"]

        if (

            agreement_status != "candidate_found"

            and effective_status != "candidate_found"

        ):

            unresolved.append(record)

    return unresolved

from extract_metadata import DATE_PATTERN


def investigate_dates(records, documents):

    unresolved = find_unresolved_dates(records)

    print("\nDATE INVESTIGATION")

    print(
        "Documents without resolved date candidates:",
        len(unresolved)
    )

    for record in unresolved:

        text = documents[
            record["source_path"]
        ]["text"]

        print("\nDocument:", record["filename"])

        print(
            "Agreement date status:",
            record["agreement_date"]["status"]
        )

        print(
            "Effective date status:",
            record["effective_date"]["status"]
        )

        matches = list(
            DATE_PATTERN.finditer(text[:4500])
        )

        print("Opening date expressions:", len(matches))

        for match in matches:

            start = max(0, match.start() - 120)

            end = min(len(text), match.end() + 100)

            print("Raw date:", match.group())

            print("Position:", match.start())

            print(
                "Context:",
                " ".join(text[start:end].split())
            )

            print("-" * 60)

        if not matches:

            print("\nOpening text preview:")

            print(text[:1000])

def investigate_ambiguous_dates(records):

    print("\nAMBIGUOUS DATE CANDIDATES")

    fields = [
        "agreement_date",
        "effective_date"
    ]

    for record in records:

        for field in fields:

            result = record[field]

            if result["status"] != "review_required":
                continue

            print("\nDocument:", record["filename"])

            print("Field:", field)

            for candidate in result["candidates"]:

                print(
                    "Raw date:",
                    candidate["raw_value"]
                )

                print(
                    "Normalized value:",
                    candidate["value"]
                )

                print(
                    "Status:",
                    candidate["normalization_status"]
                )

                print(
                    "Evidence:",
                    " ".join(
                        candidate["evidence"].split()
                    )
                )

def investigate_parties(records, documents):

    unresolved = find_unresolved_metadata(
        records,
        "parties"
    )

    print("\nCONTRACTING PARTY INVESTIGATION")

    print(
        "Documents requiring review:",
        len(unresolved)
    )

    for record in unresolved:

        document = documents[
            record["source_path"]
        ]

        result = record["parties"]

        print("\nDocument:", record["filename"])

        print("Status:", result["status"])

        print("Candidates:", len(result["candidates"]))

        for candidate in result["candidates"]:

            print("Party pair:", candidate["value"])

            print("Method:", candidate["method"])

            print(
                "Evidence:",
                " ".join(
                    candidate["evidence"].split()
                )
            )

            print("-" * 60)

        if not result["candidates"]:

            print("\nOpening text preview:")

            print(document["text"][:1800])



def main():

    records = load_extracted_metadata()

    documents = build_document_lookup()

    investigate_governing_law(records, documents)

    investigate_dates(records, documents)

    investigate_ambiguous_dates(records)

    investigate_parties(
    records,
    documents
)


if __name__ == "__main__":

    main()