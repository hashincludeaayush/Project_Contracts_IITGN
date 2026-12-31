import csv
import json
import re

from collections import Counter

from reconcile_register import (

    compare_dates,

    compare_governing_law,

    compare_parties,

    load_reconciliation_data,

    build_metadata_lookup
)

from finalize_reconciliation import (

    AUDIT_PATH,

    REVIEWED_PATH,

    REGISTER_CHECK_PATH
)

from extract_metadata import PRIMARY_DIR

def test_date_comparison():

    agreement = {

        "value": "2019-01-01",

        "status": "verified"
    }

    effective = {

        "value": "2019-02-01",

        "status": "verified"
    }

    assert compare_dates(

        "2019-01-01",

        agreement,

        effective

    ) == "match"

    assert compare_dates(

        "2019-02-01",

        agreement,

        effective

    ) == "match"

    assert compare_dates(

        "2020-01-01",

        agreement,

        effective

    ) == "contradiction_candidate"


def test_missing_dates():

    missing = {

        "value": None,

        "status": "insufficient_evidence"
    }

    assert compare_dates(

        "2019-01-01",

        missing,

        missing

    ) == "insufficient_evidence"

    assert compare_dates(

        "",

        missing,

        missing

    ) == "missing_register_value"

def test_governing_law():

    contract = {

        "value": "New York",

        "status": "verified"
    }

    assert compare_governing_law(

        "NY",

        contract

    ) == "match"

    assert compare_governing_law(

        "State of New York",

        contract

    ) == "match"

    assert compare_governing_law(

        "Texas",

        contract

    ) == "contradiction_candidate"

def test_party_comparison():

    contract = {

        "value": [

            "Alpha Corporation",

            "Beta LLC"
        ],

        "status": "verified"
    }

    # Reversed order and normalized suffix.
    assert compare_parties(

        "Beta LLC",

        "Alpha Corp.",

        contract

    ) == "match"

    assert compare_parties(

        "Gamma Ltd.",

        "Delta Inc.",

        contract

    ) == "contradiction_candidate"

def test_swapped_file_references():

    register, metadata, references = (
        load_reconciliation_data()
    )

    lookup = build_metadata_lookup(metadata)

    expected_mapping = {

        "AGR-9075": "doc_9159.txt",

        "AGR-8142": "doc_3617.txt"
    }

    for agreement_id, correct_file in expected_mapping.items():

        matching_rows = [

            row for row in register

            if row["AGR_ID"] == agreement_id
        ]

        assert len(matching_rows) == 1

        row = matching_rows[0]

        contract = lookup[correct_file]

        assert row["FILE_REF_NORMALIZED"] != correct_file

        assert compare_dates(

            row["AGR_DATE_NORMALIZED"],

            contract["agreement_date"],

            contract["effective_date"]

        ) == "match"

        assert compare_governing_law(

            row["GOV_LAW_NORMALIZED"],

            contract["governing_law"]

        ) == "match"

        assert compare_parties(

            row["PARTY_A_NORMALIZED"],

            row["PARTY_B_NORMALIZED"],

            contract["parties"]

        ) == "match"

def test_amendment_date():

    path = PRIMARY_DIR / "doc_3147.txt"

    text = path.read_text(
        encoding="utf-8"
    )

    normalized = " ".join(text.split())

    assert re.search(

        r"October 1, 2018.{0,100}"
        r"Second Amendment Effective Date",

        normalized,

        flags=re.IGNORECASE

    ), "Amendment evidence not found"

def test_party_alias_evidence():

    path = PRIMARY_DIR / "doc_4468.txt"

    text = path.read_text(
        encoding="utf-8"
    )

    normalized = " ".join(
        text.casefold().split()
    )

    assert "centrack international, inc." in normalized

    assert "i-on interactive, inc." in normalized

def read_csv(path):

    with path.open(

        encoding="utf-8-sig",

        newline=""

    ) as file:

        return list(csv.DictReader(file))

def test_register_record_preservation():

    register, _, _ = load_reconciliation_data()

    reviewed = read_csv(REVIEWED_PATH)

    expected = Counter(

        (

            row["AGR_ID"],

            row["FILE_REF_NORMALIZED"]

        )

        for row in register
    )

    # Each register record creates four comparisons.
    expected = Counter({

        key: count * 4

        for key, count in expected.items()

    })

    actual = Counter(

        (

            row["agreement_id"],

            row["file_ref"]

        )

        for row in reviewed
    )

    assert actual == expected

    assert len(reviewed) == len(register) * 4

def test_register_check_output():

    reviewed = read_csv(REVIEWED_PATH)

    final_rows = read_csv(REGISTER_CHECK_PATH)

    expected = {

        (

            row["agreement_id"],

            row["field"]

        )

        for row in reviewed

        if row["review_status"] == "confirmed_contradiction"
    }

    actual = {

        (

            row["agreement_id"],

            row["field"]

        )

        for row in final_rows
    }

    assert actual == expected

    assert len(actual) == len(final_rows)

    allowed_fields = {

        "date",

        "law",

        "party",

        "file"
    }

    assert all(

        row["field"] in allowed_fields

        for row in final_rows
    )

def test_reconciliation_snapshot():

    reviewed = read_csv(REVIEWED_PATH)

    distribution = Counter(

        row["review_status"]

        for row in reviewed
    )

    expected = {

        "match": 135,

        "missing_register_value": 7,

        "confirmed_contradiction": 13,

        "insufficient_evidence": 6,

        "secondary_file_reference_error": 6,

        "review_required": 1
    }

    assert dict(distribution) == expected

    assert len(reviewed) == 168

