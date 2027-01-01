from zipfile import ZipFile

import pytest

try:
    from src.verify import verify_citation
except ImportError:
    from verify import verify_citation


@pytest.fixture
def source_archive(tmp_path):
    archive_path = tmp_path / "handover.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "partner_desk_handover/contracts/doc_1001.txt",
            "First party shall provide written notice within thirty calendar days. "
            "The terms of this agreement remain in full force and effect.",
        )
        archive.writestr(
            "partner_desk_handover/contracts/doc_2002.txt",
            "Second party shall provide written notice within forty calendar days. "
            "The terms of this agreement remain in full force and effect.",
        )
    return archive_path


def test_verifies_quote_in_correct_original_source(source_archive):
    result = verify_citation(
        {
            "file": "doc_1001.txt",
            "quote": "First party shall provide written notice within thirty calendar days.",
        },
        source_archive,
    )
    assert result["verified"] is True
    assert result["source_path"] == "partner_desk_handover/contracts/doc_1001.txt"
    assert result["word_count"] == 10


def test_rejects_quote_from_wrong_source(source_archive):
    result = verify_citation(
        {
            "file": "doc_1001.txt",
            "quote": "Second party shall provide written notice within forty calendar days.",
        },
        source_archive,
    )
    assert result["verified"] is False
    assert "not found" in result["reason"]


def test_rejects_missing_source_file(source_archive):
    result = verify_citation(
        {"file": "doc_9999.txt", "quote": "First party shall provide written notice"},
        source_archive,
    )
    assert result["verified"] is False
    assert "not present" in result["reason"]


@pytest.mark.parametrize("filename", ["../doc_1001.txt", "folder/doc_1001.txt", "doc_x.txt"])
def test_rejects_invalid_filename_or_path_traversal(source_archive, filename):
    result = verify_citation(
        {"file": filename, "quote": "First party shall provide written notice"},
        source_archive,
    )
    assert result["verified"] is False
    assert "basename" in result["reason"]


def test_rejects_missing_archive(source_archive, tmp_path):
    result = verify_citation(
        {"file": "doc_1001.txt", "quote": "First party shall provide written notice"},
        tmp_path / "missing.zip",
    )
    assert result["verified"] is False
    assert "does not exist" in result["reason"]


def test_rejects_empty_or_short_quote(source_archive):
    for quote in ("", "only four words"):
        result = verify_citation({"file": "doc_1001.txt", "quote": quote}, source_archive)
        assert result["verified"] is False
        assert "allowed range" in result["reason"]


def test_rejects_quote_over_120_words(source_archive):
    quote = " ".join(["word"] * 121)
    result = verify_citation({"file": "doc_1001.txt", "quote": quote}, source_archive)
    assert result["verified"] is False
    assert result["word_count"] == 121


def test_accepts_case_punctuation_and_whitespace_differences(source_archive):
    result = verify_citation(
        {
            "file": "doc_1001.txt",
            "quote": "FIRST party, shall provide\nwritten notice within thirty calendar days!",
        },
        source_archive,
    )
    assert result["verified"] is True


def test_word_count_matches_evaluator_lower_then_ascii_tokenization(tmp_path):
    archive_path = tmp_path / "unicode-handover.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "partner_desk_handover/contracts/doc_1001.txt",
            "i alpha beta gamma delta",
        )
    result = verify_citation(
       {"file": "doc_1001.txt", "quote": "İ alpha beta gamma delta"},
        archive_path,
    )
    assert result["word_count"] == 5
    assert result["verified"] is True


@pytest.mark.parametrize(
    "quote",
    [
        "First party shall provide written notice within thirty business days.",
        "First party shall provide notice within thirty calendar days.",
    ],
)
def test_rejects_changed_or_missing_word(source_archive, quote):
    result = verify_citation({"file": "doc_1001.txt", "quote": quote}, source_archive)
    assert result["verified"] is False
    assert "not found" in result["reason"]


@pytest.mark.parametrize(
    "citation, expected_reason",
    [
        ({"quote": "First party shall provide written notice"}, "missing the file"),
        ({"file": "doc_1001.txt"}, "missing the quote"),
        ({}, "missing the file"),
    ],
)
def test_rejects_missing_citation_fields(source_archive, citation, expected_reason):
    result = verify_citation(citation, source_archive)
    assert result["verified"] is False
    assert expected_reason in result["reason"]


