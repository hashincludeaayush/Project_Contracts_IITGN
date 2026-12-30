"""Build the baseline Chroma vector index from data/clean/ (R3)."""
import argparse
import shutil
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.llm_client import LoggedEmbeddings

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
CHROMA_DIR = ROOT / "data" / "index" / "chroma"


def load_clean_documents(clean_dir: Path) -> list[Document]:
    """Load non-empty cleaned agreement .txt files with filename metadata."""
    if not clean_dir.exists():
        raise FileNotFoundError(
            f"{clean_dir} does not exist. Run the Data Owner's ingest script first to populate data/clean/."
        )
    files = sorted(clean_dir.glob("*.txt"))
    if not files:
        raise FileNotFoundError(f"No .txt agreements found in {clean_dir}.")

    docs: list[Document] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        if text.strip():
            docs.append(Document(page_content=text, metadata={"file": path.name, "source": str(path)}))
    print(f"Loaded {len(docs)} non-empty agreements from {clean_dir}")
    return docs


def chunk_documents(
    docs: list[Document],
    chunk_size: int = 1500,
    chunk_overlap: int = 150,
) -> list[Document]:
    """Split agreements into passages while preserving exact contract wording and filename."""
    splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", ". ", " ", ""],
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    raw_chunks = splitter.split_documents(docs)

    chunks: list[Document] = []
    per_file_idx: dict[str, int] = {}
    for d in raw_chunks:
        text = d.page_content.strip()
        if not text:
            continue
        fname = d.metadata["file"]
        c_idx = per_file_idx.get(fname, 0)
        per_file_idx[fname] = c_idx + 1
        chunks.append(
            Document(
                page_content=text,
                metadata={"file": fname, "chunk_id": f"{fname}::{c_idx}"},
            )
        )
    print(f"Total chunks created: {len(chunks)}")
    return chunks


def build_chroma_index(
    chunks: list[Document],
    embeddings: LoggedEmbeddings,
    persist_dir: Path,
    rebuild: bool = False,
    batch_size: int = 100,
) -> Chroma:
    """Persist chunks into Chroma in batches."""
    if rebuild and persist_dir.exists():
        shutil.rmtree(persist_dir)
    persist_dir.mkdir(parents=True, exist_ok=True)

    vectorstore = Chroma(
        collection_name="contracts",
        embedding_function=embeddings,
        persist_directory=str(persist_dir),
        collection_metadata={"hnsw:space": "cosine"},
    )

    if vectorstore._collection.count() == 0:
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            ids = [c.metadata["chunk_id"] for c in batch]
            vectorstore.add_documents(batch, ids=ids)
            print(f"Embedded {min(i + batch_size, len(chunks))}/{len(chunks)} chunks")
    else:
        print(f"Reusing existing Chroma collection ({vectorstore._collection.count()} chunks) at {persist_dir}")
    return vectorstore


def main() -> None:
    parser = argparse.ArgumentParser(description="Build baseline Chroma index from data/clean/.")
    parser.add_argument("--clean-dir", type=Path, default=CLEAN_DIR)
    parser.add_argument("--chroma-dir", type=Path, default=CHROMA_DIR)
    parser.add_argument("--chunk-size", type=int, default=1500)
    parser.add_argument("--chunk-overlap", type=int, default=150)
    parser.add_argument("--dimensions", type=int, default=768)
    parser.add_argument("--embed-model", default=None)
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild existing Chroma index.")
    args = parser.parse_args()

    embeddings = LoggedEmbeddings(model=args.embed_model, dimensions=args.dimensions)
    docs = load_clean_documents(args.clean_dir)
    chunks = chunk_documents(docs, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap)
    build_chroma_index(chunks, embeddings, args.chroma_dir, rebuild=args.rebuild)


if __name__ == "__main__":
    main()
