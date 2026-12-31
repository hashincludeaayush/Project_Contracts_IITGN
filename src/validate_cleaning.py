import hashlib
import re

from text_cleaner import (
    VERIFIED_BROKEN_WORDS,
    clean_stage_one,
    clean_stage_two,
    detect_hard_wrap_occurrences
)


def calculate_validation_statistics(text):

    return {
        "character_count": len(text),

        "word_count": len(text.split()),

        "line_count": len(text.splitlines()),

        "replacement_count": text.count("\ufffd"),

        "null_count": text.count("\x00"),

        "redaction_count": text.count("[***]"),

        "is_blank": not bool(text.strip())
    }

def validate_cleaned_document(
    original_text,
    cleaned_text,
    stage=None,
    filename=None
):

    before = calculate_validation_statistics(
        original_text
    )

    after = calculate_validation_statistics(
        cleaned_text
    )

    errors = []
    warnings = []

    if stage is None:
        replayed_text = clean_stage_one(original_text)["cleaned_text"]
    elif stage == "stage_one":
        replayed_text = clean_stage_one(original_text)["cleaned_text"]
    elif stage == "stage_two":
        replayed_text = clean_stage_two(
            original_text,
            filename=filename
        )["cleaned_text"]
    else:
        replayed_text = None
        errors.append(f"Unsupported cleaning stage: {stage}")

    if (
        replayed_text is not None
        and replayed_text != cleaned_text
    ):
        errors.append(
            "Cleaned output cannot be reproduced by the approved "
            "cleaning stage"
        )

    # Check blank output
    if after["is_blank"]:

        errors.append(
            "Cleaned document is blank"
        )

    # Check introduced replacement characters
    if (
        after["replacement_count"]
        > before["replacement_count"]
    ):

        errors.append(
            "Cleaning introduced replacement characters"
        )

    # Check introduced null characters
    if (
        after["null_count"]
        > before["null_count"]
    ):

        errors.append(
            "Cleaning introduced null characters"
        )

    # Check preservation of literal redactions
    if (
        after["redaction_count"]
        < before["redaction_count"]
    ):

        errors.append(
            "Cleaning removed redaction markers"
        )

    # Calculate character reduction
    character_reduction = (
        before["character_count"]
        - after["character_count"]
    )

    reduction_pct = 0

    if before["character_count"] > 0:

        reduction_pct = (
            character_reduction
            / before["character_count"]
        ) * 100

    # Large reduction requires investigation
    if reduction_pct > 30:

        warnings.append(
            "Character reduction exceeds 30%"
        )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "before": before,
        "after": after,
        "character_reduction_pct": round(
            reduction_pct, 2
        )
    }

def validate_structural_cleaning(
    original_text,
    cleaned_text,
    removed_lines
):

    removed_positions = {
        item["line_number"]
        for item in removed_lines
    }

    expected_lines = [
        line
        for line_number, line in enumerate(
            original_text.split("\n"),
            start=1
        )
        if (
            line_number not in removed_positions
            and line.strip()
        )
    ]

    actual_lines = [
        line
        for line in cleaned_text.split("\n")
        if line.strip()
    ]

    return {
        "is_valid": expected_lines == actual_lines,

        "expected_content_lines": len(
            expected_lines
        ),

        "actual_content_lines": len(
            actual_lines
        )
    }


_STAGE_THREE_BROKEN_WORD = re.compile(
    r"(?P<left>[^\W\d_]+)-(?P<line_break>\r?\n)"
    r"(?P<right>[^\W\d_]+)",
    re.UNICODE
)
_STAGE_THREE_HARD_WRAP = re.compile(
    r"[ \t]*\r?\n[ \t]*"
)
_STAGE_THREE_NUMBERS = re.compile(
    r"(?<!\w)-?\d[\d,]*(?:\.\d+)?%?(?!\w)"
)
_STAGE_THREE_CURRENCIES = re.compile(
    r"[$€£₹]|\b(?:USD|EUR|GBP|INR|CAD|AUD)\b",
    re.IGNORECASE
)
_STAGE_THREE_REDACTIONS = re.compile(r"\[\*+\]")
_STAGE_THREE_LEGAL_TERMS = re.compile(
    r"\b(?:shall|may|must|will|should|not|no|never|"
    r"neither|nor|without|unless|except|subject|provided|"
    r"indemnify|liability|terminate|amendment)\b",
    re.IGNORECASE
)


