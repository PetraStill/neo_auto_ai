"""Agentic RAG: база знань подорожей на ChromaDB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import chromadb
from langchain_core.tools import tool
from pydantic import ValidationError

from .schemas import KnowledgeInput

BASE_DIR = Path(__file__).resolve().parent
CHROMA_DIR = BASE_DIR / "chroma_db"
COLLECTION_NAME = "travel_knowledge_v1"

KNOWLEDGE_DOCS = [
    {
        "id": "doc_001",
        "topic": "city_guide",
        "city": "Barcelona",
        "text": (
            "Барселона добре підходить для 3-денної поїздки: день 1 — Готичний квартал та Саграда Фамілія, "
            "день 2 — музей Пікассо і парк Гуель, день 3 — Монжуїк і пляж Barceloneta."
        ),
    },
    {
        "id": "doc_002",
        "topic": "city_guide",
        "city": "Lisbon",
        "text": (
            "Лісабон: день 1 — Алфама і замок Sao Jorge, день 2 — Белем і MAAT, день 3 — Time Out Market "
            "і оглядові майданчики Miradouro."
        ),
    },
    {
        "id": "doc_003",
        "topic": "entry_rules",
        "city": "EU",
        "text": (
            "Для коротких туристичних поїздок до країн Шенгену діє правило 90/180. "
            "Громадянам України зазвичай не потрібна віза для короткого перебування."
        ),
    },
    {
        "id": "doc_004",
        "topic": "entry_rules",
        "city": "EU",
        "text": (
            "Система ETIAS буде обов'язковою для частини країн, які подорожують без візи, "
            "тому перед поїздкою слід перевіряти актуальні умови в'їзду."
        ),
    },
    {
        "id": "doc_005",
        "topic": "transport",
        "city": "Barcelona",
        "text": (
            "У Барселоні вигідні проїзні T-casual і Hola Barcelona. Метро і автобуси покривають "
            "більшість туристичних районів."
        ),
    },
    {
        "id": "doc_006",
        "topic": "transport",
        "city": "Lisbon",
        "text": (
            "У Лісабоні зручно користуватись карткою Navegante та історичним трамваєм 28E. "
            "Для пагорбів часто зручні фунікулери."
        ),
    },
    {
        "id": "doc_007",
        "topic": "tax",
        "city": "Barcelona",
        "text": (
            "У Барселоні може стягуватись туристичний податок за ніч проживання; "
            "ставка залежить від категорії житла."
        ),
    },
    {
        "id": "doc_008",
        "topic": "insurance",
        "city": "EU",
        "text": (
            "Рекомендовано оформлювати туристичне страхування з покриттям медичних витрат "
            "та скасування подорожі."
        ),
    },
    {
        "id": "doc_009",
        "topic": "booking_policy",
        "city": "EU",
        "text": (
            "Перед бронюванням перевіряйте умови скасування: refundable або non-refundable, "
            "а також крайні терміни безкоштовної відміни."
        ),
    },
    {
        "id": "doc_010",
        "topic": "traveler_tips",
        "city": "EU",
        "text": (
            "Порада мандрівнику: зберігайте копії документів офлайн, використовуйте офіційний транспорт, "
            "та уникайте обміну валюти в туристичних точках з високою комісією."
        ),
    },
]


def _seed_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(COLLECTION_NAME)
    existing = set(collection.get(include=[])["ids"])
    missing_docs = [doc for doc in KNOWLEDGE_DOCS if doc["id"] not in existing]
    if missing_docs:
        collection.add(
            ids=[doc["id"] for doc in missing_docs],
            documents=[doc["text"] for doc in missing_docs],
            metadatas=[{"topic": doc["topic"], "city": doc["city"]} for doc in missing_docs],
        )
    return collection


def _handle_validation_error(error: ValidationError | Exception) -> str:
    """Уніфікований JSON для помилок валідації в ToolNode."""
    return json.dumps({"status": "error", "error": f"ValidationError: {error}"}, ensure_ascii=False)


@tool(args_schema=KnowledgeInput)
def search_knowledge(query: str, k: int = 3) -> str:
    """Пошук у базі знань Travel Planner (ChromaDB)."""
    try:
        params = KnowledgeInput(query=query, k=k)
        collection = _seed_collection()
        result = collection.query(query_texts=[params.query], n_results=params.k)
        docs = result.get("documents", [[]])[0]
        ids = result.get("ids", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0] if result.get("distances") else []
        rows: list[dict[str, Any]] = []
        for idx, doc in enumerate(docs):
            rows.append(
                {
                    "id": ids[idx] if idx < len(ids) else None,
                    "topic": metas[idx].get("topic") if idx < len(metas) and metas[idx] else None,
                    "city": metas[idx].get("city") if idx < len(metas) and metas[idx] else None,
                    "distance": distances[idx] if idx < len(distances) else None,
                    "snippet": doc,
                }
            )
        return json.dumps({"status": "ok", "data": {"query": params.query, "matches": rows}}, ensure_ascii=False)
    except ValidationError as error:
        return json.dumps({"status": "error", "error": f"ValidationError: {error}"}, ensure_ascii=False)
    except Exception as error:  # noqa: BLE001
        return json.dumps({"status": "error", "error": f"ToolError: {error}"}, ensure_ascii=False)


search_knowledge.handle_validation_error = _handle_validation_error

