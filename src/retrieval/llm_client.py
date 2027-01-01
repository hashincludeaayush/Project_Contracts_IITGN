"""Shared OpenAI-compatible & Azure Foundry client helpers with mandatory call logging (R8)."""
import os
import time
from pathlib import Path
from typing import List

import httpx
from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from src.llm_log import logged_call

ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT / ".env")

DEFAULT_COHERE_RERANK_MODEL = "Cohere-rerank-v4.0-pro"


def get_api_config() -> tuple[str, str]:
    """Return (api_key, base_url) from environment variables."""
    if os.getenv("AZURE_FOUNDRY_API_KEY") and os.getenv("AZURE_FOUNDRY_BASE_URL"):
        return (
            os.environ["AZURE_FOUNDRY_API_KEY"],
            os.environ["AZURE_FOUNDRY_BASE_URL"],
        )
    if os.getenv("OPENAI_API_KEY"):
        return (
            os.environ["OPENAI_API_KEY"],
            os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        )
    raise RuntimeError(
        "No API key found. Set AZURE_FOUNDRY_API_KEY + AZURE_FOUNDRY_BASE_URL (or OPENAI_API_KEY) in .env."
    )


def get_cohere_rerank_config() -> tuple[str, str]:
    """Return (api_key, rerank_endpoint_url) for Azure AI Foundry Sweden Cohere Rerank."""
    api_key = os.getenv("AZURE_FOUNDRY_SWEDEN_API_KEY") or os.getenv("COHERE_API_KEY")
    base_url = os.getenv("AZURE_FOUNDRY_SWEDEN_BASE_URL") or os.getenv("COHERE_BASE_URL")
    if not api_key or not base_url:
        raise RuntimeError(
            "Cohere reranker config missing. Set AZURE_FOUNDRY_SWEDEN_API_KEY and "
            "AZURE_FOUNDRY_SWEDEN_BASE_URL in .env."
        )
    url = base_url.rstrip("/")
    if not url.endswith("/rerank"):
        url = f"{url}/providers/cohere/v2/rerank"
    return api_key, url


class AzureCohereReranker:
    """Azure AI Foundry Cohere Rerank v4 Pro adapter with R8 call logging and 429 retry."""

    def __init__(
        self,
        model: str | None = None,
        max_retries: int = 12,
        timeout: float = 30.0,
    ):
        self.api_key, self.url = get_cohere_rerank_config()
        self.model = model or os.getenv("COHERE_RERANK_MODEL", DEFAULT_COHERE_RERANK_MODEL)
        self.max_retries = max_retries
        self.timeout = timeout
        self._client = httpx.Client(timeout=timeout)

    def _post_rerank(
        self,
        *,
        model: str,
        query: str,
        documents: list[str],
        top_n: int,
    ) -> dict:
        payload = {"model": model, "query": query, "documents": documents, "top_n": top_n}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "api-key": self.api_key,
            "Content-Type": "application/json",
        }
        for attempt in range(self.max_retries + 1):
            resp = self._client.post(self.url, headers=headers, json=payload)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                ra_ms = resp.headers.get("retry-after-ms")
                ra_s = resp.headers.get("retry-after")
                if ra_ms and ra_ms.replace(".", "", 1).isdigit():
                    wait_s = max(float(ra_ms) / 1000.0, 0.5)
                elif ra_s and ra_s.replace(".", "", 1).isdigit():
                    wait_s = float(ra_s)
                else:
                    wait_s = min(2.0 * (2**attempt), 60.0)
                time.sleep(wait_s)
                continue
            resp.raise_for_status()
            return resp.json()
        resp.raise_for_status()
        return {}

    def predict(self, pairs: list[tuple[str, str]], batch_size: int = 25) -> list[float]:
        """Score (query, passage) pairs matching sentence_transformers.CrossEncoder.predict()."""
        if not pairs:
            return []
        del batch_size  # Cohere v2 rerank scores all candidate documents in one request per query.
        scores = [0.0] * len(pairs)
        grouped: dict[str, list[tuple[int, str]]] = {}
        for idx, (query, doc) in enumerate(pairs):
            grouped.setdefault(query, []).append((idx, doc))

        for query, items in grouped.items():
            docs = [doc for _, doc in items]
            data = logged_call(
                "rerank_cohere",
                self._post_rerank,
                model=self.model,
                query=query,
                documents=docs,
                top_n=len(docs),
            )
            by_pos = {
                int(item["index"]): float(item["relevance_score"])
                for item in data.get("results", [])
            }
            for pos, (orig_idx, _) in enumerate(items):
                scores[orig_idx] = by_pos.get(pos, 0.0)
        return scores


def default_embed_model() -> str:
    return os.getenv("EMBED_MODEL", "text-embedding-3-large")


def default_chat_model() -> str:
    return os.getenv("CHAT_MODEL", "gpt-4.1-mini")


class LoggedEmbeddings(Embeddings):
    """Embeddings wrapper that records every embed call through src/llm_log.py."""

    def __init__(self, model: str | None = None, dimensions: int | None = 768):
        api_key, base_url = get_api_config()
        self.model = model or default_embed_model()
        kwargs = {
            "model": self.model,
            "base_url": base_url,
            "api_key": api_key,
            "max_retries": 10,
        }
        if dimensions and dimensions > 0:
            kwargs["dimensions"] = dimensions
        self._inner = OpenAIEmbeddings(**kwargs)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        return logged_call(
            "embed_documents",
            self._inner.embed_documents,
            model=self.model,
            texts=texts,
        )

    def embed_query(self, text: str) -> List[float]:
        return logged_call(
            "embed_query",
            self._inner.embed_query,
            model=self.model,
            text=text,
        )


def build_chat_llm(model: str | None = None, max_tokens: int = 800, temperature: float = 0.0) -> ChatOpenAI:
    """Create a deterministic ChatOpenAI client configured from .env."""
    api_key, base_url = get_api_config()
    chosen_model = model or default_chat_model()
    return ChatOpenAI(
        model=chosen_model,
        base_url=base_url,
        api_key=api_key,
        max_tokens=max_tokens,
        temperature=temperature,
    )


def logged_chat(purpose: str, chat_llm: ChatOpenAI, messages: list[dict]) -> str:
    """Invoke ChatOpenAI through logged_call and return the response text."""
    model_id = getattr(chat_llm, "model_name", None) or getattr(chat_llm, "model", "")
    response = logged_call(
        purpose,
        chat_llm.invoke,
        model=model_id,
        input=messages,
    )
    return response.content if hasattr(response, "content") else str(response)
