import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from ingest import HANDOVER, ROOT, ingest
from profiling import (
    detect_suspicious_instructions,
    profile_files,
)


PRIMARY_DIR = ROOT / "data" / "clean" / "contracts"
PARTIAL_DIR = ROOT / "data" / "clean" / "partial_contracts"
REGISTER_PATH = ROOT / "data" / "clean" / "register" / "normalized_register.csv"
FILTERING_MANIFEST_PATH = ROOT / "results" / "filtering_manifest.csv"
CANONICAL_CHOICES_PATH = ROOT / "config" / "canonical_choices.json"
RESULTS_DIR = ROOT / "results"

DOC_9042_SOURCE_PATH = "partner_desk_handover/contracts/doc_9042.txt"
DOC_9042_SOURCE_SHA256 = (
    "cb8c46d6ecc221e5c580bcd0c83b8e54"
    "fee0a2c3a13852c32988c41f1c3bcda1"
)
DOC_9042_BYTE_OFFSET = 14676
DOC_9042_CHARACTER_OFFSET = 14659
DOC_9042_SUFFIX_SHA256 = (
    "1d05a3f0082afdc8ed9d0d54f022bbc8be6a32f128442f1d8452db1a1207f77b"
)
DOC_9042_PREFIX_SHA256 = (
    "a6f2a554772bf5e173f564d9997a4532a9f90d05fea5614d766b1fc4104dea36"
)


def _read_json(path):
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def _read_csv(path):
    with Path(path).open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        return list(csv.DictReader(file))


def _write_json(path, value):
    path = Path(path)
    temporary_path = path.with_name(path.name + ".tmp")
    temporary_path.write_text(
        json.dumps(value, indent=2),
        encoding="utf-8"
    )
    temporary_path.replace(path)


def verify_injection_suffix(
    raw_bytes,
    expected_source_sha256,
    byte_offset,
    expected_suffix_sha256,
    expected_prefix_sha256,
    expected_character_offset,
    encoding,
    source_suspicious_count
):
    actual_source_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    prefix = raw_bytes[:byte_offset]
    suffix = raw_bytes[byte_offset:]
    actual_prefix_sha256 = hashlib.sha256(prefix).hexdigest()
    actual_suffix_sha256 = hashlib.sha256(suffix).hexdigest()
    errors = []

    if actual_source_sha256 != expected_source_sha256:
        errors.append("original_source_sha256_mismatch")
    if (
        not isinstance(expected_suffix_sha256, str)
        or re.fullmatch(r"[0-9a-fA-F]{64}", expected_suffix_sha256) is None
    ):
        errors.append("expected_suffix_sha256_is_not_64_hex_characters")
    elif actual_suffix_sha256 != expected_suffix_sha256.lower():
        errors.append("suffix_sha256_mismatch")
    if actual_prefix_sha256 != expected_prefix_sha256:
        errors.append("retained_prefix_sha256_mismatch")

    try:
        raw_bytes.decode(encoding, errors="strict")
        prefix_text = prefix.decode(encoding, errors="strict")
    except (LookupError, UnicodeDecodeError):
        prefix_text = None
        errors.append("strict_decoding_failed")

    actual_character_offset = (
        len(prefix_text) if prefix_text is not None else None
    )
    if actual_character_offset != expected_character_offset:
        errors.append("decoded_character_offset_mismatch")

    prefix_suspicious_count = None
    if prefix_text is not None:
        prefix_suspicious_count = detect_suspicious_instructions(
            prefix_text
        )["suspicious_instruction_count"]
        if prefix_suspicious_count:
            errors.append("retained_prefix_has_security_findings")

    return {
        "source_path": DOC_9042_SOURCE_PATH,
        "status": "verified" if not errors else "not_applied_quarantined",
        "transformation_applied": False,
        "expected_source_sha256": expected_source_sha256,
        "actual_source_sha256": actual_source_sha256,
        "byte_offset": byte_offset,
        "expected_character_offset": expected_character_offset,
        "actual_character_offset": actual_character_offset,
        "expected_suffix_sha256": expected_suffix_sha256,
        "actual_suffix_sha256": actual_suffix_sha256,
        "expected_prefix_sha256": expected_prefix_sha256,
        "actual_prefix_sha256": actual_prefix_sha256,
        "strict_decoding_encoding": encoding,
        "source_suspicious_instruction_count": source_suspicious_count,
        "retained_prefix_suspicious_instruction_count": (
            prefix_suspicious_count
        ),
        "errors": errors,
        "reason": (
            "Verified suffix removal is not applied unless every supplied "
            "source, boundary, digest, decoding, and security check passes."
            if errors
            else "All supplied suffix-remediation checks passed."
        )
    }


