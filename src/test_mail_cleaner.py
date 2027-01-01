import csv
import json

from ingest import HANDOVER
from mail_cleaner import (
    OUTPUT_COLUMNS,
    classify_agreement_references,
    clean_mail_files,
    normalize_body_whitespace,
    normalize_mail,
    write_normalized_mails,
)
from mail_profiling import (
    extract_mail_files,
    profile_mail_files,
)


def test_all_source_mails_are_preserved_and_references_validated():
    files = extract_mail_files(HANDOVER)
    records = clean_mail_files(files)

    assert len(records) == len(files) == 8
    assert len({record["SOURCE_PATH"] for record in records}) == 8
    assert len({record["SOURCE_SHA256"] for record in records}) == 8
    assert all(record["ENCODING"] == "ascii" for record in records)

    with_ids = [record for record in records if json.loads(
        record["AGREEMENT_IDS"]
    )]
    assert len(with_ids) == 4
    assert sum(
        len(json.loads(record["AGREEMENT_IDS"]))
        for record in records
    ) <= 7
    assert all(
        record["REFERENCE_STATUS"] in {
            "valid_ids", "unknown_ids", "mixed_valid_unknown",
            "missing_ids", "ambiguous_references"
        }
        for record in records
    )


def test_outer_headers_missing_cc_and_date_are_not_invented():
    profile = {
        "filename": "test.txt",
        "source_path": "mail/test.txt",
        "sha256": "a" * 64,
        "encoding": "ascii",
        "decode_status": "success",
        "decoded_text": (
            "From: Sender <sender@example.test>\n"
            "To: First <first@example.test>, Second <second@example.test>\n"
            "Subject: Original subject\n\n"
            "Question about the agreement?"
        )
    }
    record = normalize_mail(profile, {"AGR-1234"})

    assert record["FROM_RAW"].startswith("Sender")
    assert record["TO_RAW"].count("@") == 2
    assert record["CC_RAW"] == ""
    assert record["DATE_RAW"] == ""
    assert "Question about the agreement?" in record["BODY_NORMALIZED"]
    assert record["PARSE_STATUS"] == "parsed"


def test_forwarded_headers_are_separate_and_outer_headers_remain():
    profile = {
        "filename": "forward.txt",
        "source_path": "mail/forward.txt",
        "sha256": "b" * 64,
        "encoding": "ascii",
        "decode_status": "success",
        "decoded_text": (
            "From: Outer Person <outer@example.test>\n"
            "To: Outer Recipient <to@example.test>\n"
            "Subject: Outer subject\n\n"
            "Please review this message.\n"
            "-----Original Message-----\n"
            "From: Inner Person <inner@example.test>\n"
            "Subject: Inner subject\n\n"
            "Forwarded wording remains."
        )
    }
    record = normalize_mail(profile, set())

    assert record["FROM_RAW"].startswith("Outer Person")
    assert record["SUBJECT_RAW"] == "Outer subject"
    assert record["HAS_FORWARDED_MESSAGE"] is True
    assert "Inner Person" in record["FORWARDED_CONTENT"]
    assert "Forwarded wording remains." in record["FORWARDED_CONTENT"]
    assert "Please review this message." in record["BODY_NORMALIZED"]


def test_signature_body_whitespace_and_hinglish_are_preserved():
    source = (
        "From: Sender <sender@example.test>\r\n"
        "To: Recipient <to@example.test>\r\n"
        "Subject: Hinglish\r\n\r\n"
        "Kal bhejo, yeh clause nahi badalna.  \r\n"
        "\r\n"
        "Regards,\r\n"
        "Ada Lovelace"
    )
    profile = profile_mail_files([{
        "filename": "hinglish.txt",
        "source_path": "mail/hinglish.txt",
        "raw_bytes": source.encode("ascii")
    }])[0]
    record = normalize_mail(profile, set())

    assert "Kal bhejo, yeh clause nahi badalna." in record["BODY_NORMALIZED"]
    assert "Regards," in record["SIGNATURE"]
    assert "Ada Lovelace" in record["SIGNATURE"]
    assert record["HAS_FORWARDED_MESSAGE"] is False


def test_reference_statuses_are_explicit_and_conservative():
    assert classify_agreement_references(
        "AGR-1234", {"AGR-1234"}
    )["status"] == "valid_ids"
    assert classify_agreement_references(
        "AGR-9999", {"AGR-1234"}
    )["status"] == "unknown_ids"
    assert classify_agreement_references(
        "No agreement reference here", {"AGR-1234"}
    )["status"] == "missing_ids"
    assert classify_agreement_references(
        "AGR-12345", {"AGR-1234"}
    )["status"] == "ambiguous_references"


def test_unclassified_message_is_preserved_when_header_boundary_is_missing():
    profile = {
        "filename": "unclassified.txt",
        "source_path": "mail/unclassified.txt",
        "sha256": "c" * 64,
        "encoding": "ascii",
        "decode_status": "success",
        "decoded_text": "Unclassified safety question and original wording."
    }
    record = normalize_mail(profile, None)

    assert "Unclassified safety question" in record["BODY_NORMALIZED"]
    assert record["PARSE_STATUS"] == "ambiguous"
    assert record["CLEANING_STATUS"].endswith(
        "external_use_requires_masking"
    )


def test_sensitive_categories_are_flagged_without_masking_or_echoing_values():
    source = (
        "From: Ada Example <ada@example.test>\n"
        "To: Grace Example <grace@example.test>\n"
        "Subject: Payment\n\n"
        "Call +1 415 555 0198. Account No: 123456789012. "
        "IFSC: ABCD0123456. UTR: ABCD123456789. "
        "credential: dummy-placeholder"
    )
    profile = profile_mail_files([{
        "filename": "sensitive.txt",
        "source_path": "mail/sensitive.txt",
        "raw_bytes": source.encode("ascii")
    }])[0]
    record = normalize_mail(profile, set())
    counts = json.loads(record["SENSITIVE_DATA_TYPES"])

    assert counts["email_addresses"] >= 1
    assert counts["phone_numbers"] >= 1
    assert counts["bank_account_numbers"] == 1
    assert counts["bank_codes"] == 1
    assert counts["payment_references"] == 1
    assert counts["secrets_or_credentials"] == 1
    assert "dummy-placeholder" not in record["SENSITIVE_DATA_TYPES"]
    assert record["CLEANING_STATUS"].endswith(
        "external_use_requires_masking"
    )


def test_csv_round_trip_and_repeatable_output(tmp_path):
    files = extract_mail_files(HANDOVER)
    records = clean_mail_files(files)
    records[0]["TO_RAW"] = (
        "First Recipient <first@example.test>, "
        "Second Recipient <second@example.test>"
    )
    second_records = clean_mail_files(files)
    second_records[0]["TO_RAW"] = records[0]["TO_RAW"]
    first_path = write_normalized_mails(
        records,
        tmp_path / "normalized_mails.csv"
    )
    first_bytes = first_path.read_bytes()
    second_path = write_normalized_mails(
        second_records,
        tmp_path / "normalized_mails.csv"
    )

    assert first_bytes == second_path.read_bytes()
    with second_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        assert reader.fieldnames == OUTPUT_COLUMNS
    assert len(rows) == 8
    assert any("\n" in row["FORWARDED_CONTENT"] for row in rows)
    assert any("," in row["TO_RAW"] for row in rows)


def test_body_whitespace_normalization_preserves_paragraphs_and_punctuation():
    source = "  First question, unchanged?  \r\n\r\nSecond paragraph. \t"
    assert normalize_body_whitespace(source) == (
        "  First question, unchanged?\n\nSecond paragraph."
    )
