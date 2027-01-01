"""Build the baseline Chroma vector index from the Data Owner's clean corpus manifest (R3).

Source eligibility:
- Reads data/clean/contracts/corpus_manifest.json (38 primary contracts) by default.
- Verifies UTF-8 decoding, unique filename/source_path, and clean SHA-256 hashes.
- Keeps partial contracts (data/clean/partial_contracts/) excluded unless --include-partial is set.
- Preserves provenance, offsets, and hashes on every chunk; never indexes register/ledger/mails.
"""
import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.retrieval.llm_client import LoggedEmbeddings

ROOT = Path(__file__).resolve().parent.parent.parent
PRIMARY_MANIFEST = ROOT / "data" / "clean" / "contracts" / "corpus_manifest.json"
PARTIAL_MANIFEST = ROOT / "data" / "clean" / "partial_contracts" / "corpus_manifest.json"
INDEX_DIR = ROOT / "data" / "index"
CHROMA_DIR = INDEX_DIR / "chroma"
CHUNKS_PATH = INDEX_DIR / "chunks.jsonl"
INDEX_META_PATH = INDEX_DIR / "index_meta.json"


def _extract_entries(payload: object) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("entries", "contracts", "files", "documents", "items"):
            if isinstance(payload.get(key), list):
                return payload[key]
    raise ValueError("Unsupported corpus_manifest.json structure; expected a list or dict with 'entries'.")


def _resolve_clean_path(entry: dict, manifest_dir: Path, filename: str) -> Path:
    for key in ("clean_path", "clean_file_path", "output_path", "path"):
        val = entry.get(key)
        if val:
            p = Path(str(val))
            return p if p.is_absolute() else (ROOT / p if (ROOT / p).exists() else manifest_dir / p.name)
    return manifest_dir / filename


def load_manifest_documents(
    manifest_path: Path,
    default_corpus_type: str = "primary",
) -> tuple[list[Document], list[dict]]:
    """Load and SHA-256-verify contracts strictly from a corpus_manifest.json file."""
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"{manifest_path} not found. Run the Data Owner's corpus build scripts first."
        )

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = _extract_entries(payload)
    manifest_dir = manifest_path.parent

    seen_files: set[str] = set()
    seen_sources: set[str] = set()
    docs: list[Document] = []
    verified_records: list[dict] = []

    for entry in entries:
        filename = str(
            entry.get("filename")
            or entry.get("file")
            or entry.get("clean_filename")
            or Path(str(entry.get("clean_path", ""))).name
        ).strip()
        if not filename:
            raise ValueError(f"Manifest entry missing filename in {manifest_path}: {entry}")

        source_path = str(
            entry.get("archive_source_path")
            or entry.get("source_path")
            or entry.get("raw_path")
            or filename
        ).strip()

        if filename in seen_files:
            raise ValueError(f"Duplicate filename in {manifest_path}: {filename}")
        if source_path in seen_sources:
            raise ValueError(f"Duplicate source_path in {manifest_path}: {source_path}")
        seen_files.add(filename)
        seen_sources.add(source_path)

        clean_path = _resolve_clean_path(entry, manifest_dir, filename)
        if not clean_path.exists():
            raise FileNotFoundError(f"Clean contract listed in manifest is missing: {clean_path}")

        raw_bytes = clean_path.read_bytes()
        text = raw_bytes.decode("utf-8").replace("\r\n", "\n")
        if not text.strip():
            raise ValueError(f"Empty clean contract in manifest: {clean_path}")

        raw_sha256 = hashlib.sha256(raw_bytes).hexdigest().lower()
        lf_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest().lower()
        expected_sha256 = str(entry.get("clean_sha256") or entry.get("sha256") or "").strip().lower()
        if expected_sha256:
            if expected_sha256 == raw_sha256:
                actual_sha256 = raw_sha256
            elif expected_sha256 == lf_sha256:
                # Git on Windows (core.autocrlf) converts LF -> CRLF on checkout; keep LF text & hash.
                actual_sha256 = lf_sha256
            else:
                raise ValueError(
                    f"SHA-256 mismatch for {filename}: expected {expected_sha256}, got {raw_sha256} (lf={lf_sha256})"
                )
        else:
            actual_sha256 = lf_sha256

        doc_id = str(entry.get("document_id") or entry.get("doc_id") or Path(filename).stem).strip()
        corpus_type = str(entry.get("corpus_type") or default_corpus_type).strip()

        meta = {
            "document_id": doc_id,
            "file": filename,
            "filename": filename,
            "source_path": source_path,
            "clean_sha256": actual_sha256,
            "corpus_type": corpus_type,
        }
        docs.append(Document(page_content=text, metadata=meta))
        verified_records.append(meta)

    print(f"Verified {len(docs)} {default_corpus_type} agreements from {manifest_path}")
    return docs, verified_records