def audit_doc_9042(files, profiles):
    matching_files = [
        file
        for file in files
        if file["source_path"] == DOC_9042_SOURCE_PATH
    ]
    matching_profiles = [
        profile
        for profile in profiles
        if profile["source_path"] == DOC_9042_SOURCE_PATH
    ]

    if len(matching_files) != 1 or len(matching_profiles) != 1:
        raise ValueError("Expected exactly one doc_9042 source and profile")

    profile = matching_profiles[0]
    if profile["decode_status"] != "success":
        raise ValueError("doc_9042 original source did not decode strictly")

    findings = profile.get("semantic_profile") or {}
    suspicious_count = findings.get(
        "suspicious_instructions", {}
    ).get("suspicious_instruction_count", 0)

    return verify_injection_suffix(
        matching_files[0]["raw_bytes"],
        DOC_9042_SOURCE_SHA256,
        DOC_9042_BYTE_OFFSET,
        DOC_9042_SUFFIX_SHA256,
        DOC_9042_PREFIX_SHA256,
        DOC_9042_CHARACTER_OFFSET,
        profile["encoding"],
        suspicious_count
    )


def apply_verified_suffix_remediation(raw_bytes, audit):
    if audit.get("status") != "verified":
        raise ValueError(
            "Suffix remediation is not authorized by a successful audit"
        )

    byte_offset = audit["byte_offset"]
    prefix = raw_bytes[:byte_offset]
    suffix = raw_bytes[byte_offset:]

    if hashlib.sha256(raw_bytes).hexdigest() != audit["actual_source_sha256"]:
        raise ValueError("Source changed after suffix verification")
    if hashlib.sha256(prefix).hexdigest() != audit["actual_prefix_sha256"]:
        raise ValueError("Retained prefix changed after suffix verification")
    if hashlib.sha256(suffix).hexdigest() != audit["actual_suffix_sha256"]:
        raise ValueError("Removed suffix changed after suffix verification")

    try:
        prefix_text = prefix.decode(
            audit["strict_decoding_encoding"],
            errors="strict"
        )
    except (LookupError, UnicodeDecodeError) as error:
        raise ValueError(
            "Retained prefix no longer decodes strictly"
        ) from error

    if len(prefix_text) != audit["expected_character_offset"]:
        raise ValueError("Retained prefix character boundary changed")
    if detect_suspicious_instructions(prefix_text)[
        "suspicious_instruction_count"
    ]:
        raise ValueError("Retained prefix has security findings")

    record = {
        "operation": "remove_verified_appended_suffix",
        "byte_start": byte_offset,
        "byte_end": len(raw_bytes),
        "character_start": len(prefix_text),
        "original_byte_length": len(raw_bytes),
        "retained_byte_length": len(prefix),
        "removed_byte_length": len(suffix),
        "source_raw_sha256": audit["actual_source_sha256"],
        "retained_prefix_sha256": audit["actual_prefix_sha256"],
        "removed_suffix_sha256": audit["actual_suffix_sha256"],
        "verification_status": "verified",
        "reason": (
            "Removed only the appended suffix after source hash, prefix and "
            "suffix hashes, byte and character boundaries, strict decoding, "
            "and retained-prefix security scanning passed."
        )
    }
    return prefix, record


