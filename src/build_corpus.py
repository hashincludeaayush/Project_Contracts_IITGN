import hashlib
import json
import shutil
import csv
from pathlib import Path
import time


from text_cleaner import (
    clean_stage_one,
    clean_stage_two,
    repair_verified_broken_words,
    repair_verified_hard_wraps
)

from validate_cleaning import (
    validate_cleaned_document,
    validate_structural_cleaning,
    validate_stage_three
)

from ingest import ROOT, HANDOVER, ingest
from profiling import profile_file, profile_files, calculate_sha256
from filter import (
    load_review_decisions,
    validate_review_decisions,
    filter_documents,
    export_filtering_manifest,
)



STAGING_DIR = ROOT / "data" / "staging" / "contracts"
CLEAN_DIR = ROOT / "data" / "clean" / "contracts"
PARTIAL_DIR = ROOT / "data" / "clean" / "partial_contracts"
PARTIAL_DOCUMENTS = {
    "partner_desk_handover/contracts/doc_4857.txt": {
        "completeness_status": "truncated",
        "reason": "Source ends abruptly during indemnification provisions."
    },
    "partner_desk_handover/contracts/doc_5288.txt": {
        "completeness_status": "missing_amendment_content",
        "reason": (
            "An amendment heading appears on the final page without "
            "substantive amendment content."
        )
    }
}

def rename_with_retry(
    source: Path,
    destination: Path,
    attempts: int = 8,
    initial_delay: float = 0.2
) -> Path:

    if attempts < 1:

        raise ValueError("Attempts must be at least 1")

    for attempt in range(attempts):

        if destination.exists():

            raise FileExistsError(
                f"Rename destination already exists: "
                f"{destination}"
            )

        try:

            return source.rename(destination)

        except PermissionError as error:

            windows_error = getattr(
                error,
                "winerror",
                None
            )

            retryable_errors = {5, 32, 33}

            if (

                windows_error not in retryable_errors

                or attempt == attempts - 1

            ):

                raise

            delay = min(
                initial_delay * (2 ** attempt),
                2.0
            )

            print(

                f"Temporary directory rename failure. "

                f"Retry {attempt + 1}/{attempts - 1} "

                f"after {delay:.2f}s"

            )

            time.sleep(delay)

    raise RuntimeError("Directory rename did not complete")


def select_eligible_documents(profiles, decisions):

    profile_paths = {
        profile["source_path"]
        for profile in profiles
    }

    decision_index = {}

    for decision in decisions:

        source_path = decision["source_path"]

        if source_path in decision_index:
            raise RuntimeError(
                f"Duplicate filtering decision: {source_path}"
            )

        decision_index[source_path] = decision

    decision_paths = set(decision_index)

    if profile_paths != decision_paths:

        missing = profile_paths - decision_paths
        unknown = decision_paths - profile_paths

        raise RuntimeError(
            f"Invalid filtering decisions. "
            f"Missing: {missing}, Unknown: {unknown}"
        )

    eligible = []

    for profile in profiles:

        source_path = profile["source_path"]

        decision = decision_index[source_path]

        if decision["status"] == "ready_for_cleaning":

            eligible.append(
                (profile, decision)
            )

    return eligible


def prepare_verified_source_remediation(files, profiles):
    from validate_references import (
        DOC_9042_SOURCE_PATH,
        apply_verified_suffix_remediation,
        audit_doc_9042,
    )

    audit = audit_doc_9042(files, profiles)
    if audit["status"] != "verified":
        return profiles, {}, audit

    source_file = next(
        file for file in files
        if file["source_path"] == DOC_9042_SOURCE_PATH
    )
    source_profile = next(
        profile for profile in profiles
        if profile["source_path"] == DOC_9042_SOURCE_PATH
    )
    retained_bytes, record = apply_verified_suffix_remediation(
        source_file["raw_bytes"],
        audit
    )
    remediated_file = dict(source_file)
    remediated_file["raw_bytes"] = retained_bytes
    remediated_file["size_bytes"] = len(retained_bytes)
    remediated_profile = profile_file(remediated_file)
    remediated_profile["sha256"] = source_profile["sha256"]
    remediated_profile["size_bytes"] = source_profile["size_bytes"]
    remediated_profile["source_remediation"] = record

    updated_profiles = [
        remediated_profile
        if profile["source_path"] == DOC_9042_SOURCE_PATH
        else profile
        for profile in profiles
    ]
    return updated_profiles, {DOC_9042_SOURCE_PATH: record}, audit


