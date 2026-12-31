import pytest

from mask import contains_blocked_sensitive_data, mask_text


def test_masks_email_and_phone():
    assert mask_text("Write to desk@example.test or call +1 (202) 555-0147") == (
        "Write to [EMAIL] or call [PHONE]"
    )


def test_masks_approved_person_names_case_insensitively():
    assert mask_text("Contact Ada Example about the file.", ["Ada Example"]) == (
        "Contact [PERSON] about the file."
    )
    assert mask_text("ADA EXAMPLE replied", ["Ada Example"]) == "[PERSON] replied"


def test_preserves_organisation_and_agreement_id():
    text = "Northwind Example Ltd reviews AGR-4169."
    assert mask_text(text, ["Ada Example"]) == text


def test_phone_detection_leaves_agreement_ids_and_bare_numeric_references():
    text = "AGR-4169; reference 1234567890; ref 202-555-01."
    assert mask_text(text) == text


def test_preserves_placeholders_and_is_idempotent():
    text = "[PERSON] [EMAIL] [PHONE]"
    assert mask_text(text) == text
    masked = mask_text("Ada Example ada@example.test", ["Ada Example"])
    assert mask_text(masked, ["Ada Example"]) == masked


def test_masks_email_and_phone_alongside_existing_placeholders():
    text = "[PERSON] desk@example.test [EMAIL] +1 (202) 555-0147 [PHONE]"
    assert mask_text(text) == "[PERSON] [EMAIL] [EMAIL] [PHONE] [PHONE]"


def test_avoids_partial_word_replacement_and_preserves_punctuation():
    text = "Xada Exampleton; Ada Example!"
    assert mask_text(text, ["Ada Example"]) == "Xada Exampleton; [PERSON]!"


def test_approved_names_can_be_configured_locally(monkeypatch):
    monkeypatch.setenv("CONTRACTS_PERSON_NAMES", "Ada Example|Rae Tester")
    assert mask_text("Ada Example and RAE TESTER") == "[PERSON] and [PERSON]"


def test_empty_and_invalid_inputs():
    assert mask_text("") == ""
    with pytest.raises(TypeError, match="text must be a str"):
        mask_text(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="text must be a str"):
        contains_blocked_sensitive_data(123)  # type: ignore[arg-type]


def test_sensitive_screening_supported_patterns():
    assert contains_blocked_sensitive_data("Account number: 123456789012")
    assert contains_blocked_sensitive_data("Bank account=123456789")
    assert contains_blocked_sensitive_data("api_key=abcDEF123456789")
    assert not contains_blocked_sensitive_data("Agreement AGR-4169 is active.")
    assert not contains_blocked_sensitive_data("Reference: 123456789012")
    assert not contains_blocked_sensitive_data("123456789012")
    assert not contains_blocked_sensitive_data("Ordinary payment clause text.")
