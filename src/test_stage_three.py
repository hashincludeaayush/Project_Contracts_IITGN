import hashlib

from text_cleaner import (
    detect_broken_word_occurrences,
    repair_verified_broken_words,
    detect_hard_wrap_occurrences,
    repair_verified_hard_wraps,
)
from validate_cleaning import validate_stage_three


def build_stage_three(text, filename="doc_7140.txt"):

    broken = repair_verified_broken_words(
        text,
        filename
    )
    hard_wrap = repair_verified_hard_wraps(
        broken["cleaned_text"],
        filename
    )
    records = broken["repairs"] + hard_wrap["repairs"]
    stage_two_hash = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()
    identity = {
        "filename": filename,
        "source_path": (
            "partner_desk_handover/contracts/" + filename
        ),
        "raw_sha256": "a" * 64,
        "stage_two_sha256": stage_two_hash
    }
    validation = validate_stage_three(
        text,
        hard_wrap["cleaned_text"],
        records,
        expected_identity=identity,
        output_identity=dict(identity)
    )

    return broken, hard_wrap, records, validation, identity


def test_ordinary_and_uppercase_broken_words():

    text = "Agre-\nement and LIABI-\nLITY."
    broken = repair_verified_broken_words(
        text,
        "doc_7140.txt"
    )

    assert broken["cleaned_text"] == "Agreement and LIABILITY."
    assert len(broken["repairs"]) == 2
    assert all(
        edit["verification_status"] == "verified"
        for edit in broken["repairs"]
    )
    assert all(
        edit["original_text"] == text[edit["start"]:edit["end"]]
        for edit in broken["repairs"]
    )


def test_intentional_and_ambiguous_words_are_preserved():

    text = (
        "non-\nexclusive, third-\nparty, cross-\nreference, "
        "and reason-\nbly."
    )
    broken = repair_verified_broken_words(
        text,
        "doc_7140.txt"
    )

    assert broken["cleaned_text"] == text
    assert not broken["repairs"]
    assert len(broken["unresolved"]) == 4


def test_hard_wrap_join_and_paragraph_boundary():

    text = (
        "The agreement provides for payment to be made in "
        "installments on\n    each anniversary date of the effective term.\n\n"
        "A separate paragraph begins here."
    )
    candidates = detect_hard_wrap_occurrences(text)
    repaired = repair_verified_hard_wraps(text, "doc_7140.txt")

    assert len(candidates) == 1
    assert len(repaired["repairs"]) == 1
    assert (
        "installments on each anniversary date"
        in repaired["cleaned_text"]
    )
    assert "\n\nA separate paragraph begins here." in (
        repaired["cleaned_text"]
    )


def test_section_signature_and_table_boundaries_are_preserved():

    texts = [
        "SECTION 4 PAYMENT OBLIGATIONS CONTINUE THROUGHOUT THE TERM\n"
        "    unless amended in writing.",
        "IN WITNESS WHEREOF, the parties have executed this Agreement\n"
        "    by their duly authorized representatives.",
        "The following table summarizes all financial obligations | USD and other\n"
        "    amounts are listed below."
    ]

    for text in texts:
        result = repair_verified_hard_wraps(
            text,
            "doc_7140.txt"
        )
        assert result["cleaned_text"] == text
        assert not result["repairs"]
        assert result["unresolved"]


def test_dates_numbers_negations_redactions_and_provenance_validate():

    text = (
        "LIABI-\nLITY: USD 50,000 on 12/31/2026. "
        "The party shall not waive [***] rights."
    )
    broken, hard_wrap, records, validation, identity = (
        build_stage_three(text)
    )

    assert broken["cleaned_text"].startswith("LIABILITY:")
    assert validation["is_valid"]
    assert validation["edits_replayed"]
    assert identity["raw_sha256"] == "a" * 64


def test_invalid_edit_evidence_is_rejected():

    text = "Agre-\nement"
    broken = repair_verified_broken_words(
        text,
        "doc_7140.txt"
    )
    edit = dict(broken["repairs"][0])
    edit["original_text"] = "Agreement"
    identity = {
        "filename": "doc_7140.txt",
        "source_path": "partner_desk_handover/contracts/doc_7140.txt",
        "raw_sha256": "a" * 64,
        "stage_two_sha256": hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()
    }
    validation = validate_stage_three(
        text,
        broken["cleaned_text"],
        [edit],
        identity,
        dict(identity)
    )

    assert not validation["is_valid"]
    assert any(
        "evidence mismatch" in error
        for error in validation["errors"]
    )


def test_unrecorded_changes_are_rejected():

    text = "Payment shall remain due."
    identity = {
        "filename": "doc_7140.txt",
        "source_path": "partner_desk_handover/contracts/doc_7140.txt",
        "raw_sha256": "a" * 64,
        "stage_two_sha256": hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()
    }
    validation = validate_stage_three(
        text,
        "Payment shall remain overdue.",
        [],
        identity,
        dict(identity)
    )

    assert not validation["is_valid"]
    assert "cleaned output contains unrecorded text changes" in (
        validation["errors"]
    )


def test_hard_wrap_edit_must_match_an_approved_candidate():

    text = (
        "SECTION 4 PAYMENT OBLIGATIONS CONTINUE THROUGHOUT THE TERM\n"
        "    unless amended in writing."
    )
    candidate = detect_hard_wrap_occurrences(text)[0]
    invalid_edit = {
        "filename": "doc_7140.txt",
        "stage": "hard_wrap",
        "original_text": candidate["original_text"],
        "replacement_text": " ",
        "start": candidate["start"],
        "end": candidate["end"],
        "reason": "fabricated approval",
        "verification_status": "verified"
    }
    identity = {
        "filename": "doc_7140.txt",
        "source_path": "partner_desk_handover/contracts/doc_7140.txt",
        "raw_sha256": "a" * 64,
        "stage_two_sha256": hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()
    }
    output = (
        text[:invalid_edit["start"]]
        + " "
        + text[invalid_edit["end"]:]
    )
    validation = validate_stage_three(
        text,
        output,
        [invalid_edit],
        identity,
        dict(identity)
    )

    assert not validation["is_valid"]
    assert any(
        "not an approved continuation candidate" in error
        for error in validation["errors"]
    )


def test_detected_broken_word_spans_preserve_exact_evidence():

    # These are exact categories manually reviewed in the Stage 2 corpus.
    examples = {
        "doc_7140.txt": (
            "Agre-\nement and reason-\nbly"
        ),
        "doc_8527.txt": "identif-\nied",
        "doc_9132.txt": "Franchi-\nsor"
    }

    for filename, text in examples.items():
        candidates = detect_broken_word_occurrences(text)
        assert candidates
        assert all(
            candidate["original_text"]
            == text[candidate["start"]:candidate["end"]]
            for candidate in candidates
        )


def main():

    test_ordinary_and_uppercase_broken_words()
    test_intentional_and_ambiguous_words_are_preserved()
    test_hard_wrap_join_and_paragraph_boundary()
    test_section_signature_and_table_boundaries_are_preserved()
    test_dates_numbers_negations_redactions_and_provenance_validate()
    test_invalid_edit_evidence_is_rejected()
    test_unrecorded_changes_are_rejected()
    test_hard_wrap_edit_must_match_an_approved_candidate()
    test_detected_broken_word_spans_preserve_exact_evidence()

    print("All Stage 3 tests passed.")


if __name__ == "__main__":
    main()
