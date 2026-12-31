import csv
import json
import re

from collections import Counter, defaultdict

from ingest import ingest, HANDOVER, ROOT
from profiling import profile_files, find_near_duplicates

def create_decision(
    profile,
    status,
    reason,
    canonical_path=None
):

    return {
        "filename": profile["filename"],
        "source_path": profile["source_path"],
        "domain": profile["domain"],
        "sha256": profile["sha256"],
        "status": status,
        "reason": reason,
        "canonical_path": canonical_path
    }

def check_basic_eligibility(profile):

    if profile["domain"] != "contracts":

        return create_decision(
            profile,
            "other_domain",
            "not_contract_domain"
        )

    if profile["file_type"] in {"system", "temporary"}:

        return create_decision(
            profile,
            "excluded",
            profile["file_type"] + "_file"
        )

    if profile["file_type"] != "text":

        return create_decision(
            profile,
            "review_pending",
            "unsupported_contract_file_type"
        )

    if profile["is_empty"]:

        return create_decision(
            profile,
            "quarantined",
            "empty_file"
        )

    if profile["decode_status"] != "success":

        return create_decision(
            profile,
            "quarantined",
            profile["decode_status"]
        )

    if profile.get("is_blank"):

        return create_decision(
            profile,
            "quarantined",
            "blank_document"
        )

    if (
        profile.get("null_count", 0) > 0
        or profile.get("replacement_count", 0) > 0
        or profile.get("control_char_count", 0) > 0
    ):

        return create_decision(
            profile,
            "review_pending",
            "decoded_text_quality_issue"
        )

    return None

def get_semantic_review_flags(profile):

    semantic = profile.get("semantic_profile") or {}
    completeness = profile.get("completeness_profile") or {}

    flags = []

    if not semantic or not completeness:
        flags.append("missing_content_profile")

    if semantic.get("draft_indicators", {}).get(
        "draft_indicator_count", 0
    ) > 0:
        flags.append("possible_draft")

    if semantic.get("non_contract_indicators", {}).get(
        "non_contract_indicator_count", 0
    ) > 0:
        flags.append("possible_non_contract")

    if semantic.get("suspicious_instructions", {}).get(
        "suspicious_instruction_count", 0
    ) > 0:
        flags.append("possible_prompt_injection")

    amendment_profile = semantic.get("amendment_indicators", {})

    if amendment_profile.get(
        "amendment_indicator_count", 0
    ) > 0:
        flags.append("amendment_review_required")

    important_flags = {
        "unusually_short_document",
        "no_agreement_title_detected",
        "no_party_indicators_detected",
        "no_execution_indicators_detected",
        "possible_multiple_agreements",
        "unusual_document_start"
    }

    for flag in completeness.get(
        "completeness_flags", []
    ):

        if flag in important_flags:
            flags.append(flag)

    return flags

def load_review_decisions(path):

    if not path.exists():
        return {}

    with open(path, "r", encoding="utf-8") as file:

        return json.load(file)

def check_semantic_eligibility(profile, reviews):

    flags = get_semantic_review_flags(profile)

    review = reviews.get(profile["source_path"])

    if review is not None:

        # Verify the reviewed file is unchanged
        if review.get("sha256") != profile["sha256"]:

            return create_decision(
                profile,
                "review_pending",
                "review_hash_mismatch"
            )

        decision = review.get("decision")
        reason = review.get("reason")

        if not reason:
            return create_decision(
                profile,
                "review_pending",
                "missing_review_reason"
            )

        if decision == "exclude":

            return create_decision(
                profile,
                "excluded",
                reason
            )

        if decision == "quarantine":

            return create_decision(
                profile,
                "quarantined",
                reason
            )

        if decision == "approve":

            if "possible_prompt_injection" in flags:
                return create_decision(
                    profile,
                    "quarantined",
                    "security_quarantine_required"
                )

            return create_decision(
                profile,
                "ready_for_cleaning",
                reason
            )

        return create_decision(
            profile,
            "review_pending",
            "unknown_review_decision"
        )

    # Unresolved findings require investigation
    if flags:

        return create_decision(
            profile,
            "review_pending",
            "; ".join(flags)
        )

    return create_decision(
        profile,
        "ready_for_cleaning",
        "passed_initial_filtering"
    )

def resolve_exact_duplicates(decisions, canonical_choices):

    hash_groups = defaultdict(list)

    for decision in decisions:

        if decision["status"] == "ready_for_cleaning":

            hash_groups[decision["sha256"]].append(
                decision
            )

    for file_hash, group in hash_groups.items():

        if len(group) <= 1:
            continue

        canonical_path = canonical_choices.get(file_hash)

        available_paths = {
            d["source_path"] for d in group
        }

        # Canonical document has not been verified
        if canonical_path not in available_paths:

            for decision in group:

                decision["status"] = "review_pending"

                decision["reason"] = (
                    "canonical_duplicate_selection_required"
                )

            continue

        # Preserve canonical and convert others into aliases
        for decision in group:

            if decision["source_path"] == canonical_path:
                continue

            decision["status"] = "duplicate_alias"

            decision["reason"] = "identical_sha256"

            decision["canonical_path"] = canonical_path

    return decisions