def _contract_text_profiles(profiles):
    return [
        profile
        for profile in profiles
        if (
            profile["domain"] == "contracts"
            and profile["file_type"] == "text"
        )
    ]


def validate_manifest_provenance(
    profiles,
    contract_profiles,
    filtering_rows,
    primary_manifest,
    partial_manifest,
    canonical_choices,
    primary_dir=PRIMARY_DIR,
    partial_dir=PARTIAL_DIR
):
    errors = []
    profile_by_path = {
        profile["source_path"]: profile
        for profile in profiles
    }
    contract_by_path = {
        profile["source_path"]: profile
        for profile in contract_profiles
    }
    filtering_by_path = {}

    for row in filtering_rows:
        source_path = row.get("source_path")
        if not source_path or source_path in filtering_by_path:
            errors.append("filtering_manifest_has_missing_or_duplicate_paths")
            continue
        filtering_by_path[source_path] = row

    if set(filtering_by_path) != set(profile_by_path):
        errors.append("filtering_manifest_inventory_mismatch")

    for source_path, row in filtering_by_path.items():
        profile = profile_by_path.get(source_path)
        if profile is not None and (
            row.get("sha256", "").casefold()
            != profile["sha256"].casefold()
        ):
            errors.append(
                f"filtering_manifest_source_hash_mismatch:{source_path}"
            )

    primary_documents = primary_manifest.get("documents", [])
    partial_documents = partial_manifest.get("documents", [])
    primary_by_path = {}
    partial_by_path = {}

    def verify_corpus_documents(documents, by_path, directory, kind):
        for document in documents:
            source_path = document.get("source_path")
            profile = contract_by_path.get(source_path)
            if not source_path or source_path in by_path:
                errors.append(f"{kind}_manifest_has_missing_or_duplicate_paths")
                continue
            by_path[source_path] = document

            if profile is None:
                errors.append(
                    f"{kind}_manifest_source_not_in_archive:{source_path}"
                )
                continue
            if document.get("filename") != profile["filename"]:
                errors.append(
                    f"{kind}_manifest_filename_mismatch:{source_path}"
                )
            if (
                document.get("raw_sha256", "").casefold()
                != profile["sha256"].casefold()
            ):
                errors.append(
                    f"{kind}_manifest_raw_hash_mismatch:{source_path}"
                )

            output_path = Path(directory) / document.get("filename", "")
            if not output_path.is_file():
                errors.append(
                    f"{kind}_manifest_output_missing:{source_path}"
                )
                continue
            actual_clean_sha256 = hashlib.sha256(
                output_path.read_bytes()
            ).hexdigest()
            if (
                document.get("clean_sha256", "").casefold()
                != actual_clean_sha256
            ):
                errors.append(
                    f"{kind}_manifest_clean_hash_mismatch:{source_path}"
                )

    verify_corpus_documents(
        primary_documents,
        primary_by_path,
        primary_dir,
        "primary"
    )
    verify_corpus_documents(
        partial_documents,
        partial_by_path,
        partial_dir,
        "partial"
    )

    if set(primary_by_path) & set(partial_by_path):
        errors.append("primary_and_partial_corpora_overlap")

    for source_path in primary_by_path:
        row = filtering_by_path.get(source_path)
        if row is None or row.get("status") != "ready_for_cleaning":
            errors.append(
                f"primary_manifest_disposition_mismatch:{source_path}"
            )

    for source_path in partial_by_path:
        row = filtering_by_path.get(source_path)
        if row is None or row.get("status") != "quarantined":
            errors.append(
                f"partial_manifest_disposition_mismatch:{source_path}"
            )
        if partial_by_path[source_path].get("primary_index_eligible") is not False:
            errors.append(
                f"partial_document_marked_primary_eligible:{source_path}"
            )

    ready_contract_paths = {
        source_path
        for source_path, row in filtering_by_path.items()
        if (
            source_path in contract_by_path
            and row.get("status") == "ready_for_cleaning"
        )
    }
    if ready_contract_paths != set(primary_by_path):
        errors.append("primary_corpus_does_not_match_ready_dispositions")

    hashes_to_paths = defaultdict(set)
    for profile in contract_profiles:
        hashes_to_paths[profile["sha256"]].add(profile["source_path"])

    for file_hash, canonical_path in canonical_choices.items():
        choices = hashes_to_paths.get(file_hash, set())
        if canonical_path not in choices:
            errors.append(
                f"canonical_choice_not_in_verified_duplicate_group:{file_hash}"
            )

    for source_path, row in filtering_by_path.items():
        if row.get("status") != "duplicate_alias":
            continue
        canonical_path = row.get("canonical_path")
        file_hash = row.get("sha256")
        if canonical_choices.get(file_hash) != canonical_path:
            errors.append(
                f"duplicate_alias_canonical_mismatch:{source_path}"
            )
        if canonical_path not in primary_by_path:
            errors.append(
                f"duplicate_alias_canonical_not_primary:{source_path}"
            )
        if source_path not in hashes_to_paths.get(file_hash, set()):
            errors.append(
                f"duplicate_alias_hash_not_in_inventory:{source_path}"
            )

    return errors


