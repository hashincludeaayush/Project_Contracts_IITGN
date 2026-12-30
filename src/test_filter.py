from filter import (
    check_basic_eligibility,
    get_semantic_review_flags,
    validate_review_decisions
)


def test_filtering():

    profile = {
        "filename": "example.txt",
        "source_path": "contracts/example.txt",
        "sha256": "example_hash",
        "domain": "contracts",
        "file_type": "text",
        "is_empty": False,
        "decode_status": "success",
        "is_blank": False,
        "null_count": 0,
        "replacement_count": 0,
        "control_char_count": 0
    }

    # Valid text candidate
    assert check_basic_eligibility(profile) is None

    # Empty document
    result = check_basic_eligibility({
        **profile,
        "is_empty": True
    })

    assert result["status"] == "quarantined"

    amendment_profile = {
        **profile,
        "semantic_profile": {
            "amendment_indicators": {
                "amendment_indicator_count": 1
            }
        },
        "completeness_profile": {}
    }

    assert (
        "amendment_review_required"
        in get_semantic_review_flags(amendment_profile)
    )

    validation_errors = validate_review_decisions(
        [profile],
        {
            "contracts/example.txt": {
                "decision": "approve",
                "reason": "verified",
                "sha256": "0" * 64
            }
        }
    )

    assert validation_errors

    # System file
    result = check_basic_eligibility({
        **profile,
        "file_type": "system"
    })

    assert result["status"] == "excluded"

    # Different domain
    result = check_basic_eligibility({
        **profile,
        "domain": "register"
    })

    assert result["status"] == "other_domain"

    # Failed decoding
    result = check_basic_eligibility({
        **profile,
        "decode_status": "decode_failed"
    })

    assert result["status"] == "quarantined"

    print("All basic filtering tests passed.")


if __name__ == "__main__":
    test_filtering()