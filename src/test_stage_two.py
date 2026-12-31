from text_cleaner import clean_stage_two

from validate_cleaning import (
    validate_structural_cleaning
)


def main():

    # Test verified page removal

    text = (
        "Payment terms\n"
        "Page 1 of 2\n"
        "Termination terms\n"
        "Page 2 of 2"
    )

    result = clean_stage_two(text)

    assert result["audit"]["page_markers_removed"] == 2

    assert "Payment terms" in result["cleaned_text"]

    assert "Termination terms" in result["cleaned_text"]

    # Complete explicit pagination remains removable when verified.
    complete_pages = "\n".join(
        line
        for page in range(1, 4)
        for line in (
            f"Page {page} of 3",
            f"Contract terms for page {page}."
        )
    )
    result = clean_stage_two(complete_pages)
    assert result["audit"]["page_markers_removed"] == 3
    assert result["audit"]["unverified_page_markers"] == 0

    # Test inconsistent page markers

    text = (
        "Agreement\n"
        "Page 1 of 3\n"
        "Terms\n"
        "Page 3 of 3"
    )

    result = clean_stage_two(text)

    assert result["audit"]["page_markers_removed"] == 0
    assert result["audit"]["unverified_page_markers"] == 2

    inconsistent_pages = (
        "Agreement\n"
        "Page 1 of 2\n"
        "Terms\n"
        "Page 2 of 3"
    )
    result = clean_stage_two(inconsistent_pages)
    assert result["audit"]["page_markers_removed"] == 0

    # doc_4861 has one verified standalone marker between explicit pages.
    mixed_pages = (
        "Page 1 of 14\n"
        "Payment is due on the following\n"
        "Page 1\n"
        "business day after receipt.\n"
        + "\n".join(
            f"Page {page} of 14"
            for page in range(2, 15)
        )
    )
    result = clean_stage_two(
        mixed_pages,
        filename="doc_4861.txt"
    )
    assert result["audit"]["page_candidates"] == 15
    assert result["audit"]["page_markers_removed"] == 15
    assert result["audit"]["unverified_page_markers"] == 0
    assert "following\nbusiness day" in result["cleaned_text"]

    unrelated_mixed_pages = clean_stage_two(
        mixed_pages,
        filename="doc_1707.txt"
    )
    assert unrelated_mixed_pages["audit"][
        "page_markers_removed"
    ] == 14
    assert unrelated_mixed_pages["audit"][
        "unverified_page_markers"
    ] == 1
    assert "Page 1\n" in unrelated_mixed_pages["cleaned_text"]

    # Test repeated attribution removal

    source = "Source: Company, 8-K, 1/1/2020"

    text = (
        f"Agreement\n{source}\n"
        f"Payment terms\n{source}\n"
        f"Termination\n{source}"
    )

    result = clean_stage_two(text)

    assert result["cleaned_text"].count(source) == 1

    assert result["audit"]["source_lines_removed"] == 2

    for filing_type in ("10-12G", "10-K405"):
        source = (
            f"Source: Company, {filing_type}, 1/1/2020"
        )
        result = clean_stage_two(
            f"Agreement\n{source}\nTerms\n{source}"
        )
        assert result["audit"]["source_candidates"] == 2
        assert result["audit"]["source_lines_removed"] == 1
        assert result["cleaned_text"].count(source) == 1

    # Keep the first allowlisted header byte-for-byte; remove repeats.
    approved_header = (
        "HOSTING AGREEMENT\n"
        "Payment terms\n"
        "  hosting    agreement \n"
        "Termination terms"
    )
    result = clean_stage_two(
        approved_header,
        filename="doc_1697.txt"
    )
    assert result["audit"]["running_headers_removed"] == 1
    assert result["cleaned_text"].startswith("HOSTING AGREEMENT\n")
    assert "  hosting    agreement " not in result["cleaned_text"]

    confidential_header = (
        "PUROLATOR / PARCELWAY TRANSPORTATION AGREEMENT CONFIDENTIAL\n"
        "Terms\n"
        "PUROLATOR / PARCELWAY TRANSPORTATION AGREEMENT CONFIDENTIAL"
    )
    result = clean_stage_two(
        confidential_header,
        filename="doc_2200.txt"
    )
    assert result["audit"]["running_headers_removed"] == 1
    assert result["cleaned_text"].count("CONFIDENTIAL") == 1

    # The allowlist must not affect matching text in other documents.
    unknown_document = (
        "HOSTING AGREEMENT\n"
        "Payment terms\n"
        "HOSTING AGREEMENT"
    )
    result = clean_stage_two(
        unknown_document,
        filename="unknown.txt"
    )
    assert result["audit"]["running_headers_removed"] == 0
    assert result["cleaned_text"] == unknown_document

    # Test repeated legal text preservation

    text = (
        "Payment shall be made within 30 days.\n"
        "Payment shall be made within 30 days."
    )

    result = clean_stage_two(text)

    assert result["cleaned_text"] == text

    # Test blank line normalization

    text = "Agreement\n\n\n\n\nTermination"

    result = clean_stage_two(text)

    assert result["cleaned_text"] == (
        "Agreement\n\n\nTermination"
    )

    # Test structural content preservation

    text = (
        "Payment: USD 50,000 [***]\n"
        "Page 1 of 2\n"
        "Notice period: 60 days\n"
        "Page 2 of 2"
    )

    result = clean_stage_two(text)

    validation = validate_structural_cleaning(
        text,
        result["cleaned_text"],
        result["audit"]["removed_lines"]
    )

    assert validation["is_valid"]

    # Test idempotency

    second_result = clean_stage_two(
        result["cleaned_text"]
    )

    assert (
        second_result["cleaned_text"]
        == result["cleaned_text"]
    )

    print("All Stage 2 cleaning tests passed.")


if __name__ == "__main__":
    main()