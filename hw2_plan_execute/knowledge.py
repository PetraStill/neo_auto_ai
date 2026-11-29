"""Agentic RAG: база знань на ChromaDB та інструмент search_knowledge."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import chromadb
from chromadb import Collection
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field, field_validator


BASE_DIR = Path(__file__).resolve().parent
CHROMA_PATH = BASE_DIR / "chroma_db"
COLLECTION_NAME = "travel_knowledge"
MAX_RAG_CANDIDATES = 8


KNOWLEDGE_DOCUMENTS: list[dict[str, Any]] = [
    {
        "id": "visa_eu_etias",
        "text": (
            "Громадяни України можуть короткостроково подорожувати до країн Шенгенської зони "
            "за безвізовим режимом до 90 днів протягом 180 днів. З 2027 року може діяти ETIAS-авторизація "
            "для частини подорожей, тому перед поїздкою перевіряйте актуальні вимоги на офіційних сайтах."
        ),
        "metadata": {"city": "europe", "topic": "visa"},
    },
    {
        "id": "paris_city_tax",
        "text": (
            "У Парижі туристичний збір зазвичай стягується окремо від ціни номера і залежить від категорії готелю. "
            "Орієнтовно це 1-10 EUR за ніч з людини. Під час планування бюджету варто закладати цей платіж окремою статтею."
        ),
        "metadata": {"city": "paris", "topic": "tax"},
    },
    {
        "id": "rome_city_tax",
        "text": (
            "У Римі міський податок на проживання залежить від типу розміщення. "
            "Найчастіше це 3-10 EUR за ніч з людини. Платіж часто сплачується готівкою під час check-in або check-out."
        ),
        "metadata": {"city": "rome", "topic": "tax"},
    },
    {
        "id": "barcelona_city_tax",
        "text": (
            "У Барселоні діє туристичний збір та іноді додатковий муніципальний платіж. "
            "Сумарно це може становити кілька EUR за ніч на особу, залежно від категорії готелю. "
            "Рекомендується перевіряти деталі в умовах тарифу перед бронюванням."
        ),
        "metadata": {"city": "barcelona", "topic": "tax"},
    },
    {
        "id": "louvre_vatican_schedule",
        "text": (
            "Лувр у Парижі зазвичай закритий по вівторках, а Ватиканські музеї в Римі мають обмеження за слотами. "
            "Для популярних музеїв краще бронювати квитки заздалегідь, щоб уникнути черг."
        ),
        "metadata": {"city": "paris_rome", "topic": "museum"},
    },
    {
        "id": "transport_passes",
        "text": (
            "Для економії у великих містах Європи варто користуватись проїзними на 24-72 години. "
            "У Парижі це можуть бути Navigo або carnet, у Римі - Roma Pass, у Барселоні - T-casual/T-usual."
        ),
        "metadata": {"city": "multi", "topic": "transport"},
    },
    {
        "id": "booking_cancellation_policy",
        "text": (
            "Під час бронювання готелю звертайте увагу на політику скасування. "
            "Тарифи типу Non-refundable дешевші, але не повертаються. "
            "Гнучкі тарифи дозволяють скасування до певної дати без штрафу."
        ),
        "metadata": {"city": "multi", "topic": "booking_policy"},
    },
    {
        "id": "travel_insurance",
        "text": (
            "Для подорожі до країн ЄС рекомендується медичне страхування з покриттям щонайменше 30 000 EUR. "
            "Поліс має включати невідкладну допомогу, госпіталізацію та репатріацію."
        ),
        "metadata": {"city": "europe", "topic": "insurance"},
    },
    {
        "id": "safety_tips",
        "text": (
            "У туристичних районах Парижа, Рима та Барселони варто пильнувати кишенькових крадіїв. "
            "Документи та великі суми краще зберігати у сейфі готелю, а в місті користуватися безконтактними оплатами."
        ),
        "metadata": {"city": "multi", "topic": "safety"},
    },
    {
        "id": "hotel_catalog_paris",
        "text": (
            "Приклади готелів у Парижі: Hotel Lumiere (140 EUR/ніч), Riverside Inn (170 EUR/ніч), "
            "Budget Metro Stay (95 EUR/ніч). Фінальна ціна залежить від сезону та умов скасування."
        ),
        "metadata": {"city": "paris", "topic": "hotel_catalog"},
    },
    {
        "id": "hotel_catalog_rome",
        "text": (
            "Приклади готелів у Римі: Forum Suites (160 EUR/ніч), Trastevere Home (125 EUR/ніч), "
            "Colosseum Corner (145 EUR/ніч). Перед оплатою перевіряйте включені податки та сніданок."
        ),
        "metadata": {"city": "rome", "topic": "hotel_catalog"},
    },
    {
        "id": "hotel_catalog_barcelona",
        "text": (
            "Приклади готелів у Барселоні: Gothic Plaza (150 EUR/ніч), Sagrada View Hotel (180 EUR/ніч), "
            "Sunset Ramblas Rooms (120 EUR/ніч). У високий сезон ціни можуть зростати на 20-40%."
        ),
        "metadata": {"city": "barcelona", "topic": "hotel_catalog"},
    },
]


def _embedding_function():
    """Повернути embedding function залежно від налаштувань ENV."""
    mode = os.getenv("EMBEDDINGS", "default").strip().lower()
    if mode != "openai":
        return None

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("EMBEDDINGS=openai вимагає OPENAI_API_KEY.")
    return OpenAIEmbeddingFunction(
        api_key=api_key,
        model_name="text-embedding-3-small",
    )


def get_collection() -> Collection:
    """Створити/отримати персистентну колекцію знань."""
    CHROMA_PATH.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_PATH))

    embedding_fn = _embedding_function()
    if embedding_fn is not None:
        collection = client.get_or_create_collection(
            COLLECTION_NAME,
            embedding_function=embedding_fn,
        )
    else:
        collection = client.get_or_create_collection(COLLECTION_NAME)
    return collection


def seed_knowledge_base(collection: Collection | None = None) -> Collection:
    """Ідемпотентно наповнити базу знань документами."""
    coll = collection or get_collection()
    ids = [doc["id"] for doc in KNOWLEDGE_DOCUMENTS]
    docs = [doc["text"] for doc in KNOWLEDGE_DOCUMENTS]
    metas = [doc["metadata"] for doc in KNOWLEDGE_DOCUMENTS]
    coll.upsert(ids=ids, documents=docs, metadatas=metas)
    return coll


def _tokenize(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Zа-яА-ЯіїєґІЇЄҐ0-9]+", text.lower()) if len(token) >= 3}


def _query_topic_boost(query_tokens: set[str], topic: str) -> float:
    # Використовуємо підрядковий збіг для покриття відмінюваних форм.
    q = " ".join(query_tokens)
    has_tax_query = any(w in q for w in ("подат", "збір", "tax", "tourist", "surcharge", "municipal"))
    if topic == "visa" and any(w in q for w in ("etias", "шенген", "безвіз", "євро", "visa", "віза")):
        return 0.35
    if topic == "tax" and has_tax_query:
        return 0.45  # Вищий пріоритет: explicitly requested tax document
    if topic == "hotel_catalog":
        if has_tax_query:
            # Якщо запит про податки — не підвищуємо готельні каталоги
            return 0.0
        if any(w in q for w in ("готел", "hotel", "catalog")):
            return 0.25
    if topic == "booking_policy" and any(w in q for w in ("скасув", "refund", "policy", "cancel")):
        return 0.20
    return 0.0


def _query_city_boost(query_tokens: set[str], city: str, topic: str) -> float:
    # Перевіряємо за стемом щоб покрити відмінювані форми: барселон*, рим*, париж*
    q = " ".join(query_tokens)
    city_lc = str(city).lower()
    if city_lc == "barcelona" and ("barcelona" in q or "барселон" in q):
        return 0.40 if topic == "tax" else 0.15
    if city_lc == "rome" and ("rome" in q or "рим" in q):
        return 0.35 if topic == "tax" else 0.10
    if city_lc == "paris" and ("paris" in q or "париж" in q):
        return 0.35 if topic == "tax" else 0.10
    return 0.0


class SearchKnowledgeInput(BaseModel):
    """Параметри пошуку у базі знань."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(description="Пошуковий запит для бази знань.")
    k: int = Field(default=3, description="Скільки документів повернути, 1..5.")

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("query має містити щонайменше 3 символи.")
        return value.strip()

    @field_validator("k")
    @classmethod
    def validate_k(cls, value: int) -> int:
        if value < 1 or value > 5:
            raise ValueError("k має бути в діапазоні 1..5.")
        return value


