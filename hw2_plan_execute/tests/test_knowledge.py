from __future__ import annotations

from hw2_plan_execute.knowledge import KNOWLEDGE_DOCUMENTS, search_knowledge, seed_knowledge_base


def test_seed_knowledge_base_count() -> None:
    collection = seed_knowledge_base()
    assert collection.count() >= len(KNOWLEDGE_DOCUMENTS)


def test_search_knowledge_returns_relevant_doc() -> None:
    result = search_knowledge.invoke({"query": "ETIAS авторизація для ЄС", "k": 3})
    assert "visa_eu_etias" in result
    assert "topic=visa" in result
