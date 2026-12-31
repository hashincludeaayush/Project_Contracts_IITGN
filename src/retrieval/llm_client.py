"""Shared OpenAI-compatible client helpers with mandatory call logging (R8)."""
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from src.llm_log import logged_call

ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT / ".env")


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
