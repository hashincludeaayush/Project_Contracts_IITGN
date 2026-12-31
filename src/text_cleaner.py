import re
import html
import re
from collections import Counter

from bs4 import BeautifulSoup

VERIFIED_RUNNING_HEADERS = {

    "doc_1707.txt": [
        "2THEMART / I-ESCROW CO-BRANDING AGREEMENT CONFIDENTIAL"
    ],

    "doc_2200.txt": [
        "PUROLATOR / PARCELWAY TRANSPORTATION AGREEMENT CONFIDENTIAL"
    ],

    "doc_4186.txt": [
        "FLEXTRONICS ISRAEL / INVASIX MANUFACTURING AGREEMENT CONFIDENTIAL"
    ],

    "doc_4861.txt": [
        "PREMIER NUTRITION / FONTERRA SUPPLY AGREEMENT CONFIDENTIAL"
    ],

    "doc_1697.txt": [
        "eGAIN COMMUNICATIONS CORPORATION",
        "HOSTING AGREEMENT"
    ],

    "doc_8527.txt": [
        "Distributor Agreement"
    ]
}

VERIFIED_BROKEN_WORDS = {
    "doc_7140.txt": {
        "agreement", "collectively", "proprietary", "exclusive",
        "reimburse", "therefore", "expressly", "reasonably",
        "information", "permission", "confidential", "liability",
        "voluntarily", "obligation", "obligated", "contemplated",
        "contractor", "circumstances", "including", "communications",
        "confirmed", "controversies", "authorized"
    },
    "doc_8527.txt": {
        "identified", "unreasonably", "discretion", "subsection",
        "demonstration", "knowledgeable", "significant", "effective",
        "exclusively", "protected", "customers", "conditions",
        "distributor", "transactions", "discrepancy", "submitted",
        "authorized", "documentation", "whichever", "requested",
        "unauthorized", "information", "confidentiality", "carefully",
        "furtherance", "disclosing", "confidential", "government",
        "anniversary", "intention", "inventory", "infringement",
        "construed", "agreement", "arbitration"
    },
    "doc_9132.txt": {
        "gamification", "clarified", "affiliates", "transactions",
        "franchisees", "independent", "specifically", "agreement",
        "particular", "advertising", "distribution", "arrangement",
        "franchisee", "franchisor", "managerial", "reasonable",
        "terminated", "transliterations", "disparage", "employees",
        "terminate", "connection", "consideration", "generally",
        "hereunder", "termination", "requested", "governing",
        "hereafter", "contemplated", "voluntary", "whatsoever",
        "including", "obligations", "entertainment"
    }
}

def detect_page_markers(text):

    pattern = re.compile(
        r"^\s*Page\s+(\d+)"
        r"(?:\s+of\s+(\d+))?\s*$",
        re.IGNORECASE
    )

    candidates = []

    for line_number, line in enumerate(
        text.split("\n"),
        start=1
    ):

        match = pattern.fullmatch(line)

        if match:

            candidates.append({
                "line_number": line_number,
                "text": line,
                "page_number": int(match.group(1)),
                "total_pages": (
                    int(match.group(2))
                    if match.group(2)
                    else None
                )
            })

    return candidates


def normalize_header_key(text):

    return " ".join(text.split()).casefold()


def verify_page_markers(
    candidates,
    filename=None
):

    explicit = [
        item for item in candidates
        if item["total_pages"] is not None
    ]

    standalone = [
        item for item in candidates
        if item["total_pages"] is None
    ]

    # Case 1: Explicit pagination

    if explicit:

        totals = {
            item["total_pages"]
            for item in explicit
        }

        if len(totals) != 1:
            return []

        total_pages = next(iter(totals))

        page_numbers = [
            item["page_number"]
            for item in explicit
        ]

        expected = list(
            range(1, total_pages + 1)
        )

        if total_pages < 2 or page_numbers != expected:
            return []

        verified = explicit.copy()

        # Previously investigated exception
        if filename == "doc_4861.txt":

            if (
                len(standalone) == 1
                and standalone[0]["page_number"] == 1
                and total_pages == 14
                and explicit[0]["line_number"]
                < standalone[0]["line_number"]
                < explicit[1]["line_number"]
            ):

                verified.extend(standalone)

        return verified

    # Case 2: Standalone pagination sequence

    if len(standalone) < 2:
        return []

    page_numbers = [
        item["page_number"]
        for item in standalone
    ]

    expected = list(
        range(1, len(standalone) + 1)
    )

    if page_numbers == expected:
        return standalone

    return []

