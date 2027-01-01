import hashlib
import re

from ingest import HANDOVER
from mail_profiling import (
    compute_mail_hashes,
    detect_exact_duplicates,
    detect_sensitive_data,
    extract_mail_files,
    extract_agreement_ids,
    identify_forwarded_content,
    identify_outer_headers,
    print_profile_summary,
    profile_mail_files,
    summarize_mail_profiles,
)
from profiling import decode_text


def test_ingestion_encoding_hashes_and_expected_mail_observations():
    files = extract_mail_files(HANDOVER)
    profiles = profile_mail_files(files)
    summary = summarize_mail_profiles(profiles, files)

    assert len(files) == 8
    assert len(profiles) == 8
    assert all(profile["decode_status"] == "success" for profile in profiles)
    assert all(profile["encoding"] == "ascii" for profile in profiles)
    assert all(profile["is_ascii"] for profile in profiles)
    assert all(
        compute_mail_hashes(files)[file["source_path"]]
        == hashlib.sha256(file["raw_bytes"]).hexdigest()
        for file in files
    )
    assert detect_exact_duplicates(files) == {}
    assert summary["header_presence"] == {
        "from": 8,
        "to": 8,
        "subject": 8,
        "cc": 1,
    }
    assert summary["missing_optional_header_counts"] == {
        "cc": 7,
        "date": 8,
    }
    assert all(
        "date" in profile["missing_optional_headers"]
        for profile in profiles
    )
    assert summary["forwarded_message_count"] == 1
    assert summary["agreement_id_mail_count"] == 4
    assert summary["agreement_id_occurrences"] == 7
    assert summary["hinglish_indicator_mail_count"] == 1


def test_utf8_is_strictly_decoded_and_invalid_bytes_fail():
    from mail_profiling import profile_mail_file

    utf8_file = {
        "filename": "utf8.txt",
        "source_path": "mail/utf8.txt",
        "raw_bytes": "Subject: Test\n\nNamasté".encode("utf-8")
    }

    profile = profile_mail_file(utf8_file)
    assert profile["decode_status"] == "success"
    assert profile["encoding"] == "utf-8"
    assert decode_text(b"\xff", "utf-8")[1] == "decode_failed"


def test_outer_headers_missing_optional_fields_and_forwarded_headers():
    text = (
        "fRoM: Outer Sender <outer@example.test>\r\n"
        "To: One <one@example.test>, Two <two@example.test>\r\n"
        "Subject: Outer subject\r\n"
        "\r\n"
        "Outer body.\r\n"
        "-----Original Message-----\r\n"
        "From: Inner Sender <inner@example.test>\r\n"
        "Subject: Inner subject\r\n"
        "\r\n"
        "Forwarded body."
    )
    headers = identify_outer_headers(text)
    forwarded = identify_forwarded_content(text)

    assert headers["headers"]["from"].startswith("Outer Sender")
    assert headers["headers"]["to"].count("@") == 2
    assert headers["headers"]["cc"] == ""
    assert headers["headers"]["date"] == ""
    assert headers["missing_optional_headers"] == ["cc", "date"]
    assert forwarded["has_forwarded_message"]
    assert "Inner Sender" in forwarded["forwarded_content"]
    assert "Inner subject" in forwarded["forwarded_content"]
    assert "Outer body." in forwarded["body"]


def test_agreement_ids_are_explicit_ordered_and_deduplicated():
    result = extract_agreement_ids(
        "AGR-1234 then agr_5678, again AGR-1234. AGR-12345"
    )

    assert result["ids"] == ["AGR-1234", "AGR-5678"]
    assert result["occurrence_count"] == 3
    assert result["ambiguous_occurrence_count"] == 1


def test_sensitive_categories_are_counted_without_returning_values():
    text = (
        "Contact Ada Lovelace at ada@example.test or +1 415 555 0198. "
        "Account No: 123456789012; IFSC: ABCD0123456; "
        "UTR: ABCD123456789; credential: dummy-placeholder"
    )
    headers = {
        "from": "Ada Lovelace <ada@example.test>",
        "to": "Grace Hopper <grace@example.test>",
        "cc": ""
    }
    counts = detect_sensitive_data(text, headers)

    assert counts["email_addresses"] >= 1
    assert counts["phone_numbers"] >= 1
    assert counts["bank_account_numbers"] == 1
    assert counts["bank_codes"] == 1
    assert counts["payment_references"] == 1
    assert counts["secrets_or_credentials"] == 1
    assert counts["personnel_names_or_aliases"] >= 1
    assert "dummy-placeholder" not in repr(counts)
    assert "ada@example.test" not in repr(counts)


def test_profile_summary_does_not_print_private_values(capsys):
    profile = {
        "source_path": "mail/synthetic.txt",
        "decode_status": "success",
        "is_ascii": True,
        "headers": {"from": "Synthetic Person <private@example.test>"},
        "missing_required_headers": [],
        "forwarded_message_count": 0,
        "agreement_ids": [],
        "agreement_id_occurrences": 0,
        "sensitive_data_counts": {
            "email_addresses": 1,
            "personnel_names_or_aliases": 1
        },
        "hinglish_indicator_count": 0
    }
    print_profile_summary([profile])
    output = capsys.readouterr().out

    assert "private@example.test" not in output
    assert "Synthetic Person" not in output
    assert "email_addresses" in output
    assert "personnel_names_or_aliases" in output