def build_corpus(
    archive_path=HANDOVER,
    staging_dir=STAGING_DIR,
    clean_dir=CLEAN_DIR
):

    files = ingest(archive_path)
    profiles = profile_files(files)
    profiles, source_remediations, remediation_audit = (
        prepare_verified_source_remediation(files, profiles)
    )

    reviews = load_review_decisions(
        ROOT / "config" / "document_reviews.json"
    )
    canonical_choices = load_review_decisions(
        ROOT / "config" / "canonical_choices.json"
    )
    near_duplicate_reviews = load_review_decisions(
        ROOT / "config" / "near_duplicate_reviews.json"
    )

    review_errors = validate_review_decisions(
        profiles,
        reviews
    )

    if review_errors:
        raise ValueError(
            "Review configuration validation failed: "
            + "; ".join(review_errors)
        )

    filtering_reviews = dict(reviews)
    if remediation_audit["status"] == "verified":
        source_path = remediation_audit["source_path"]
        filtering_reviews[source_path] = {
            **reviews[source_path],
            "decision": "approve",
            "reason": "Included after verified suffix remediation."
        }

    decisions = filter_documents(
        profiles,
        filtering_reviews,
        canonical_choices,
        near_duplicate_reviews
    )

    if len(decisions) != len(files):
        raise RuntimeError(
            "Every ingested file must have exactly one disposition"
        )

    source_paths = [
        profile["source_path"]
        for profile in profiles
    ]

    if len(source_paths) != len(set(source_paths)):
        raise RuntimeError(
            "Ingested source paths are not unique"
        )

    unresolved = [
        decision
        for decision in decisions
        if decision["status"] == "review_pending"
    ]

    if unresolved:
        raise RuntimeError(
            "Corpus publication stopped: unresolved review decisions remain"
        )

    eligible = select_eligible_documents(
    profiles,
    decisions
    )

    filenames = [
        profile["filename"]
        for profile, decision in eligible
    ]

    if len(filenames) != len(set(filenames)):
        raise RuntimeError(
            "Eligible document filename collision detected"
        )

    staging_dir.parent.mkdir(
        parents=True,
        exist_ok=True
    )
    clean_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_dir = staging_dir.parent / (
        ".contracts.tmp"
    )

    if temporary_dir.exists():
        shutil.rmtree(temporary_dir)

    temporary_dir.mkdir(parents=True)

    manifest = {
        "archive": str(archive_path),
        "documents": [],
        "clean_corpus": str(clean_dir),
        "published": False
    }

    for profile, decision in eligible:

        if profile["decode_status"] != "success":
            raise RuntimeError(
                f"{profile['source_path']}: strict decoding failed"
            )

        output_path = temporary_dir / profile["filename"]
        text = profile["decoded_text"]
        output_bytes = text.encode("utf-8")
        output_path.write_bytes(output_bytes)

        document_record = {
            "filename": profile["filename"],
            "source_path": profile["source_path"],
            "raw_sha256": profile["sha256"],
            "output_sha256": hashlib.sha256(
                output_bytes
            ).hexdigest(),
            "status": decision["status"],
            "reason": decision["reason"]
        }
        if profile["source_path"] in source_remediations:
            document_record["source_remediation"] = (
                source_remediations[profile["source_path"]]
            )
        manifest["documents"].append(document_record)

    manifest["documents"].sort(
        key=lambda item: item["source_path"]
    )
    manifest["published"] = True

    (temporary_dir / "corpus_manifest.json").write_text(
    json.dumps(manifest, indent=2),
    encoding="utf-8"
    )

    backup_dir = staging_dir.parent / ".contracts.backup"

    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    if staging_dir.exists():
        staging_dir.rename(backup_dir)

    try:
        temporary_dir.rename(staging_dir)
    except Exception:
        if backup_dir.exists():
            backup_dir.rename(staging_dir)
        raise

    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    export_filtering_manifest(
        decisions,
        ROOT / "results" / "filtering_manifest.csv"
    )

    return {
        "staging_dir": staging_dir,
        "clean_dir": clean_dir,
        "documents": len(eligible),
        "dispositions": len(decisions),
        "manifest": manifest
    }


