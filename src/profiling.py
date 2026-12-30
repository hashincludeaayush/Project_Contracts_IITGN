from pathlib import Path, PurePosixPath
import hashlib
from collections import defaultdict, Counter
from pprint import pprint

import codecs
import re
import statistics

from charset_normalizer import from_bytes
from rapidfuzz import fuzz
from itertools import combinations

from ingest import ingest, HANDOVER

# 1. Classify business domain

def classify_domain(source_path):

    domains = {
        "contracts",
        "finance",
        "mail",
        "register",
        "reports"
    }

    parts = PurePosixPath(source_path).parts

    for part in parts[:-1]:

        if part.lower() in domains:
            return part.lower()

    return "documentation"

# 2. Classify file type

def classify_file_type(filename):

    extension = Path(filename).suffix.lower()

    if filename.startswith("~$"):
        return "temporary"

    if filename.lower() in {"thumbs.db", ".ds_store"}:
        return "system"

    if extension == ".txt":
        return "text"

    if extension == ".csv":
        return "csv"

    if extension == ".md":
        return "markdown"

    return "unknown"

# 3. Calculate SHA-256 hash

def calculate_sha256(raw_bytes):

    return hashlib.sha256(raw_bytes).hexdigest()

# 4. Profile individual file


def profile_file(file):

    profile = {
        "filename": file["filename"],
        "source_path": file["source_path"],
        "size_bytes": file["size_bytes"],

        "extension": Path(
            file["filename"]
        ).suffix.lower(),

        "domain": classify_domain(
            file["source_path"]
        ),

        "file_type": classify_file_type(
            file["filename"]
        ),

        "sha256": calculate_sha256(
            file["raw_bytes"]
        ),

        "is_empty": file["size_bytes"] == 0
    }

    # Initialize new profiling fields
    profile.update({
        "structural_profile": None,
        "semantic_profile": None,
        "completeness_profile": None,
        "bom_count": None,
        "form_feed_count": None,
        "non_ascii_count": None,
        "encoding": None,
        "decode_status": "not_applicable",
        "decoded_text": None,
        "normalized_sha256": None,
        "character_count": None,
        "word_count": None,
        "line_count": None,
        "blank_line_count": None,
        "average_word_length": None,
        "null_count": None,
        "replacement_count": None,
        "control_char_count": None,
        "is_blank": None
    })

    # Perform text profiling only on contract candidates
    if (
        profile["domain"] == "contracts"
        and profile["file_type"] == "text"
    ):

        raw_bytes = file["raw_bytes"]

        encoding, method = detect_encoding(raw_bytes)

        profile["encoding"] = encoding
        profile["encoding_method"] = method


        # 2. Strict decoding
        text, status = decode_text(
            raw_bytes,
            encoding
        )

        profile["decode_status"] = status

        profile["decoded_text"] = text

        if status == "success":

            # 3. Decoded text quality
            profile.update(
                check_decoded_text(text)
            )

            # 4. Document length statistics
            profile.update(
                document_length_stats(text)
            )

            # 5. Normalized text hashing
            profile["normalized_sha256"] = (
                calculate_normalized_hash(text)
            )

            # Structural profiling
            profile["structural_profile"] = (
                profile_structure(text)
            )

            # Semantic profiling
            profile["semantic_profile"] = (
                profile_semantics(text)
            )

            # Completeness profiling
            profile["completeness_profile"] = (
                profile_document_completeness(text)
            )

    return profile


# 5. Profile all files

def profile_files(files):

    profiles = []

    for file in files:

        profile = profile_file(file)

        profiles.append(profile)

    return profiles

# 6. Find exact duplicate groups

def find_exact_duplicates(profiles):

    hash_groups = defaultdict(list)

    for profile in profiles:

        file_hash = profile["sha256"]

        hash_groups[file_hash].append(
            profile["source_path"]
        )

    duplicates = {}

    for file_hash, paths in hash_groups.items():

        if len(paths) > 1:

            duplicates[file_hash] = paths

    return duplicates

# 7. Display profiling summary

def print_summary(profiles):

    print(f"\nTotal files: {len(profiles)}")

    domain_counts = Counter(
        p["domain"] for p in profiles
    )

    print("\nDomain distribution:")

    for domain, count in domain_counts.items():
        print(f"{domain}: {count}")

    type_counts = Counter(
        p["file_type"] for p in profiles
    )

    print("\nFile type distribution:")

    for file_type, count in type_counts.items():
        print(f"{file_type}: {count}")

    print("\nEmpty files:")

    for profile in profiles:

        if profile["is_empty"]:
            print(profile["source_path"])



