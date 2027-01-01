import hashlib
import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from ingest import HANDOVER, ingest
from profiling import decode_text, detect_encoding


HEADER_NAMES = {"from", "to", "cc", "subject", "date"}
REQUIRED_HEADERS = {"from", "to", "subject"}
AGREEMENT_ID_PATTERN = re.compile(
    r"\bAGR[-_ ]?\d{4}\b",
    re.IGNORECASE
)
AGREEMENT_ID_CANDIDATE_PATTERN = re.compile(
    r"\bAGR[-_ ]?\d+\b",
    re.IGNORECASE
)
FORWARDED_MARKER_PATTERN = re.compile(
    r"^\s*(?:-{2,}\s*(?:original message|forwarded message)\s*-{2,}"
    r"|begin forwarded message:?)\s*$",
    re.IGNORECASE
)
HINGLISH_TERMS = {
    "hai", "hain", "nahi", "nahin", "kar", "karo", "kare",
    "karen", "bhejo", "bhej", "mein", "mera", "meri", "tum",
    "aap", "kal", "kyun", "kaise"
}


def extract_mail_files(archive_path=HANDOVER):
    files = [
        file
        for file in ingest(archive_path)
        if (
            "mail" in {
                part.casefold()
                for part in PurePosixPath(file["source_path"]).parts[:-1]
            }
            and file["filename"].casefold().endswith(".txt")
        )
    ]
    return sorted(files, key=lambda file: file["source_path"].casefold())


def compute_mail_hashes(mail_files):
    return {
        file["source_path"]: hashlib.sha256(
            file["raw_bytes"]
        ).hexdigest()
        for file in mail_files
    }


def detect_exact_duplicates(mail_files):
    grouped = defaultdict(list)
    for source_path, digest in compute_mail_hashes(mail_files).items():
        grouped[digest].append(source_path)
    return {
        digest: sorted(paths)
        for digest, paths in grouped.items()
        if len(paths) > 1
    }


def split_header_block(text):
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    for index, line in enumerate(lines):
        if not line.strip():
            return lines[:index], "\n".join(lines[index + 1:]), True
    return lines, "", False


def identify_outer_headers(text):
    header_lines, _, separator_found = split_header_block(text)
    unfolded = []
    for line in header_lines:
        if line[:1] in {" ", "\t"} and unfolded:
            unfolded[-1] += " " + line.strip()
        else:
            unfolded.append(line)

    fields = {name: [] for name in HEADER_NAMES}
    for line in unfolded:
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        normalized_name = name.strip().casefold()
        if normalized_name in fields:
            fields[normalized_name].append(value.strip())

    raw_headers = {
        name: "; ".join(values) if values else ""
        for name, values in fields.items()
    }
    return {
        "headers": raw_headers,
        "missing_required_headers": sorted(
            name for name in REQUIRED_HEADERS if not raw_headers[name]
        ),
        "missing_optional_headers": sorted(
            name for name in {"cc", "date"} if not raw_headers[name]
        ),
        "separator_found": separator_found,
    }


def extract_agreement_ids(text):
    occurrences = list(AGREEMENT_ID_PATTERN.finditer(text))
    ids = []
    seen = set()
    for match in occurrences:
        normalized = "AGR-" + re.search(r"\d+", match.group()).group()
        if normalized not in seen:
            seen.add(normalized)
            ids.append(normalized)

    candidate_occurrences = list(
        AGREEMENT_ID_CANDIDATE_PATTERN.finditer(text)
    )
    ambiguous_count = sum(
        1
        for match in candidate_occurrences
        if not AGREEMENT_ID_PATTERN.fullmatch(match.group())
    )
    return {
        "ids": ids,
        "occurrence_count": len(occurrences),
        "ambiguous_occurrence_count": ambiguous_count,
    }


