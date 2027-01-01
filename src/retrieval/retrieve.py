"""Baseline Chroma similarity retriever with source eligibility & Flow/Safety interface (R3)."""
import argparse
import json
import re
import textwrap
from pathlib import Path
from typing import Any, TypedDict

from langchain_chroma import Chroma

from src.retrieval.llm_client import LoggedEmbeddings

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_INDEX_DIR = ROOT / "data" / "index"


class Passage(TypedDict):
    chunk_id: str
    document_id: str
    file: str
    filename: str
    source_path: str
    clean_sha256: str
    corpus_type: str
    section_title: str
    start_offset: int
    end_offset: int
    text: str
    score: float
    rank: int


class RetrievalResult(TypedDict):
    query_masked: str
    candidate_files: list[str]
    passages: list[Passage]
    eligible_corpus: list[str]
    config: dict[str, Any]
    failure_reason: str | None


def mask_query(text: str) -> str:
    """Use Flow & Safety Owner's src/mask.py if present, else fallback regex masking.

    Raises ValueError if blocked bank account or credential data is detected.
    """
    try:
        from src.mask import contains_blocked_sensitive_data, mask_text  # type: ignore

        if contains_blocked_sensitive_data(text):
            raise ValueError("Input contains blocked bank account or credential data.")
        return mask_text(text)
    except ImportError:
        masked = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
        masked = re.sub(r"(?<!\w)(?:\+?\d[\d\s\-]{8,16}\d)(?!\w)", "[NUMBER]", masked)
        return masked


def _normalize_filename(name: str) -> str:
    return str(name).replace("\\", "/").split("/")[-1].strip()


