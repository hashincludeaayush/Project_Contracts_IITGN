from ingest import ingest, HANDOVER

from profiling import (
    profile_files,
    inspect_document_profile
)

def get_review_reasons(profile):

    reasons = []

    semantic = profile.get("semantic_profile") or {}
    completeness = profile.get("completeness_profile") or {}
    structure = profile.get("structural_profile") or {}

    # Semantic problems
    if semantic.get("draft_indicators", {}).get(
        "draft_indicator_count", 0
    ) > 0:
        reasons.append("possible_draft")

    if semantic.get("non_contract_indicators", {}).get(
        "non_contract_indicator_count", 0
    ) > 0:
        reasons.append("possible_non_contract")

    if semantic.get("suspicious_instructions", {}).get(
        "suspicious_instruction_count", 0
    ) > 0:
        reasons.append("possible_prompt_injection")

    # Completeness problems
    flags = completeness.get("completeness_flags", [])

    for flag in flags:
        reasons.append(flag)

    # Structural problems
    markup = structure.get("html_markup", {})

    if markup.get("html_tag_count", 0) > 0:
        reasons.append("html_markup_present")

    if markup.get("html_entity_count", 0) > 0:
        reasons.append("html_entities_present")

    if structure.get("broken_words", {}).get(
        "broken_word_count", 0
    ) > 0:
        reasons.append("broken_word_candidates")

    if structure.get("repeated_lines"):
        reasons.append("repeated_line_candidates")

    return reasons

def build_review_queue(profiles):

    queue = []

    for p in profiles:

        if p["domain"] != "contracts":
            continue

        if p["file_type"] != "text":
            continue

        if p["decode_status"] != "success":
            continue

        reasons = get_review_reasons(p)

        if reasons:

            queue.append({
                "filename": p["filename"],
                "source_path": p["source_path"],
                "sha256": p["sha256"],
                "word_count": p["word_count"],
                "review_reasons": reasons
            })

    return queue

def print_review_queue(queue):

    print(f"\nDocuments requiring review: {len(queue)}")

    for document in queue:

        print("\nDocument:", document["filename"])

        print("Words:", document["word_count"])

        for reason in document["review_reasons"]:
            print(" -", reason)

from pprint import pprint


def inspect_completeness(profiles, filename):

    matches = [
        p for p in profiles
        if p["filename"] == filename
        or p["source_path"] == filename
    ]

    if len(matches) != 1:
        print("Document missing or ambiguous.")
        return

    p = matches[0]

    completeness = p.get("completeness_profile")

    if not completeness:
        print("No completeness profile available.")
        return

    print("\nDocument:", p["filename"])

    print("Word count:", p["word_count"])

    print("\nCompleteness flags:")
    pprint(completeness["completeness_flags"])

    print("\nDocument boundaries:")
    pprint(completeness["document_boundaries"])

    print("\nMultiple agreement findings:")
    pprint(completeness["multiple_agreement_profile"])


def main():

    files = ingest(HANDOVER)

    profiles = profile_files(files)

    review_queue = build_review_queue(profiles)

    print_review_queue(review_queue)

    summarize_review_queue(review_queue)

    inspect_completeness(profiles, "doc_3147.txt")
    

    # while True:

    #     filename = input(
    #         "\nEnter filename (or exit): "
    #     ).strip()

    #     if filename.lower() == "exit":
    #         break

    #     inspect_document_profile(
    #         profiles,
    #         filename
    #     )


from collections import Counter


def summarize_review_queue(queue):

    reason_counts = Counter()

    for document in queue:

        for reason in document["review_reasons"]:

            reason_counts[reason] += 1

    print("\nReview reason distribution:")

    for reason, count in reason_counts.most_common():

        print(f"{reason}: {count}")

if __name__ == "__main__":
    main()