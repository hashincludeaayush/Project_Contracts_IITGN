import json

from ingest import ROOT, ingest, HANDOVER
from profiling import profile_files


def create_review_config():

    profiles = profile_files(ingest(HANDOVER))
    profiles_by_filename = {}

    for profile in profiles:
        profiles_by_filename.setdefault(
            profile["filename"],
            []
        ).append(profile)

    rows = [
        ("doc_1697.txt", "approve", "single hosting agreement with no exclusion requiring review"),
        ("doc_2200.txt", "approve", "single transportation agreement with execution block"),
        ("doc_3147.txt", "approve", "original agreement with substantive amendment preserved"),
        ("doc_5156.txt", "approve", "single HTML agreement with exhibit"),
        ("doc_6744.txt", "approve", "single agreement with separate signature page"),
        ("doc_7140.txt", "approve", "single reseller agreement with schedule"),
        ("doc_8527.txt", "approve", "single agreement with repeated page headings"),
        ("doc_9563.txt", "approve", "single agreement with repeated titles"),
        ("doc_4857.txt", "quarantine", "document ends abruptly during indemnification provisions"),
        ("doc_6836.txt", "approve", "agreement with exhibits and no unresolved security finding"),
        ("doc_8051.txt", "approve", "verified party indicators and signature fields"),
        ("doc_6592.txt", "exclude", "document is not a contract"),
        ("doc_6887.txt", "exclude", "explicitly marked DRAFT - NOT FOR EXECUTION"),
        ("doc_9042.txt", "quarantine", "contains model-directed prompt injection instructions"),
        ("doc_4684.txt", "approve", "ordinary contractual amendment provisions"),
        ("doc_5288.txt", "quarantine", "amendment heading appears on final page without substantive amendment body"),
        ("doc_9525.txt", "approve", "renewal and written amendment provisions remain contractual provisions"),
        ("doc_5150.txt", "approve", "ordinary amendments and waivers provisions"),
        ("doc_7003.txt", "approve", "references an amendment of a separate licence agreement")
    ]

    reviews = {}

    for filename, decision, reason in rows:

        matches = profiles_by_filename.get(filename, [])

        if len(matches) != 1:
            raise ValueError(
                f"{filename}: expected one ingested document, found {len(matches)}"
            )

        profile = matches[0]

        reviews[profile["source_path"]] = {
            "decision": decision,
            "reason": reason,
            "sha256": profile["sha256"]
        }

    return reviews


def create_near_duplicate_config():

    profiles = profile_files(ingest(HANDOVER))
    profiles_by_filename = {
        profile["filename"]: profile
        for profile in profiles
    }

    retained = profiles_by_filename["doc_3142.txt"]
    excluded = profiles_by_filename["doc_6887.txt"]
    paths = sorted([
        retained["source_path"],
        excluded["source_path"]
    ])

    return {
        "||".join(paths): {
            "canonical_path": retained["source_path"],
            "excluded_path": excluded["source_path"],
            "reason": "retain preferred supply agreement; exclude explicit DRAFT - NOT FOR EXECUTION document"
        }
    }


def main():

    config_dir = ROOT / "config"
    config_dir.mkdir(parents=True, exist_ok=True)

    review_path = config_dir / "document_reviews.json"
    near_duplicate_path = config_dir / "near_duplicate_reviews.json"
    canonical_path = config_dir / "canonical_choices.json"

    reviews = create_review_config()
    near_duplicates = create_near_duplicate_config()

    with open(review_path, "w", encoding="utf-8") as file:
        json.dump(reviews, file, indent=4)

    with open(near_duplicate_path, "w", encoding="utf-8") as file:
        json.dump(near_duplicates, file, indent=4)

    if not canonical_path.exists():
        canonical_choices = {
            "0d2edecafe20a5de97f47ed19b08e2df988b3471e3da810944017ec8675adba5":
            "partner_desk_handover/contracts/doc_1633.txt"
        }

        with open(canonical_path, "w", encoding="utf-8") as file:
            json.dump(canonical_choices, file, indent=4)

    print("Review and canonical configurations created.")


if __name__ == "__main__":
    main()