def _replay_stage_three_edits(
    text,
    edits,
    stage,
    errors,
    filename=None,
    approved_hard_wraps=None
):

    ordered = sorted(
        edits,
        key=lambda edit: (
            edit.get("start", -1),
            edit.get("end", -1)
        )
    )
    previous_end = -1

    for edit in ordered:

        start = edit.get("start")
        end = edit.get("end")

        if edit.get("stage") != stage:
            errors.append(f"{stage}: transformation stage mismatch")
            return None

        if (
            filename is not None
            and edit.get("filename") != filename
        ):
            errors.append(f"{stage}: document filename mismatch")
            return None

        if not edit.get("reason"):
            errors.append(f"{stage}: missing transformation reason")
            return None

        if (
            not isinstance(start, int)
            or not isinstance(end, int)
            or start < 0
            or end < start
            or end > len(text)
        ):
            errors.append(f"{stage}: invalid edit positions")
            return None

        if start < previous_end:
            errors.append(f"{stage}: overlapping edit positions")
            return None

        if text[start:end] != edit.get("original_text"):
            errors.append(f"{stage}: original-text evidence mismatch")
            return None

        if edit.get("verification_status") != "verified":
            errors.append(f"{stage}: edit lacks verified status")
            return None

        original = edit["original_text"]
        replacement = edit.get("replacement_text")

        if stage == "broken_word":

            match = _STAGE_THREE_BROKEN_WORD.fullmatch(original)

            if (
                match is None
                or replacement
                != match.group("left") + match.group("right")
            ):
                errors.append(
                    "broken_word: edit is not only the approved "
                    "line-break hyphen removal"
                )
                return None

            approved_words = VERIFIED_BROKEN_WORDS.get(
                filename,
                set()
            )

            if (
                replacement.casefold()
                not in approved_words
            ):
                errors.append(
                    "broken_word: replacement is not "
                    "approved for this document"
                )
                return None

        elif stage == "hard_wrap":

            if (
                _STAGE_THREE_HARD_WRAP.fullmatch(original) is None
                or replacement != " "
            ):
                errors.append(
                    "hard_wrap: edit changes content beyond "
                    "the line break and indentation"
                )
                return None

            if (
                approved_hard_wraps is None
                or (
                    start,
                    end,
                    original
                ) not in approved_hard_wraps
            ):
                errors.append(
                    "hard_wrap: edit is not an approved "
                    "continuation candidate"
                )
                return None

        previous_end = end

    result = text

    for edit in reversed(ordered):
        result = (
            result[:edit["start"]]
            + edit["replacement_text"]
            + result[edit["end"]:]
        )

    return result


