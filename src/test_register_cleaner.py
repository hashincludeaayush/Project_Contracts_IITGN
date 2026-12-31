from register_profiling import EXPECTED_COLUMNS

from register_cleaner import (
    clean_register,
    NORMALIZED_FIELDS,
    normalize_annual_value_details,
    validate_register_cleaning,
)
from register_cleaner import (
    normalize_date,
    normalize_governing_law,
    normalize_file_reference,
    normalize_annual_value
)
from ingest import HANDOVER, ingest
from register_profiling import (
    decode_register,
    detect_delimiter,
    find_register_file,
    parse_register,
)


def _sample_record():
    record = {
        column: ""
        for column in EXPECTED_COLUMNS
    }
    record.update({
        "AGR_ID": "TEST-001",
        "PARTY_A": "Party A",
        "PARTY_B": "Party B",
        "AGR_DATE": "20th January 2020",
        "GOV_LAW": "NY",
        "ANNUAL_VALUE_INR_LAKH": "Rs. 5 L",
        "FILE_REF": "doc_9525",
        "_source_row": 5
    })
    return record


def test_annual_values_normalize_according_to_unit_evidence():
    cases = {
        "Rs 240 L": ("240", "24000000", "explicit_lakhs"),
        "Rs 36 L": ("36", "3600000", "explicit_lakhs"),
        "48": ("48", "4800000", "column_unit_assumed_lakhs"),
        "310.00": ("310", "31000000", "column_unit_assumed_lakhs"),
        "18,000,000": ("180", "18000000", "inferred_inr"),
        "2,400,000": ("24", "2400000", "inferred_inr"),
        "800,000": ("8", "800000", "inferred_inr"),
        "15,000,000": ("150", "15000000", "inferred_inr"),
        "7,200,000": ("72", "7200000", "inferred_inr"),
        "12,000,000": ("120", "12000000", "inferred_inr"),
        "9,600,000": ("96", "9600000", "inferred_inr"),
        "42,000,000": ("420", "42000000", "inferred_inr"),
        "3,000,000": ("30", "3000000", "inferred_inr"),
        "5,00,000 rupees": ("5", "500000", "explicit_rupees"),
        "1.25": ("1.25", "125000", "column_unit_assumed_lakhs"),
        "12.50 Lakhs": ("12.5", "1250000", "explicit_lakhs")
    }

    for raw_value, expected in cases.items():
        assert normalize_annual_value_details(raw_value) == expected


def test_annual_value_units_flag_unsupported_scales_and_formats():
    assert normalize_annual_value_details("2000000") == (
        None,
        None,
        "ambiguous_unit"
    )
    assert normalize_annual_value_details("1,000,000") == (
        None,
        None,
        "ambiguous_unit"
    )
    assert normalize_annual_value_details("Rs 500000") == (
        None,
        None,
        "ambiguous_unit"
    )
    assert normalize_annual_value_details("12,34,5678") == (
        None,
        None,
        "invalid_format"
    )
    assert normalize_annual_value_details("not captured") == (
        None,
        None,
        "missing"
    )
    assert normalize_annual_value_details("n/a") == (
        None,
        None,
        "missing"
    )


def test_explicit_lakh_conversion_is_not_applied_twice():
    normalized_lakhs, normalized_inr, status = (
        normalize_annual_value_details("Rs. 5 L")
    )
    assert (normalized_lakhs, normalized_inr, status) == (
        "5",
        "500000",
        "explicit_lakhs"
    )


def test_register_validator_recomputes_all_normalized_fields():
    original = _sample_record()
    cleaned = clean_register([original])
    assert validate_register_cleaning([original], cleaned)["is_valid"]

    for field in NORMALIZED_FIELDS:
        corrupted = [dict(cleaned[0])]
        corrupted[0][field] = "incorrect"
        result = validate_register_cleaning([original], corrupted)
        assert not result["is_valid"], field
        assert any(
            field in error
            for error in result["errors"]
        ), field


def test_register_validator_rejects_missing_and_unexpected_columns():
    original = _sample_record()
    cleaned = clean_register([original])

    missing = [dict(cleaned[0])]
    del missing[0]["ANNUAL_VALUE_NORMALIZED_INR"]
    assert not validate_register_cleaning([original], missing)["is_valid"]

    unexpected = [dict(cleaned[0], EXTRA_FIELD="unexpected")]
    assert not validate_register_cleaning(
        [original],
        unexpected
    )["is_valid"]


def test_register_validator_preserves_all_original_rows_and_claims():
    register = find_register_file(ingest(HANDOVER))
    text, _ = decode_register(register["raw_bytes"])
    parsed = parse_register(text, detect_delimiter(text))
    original = parsed["records"]
    cleaned = clean_register(original)
    validation = validate_register_cleaning(original, cleaned)

    assert parsed["declared_count"] == 42
    assert validation["is_valid"]
    assert validation["original_records"] == 42
    assert sum(
        record["ANNUAL_VALUE_STATUS"] == "column_unit_assumed_lakhs"
        for record in cleaned
    ) == 27
    assert sum(
        record["ANNUAL_VALUE_STATUS"] == "explicit_lakhs"
        for record in cleaned
    ) == 5
    assert sum(
        record["ANNUAL_VALUE_STATUS"] == "inferred_inr"
        for record in cleaned
    ) == 10
    assert all(record["ANNUAL_VALUE_UNIT"] == "INR" for record in cleaned)
    assert all(
        record["ANNUAL_VALUE_NORMALIZED_INR"] is not None
        for record in cleaned
    )


def main():

    assert normalize_date(
        "20th January 2020"
    )[0] == "2020-01-20"

    assert normalize_date(
        "not captured"
    )[0] is None

    assert normalize_date(
        "05/06/2020"
    )[1] == "ambiguous_numeric_date"

    assert normalize_governing_law(
        "NY"
    )[0] == "New York"

    assert normalize_governing_law("CA")[0] == "California"

    assert normalize_governing_law("DE")[0] == "Delaware"

    assert normalize_governing_law("IL")[0] == "Illinois"

    assert normalize_file_reference(
        "doc_9525"
    )[0] == "doc_9525.txt"

    assert normalize_annual_value(
        "Rs 25 L"
    )[0] == "25"

    assert normalize_annual_value(
        "9,600,000"
    )[0] == "96"

    records = [{
    **{
        column: ""
        for column in EXPECTED_COLUMNS
    },

    "AGR_ID": "TEST-001",
    "AGR_DATE": "20th January 2020",
    "FILE_REF": "doc_9525",
    "_source_row": 5
    }]

    cleaned = clean_register(records)

    validation = validate_register_cleaning(
    records,
    cleaned
    )

    assert validation["is_valid"]

    assert cleaned[0]["AGR_DATE"] == (
    "20th January 2020"
    )

    assert cleaned[0]["AGR_DATE_NORMALIZED"] == (
    "2020-01-20"
    )

    assert cleaned[0]["FILE_REF"] == "doc_9525"

    assert cleaned[0]["FILE_REF_NORMALIZED"] == (
    "doc_9525.txt"
    )

# Check accidental modification is detected

    changed = [cleaned[0].copy()]

    changed[0]["AGR_DATE"] = "2020-01-20"

    validation = validate_register_cleaning(
    records,
    changed
    )

    assert not validation["is_valid"]

    print("All register cleaning tests passed.")


if __name__ == "__main__":
    main()