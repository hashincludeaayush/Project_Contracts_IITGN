import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLEAN_DIR = ROOT / "data" / "clean" / "contracts"


def load_clean_manifest():

    manifest_path = (
        CLEAN_DIR / "corpus_manifest.json"
    )

    with manifest_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)

from text_cleaner import (
    clean_stage_two,
    detect_page_markers
)


def investigate_remaining_page_markers(manifest):

    print("\nUnverified Page Markers")

    for document in manifest["documents"]:

        audit = document["stage_two_audit"]

        if audit["unverified_page_markers"] == 0:
            continue

        filename = document["filename"]

        text = (
            CLEAN_DIR / filename
        ).read_text(encoding="utf-8")

        candidates = detect_page_markers(text)

        print(f"\nDocument: {filename}")

        print(
            "Remaining page markers:",
            len(candidates)
        )

        for candidate in candidates:

            print(candidate)


def investigate_repeated_lines(manifest):

    print("\nRemaining Repeated-Line Candidates")

    for document in manifest["documents"]:

        audit = document["stage_two_audit"]

        candidates = audit[
            "remaining_repeated_lines"
        ]

        if not candidates:
            continue

        print(
            f"\nDocument: {document['filename']}"
        )

        for candidate in candidates:

            print(
                f"Count: {candidate['count']}"
            )

            print(
                f"Text: {candidate['text'][:200]}"
            )

            print(
                f"Positions: "
                f"{candidate['line_numbers']}"
            )

            print("-" * 50)


def verify_running_header_removal():

    text = (
        "HOSTING AGREEMENT\n"
        "Payment terms\n"
        "HOSTING AGREEMENT\n"
        "Termination terms"
    )

    result = clean_stage_two(
        text,
        filename="doc_1697.txt"
    )

    assert result["audit"]["running_headers_removed"] == 1
    assert result["cleaned_text"].count(
        "HOSTING AGREEMENT"
    ) == 1


def main():

    manifest = load_clean_manifest()

    investigate_remaining_page_markers(
        manifest
    )

    investigate_repeated_lines(
        manifest
    )

    verify_running_header_removal()


if __name__ == "__main__":
    main()