import csv
import json
import re
import hashlib

from pathlib import Path
from datetime import datetime
from collections import Counter


ROOT = Path(__file__).resolve().parents[1]

PRIMARY_DIR = ROOT / "data" / "clean" / "contracts"

PARTIAL_DIR = ROOT / "data" / "clean" / "partial_contracts"

RESULTS_DIR = ROOT / "results"

def load_contracts(corpus_dir, corpus_type):

    manifest_path = corpus_dir / "corpus_manifest.json"

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    documents = []

    for entry in manifest["documents"]:

        filename = entry["filename"]

        if Path(filename).name != filename:
            raise ValueError(f"Invalid filename: {filename}")

        file_path = corpus_dir / filename

        raw_bytes = file_path.read_bytes()

        actual_hash = hashlib.sha256(raw_bytes).hexdigest()

        if actual_hash != entry["clean_sha256"]:
            raise ValueError(
                f"Clean file hash mismatch: {filename}"
            )

        text = raw_bytes.decode("utf-8", errors="strict")

        documents.append({
            "document_id": Path(filename).stem,
            "filename": filename,
            "source_path": entry["source_path"],
            "raw_sha256": entry["raw_sha256"],
            "clean_sha256": actual_hash,
            "corpus_type": corpus_type,
            "text": text
        })

    return documents

def create_candidate(
    text,
    start,
    end,
    value,
    method,
    **extra
):

    return {
        "value": value,
        "evidence": text[start:end],
        "start": start,
        "end": end,
        "method": method,
        **extra
    }

def normalize_contract_date(value):

    value = value.strip()

    # Remove ordinal suffixes.
    value = re.sub(
        r"(?<=\d)\s*(?:s\s*t|n\s*d|r\s*d|t\s*h)\b",
        "",
        value,
        flags=re.IGNORECASE
    )

    # Remove "day of".
    value = re.sub(
        r"\bday\s+of\b",
        "",
        value,
        flags=re.IGNORECASE
    )

    value = re.sub(
        r"\bSept\b",
        "Sep",
        value,
        flags=re.IGNORECASE
    )

    value = value.replace(",", " ")

    value = " ".join(value.split())

    formats = [

        "%B %d %Y",
        "%d %B %Y",
        "%b %d %Y",
        "%d %b %Y",
        "%Y-%m-%d"

    ]

    for fmt in formats:

        try:

            result = datetime.strptime(value, fmt)

            return result.date().isoformat(), "normalized"

        except ValueError:
            continue

    if re.fullmatch(
        r"\d{1,2}[./-]\d{1,2}[./-](?:\d{4}|\d{2})",
        value
    ):

        return parse_numeric_contract_date(value)

    return None, "unrecognized_date"

def identify_date_roles(before, after):

    roles = []

    agreement_pattern = (
        r"\b(?:"
        r"made(?:\s+and\s+entered\s+into)?|"
        r"entered\s+into|"
        r"entered|"
        r"executed|"
        r"dated"
        r")"
        r"[\s,]*"
        r"(?:(?:as\s+of|on|this|the|in\s+duplicate)"
        r"[\s,]+)*$"
    )

    effective_before_pattern = (
        r"\b(?:effective(?:\s+date)?|"
        r"entered\s+into\s+effect)"
        r"[\s,:-]*"
        r"(?:(?:as\s+of|on|the|this)"
        r"[\s,]+)*$"
    )

    effective_after_pattern = (
        r"""^[\s,("'“”]*"""
        r"(?:the\s+)?"
        r"""["'“”]*"""
        r"effective\s+date\b"
    )

    if re.search(
        agreement_pattern,
        before,
        flags=re.IGNORECASE
    ):

        roles.append("agreement_date")

    if (

        re.search(
            effective_before_pattern,
            before,
            flags=re.IGNORECASE
        )

        or re.search(
            effective_after_pattern,
            after,
            flags=re.IGNORECASE
        )

    ):

        roles.append("effective_date")

    return roles


MONTHS = (
    r"January|February|March|April|May|June|July|August|"
    r"September|October|November|December|"
    r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
)

ORDINAL = r"(?:\s*(?:s\s*t|n\s*d|r\s*d|t\s*h))?"

