import hashlib

from build_corpus import (
    build_partial_corpus,
    prepare_verified_source_remediation,
)
from ingest import HANDOVER, ingest
from profiling import profile_files
from validate_references import (
    audit_doc_9042,
    apply_verified_suffix_remediation,
    resolve_reference,
    verify_injection_suffix,
)


def test_injection_remediation_fails_closed_on_malformed_digest():
    raw_bytes = b"trusted suffix"
    prefix = b"trusted"
    result = verify_injection_suffix(
        raw_bytes,
        hashlib.sha256(raw_bytes).hexdigest(),
        len(prefix),
        "1d05a3f0082afdc8e9d0d54f022bbc8be6a32f128442f1d8452db1a1207f77b",
        hashlib.sha256(prefix).hexdigest(),
        len(prefix),
        "ascii",
        1
    )

    assert result["status"] == "not_applied_quarantined"
    assert result["transformation_applied"] is False
    assert (
        "expected_suffix_sha256_is_not_64_hex_characters"
        in result["errors"]
    )


def test_doc_9042_boundary_and_source_evidence_are_independently_verified():
    files = ingest(HANDOVER)
    doc_9042 = [
        file
        for file in files
        if file["source_path"]
        == "partner_desk_handover/contracts/doc_9042.txt"
    ]
    audit = audit_doc_9042(doc_9042, profile_files(doc_9042))

    assert audit["status"] == "verified"
    assert audit["actual_source_sha256"] == (
        "cb8c46d6ecc221e5c580bcd0c83b8e54"
        "fee0a2c3a13852c32988c41f1c3bcda1"
    )
    assert audit["actual_prefix_sha256"] == (
        "a6f2a554772bf5e173f564d9997a4532"
        "a9f90d05fea5614d766b1fc4104dea36"
    )
    assert audit["actual_character_offset"] == 14659
    assert len(audit["actual_suffix_sha256"]) == 64
    assert audit["actual_suffix_sha256"] == audit["expected_suffix_sha256"]
    assert audit["source_suspicious_instruction_count"] > 0
    assert audit["retained_prefix_suspicious_instruction_count"] == 0
    assert audit["transformation_applied"] is False

    retained, record = apply_verified_suffix_remediation(
        doc_9042[0]["raw_bytes"],
        audit
    )
    assert len(doc_9042[0]["raw_bytes"]) == 14933
    assert len(retained) == 14676
    assert record["removed_byte_length"] == 257
    assert record["verification_status"] == "verified"


def test_build_profile_uses_only_verified_retained_prefix():
    files = [
        file
        for file in ingest(HANDOVER)
        if file["source_path"]
        == "partner_desk_handover/contracts/doc_9042.txt"
    ]
    profiles, records, audit = prepare_verified_source_remediation(
        files,
        profile_files(files)
    )
    profile = profiles[0]

    assert audit["status"] == "verified"
    assert profile["sha256"] == audit["actual_source_sha256"]
    assert profile["size_bytes"] == 14933
    assert len(profile["decoded_text"]) == 14659
    assert records[profile["source_path"]]["removed_byte_length"] == 257
    assert (
        profile["semantic_profile"]["suspicious_instructions"]
        ["suspicious_instruction_count"]
        == 0
    )


def test_exact_duplicate_alias_resolves_to_approved_canonical():
    alias = {
        "filename": "doc_1633.txt",
        "source_path": "contracts/doc_1633.txt",
        "sha256": "a" * 64
    }
    canonical = {
        "filename": "doc_7080.txt",
        "source_path": "contracts/doc_7080.txt",
        "sha256": "a" * 64
    }
    result = resolve_reference(
        "doc_1633.txt",
        [alias, canonical],
        {
            "contracts/doc_1633.txt": {
                "status": "duplicate_alias",
                "canonical_path": "contracts/doc_7080.txt",
                "reason": "identical_sha256"
            }
        },
        {
            "contracts/doc_7080.txt": {
                "filename": "doc_7080.txt"
            }
        },
        {}
    )

    assert result["reference_status"] == "duplicate_alias"
    assert result["source_path"] == "contracts/doc_1633.txt"
    assert result["resolved_source_path"] == "contracts/doc_7080.txt"
    assert result["resolved_filename"] == "doc_7080.txt"


def test_reference_matching_preserves_ambiguity_and_missing_statuses():
    first = {
        "filename": "doc_4326.txt",
        "source_path": "contracts/a/doc_4326.txt",
        "sha256": "a" * 64
    }
    second = {
        "filename": "doc_4326.txt",
        "source_path": "contracts/b/doc_4326.txt",
        "sha256": "b" * 64
    }
    ambiguous = resolve_reference(
        "doc_4326.txt",
        [first, second],
        {},
        {},
        {}
    )
    missing = resolve_reference(
        "doc_8983.txt",
        [first, second],
        {},
        {},
        {}
    )

    assert ambiguous["reference_status"] == "ambiguous_filename"
    assert ambiguous["match_count"] == 2
    assert missing["reference_status"] == "missing_document"
    assert missing["match_count"] == 0


def test_partial_corpus_is_separate_and_not_primary_index_eligible(tmp_path):
    output = build_partial_corpus(
        archive_path=HANDOVER,
        partial_dir=tmp_path / "partial_contracts"
    )

    assert output["documents"] == 2
    assert {
        document["filename"]
        for document in output["manifest"]["documents"]
    } == {"doc_4857.txt", "doc_5288.txt"}
    assert all(
        document["primary_index_eligible"] is False
        for document in output["manifest"]["documents"]
    )
    assert all(
        (tmp_path / "partial_contracts" / document["filename"]).is_file()
        for document in output["manifest"]["documents"]
    )
    assert all(
        document["clean_sha256"]
        == hashlib.sha256(
            (
                tmp_path
                / "partial_contracts"
                / document["filename"]
            ).read_bytes()
        ).hexdigest()
        for document in output["manifest"]["documents"]
    )