def detect_source_attribution(text):

    pattern = re.compile(
    r"^Source:\s*.+?,\s*"
    r"(?:10-K405|10-12G|10-[KQ]|8-K|"
    r"S-\d+|F-\d+|20-F|40-F|6-K)"
    r"(?:/A)?,\s*"
    r"\d{1,2}/\d{1,2}/\d{4}$",
    re.IGNORECASE
)

    candidates = []

    for line_number, line in enumerate(
        text.split("\n"),
        start=1
    ):

        if pattern.fullmatch(line.strip()):

            candidates.append({
                "line_number": line_number,
                "text": line
            })

    return candidates

def select_verified_running_headers(
    text,
    filename
):

    approved_headers = {

        normalize_header_key(header)

        for header in VERIFIED_RUNNING_HEADERS.get(
            filename, []
        )
    }

    seen = set()

    removals = []

    for line_number, line in enumerate(
        text.split("\n"),
        start=1
    ):

        normalized = normalize_header_key(
            line
        )

        if normalized not in approved_headers:
            continue

        # Preserve first occurrence

        if normalized not in seen:

            seen.add(normalized)
            continue

        removals.append({
            "line_number": line_number,
            "text": line,
            "reason": "verified_running_header"
        })

    return removals

def select_repeated_source_lines(candidates):

    seen = set()
    removable = []

    for candidate in candidates:

        source = candidate["text"].strip()

        if source in seen:

            removable.append(candidate)

        else:

            seen.add(source)

    return removable
def detect_repeated_lines(text):

    lines = text.split("\n")

    normalized_lines = [
        line.strip()
        for line in lines
        if line.strip()
    ]

    frequencies = Counter(
        normalized_lines
    )

    candidates = []

    for line, count in frequencies.items():

        if count >= 2:

            positions = [
                line_number
                for line_number, original in enumerate(
                    lines,
                    start=1
                )
                if original.strip() == line
            ]

            candidates.append({
                "text": line,
                "count": count,
                "line_numbers": positions
            })

    return candidates

def normalize_line_endings(text):

    text = text.replace("\r\n", "\n")

    text = text.replace("\r", "\n")

    return text


def normalize_form_feeds(text):

    return text.replace("\f", "\n\n")

def is_html_document(text):

    return bool(
        re.search(
            r"^\s*(?:<!doctype\s+html[^>]*>\s*)?"
            r"<html\b[^>]*>",
            text,
            flags=re.IGNORECASE
        )
    )

def clean_html_markup(text):

    if not is_html_document(text):
        return text

    soup = BeautifulSoup(
        text,
        "html.parser"
    )

    body = soup.body

    if body is None:
        raise ValueError("HTML body not found")

    # Do not flatten tables without reviewing their structure.
    if body.find("table"):
        raise ValueError(
            "HTML table requires structure-aware parsing"
        )

    # Preserve block boundaries.
    for tag in body.find_all(
        ["p", "div", "br", "hr", "li",
         "h1", "h2", "h3", "h4", "h5", "h6"]
    ):

        tag.insert_after("\n")

    return body.get_text(
        separator="",
        strip=False
    )

def decode_html_entities(text):

    pattern = re.compile(
        r"&(?:#[0-9]+|#[xX][0-9a-fA-F]+"
        r"|[A-Za-z][A-Za-z0-9]+);"
    )

    return pattern.sub(
        lambda match: html.unescape(match.group()),
        text
    )