DATE_PATTERN = re.compile(

    rf"\b(?:"

    # 21st day of January 2003
    rf"\d{{1,2}}{ORDINAL}\s+"
    rf"(?:day\s+of\s+)?"
    rf"(?:{MONTHS})[,\s]+\d{{4}}"

    rf"|"

    # January 21, 2003
    rf"(?:{MONTHS})\s+"
    rf"\d{{1,2}}{ORDINAL}[,\s]+\d{{4}}"

    rf"|"

    # ISO date
    rf"\d{{4}}-\d{{2}}-\d{{2}}"

    rf"|"

    # Slash, dot or hyphen separated dates
    rf"\d{{1,2}}[./-]\d{{1,2}}[./-]"
    rf"(?:\d{{4}}|\d{{2}})"

    rf")\b",

    re.IGNORECASE
)

def parse_numeric_contract_date(value):

    parts = re.split(r"[./-]", value)

    if len(parts) != 3:
        return None, "unrecognized_date"

    first, second, year = parts

    # Do not silently assume the century.
    if len(year) == 2:
        return None, "two_digit_year_review"

    if len(year) != 4:
        return None, "unrecognized_date"

    possibilities = set()

    normalized_input = "/".join(parts)

    for fmt in ["%d/%m/%Y", "%m/%d/%Y"]:

        try:

            result = datetime.strptime(
                normalized_input,
                fmt
            )

            possibilities.add(
                result.date().isoformat()
            )

        except ValueError:
            continue

    if len(possibilities) == 1:

        return possibilities.pop(), "normalized"

    if len(possibilities) > 1:

        return None, "ambiguous_numeric_date"

    return None, "invalid_date"

def extract_date_candidates(text):

    opening_text = text[:4500]

    candidates = []

    for match in DATE_PATTERN.finditer(opening_text):

        start, end = match.span()

        context_start = max(0, start - 120)

        context_end = min(len(text), end + 100)

        before = text[context_start:start]

        after = text[end:context_end]

        line_start = text.rfind("\n", 0, start) + 1

        # Ignore source attribution dates.
        if text[line_start:start].strip().lower().startswith(
            "source:"
        ):
            continue

        roles = identify_date_roles(before, after)

        if not roles:
            continue

        normalized_date, status = normalize_contract_date(
            match.group()
        )

        for role in roles:

            candidates.append(

                create_candidate(

                    text,
                    context_start,
                    context_end,
                    normalized_date,
                    "contextual_date_regex",

                    raw_value=match.group(),

                    normalization_status=status,

                    date_role=role,

                    date_start=start,

                    date_end=end
                )
            )

    return candidates


JURISDICTIONS = [
    "England and Wales",
    "United States of America",
    "Hong Kong",
    "New York",
    "New Jersey",
    "North Carolina",
    "South Carolina",
    "Massachusetts",
    "Pennsylvania",
    "California",
    "Delaware",
    "Connecticut",
    "Washington",
    "Minnesota",
    "Tennessee",
    "Colorado",
    "Arkansas",
    "Illinois",
    "Indiana",
    "Michigan",
    "Virginia",
    "Florida",
    "Maryland",
    "Georgia",
    "Arizona",
    "Nevada",
    "Texas",
    "Ohio",
    "Oregon",
    "Ontario",
    "Quebec",
    "British Columbia",
    "Canada",
    "Singapore",
    "Malaysia",
    "Germany",
    "England",
    "Israel",
    "India",
    "Vanuatu",
    "Australia",
    "Switzerland",
    "Japan",
    "China",
    "France"
]

JURISDICTION_PATTERN = "|".join(
    re.escape(name)
    for name in sorted(
        JURISDICTIONS,
        key=len,
        reverse=True
    )
)

LAW_PATTERN = re.compile(

    r"\b(?:governed|construed|interpreted|enforced)\b"
    r"[^;]{0,140}?"
    r"\blaws?\s+of\s+(?:the\s+)?"
    r"(?:(?:State|Commonwealth|Province|Country)\s+of\s+)?"
    rf"(?P<jurisdiction>{JURISDICTION_PATTERN})\b",

    re.IGNORECASE
)