def validate_stage_three(
    stage_two_text,
    cleaned_text,
    transformation_records,
    expected_identity=None,
    output_identity=None
):

    errors = []
    records = list(transformation_records)
    broken_edits = [
        edit for edit in records
        if edit.get("stage") == "broken_word"
    ]
    hard_wrap_edits = [
        edit for edit in records
        if edit.get("stage") == "hard_wrap"
    ]

    if len(records) != len(broken_edits) + len(hard_wrap_edits):
        errors.append("unknown transformation stage")

    after_broken = _replay_stage_three_edits(
        stage_two_text,
        broken_edits,
        "broken_word",
        errors,
        (expected_identity or {}).get("filename")
    )

    replayed = None

    if after_broken is not None:

        approved_hard_wraps = {
            (
                candidate["start"],
                candidate["end"],
                candidate["original_text"]
            )
            for candidate in detect_hard_wrap_occurrences(
                after_broken
            )
            if candidate["verification_status"] == "verified"
        }

        replayed = _replay_stage_three_edits(
            after_broken,
            hard_wrap_edits,
            "hard_wrap",
            errors,
            (expected_identity or {}).get("filename"),
            approved_hard_wraps
        )

    if replayed is not None and replayed != cleaned_text:
        errors.append("cleaned output contains unrecorded text changes")

    if after_broken is not None and replayed is not None:

        if (
            re.sub(r"\s+", "", after_broken)
            != re.sub(r"\s+", "", replayed)
        ):
            errors.append(
                "hard-wrap transformations changed substantive characters"
            )

        if (
            _STAGE_THREE_LEGAL_TERMS.findall(after_broken)
            != _STAGE_THREE_LEGAL_TERMS.findall(replayed)
        ):
            errors.append(
                "hard-wrap transformations changed legal terms or negations"
            )

    before_stats = calculate_validation_statistics(stage_two_text)
    after_stats = calculate_validation_statistics(cleaned_text)

    if after_stats["is_blank"]:
        errors.append("Stage 3 output is blank")

    if after_stats["replacement_count"] > before_stats["replacement_count"]:
        errors.append("Stage 3 introduced replacement characters")

    if after_stats["null_count"] > before_stats["null_count"]:
        errors.append("Stage 3 introduced null characters")

    if (
        _STAGE_THREE_REDACTIONS.findall(stage_two_text)
        != _STAGE_THREE_REDACTIONS.findall(cleaned_text)
    ):
        errors.append("Stage 3 changed redaction markers")

    if (
        _STAGE_THREE_NUMBERS.findall(stage_two_text)
        != _STAGE_THREE_NUMBERS.findall(cleaned_text)
    ):
        errors.append("Stage 3 changed numerical values")

    if (
        _STAGE_THREE_CURRENCIES.findall(stage_two_text)
        != _STAGE_THREE_CURRENCIES.findall(cleaned_text)
    ):
        errors.append("Stage 3 changed currency markers")

    if after_broken is not None and (
        _STAGE_THREE_LEGAL_TERMS.findall(after_broken)
        != _STAGE_THREE_LEGAL_TERMS.findall(cleaned_text)
    ):
        errors.append("Stage 3 changed legal terms or negations")

    if (
        expected_identity is not None
        or output_identity is not None
    ):
        if (
            not isinstance(expected_identity, dict)
            or not isinstance(output_identity, dict)
        ):
            errors.append("document identity/provenance is missing")
        else:
            identity_fields = (
                "filename",
                "source_path",
                "raw_sha256",
                "stage_two_sha256"
            )

            for field in identity_fields:
                if expected_identity.get(field) != output_identity.get(field):
                    errors.append(
                        f"document identity/provenance changed: {field}"
                    )

            source_path = expected_identity.get("source_path")
            raw_sha256 = expected_identity.get("raw_sha256")

            if not isinstance(source_path, str) or not source_path:
                errors.append("document source path is missing")

            if (
                not isinstance(raw_sha256, str)
                or re.fullmatch(r"[0-9a-fA-F]{64}", raw_sha256) is None
            ):
                errors.append("document raw SHA-256 is invalid")

            stage_two_hash = hashlib.sha256(
                stage_two_text.encode("utf-8")
            ).hexdigest()

            if expected_identity.get("stage_two_sha256") != stage_two_hash:
                errors.append(
                    "stage-two SHA-256 does not match input text"
                )

    return {
        "is_valid": not errors,
        "errors": errors,
        "edits_replayed": replayed is not None,
        "edit_count": len(records),
        "stage_two_character_count": len(stage_two_text),
        "stage_three_character_count": len(cleaned_text),
        "stage_two_sha256": hashlib.sha256(
            stage_two_text.encode("utf-8")
        ).hexdigest()
    }