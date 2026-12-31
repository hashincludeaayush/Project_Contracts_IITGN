import re
from pathlib import Path

from ingest import ROOT


CLEAN_DIR = ROOT / "data" / "clean" / "contracts"
BROKEN_WORD_PATTERN = re.compile(
    r"(?P<left>[^\W\d_]+)-\r?\n(?P<right>[^\W\d_]+)",
    re.UNICODE
)


def detect_broken_word_candidates(text):

    candidates = []

    for match in BROKEN_WORD_PATTERN.finditer(text):

        left = match.group("left")
        right = match.group("right")
        joined = left + right
        hyphenated = left + "-" + right
        remaining_text = (
            text[:match.start()]
            + text[match.end():]
        )

        joined_found_elsewhere = re.search(
            rf"(?<!\w){re.escape(joined)}(?!\w)",
            remaining_text,
            flags=re.IGNORECASE
        ) is not None
        hyphenated_found_elsewhere = re.search(
            rf"(?<!\w){re.escape(hyphenated)}(?!\w)",
            remaining_text,
            flags=re.IGNORECASE
        ) is not None

        if hyphenated_found_elsewhere:
            classification = "possibly_intentional_hyphenation"
        elif joined_found_elsewhere:
            classification = "possible_extraction_damage"
        else:
            classification = "ambiguous_split_word"

        context_start = max(0, match.start() - 80)
        context_end = min(len(text), match.end() + 80)

        candidates.append({
            "original_text": match.group(),
            "proposed_joined_word": joined,
            "proposed_hyphenated_word": hyphenated,
            "start": match.start(),
            "end": match.end(),
            "context": text[context_start:context_end],
            "classification": classification,
            "joined_form_found_elsewhere": joined_found_elsewhere,
            "hyphenated_form_found_elsewhere": (
                hyphenated_found_elsewhere
            )
        })

    return candidates


def detect_hard_wrap_candidates(text, minimum_line_length=40):

    lines = text.splitlines()
    candidates = []

    for index in range(len(lines) - 1):

        first = lines[index]
        following = lines[index + 1]
        first_stripped = first.strip()
        following_stripped = following.lstrip()

        if not first_stripped.strip() or not following.strip():
            continue

        if len(first_stripped) < minimum_line_length:
            continue

        if re.search(r"[A-Za-z]$", first_stripped) is None:
            continue

        if re.match(r"[a-z]", following_stripped) is None:
            continue

        candidates.append({
            "first_line": first,
            "following_line": following,
            "first_line_number": index + 1,
            "following_line_number": index + 2,
            "proposed_joined_representation": (
                first_stripped + " " + following_stripped
            )
        })

    return candidates


def main():

    total_broken_words = 0
    total_hard_wraps = 0
    broken_word_documents = 0
    hard_wrap_documents = 0
    documents = sorted(CLEAN_DIR.glob("*.txt"))

    print("Stage 3 Cleaning Investigation (read-only)")

    for path in documents:

        text = path.read_text(encoding="utf-8")
        broken_words = detect_broken_word_candidates(text)
        hard_wraps = detect_hard_wrap_candidates(text)

        total_broken_words += len(broken_words)
        total_hard_wraps += len(hard_wraps)

        if broken_words:
            broken_word_documents += 1

        if hard_wraps:
            hard_wrap_documents += 1

        print(f"\nDocument: {path.name}")
        print("Broken-word candidates:", len(broken_words))

        for candidate in broken_words[:3]:
            print(
                " -",
                candidate["classification"],
                repr(candidate["original_text"]),
                "=>",
                candidate["proposed_joined_word"],
                "|",
                candidate["proposed_hyphenated_word"]
            )

        print("Hard-wrap candidates:", len(hard_wraps))

        for candidate in hard_wraps[:3]:
            print(
                " - lines",
                candidate["first_line_number"],
                "and",
                candidate["following_line_number"],
                "=>",
                candidate["proposed_joined_representation"]
            )

    print("\nCorpus Summary")
    print("Documents scanned:", len(documents))
    print("Documents with broken-word candidates:", broken_word_documents)
    print("Broken-word candidates:", total_broken_words)
    print("Documents with hard-wrap candidates:", hard_wrap_documents)
    print("Hard-wrap candidates:", total_hard_wraps)
    print("No files were modified.")


if __name__ == "__main__":
    main()