def build_clean_corpus(
    staging_dir=STAGING_DIR,
    clean_dir=CLEAN_DIR
):

    staging_manifest_path = (
        staging_dir / "corpus_manifest.json"
    )

    if not staging_manifest_path.exists():
        raise RuntimeError(
            "Staging corpus manifest is missing"
        )

    with open(
        staging_manifest_path,
        "r",
        encoding="utf-8"
    ) as file:
        staging_manifest = json.load(file)

    staged_documents = staging_manifest["documents"]
    staged_paths = []
    clean_documents = []

    clean_dir.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_dir = clean_dir.parent / ".contracts-clean.tmp"

    if temporary_dir.exists():
        shutil.rmtree(temporary_dir)

    temporary_dir.mkdir(parents=True)

    for item in staged_documents:

        filename = item["filename"]
        staged_path = staging_dir / filename

        if not staged_path.exists():
            raise RuntimeError(
                f"Staged document missing: {filename}"
            )

        staged_bytes = staged_path.read_bytes()
        staged_sha256 = hashlib.sha256(
            staged_bytes
        ).hexdigest()

        if staged_sha256 != item["output_sha256"]:
            raise RuntimeError(
                f"Staged document hash mismatch: {filename}"
            )

        staged_text = staged_bytes.decode("utf-8")


# -------------------------
# Stage 1 Cleaning
# -------------------------

        stage_one = clean_stage_one(staged_text)

        stage_one_text = stage_one["cleaned_text"]

        stage_one_validation = validate_cleaned_document(
            staged_text,
            stage_one_text,
            stage="stage_one",
            filename=filename
        )

        if not stage_one_validation["is_valid"]:

         raise RuntimeError(
        f"Stage 1 validation failed for {filename}: "
        f"{stage_one_validation['errors']}"
            )


# -------------------------
# Stage 2 Cleaning
# -------------------------

        stage_two = clean_stage_two(
     stage_one_text,
    filename=filename
    )

        stage_two_text = stage_two["cleaned_text"]


# General validation

        validation = validate_cleaned_document(
        stage_one_text,
        stage_two_text,
        stage="stage_two",
        filename=filename
    )


# Structural validation

        structural_validation = (
    validate_structural_cleaning(
        stage_one_text,
        stage_two_text,
        stage_two["audit"]["removed_lines"]
    )
)


# Check both validation results

        if not validation["is_valid"]:

            raise RuntimeError(
        f"Stage 2 validation failed for {filename}: "
        f"{validation['errors']}"
    )

        if not structural_validation["is_valid"]:

            raise RuntimeError(
        f"Structural validation failed for {filename}"
    )

        broken_word_result = repair_verified_broken_words(
            stage_two_text,
            filename
        )

        hard_wrap_result = repair_verified_hard_wraps(
            broken_word_result["cleaned_text"],
            filename
        )

        cleaned_text = hard_wrap_result["cleaned_text"]
        transformations = (
            broken_word_result["repairs"]
            + hard_wrap_result["repairs"]
        )

        stage_two_sha256 = hashlib.sha256(
            stage_two_text.encode("utf-8")
        ).hexdigest()

        document_identity = {
            "filename": filename,
            "source_path": item["source_path"],
            "raw_sha256": item["raw_sha256"],
            "stage_two_sha256": stage_two_sha256
        }

        stage_three_validation = validate_stage_three(
            stage_two_text,
            cleaned_text,
            transformations,
            expected_identity=document_identity,
            output_identity=document_identity
        )

        if not stage_three_validation["is_valid"]:
            raise RuntimeError(
                f"Stage 3 validation failed for {filename}: "
                f"{stage_three_validation['errors']}"
            )