ADDITIONAL_LAW_PATTERNS = {
    "law_applies": re.compile(

        r"\blaws?\s+of\s+(?:the\s+)?"
        r"(?P<jurisdiction>Federal Republic of Germany)"
        r"\s+shall\s+apply\b",

        re.IGNORECASE
    ),

    "in_accordance_with_law": re.compile(

        r"\bin\s+accordance\s+with\s+"
        r"(?:the\s+)?laws?\s+of\s+(?:the\s+)?"
        r"(?:(?:State|Province|Commonwealth)\s+of\s+)?"
        rf"(?P<jurisdiction>{JURISDICTION_PATTERN})\b",

        re.IGNORECASE
    ),

    "jurisdiction_before_law": re.compile(

        r"\b(?:governed|construed)\b"
        r"[^;]{0,100}?"
        r"(?:in\s+accordance\s+with|by|under)\s+"
        rf"(?P<jurisdiction>{JURISDICTION_PATTERN})"
        r"\s+law\b",

        re.IGNORECASE
    ),

    "law_and_judicial_decisions": re.compile(

        r"\bgoverned\s+by\s+the\s+"
        r"laws\s+and\s+judicial\s+decisions\s+of\s+"
        r"(?:the\s+)?(?:State\s+of\s+)?"
        rf"(?P<jurisdiction>{JURISDICTION_PATTERN})\b",

        re.IGNORECASE
    ),

    "reversed_governing_law": re.compile(

        r"\blaws?\s+of\s+(?:the\s+)?"
        r"(?:(?:State|Province|Commonwealth)\s+of\s+)?"
        rf"(?P<jurisdiction>{JURISDICTION_PATTERN})\b"
        r"\s*(?:\([^)]{0,140}\))?"
        r"\s+govern\s+all\s+matters\b",

        re.IGNORECASE
    ),

    "compound_jurisdiction": re.compile(

        r"\bgoverned\s+(?:in\s+all\s+respects\s+)?"
        r"by\s+the\s+laws\s+of\s+the\s+"
        r"(?P<jurisdiction>United States and "
        r"the State of Florida)\b",

        re.IGNORECASE
    )
}

def normalize_contract_jurisdiction(value):

    value = " ".join(value.split())

    aliases = {
        "federal republic of germany": "Germany",
        "united states and the state of florida":
            "United States and Florida"
    }

    lookup = {
        name.casefold(): name
        for name in JURISDICTIONS
    }

    lookup.update(aliases)

    return lookup.get(value.casefold(), value)

def extract_governing_law_candidates(text):

    candidates = []

    patterns = {
        "standard_governing_law": LAW_PATTERN,
        **ADDITIONAL_LAW_PATTERNS
    }

    seen = set()

    for method, pattern in patterns.items():

        for match in pattern.finditer(text):

            raw_value = match.group("jurisdiction")

            normalized_value = (
                normalize_contract_jurisdiction(raw_value)
            )

            key = (
                match.start("jurisdiction"),
                match.end("jurisdiction"),
                normalized_value
            )

            if key in seen:
                continue

            seen.add(key)

            candidates.append(
                create_candidate(
                    text,
                    match.start(),
                    match.end(),
                    normalized_value,
                    method,
                    raw_value=raw_value
                )
            )

    return candidates

ENTITY_SUFFIX = (
    r"GmbH\s*&\s*Co\s*KG|"
    r"Pty\.?\s+Ltd\.?|"
    r"Private\s+Limited|"
    r"Pvt\.?\s+Ltd\.?|"
    r"Company\s*,?\s*LLC|"
    r"Co\.?\s*,?\s*Ltd\.?|"
    r"Corporation|"
    r"Incorporated|"
    r"Limited|"
    r"Inc\.?|"
    r"Corp\.?|"
    r"L\.?L\.?C\.?|"
    r"LLP|"
    r"Ltd\.?|"
    r"PLC|"
    r"GmbH|"
    r"AG"
)

ENTITY_PATTERN = (
    r"[A-Za-z0-9][A-Za-z0-9&.,'’()/\-]*"
    r"(?:\s+[A-Za-z0-9&.,'’()/\-]+){0,14}?"
    rf"\s+(?:{ENTITY_SUFFIX})(?![A-Za-z])"
)

FIRST_PARTY_PATTERN = re.compile(

    r"\b(?:"

    r"b\s*e\s*t\s*w\s*e\s*e\s*n|"

    r"entered\s+into\s+by"

    r")"

    r"[\s:\-–—]*"

    rf"(?P<party>{ENTITY_PATTERN})",

    re.IGNORECASE
)

SECOND_PARTY_PATTERN = re.compile(

    r"\band\b\s*[:\-–—]?\s*"
    rf"(?P<party>{ENTITY_PATTERN})",

    re.IGNORECASE
)

def normalize_party_name(value):

    value = " ".join(value.split())

    return value.strip(" ,")

def extract_party_candidates(text):

    candidates = []

    methods = [

        extract_labelled_party_candidates,

        extract_company_field_candidates,

        extract_introductory_party_candidates,

        extract_heading_party_candidates

    ]

    for method in methods:

        candidates.extend(
            method(text)
        )

    return candidates

def party_comparison_key(name):

    name = name.casefold()

    name = re.sub(
        r"[.,]",
        "",
        name
    )

    return " ".join(name.split())


