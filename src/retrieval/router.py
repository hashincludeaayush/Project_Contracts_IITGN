"""Deterministic local candidate-file router using reviewed metadata and reconciled register.

Never sends register PII (OWNER, OWNER_EMAIL, OWNER_PHONE) to any external model.
Handles Data Owner reconciliation findings:
- Uses reconciliation_reviewed.csv overrides (e.g., swapped AGR-9075 / AGR-8142).
- Uses reviewed_contract_metadata.json parties (covers unregistered doc_1697.txt).
- Preserves missing-file references (doc_8983.txt) and partial references (doc_4857.txt, doc_5288.txt)
  so ContractRetriever's eligibility gate can decline instead of guessing another contract.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_METADATA_PATH = ROOT / "results" / "reviewed_contract_metadata.json"
DEFAULT_REGISTER_PATH = ROOT / "data" / "clean" / "register" / "normalized_register.csv"
DEFAULT_RECONCILIATION_PATH = ROOT / "results" / "reconciliation_reviewed.csv"

_DOC_RE = re.compile(r"\bdoc_\d+\.txt\b", re.IGNORECASE)
_AGR_RE = re.compile(r"\bAGR-\d+\b", re.IGNORECASE)

_LEGAL_SUFFIXES = {
    "inc",
    "incorporated",
    "corp",
    "corporation",
    "llc",
    "l",
    "c",
    "ltd",
    "limited",
    "co",
    "company",
    "lp",
    "p",
    "gmbh",
    "kg",
    "pty",
    "plc",
    "usa",
    "us",
    "the",
    "of",
    "and",
    "cooperative",
}

_GENERIC_BRAND_WORDS = {
    "united",
    "general",
    "electric",
    "american",
    "national",
    "international",
    "global",
    "first",
    "time",
    "life",
    "ford",
    "motor",
    "media",
    "integrity",
    "western",
    "southern",
    "northern",
    "eastern",
    "central",
    "pacific",
    "atlantic",
    "capital",
    "group",
    "holding",
    "holdings",
    "express",
    "test",
    "systems",
    "system",
    "solutions",
    "creative",
    "interactive",
    "technologies",
    "technology",
    "services",
    "service",
    "consulting",
    "consultants",
    "communications",
    "management",
    "acquisition",
    "entertainment",
    "pharmaceutical",
    "pharmaceuticals",
    "chemical",
    "chemistry",
    "foods",
    "food",
    "racing",
    "promotions",
    "hearing",
    "living",
    "imaging",
    "logistics",
    "pipeline",
    "natural",
    "associated",
    "stores",
    "performance",
    "surgical",
    "orthopaedics",
    "medical",
    "operating",
    "partnership",
    "nutrition",
    "premier",
    "martin",
    "tickets",
    "heritage",
    "valley",
    "mountain",
    "minerals",
    "health",
    "online",
    "network",
    "private",
    "canada",
    "israel",
    "florida",
    "arkansas",
    "midstream",
    "fuel",
}


class RouteResult(TypedDict):
    candidate_files: list[str]
    matched_by: str
    agreement_id: str | None


def _normalize_text(text: str) -> str:
    cleaned = (
        text.lower()
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("'", "")
        .replace(".", "")
    )
    return re.sub(r"[^a-z0-9]+", " ", cleaned).strip()


def _core_party_phrase(party: str) -> str:
    tokens = _normalize_text(party).split()
    core = [t for t in tokens if t not in _LEGAL_SUFFIXES]
    return " ".join(core) if core else " ".join(tokens)


def _brand_tokens(core_phrase: str) -> list[str]:
    tokens = [
        t
        for t in core_phrase.split()
        if len(t) >= 4 and t not in _GENERIC_BRAND_WORDS
    ]
    return tokens


def _phrase_in_text(phrase: str, norm_text: str) -> bool:
    if not phrase:
        return False
    return f" {phrase} " in f" {norm_text} "


class ContractRouter:
    """Resolve a desk question to candidate contract filename(s) locally."""

    def __init__(
        self,
        metadata_path: Path = DEFAULT_METADATA_PATH,
        register_path: Path = DEFAULT_REGISTER_PATH,
        reconciliation_path: Path = DEFAULT_RECONCILIATION_PATH,
    ):
        self.agr_to_file: dict[str, str] = {}
        self.file_parties: dict[str, list[str]] = {}

        if metadata_path.exists():
            records = json.loads(metadata_path.read_text(encoding="utf-8"))
            for rec in records:
                fname = str(rec.get("filename") or "").strip().lower()
                if not fname:
                    continue
                parties = rec.get("parties", {}).get("value") or []
                self.file_parties.setdefault(fname, [])
                for p in parties:
                    if isinstance(p, str) and p.strip():
                        self.file_parties[fname].append(p.strip())

        overrides: dict[str, str] = {}
        if reconciliation_path.exists():
            with open(reconciliation_path, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if (row.get("field") or "").strip().lower() != "file":
                        continue
                    agr_id = (row.get("agreement_id") or "").strip().upper()
                    rec_file = (row.get("recommended_file_ref") or "").strip().lower()
                    if agr_id and rec_file:
                        overrides[agr_id] = rec_file

        if register_path.exists():
            with open(register_path, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    agr_id = (row.get("AGR_ID") or "").strip().upper()
                    if not agr_id:
                        continue
                    fref = overrides.get(
                        agr_id,
                        (row.get("FILE_REF_NORMALIZED") or row.get("FILE_REF") or "").strip().lower(),
                    )
                    if fref:
                        self.agr_to_file[agr_id] = fref

        # Precompute normalized party phrases and distinctive brand tokens per file
        self._file_index: list[tuple[str, list[str], list[str]]] = []
        for fname, parties in sorted(self.file_parties.items()):
            phrases: list[str] = []
            brands: list[str] = []
            seen_p: set[str] = set()
            seen_b: set[str] = set()
            for raw_p in parties:
                core = _core_party_phrase(raw_p)
                if core and core not in seen_p:
                    seen_p.add(core)
                    phrases.append(core)
                for b in _brand_tokens(core):
                    if b not in seen_b:
                        seen_b.add(b)
                        brands.append(b)
            self._file_index.append((fname, phrases, brands))

    def _match_parties(self, question: str) -> list[str]:
        norm_q = _normalize_text(question)
        if not norm_q:
            return []

        scored: list[tuple[int, str]] = []
        for fname, phrases, brands in self._file_index:
            phrase_hits = sum(1 for p in phrases if len(p) >= 4 and _phrase_in_text(p, norm_q))
            brand_hits = sum(1 for b in brands if _phrase_in_text(b, norm_q))
            # Weight full core party phrase matches heavily over single brand-word matches
            score = phrase_hits * 4 + brand_hits
            if score > 0:
                scored.append((score, fname))

        if not scored:
            return []

        max_score = max(s for s, _ in scored)
        # Require either at least one strong core phrase match (score >= 4) or 2+ brand hits
        if max_score < 2:
            return []
        top_files = [fname for s, fname in scored if s == max_score]
        # Avoid noisy multi-file filtering if more than 3 files tie on a weak token
        if len(top_files) > 3:
            return []
        return top_files

    def resolve(self, question: str, agreement_id: str | None = None) -> RouteResult:
        """Resolve candidate contract filenames for a question (and optional agreement_id)."""
        doc_matches = [m.lower() for m in _DOC_RE.findall(question)]
        if doc_matches:
            return {
                "candidate_files": list(dict.fromkeys(doc_matches)),
                "matched_by": "doc_filename",
                "agreement_id": None,
            }

        agr_matches = [m.upper() for m in _AGR_RE.findall(question)]
        agr_key = agr_matches[0] if agr_matches else (agreement_id.strip().upper() if agreement_id else None)
        if agr_key and agr_key in self.agr_to_file:
            return {
                "candidate_files": [self.agr_to_file[agr_key]],
                "matched_by": "reconciled_register_id",
                "agreement_id": agr_key,
            }

        party_files = self._match_parties(question)
        if party_files:
            return {
                "candidate_files": party_files,
                "matched_by": "reviewed_party_metadata",
                "agreement_id": agr_key,
            }

        return {
            "candidate_files": [],
            "matched_by": "global_fallback",
            "agreement_id": agr_key,
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Inspect local candidate-file routing for a question.")
    parser.add_argument("question", help="Question text to route.")
    parser.add_argument("--agreement-id", default=None)
    args = parser.parse_args()

    router = ContractRouter()
    print(json.dumps(router.resolve(args.question, agreement_id=args.agreement_id), indent=2))