# Convert validated text into bytes

        cleaned_bytes = cleaned_text.encode("utf-8")

        output_path = temporary_dir / filename
        output_path.write_bytes(cleaned_bytes)
        staged_paths.append(filename)

        clean_document = {

    # Document identity

    "filename": filename,

    "source_path": item["source_path"],


    # Document provenance

    "raw_sha256": item["raw_sha256"],

    "staged_sha256": staged_sha256,

    "stage_one_sha256": hashlib.sha256(
        stage_one_text.encode("utf-8")
    ).hexdigest(),

    "stage_two_output_sha256": stage_two_sha256,

    "clean_sha256": hashlib.sha256(
        cleaned_bytes
    ).hexdigest(),


    # Cleaning transformations

    "transformations": (
        stage_one["transformations"]
        + stage_two["transformations"]
    ),


    # Validation results

    "stage_one_validation": stage_one_validation,

    "validation": validation,

    "structural_validation": structural_validation,


    # Stage 2 investigation and removal evidence

    "stage_two_audit": stage_two["audit"],

    # Stage 3 edit evidence and review queue

    "stage_three_transformations": transformations,

    "broken_word_candidates": (
        broken_word_result["candidates"]
    ),

    "broken_word_repair_count": len(
        broken_word_result["repairs"]
    ),

    "remaining_unresolved_broken_word_candidates": (
        broken_word_result["unresolved"]
    ),

    "hard_wrap_candidates": (
        hard_wrap_result["candidates"]
    ),

    "hard_wrap_repair_count": len(
        hard_wrap_result["repairs"]
    ),

    "stage_three_validation": stage_three_validation,

    "remaining_unresolved_structural_candidates": {
        "unverified_page_markers": (
            stage_two["audit"]["unverified_page_markers"]
        ),
        "repeated_lines": (
            stage_two["audit"]["remaining_repeated_lines"]
        ),
        "broken_words": (
            broken_word_result["unresolved"]
        ),
        "hard_wraps": (
            hard_wrap_result["unresolved"]
        )
    }
        }
        if item.get("source_remediation"):
            clean_document["source_remediation"] = (
                item["source_remediation"]
            )
        clean_documents.append(clean_document)

    if len(staged_paths) != len(set(staged_paths)):
        raise RuntimeError(
            "Clean corpus filename collision detected"
        )

    clean_documents.sort(
        key=lambda item: item["source_path"]
    )

    clean_manifest = {
        "source_archive": staging_manifest["archive"],
        "documents": clean_documents,
        "cleaning_scope": "stage_three"
    }

    (temporary_dir / "corpus_manifest.json").write_text(
        json.dumps(clean_manifest, indent=2),
        encoding="utf-8"
    )

    backup_dir = clean_dir.parent / ".contracts-clean.backup"

    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    if clean_dir.exists():
        rename_with_retry(
            clean_dir,
            backup_dir
            )
    try:
        rename_with_retry(
        temporary_dir,
        clean_dir
        )
    except Exception:
        if backup_dir.exists():
            rename_with_retry(
            backup_dir,
            clean_dir
            )
        raise

    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    return {
        "clean_dir": clean_dir,
        "documents": len(clean_documents),
        "manifest": clean_manifest
    }


def build_partial_corpus(
    archive_path=HANDOVER,
    partial_dir=PARTIAL_DIR,
    register_path=ROOT / "data" / "clean" / "register" / "normalized_register.csv"
):
    source_files = {
        file["source_path"]: file
        for file in ingest(archive_path)
    }
    missing_sources = set(PARTIAL_DOCUMENTS) - set(source_files)

    if missing_sources:
        raise RuntimeError(
            "Partial contract sources are missing: "
            + ", ".join(sorted(missing_sources))
        )

    partial_files = [
        source_files[source_path]
        for source_path in sorted(PARTIAL_DOCUMENTS)
    ]
    partial_profiles = profile_files(partial_files)

    if len(partial_profiles) != len(PARTIAL_DOCUMENTS):
        raise RuntimeError("Partial source inventory is incomplete")

    register_references = set()

    with register_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as register_file:
        for record in csv.DictReader(register_file):
            reference = (record.get("FILE_REF_NORMALIZED") or "").strip()
            if reference:
                register_references.add(reference.casefold())

    partial_dir = Path(partial_dir)
    partial_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = partial_dir.parent / ".partial-contracts-staging.tmp"
    working_dir = partial_dir.parent / ".partial-contracts-working"
    backup_dir = partial_dir.parent / ".partial-contracts.backup"

    for temporary_path in (staging_dir, working_dir):
        if temporary_path.exists():
            shutil.rmtree(temporary_path)
    staging_dir.mkdir(parents=True)

    staged_documents = []

    for profile in partial_profiles:
        source_path = profile["source_path"]
        filename = profile["filename"]

        if profile["decode_status"] != "success":
            raise RuntimeError(
                f"{source_path}: strict decoding failed"
            )
        if profile.get("is_blank"):
            raise RuntimeError(
                f"{source_path}: partial contract has no usable text"
            )

        staged_bytes = profile["decoded_text"].encode("utf-8")
        (staging_dir / filename).write_bytes(staged_bytes)
        staged_documents.append({
            "filename": filename,
            "source_path": source_path,
            "raw_sha256": profile["sha256"],
            "output_sha256": hashlib.sha256(staged_bytes).hexdigest(),
            "status": "partial_evidence",
            "reason": PARTIAL_DOCUMENTS[source_path]["reason"]
        })

    staging_manifest = {
        "archive": str(archive_path),
        "documents": staged_documents,
        "clean_corpus": str(partial_dir),
        "published": True
    }
    (staging_dir / "corpus_manifest.json").write_text(
        json.dumps(staging_manifest, indent=2),
        encoding="utf-8"
    )

    result = build_clean_corpus(staging_dir, working_dir)
    manifest = result["manifest"]

    for document in manifest["documents"]:
        details = PARTIAL_DOCUMENTS[document["source_path"]]
        document.update({
            "completeness_status": details["completeness_status"],
            "completeness_reason": details["reason"],
            "primary_index_eligible": False,
            "register_reference_available": (
                document["filename"].casefold() in register_references
            )
        })

    manifest["cleaning_scope"] = "stage_three_partial_evidence"
    (working_dir / "corpus_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8"
    )

    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    if partial_dir.exists():
        partial_dir.rename(backup_dir)

    try:
        working_dir.rename(partial_dir)
    except Exception:
        if backup_dir.exists():
            backup_dir.rename(partial_dir)
        raise

    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    if staging_dir.exists():
        shutil.rmtree(staging_dir)

    return {
        "partial_dir": partial_dir,
        "documents": len(manifest["documents"]),
        "manifest": manifest
    }