def clean_stage_one(text):

    transformations = []

    # 1. Normalize line endings
    updated = normalize_line_endings(text)

    if updated != text:
        transformations.append(
            "normalized_line_endings"
        )

    text = updated

    # 2. Normalize form feeds
    updated = normalize_form_feeds(text)

    if updated != text:
        transformations.append(
            "normalized_form_feeds"
        )

    text = updated

    # 3. Parse HTML OR decode plain-text entities
    if is_html_document(text):

        text = clean_html_markup(text)

        transformations.append("parsed_html")

    else:

        updated = decode_html_entities(text)

        if updated != text:

            transformations.append(
                "decoded_html_entities"
            )

        text = updated

    return {
        "cleaned_text": text,
        "transformations": transformations
    }

def remove_verified_lines(text, removals):

    lines = text.split("\n")

    removal_index = {}

    for item in removals:

        line_number = item["line_number"]

        if not 1 <= line_number <= len(lines):

            raise ValueError(
                f"Invalid line number: {line_number}"
            )

        if lines[line_number - 1] != item["text"]:

            raise ValueError(
                f"Removal evidence mismatch: "
                f"line {line_number}"
            )

        if line_number in removal_index:

            raise ValueError(
                f"Duplicate removal: line {line_number}"
            )

        removal_index[line_number] = item

    cleaned_lines = [
        line
        for line_number, line in enumerate(
            lines,
            start=1
        )
        if line_number not in removal_index
    ]

    return "\n".join(cleaned_lines)

def normalize_blank_lines(
    text,
    max_blank_lines=2
):

    cleaned_lines = []

    blank_count = 0

    for line in text.split("\n"):

        if not line.strip():

            blank_count += 1

            if blank_count <= max_blank_lines:

                cleaned_lines.append("")

        else:

            blank_count = 0
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines)

def clean_stage_two(text,filename=None):

    transformations = []

    # Step 1: Identify structural candidates

    page_candidates = detect_page_markers(text)

    verified_pages = verify_page_markers(
    page_candidates,
    filename
)

    source_candidates = detect_source_attribution(
        text
    )

    repeated_sources = select_repeated_source_lines(
        source_candidates
    )

    repeated_lines = detect_repeated_lines(text)

    verified_headers = (
    select_verified_running_headers(
        text,
        filename
    )
)

    # Step 2: Prepare evidence-based removals

    removals = []

    for item in verified_pages:

        removals.append({
            **item,
            "reason": "verified_page_marker"
        })

    for item in repeated_sources:

        removals.append({
            **item,
            "reason": "repeated_source_attribution"
        })

    for item in verified_headers:

        removals.append(item)

    # Step 3: Remove verified structural noise

    cleaned_text = remove_verified_lines(
        text,
        removals
    )

    if verified_pages:

        transformations.append(
            "removed_verified_page_markers"
        )

    if repeated_sources:

        transformations.append(
            "removed_repeated_source_attributions"
        )

    if verified_headers:

        transformations.append(
            "removed_verified_running_headers"
        )

    # Step 4: Normalize blank lines

    updated = normalize_blank_lines(
        cleaned_text
    )

    if updated != cleaned_text:

        transformations.append(
            "normalized_blank_lines"
        )

    cleaned_text = updated

    # Step 5: Re-profile remaining repeated lines

    remaining_repeated_lines = (
        detect_repeated_lines(cleaned_text)
    )

    return {
        "cleaned_text": cleaned_text,

        "transformations": transformations,

        "audit": {
            "page_candidates": len(
                page_candidates
            ),

            "page_markers_removed": len(
                verified_pages
            ),

            "unverified_page_markers": (
                len(page_candidates)
                - len(verified_pages)
            ),

            "source_candidates": len(
                source_candidates
            ),

            "source_lines_removed": len(
                repeated_sources
            ),

            "running_headers_removed": len(
                verified_headers
            ),

            "repeated_line_candidates_before": len(
                repeated_lines
            ),

            "repeated_line_candidates_after": len(
                remaining_repeated_lines
            ),

            "remaining_repeated_lines": (
                remaining_repeated_lines
            ),

            "removed_lines": removals
        }
    }


BROKEN_WORD_PATTERN = re.compile(
        r"(?P<left>[^\W\d_]+)-(?P<line_break>\r?\n)"
        r"(?P<right>[^\W\d_]+)",
        re.UNICODE
)

