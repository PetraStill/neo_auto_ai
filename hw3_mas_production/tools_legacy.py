"""Перевикористані компоненти з ДЗ1/ДЗ2: tools, safety, RAG."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import chromadb
from chromadb import Collection
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


SUPPORTED_CITIES = {"kyiv", "lviv", "odesa", "paris", "rome", "barcelona", "lisbon"}
SUPPORTED_CURRENCIES = {"UAH", "EUR", "USD", "GBP"}

WEATHER_DATA = {
    "kyiv": {"avg_temp_c": 11, "condition": "мінлива хмарність"},
    "lviv": {"avg_temp_c": 9, "condition": "дощ"},
    "odesa": {"avg_temp_c": 14, "condition": "сонячно"},
    "paris": {"avg_temp_c": 13, "condition": "хмарно"},
    "rome": {"avg_temp_c": 18, "condition": "ясно"},
    "barcelona": {"avg_temp_c": 20, "condition": "сонячно"},
    "lisbon": {"avg_temp_c": 19, "condition": "вітряно"},
}

ATTRACTIONS_DATA = {
    "kyiv": {"history": ["Софійський собор", "Києво-Печерська лавра"], "food": ["Бессарабський ринок"]},
    "lviv": {"history": ["Площа Ринок", "Високий Замок"], "food": ["Львівські кав'ярні"]},
    "odesa": {"history": ["Потьомкінські сходи", "Оперний театр"], "food": ["Привоз"]},
    "paris": {"history": ["Нотр-Дам", "Версаль"], "food": ["Le Marais", "Bastille market"]},
    "rome": {"history": ["Колізей", "Пантеон"], "food": ["Trastevere", "Campo de' Fiori"]},
    "barcelona": {"history": ["Sagrada Familia", "Gothic Quarter"], "food": ["La Boqueria", "El Born"]},
    "lisbon": {"history": ["Belem Tower", "Alfama"], "food": ["Time Out Market", "LX Factory"]},
}

EUR_PER_DAY_BY_COMFORT = {"budget": 65, "standard": 120, "luxury": 260}
FX_RATES_TO_EUR = {"EUR": 1.0, "USD": 0.92, "GBP": 1.16, "UAH": 0.022}

BASE_DIR = Path(__file__).resolve().parent
CHROMA_PATH = BASE_DIR / "chroma_db"
COLLECTION_NAME = "travel_knowledge_hw3"

KNOWLEDGE_DOCUMENTS: list[dict[str, Any]] = [
    {
        "id": "visa_etias",
        "text": "Для подорожей у Шенген діє правило 90/180; ETIAS перевіряйте перед поїздкою.",
        "metadata": {"city": "europe", "topic": "visa"},
    },
    {
        "id": "paris_tax",
        "text": "У Парижі туристичний збір залежить від категорії готелю і сплачується окремо.",
        "metadata": {"city": "paris", "topic": "tax"},
    },
    {
        "id": "rome_tax",
        "text": "У Римі міський податок на проживання зазвичай сплачується під час check-in або check-out.",
        "metadata": {"city": "rome", "topic": "tax"},
    },
    {
        "id": "lisbon_refund",
        "text": "Для бронювань у Лісабоні перевіряйте політику refund/non-refundable перед оплатою.",
        "metadata": {"city": "lisbon", "topic": "booking_policy"},
    },
    {
        "id": "barcelona_rules",
        "text": "У Барселоні збір може включати туристичний і муніципальний компоненти.",
        "metadata": {"city": "barcelona", "topic": "tax"},
    },
]


def _normalize_city(city: str) -> str:
    normalized = city.strip().lower()
    if normalized not in SUPPORTED_CITIES:
        raise ValueError(f"Невідоме місто '{city}'.")
    return normalized


@dataclass
class LoopDetector:
    """Виявляє повтор однакових tool-викликів."""

    max_repeats: int = 3
    _recent: deque[str] = field(default_factory=deque, init=False)

    def reset(self) -> None:
        self._recent.clear()

    def _hash_call(self, tool_name: str, args: dict[str, Any]) -> str:
        payload = f"{tool_name}:{json.dumps(args, ensure_ascii=False, sort_keys=True)}"
        return hashlib.md5(payload.encode("utf-8")).hexdigest()

    def check(self, tool_name: str, args: dict[str, Any]) -> bool:
        signature = self._hash_call(tool_name, args)
        self._recent.append(signature)
        if len(self._recent) > self.max_repeats:
            self._recent.popleft()
        return len(self._recent) == self.max_repeats and len(set(self._recent)) == 1


@dataclass
class StopController:
    """Контролює max_steps, timeout і loop detection."""

    max_steps: int = 10
    timeout_seconds: float = 90.0
    max_repeats: int = 3
    loop_detector: LoopDetector = field(init=False)
    _start: float = field(init=False)

    def __post_init__(self) -> None:
        self.loop_detector = LoopDetector(max_repeats=self.max_repeats)
        self.reset()

    def reset(self) -> None:
        self._start = time.monotonic()
        self.loop_detector.reset()

    def should_stop(self, step_count: int, tool_calls: list[dict[str, Any]] | None = None) -> tuple[bool, str | None]:
        if step_count >= self.max_steps:
            return True, f"Досягнуто ліміт кроків ({self.max_steps})."
        if time.monotonic() - self._start >= self.timeout_seconds:
            return True, f"Таймаут виконання ({self.timeout_seconds} сек)."
        for call in tool_calls or []:
            if self.loop_detector.check(call.get("name", ""), call.get("args", {}) or {}):
                return True, "Виявлено зациклення tool-викликів."
        return False, None


class WeatherInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Назва міста.")
    days: int = Field(default=1, ge=1, le=7, description="Кількість днів.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        _normalize_city(value)
        return value.strip()


class AttractionsInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Назва міста.")
    category: Literal["history", "food"] = Field(description="Категорія.")
    limit: int = Field(default=3, ge=1, le=10, description="Скільки позицій повернути.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        _normalize_city(value)
        return value.strip()


class CurrencyInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    amount: float = Field(description="Сума для конвертації.")
    from_currency: str = Field(description="Валюта-джерело.")
    to_currency: str = Field(description="Валюта-ціль.")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("amount має бути додатним скінченним числом.")
        return value

    @field_validator("from_currency", "to_currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        code = value.strip().upper()
        if code not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Валюта '{code}' не підтримується.")
        return code

    @model_validator(mode="after")
    def validate_pair(self) -> "CurrencyInput":
        if self.from_currency == self.to_currency:
            raise ValueError("from_currency і to_currency не можуть бути однаковими.")
        return self


class BudgetInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Назва міста.")
    days: int = Field(ge=1, le=30, description="Тривалість у днях.")
    travelers: int = Field(ge=1, le=10, description="Кількість мандрівників.")
    comfort: Literal["budget", "standard", "luxury"] = Field(description="Рівень комфорту.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        _normalize_city(value)
        return value.strip()


class SearchKnowledgeInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(description="Пошуковий запит.")
    k: int = Field(default=3, ge=1, le=5, description="Кількість документів.")

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Запит має містити щонайменше 3 символи.")
        return value.strip()


@tool(args_schema=WeatherInput)
def get_weather(city: str, days: int = 1) -> str:
    """Повернути короткий прогноз погоди для міста."""
    city_key = _normalize_city(city)
    weather = WEATHER_DATA[city_key]
    return f"{city_key.title()}: {weather['avg_temp_c']}°C, {weather['condition']}. Прогноз на {days} дн."


@tool(args_schema=AttractionsInput)
def search_attractions(city: str, category: str, limit: int = 3) -> str:
    """Повернути перелік атракцій за категорією."""
    city_key = _normalize_city(city)
    results = ATTRACTIONS_DATA[city_key][category][:limit]
    return f"Рекомендації для {city_key.title()} ({category}): {', '.join(results)}."


@tool(args_schema=CurrencyInput)
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Конвертувати суму між підтримуваними валютами."""
    from_code = from_currency.upper()
    to_code = to_currency.upper()
    amount_in_eur = amount * FX_RATES_TO_EUR[from_code]
    converted = amount_in_eur / FX_RATES_TO_EUR[to_code]
    return f"{amount:.2f} {from_code} = {converted:.2f} {to_code}"