def print_stage_two_summary(manifest):

    documents = manifest["documents"]

    audits = [
        document["stage_two_audit"]
        for document in documents
    ]

    print("\nStage 2 Cleaning Summary")

    print("Documents processed:", len(documents))

    print(
        "Page candidates:",
        sum(a["page_candidates"] for a in audits)
    )

    print(
        "Page markers removed:",
        sum(a["page_markers_removed"] for a in audits)
    )

    print(
        "Unverified page markers:",
        sum(a["unverified_page_markers"] for a in audits)
    )

    print(
        "Repeated source lines removed:",
        sum(a["source_lines_removed"] for a in audits)
    )

    print(
        "Repeated-line candidates before:",
        sum(
            a["repeated_line_candidates_before"]
            for a in audits
        )
    )

    print(
        "Repeated-line candidates remaining:",
        sum(
            a["repeated_line_candidates_after"]
            for a in audits
        )
    )

    print(
    "Running headers removed:",
    sum(
        a["running_headers_removed"]
        for a in audits
    )
)

    print(
        "Structural validation passed:",
        sum(
            d["structural_validation"]["is_valid"]
            for d in documents
        )
    )

    print("\nStage 3 Cleaning Summary")
    print(
        "Broken-word candidates:",
        sum(len(d["broken_word_candidates"]) for d in documents)
    )
    print(
        "Broken-word repairs:",
        sum(d["broken_word_repair_count"] for d in documents)
    )
    print(
        "Unresolved broken-word candidates:",
        sum(
            len(d["remaining_unresolved_broken_word_candidates"])
            for d in documents
        )
    )
    print(
        "Hard-wrap candidates:",
        sum(len(d["hard_wrap_candidates"]) for d in documents)
    )
    print(
        "Hard-wrap repairs:",
        sum(d["hard_wrap_repair_count"] for d in documents)
    )
    print(
        "Stage 3 validations passed:",
        sum(
            d["stage_three_validation"]["is_valid"]
            for d in documents
        )
    )

def main():

    result = build_corpus()
    print(
        "Corpus staging completed:",
        result["documents"],
        "documents"
    )
    print(
        "Staging path:",
        result["staging_dir"]
    )
    clean_result = build_clean_corpus(
        result["staging_dir"],
        result["clean_dir"]
    )
    partial_result = build_partial_corpus()

    print_stage_two_summary(
    clean_result["manifest"]
)
    print(
        "Clean corpus built:",
        clean_result["documents"],
        "documents"
    )
    print(
        "Clean path:",
        clean_result["clean_dir"]
    )
    print(
        "Partial evidence corpus built:",
        partial_result["documents"],
        "documents"
    )
    print(
        "Partial corpus path:",
        partial_result["partial_dir"]
    )
    from validate_references import validate_reference_data
    reference_result = validate_reference_data()
    print(
        "Reference validation rows:",
        reference_result["register_rows"]
    )


if __name__ == "__main__":
    main()
