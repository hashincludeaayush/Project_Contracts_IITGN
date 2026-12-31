from register_profiling import EXPECTED_COLUMNS

from register_cleaner import (
    clean_register,
    validate_register_cleaning
)
from register_cleaner import (
    normalize_date,
    normalize_governing_law,
    normalize_file_reference,
    normalize_annual_value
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
    )[0] == "9600000"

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