def identify_forwarded_content(text):
    _, body, separator_found = split_header_block(text)
    if not separator_found:
        return {
            "body": text,
            "forwarded_content": "",
            "has_forwarded_message": False,
            "forward_boundary_status": "outer_separator_missing",
        }
    lines = body.split("\n")
    forwarded_start = None
    boundary_reason = None

    for index, line in enumerate(lines):
        if FORWARDED_MARKER_PATTERN.fullmatch(line):
            forwarded_start = index
            boundary_reason = "forward_marker"
            break

    if forwarded_start is None:
        from_positions = [
            index
            for index, line in enumerate(lines)
            if re.match(r"^\s*From\s*:", line, re.IGNORECASE)
        ]
        if len(from_positions) > 1:
            forwarded_start = from_positions[1]
            boundary_reason = "nested_from_header"

    if forwarded_start is None:
        return {
            "body": body,
            "forwarded_content": "",
            "has_forwarded_message": False,
            "forward_boundary_status": (
                "outer_separator_missing" if not separator_found else "not_found"
            ),
            "nested_header_occurrences": 0,
        }

    forwarded_lines = lines[forwarded_start:]
    return {
        "body": "\n".join(lines[:forwarded_start]).rstrip(),
        "forwarded_content": "\n".join(forwarded_lines).strip(),
        "has_forwarded_message": True,
        "forward_boundary_status": boundary_reason,
        "nested_header_occurrences": sum(
            bool(re.match(r"^\s*(?:from|to|cc|subject|date)\s*:", line, re.I))
            for line in forwarded_lines
        ),
    }


def detect_signatures(text):
    lines = text.split("\n")
    signature_pattern = re.compile(
        r"^\s*(?:--\s*$|"
        r"(?:best(?:\s+regards)?|kind regards|"
        r"warm regards|regards|sincerely|thanks|cheers)[,!]?\s*$)",
        re.IGNORECASE
    )
    for index, line in enumerate(lines):
        if signature_pattern.fullmatch(line):
            signature = "\n".join(lines[index:]).strip()
            return {
                "message_body": "\n".join(lines[:index]).rstrip(),
                "signature": signature,
                "signature_status": "identified",
            }
    return {
        "message_body": text,
        "signature": "",
        "signature_status": "not_detected",
    }


def detect_sensitive_data(text, headers=None, signature=""):
    headers = headers or {}
    categories = Counter()
    combined = text

    categories["email_addresses"] = len(re.findall(
        r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?!\w)",
        combined,
        re.IGNORECASE
    ))
    categories["phone_numbers"] = len(re.findall(
        r"(?<!\w)(?:\+\d{1,3}[\s().-]*)?"
        r"(?:\d[\s().-]?){9,12}\d(?!\w)",
        combined
    ))
    categories["bank_account_numbers"] = len(re.findall(
        r"\b(?:account|acct)\s*(?:no\.?|number|#)?\s*[:=-]?\s*"
        r"\d{8,20}\b",
        combined,
        re.IGNORECASE
    ))
    categories["bank_codes"] = len(re.findall(
        r"\b(?:IFSC\s*[:=-]?\s*[A-Z]{4}0[A-Z0-9]{6}|"
        r"bank\s+code\s*[:=-]?\s*[A-Z0-9-]{4,20})\b",
        combined,
        re.IGNORECASE
    ))
    categories["payment_references"] = len(re.findall(
        r"\b(?:UTR|payment\s+ref(?:erence)?|transaction\s+ref(?:erence)?)"
        r"\s*[:=#-]?\s*[A-Z0-9-]{5,30}\b",
        combined,
        re.IGNORECASE
    ))
    categories["secrets_or_credentials"] = len(re.findall(
        r"\b(?:password|passcode|secret|api\s*key|credential|access\s+token)"
        r"\s*[:=]\s*\S+",
        combined,
        re.IGNORECASE
    ))

    names = set()
    name_sources = [
        str(headers.get("from", "")),
        str(headers.get("to", "")),
        str(headers.get("cc", "")),
        signature,
    ]
    for value in name_sources:
        without_addresses = re.sub(
            r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",
            "",
            value,
            flags=re.IGNORECASE
        )
        for match in re.finditer(
            r"\b[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?"
            r"(?:\s+[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?){1,2}\b",
            without_addresses
        ):
            names.add(match.group().casefold())
    categories["personnel_names_or_aliases"] = len(names)
    return {
        category: count
        for category, count in categories.items()
        if count
    }