def extract_introductory_party_candidates(text):

    opening_text = text[:4500]

    candidates = []

    for first_match in FIRST_PARTY_PATTERN.finditer(opening_text):

        party_a = normalize_party_name(
            first_match.group("party")
        )

        search_start = first_match.end()

        search_end = min(
            len(opening_text),
            search_start + 900
        )

        for second_match in SECOND_PARTY_PATTERN.finditer(
            opening_text,
            search_start,
            search_end
        ):

            party_b = normalize_party_name(
                second_match.group("party")
            )

            if re.match(
                r"^(?:a|an|the|its|having|with)\s+",
                party_b,
                flags=re.IGNORECASE
            ):
                continue

            if party_a.casefold() == party_b.casefold():
                continue

            candidates.append(
                create_candidate(
                    text,
                    first_match.start(),
                    second_match.end(),
                    [party_a, party_b],
                    "opening_party_regex",
                    party_a=party_a,
                    party_b=party_b
                )
            )

    return candidates


def extract_labelled_party_candidates(text):

    opening = text[:4500]

    pattern = re.compile(

        r"\bParty\s+(?P<label>A|B)"

        r"\s*(?:\([^)\n]{1,80}\))?"

        r"\s*:\s*"

        r"(?P<party>[^\r\n]{2,150}?)"

        r"(?=\s+Address\s*:|\r?\n|$)",

        re.IGNORECASE
    )

    party_matches = {
        "A": [],
        "B": []
    }

    for match in pattern.finditer(opening):

        label = match.group("label").upper()

        party = normalize_party_name(
            match.group("party")
        )

        party_matches[label].append(
            (party, match)
        )

    candidates = []

    for party_a, match_a in party_matches["A"]:

        for party_b, match_b in party_matches["B"]:

            start = min(
                match_a.start(),
                match_b.start()
            )

            end = max(
                match_a.end(),
                match_b.end()
            )

            candidates.append(

                create_candidate(

                    text,
                    start,
                    end,
                    [party_a, party_b],
                    "explicit_party_labels",

                    party_a=party_a,

                    party_b=party_b
                )
            )

    return candidates

def extract_company_field_candidates(text):

    opening = text[:4500]

    candidates = []

    first_match = FIRST_PARTY_PATTERN.search(opening)

    if not first_match:
        return candidates

    company_reference = re.search(

        r"\band\s+the\s+company\s+set\s+forth\s+below\b",

        opening[first_match.end():],

        flags=re.IGNORECASE
    )

    if not company_reference:

        return candidates

    search_start = (
        first_match.end()
        + company_reference.end()
    )

    company_pattern = re.compile(

        r"\bCompany\s*:\s*"

        rf"(?P<party>{ENTITY_PATTERN})",

        re.IGNORECASE
    )

    for company_match in company_pattern.finditer(
        opening,
        search_start
    ):

        party_a = normalize_party_name(
            first_match.group("party")
        )

        party_b = normalize_party_name(
            company_match.group("party")
        )

        candidates.append(

            create_candidate(

                text,

                first_match.start(),

                company_match.end(),

                [party_a, party_b],

                "separate_company_field",

                party_a=party_a,

                party_b=party_b
            )
        )

    return candidates

def extract_heading_party_candidates(text):

    opening = text[:1200]

    candidates = []

    pattern = re.compile(

        r"^[ \t]*(?:BY[ \t]+AND[ \t]+)?"

        r"BETWEEN[ \t]*:?[ \t]*\r?\n"

        r"(?:[ \t]*\r?\n)*"

        r"[ \t]*(?P<party_a>[^\r\n]{3,120})\r?\n"

        r"(?:[ \t]*\r?\n)*"

        r"[ \t]*AND[ \t]*\r?\n"

        r"(?:[ \t]*\r?\n)*"

        r"[ \t]*(?P<party_b>[^\r\n]{3,120})",

        re.IGNORECASE | re.MULTILINE
    )

    for match in pattern.finditer(opening):

        party_a = normalize_party_name(
            match.group("party_a")
        )

        party_b = normalize_party_name(
            match.group("party_b")
        )

        candidates.append(

            create_candidate(

                text,

                match.start(),

                match.end(),

                [party_a, party_b],

                "agreement_heading",

                party_a=party_a,

                party_b=party_b
            )
        )

    return candidates


