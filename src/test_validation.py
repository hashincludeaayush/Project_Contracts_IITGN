from validate_cleaning import (
    validate_cleaned_document
)


def main():

    # Valid cleaning
    result = validate_cleaned_document(
        "Agreement\r\nPayment [***]",
        "Agreement\nPayment [***]"
    )

    assert result["is_valid"]

    # Blank document
    result = validate_cleaned_document(
        "Legal Agreement",
        ""
    )

    assert not result["is_valid"]

    # Redaction removed
    result = validate_cleaned_document(
        "Payment: [***]",
        "Payment:"
    )

    assert not result["is_valid"]

    # Replacement character introduced
    result = validate_cleaned_document(
        "Legal Agreement",
        "Legal \ufffd Agreement"
    )

    assert not result["is_valid"]

    # Null character introduced
    result = validate_cleaned_document(
        "Agreement",
        "Agreement\x00"
    )

    assert not result["is_valid"]

    # Large reduction is a warning
    result = validate_cleaned_document(
        "Agreement " * 100,
        "Agreement"
    )

    assert result["is_valid"]
    assert len(result["warnings"]) > 0

    print("All cleaning validation tests passed.")


if __name__ == "__main__":
    main()