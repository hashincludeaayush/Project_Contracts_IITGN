"""Unit tests for CrossEncoder reranking and Adaptive k in ContractRetriever."""
from __future__ import annotations

import json
from pathlib import Path

from langchain_core.documents import Document

from src.retrieval.llm_client import AzureCohereReranker
from src.retrieval.retrieve import ContractRetriever


class _FakeReranker:
    """Deterministic local cross-encoder substitute keyed by chunk marker scores."""

    def __init__(self, scores_by_marker: dict[str, float]):
        self.scores_by_marker = scores_by_marker
        self.calls: list[list[tuple[str, str]]] = []

    def predict(self, pairs: list[tuple[str, str]], batch_size: int = 16) -> list[float]:
        self.calls.append(pairs)
        out: list[float] = []
        for _, text in pairs:
            score = 0.001
            for marker, val in self.scores_by_marker.items():
                if marker in text:
                    score = val
                    break
            out.append(score)
        return out


def _make_retriever(tmp_path: Path, chunks: list[Document], reranker=None, **kwargs) -> ContractRetriever:
    index_dir = tmp_path / "index"
    index_dir.mkdir(parents=True, exist_ok=True)
    docs_meta = []
    seen_files = set()
    for doc in chunks:
        fname = doc.metadata["file"]
        if fname not in seen_files:
            seen_files.add(fname)
            docs_meta.append({"filename": fname, "corpus_type": doc.metadata.get("corpus_type", "primary")})
    (index_dir / "index_meta.json").write_text(json.dumps({"version": "test_v1", "documents": docs_meta}), encoding="utf-8")
    with open(index_dir / "chunks.jsonl", "w", encoding="utf-8") as f:
        for doc in chunks:
            f.write(json.dumps({"page_content": doc.page_content, "metadata": doc.metadata}) + "\n")
    return ContractRetriever(index_dir=index_dir, load_vectorstore=False, reranker=reranker, **kwargs)


def _chunk(idx: int, text: str, corpus_type: str = "primary") -> Document:
    return Document(
        page_content=text,
        metadata={
            "chunk_id": f"doc_1001.txt::{idx}",
            "document_id": "doc_1001",
            "file": "doc_1001.txt",
            "filename": "doc_1001.txt",
            "source_path": "partner_desk_handover/contracts/doc_1001.txt",
            "corpus_type": corpus_type,
            "start_offset": idx * 100,
            "end_offset": idx * 100 + len(text),
        },
    )


def test_reranker_promotes_lower_bm25_candidate_above_boilerplate(tmp_path):
    chunks = [
        _chunk(i, f"Boilerplate recitals party clause filler assignment agreement token {i}")
        for i in range(6)
    ] + [
        _chunk(6, "Exact surviving provision assigning rights only upon written notice [TARGET].")
    ]
    fake = _FakeReranker({"[TARGET]": 0.96, "token 0": 0.40})
    retriever = _make_retriever(tmp_path, chunks, reranker=fake, rerank=True, rerank_pool=10)

    audit = retriever.retrieve_with_audit("assignment written notice", mode="bm25", k=3)

    assert len(fake.calls) == 1
    assert len(fake.calls[0]) == 7
    assert audit["passages"][0]["chunk_id"] == "doc_1001.txt::6"
    assert audit["passages"][0]["score"] == 0.96
    assert audit["config"]["rerank"] is True
    assert audit["config"]["selected_k"] == 3