@tool(args_schema=BudgetInput)
def estimate_trip_budget(city: str, days: int, travelers: int, comfort: str) -> str:
    """Оцінити базовий бюджет поїздки в EUR."""
    city_key = _normalize_city(city)
    total = EUR_PER_DAY_BY_COMFORT[comfort] * days * travelers
    return f"Орієнтовний бюджет для {city_key.title()}: {total:.2f} EUR."


def _embedding_function() -> OpenAIEmbeddingFunction | None:
    mode = os.environ.get("EMBEDDINGS", "default").strip().lower()
    if mode != "openai":
        return None
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    return OpenAIEmbeddingFunction(api_key=api_key, model_name="text-embedding-3-small")


def get_collection() -> Collection:
    """Створити/отримати колекцію ChromaDB."""
    CHROMA_PATH.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    embedding_fn = _embedding_function()
    if embedding_fn:
        return client.get_or_create_collection(COLLECTION_NAME, embedding_function=embedding_fn)
    return client.get_or_create_collection(COLLECTION_NAME)


def seed_knowledge_base(collection: Collection | None = None) -> Collection:
    """Ідемпотентно наповнити базу знань документами."""
    coll = collection or get_collection()
    coll.upsert(
        ids=[doc["id"] for doc in KNOWLEDGE_DOCUMENTS],
        documents=[doc["text"] for doc in KNOWLEDGE_DOCUMENTS],
        metadatas=[doc["metadata"] for doc in KNOWLEDGE_DOCUMENTS],
    )
    return coll