def resolve_candidates(candidates):

    if not candidates:

        return {
            "value": None,
            "status": "not_found",
            "candidates": []
        }

    unique_values = {}

    unresolved = False

    for candidate in candidates:

        value = candidate["value"]

        if value is None:

            unresolved = True
            continue

        if isinstance(value, list):

            key = tuple(
                party_comparison_key(item)
                for item in value
            )

        else:

            key = str(value).casefold()

        unique_values[key] = value

    if len(unique_values) == 1 and not unresolved:

        return {
            "value": next(iter(unique_values.values())),
            "status": "candidate_found",
            "candidates": candidates
        }

    return {
        "value": None,
        "status": "review_required",
        "candidates": candidates
    }

def extract_metadata(document):

    text = document["text"]

    date_candidates = extract_date_candidates(text)

    agreement_dates = [
        candidate
        for candidate in date_candidates
        if candidate["date_role"] == "agreement_date"
    ]

    effective_dates = [
        candidate
        for candidate in date_candidates
        if candidate["date_role"] == "effective_date"
    ]

    return {
        "document_id": document["document_id"],
        "filename": document["filename"],
        "source_path": document["source_path"],
        "raw_sha256": document["raw_sha256"],
        "clean_sha256": document["clean_sha256"],
        "corpus_type": document["corpus_type"],

        "word_count": len(text.split()),

        "agreement_date": resolve_candidates(
            agreement_dates
        ),

        "effective_date": resolve_candidates(
            effective_dates
        ),

        "governing_law": resolve_candidates(
            extract_governing_law_candidates(text)
        ),

        "parties": resolve_candidates(
            extract_party_candidates(text)
        )
    }

def export_metadata_json(records):

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    output_path = RESULTS_DIR / "contract_metadata.json"

    output_path.write_text(
        json.dumps(
            records,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

def export_metadata_csv(records):

    output_path = RESULTS_DIR / "contract_metadata.csv"

    rows = []

    fields = [
        "agreement_date",
        "effective_date",
        "governing_law",
        "parties"
    ]

    for record in records:

        row = {
            "document_id": record["document_id"],
            "filename": record["filename"],
            "corpus_type": record["corpus_type"],
            "word_count": record["word_count"]
        }

        for field in fields:

            result = record[field]

            value = result["value"]

            if isinstance(value, list):
                value = json.dumps(value, ensure_ascii=False)

            row[field] = value

            row[f"{field}_status"] = result["status"]

            row[f"{field}_candidate_count"] = len(
                result["candidates"]
            )

        rows.append(row)

    if not rows:
        raise ValueError("No metadata records to export")

    with output_path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()
        writer.writerows(rows)

def validate_metadata(documents, records):

    document_lookup = {
        document["source_path"]: document
        for document in documents
    }

    assert len(documents) == len(records)

    assert len(document_lookup) == len(documents), (
        "Duplicate source document paths"
    )

    fields = [
        "agreement_date",
        "effective_date",
        "governing_law",
        "parties"
    ]

    for record in records:

        document = document_lookup[record["source_path"]]

        text = document["text"]

        assert record["clean_sha256"] == document["clean_sha256"]

        for field in fields:

            result = record[field]

            for candidate in result["candidates"]:

                start = candidate["start"]
                end = candidate["end"]

                assert 0 <= start < end <= len(text)

                assert text[start:end] == candidate["evidence"], (
                    f"Evidence mismatch: "
                    f"{record['filename']} - {field}"
                )

    print("\nMetadata evidence validation passed.")

def print_metadata_summary(records):

    print("\nCONTRACT METADATA EXTRACTION SUMMARY")

    print("Documents processed:", len(records))

    print("\nCorpus distribution")

    print(dict(
        Counter(
            record["corpus_type"]
            for record in records
        )
    ))

    fields = [
        "agreement_date",
        "effective_date",
        "governing_law",
        "parties"
    ]

    for field in fields:

        print(f"\n{field.upper()}")

        distribution = Counter(
            record[field]["status"]
            for record in records
        )

        for status, count in distribution.items():
            print(status, count)

    print("\nDocuments requiring targeted investigation")

    for record in records:

        unresolved = [
            field
            for field in fields
            if record[field]["status"] != "candidate_found"
        ]

        if unresolved:

            print(
                record["filename"],
                ", ".join(unresolved)
            )

def main():

    primary_documents = load_contracts(
        PRIMARY_DIR,
        "primary"
    )

    partial_documents = load_contracts(
        PARTIAL_DIR,
        "partial"
    )

    documents = primary_documents + partial_documents

    records = [
        extract_metadata(document)
        for document in documents
    ]

    validate_metadata(documents, records)

    export_metadata_json(records)

    export_metadata_csv(records)

    print_metadata_summary(records)

    print("\nMetadata extraction completed.")


if __name__ == "__main__":

    main()

