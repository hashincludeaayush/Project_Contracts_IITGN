"""Baseline Chroma similarity retriever with standardized passage dicts (R3)."""
import argparse
import re
import textwrap
from pathlib import Path
from typing import TypedDict

from langchain_chroma import Chroma

from src.llm_client import LoggedEmbeddings

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHROMA_DIR = ROOT / "data" / "index" / "chroma"


class Passage(TypedDict):
    chunk_id: str
    file: str
    text: str
    score: float


def mask_query(text: str) -> str:
    """Use Flow & Safety Owner's src/mask.py if present, else fallback regex masking."""
    try:
        from src.mask import mask_text  # type: ignore

        return mask_text(text)
    except ImportError:
        masked = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
        masked = re.sub(r"(?<!\w)(?:\+?\d[\d\s\-]{8,16}\d)(?!\w)", "[NUMBER]", masked)
        return masked


class ContractRetriever:
    """Plain Chroma cosine-similarity search for the thin baseline."""

    def __init__(
        self,
        chroma_dir: Path = DEFAULT_CHROMA_DIR,
        dimensions: int | None = 768,
        embed_model: str | None = None,
    ):
        self.chroma_dir = Path(chroma_dir)
        if not self.chroma_dir.exists():
            raise FileNotFoundError(f"{self.chroma_dir} not found. Run `python -m src.index` first.")
        embeddings = LoggedEmbeddings(model=embed_model, dimensions=dimensions)
        self.vectorstore = Chroma(
            collection_name="contracts",
            embedding_function=embeddings,
            persist_directory=str(self.chroma_dir),
        )

    def retrieve(self, query: str, k: int = 4, file_filter: str | None = None) -> list[Passage]:
        """Return top-k passages sorted by descending cosine similarity score."""
        safe_query = mask_query(query)
        where = {"file": file_filter} if file_filter else None
        hits = self.vectorstore.similarity_search_with_score(safe_query, k=k, filter=where)
        passages: list[Passage] = []
        for doc, distance in hits:
            fname = str(doc.metadata.get("file", ""))
            cid = str(doc.metadata.get("chunk_id", fname))
            passages.append(
                {
                    "chunk_id": cid,
                    "file": fname,
                    "text": doc.page_content,
                    "score": round(1.0 - float(distance), 4),
                }
            )
        return passages


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect baseline Chroma results for a query.")
    parser.add_argument("query", help="Question to search for.")
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--file", dest="file_filter", default=None, help="Optional exact contract filename.")
    parser.add_argument("--chroma-dir", type=Path, default=DEFAULT_CHROMA_DIR)
    args = parser.parse_args()

    retriever = ContractRetriever(chroma_dir=args.chroma_dir)
    results = retriever.retrieve(args.query, k=args.k, file_filter=args.file_filter)
    for i, p in enumerate(results, 1):
        print(f"--- Result {i} ({p['file']} | {p['chunk_id']} | score={p['score']:.4f}) ---")
        print(textwrap.fill(p["text"], width=100))
        print()


if __name__ == "__main__":
    main()