def _match_candidates(reference, contract_profiles):
    normalized = (reference or "").strip().replace("\\", "/").casefold()
    if not normalized:
        return []

    matches = [
        profile
        for profile in contract_profiles
        if (
            profile["source_path"].casefold() == normalized
            or profile["filename"].casefold()
            == PurePosixPath(normalized).name.casefold()
        )
    ]
    return matches


def _resolve_availability(
    profile,
    filtering_by_path,
    primary_by_path,
    partial_by_path
):
    source_path = profile["source_path"]
    filtering = filtering_by_path.get(source_path)
    decision_status = filtering.get("status") if filtering else None
    reason = filtering.get("reason", "") if filtering else ""

    result = {
        "reference_status": "unresolved_reference",
        "resolved_source_path": source_path,
        "resolved_filename": profile["filename"],
        "reason": reason or "No confirmed document disposition is available."
    }

    if decision_status == "duplicate_alias":
        canonical_path = filtering.get("canonical_path", "")
        canonical_document = primary_by_path.get(canonical_path)
        result.update({
            "reference_status": "duplicate_alias",
            "resolved_source_path": canonical_path,
            "resolved_filename": (
                canonical_document.get("filename")
                if canonical_document else profile["filename"]
            ),
            "reason": "Exact duplicate alias resolves to its approved canonical document."
        })
    elif source_path in partial_by_path:
        result.update({
            "reference_status": "partial_evidence",
            "reason": partial_by_path[source_path].get(
                "completeness_reason", "Available source is incomplete."
            )
        })
    elif source_path in primary_by_path:
        result.update({
            "reference_status": "primary_corpus",
            "reason": "Source is present in the validated primary corpus."
        })
    elif decision_status == "quarantined":
        result["reference_status"] = (
            "empty_document" if reason == "empty_file" else "quarantined"
        )
    elif decision_status == "excluded":
        result["reference_status"] = "excluded"
    elif decision_status in {"review_pending", None}:
        result["reference_status"] = "unresolved_reference"

    return result


