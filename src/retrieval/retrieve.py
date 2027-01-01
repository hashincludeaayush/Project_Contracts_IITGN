"""Contract retriever supporting Chroma, BM25, and Hybrid RRF (R3 / Decision 6).

Matches the notebook hybrid setup: Chroma similarity (k=5) + BM25 (k=4) fused via
weighted Reciprocal Rank Fusion (weights=[0.5, 0.5], rrf_k=60), while keeping
the plain Chroma `thin` baseline and strict source-eligibility checks intact.
"""
import argparse
import json
import re
import textwrap
from pathlib import Path
from typing import Any, TypedDict

from langchain_chroma import Chroma
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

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


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class ContractRetriever:
    """Supports Chroma similarity (`thin`/`chroma`), `bm25`, and `hybrid` RRF."""

    def __init__(
        self,
        index_dir: Path = DEFAULT_INDEX_DIR,
        dimensions: int | None = 768,
        embed_model: str | None = None,
        load_vectorstore: bool = True,
    ):
        self.index_dir = Path(index_dir)
        self.chroma_dir = self.index_dir / "chroma"
        self.chunks_path = self.index_dir / "chunks.jsonl"
        self.meta_path = self.index_dir / "index_meta.json"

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

        self.vectorstore: Chroma | None = None
        self.embed_model = embed_model or "none"
        if load_vectorstore:
            if not self.chroma_dir.exists():
                raise FileNotFoundError(
                    f"{self.chroma_dir} not found. Run `python -m src.retrieval.index` first."
                )
            embeddings = LoggedEmbeddings(model=embed_model, dimensions=dimensions)
            self.embed_model = embeddings.model
            self.vectorstore = Chroma(
                collection_name="contracts",
                embedding_function=embeddings,
                persist_directory=str(self.chroma_dir),
            )

        self.chunks = self._load_chunks()
        self._bm25 = BM25Okapi([_tokenize(d.page_content) for d in self.chunks]) if self.chunks else None

    def _load_chunks(self) -> list[Document]:
        """Load chunks from chunks.jsonl or fall back to existing Chroma documents (zero re-embedding)."""
        if self.chunks_path.exists():
            docs: list[Document] = []
            for line in self.chunks_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    docs.append(Document(page_content=row["page_content"], metadata=row["metadata"]))
            return docs

        if self.vectorstore is not None:
            raw = self.vectorstore.get(include=["documents", "metadatas"])
            docs = [
                Document(page_content=text, metadata=meta or {})
                for text, meta in zip(raw.get("documents") or [], raw.get("metadatas") or [])
                if text
            ]
            docs.sort(key=lambda d: (str(d.metadata.get("file", "")), int(d.metadata.get("start_offset", 0))))
            return docs
        return []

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

    def _search_chroma(
        self,
        safe_query: str,
        k: int,
        candidate_files: list[str],
        include_partial: bool,
    ) -> list[tuple[Document, float]]:
        if self.vectorstore is None:
            raise RuntimeError("Chroma vectorstore was not loaded.")
        where = self._build_where(candidate_files, include_partial)
        hits = self.vectorstore.similarity_search_with_score(safe_query, k=k, filter=where)
        return [(doc, round(1.0 - float(distance), 4)) for doc, distance in hits]

    def _search_bm25(
        self,
        safe_query: str,
        k: int,
        candidate_files: list[str],
        include_partial: bool,
    ) -> list[tuple[Document, float]]:
        if self._bm25 is None or not self.chunks:
            return []
        q_tokens = _tokenize(safe_query)
        if not q_tokens:
            return []

        scores = self._bm25.get_scores(q_tokens)
        allowed_set = set(candidate_files) if candidate_files else None
        ranked = sorted(range(len(self.chunks)), key=lambda idx: scores[idx], reverse=True)

        hits: list[tuple[Document, float]] = []
        for idx in ranked:
            doc = self.chunks[idx]
            meta = doc.metadata
            corpus_type = str(meta.get("corpus_type", "primary"))
            if not include_partial and corpus_type != "primary":
                continue
            fname = str(meta.get("file", ""))
            if allowed_set is not None and fname not in allowed_set:
                continue
            hits.append((doc, round(float(scores[idx]), 4)))
            if len(hits) >= k:
                break
        return hits

    def _search_hybrid_rrf(
        self,
        safe_query: str,
        k: int,
        k_bm25: int,
        weights: tuple[float, float],
        rrf_k: int,
        candidate_files: list[str],
        include_partial: bool,
    ) -> list[tuple[Document, float]]:
        """Weighted Reciprocal Rank Fusion over BM25 and Chroma similarity (notebook cell 18)."""
        bm25_hits = self._search_bm25(safe_query, k=k_bm25, candidate_files=candidate_files, include_partial=include_partial)
        chroma_hits = self._search_chroma(safe_query, k=k, candidate_files=candidate_files, include_partial=include_partial)

        rrf_scores: dict[str, float] = {}
        doc_by_id: dict[str, Document] = {}
        for weight, hits in zip(weights, (bm25_hits, chroma_hits)):
            for rank, (doc, _) in enumerate(hits, start=1):
                meta = doc.metadata
                cid = str(meta.get("chunk_id") or f"{meta.get('file', '')}::{meta.get('start_offset', 0)}")
                doc_by_id[cid] = doc
                rrf_scores[cid] = rrf_scores.get(cid, 0.0) + weight / (rank + rrf_k)

        max_possible = sum(weights) / (1.0 + rrf_k)
        ordered_ids = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)[:k]
        return [
            (doc_by_id[cid], round(rrf_scores[cid] / max_possible, 4) if max_possible > 0 else 0.0)
            for cid in ordered_ids
        ]

    @staticmethod
    def _to_passage(doc: Document, score: float, rank: int) -> Passage:
        meta = doc.metadata
        fname = str(meta.get("file", ""))
        cid = str(meta.get("chunk_id", fname))
        return {
            "chunk_id": cid,
            "document_id": str(meta.get("document_id", Path(fname).stem)),
            "file": fname,
            "filename": str(meta.get("filename", fname)),
            "source_path": str(meta.get("source_path", fname)),
            "clean_sha256": str(meta.get("clean_sha256", "")),
            "corpus_type": str(meta.get("corpus_type", "primary")),
            "section_title": str(meta.get("section_title", "")),
            "start_offset": int(meta.get("start_offset", 0)),
            "end_offset": int(meta.get("end_offset", len(doc.page_content))),
            "text": doc.page_content,
            "score": score,
            "rank": rank,
        }

    def retrieve_with_audit(
        self,
        query: str,
        k: int = 5,
        file_filter: str | list[str] | None = None,
        include_partial: bool = False,
        score_threshold: float | None = None,
        mode: str = "hybrid",
        k_bm25: int = 4,
        weights: tuple[float, float] = (0.5, 0.5),
        rrf_k: int = 60,
    ) -> RetrievalResult:
        """Retrieve passages plus eligibility, config/version, and decline/failure reason for flow.py."""
        normalized_mode = "chroma" if mode == "thin" else mode
        config = {
            "mode": normalized_mode,
            "version": "hybrid_rrf_v1" if normalized_mode == "hybrid" else self.index_meta.get("version", "thin_v1"),
            "embed_model": self.embed_model if normalized_mode != "bm25" else "none",
            "k": k,
            "k_bm25": k_bm25 if normalized_mode in ("bm25", "hybrid") else None,
            "weights": list(weights) if normalized_mode == "hybrid" else None,
            "rrf_k": rrf_k if normalized_mode == "hybrid" else None,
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

        if normalized_mode == "chroma":
            hits = self._search_chroma(safe_query, k=k, candidate_files=candidate_files, include_partial=include_partial)
        elif normalized_mode == "bm25":
            hits = self._search_bm25(safe_query, k=k, candidate_files=candidate_files, include_partial=include_partial)
        elif normalized_mode == "hybrid":
            hits = self._search_hybrid_rrf(
                safe_query,
                k=k,
                k_bm25=k_bm25,
                weights=weights,
                rrf_k=rrf_k,
                candidate_files=candidate_files,
                include_partial=include_partial,
            )
        else:
            raise ValueError(f"Unknown retrieval mode: {mode}. Use 'hybrid', 'chroma', 'thin', or 'bm25'.")

        passages: list[Passage] = []
        seen_chunks: set[str] = set()
        for doc, score in hits:
            corpus_type = str(doc.metadata.get("corpus_type", "primary"))
            if not include_partial and corpus_type != "primary":
                continue

            fname = str(doc.metadata.get("file", ""))
            cid = str(doc.metadata.get("chunk_id", fname))
            if cid in seen_chunks:
                continue
            seen_chunks.add(cid)

            if score_threshold is not None and score < score_threshold:
                continue

            passages.append(self._to_passage(doc, score=score, rank=len(passages) + 1))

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
        k: int = 5,
        file_filter: str | list[str] | None = None,
        include_partial: bool = False,
        score_threshold: float | None = None,
        mode: str = "hybrid",
        k_bm25: int = 4,
        weights: tuple[float, float] = (0.5, 0.5),
        rrf_k: int = 60,
    ) -> list[Passage]:
        """Return ranked passages directly (convenience wrapper over retrieve_with_audit)."""
        return self.retrieve_with_audit(
            query=query,
            k=k,
            file_filter=file_filter,
            include_partial=include_partial,
            score_threshold=score_threshold,
            mode=mode,
            k_bm25=k_bm25,
            weights=weights,
            rrf_k=rrf_k,
        )["passages"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect retrieved contract chunks for a query.")
    parser.add_argument("query", help="Question to search for.")
    parser.add_argument("--mode", choices=["hybrid", "chroma", "thin", "bm25"], default="hybrid")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--k-bm25", type=int, default=4)
    parser.add_argument("--file", dest="file_filter", default=None, help="Optional exact contract filename.")
    parser.add_argument("--include-partial", action="store_true")
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    args = parser.parse_args()

    retriever = ContractRetriever(index_dir=args.index_dir, load_vectorstore=(args.mode != "bm25"))
    out = retriever.retrieve_with_audit(
        args.query,
        k=args.k,
        file_filter=args.file_filter,
        include_partial=args.include_partial,
        mode=args.mode,
        k_bm25=args.k_bm25,
    )
    print(f"Mode: {out['config']['mode']} | Eligible corpus: {out['eligible_corpus']} | Failure: {out['failure_reason']}")
    for p in out["passages"]:
        print(
            f"--- Rank {p['rank']} ({p['file']} | {p['chunk_id']} | "
            f"offsets={p['start_offset']}:{p['end_offset']} | score={p['score']:.4f}) ---"
        )
        print(textwrap.fill(p["text"], width=100))
        print()


if __name__ == "__main__":
    main()