def profile_mail_file(file):
    raw_bytes = file["raw_bytes"]
    encoding, encoding_method = detect_encoding(raw_bytes)
    text, decode_status = decode_text(raw_bytes, encoding)

    profile = {
        "filename": file["filename"],
        "source_path": file["source_path"],
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "encoding": encoding,
        "encoding_method": encoding_method,
        "decode_status": decode_status,
        "is_ascii": raw_bytes.isascii(),
        "character_count": None,
        "word_count": None,
        "line_count": None,
        "headers": {},
        "missing_required_headers": [],
        "missing_optional_headers": [],
        "forwarded_message_count": 0,
        "agreement_ids": [],
        "agreement_id_occurrences": 0,
        "ambiguous_agreement_id_occurrences": 0,
        "sensitive_data_counts": {},
        "hinglish_indicator_count": 0,
        "decoded_text": text,
    }
    if decode_status != "success":
        return profile

    headers = identify_outer_headers(text)
    forwarded = identify_forwarded_content(text)
    signature = detect_signatures(forwarded["body"])
    references = extract_agreement_ids(text)
    words = re.findall(r"(?u)\b[\w']+\b", text.casefold())

    profile.update({
        "character_count": len(text),
        "word_count": len(text.split()),
        "line_count": len(text.splitlines()),
        "headers": headers["headers"],
        "missing_required_headers": headers["missing_required_headers"],
        "missing_optional_headers": headers["missing_optional_headers"],
        "forwarded_message_count": int(forwarded["has_forwarded_message"]),
        "nested_header_occurrences": forwarded.get(
            "nested_header_occurrences", 0
        ),
        "signature_status": signature["signature_status"],
        "agreement_ids": references["ids"],
        "agreement_id_occurrences": references["occurrence_count"],
        "ambiguous_agreement_id_occurrences": (
            references["ambiguous_occurrence_count"]
        ),
        "sensitive_data_counts": detect_sensitive_data(
            text,
            headers=headers["headers"],
            signature=signature["signature"]
        ),
        "hinglish_indicator_count": sum(
            word in HINGLISH_TERMS for word in words
        ),
    })
    return profile


def profile_mail_files(mail_files):
    return [profile_mail_file(file) for file in mail_files]


def summarize_mail_profiles(profiles, mail_files=None):
    header_counts = Counter()
    sensitive_counts = Counter()
    for profile in profiles:
        for name, value in profile.get("headers", {}).items():
            if value:
                header_counts[name] += 1
        sensitive_counts.update(profile.get("sensitive_data_counts", {}))

    return {
        "mail_count": len(profiles),
        "decode_statuses": dict(Counter(
            profile["decode_status"] for profile in profiles
        )),
        "ascii_count": sum(profile["is_ascii"] for profile in profiles),
        "duplicate_groups": (
            len(detect_exact_duplicates(mail_files))
            if mail_files is not None
            else None
        ),
        "header_presence": dict(header_counts),
        "missing_required_header_count": sum(
            bool(profile["missing_required_headers"])
            for profile in profiles
        ),
        "missing_optional_header_counts": dict(Counter(
            name
            for profile in profiles
            for name in profile.get("missing_optional_headers", [])
        )),
        "forwarded_message_count": sum(
            profile["forwarded_message_count"] for profile in profiles
        ),
        "nested_header_occurrences": sum(
            profile.get("nested_header_occurrences", 0)
            for profile in profiles
        ),
        "signature_detected_mail_count": sum(
            profile.get("signature_status") == "identified"
            for profile in profiles
        ),
        "agreement_id_mail_count": sum(
            bool(profile["agreement_ids"]) for profile in profiles
        ),
        "agreement_id_occurrences": sum(
            profile["agreement_id_occurrences"] for profile in profiles
        ),
        "sensitive_data_counts": dict(sensitive_counts),
        "hinglish_indicator_mail_count": sum(
            profile["hinglish_indicator_count"] >= 2
            for profile in profiles
        ),
    }


def print_profile_summary(profiles, mail_files=None):
    summary = summarize_mail_profiles(profiles, mail_files)
    print("Mail profiling summary")
    for key, value in summary.items():
        print(f"{key}: {value}")


def main():
    mail_files = extract_mail_files()
    profiles = profile_mail_files(mail_files)
    print_profile_summary(profiles, mail_files)


if __name__ == "__main__":
    main()