def test_reports_archive_member_for_traceability(source_archive):
    result = verify_citation(
        {"file": "doc_1001.txt", "quote": "The terms of this agreement remain in full force and effect."},
        source_archive,
    )
    assert result["source_path"] == "partner_desk_handover/contracts/doc_1001.txt"


def test_rejects_corrupted_zip_archive(tmp_path):
    archive_path = tmp_path / "corrupt.zip"
    archive_path.write_bytes(b"not a zip archive")
    result = verify_citation(
        {"file": "doc_1001.txt", "quote": "First party shall provide written notice"},
        archive_path,
    )
    assert result["verified"] is False
    assert "archive could not be read" in result["reason"]


def test_rejects_corrupted_zip_member(source_archive):
    archive_bytes = bytearray(source_archive.read_bytes())
    filename_length = int.from_bytes(archive_bytes[26:28], "little")
    extra_length = int.from_bytes(archive_bytes[28:30], "little")
    member_data_offset = 30 + filename_length + extra_length
    archive_bytes[member_data_offset] ^= 0x01
    source_archive.write_bytes(archive_bytes)

    result = verify_citation(
        {"file": "doc_1001.txt", "quote": "First party shall provide written notice"},
        source_archive,
    )
    assert result["verified"] is False
    assert "member could not be read" in result["reason"]


def test_finds_quote_near_end_of_long_source(source_archive, tmp_path):
    quote = "the terms of this agreement remain in full force and effect"
    long_archive = tmp_path / "long-handover.zip"
    with ZipFile(long_archive, "w") as archive:
        archive.writestr(
            "partner_desk_handover/contracts/doc_1001.txt",
            ("unrelated words " * 20_000) + quote,
        )
    result = verify_citation({"file": "doc_1001.txt", "quote": quote}, long_archive)
    assert result["verified"] is True


def test_verifies_quote_inside_nested_batch_zip(tmp_path):
    import io

    nested_buf = io.BytesIO()
    with ZipFile(nested_buf, "w") as nested:
        nested.writestr(
            "batch_2019/doc_3939.txt",
            "Distributor shall comply with all applicable anti-bribery laws in the territory.",
        )

    outer_path = tmp_path / "handover.zip"
    with ZipFile(outer_path, "w") as outer:
        outer.writestr("partner_desk_handover/contracts/scan_batch_2019.zip", nested_buf.getvalue())

    result = verify_citation(
        {
            "file": "doc_3939.txt",
            "quote": "Distributor shall comply with all applicable anti-bribery laws in the territory.",
        },
        outer_path,
    )
    assert result["verified"] is True
    assert result["source_path"] == "partner_desk_handover/contracts/scan_batch_2019.zip/batch_2019/doc_3939.txt"


def test_verifies_cleaned_quote_with_stripped_page_marker(tmp_path):
    archive_path = tmp_path / "handover.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "partner_desk_handover/contracts/doc_1001.txt",
            (
                "This Agreement shall remain in full force and effect for an initial period of one year "
                "and will automatically\n\nPage 4 of 10\n\nrenew for successive one year periods unless "
                "either party gives written notice prior to expiration."
            ),
        )
    clean_dir = tmp_path / "clean"
    clean_dir.mkdir()
    (clean_dir / "doc_1001.txt").write_text(
        (
            "This Agreement shall remain in full force and effect for an initial period of one year "
            "and will automatically renew for successive one year periods unless "
            "either party gives written notice prior to expiration."
        ),
        encoding="utf-8",
    )

    result = verify_citation(
        {
            "file": "doc_1001.txt",
            "quote": (
                "This Agreement shall remain in full force and effect for an initial period of one year "
                "and will automatically renew for successive one year periods unless "
                "either party gives written notice prior to expiration."
            ),
        },
        archive_path,
        clean_contracts_dir=clean_dir,
    )
    assert result["verified"] is True

    bad = verify_citation(
        {
            "file": "doc_1001.txt",
            "quote": (
                "This Agreement shall remain in full force and effect for an initial period of one year "
                "and will automatically renew for successive two year periods unless "
                "either party gives written notice prior to expiration."
            ),
        },
        archive_path,
        clean_contracts_dir=clean_dir,
    )
    assert bad["verified"] is False
