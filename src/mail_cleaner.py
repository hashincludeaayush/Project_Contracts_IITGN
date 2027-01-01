import csv
import json
from pathlib import Path

from ingest import ROOT
from mail_profiling import (
    HANDOVER,
    detect_sensitive_data,
    extract_agreement_ids,
    extract_mail_files,
    identify_forwarded_content,
    identify_outer_headers,
    profile_mail_files,
    detect_signatures,
)


OUTPUT_PATH = ROOT / "data" / "clean" / "mail" / "normalized_mails.csv"
REGISTER_PATH = ROOT / "data" / "clean" / "register" / "normalized_register.csv"
OUTPUT_COLUMNS = [
    "MAIL_ID",
    "SOURCE_PATH",
    "SOURCE_SHA256",
    "ENCODING",
    "FROM_RAW",
    "TO_RAW",
    "CC_RAW",
    "DATE_RAW",
    "SUBJECT_RAW",
    "BODY_NORMALIZED",
    "SIGNATURE",
    "FORWARDED_CONTENT",
    "HAS_FORWARDED_MESSAGE",
    "AGREEMENT_IDS",
    "REFERENCE_STATUS",
    "SENSITIVE_DATA_TYPES",
    "PARSE_STATUS",
    "CLEANING_STATUS",
]
def normalize_body_whitespace(text):
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip(" \t") for line in normalized.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def load_normalized_agreement_ids(register_path=REGISTER_PATH):
    register_path = Path(register_path)
    if not register_path.is_file():
        return None
    with register_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        reader = csv.DictReader(file)
        if "AGR_ID" not in (reader.fieldnames or []):
            return None
        return {
            (row.get("AGR_ID") or "").strip().upper()
            for row in reader
            if (row.get("AGR_ID") or "").strip()
        }


def classify_agreement_references(text, known_ids=None):
    extracted = extract_agreement_ids(text)
    ids = extracted["ids"]
    ambiguous_count = extracted["ambiguous_occurrence_count"]

    if not ids and not ambiguous_count:
        status = "missing_ids"
    elif ambiguous_count:
        status = "ambiguous_references"
    elif known_ids is None:
        status = "not_checked"
    else:
        unknown = [
            agreement_id
            for agreement_id in ids
            if agreement_id.upper() not in known_ids
        ]
        if unknown and len(unknown) == len(ids):
            status = "unknown_ids"
        elif unknown:
            status = "mixed_valid_unknown"
        else:
            status = "valid_ids"

    return {
        "ids": ids,
        "status": status,
        "occurrence_count": extracted["occurrence_count"],
        "ambiguous_occurrence_count": ambiguous_count,
    }


def normalize_mail(profile, known_ids=None):
    text = profile.get("decoded_text")
    if profile["decode_status"] != "success" or text is None:
        raise ValueError(
            f"{profile['source_path']}: strict decoding failed"
        )

    header_result = identify_outer_headers(text)
    forwarded = identify_forwarded_content(text)
    signature_result = detect_signatures(forwarded["body"])
    body = normalize_body_whitespace(signature_result["message_body"])
    signature = normalize_body_whitespace(signature_result["signature"])
    forwarded_content = normalize_body_whitespace(
        forwarded["forwarded_content"]
    )
    references = classify_agreement_references(text, known_ids)
    sensitive_counts = detect_sensitive_data(
        text,
        headers=header_result["headers"],
        signature=signature
    )
    issues = []
    if header_result["missing_required_headers"]:
        issues.append("missing_required_headers")
    if not header_result["separator_found"]:
        issues.append("header_body_separator_missing")
    if forwarded["forward_boundary_status"] == "outer_separator_missing":
        issues.append("outer_header_boundary_ambiguous")
    if forwarded["forward_boundary_status"] == "nested_from_header":
        issues.append("forward_boundary_inferred_from_nested_headers")
    parse_status = "ambiguous" if issues else "parsed"

    return {
        "MAIL_ID": Path(profile["filename"]).stem,
        "SOURCE_PATH": profile["source_path"],
        "SOURCE_SHA256": profile["sha256"],
        "ENCODING": profile["encoding"],
        "FROM_RAW": header_result["headers"]["from"],
        "TO_RAW": header_result["headers"]["to"],
        "CC_RAW": header_result["headers"]["cc"],
        "DATE_RAW": header_result["headers"]["date"],
        "SUBJECT_RAW": header_result["headers"]["subject"],
        "BODY_NORMALIZED": body,
        "SIGNATURE": signature,
        "FORWARDED_CONTENT": forwarded_content,
        "HAS_FORWARDED_MESSAGE": bool(forwarded["has_forwarded_message"]),
        "AGREEMENT_IDS": json.dumps(
            references["ids"],
            ensure_ascii=False,
            separators=(",", ":")
        ),
        "REFERENCE_STATUS": references["status"],
        "SENSITIVE_DATA_TYPES": json.dumps(
            sensitive_counts,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":")
        ),
        "PARSE_STATUS": parse_status,
        "CLEANING_STATUS": (
            "normalized_local_internal_only;external_use_requires_masking"
        ),
    }


def clean_mail_files(mail_files, register_path=REGISTER_PATH):
    profiles = profile_mail_files(mail_files)
    known_ids = load_normalized_agreement_ids(register_path)
    records = [
        normalize_mail(profile, known_ids)
        for profile in profiles
    ]
    if len(records) != len(mail_files):
        raise RuntimeError("Mail record count changed during cleaning")
    return records


def write_normalized_mails(records, output_path=OUTPUT_PATH):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(output_path.name + ".tmp")
    with temporary_path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=OUTPUT_COLUMNS,
            extrasaction="raise"
        )
        writer.writeheader()
        writer.writerows(records)
    temporary_path.replace(output_path)
    return output_path


def main():
    mail_files = extract_mail_files(HANDOVER)
    records = clean_mail_files(mail_files)
    output_path = write_normalized_mails(records)
    category_counts = {}
    for record in records:
        for category, count in json.loads(
            record["SENSITIVE_DATA_TYPES"]
        ).items():
            category_counts[category] = (
                category_counts.get(category, 0) + count
            )
    print(f"Normalized mail records: {len(records)}")
    print(f"Output: {output_path}")
    print(f"Sensitive-data category counts: {category_counts}")
    print("Artifact classification: local internal; not for external models")


if __name__ == "__main__":
    main()