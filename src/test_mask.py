import pytest

from mask import contains_blocked_sensitive_data, mask_text


def test_masks_email_and_phone():
    assert mask_text("Write to desk@example.test or call +1 (202) 555-0147") == (
        "Write to [EMAIL] or call [PHONE]"
    )


@pytest.mark.parametrize("digits", [10, 15, 16, 18])
def test_masks_acceptance_length_phone_like_runs(digits):
    number = "7" * digits
    assert mask_text(f"Call {number} now") == "Call [PHONE] now"


def test_masks_supported_compact_separated_indian_and_country_code_formats():
    text = (
        "9876543210; +91 98765 43210; 91-98765-43210; "
        "98-76543-21098; +1 (202) 555-0147"
    )
    assert mask_text(text) == "[PHONE]; [PHONE]; [PHONE]; [PHONE]; [PHONE]"


def test_phone_masking_preserves_identifiers_dates_and_labeled_references():
    text = (
        "AGR-12345; AGR-123456789012; REF-12345; 2025-01-02; "
        "12345; reference 9876543210; case number 9876543210; "
        "invoice 9876543210; ID: 9876543210"
    )
    assert mask_text(text) == (
        "AGR-12345; AGR-123456789012; REF-12345; 2025-01-02; "
        "12345; reference [PHONE]; case number [PHONE]; "
        "invoice [PHONE]; ID: [PHONE]"
    )


def test_masks_approved_person_names_case_insensitively():
    assert mask_text("Contact Ada Example about the file.", ["Ada Example"]) == (
        "Contact [PERSON] about the file."
    )
    assert mask_text("ADA EXAMPLE replied", ["Ada Example"]) == "[PERSON] replied"


def test_preserves_organisation_and_agreement_id():
    text = "Northwind Example Ltd reviews AGR-4169."
    assert mask_text(text, ["Ada Example"]) == text


def test_acceptance_checker_equivalent_finds_no_synthetic_phone_after_masking():
    import re

    text = mask_text("reference 9876543210 and call 123456789012345678")
    found = re.findall(r"\d(?:[ \-]?\d){9,17}", text)
    assert found == []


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


def test_masks_initials_headers_and_signature_blocks(monkeypatch):
    monkeypatch.setenv("CONTRACTS_PERSON_NAMES", "Ada Example|Rae Tester|D.T.|R.D.")
    text = (
        "From: A.E. <ada@example.test>\n"
        "Regards,\nRae Tester\nD.T. / r d"
    )
    assert mask_text(text) == (
        "From: [PERSON] <[EMAIL]>\n"
        "Regards,\n[PERSON]\n[PERSON] / [PERSON]"
    )


def test_protected_legal_entities_are_preserved(monkeypatch):
    monkeypatch.setenv("CONTRACTS_PERSON_NAMES", "Ada Example")
    monkeypatch.setenv("CONTRACTS_PROTECTED_ENTITIES", "Ada Example Holdings Ltd")
    text = "Ada Example Holdings Ltd signed; Ada Example called."
    assert mask_text(text) == "Ada Example Holdings Ltd signed; [PERSON] called."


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
