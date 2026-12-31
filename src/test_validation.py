from validate_cleaning import (
    validate_cleaned_document
)
from text_cleaner import clean_stage_one, clean_stage_two


def test_validate_rejects_unauthorized_substitution():
    result = validate_cleaned_document(
        "This party shall pay USD 500.",
        "This party shall sue USD 500.",
        stage="stage_one"
    )

    assert not result["is_valid"]
    assert any(
        "cannot be reproduced" in error
        for error in result["errors"]
    )


def test_validate_accepts_reproducible_stage_one_cleaning():
    original = "Buyer &amp; Seller\r\nPrice: USD 500 [***]"
    cleaned = clean_stage_one(original)["cleaned_text"]

    result = validate_cleaned_document(
        original,
        cleaned,
        stage="stage_one"
    )

    assert result["is_valid"]


def test_validate_accepts_approved_stage_two_page_removal():
    original = (
        "The payment terms remain in effect.\n"
        "Page 1 of 2\n"
        "The termination terms remain in effect.\n"
        "Page 2 of 2"
    )
    cleaned = clean_stage_two(original)["cleaned_text"]

    result = validate_cleaned_document(
        original,
        cleaned,
        stage="stage_two"
    )

    assert result["is_valid"]
    assert "payment terms" in cleaned.casefold()
    assert "termination terms" in cleaned.casefold()


def test_stage_two_replay_preserves_signature_table_and_contract_terms():
    original = (
        "The party shall not waive any rights.\n"
        "Item | Amount\n"
        "Payment | USD 500\n"
        "IN WITNESS WHEREOF, the parties execute this Agreement."
    )
    cleaned = clean_stage_two(original)["cleaned_text"]

    result = validate_cleaned_document(
        original,
        cleaned,
        stage="stage_two"
    )

    assert result["is_valid"]
    assert "The party shall not waive any rights." in cleaned
    assert "Payment | USD 500" in cleaned
    assert "IN WITNESS WHEREOF" in cleaned


def test_stage_replay_rejects_unauthorized_addition_and_deletion():
    original = "The party shall pay USD 500 on 12/31/2026."

    for changed in (
        "The party shall pay USD 500 and interest on 12/31/2026.",
        "The party shall pay on 12/31/2026."
    ):
        result = validate_cleaned_document(
            original,
            changed,
            stage="stage_one"
        )
        assert not result["is_valid"]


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

    # A large unrecorded reduction is invalid, even when it also warns.
    result = validate_cleaned_document(
        "Agreement " * 100,
        "Agreement"
    )

    assert not result["is_valid"]
    assert len(result["warnings"]) > 0

    print("All cleaning validation tests passed.")


if __name__ == "__main__":
    main()