HARD_WRAP_MINIMUM_LENGTH = 40
_LIST_OR_CLAUSE_START = re.compile(
        r"^\s*(?:"
        r"\(?\d+(?:\.\d+)*(?:[.)])?"
        r"|[A-Za-z][.)]"
        r"|\([A-Za-z0-9]+\)"
        r"|[-*•]"
        r")\s+"
)
_SECTION_HEADING = re.compile(
        r"^\s*(?:section|article|schedule|exhibit|amendment|"
        r"appendix|annex)\b",
        re.IGNORECASE
)
_SIGNATURE_MARKER = re.compile(
        r"\b(?:in witness whereof|signature|signed by|"
        r"by:|name:|title:|/s/|accepted and agreed)\b",
        re.IGNORECASE
)


def detect_broken_word_occurrences(text):

        candidates = []

        for match in BROKEN_WORD_PATTERN.finditer(text):

            left = match.group("left")
            right = match.group("right")
            context_start = max(0, match.start() - 80)
            context_end = min(len(text), match.end() + 80)

            candidates.append({
                "original_text": match.group(),
                "proposed_joined_word": left + right,
                "proposed_hyphenated_word": left + "-" + right,
                "start": match.start(),
                "end": match.end(),
                "context": text[context_start:context_end]
            })

        return candidates


def select_approved_broken_word_replacements(
        candidates,
        filename
):

        approved_words = VERIFIED_BROKEN_WORDS.get(
            filename,
            set()
        )
        repairs = []
        unresolved = []

        for candidate in candidates:

            proposed = candidate["proposed_joined_word"]

            if proposed.casefold() not in approved_words:
                unresolved.append({
                    **candidate,
                    "review_flag": "word_not_in_verified_allowlist"
                })
                continue

            match = BROKEN_WORD_PATTERN.fullmatch(
                candidate["original_text"]
            )

            if match is None:
                unresolved.append({
                    **candidate,
                    "review_flag": "broken_word_evidence_invalid"
                })
                continue

            replacement = (
                match.group("left")
                + match.group("right")
            )

            repairs.append({
                "filename": filename,
                "stage": "broken_word",
                "original_text": candidate["original_text"],
                "replacement_text": replacement,
                "start": candidate["start"],
                "end": candidate["end"],
                "reason": (
                    "document-specific review confirms a single "
                    "word split by extraction at a line break"
                ),
                "verification_status": "verified"
            })

        return repairs, unresolved


def apply_verified_text_edits(text, edits):

        ordered = sorted(
            edits,
            key=lambda edit: (
                edit["start"],
                edit["end"]
            )
        )

        previous_end = -1

        for edit in ordered:

            start = edit["start"]
            end = edit["end"]

            if (
                not isinstance(start, int)
                or not isinstance(end, int)
                or start < 0
                or end < start
                or end > len(text)
            ):
                raise ValueError("Text edit has invalid character positions")

            if start < previous_end:
                raise ValueError("Text edits overlap")

            if text[start:end] != edit["original_text"]:
                raise ValueError("Text edit evidence does not match input")

            previous_end = end

        result = text

        for edit in reversed(ordered):
            result = (
                result[:edit["start"]]
                + edit["replacement_text"]
                + result[edit["end"]:]
            )

        return result


def repair_verified_broken_words(text, filename):

        candidates = detect_broken_word_occurrences(text)
        repairs, unresolved = (
            select_approved_broken_word_replacements(
                candidates,
                filename
            )
        )

        repaired_text = apply_verified_text_edits(
            text,
            repairs
        )
        repair_positions = {
            (repair["start"], repair["end"])
            for repair in repairs
        }
        unresolved_by_position = {
            (item["start"], item["end"]): item
            for item in unresolved
        }
        candidate_results = []

        for candidate in candidates:
            position = (
                candidate["start"],
                candidate["end"]
            )
            result = dict(candidate)

            if position in repair_positions:
                result["approval_status"] = "approved"
                result["review_flag"] = None
            else:
                result["approval_status"] = "unresolved"
                result["review_flag"] = unresolved_by_position[
                    position
                ]["review_flag"]

            candidate_results.append(result)

        return {
            "cleaned_text": repaired_text,
            "candidates": candidate_results,
            "repairs": repairs,
            "unresolved": unresolved
        }


