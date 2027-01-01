"""Read-only data loaders for CIA - Contract Intelligence Assistance."""

from __future__ import annotations

import csv
import html
import json
import re
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CLEAN_CONTRACTS_DIR = ROOT / "data" / "clean" / "contracts"
CLEAN_PARTIAL_DIR = ROOT / "data" / "clean" / "partial_contracts"
REVIEWED_META_PATH = ROOT / "results" / "reviewed_contract_metadata.json"
RECONCILIATION_PATH = ROOT / "results" / "reconciliation_reviewed.csv"
UNREGISTERED_PATH = ROOT / "results" / "unregistered_contracts.csv"
SAMPLE_QUESTIONS_PATH = ROOT / "client" / "sample_questions.jsonl"
FINAL_RESULTS_DIR = ROOT / "results" / "final"
LLM_LOG_PATH = ROOT / "logs" / "llm_calls.jsonl"


def _clean_json_cell(raw: str) -> Any:
    text = (raw or "").strip()
    if not text:
        return ""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def load_sample_questions() -> list[dict[str, Any]]:
    if not SAMPLE_QUESTIONS_PATH.exists():
        return [
            {
                "qid": "Q01",
                "agreement_id": None,
                "question": "Can we terminate the Purolator agreement without cause?",
                "expect": "answer",
            }
        ]
    rows = []
    for line in SAMPLE_QUESTIONS_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def load_agreement_options() -> list[dict[str, str]]:
    """Return sorted agreement choices from reconciliation_reviewed.csv + metadata."""
    options: list[dict[str, str]] = []
    seen: set[str] = set()

    if RECONCILIATION_PATH.exists():
        with open(RECONCILIATION_PATH, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            by_agr: dict[str, dict[str, str]] = {}
            for row in reader:
                agr = (row.get("agreement_id") or "").strip()
                if not agr:
                    continue
                entry = by_agr.setdefault(agr, {"agreement_id": agr, "file": "", "party": ""})
                field = (row.get("field") or "").strip()
                if field == "file" and not entry["file"]:
                    val = _clean_json_cell(row.get("recommended_file_ref") or row.get("file_ref") or "")
                    entry["file"] = str(val)
                if field == "party" and not entry["party"]:
                    val = _clean_json_cell(row.get("contract_value") or row.get("register_value") or "")
                    if isinstance(val, list):
                        entry["party"] = " / ".join(str(x) for x in val[:2])
                    else:
                        entry["party"] = str(val)
        for agr in sorted(by_agr):
            seen.add(agr)
            item = by_agr[agr]
            label = f"{agr} — {item['party'][:48]} ({item['file']})" if item["party"] else f"{agr} ({item['file']})"
            options.append({"agreement_id": agr, "label": label, "file": item["file"]})
    return options


def load_contract_text(filename: str) -> str | None:
    """Load cleaned text for a contract filename for the Source Preview pane."""
    safe_name = Path(filename).name
    for folder in (CLEAN_CONTRACTS_DIR, CLEAN_PARTIAL_DIR):
        candidate = folder / safe_name
        if candidate.exists():
            return candidate.read_text(encoding="utf-8", errors="replace")
    return None


def build_highlighted_preview_html(
    full_text: str,
    quote: str,
    context_chars: int = 900,
) -> str:
    """Return HTML-escaped excerpt around the matched quote with highlight markup."""
    if not full_text:
        return "<em>Source text unavailable.</em>"

    # Try exact substring match first, then whitespace-normalized regex match
    idx = full_text.find(quote)
    match_len = len(quote)
    if idx == -1 and quote.strip():
        words = [re.escape(w) for w in quote.strip().split()[:18]]
        if words:
            pattern = re.compile(r"\s+".join(words), re.IGNORECASE)
            m = pattern.search(full_text)
            if m:
                idx = m.start()
                match_len = m.end() - m.start()

    if idx == -1:
        snippet = full_text[: context_chars * 2]
        return html.escape(snippet) + ("\n..." if len(full_text) > len(snippet) else "")

    start = max(0, idx - context_chars)
    end = min(len(full_text), idx + match_len + context_chars)
    prefix = ("...\n" if start > 0 else "") + html.escape(full_text[start:idx])
    mid = f'<span class="source-highlight">{html.escape(full_text[idx : idx + match_len])}</span>'
    suffix = html.escape(full_text[idx + match_len : end]) + ("\n..." if end < len(full_text) else "")
    return prefix + mid + suffix


def load_reconciliation_matrix() -> dict[str, Any]:
    """Load per-agreement, per-field reconciliation matrix from reconciliation_reviewed.csv."""
    if not RECONCILIATION_PATH.exists():
        return {"agreements": [], "rows": [], "counts": {}}

    rows: list[dict[str, Any]] = []
    by_agr: dict[str, dict[str, dict[str, Any]]] = {}

    with open(RECONCILIATION_PATH, encoding="utf-8-sig", newline="") as f:
        for raw in csv.DictReader(f):
            agr = (raw.get("agreement_id") or "").strip()
            field = (raw.get("field") or "").strip()
            if not agr or not field:
                continue
            status = (raw.get("review_status") or raw.get("comparison_status") or "unknown").strip()
            row = {
                "agreement_id": agr,
                "file_ref": (raw.get("file_ref") or "").strip(),
                "recommended_file_ref": (raw.get("recommended_file_ref") or "").strip(),
                "field": field,
                "register_value": _clean_json_cell(raw.get("register_value") or ""),
                "contract_value": _clean_json_cell(raw.get("contract_value") or ""),
                "comparison_status": (raw.get("comparison_status") or "").strip(),
                "review_status": status,
                "review_reason": (raw.get("review_reason") or "").strip(),
            }
            rows.append(row)
            by_agr.setdefault(agr, {})[field] = row

    status_counts: dict[str, int] = {}
    for r in rows:
        s = r["review_status"]
        status_counts[s] = status_counts.get(s, 0) + 1

    agreements = []
    for agr in sorted(by_agr):
        fields = by_agr[agr]
        has_contradiction = any(
            "contradiction" in v["review_status"] or "contradiction" in v["comparison_status"]
            for v in fields.values()
        )
        has_missing = any(
            "missing" in v["review_status"] or v["review_status"] in ("review_required", "insufficient_evidence")
            for v in fields.values()
        )
        agreements.append(
            {
                "agreement_id": agr,
                "fields": fields,
                "has_contradiction": has_contradiction,
                "has_missing": has_missing,
            }
        )

    return {
        "agreements": agreements,
        "rows": rows,
        "counts": {
            "total_agreements": len(agreements),
            "total_checks": len(rows),
            "contradictions": sum(1 for r in rows if "contradiction" in r["review_status"]),
            "matches": sum(1 for r in rows if r["review_status"] == "match"),
            "missing": sum(1 for r in rows if "missing" in r["review_status"]),
            "by_status": status_counts,
        },
    }


def load_unregistered_contracts() -> list[dict[str, str]]:
    if not UNREGISTERED_PATH.exists():
        return []
    with open(UNREGISTERED_PATH, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _manifest_count(manifest_path: Path) -> int:
    if not manifest_path.exists():
        return 0
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        for key in ("documents", "entries", "contracts", "files", "items"):
            if isinstance(data.get(key), list):
                return len(data[key])
    return 0


def load_corpus_summary() -> dict[str, int]:
    primary_count = _manifest_count(CLEAN_CONTRACTS_DIR / "corpus_manifest.json")
    partial_count = _manifest_count(CLEAN_PARTIAL_DIR / "corpus_manifest.json")
    return {
        "primary": primary_count,
        "partial": partial_count,
        "total": primary_count + partial_count,
    }


def load_eval_summaries() -> list[dict[str, Any]]:
    """Load acceptance summary JSONs from results/final/."""
    if not FINAL_RESULTS_DIR.exists():
        return []
    summaries = []
    for path in sorted(FINAL_RESULTS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict) or "n" not in data:
            continue
        answered = max(int(data.get("answered") or 0), 1)
        with_clause = max(int(data.get("with_clause") or 1), 1)
        without_clause = max(int(data.get("without_clause") or 1), 1)
        summaries.append(
            {
                "name": data.get("name", path.stem),
                "commit": data.get("commit", ""),
                "when": data.get("when", ""),
                "n": data.get("n", 0),
                "answered": data.get("answered", 0),
                "grounded": data.get("grounded", 0),
                "grounding_pct": round(100.0 * data.get("grounded", 0) / answered, 1),
                "right_clause": data.get("right_clause", 0),
                "with_clause": with_clause,
                "right_clause_pct": round(100.0 * data.get("right_clause", 0) / with_clause, 1),
                "false_clause": data.get("false_clause", 0),
                "without_clause": without_clause,
                "false_clause_pct": round(100.0 * data.get("false_clause", 0) / without_clause, 1),
                "correct_decline": data.get("correct_decline", 0),
                "all_terms_pass": data.get("all_terms_pass", False),
                "terms": data.get("terms", {}),
            }
        )
    return summaries


def load_recent_llm_logs(limit: int = 20) -> list[dict[str, Any]]:
    """Efficiently tail the last N entries from logs/llm_calls.jsonl without reading all 35MB into RAM."""
    if not LLM_LOG_PATH.exists():
        return []
    tail_lines: deque[str] = deque(maxlen=limit)
    with open(LLM_LOG_PATH, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip():
                tail_lines.append(line)
    entries = []
    for line in reversed(tail_lines):
        try:
            row = json.loads(line)
            entries.append(
                {
                    "when": row.get("when", ""),
                    "purpose": row.get("purpose", ""),
                    "seconds": row.get("seconds", 0),
                    "error": row.get("error") or "OK",
                }
            )
        except json.JSONDecodeError:
            continue
    return entries