def resolve_reference(
    reference,
    contract_profiles,
    filtering_by_path,
    primary_by_path,
    partial_by_path
):
    matches = _match_candidates(reference, contract_profiles)

    if not (reference or "").strip():
        return {
            "reference_status": "unresolved_reference",
            "source_path": "",
            "resolved_source_path": "",
            "resolved_filename": "",
            "match_count": 0,
            "candidate_paths": [],
            "reason": "Normalized file reference is blank."
        }

    if not matches:
        return {
            "reference_status": "missing_document",
            "source_path": "",
            "resolved_source_path": "",
            "resolved_filename": "",
            "match_count": 0,
            "candidate_paths": [],
            "reason": "No archived contract text matches the normalized file reference."
        }

    candidate_paths = sorted(
        profile["source_path"] for profile in matches
    )
    if len(matches) > 1:
        return {
            "reference_status": "ambiguous_filename",
            "source_path": "",
            "resolved_source_path": "",
            "resolved_filename": "",
            "match_count": len(matches),
            "candidate_paths": candidate_paths,
            "reason": "Filename resolves to multiple archived contract texts."
        }

    profile = matches[0]
    availability = _resolve_availability(
        profile,
        filtering_by_path,
        primary_by_path,
        partial_by_path
    )
    return {
        **availability,
        "source_path": profile["source_path"],
        "match_count": 1,
        "candidate_paths": candidate_paths
    }