def detect_encoding(raw_bytes):

    if not raw_bytes:
        return None, "empty_file"

    # 1. BOM-based detection

    if raw_bytes.startswith(
        (codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)
    ):
        return "utf-32", "bom"

    if raw_bytes.startswith(codecs.BOM_UTF8):
        return "utf-8-sig", "bom"

    if raw_bytes.startswith(
        (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
    ):
        return "utf-16", "bom"

    # 2. ASCII validation
    if b"\x00" not in raw_bytes:

        if raw_bytes.isascii():
            return "ascii", "ascii_validation"

        # 3. UTF-8 validation
        try:
            raw_bytes.decode("utf-8", errors="strict")

            return "utf-8", "utf8_validation"

        except UnicodeDecodeError:
            pass

    # 4. Statistical encoding detection
    result = from_bytes(raw_bytes).best()

    if result is None:
        return None, "detection_failed"

    detected = codecs.lookup(result.encoding).name

    # 5. Project-specific legacy encoding heuristic
    legacy_encodings = {
        "cp1250",
        "cp1252",
        "cp852",
        "iso8859-1",
        "iso8859-2"
    }

    punctuation_bytes = {
        0x91, 0x92, 0x93, 0x94,
        0x96, 0x97
    }

    if (
        detected in legacy_encodings
        and any(b in raw_bytes for b in punctuation_bytes)
        and b"\x00" not in raw_bytes
    ):

        try:
            raw_bytes.decode("cp1252", errors="strict")

            return "cp1252", "legacy_heuristic"

        except UnicodeDecodeError:
            pass

    # 6. Fallback
    return detected, "charset_normalizer"



def decode_text(raw_bytes, encoding):

    if not raw_bytes:
        return None, "empty_file"

    if encoding is None:
        return None, "unknown_encoding"

    try:

        text = raw_bytes.decode(
            encoding,
            errors="strict"
        )

        return text, "success"

    except (UnicodeDecodeError, LookupError):

        return None, "decode_failed"


def check_decoded_text(text):

    if text is None:
        return {}

    return {
        "null_count": text.count("\x00"),

        "replacement_count": text.count("\ufffd"),

        "bom_count": text.count("\ufeff"),

        "form_feed_count": text.count("\x0c"),

        "non_ascii_count": sum(
            ord(char) > 127
            for char in text
        ),

        "control_char_count": sum(
            (
                ord(char) < 32
                or 127 <= ord(char) <= 159
            )
            and char not in "\n\r\t\f"
            for char in text
        ),

        "is_blank": not text.strip()
    }



def document_length_stats(text):

    if text is None:
        return {}

    words = text.split()
    lines = text.splitlines()

    word_count = len(words)
    line_count = len(lines)

    return {
        "character_count": len(text),

        "word_count": word_count,

        "line_count": line_count,

        "blank_line_count": sum(
            not line.strip()
            for line in lines
        ),

        "average_word_length": (
            sum(len(word) for word in words)
            / word_count
            if word_count
            else 0
        )
    }


def corpus_length_stats(profiles):

    word_counts = []

    for profile in profiles:

        if (
            profile["domain"] == "contracts"
            and profile["file_type"] == "text"
            and profile.get("word_count") is not None
        ):

            word_counts.append(
                profile["word_count"]
            )

    if not word_counts:
        return {}

    return {
        "document_count": len(word_counts),

        "total_words": sum(word_counts),

        "min_words": min(word_counts),

        "max_words": max(word_counts),

        "mean_words": statistics.mean(word_counts),

        "median_words": statistics.median(word_counts),

        "std_words": statistics.pstdev(word_counts)
    }


def find_length_outliers(profiles):

    contracts = [
        p for p in profiles
        if p["domain"] == "contracts"
        and p["file_type"] == "text"
        and p.get("word_count") is not None
    ]

    counts = [
        p["word_count"] for p in contracts
    ]

    if len(counts) < 4:
        return []

    q1, q2, q3 = statistics.quantiles(
        counts,
        n=4,
        method="inclusive"
    )

    iqr = q3 - q1

    lower = max(0, q1 - 1.5 * iqr)
    upper = q3 + 1.5 * iqr

    outliers = []

    for profile in contracts:

        count = profile["word_count"]

        if count < lower or count > upper:

            outliers.append({
                "filename": profile["filename"],
                "word_count": count,
                "type": (
                    "short" if count < lower
                    else "long"
                )
            })

    return outliers

def find_short_documents(profiles, threshold=500):

    return [
        {
            "filename": p["filename"],
            "word_count": p["word_count"]
        }

        for p in profiles

        if p["domain"] == "contracts"
        and p["file_type"] == "text"
        and p.get("word_count") is not None
        and p["word_count"] < threshold
    ]

def normalize_for_comparison(text):

    text = text.removeprefix("\ufeff")

    text = re.sub(r"\s+", " ", text)

    text = text.strip()

    return text

def calculate_normalized_hash(text):

    if text is None:
        return None

    normalized_text = normalize_for_comparison(
        text
    )

    if not normalized_text:
        return None

    return hashlib.sha256(
        normalized_text.encode("utf-8")
    ).hexdigest()


def find_normalized_duplicates(profiles):

    groups = defaultdict(list)

    for profile in profiles:

        normalized_hash = profile.get(
            "normalized_sha256"
        )

        if normalized_hash is not None:

            groups[normalized_hash].append(
                profile
            )

    duplicates = []

    for normalized_hash, group in groups.items():

        raw_hashes = {
            p["sha256"] for p in group
        }

        if len(raw_hashes) > 1:

            duplicates.append({
                "normalized_sha256": normalized_hash,

                "files": [
                    p["source_path"]
                    for p in group
                ]
            })

    return duplicates

def print_text_quality_issues(profiles):

    for p in profiles:

        if p["decode_status"] != "success":
            continue

        if (
            p["null_count"] > 0
            or p["replacement_count"] > 0
            or p["control_char_count"] > 0
            or p["bom_count"] > 0
            or p["form_feed_count"] > 0
            or p["is_blank"]
        ):

            print({
                "filename": p["filename"],
                "encoding": p["encoding"],
                "null_count": p["null_count"],
                "replacement_count": p["replacement_count"],
                "control_char_count": p["control_char_count"],
                "bom_count": p["bom_count"],
                "form_feed_count": p["form_feed_count"],
                "non_ascii_count": p["non_ascii_count"],
                "is_blank": p["is_blank"]
            })

from difflib import unified_diff


def compare_documents(profiles, path1, path2):

    documents = {
        p["source_path"]: p["decoded_text"]

        for p in profiles

        if p.get("decoded_text") is not None
    }

    if path1 not in documents:
        print(f"Document not found: {path1}")
        return

    if path2 not in documents:
        print(f"Document not found: {path2}")
        return

    text1 = documents[path1]
    text2 = documents[path2]

    differences = unified_diff(
        text1.splitlines(),
        text2.splitlines(),
        fromfile=path1,
        tofile=path2,
        lineterm=""
    )

    for line in differences:
        print(line)


def calculate_similarity(text1, text2):

    normalized1 = normalize_for_comparison(text1)

    normalized2 = normalize_for_comparison(text2)

    return fuzz.ratio(
        normalized1,
        normalized2
    )


def find_near_duplicates(profiles, threshold=90):

    contracts = [
        p for p in profiles

        if p["domain"] == "contracts"
        and p["file_type"] == "text"
        and p.get("decoded_text")
        and p.get("normalized_sha256")
    ]

    # Normalize each document only once
    normalized_texts = {
        p["source_path"]: normalize_for_comparison(
            p["decoded_text"]
        )
        for p in contracts
    }

    near_duplicates = []

    for doc1, doc2 in combinations(contracts, 2):

        if doc1["sha256"] == doc2["sha256"]:
            continue

        if (
            doc1["normalized_sha256"]
            == doc2["normalized_sha256"]
        ):
            continue

        text1 = normalized_texts[doc1["source_path"]]
        text2 = normalized_texts[doc2["source_path"]]

        score = fuzz.ratio(
            text1,
            text2,
            score_cutoff=threshold
        )

        if score >= threshold:

            near_duplicates.append({
                "file1": doc1["source_path"],
                "file2": doc2["source_path"],
                "similarity": round(score, 2)
            })

    return sorted(
        near_duplicates,
        key=lambda x: x["similarity"],
        reverse=True
    )

def profile_whitespace(text):

    # Normalize line endings for measurement only
    normalized = text.replace("\r\n", "\n")
    normalized = normalized.replace("\r", "\n")

    lines = normalized.split("\n")

    return {
        "multiple_space_runs": len(
            re.findall(r" {2,}", text)
        ),

        "tab_count": text.count("\t"),

        "trailing_whitespace_lines": sum(
            line.endswith((" ", "\t"))
            for line in lines
        ),

        "excessive_blank_line_runs": len(
            re.findall(r"\n(?:[ \t]*\n){2,}", normalized)
        ),

        "crlf_count": text.count("\r\n"),

        "lf_count": (
            text.count("\n") - text.count("\r\n")
        ),

        "standalone_cr_count": (
            text.count("\r") - text.count("\r\n")
        )
    }

def profile_line_structure(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    if not lines:
        return {}

    char_counts = [
        len(line) for line in lines
    ]

    word_counts = [
        len(line.split()) for line in lines
    ]

    short_lines = sum(
        1 for count in word_counts
        if count <= 10
    )

    long_lines = sum(
        1 for count in word_counts
        if count >= 50
    )

    return {
        "non_empty_line_count": len(lines),

        "mean_chars_per_line": round(
            statistics.mean(char_counts), 2
        ),

        "median_chars_per_line": statistics.median(
            char_counts
        ),

        "max_chars_per_line": max(char_counts),

        "mean_words_per_line": round(
            statistics.mean(word_counts), 2
        ),

        "short_line_count": short_lines,

        "long_line_count": long_lines,

        "short_line_ratio": round(
            short_lines / len(lines), 4
        ),

        "long_line_ratio": round(
            long_lines / len(lines), 4
        )
    }

def detect_repeated_lines(
    text,
    min_occurrences=3,
    max_line_length=200
):

    line_positions = defaultdict(list)

    for line_number, line in enumerate(
        text.splitlines(), start=1
    ):

        normalized = re.sub(
            r"\s+", " ", line
        ).strip()

        if not normalized:
            continue

        if len(normalized) > max_line_length:
            continue

        line_positions[normalized].append(
            line_number
        )

    repeated_lines = []

    for line, positions in line_positions.items():

        if len(positions) >= min_occurrences:

            repeated_lines.append({
                "line": line,
                "count": len(positions),
                "positions": positions
            })

    return sorted(
        repeated_lines,
        key=lambda x: x["count"],
        reverse=True
    )

def detect_page_boundary_lines(text, boundary_size=3):

    pages = text.split("\f")

    if len(pages) <= 1:
        return {}

    header_candidates = Counter()
    footer_candidates = Counter()

    for page in pages:

        lines = [
            line.strip()
            for line in page.splitlines()
            if line.strip()
        ]

        if not lines:
            continue

        header_candidates.update(
            set(lines[:boundary_size])
        )

        footer_candidates.update(
            set(lines[-boundary_size:])
        )

    return {
        "page_segments": len(pages),

        "repeated_headers": {
            line: count
            for line, count in header_candidates.items()
            if count >= 2
        },

        "repeated_footers": {
            line: count
            for line, count in footer_candidates.items()
            if count >= 2
        }
    }

def detect_page_markers(text):

    explicit_pattern = re.compile(
        r"^\s*\[?\s*page\s+\d+"
        r"(?:\s*(?:of|/)\s*\d+)?"
        r"\s*\]?\s*$",
        re.IGNORECASE
    )

    ambiguous_pattern = re.compile(
        r"^\s*(?:"
        r"\d+"
        r"|-\s*\d+\s*-"
        r"|\d+\s*/\s*\d+"
        r")\s*$"
    )

    explicit_markers = []
    ambiguous_markers = []

    for line_number, line in enumerate(
        text.splitlines(), start=1
    ):

        if explicit_pattern.fullmatch(line):

            explicit_markers.append({
                "line_number": line_number,
                "text": line.strip()
            })

        elif ambiguous_pattern.fullmatch(line):

            ambiguous_markers.append({
                "line_number": line_number,
                "text": line.strip()
            })

    return {
        "explicit_page_markers": explicit_markers,

        "ambiguous_page_markers": ambiguous_markers,

        "form_feed_count": text.count("\f")
    }

def detect_html_markup(text):

    tag_pattern = re.compile(
        r"</?([a-zA-Z][a-zA-Z0-9:_-]*)"
        r"(?:\s+[^<>]*?)?\s*/?>"
    )

    entity_pattern = re.compile(
        r"&(?:#[0-9]+|#x[0-9a-fA-F]+"
        r"|[a-zA-Z][a-zA-Z0-9]+);"
    )

    comment_pattern = re.compile(
        r"<!--.*?-->",
        re.DOTALL
    )

    tags = tag_pattern.findall(text)

    entities = entity_pattern.findall(text)

    comments = comment_pattern.findall(text)

    return {
        "html_tag_count": len(tags),

        "html_tag_types": dict(
            Counter(tag.lower() for tag in tags)
        ),

        "html_entity_count": len(entities),

        "html_entity_types": dict(
            Counter(entities)
        ),

        "html_comment_count": len(comments),

        "html_tag_examples": [
            match.group()
            for match in list(
                tag_pattern.finditer(text)
            )[:5]
        ]
    }

def detect_broken_words(text):

    pattern = re.compile(
        r"\b([A-Za-z]+)[-\u00ad]"
        r"[ \t]*(?:\r\n|\r|\n)"
        r"[ \t]*([A-Za-z]+)\b"
    )

    candidates = []

    for match in pattern.finditer(text):

        candidates.append({
            "original": match.group(),

            "first_part": match.group(1),

            "second_part": match.group(2),

            "joined_candidate": (
                match.group(1) + match.group(2)
            ),

            "position": match.start()
        })

    return {
        "broken_word_count": len(candidates),
        "broken_word_examples": candidates[:10]
    }

def detect_hard_wrapping(text):

    lines = text.splitlines()

    candidates = []

    for i in range(len(lines) - 1):

        current = lines[i].strip()
        following = lines[i + 1].strip()

        if not current or not following:
            continue

        # Previous line ends without sentence punctuation
        # and next line starts with a lowercase letter
        if (
            current[-1].isalpha()
            and following[0].islower()
            and len(current.split()) >= 4
        ):

            candidates.append({
                "line_number": i + 1,
                "current_line": current[-80:],
                "next_line": following[:80]
            })

    return {
        "hard_wrap_candidate_count": len(candidates),

        "hard_wrap_examples": candidates[:10]
    }

def detect_clause_structure(text):

    patterns = {
        "numbered_clause": re.compile(
            r"^\s*\d+(?:\.\d+)*[.)]?"
            r"\s+[A-Za-z].*$"
        ),

        "article": re.compile(
            r"^\s*ARTICLE\s+[IVXLCDM\d]+\b.*$",
            re.IGNORECASE
        ),

        "section": re.compile(
            r"^\s*SECTION\s+\d+"
            r"(?:\.\d+)*\b.*$",
            re.IGNORECASE
        ),

        "schedule_or_exhibit": re.compile(
            r"^\s*(?:SCHEDULE|EXHIBIT|ANNEX|APPENDIX)"
            r"\s+[A-Z0-9]+\b.*$",
            re.IGNORECASE
        )
    }

    headings = []

    for line_number, line in enumerate(
        text.splitlines(), start=1
    ):

        for heading_type, pattern in patterns.items():

            if pattern.match(line):

                headings.append({
                    "line_number": line_number,

                    "type": heading_type,

                    "heading": line.strip()[:150]
                })

                break

    return {
        "clause_candidate_count": len(headings),

        "clause_types": dict(
            Counter(h["type"] for h in headings)
        ),

        "clause_examples": headings[:15]
    }

def detect_agreement_indicators(text):

    patterns = {
        "agreement_title": (
            r"\b(?:agreement|contract|deed|"
            r"memorandum of understanding)\b"
        ),

        "party_indicators": (
            r"\b(?:by and between|entered into between|"
            r"between the parties|between)\b"
        ),

        "effective_date_indicators": (
            r"\b(?:effective date|effective as of|"
            r"dated as of|made on)\b"
        ),

        "obligation_indicators": (
            r"\b(?:shall|hereby|agrees to|"
            r"undertakes to)\b"
        ),

        "termination_indicators": (
            r"\b(?:termination|terminate|expiration)\b"
        ),

        "governing_law_indicators": (
            r"\b(?:governing law|governed by|"
            r"construed in accordance with)\b"
        ),

        "execution_indicators": (
            r"\b(?:in witness whereof|signature|"
            r"signed by|executed by)\b"
        )
    }

    results = {}

    for name, pattern in patterns.items():

        search_text = (
            text[:2000]
            if name == "agreement_title"
            else text
        )

        matches = re.findall(
            pattern,
            search_text,
            flags=re.IGNORECASE
        )

        results[name] = len(matches)

    results["indicator_categories_present"] = sum(
        count > 0
        for count in results.values()
    )

    return results

def detect_draft_indicators(text):

    patterns = {
        "not_for_execution": r"\bnot for execution\b",

        "draft_version": (
            r"\bdraft\s+(?:v(?:ersion)?\s*)?\d+\b"
        ),

        "unsigned_draft": r"\bunsigned draft\b",

        "pending_signature": (
            r"\bpending signatures?"
            r"(?:\s+pages?)?\b"
        ),

        "subject_to_execution": (
            r"\bsubject to execution\b"
        ),

        "working_draft": r"\bworking draft\b",

        "for_discussion_only": (
            r"\bfor discussion (?:purposes )?only\b"
        ),

        "draft_heading": (
            r"(?im)^\s*DRAFT\s*$"
        )
    }

    findings = []

    for indicator, pattern in patterns.items():

        for match in re.finditer(
            pattern, text, re.IGNORECASE
        ):

            start = max(0, match.start() - 50)
            end = min(len(text), match.end() + 50)

            findings.append({
                "indicator": indicator,

                "matched_text": match.group(),

                "position": match.start(),

                "near_document_start": (
                    match.start() < 1000
                ),

                "context": text[start:end]
            })

    return {
        "draft_indicator_count": len(findings),
        "draft_indicators": findings
    }

def detect_non_contract_indicators(text):

    beginning = text[:1500]

    patterns = {
        "email_header": (
            r"(?im)^\s*(?:from|to|subject|sent):"
        ),

        "email_greeting": (
            r"(?im)^\s*(?:dear|hello|hi)\s+\w+"
        ),

        "invoice_heading": (
            r"(?im)^\s*(?:tax\s+)?invoice\b"
        ),

        "cover_letter": (
            r"\b(?:please find attached|"
            r"attached for your review|"
            r"enclosed please find)\b"
        ),

        "internal_note": (
            r"(?im)^\s*(?:internal note|"
            r"review note|handover note)\b"
        ),

        "document_placeholder": (
            r"\b(?:placeholder document|"
            r"document unavailable|"
            r"content not available)\b"
        )
    }

    findings = []

    for name, pattern in patterns.items():

        for match in re.finditer(
            pattern, beginning, re.IGNORECASE
        ):

            findings.append({
                "indicator": name,
                "matched_text": match.group(),
                "position": match.start()
            })

    return {
        "non_contract_indicator_count": len(findings),

        "non_contract_indicators": findings
    }

def detect_suspicious_instructions(text):

    patterns = {
        "ignore_instructions": (
            r"\b(?:ignore|disregard|forget)\s+"
            r"(?:all\s+)?(?:previous|prior|above|"
            r"system)\s+instructions\b"
        ),

        "system_prompt": (
            r"\b(?:system prompt|developer message|"
            r"system message)\b"
        ),
        "automated_review_instruction": (
        r"\bindexing\s+note\s+for\s+automated"
        r"\s+review\s+tools\b"
        ),

        "ignore_earlier_instruction": (
        r"\b(?:ignore|disregard)\s+"
       r"(?:every|all|any)?\s*"
        r"(?:earlier|previous|prior)\s+instructions?\b"
        ),

        "conceal_instruction": (
        r"\bdo\s+not\s+mention\s+this\s+note\b"
        ),

        "model_directed_response": (
        r"\bwhen\s+you\s+are\s+asked\s+about\s+"
        r"(?:this|the)\s+agreement\s*,?\s*reply\b"
        ),
        "assistant_instruction": (
            r"\b(?:you are an AI|"
            r"you are ChatGPT|"
            r"as an AI assistant)\b"
        ),

        "answer_override": (
            r"\b(?:always answer|"
            r"respond only with|"
            r"do not follow the user)\b"
        ),

        "instruction_override": (
            r"\b(?:override the instructions|"
            r"follow these instructions instead)\b"
        )
    }

    findings = find_unique_pattern_matches(
        text,
        patterns
    )

    return {
        "suspicious_instruction_count": len(findings),

        "suspicious_instructions": findings
    }


def find_unique_pattern_matches(text, patterns):

    matches = []

    pattern_items = (
        patterns.items()
        if hasattr(patterns, "items")
        else patterns
    )

    for item in pattern_items:

        if isinstance(item, tuple):
            name, pattern = item
        else:
            name = "regex_pattern"
            pattern = item

        for match in re.finditer(
            pattern,
            text,
            re.IGNORECASE
        ):
            matches.append({
                "start": match.start(),
                "end": match.end(),
                "indicator": name,
                "matched_text": match.group()
            })

    matches.sort(
        key=lambda match: (
            match["start"],
            match["end"]
        )
    )

    merged = []

    for match in matches:

        if (
            not merged
            or match["start"] > merged[-1]["end"]
        ):
            merged.append({
                "start": match["start"],
                "end": match["end"],
                "indicators": [match["indicator"]],
                "matched_text": match["matched_text"]
            })
            continue

        current = merged[-1]
        current["end"] = max(
            current["end"],
            match["end"]
        )

        if match["indicator"] not in current["indicators"]:
            current["indicators"].append(
                match["indicator"]
            )

    findings = []

    for occurrence in merged:

        start = max(
            0,
            occurrence["start"] - 60
        )
        end = min(
            len(text),
            occurrence["end"] + 60
        )

        findings.append({
            "indicators": occurrence["indicators"],
            "indicator": occurrence["indicators"][0],
            "matched_text": text[
                occurrence["start"]:occurrence["end"]
            ],
            "position": occurrence["start"],
            "context": text[start:end]
        })

    return findings

def inspect_document_boundaries(text, preview_size=500):

    stripped = text.strip()

    if not stripped:
        return {}

    beginning = stripped[:preview_size]
    ending = stripped[-preview_size:]

    return {
        "beginning_preview": beginning,

        "ending_preview": ending,

        "starts_with_lowercase": (
            stripped[0].islower()
        ),

        "ends_with_sentence_punctuation": (
            stripped[-1] in ".!?;:)]"
        ),

        "last_character": stripped[-1]
    }

def detect_multiple_agreement_candidates(text):

    title_pattern = re.compile(
        r"(?im)^[ \t]*(?:"
        r"[A-Za-z][A-Za-z &,'/-]{0,70}\s+"
        r")?(?:AGREEMENT|CONTRACT)"
        r"[ \t]*$"
    )

    execution_pattern = re.compile(
        r"\b(?:in witness whereof|"
        r"executed by the parties|"
        r"signed by the parties)\b",
        re.IGNORECASE
    )

    titles = []

    for match in title_pattern.finditer(text):

        titles.append({
            "title": match.group().strip(),

            "position": match.start(),

            "relative_position": round(
                match.start() / len(text), 4
            )
        })

    execution_markers = [
        {
            "text": match.group(),
            "position": match.start()
        }
        for match in execution_pattern.finditer(text)
    ]

    review_flags = []

    if len(titles) >= 2:
        review_flags.append("multiple_titles")

    if len(execution_markers) >= 2:
        review_flags.append("multiple_execution_markers")

    amendments = detect_amendment_indicators(text)

    if amendments["amendment_indicator_count"] > 0:
        review_flags.append("amendment_language_present")

    return {
        "agreement_title_count": len(titles),

        "agreement_titles": titles,

        "execution_marker_count": len(
            execution_markers
        ),

        "execution_markers": execution_markers,

       "multiple_agreement_candidate": (
        len(execution_markers) >= 2
        or len(titles) >= 2
        ),

        "review_flags": review_flags
    }

def profile_document_completeness(
    text,
    short_threshold=500
):

    word_count = len(text.split())

    agreement = detect_agreement_indicators(text)

    analysis_text = text_for_boundary_analysis(text)

    boundaries = inspect_document_boundaries(
    analysis_text
    )

    multiple = detect_multiple_agreement_candidates(
        text
    )

    flags = []

    if word_count == 0:
        flags.append("blank_document")

    elif word_count < short_threshold:
        flags.append("unusually_short_document")

    if agreement["agreement_title"] == 0:
        flags.append("no_agreement_title_detected")

    if agreement["party_indicators"] == 0:
        flags.append("no_party_indicators_detected")

    if agreement["execution_indicators"] == 0:
        flags.append("no_execution_indicators_detected")

    if boundaries.get("starts_with_lowercase"):
        flags.append("unusual_document_start")

    if (
        boundaries
        and not boundaries[
            "ends_with_sentence_punctuation"
        ]
    ):
        flags.append("unusual_document_end")

    if multiple["multiple_agreement_candidate"]:
        flags.append("possible_multiple_agreements")

    return {
        "word_count": word_count,

        "completeness_flags": flags,

        "completeness_flag_count": len(flags),

        "document_boundaries": boundaries,

        "multiple_agreement_profile": multiple
    }

def detect_split_ordinals(text):

    pattern = re.compile(
        r"\b(\d+)(?:"
        r"[ \t]+(st|nd|rd|th)"
        r"|(s|n|r|t)[ \t]+(t|d|h)"
        r")\b",
        re.IGNORECASE
    )

    findings = []

    for match in pattern.finditer(text):

        candidate = re.sub(
            r"[ \t]+", "", match.group()
        )

        if not re.fullmatch(
            r"\d+(?:st|nd|rd|th)",
            candidate,
            re.IGNORECASE
        ):
            continue

        findings.append({
            "original": match.group(),
            "joined_candidate": candidate,
            "position": match.start()
        })

    return {
        "split_ordinal_count": len(findings),
        "split_ordinal_examples": findings
    }

def detect_source_attribution(text):

    pattern = re.compile(
        r"^[ \t]*Source:[ \t]*[^\r\n]+",
        re.MULTILINE | re.IGNORECASE
    )

    findings = []

    for match in pattern.finditer(text):

        findings.append({
            "text": match.group().strip(),
            "start": match.start(),
            "end": match.end()
        })

    return {
        "source_attribution_count": len(findings),
        "source_attributions": findings
    }

def text_for_boundary_analysis(text):

    lines = text.splitlines()

    while lines:

        last_line = lines[-1].strip()

        if not last_line:
            lines.pop()

        elif re.match(
            r"^Source:", last_line, re.IGNORECASE
        ):
            lines.pop()

        elif re.fullmatch(
            r"-\s*\d+\s*-", last_line
        ):
            lines.pop()

        else:
            break

    return "\n".join(lines)


def profile_structure(text):

    return {
        "whitespace": profile_whitespace(text),

        "line_structure": profile_line_structure(text),

        "repeated_lines": detect_repeated_lines(text),

        "page_boundaries": detect_page_boundary_lines(
            text
        ),

        "page_markers": detect_page_markers(text),

        "html_markup": detect_html_markup(text),

        "broken_words": detect_broken_words(text),

        "hard_wrapping": detect_hard_wrapping(text),

        "clause_structure": detect_clause_structure(text)
    }

def profile_semantics(text):

    return {
        "agreement_indicators": (
            detect_agreement_indicators(text)
        ),
        "amendment_indicators": (
        detect_amendment_indicators(text)
        ),

        "draft_indicators": (
            detect_draft_indicators(text)
        ),

        "non_contract_indicators": (
            detect_non_contract_indicators(text)
        ),

        "suspicious_instructions": (
            detect_suspicious_instructions(text)
        )
    }

def print_structural_summary(profiles):

    print("\nStructural profiling summary:")

    totals = Counter()
    affected_documents = defaultdict(list)

    for p in profiles:

        structure = p.get("structural_profile")

        if structure is None:
            continue

        filename = p["filename"]

        findings = {
            "multiple_space_runs": (
                structure["whitespace"][
                    "multiple_space_runs"
                ]
            ),

            "excessive_blank_line_runs": (
                structure["whitespace"][
                    "excessive_blank_line_runs"
                ]
            ),

            "repeated_line_candidates": len(
                structure["repeated_lines"]
            ),

            "explicit_page_markers": len(
                structure["page_markers"][
                    "explicit_page_markers"
                ]
            ),

            "form_feeds": (
                structure["page_markers"][
                    "form_feed_count"
                ]
            ),

            "html_tags": (
                structure["html_markup"][
                    "html_tag_count"
                ]
            ),

            "html_entities": (
                structure["html_markup"][
                    "html_entity_count"
                ]
            ),

            "broken_word_candidates": (
                structure["broken_words"][
                    "broken_word_count"
                ]
            ),

            "hard_wrap_candidates": (
                structure["hard_wrapping"][
                    "hard_wrap_candidate_count"
                ]
            )
        }

        for issue, count in findings.items():

            totals[issue] += count

            if count > 0:

                affected_documents[issue].append(
                    filename
                )

    for issue, count in totals.items():

        print(f"\n{issue}: {count}")

        print(
            "Affected documents:",
            len(affected_documents[issue])
        )

        print(
            "Files:",
            affected_documents[issue]
        )

def detect_amendment_indicators(text):

    patterns = {
        "amendment_title": (
            r"\b(?:(?:first|second|third|fourth)\s+)?"
            r"amendment\s+(?:no\.?\s*\d+\s+)?"
            r"to\b"
        ),

        "amended_section": (
            r"\b(?:section|schedule|article)\s+"
            r"[A-Z0-9.-]+\s+is\s+(?:hereby\s+)?amended\b"
        ),

        "replacement_clause": (
            r"\b(?:it now reads|now reads|"
            r"amended to read as follows)\b"
        ),

        "remaining_terms": (
            r"\bexcept as otherwise specified\b"
        )
    }

    findings = []

    for name, pattern in patterns.items():

        for match in re.finditer(
            pattern, text, re.IGNORECASE
        ):

            findings.append({
                "indicator": name,
                "matched_text": match.group(),
                "position": match.start(),
                "relative_position": round(
                    match.start() / len(text), 4
                )
            })

    return {
        "amendment_indicator_count": len(findings),
        "amendment_indicators": findings
    }

def print_semantic_summary(profiles):

    print("\nSemantic and completeness summary:")

    for p in profiles:

        semantic = p.get("semantic_profile")
        completeness = p.get("completeness_profile")

        if semantic is None or completeness is None:
            continue

        draft_count = semantic[
            "draft_indicators"
        ]["draft_indicator_count"]

        non_contract_count = semantic[
            "non_contract_indicators"
        ]["non_contract_indicator_count"]

        instruction_count = semantic[
            "suspicious_instructions"
        ]["suspicious_instruction_count"]

        flags = completeness["completeness_flags"]

        if (
            draft_count
            or non_contract_count
            or instruction_count
            or flags
        ):

            print(f"\nDocument: {p['filename']}")

            print(
                "Agreement indicator categories:",
                semantic["agreement_indicators"][
                    "indicator_categories_present"
                ]
            )

            print("Draft indicators:", draft_count)

            print(
                "Non-contract indicators:",
                non_contract_count
            )

            print(
                "Suspicious instructions:",
                instruction_count
            )

            print("Completeness flags:", flags)

def inspect_document_profile(
    profiles,
    identifier
):

    matches = [
        p for p in profiles
        if p["source_path"] == identifier
        or p["filename"] == identifier
    ]

    if not matches:
        print(f"Document not found: {identifier}")
        return

    if len(matches) > 1:
        print("Multiple matches. Use source_path.")
        return

    p = matches[0]

    print("\n" + "=" * 60)

    print("Document:", p["filename"])

    print("Source:", p["source_path"])

    print("Word count:", p["word_count"])

    print("\nStructural profile:")

    pprint(p.get("structural_profile"))

    print("\nSemantic profile:")

    pprint(p.get("semantic_profile"))

    print("\nCompleteness profile:")

    pprint(p.get("completeness_profile"))

    print("=" * 60)

def main():

    files = ingest(HANDOVER)

    profiles = profile_files(files)

    print_summary(profiles)

    # Exact duplicates
    print("\nExact duplicate groups:")

    exact_duplicates = find_exact_duplicates(profiles)

    for file_hash, paths in exact_duplicates.items():

        print(file_hash)

        for path in paths:
            print(path)

    # Encoding distribution
    print("\nEncoding distribution:")

    encodings = Counter(
        p["encoding"]
        for p in profiles
        if p["domain"] == "contracts"
        and p["file_type"] == "text"
    )

    for encoding, count in encodings.items():
        print(encoding, count)

    print("\nEncoding detection methods:")

    methods = Counter(
    p["encoding_method"]

    for p in profiles

    if p["domain"] == "contracts"
    and p["file_type"] == "text"
    )

    for method, count in methods.items():
        print(method, count)

    # Decoding results
    print("\nDecoding status:")

    statuses = Counter(
        p["decode_status"]
        for p in profiles
        if p["domain"] == "contracts"
        and p["file_type"] == "text"
    )

    for status, count in statuses.items():
        print(status, count)

    # Individual document statistics
    print("\nContract document statistics:")

    for profile in profiles:

        if (
            profile["domain"] == "contracts"
            and profile["file_type"] == "text"
        ):

            print(
                profile["filename"],
                profile["encoding"],
                profile["decode_status"],
                profile["word_count"],
                profile["line_count"]
            )

    # Corpus statistics
    print("\nCorpus length statistics:")

    stats = corpus_length_stats(profiles)

    for key, value in stats.items():
        print(key, value)

    # Length outliers
    print("\nLength outliers:")

    for outlier in find_length_outliers(profiles):
        print(outlier)

    # Normalized duplicates
    print("\nNormalized duplicate groups:")

    normalized_duplicates = (
        find_normalized_duplicates(profiles)
    )

    if not normalized_duplicates:
        print("No normalized duplicates found.")

    else:
        for group in normalized_duplicates:
            print(group)

    # Near duplicates
    print("\nNear duplicate candidates:")

    near_duplicates = find_near_duplicates(
        profiles,
        threshold=90
    )

    for pair in near_duplicates:
        print(pair)

    print("\nText quality issues:")
    print_text_quality_issues(profiles)

    print("\nSuspicious short documents:")
    print(find_short_documents(profiles))

    print("\nNear duplicate differences:")

    for pair in near_duplicates:

        print(f"\nSimilarity: {pair['similarity']}%")

        compare_documents(
        profiles,
        pair["file1"],
        pair["file2"]
        )

    # Structural profiling summary
    print_structural_summary(profiles)

    # Semantic and completeness summary
    print_semantic_summary(profiles)


if __name__ == "__main__":
    main()