def _tokenize(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Zа-яА-ЯіїєґІЇЄҐ0-9]+", text.lower()) if len(token) >= 3}


@tool(args_schema=SearchKnowledgeInput)
def search_knowledge(query: str, k: int = 3) -> str:
    """Пошук у локальній базі знань ChromaDB з простим rerank."""
    coll = seed_knowledge_base()
    result = coll.query(query_texts=[query], n_results=max(k, coll.count()))
    docs = result.get("documents", [[]])[0]
    ids = result.get("ids", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    query_tokens = _tokenize(query)
    scored: list[tuple[float, str]] = []
    lines_by_id: dict[str, str] = {}
    for idx, doc in enumerate(docs):
        item_id = ids[idx] if idx < len(ids) else f"doc_{idx + 1}"
        distance = distances[idx] if idx < len(distances) else 0.0
        overlap = len(query_tokens & _tokenize(doc)) / max(1, len(query_tokens))
        score = (1.0 / (1.0 + float(distance))) + overlap
        meta = metas[idx] if idx < len(metas) else {}
        lines_by_id[item_id] = f"[{item_id}] city={meta.get('city','n/a')}, topic={meta.get('topic','n/a')}\n{doc}"
        scored.append((score, item_id))
    scored.sort(key=lambda x: x[0], reverse=True)
    top_ids = [item_id for _, item_id in scored[:k]]
    return "\n\n---\n\n".join(lines_by_id[item_id] for item_id in top_ids)


def safe_invoke(tool_obj: BaseTool, args: dict[str, Any]) -> str:
    """Безпечний виклик tool з нормалізацією помилок."""
    try:
        return str(tool_obj.invoke(args))
    except ValidationError as error:
        return f"ValidationError: {error}"
    except Exception as error:  # noqa: BLE001
        return f"ToolError: {error}"


TOOLS = [get_weather, search_attractions, convert_currency, estimate_trip_budget]
ALL_TOOLS = [*TOOLS, search_knowledge]
ALL_TOOLS_BY_NAME = {tool_obj.name: tool_obj for tool_obj in ALL_TOOLS}