def test_personal_query_data_is_masked_before_reranker(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTRACTS_PERSON_NAMES", "Ada Example")
    chunks = [_chunk(0, "Assignment notice provision and agreement terms")]
    fake = _FakeReranker({"Assignment": 0.9})
    retriever = _make_retriever(tmp_path, chunks, reranker=fake, rerank=True)

    audit = retriever.retrieve_with_audit(
        "Ada Example called 9876543210 about assignment", mode="bm25", k=1
    )

    assert audit["query_masked"] == "[PERSON] called [PHONE] about assignment"
    assert fake.calls[0][0][0] == "[PERSON] called [PHONE] about assignment"
    # Retrieved public contract text is intentionally left unchanged.
    assert fake.calls[0][0][1] == chunks[0].page_content


def test_personal_query_data_is_masked_before_embedding_search(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTRACTS_PERSON_NAMES", "Ada Example")
    chunks = [_chunk(0, "Assignment notice provision and agreement terms")]
    retriever = _make_retriever(tmp_path, chunks, rerank=False)
    received_queries = []

    def capture_search(safe_query, **kwargs):
        received_queries.append(safe_query)
        return [(chunks[0], 0.1)]

    retriever._search_chroma = capture_search
    audit = retriever.retrieve_with_audit(
        "Ada Example called 9876543210 about assignment", mode="chroma", k=1
    )

    assert received_queries == ["[PERSON] called [PHONE] about assignment"]
    assert audit["query_masked"] == received_queries[0]


def test_adaptive_k_stops_when_tail_falls_below_floor(tmp_path):
    chunks = [_chunk(i, f"Assignment clause item [marker_{i:02d}]") for i in range(12)]
    scores = {
        "[marker_00]": 0.95,
        "[marker_01]": 0.80,
        "[marker_02]": 0.60,
        "[marker_03]": 0.50,
        "[marker_04]": 0.20,
        "[marker_05]": 0.002,
    }
    fake = _FakeReranker(scores)
    retriever = _make_retriever(
        tmp_path,
        chunks,
        reranker=fake,
        rerank=True,
        adaptive_k=True,
        min_k=3,
        max_k=8,
        adaptive_min_score=0.05,
        adaptive_rel_ratio=0.10,
    )

    audit = retriever.retrieve_with_audit("assignment clause", mode="bm25", k=3)

    assert len(audit["passages"]) == 5
    assert audit["config"]["adaptive_k"] is True
    assert audit["config"]["selected_k"] == 5
    assert [p["score"] for p in audit["passages"]] == [0.95, 0.8, 0.6, 0.5, 0.2]


def test_adaptive_k_expands_up_to_max_k_when_many_passages_relevant(tmp_path):
    chunks = [_chunk(i, f"Termination provision [term_{i:02d}]") for i in range(15)]
    scores = {f"[term_{i:02d}]": 0.90 - i * 0.03 for i in range(15)}
    fake = _FakeReranker(scores)
    retriever = _make_retriever(
        tmp_path,
        chunks,
        reranker=fake,
        rerank=True,
        adaptive_k=True,
        min_k=4,
        max_k=10,
        adaptive_min_score=0.01,
        adaptive_rel_ratio=0.01,
    )

    audit = retriever.retrieve_with_audit("termination provision", mode="bm25", k=4)

    assert len(audit["passages"]) == 10
    assert audit["config"]["selected_k"] == 10


def test_cohere_reranker_retries_429_and_logs_without_secrets(tmp_path, monkeypatch):
    import httpx
    import src.retrieval.llm_client as llm_client

    monkeypatch.setenv("AZURE_FOUNDRY_SWEDEN_API_KEY", "secret-sweden-key")
    monkeypatch.setenv("AZURE_FOUNDRY_SWEDEN_BASE_URL", "https://example.services.ai.azure.com")

    logged_calls = []

    def fake_logged_call(purpose, fn, **sent):
        logged_calls.append({"purpose": purpose, "sent": sent})
        return fn(**sent)

    monkeypatch.setattr(llm_client, "logged_call", fake_logged_call)
    monkeypatch.setattr(llm_client.time, "sleep", lambda _: None)

    attempts = {"count": 0}

    class FakeResp:
        def __init__(self, status_code, payload=None, headers=None):
            self.status_code = status_code
            self._payload = payload or {}
            self.headers = headers or {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("err", request=None, response=self)

        def json(self):
            return self._payload

    class FakeHttpClient:
        def __init__(self, timeout=30.0):
            self.calls = []

        def post(self, url, headers=None, json=None):
            self.calls.append((url, headers, json))
            attempts["count"] += 1
            if attempts["count"] == 1:
                return FakeResp(429, headers={"retry-after-ms": "10"})
            return FakeResp(
                200,
                payload={
                    "results": [
                        {"index": 1, "relevance_score": 0.91},
                        {"index": 0, "relevance_score": 0.12},
                    ]
                },
            )

    monkeypatch.setattr(llm_client.httpx, "Client", FakeHttpClient)

    chunks = [_chunk(0, "Unrelated boiler"), _chunk(1, "Priority assignment notice provision")]
    retriever = _make_retriever(
        tmp_path,
        chunks,
        rerank=True,
        reranker_model="Cohere-rerank-v4.0-pro",
    )
    audit = retriever.retrieve_with_audit("assignment notice", mode="bm25", k=2)

    assert attempts["count"] == 2
    assert isinstance(retriever._reranker, AzureCohereReranker)
    assert retriever._reranker.url == "https://example.services.ai.azure.com/providers/cohere/v2/rerank"
    assert audit["config"]["reranker_provider"] == "cohere"
    assert audit["passages"][0]["chunk_id"] == "doc_1001.txt::1"
    assert audit["passages"][0]["score"] == 0.91
    assert len(logged_calls) == 1
    assert logged_calls[0]["purpose"] == "rerank_cohere"
    assert "secret-sweden-key" not in json.dumps(logged_calls[0])