def chunk_documents(
    docs: list[Document],
    chunker: str = "recursive",
    chunk_size: int = 1500,
    chunk_overlap: int = 150,
    min_chunk_size: int = 500,
    percentile_threshold: float = 95.0,
    embeddings: LoggedEmbeddings | None = None,
) -> list[Document]:
    """Split agreements into chunks while preserving provenance and decoded offsets."""
    cap_splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", ". ", " ", ""],
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        add_start_index=True,
    )

    if chunker == "semantic":
        if embeddings is None:
            raise ValueError("embeddings must be provided when chunker='semantic'.")
        from langchain_experimental.text_splitter import SemanticChunker

        semantic_splitter = SemanticChunker(
            embeddings=embeddings,
            breakpoint_threshold_type="percentile",
            breakpoint_threshold_amount=percentile_threshold,
            min_chunk_size=min_chunk_size,
        )
        semantic_docs: list[Document] = []
        for idx, doc in enumerate(docs, 1):
            semantic_docs.extend(semantic_splitter.split_documents([doc]))
            print(f"Semantic split {idx}/{len(docs)}: {doc.metadata['file']}")
            if idx < len(docs):
                time.sleep(0.2)
        raw_chunks = cap_splitter.split_documents(semantic_docs)
    elif chunker == "recursive":
        raw_chunks = cap_splitter.split_documents(docs)
    else:
        raise ValueError(f"Unknown chunker: {chunker}. Use 'recursive' or 'semantic'.")

    chunks: list[Document] = []
    per_doc_idx: dict[str, int] = {}
    for d in raw_chunks:
        raw_text = d.page_content
        stripped = raw_text.strip()
        if not stripped:
            continue
        leading_ws = len(raw_text) - len(raw_text.lstrip())
        start_offset = max(0, int(d.metadata.get("start_index", 0)) + leading_ws)
        end_offset = start_offset + len(stripped)

        doc_id = d.metadata["document_id"]
        c_idx = per_doc_idx.get(doc_id, 0)
        per_doc_idx[doc_id] = c_idx + 1

        chunks.append(
            Document(
                page_content=stripped,
                metadata={
                    "chunk_id": f"{doc_id}::{c_idx}",
                    "document_id": doc_id,
                    "file": d.metadata["file"],
                    "filename": d.metadata["filename"],
                    "source_path": d.metadata["source_path"],
                    "clean_sha256": d.metadata["clean_sha256"],
                    "corpus_type": d.metadata["corpus_type"],
                    "section_title": "",
                    "start_offset": start_offset,
                    "end_offset": end_offset,
                },
            )
        )
    print(f"Total chunks created ({chunker}): {len(chunks)}")
    return chunks


def build_chroma_index(
    chunks: list[Document],
    embeddings: LoggedEmbeddings,
    persist_dir: Path,
    rebuild: bool = False,
    batch_size: int = 100,
) -> Chroma:
    """Persist chunks into Chroma in batches with cosine distance."""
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


def save_chunks_jsonl(chunks: list[Document], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({"page_content": c.page_content, "metadata": c.metadata}, ensure_ascii=False) + "\n")
    print(f"Saved {len(chunks)} chunks to {path}")


def save_index_meta(
    path: Path,
    records: list[dict],
    chunker: str,
    chunk_size: int,
    chunk_overlap: int,
    min_chunk_size: int,
    percentile_threshold: float,
    embed_model: str,
    dimensions: int,
    include_partial: bool,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "version": "semantic_v1" if chunker == "semantic" else "thin_v1",
        "include_partial_indexed": include_partial,
        "chunker": chunker,
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "min_chunk_size": min_chunk_size if chunker == "semantic" else None,
        "percentile_threshold": percentile_threshold if chunker == "semantic" else None,
        "embed_model": embed_model,
        "dimensions": dimensions,
        "document_count": len(records),
        "documents": records,
    }
    path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Saved index metadata to {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build baseline Chroma index from corpus_manifest.json.")
    parser.add_argument("--primary-manifest", type=Path, default=PRIMARY_MANIFEST)
    parser.add_argument("--partial-manifest", type=Path, default=PARTIAL_MANIFEST)
    parser.add_argument("--include-partial", action="store_true", help="Also index partial contracts (excluded in thin baseline).")
    parser.add_argument("--index-dir", type=Path, default=INDEX_DIR)
    parser.add_argument("--chunker", choices=["recursive", "semantic"], default="recursive")
    parser.add_argument("--chunk-size", type=int, default=1500)
    parser.add_argument("--chunk-overlap", type=int, default=150)
    parser.add_argument("--min-chunk-size", type=int, default=500)
    parser.add_argument("--percentile-threshold", type=float, default=95.0)
    parser.add_argument("--dimensions", type=int, default=768)
    parser.add_argument("--embed-model", default=None)
    parser.add_argument("--rebuild", action="store_true", help="Delete and rebuild existing Chroma index.")
    args = parser.parse_args()

    embeddings = LoggedEmbeddings(model=args.embed_model, dimensions=args.dimensions)
    docs, records = load_manifest_documents(args.primary_manifest, default_corpus_type="primary")
    if args.include_partial and args.partial_manifest.exists():
        p_docs, p_records = load_manifest_documents(args.partial_manifest, default_corpus_type="partial")
        docs.extend(p_docs)
        records.extend(p_records)

    chunks = chunk_documents(
        docs,
        chunker=args.chunker,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        min_chunk_size=args.min_chunk_size,
        percentile_threshold=args.percentile_threshold,
        embeddings=embeddings if args.chunker == "semantic" else None,
    )
    save_chunks_jsonl(chunks, args.index_dir / "chunks.jsonl")
    build_chroma_index(chunks, embeddings, args.index_dir / "chroma", rebuild=args.rebuild)
    save_index_meta(
        args.index_dir / "index_meta.json",
        records=records,
        chunker=args.chunker,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        min_chunk_size=args.min_chunk_size,
        percentile_threshold=args.percentile_threshold,
        embed_model=embeddings.model,
        dimensions=args.dimensions,
        include_partial=args.include_partial,
    )


if __name__ == "__main__":
    main()