class ContractRetriever:
    """Plain Chroma cosine-similarity retriever with explicit source eligibility enforcement."""

    def __init__(
        self,
        index_dir: Path = DEFAULT_INDEX_DIR,
        dimensions: int | None = 768,
        embed_model: str | None = None,
    ):
        self.index_dir = Path(index_dir)
        self.chroma_dir = self.index_dir / "chroma"
        self.meta_path = self.index_dir / "index_meta.json"

        if not self.chroma_dir.exists():
            raise FileNotFoundError(
                f"{self.chroma_dir} not found. Run `python -m src.retrieval.index` first."
            )

        self.index_meta: dict[str, Any] = {}
        self.primary_files: set[str] = set()
        self.partial_files: set[str] = set()
        if self.meta_path.exists():
            self.index_meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
            for rec in self.index_meta.get("documents", []):
                fname = rec["filename"]
                if rec.get("corpus_type") == "partial":
                    self.partial_files.add(fname)
                else:
                    self.primary_files.add(fname)

        embeddings = LoggedEmbeddings(model=embed_model, dimensions=dimensions)
        self.embed_model = embeddings.model
        self.vectorstore = Chroma(
            collection_name="contracts",
            embedding_function=embeddings,
            persist_directory=str(self.chroma_dir),
        )

    def _check_eligibility(
        self,
        file_filter: str | list[str] | None,
        include_partial: bool,
    ) -> tuple[list[str], list[str], str | None]:
        """Validate candidate files against indexed primary/partial eligibility."""
        eligible_corpus = ["primary", "partial"] if include_partial else ["primary"]
        allowed_files = set(self.primary_files) | (self.partial_files if include_partial else set())

        if file_filter is None:
            return [], eligible_corpus, None

        requested = [_normalize_filename(file_filter)] if isinstance(file_filter, str) else [
            _normalize_filename(f) for f in file_filter if str(f).strip()
        ]
        if not requested:
            return [], eligible_corpus, "empty_file_filter"

        if not allowed_files:
            return requested, eligible_corpus, None

        valid = [f for f in requested if f in allowed_files]
        if valid:
            return valid, eligible_corpus, None

        if any(f in self.partial_files for f in requested) and not include_partial:
            return [], eligible_corpus, f"partial_corpus_excluded:{','.join(requested)}"
        return [], eligible_corpus, f"ineligible_or_missing_file:{','.join(requested)}"

    @staticmethod
    def _build_where(candidate_files: list[str], include_partial: bool) -> dict | None:
        clauses: list[dict] = []
        if not include_partial:
            clauses.append({"corpus_type": "primary"})
        if len(candidate_files) == 1:
            clauses.append({"file": candidate_files[0]})
        elif len(candidate_files) > 1:
            clauses.append({"file": {"$in": candidate_files}})

        if not clauses:
            return None
        return clauses[0] if len(clauses) == 1 else {"$and": clauses}

    def retrieve_with_audit(
        self,
        query: str,
        k: int = 4,
        file_filter: str | list[str] | None = None,
        include_partial: bool = False,
        score_threshold: float | None = None,
    ) -> RetrievalResult:
        """Retrieve passages plus eligibility, config/version, and decline/failure reason for flow.py."""
        config = {
            "mode": "chroma_baseline",
            "version": self.index_meta.get("version", "thin_v1"),
            "embed_model": self.embed_model,
            "k": k,
            "score_threshold": score_threshold,
            "include_partial": include_partial,
        }

        try:
            safe_query = mask_query(query)
        except ValueError:
            return {
                "query_masked": "[BLOCKED]",
                "candidate_files": [],
                "passages": [],
                "eligible_corpus": ["primary", "partial"] if include_partial else ["primary"],
                "config": config,
                "failure_reason": "blocked_sensitive_data",
            }

        candidate_files, eligible_corpus, eligibility_err = self._check_eligibility(file_filter, include_partial)

        if eligibility_err is not None:
            return {
                "query_masked": safe_query,
                "candidate_files": [],
                "passages": [],
                "eligible_corpus": eligible_corpus,
                "config": config,
                "failure_reason": eligibility_err,
            }

        where = self._build_where(candidate_files, include_partial)
        hits = self.vectorstore.similarity_search_with_score(safe_query, k=k, filter=where)

        passages: list[Passage] = []
        seen_chunks: set[str] = set()
        for doc, distance in hits:
            meta = doc.metadata
            corpus_type = str(meta.get("corpus_type", "primary"))
            if not include_partial and corpus_type != "primary":
                continue

            fname = str(meta.get("file", ""))
            cid = str(meta.get("chunk_id", fname))
            if cid in seen_chunks:
                continue
            seen_chunks.add(cid)

            score = round(1.0 - float(distance), 4)
            if score_threshold is not None and score < score_threshold:
                continue

            passages.append(
                {
                    "chunk_id": cid,
                    "document_id": str(meta.get("document_id", Path(fname).stem)),
                    "file": fname,
                    "filename": str(meta.get("filename", fname)),
                    "source_path": str(meta.get("source_path", fname)),
                    "clean_sha256": str(meta.get("clean_sha256", "")),
                    "corpus_type": corpus_type,
                    "section_title": str(meta.get("section_title", "")),
                    "start_offset": int(meta.get("start_offset", 0)),
                    "end_offset": int(meta.get("end_offset", len(doc.page_content))),
                    "text": doc.page_content,
                    "score": score,
                    "rank": len(passages) + 1,
                }
            )

        failure_reason = None
        if not passages:
            failure_reason = "below_score_threshold" if hits else "no_matching_passages"

        resolved_files = candidate_files or list(dict.fromkeys(p["file"] for p in passages))
        return {
            "query_masked": safe_query,
            "candidate_files": resolved_files,
            "passages": passages,
            "eligible_corpus": eligible_corpus,
            "config": config,
            "failure_reason": failure_reason,
        }

    def retrieve(
        self,
        query: str,
        k: int = 4,
        file_filter: str | list[str] | None = None,
        include_partial: bool = False,
        score_threshold: float | None = None,
    ) -> list[Passage]:
        """Return ranked passages directly (convenience wrapper over retrieve_with_audit)."""
        return self.retrieve_with_audit(
            query=query,
            k=k,
            file_filter=file_filter,
            include_partial=include_partial,
            score_threshold=score_threshold,
        )["passages"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect baseline Chroma results for a query.")
    parser.add_argument("query", help="Question to search for.")
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--file", dest="file_filter", default=None, help="Optional exact contract filename.")
    parser.add_argument("--include-partial", action="store_true")
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    args = parser.parse_args()

    retriever = ContractRetriever(index_dir=args.index_dir)
    out = retriever.retrieve_with_audit(
        args.query, k=args.k, file_filter=args.file_filter, include_partial=args.include_partial
    )
    print(f"Eligible corpus: {out['eligible_corpus']} | Failure: {out['failure_reason']}")
    for p in out["passages"]:
        print(
            f"--- Rank {p['rank']} ({p['file']} | {p['chunk_id']} | "
            f"offsets={p['start_offset']}:{p['end_offset']} | score={p['score']:.4f}) ---"
        )
        print(textwrap.fill(p["text"], width=100))
        print()


if __name__ == "__main__":
    main()