@tool(args_schema=SearchKnowledgeInput)
def search_knowledge(query: str, k: int = 3) -> str:
    """Пошук у базі знань (довідкові факти, правила, політики, каталог готелів).

    Використовуйте, коли потрібні:
    - візові правила, туристичні податки, політики скасування, безпека;
    - довідкова інформація про музеї, транспорт або готелі.

    Не використовуйте для:
    - математичних обчислень;
    - конвертації валют;
    - виконання дій (бронювання, надсилання, зміни в системах).
    """
    coll = seed_knowledge_base()
    # Отримуємо повний пул для re-ranking: при малій базі беремо ВСІ документи,
    # щоб гібридний scoring мав повний вибір незалежно від крос-мовної семантики.
    n_total = coll.count()
    n_candidates = max(k, n_total)  # завжди повний пул
    result = coll.query(query_texts=[query], n_results=n_candidates)
    docs = result.get("documents", [[]])[0]
    ids = result.get("ids", [[]])[0]
    distances = result.get("distances", [[]])[0]
    metas = result.get("metadatas", [[]])[0]

    query_tokens = _tokenize(query)
    scored: list[tuple[float, str, str, Any, Any]] = []
    for idx, doc in enumerate(docs):
        item_id = ids[idx] if idx < len(ids) else f"doc_{idx + 1}"
        distance = distances[idx] if idx < len(distances) else None
        meta = metas[idx] if idx < len(metas) else {}
        topic = str(meta.get("topic", "n/a"))
        city = str(meta.get("city", "n/a"))
        base_score = 1.0 / (1.0 + float(distance)) if isinstance(distance, (int, float)) else 0.0
        doc_tokens = _tokenize(doc)
        lexical_overlap = len(query_tokens & doc_tokens) / max(1, len(query_tokens))
        score = (
            base_score
            + lexical_overlap
            + _query_topic_boost(query_tokens, topic)
            + _query_city_boost(query_tokens, city, topic)
        )
        scored.append((score, item_id, doc, distance, meta))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_items = scored[:k]

    lines: list[str] = []
    for score, item_id, doc, distance, meta in top_items:
        city = meta.get("city", "n/a")
        topic = meta.get("topic", "n/a")
        distance_text = f"{distance:.4f}" if isinstance(distance, (int, float)) else "n/a"
        lines.append(
            f"[{item_id}] city={city}, topic={topic}, distance={distance_text}, score={score:.4f}\n{doc}"
        )
    return "\n\n---\n\n".join(lines)