def _is_hard_wrap_boundary(line):

        stripped = line.strip()

        if not stripped:
            return "blank_line"

        if stripped.lower().startswith("source:"):
            return "source_attribution"

        if re.fullmatch(r"(?:\[\*+\]\s*)+", stripped):
            return "redaction_only_line"

        if (
            _LIST_OR_CLAUSE_START.match(stripped)
            or _SECTION_HEADING.match(stripped)
        ):
            return "list_or_section_boundary"

        if _SIGNATURE_MARKER.search(stripped):
            return "signature_block"

        if "\t" in line or "|" in line:
            return "table_like_line"

        if re.search(r"\S\s{2,}\S", line):
            return "aligned_or_table_like_line"

        letters = re.findall(r"[A-Za-z]", stripped)

        if letters and sum(letter.isupper() for letter in letters) / len(letters) > 0.8:
            return "uppercase_heading"

        return None


def detect_hard_wrap_occurrences(text):

        candidates = []
        offset = 0
        lines = text.splitlines(keepends=True)

        for index in range(len(lines) - 1):

            first_with_ending = lines[index]
            following_with_ending = lines[index + 1]
            first = first_with_ending.rstrip("\r\n")
            following = following_with_ending.rstrip("\r\n")
            first_text = first.strip()
            following_text = following.lstrip(" \t")
            first_line_number = index + 1
            following_line_number = index + 2
            line_start = offset
            following_start = offset + len(first_with_ending)
            offset = following_start

            if not first_text or not following_text:
                continue

            if len(first_text) < HARD_WRAP_MINIMUM_LENGTH:
                continue

            if re.search(r"[A-Za-z]$", first_text) is None:
                continue

            if re.match(r"[a-z]", following_text) is None:
                continue

            left_boundary = _is_hard_wrap_boundary(first)
            right_boundary = _is_hard_wrap_boundary(following)
            reason = left_boundary or right_boundary

            edit_start = line_start + len(first.rstrip(" \t"))
            indentation = len(following) - len(following.lstrip(" \t"))
            edit_end = following_start + indentation
            original = text[edit_start:edit_end]

            candidates.append({
                "first_line": first,
                "following_line": following,
                "first_line_number": first_line_number,
                "following_line_number": following_line_number,
                "proposed_joined_representation": (
                    first_text + " " + following_text
                ),
                "start": edit_start,
                "end": edit_end,
                "original_text": original,
                "replacement_text": " ",
                "verification_status": (
                    "unresolved" if reason else "verified"
                ),
                "review_flag": reason,
                "reason": (
                    "consecutive lowercase continuation line within "
                    "a verified paragraph"
                    if reason is None
                    else "preserved because a structural boundary is possible"
                )
            })

        return candidates


def repair_verified_hard_wraps(text, filename):

        candidates = detect_hard_wrap_occurrences(text)
        repairs = []
        unresolved = []

        for candidate in candidates:

            record = {
                "filename": filename,
                "stage": "hard_wrap",
                "original_text": candidate["original_text"],
                "replacement_text": candidate["replacement_text"],
                "start": candidate["start"],
                "end": candidate["end"],
                "reason": candidate["reason"],
                "verification_status": candidate[
                    "verification_status"
                ],
                "first_line": candidate["first_line"],
                "following_line": candidate["following_line"],
                "first_line_number": candidate["first_line_number"],
                "following_line_number": candidate[
                    "following_line_number"
                ]
            }

            if candidate["verification_status"] == "verified":
                repairs.append(record)
            else:
                unresolved.append({
                    **candidate,
                    "filename": filename
                })

        repaired_text = apply_verified_text_edits(
            text,
            repairs
        )

        return {
            "cleaned_text": repaired_text,
            "candidates": candidates,
            "repairs": repairs,
            "unresolved": unresolved
        }