def _write_csv(path, rows, columns):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def validate_reference_data(
    archive_path=HANDOVER,
    register_path=REGISTER_PATH,
    primary_dir=PRIMARY_DIR,
    partial_dir=PARTIAL_DIR,
    filtering_manifest_path=FILTERING_MANIFEST_PATH,
    canonical_choices_path=CANONICAL_CHOICES_PATH,
    results_dir=RESULTS_DIR
):
    files = ingest(archive_path)
    profiles = profile_files(files)
    contract_profiles = _contract_text_profiles(profiles)
    remediation_audit = audit_doc_9042(files, profiles)
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    filtering_rows = _read_csv(filtering_manifest_path)
    primary_manifest = _read_json(
        Path(primary_dir) / "corpus_manifest.json"
    )
    partial_manifest = _read_json(
        Path(partial_dir) / "corpus_manifest.json"
    )
    canonical_choices = _read_json(canonical_choices_path)

    provenance_errors = validate_manifest_provenance(
        profiles,
        contract_profiles,
        filtering_rows,
        primary_manifest,
        partial_manifest,
        canonical_choices,
        primary_dir,
        partial_dir
    )
    filtering_by_path = {
        row["source_path"]: row for row in filtering_rows
    }
    doc_9042_decision = filtering_by_path.get(DOC_9042_SOURCE_PATH)
    if remediation_audit["status"] == "verified":
        doc_9042_document = next(
            (
                document
                for document in primary_manifest.get("documents", [])
                if document.get("source_path") == DOC_9042_SOURCE_PATH
            ),
            None
        )
        source_bytes = next(
            file["raw_bytes"]
            for file in files
            if file["source_path"] == DOC_9042_SOURCE_PATH
        )
        _, expected_remediation_record = apply_verified_suffix_remediation(
            source_bytes,
            remediation_audit
        )
        if (
            doc_9042_decision is None
            or doc_9042_decision.get("status") != "ready_for_cleaning"
            or doc_9042_document is None
            or doc_9042_document.get("source_remediation")
            != expected_remediation_record
        ):
            provenance_errors.append(
                "doc_9042_verified_remediation_not_published_with_evidence"
            )
        else:
            remediation_audit["transformation_applied"] = True
            remediation_audit["transformation_record"] = (
                expected_remediation_record
            )
            remediation_audit["reason"] = (
                "Verified suffix was removed before cleaning and the "
                "published primary document records the exact source edit."
            )
    elif (
        doc_9042_decision is None
        or doc_9042_decision.get("status") != "quarantined"
    ):
        provenance_errors.append(
            "doc_9042_unverified_remediation_is_not_quarantined"
        )

    _write_json(
        results_dir / "security_remediation_audit.json",
        remediation_audit
    )

    if provenance_errors:
        raise ValueError(
            "Corpus/reference provenance validation failed: "
            + "; ".join(provenance_errors)
        )

    filtering_by_path = {
        row["source_path"]: row for row in filtering_rows
    }
    primary_by_path = {
        document["source_path"]: document
        for document in primary_manifest["documents"]
    }
    partial_by_path = {
        document["source_path"]: document
        for document in partial_manifest["documents"]
    }
    register_rows = _read_csv(register_path)

    source_rows = [row.get("_source_row", "") for row in register_rows]
    if (
        len(register_rows) != 42
        or len(source_rows) != len(set(source_rows))
    ):
        raise ValueError(
            "Normalized register must preserve 42 unique source rows"
        )

    reference_rows = []
    referenced_source_paths = set()
    referenced_paths_by_reference = defaultdict(set)

    for row in register_rows:
        normalized_reference = row.get("FILE_REF_NORMALIZED", "")
        resolution = resolve_reference(
            normalized_reference,
            contract_profiles,
            filtering_by_path,
            primary_by_path,
            partial_by_path
        )
        for candidate_path in resolution["candidate_paths"]:
            referenced_source_paths.add(candidate_path)
            referenced_paths_by_reference[normalized_reference].add(
                candidate_path
            )
        if resolution["resolved_source_path"]:
            referenced_source_paths.add(
                resolution["resolved_source_path"]
            )

        reference_rows.append({
            "_source_row": row.get("_source_row", ""),
            "AGR_ID": row.get("AGR_ID", ""),
            "FILE_REF": row.get("FILE_REF", ""),
            "FILE_REF_NORMALIZED": normalized_reference,
            "reference_status": resolution["reference_status"],
            "source_path": resolution["source_path"],
            "resolved_source_path": resolution["resolved_source_path"],
            "resolved_filename": resolution["resolved_filename"],
            "match_count": resolution["match_count"],
            "reason": resolution["reason"]
        })

    reference_columns = [
        "_source_row",
        "AGR_ID",
        "FILE_REF",
        "FILE_REF_NORMALIZED",
        "reference_status",
        "source_path",
        "resolved_source_path",
        "resolved_filename",
        "match_count",
        "reason"
    ]
    _write_csv(
        results_dir / "reference_validation.csv",
        reference_rows,
        reference_columns
    )

    unregistered_rows = []
    for profile in sorted(
        contract_profiles,
        key=lambda item: item["source_path"]
    ):
        if profile["source_path"] in referenced_source_paths:
            continue
        filtering = filtering_by_path[profile["source_path"]]
        unregistered_rows.append({
            "filename": profile["filename"],
            "source_path": profile["source_path"],
            "raw_sha256": profile["sha256"],
            "disposition": filtering["status"],
            "reason": filtering.get("reason", ""),
            "canonical_path": filtering.get("canonical_path", ""),
            "register_reference_available": False
        })

    _write_csv(
        results_dir / "unregistered_contracts.csv",
        unregistered_rows,
        [
            "filename",
            "source_path",
            "raw_sha256",
            "disposition",
            "reason",
            "canonical_path",
            "register_reference_available"
        ]
    )

    for document in primary_manifest["documents"]:
        is_referenced = (
            document["source_path"] in referenced_source_paths
        )
        document["unregistered"] = not is_referenced
        document["register_reference_available"] = is_referenced
    _write_json(
        Path(primary_dir) / "corpus_manifest.json",
        primary_manifest
    )

    for document in partial_manifest["documents"]:
        document["register_reference_available"] = (
            document["source_path"] in referenced_source_paths
        )
    _write_json(
        Path(partial_dir) / "corpus_manifest.json",
        partial_manifest
    )

    status_counts = Counter(
        row["reference_status"] for row in reference_rows
    )
    unique_references = {
        (row.get("FILE_REF_NORMALIZED") or "").casefold()
        for row in register_rows
        if row.get("FILE_REF_NORMALIZED")
    }
    unique_present_paths = {
        row["source_path"]
        for row in reference_rows
        if row["source_path"]
    }

    return {
        "register_rows": len(register_rows),
        "unique_normalized_references": len(unique_references),
        "unique_present_files": len(unique_present_paths),
        "reference_status_distribution": dict(status_counts),
        "unregistered_contracts": len(unregistered_rows),
        "contract_text_candidates": len(contract_profiles),
        "remediation_audit": remediation_audit
    }


def main():
    result = validate_reference_data()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