def validate_review_decisions(profiles, reviews):

    profile_by_path = {
        profile["source_path"]: profile
        for profile in profiles
    }

    valid_decisions = {
        "approve",
        "exclude",
        "quarantine"
    }

    errors = []

    for source_path, review in reviews.items():

        if not isinstance(source_path, str) or not source_path:
            errors.append("review_entry_missing_source_path")
            continue

        profile = profile_by_path.get(source_path)

        if profile is None:
            errors.append(
                f"{source_path}: corresponding_ingested_document_missing"
            )
            continue

        sha256 = review.get("sha256")

        if (
            not isinstance(sha256, str)
            or re.fullmatch(r"[0-9a-fA-F]{64}", sha256) is None
        ):
            errors.append(
                f"{source_path}: invalid_sha256"
            )
            continue

        if sha256.lower() != profile["sha256"].lower():
            errors.append(
                f"{source_path}: review_hash_mismatch"
            )

        if review.get("decision") not in valid_decisions:
            errors.append(
                f"{source_path}: unsupported_review_decision"
            )

        if not review.get("reason"):
            errors.append(
                f"{source_path}: missing_review_reason"
            )

    return errors


def resolve_near_duplicates(
    profiles,
    decisions,
    near_duplicate_reviews=None
):

    near_duplicate_reviews = (
        near_duplicate_reviews or {}
    )

    decision_by_path = {
        decision["source_path"]: decision
        for decision in decisions
    }

    pairs = find_near_duplicates(
        profiles,
        threshold=90
    )

    for pair in pairs:

        paths = sorted([
            pair["file1"],
            pair["file2"]
        ])
        pair_key = "||".join(paths)
        review = near_duplicate_reviews.get(pair_key)

        if review is None:

            for path in paths:
                decision = decision_by_path.get(path)

                if decision is not None:
                    decision["status"] = "review_pending"
                    decision["reason"] = (
                        "near_duplicate_pair_review_required"
                    )

            continue

        canonical_path = review.get("canonical_path")
        excluded_path = review.get("excluded_path")

        if (
            canonical_path not in paths
            or excluded_path not in paths
            or canonical_path == excluded_path
        ):

            for path in paths:
                decision = decision_by_path.get(path)

                if decision is not None:
                    decision["status"] = "review_pending"
                    decision["reason"] = (
                        "invalid_near_duplicate_pair_decision"
                    )

            continue

        canonical_decision = decision_by_path.get(
            canonical_path
        )
        excluded_decision = decision_by_path.get(
            excluded_path
        )

        if canonical_decision is not None:
            canonical_decision["reason"] = review["reason"]
            canonical_decision["status"] = "ready_for_cleaning"

        if excluded_decision is not None:
            excluded_decision["status"] = "excluded"
            excluded_decision["reason"] = review["reason"]
            excluded_decision["canonical_path"] = (
                canonical_path
            )

    return decisions

def filter_documents(
    profiles,
    reviews,
    canonical_choices,
    near_duplicate_reviews=None
):

    decisions = []

    for profile in profiles:

        decision = check_basic_eligibility(profile)

        if decision is None:

            decision = check_semantic_eligibility(
                profile,
                reviews
            )

        decisions.append(decision)

    decisions = resolve_exact_duplicates(
        decisions,
        canonical_choices
    )

    decisions = resolve_near_duplicates(
        profiles,
        decisions,
        near_duplicate_reviews
    )

    return decisions

def export_filtering_manifest(decisions, output_path):

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    columns = [
        "filename",
        "source_path",
        "domain",
        "sha256",
        "status",
        "reason",
        "canonical_path"
    ]

    with open(
        output_path,
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns
        )

        writer.writeheader()
        writer.writerows(decisions)


def print_filtering_summary(decisions):

    counts = Counter(
        d["status"] for d in decisions
    )

    print("\nFiltering summary:")

    for status, count in counts.items():

        print(f"{status}: {count}")

    print("\nTotal accounted files:", sum(counts.values()))

    print("\nDocuments requiring review:")

    for decision in decisions:

        if decision["status"] == "review_pending":

            print(
                decision["filename"],
                decision["reason"]
            )


def get_amendment_review_flags(profile):

    semantic = profile.get("semantic_profile") or {}
    amendment_profile = semantic.get(
        "amendment_indicators",
        {}
    )

    if amendment_profile.get(
        "amendment_indicator_count",
        0
    ) > 0:
        return ["amendment_review_required"]

    return []

def main():

    # 1. Ingestion
    files = ingest(HANDOVER)

    # 2. Profiling
    profiles = profile_files(files)

    # 3. Load verified decisions
    reviews = load_review_decisions(
        ROOT / "config" / "document_reviews.json"
    )

    # 4. Canonical selection pending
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
        print("\nReview configuration validation failed:")

        for error in review_errors:
            print(" -", error)

        return

    # 5. Apply filtering
    decisions = filter_documents(
        profiles,
        reviews,
        canonical_choices,
        near_duplicate_reviews
    )

    # 6. Display results
    print_filtering_summary(decisions)

    # 7. Export manifest
    export_filtering_manifest(
        decisions,
        ROOT / "results" / "filtering_manifest.csv"
    )

    # 8. Validate file accounting
    assert len(decisions) == len(files)

    print("\nFiltering completed.")
    print("Manifest generated successfully.")


if __name__ == "__main__":
    main()