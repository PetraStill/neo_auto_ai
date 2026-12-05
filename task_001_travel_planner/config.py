"""Конфігурація LLM, ембедінгів і захисних лімітів."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

MAX_STEPS = 10
TIMEOUT_SEC = 120


def load_settings() -> None:
    """Завантажити змінні середовища з локального .env."""
    module_dir = Path(__file__).resolve().parent
    load_dotenv(module_dir / ".env")
    # Якщо локальний .env порожній або без ключа, підхоплюємо ключі зі спорідненого проєкту.
    if not os.getenv("OPENAI_API_KEY", "").strip() and not os.getenv("GOOGLE_API_KEY", "").strip():
        load_dotenv(module_dir.parent / "hw2_plan_execute" / ".env", override=True)
    load_dotenv(override=False)


def get_provider_and_model() -> tuple[str, str]:
    """Повернути провайдера і модель для LLM."""
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider not in {"openai", "gemini"}:
        raise ValueError("LLM_PROVIDER має бути 'openai' або 'gemini'.")

    default_model = "gpt-5.2" if provider == "openai" else "gemini-3.8-flash"
    model = os.getenv("LLM_MODEL", default_model).strip()
    if not model:
        raise ValueError("LLM_MODEL не може бути порожнім.")
    return provider, model


def build_llm(timeout_s: int = 45, max_retries: int = 1) -> Any:
    """Побудувати клієнт LLM з .env."""
    load_settings()
    provider, model = get_provider_and_model()
    if provider == "openai":
        return ChatOpenAI(
            model=model,
            api_key=os.getenv("OPENAI_API_KEY"),
            timeout=timeout_s,
            max_retries=max_retries,
            temperature=0,
        )
    return ChatGoogleGenerativeAI(model=model, timeout=timeout_s, max_retries=max_retries)


def build_embeddings():
    """Побудувати embedding-модель для ChromaDB."""
    load_settings()
    mode = os.getenv("EMBEDDINGS", "default").strip().lower()
    if mode == "openai":
        return OpenAIEmbeddings(model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY"))
    return OpenAIEmbeddings(model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY"))

