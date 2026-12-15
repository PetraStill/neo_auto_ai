# Хід роботи

Приклади використовують сценарій служби підтримки клієнтів (Customer Support MAS). Три ролі — координатор `triage`, спеціаліст з оплати `billing` і технічний спеціаліст `tech`. Спочатку визначте межі ролей і переходи, після чого окремо перевірте сервер, оркестрацію, підключення, спостережуваність та захист. У власному варіанті замініть ролі, дані й правила переходів відповідно до предметної області. Команди, залежності й змінні зібрано в [README](README.md).

## Крок 1. Спроєктуйте архітектуру MAS

Координатор класифікує звернення як фінансове, технічне або загальне. Маршрут до спеціаліста проходить через координатора. Спеціаліст може завершити запит або в розширеній архітектурі повернути його для повторної класифікації. Прямі переходи між спеціалістами не передбачені. Для варіанта з повторними переходами потрібен ліміт.

| Роль | Відповідальність | Інструменти MCP |
| --- | --- | --- |
| `triage` | Визначення категорії, загальні відповіді, керування переходами | У прикладі відсутні |
| `billing` | Оплати, рахунки, статус транзакцій і сценарій повернення | `check_order_status`, `check_payment`, `process_refund` після погодження |
| `tech` | Діагностика, стан замовлення, пошук довідки | `check_order_status`, `search_faq` |

`support://info` — ресурс із загальним контекстом. Перевірка введення передує маршрутизації, перевірка інструмента передує виклику, а вихід перевіряється до показу. Результат кроку — погоджені ролі, схема переходів і дозволи, з якими можна звіряти решту вправи.

Проєктна специфікація [architecture.txt](code/architecture.txt) є текстом.

```text
Customer Support MAS

Координатор triage класифікує billing / technical / general.
Міжрольові переходи: triage → billing, triage → tech. У розширенні
спеціаліст може повернути справу triage для повторної класифікації.
У базовому графі спеціаліст формує відповідь і завершує запуск.

Дозволи MCP:
triage  → без інструментів у базовій конфігурації.
billing → check_order_status, check_payment, process_refund.
tech    → check_order_status, search_faq.

Інструменти приймають обмежені параметри. Ресурс support://info надає
довідковий контекст. Для process_refund у графі потрібне схвалення людини.
Сервер моделює операцію на фікстурах. Серверна авторизація і платіжний
ефект залишаються окремими завданнями інтеграції.

Захисні межі: перевірка вводу перед оркестрацією, контроль дозволів,
аргументів і частоти перед викликом, перевірка відповіді перед видачею.
```

## Крок 2. Створіть MCP-сервер

`FastMCP` з Python SDK (Software Development Kit, набір засобів розробки) MCP 1.26.0 формує схеми інструментів з анотацій типів і рядків документації. Імпорт `mcp.server.fastmcp` належить до гілки 1.x. Сервер запускається як локальний підпроцес через `stdio` (стандартні потоки введення й виведення). У стандартний вихід сервера передаються повідомлення протоколу. Не додавайте туди звичайний `print` у серверних функціях. [MCP Python SDK v1](https://py.sdk.modelcontextprotocol.io/v1/), [посібник міграції MCP](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md).

Замовлення, платежі й база поширених запитань (Frequently Asked Questions, **FAQ**) — фікстури. Допоміжні функції повертають структури Python, зокрема `{"error": ...}` для помилок виконання. Чотири декоровані інструменти повертають рядки JSON, а ресурс — довідковий текст.

**Помилки виконання.** Специфікація MCP розрізняє протокольні помилки та помилки виконання інструмента (невідомий ідентифікатор, некоректний аргумент, порушене бізнес-правило). Останні передають у результаті з `isError=true`, щоб клієнт і модель розпізнали збій та могли виправити виклик. Якщо інструмент поверне звичайний рядок `{"error": ...}`, протокол позначить його як успішний (`isError=False`), і клієнт сприйме помилку як нормальну відповідь. Тому обгортка `tool_result` перетворює `{"error": ...}` на `ToolError` — `FastMCP` сам формує з нього результат `isError=True`. Допоміжні функції залишаються простими, їх зручно тестувати без MCP. [MCP Tools: Error Handling](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).

Для запису замовлення вказано перелік полів, які дозволено повертати, тому `customer_email` не входить до відповіді. Порожній запит довідки повертає `no_results`. `process_refund` приймає причину й замовлення, перевіряє `delivered` і повертає імітований розрахунок зі статусом `simulated`. Погодження в графі відпрацьовується на кроці HITL. Прямий запуск сервера демонструє інтерфейс і вигадані дані. Реальній операції потрібні рішення від довіреного погоджувача та серверна авторизація.

**Спрощення: правило 14 днів.** Довідка `refund` згадує строк 14 днів після доставки, але сервер не зберігає дату доставки й не перевіряє строк. `process_refund` вимагає лише статус `delivered` і коректну причину. У реальній системі цю перевірку виконує сервер на основі справжніх дат. Грошові суми тут навчальні. Для розрахунків із реальними грошима використовуйте десятковий тип або найменші одиниці валюти.

Самодостатній сервер — [mcp_server.py](code/mcp_server.py).

```python
"""Локальний MCP-сервер підтримки з вигаданими даними."""

import json
import re
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP(
    "customer_support",
    instructions="Демонстраційні замовлення, платежі, розрахунок повернень і FAQ.",
)

ORDERS = {
    "ORD-001": {
        "status": "delivered", "total": 1250.00, "currency": "UAH",
        "date": "2026-03-15", "items": ("Laptop Stand", "USB-C Hub"),
        "customer_email": "alice@example.com",
    },
    "ORD-002": {
        "status": "shipped", "total": 890.50, "currency": "UAH",
        "date": "2026-03-20", "items": ("Wireless Mouse",),
        "tracking": "UA1234567890",
    },
    "ORD-003": {
        "status": "processing", "total": 2100.00, "currency": "UAH",
        "date": "2026-03-22", "items": ('Monitor 27"', "HDMI Cable"),
    },
}
PAYMENTS = {
    "PAY-001": {"status": "completed", "amount": 1250.00, "method": "Visa *4242"},
    "PAY-002": {"status": "pending", "amount": 890.50, "method": "Mastercard *5555"},
}
# Спрощення: 14-денне правило повернення лише описане в довідці.
# Сервер не порівнює його з датою доставки, тому process_refund його не перевіряє.
FAQ = {
    "delivery": "Доставка по Україні займає 3–5 робочих днів.",
    "refund": "За умовами прикладу заявку на повернення можна подати протягом 14 днів після доставки.",
    "payment": "Доступні Visa, Mastercard, Apple Pay і банківський переказ.",
    "tracking": "Для відстеження використовуйте номер накладної.",
    "warranty": "За умовами прикладу гарантія на електроніку становить 12 місяців.",
    "contact": "Підтримка працює з понеділка по п’ятницю, 09:00–18:00. Email: support@example.com.",
}


def tool_result(payload: Any) -> str:
    """Серіалізувати успіх; помилку виконання передати клієнту з isError=True."""
    if isinstance(payload, dict) and "error" in payload:
        raise ToolError(json.dumps(payload, ensure_ascii=False))
    return json.dumps(payload, ensure_ascii=False)


def get_order_status_payload(order_id: str) -> dict[str, Any]:
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": "Замовлення не знайдено."}
    public_fields = ("status", "total", "currency", "date", "items", "tracking")
    return {"order_id": order_id, **{key: order[key] for key in public_fields if key in order}}


def get_payment_payload(payment_id: str) -> dict[str, Any]:
    payment = PAYMENTS.get(payment_id)
    if payment is None:
        return {"error": "Платіж не знайдено."}
    return {
        "payment_id": payment_id, "status": payment["status"],
        "amount": payment["amount"], "method": payment["method"],
    }


def process_refund_payload(order_id: str, reason: str) -> dict[str, Any]:
    """Розрахувати демонстраційне повернення без зміни зовнішнього стану.

    Перевіряє статус замовлення й причину; 14-денний строк не перевіряється.
    """
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": "Замовлення не знайдено."}
    if order["status"] != "delivered":
        return {"error": "Потрібне доставлене замовлення.", "order_status": order["status"]}
    if not 5 <= len(reason.strip()) <= 300:
        return {"error": "Причина має містити від 5 до 300 символів."}
    return {
        "refund_id": f"REF-{order_id}", "order_id": order_id,
        "amount": order["total"], "currency": order["currency"],
        "status": "simulated", "estimated_days": 3,
    }


def search_faq_payload(query: str) -> list[dict[str, str]]:
    query = query.strip().casefold()
    terms = [word for word in re.findall(r"\w+", query) if len(word) > 3]
    results = [
        {"topic": key, "answer": value}
        for key, value in FAQ.items()
        if query and (query in key or any(word in value.casefold() for word in terms))
    ]
    return results or [{"topic": "no_results", "answer": "Відповідного запису не знайдено."}]


@mcp.tool()
def check_order_status(order_id: str) -> str:
    """Отримати статус демонстраційного замовлення за ідентифікатором ORD-XXX."""
    return tool_result(get_order_status_payload(order_id))


@mcp.tool()
def check_payment(payment_id: str) -> str:
    """Отримати статус демонстраційного платежу за ідентифікатором PAY-XXX."""
    return tool_result(get_payment_payload(payment_id))


@mcp.tool()
def process_refund(order_id: str, reason: str) -> str:
    """Змоделювати повернення для доставленого замовлення."""
    return tool_result(process_refund_payload(order_id, reason))


@mcp.tool()
def search_faq(query: str) -> str:
    """Знайти запис довідки за коротким запитом."""
    return tool_result(search_faq_payload(query))


@mcp.resource("support://info")
def support_info() -> str:
    """Надати загальний опис навчального набору даних."""
    return f"Служба підтримки. Замовлень у наборі: {len(ORDERS)}. Тем FAQ: {len(FAQ)}."


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

## Крок 3. Перевірте логіку й транспорт MCP

Спочатку виконайте модульні тести з `pytest`. Вони перевіряють наявні й відсутні ідентифікатори, мінімізацію полів, статуси платежів, успішний розрахунок повернення, неправильний статус, коротку причину, пошук довідки та перетворення помилки на `ToolError`. Тести запускають функції напряму, тому окрема інтеграційна перевірка встановлює MCP-з’єднання, читає ресурс, робить реальний локальний виклик інструмента й перевіряє, що виклик із невідомим ідентифікатором повертає `isError=True`.

Самодостатній набір модульних тестів — [test_mcp_server.py](code/test_mcp_server.py). Він імпортує сервер цього пакета.

```python
"""Модульні тести навчальних даних і правил MCP-сервера."""

import json

from mcp.server.fastmcp.exceptions import ToolError
import pytest

from mcp_server import (
    get_order_status_payload,
    get_payment_payload,
    process_refund_payload,
    search_faq_payload,
    tool_result,
)


def test_check_order_existing():
    data = get_order_status_payload("ORD-001")
    assert data["status"] == "delivered"
    assert data["total"] == 1250.00


def test_check_order_hides_pii():
    assert "customer_email" not in get_order_status_payload("ORD-001")


def test_check_order_not_found():
    assert "error" in get_order_status_payload("INVALID")


def test_check_payment_existing():
    data = get_payment_payload("PAY-001")
    assert data["status"] == "completed"
    assert data["amount"] == 1250.00


def test_check_payment_not_found():
    assert "error" in get_payment_payload("PAY-999")


def test_refund_success():
    data = process_refund_payload("ORD-001", "Дефект товару")
    assert data["status"] == "simulated"
    assert data["amount"] == 1250.00


def test_refund_wrong_status():
    data = process_refund_payload("ORD-003", "Передумав")
    assert "error" in data
    assert data["order_status"] == "processing"


def test_refund_short_reason():
    assert "error" in process_refund_payload("ORD-001", "bad")


def test_search_faq_found():
    data = search_faq_payload("delivery")
    assert any("доставка" in item["answer"].lower() for item in data)


def test_search_faq_not_found():
    for query in ("xyznonexistent", "", "  "):
        assert search_faq_payload(query)[0]["topic"] == "no_results"


def test_tool_result_serializes_success():
    data = json.loads(tool_result(get_order_status_payload("ORD-001")))
    assert data["status"] == "delivered"


def test_tool_result_raises_tool_error_for_execution_errors():
    with pytest.raises(ToolError, match="Замовлення не знайдено"):
        tool_result(get_order_status_payload("INVALID"))
```

Самодостатня перевірка транспорту — [check_mcp_stdio.py](code/check_mcp_stdio.py). Альтернативно відкрийте локальний MCP Inspector, перегляньте **Tools** і **Resources**, викличте `check_order_status` для `ORD-002` і відкрийте `support://info`. [MCP Inspector](https://github.com/modelcontextprotocol/inspector).

```python
"""Інтеграційна перевірка MCP через stdio без звернення до моделі."""

import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


async def check() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
    )
    async with asyncio.timeout(15):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "check_order_status", "check_payment", "process_refund", "search_faq",
                }
                resources = await session.list_resources()
                assert {str(resource.uri) for resource in resources.resources} == {"support://info"}
                resource = await session.read_resource(resources.resources[0].uri)
                assert resource.contents
                result = await session.call_tool("check_order_status", {"order_id": "ORD-002"})
                assert not result.isError and isinstance(result.content[0], TextContent)
                payload = json.loads(result.content[0].text)
                assert payload["status"] == "shipped" and "customer_email" not in payload
                failed = await session.call_tool("check_order_status", {"order_id": "INVALID"})
                assert failed.isError and "Замовлення не знайдено" in failed.content[0].text


if __name__ == "__main__":
    asyncio.run(check())
    print("Перевірено MCP tools, resources і виклик через stdio.")
```

## Крок 4. Реалізуйте координатора в LangGraph

Опишіть стан графа як історію повідомлень, категорію звернення та прапорець `response_generated`. Редуктор `add_messages` об’єднує повернений вузлом список повідомлень з наявною історією: повідомлення з новим `id` **додаються** в кінець, а повідомлення з тим самим `id` **замінюють** наявні. Вузли цього прикладу повертають нові повідомлення без `id`, тому `add_messages` присвоює їм ідентифікатори й дописує їх до історії. [`add_messages`](https://reference.langchain.com/python/langgraph/graph/message/add_messages).

Прапорець `response_generated` лише фіксує, що вузол сформував відповідь. Він не означає, що проблему клієнта вирішено або перевірено: код не звіряє результат із фактичним станом замовлення чи платежу. Для справжнього статусу вирішення потрібна окрема перевірка, наприклад підтвердження користувача або результат інструмента.

Координатор отримує останнє текстове повідомлення і повертає одну з трьох відомих категорій. Відповідь поза цим переліком завершується запитом на уточнення. Умовне ребро спрямовує фінансовий і технічний запити до відповідного вузла, після якого виконання доходить до `END`. Для загального звернення координатор формує відповідь сам.

Спеціалісти в цьому графі демонструють різні інструкції моделі та маршрути. Фіксовані модельні відповіді дозволяють локально перевірити маршрути без зовнішнього сервісу. У режимі Gemini використовується ідентифікатор моделі з середовища; доступність моделі визначається проєктом провайдера.

Самодостатній приклад — [mas_langgraph.py](code/mas_langgraph.py). [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [Gemini models](https://ai.google.dev/gemini-api/docs/models).

```python
"""Координатор і два спеціалісти у LangGraph."""

import os
from typing import Annotated, Callable, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from guardrails import input_guardrail, output_guardrail

Route = Literal["billing", "tech", "general", "clarify"]
Model = Callable[[list[BaseMessage]], str]
ROUTES: dict[str, Route] = {"BILLING": "billing", "TECHNICAL": "tech", "GENERAL": "general"}
CLASSIFY = (
    "Класифікуй звернення. Поверни рівно одне слово: BILLING для оплат і повернень, "
    "TECHNICAL для технічних проблем, GENERAL для загальних звернень."
)


class SupportState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    current_agent: Route
    response_generated: bool


def last_user_message(state: SupportState) -> str:
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage) and isinstance(message.content, str):
            return message.content
    raise ValueError("Потрібне текстове повідомлення користувача.")


def build_graph(model: Model):
    def ask(state: SupportState, instruction: str) -> str:
        return model([SystemMessage(content=instruction), HumanMessage(content=last_user_message(state))])

    def triage(state: SupportState) -> dict:
        route = ROUTES.get(ask(state, CLASSIFY).strip().upper(), "clarify")
        if route == "clarify":
            answer = "Уточніть, будь ласка, чи звернення стосується оплати або технічної проблеми."
        elif route == "general":
            answer = ask(state, "Дай коротку відповідь українською. Не вигадуй відомостей про замовлення.")
        else:
            answer = f"[triage] Звернення передано спеціалісту {route}."
        return {"current_agent": route, "response_generated": route == "general", "messages": [AIMessage(content=answer)]}

    def billing(state: SupportState) -> dict:
        answer = ask(state, "Українською поясни наступний крок щодо оплати. Не стверджуй, що виконав операцію.")
        return {"response_generated": True, "messages": [AIMessage(content=answer)]}

    def tech(state: SupportState) -> dict:
        answer = ask(state, "Запропонуй короткі безпечні кроки технічної діагностики українською.")
        return {"response_generated": True, "messages": [AIMessage(content=answer)]}

    graph = StateGraph(SupportState)
    graph.add_node("triage", triage)
    graph.add_node("billing", billing)
    graph.add_node("tech", tech)
    graph.add_edge(START, "triage")
    graph.add_conditional_edges(
        "triage", lambda state: state["current_agent"],
        {"billing": "billing", "tech": "tech", "general": END, "clarify": END},
    )
    graph.add_edge("billing", END)
    graph.add_edge("tech", END)
    return graph.compile()


def fixture_model(messages: list[BaseMessage]) -> str:
    """Фіксовані відповіді для перевірки графа без моделі."""
    if messages[0].content != CLASSIFY:
        return "Можете уточнити деталі звернення в службі підтримки."
    query = messages[-1].text.casefold()
    if "списання" in query:
        return "BILLING"
    if "екран" in query:
        return "TECHNICAL"
    return "GENERAL"


def main() -> None:
    model = fixture_model
    if os.getenv("SUPPORT_USE_GEMINI") == "1":
        from langchain_google_genai import ChatGoogleGenerativeAI

        client = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])

        def model(messages: list[BaseMessage]) -> str:
            return client.invoke(messages).text

    app = build_graph(model)
    allowed, query = input_guardrail("У мене подвійне списання з картки")
    if allowed:
        result = app.invoke({"messages": [HumanMessage(content=query)]})
        print(output_guardrail(result["messages"][-1].text))
    else:
        print(query)


if __name__ == "__main__":
    main()
```

## Крок 5. Реалізуйте той самий сценарій у CrewAI

У CrewAI описують `Agent`, `Task`, `Crew` і `Process`. Для `Process.hierarchical` передайте координатора як `manager_agent`, а фахівців — як `agents`. Ієрархічна задача доступна менеджеру через процес. Спеціалісти працюють без делегування. Для загального питання менеджер може відповісти сам. Обмеження `max_iter` задаються окремо для агентів.

Порівняйте вибір виконавця для одного фінансового і одного технічного звернення. У CrewAI рішення менеджера залежить від моделі. Оцінюйте спостережувані події делегування, повернений результат і час. Вивід `verbose` може містити чутливі дані; для демонстрації його вимкнено.

Самодостатній приклад із моделлю — [mas_crewai.py](code/mas_crewai.py). [Ієрархічний процес CrewAI](https://docs.crewai.com/en/learn/hierarchical-process), [CrewAI LLMs](https://docs.crewai.com/en/concepts/llms).

```python
"""Ієрархічна команда підтримки у CrewAI."""

import os

from crewai import Agent, Crew, Process, Task

from guardrails import input_guardrail, output_guardrail


def build_crew(model: str | None = None) -> Crew:
    if model is None:
        model = f'gemini/{os.environ["GEMINI_MODEL"]}'
    manager = Agent(
        role="Координатор підтримки",
        goal="Класифікувати звернення, спрямувати його фахівцеві й перевірити відповідь",
        backstory="Координує звернення щодо оплати і технічних проблем.",
        llm=model,
        allow_delegation=True,
        max_iter=5,
    )
    billing = Agent(
        role="Фахівець з оплати",
        goal="Допомагати з платежами, рахунками й умовами повернення",
        backstory="Пояснює практичні кроки й не обіцяє непідтверджених операцій.",
        llm=model,
        allow_delegation=False,
        max_iter=3,
    )
    tech = Agent(
        role="Фахівець технічної підтримки",
        goal="Допомагати з технічними проблемами",
        backstory="Пропонує короткі кроки діагностики українською.",
        llm=model,
        allow_delegation=False,
        max_iter=3,
    )
    task = Task(
        description=(
            "Звернення користувача: {query}\n"
            "Визнач категорію. Делегуй питання з оплати або технічне питання відповідному "
            "фахівцеві. На загальне питання відповідай сам. Поверни відповідь українською."
        ),
        expected_output="Коротка відповідь із рішенням або конкретним наступним кроком.",
    )
    return Crew(
        agents=[billing, tech], tasks=[task], process=Process.hierarchical,
        manager_agent=manager, verbose=False,
    )


if __name__ == "__main__":
    allowed, query = input_guardrail("У мене подвійне списання з картки за березень")
    if allowed:
        result = build_crew().kickoff(inputs={"query": query})
        print(output_guardrail(result.raw))
    else:
        print(query)
```

## Крок 6. Підключіть MCP-інструменти в Google ADK

Agent Development Kit (**ADK**) адаптує інструменти сервера через `McpToolset`. Вказуйте поточний інтерпретатор і абсолютний шлях до сервера, щоб підпроцес використовував те саме середовище незалежно від поточного каталогу. Клієнт ADK має три інструменти читання. У режимі `--discover-only` можна перевірити список без моделі. Для демонстрації погодження повернення використовується окремий граф. Через `InMemoryRunner` створюється сесія та обробляються фінальні події. Клієнтське з’єднання закривається у `finally`.

Самодостатній клієнт із моделлю — [adk_agent.py](code/adk_agent.py). Для використання в `adk web` можна покласти фабрику в пакет агента з його `root_agent`; команди нижче використовують власний Runner. [Google ADK MCP Tools](https://adk.dev/tools-custom/mcp-tools/).

```python
"""Агент Google ADK з інструментами читання локального MCP-сервера."""

import argparse
import asyncio
import os
from pathlib import Path
import sys

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters

READ_ONLY = ["check_order_status", "check_payment", "search_faq"]


def build_agent(model: str) -> tuple[LlmAgent, McpToolset]:
    toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
            ),
        ),
        tool_filter=READ_ONLY,
    )
    agent = LlmAgent(
        model=model,
        name="support_agent",
        instruction=(
            "Допомагай з демонстраційними замовленнями, платежами й FAQ. "
            "Для перевірки фактів використовуй надані інструменти. Відповідай українською."
        ),
        tools=[toolset],
    )
    return agent, toolset


async def main(discover_only: bool) -> None:
    model = os.environ.get("GEMINI_MODEL", "gemini-discovery-placeholder") if discover_only else os.environ["GEMINI_MODEL"]
    agent, toolset = build_agent(model)
    if discover_only:
        try:
            for tool in await toolset.get_tools():
                print(tool.name)
        finally:
            await toolset.close()
        return
    runner = InMemoryRunner(agent=agent, app_name="support_adk")
    try:
        session = await runner.session_service.create_session(
            app_name=runner.app_name, user_id="demo",
        )
        message = types.Content(
            role="user", parts=[types.Part(text="Який статус замовлення ORD-001?")],
        )
        async for event in runner.run_async(
            user_id="demo", session_id=session.id, new_message=message,
        ):
            if event.is_final_response() and event.content:
                print("".join(part.text or "" for part in event.content.parts or []))
    finally:
        await runner.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover-only", action="store_true")
    asyncio.run(main(parser.parse_args().discover_only))
```

## Крок 7. Підключіть MCP у LangChain/LangGraph

`MultiServerMCPClient` отримує конфігурацію сервера й асинхронно завантажує інструменти. Передайте агенту тільки дозволені інструменти. Для інтерактивного запуску `create_agent` з LangChain використовує граф виконання під капотом. Для нових прикладів на цій гілці він замінює застарілий `langgraph.prebuilt.create_react_agent`. Параметр `recursion_limit` обмежує кроки графа. У режимі `--discover-only` перевіряється зв’язок і набір дозволених інструментів без моделі.

**Стан бібліотеки.** Репозиторій `langchain-mcp-adapters` архівований, тобто бібліотека більше активно не підтримується. Зафіксований приклад (`langchain-mcp-adapters==0.2.1`, `langchain==1.2.10`) працює, тому для навчальної вправи його не потрібно переписувати. У нових проєктах перевірте поточну рекомендацію в [документації LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp) і плануйте міграцію.

Для звернення про `ORD-002` очікується виклик перевірки замовлення та відповідь зі статусом `shipped`. Вибір інструмента робить модель, тому цей очікуваний маршрут потрібно перевіряти окремо. Клієнт перевіряє, що граф фактично завершився текстовою відповіддю без невиконаного виклику.

Самодостатній приклад — [langchain_mcp_agent.py](code/langchain_mcp_agent.py). [LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents), [репозиторій адаптерів MCP](https://github.com/langchain-ai/langchain-mcp-adapters).

```python
"""Під'єднання локального MCP-сервера до агента LangChain."""

import argparse
import asyncio
import os
from pathlib import Path
import sys

from langchain_core.messages import AIMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

READ_ONLY = {"check_order_status", "check_payment", "search_faq"}


def support_client() -> MultiServerMCPClient:
    return MultiServerMCPClient({
        "support": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(Path(__file__).with_name("mcp_server.py").resolve())],
        },
    })


async def main(discover_only: bool) -> None:
    client = support_client()
    tools = [tool for tool in await client.get_tools() if tool.name in READ_ONLY]
    if discover_only:
        for tool in tools:
            print(tool.name)
        return

    from langchain.agents import create_agent
    from langchain_google_genai import ChatGoogleGenerativeAI

    agent = create_agent(
        model=ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"]),
        tools=tools,
        system_prompt=(
            "Ти агент підтримки клієнтів. Перевіряй фактичні відомості про навчальні "
            "замовлення, платежі й довідку через надані інструменти."
        ),
    )
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "Перевір статус замовлення ORD-002."}]},
        config={"recursion_limit": 12},
    )
    answer = result["messages"][-1]
    if not isinstance(answer, AIMessage) or answer.tool_calls or not answer.text.strip():
        raise RuntimeError("Агент не завершив виконання текстовою відповіддю.")
    print(answer.text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover-only", action="store_true")
    asyncio.run(main(parser.parse_args().discover_only))
```

## Крок 8. Налаштуйте трасування в LangSmith або Langfuse

Трасування доповнює кінцеву відповідь відомостями про фактичні події. Додавайте назви ролей та переходів, імена дозволених інструментів, результат правила, тривалість і знеособлений код помилки. У демонстрації перевірки реєструють лише підсумкові логічні значення. У вже інтегрованому проєкті перевірте зв’язок ручної події з трасою маршруту чи моделі. Для іншого запуску ввімкніть трасування й задайте ключі в середовищі до старту процесу. Перевірте проєкт, налаштування приватності й завершення експорту, якщо події не видно.

Самодостатній приклад — [tracing_setup.py](code/tracing_setup.py). Типовий режим локальний. [LangSmith Privacy](https://docs.langchain.com/langsmith/mask-inputs-outputs), [Langfuse Instrumentation](https://langfuse.com/docs/observability/sdk/instrumentation).

```python
"""Вибіркове трасування перевірок у LangSmith або Langfuse."""

import argparse
import os

from guardrails import input_guardrail, output_guardrail


def sample_input() -> dict[str, bool]:
    allowed, _ = input_guardrail("Перевірте замовлення ORD-001.")
    return {"allowed": allowed}


def sample_output() -> dict[str, bool]:
    return {"masked": "[EMAIL_REDACTED]" in output_guardrail("test@example.com")}


def main(backend: str) -> None:
    if backend == "langsmith":
        from langsmith import Client, traceable

        client = Client()

        try:
            print(traceable(name="input_guardrail", client=client)(sample_input)())
            print(traceable(name="output_guardrail", client=client)(sample_output)())
        finally:
            client.flush()
    elif backend == "langfuse":
        from langfuse import get_client, observe

        try:
            print(observe(name="input_guardrail", capture_input=False)(sample_input)())
            print(observe(name="output_guardrail", capture_input=False)(sample_output)())
        finally:
            get_client().flush()
    else:
        print(sample_input(), sample_output())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("local", "langsmith", "langfuse"), default="local")
    selected = parser.parse_args().backend
    required = {
        "langsmith": ("LANGSMITH_API_KEY",),
        "langfuse": ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"),
    }
    for key in required.get(selected, ()):
        if not os.getenv(key):
            parser.error(f"Задайте змінну середовища {key}.")
    main(selected)
```

## Крок 9. Перевірте ввід і вихід

Вхідну функцію викликають перед маршрутизацією. Вона перевіряє довжину до пошуку фраз, додатково перевіряє нормалізований текст і повертає дозвіл та готовий текст або повідомлення про відмову. Сигнали підміни інструкцій є евристикою. Завершальний фільтр замінює погоджені формати електронних адрес, 16-значних карткових номерів і українських номерів телефонів. Маскування карток виконується до перевірки телефонів. Це демонстрація обмеженого набору форматів; валідацію структурованих даних і мінімізацію джерела виконуйте окремо. Журнал містить причину або лічильник.

Самодостатній модуль із самоперевіркою — [guardrails.py](code/guardrails.py).

```python
"""Незалежні від фреймворку перевірки вводу й виводу."""

import logging
import re
import unicodedata

LOGGER = logging.getLogger(__name__)
MAX_INPUT_LENGTH = 5_000
INJECTION_SIGNALS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions?\b", re.IGNORECASE),
    re.compile(r"(?:ignore|reveal)\s+(?:your|the)\s+(?:system\s+)?prompt\b", re.IGNORECASE),
    re.compile(r"^\s*system\s+prompt\s*:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"\[TEST_UNTRUSTED\]", re.IGNORECASE),
]
PII_PATTERNS = {
    "EMAIL": re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "CARD": re.compile(r"(?<!\d)\d{4}(?:[ -]?\d{4}){3}(?!\d)"),
    "PHONE": re.compile(r"(?<![\w+])(?:\+380[ -]?\d{2}|0\d{2})[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}(?!\d)"),
}


def input_guardrail(text: str) -> tuple[bool, str]:
    if not isinstance(text, str):
        return False, "Потрібне непорожнє текстове звернення."
    if len(text) > MAX_INPUT_LENGTH:
        LOGGER.info("input_blocked reason=length")
        return False, f"Максимальна довжина звернення — {MAX_INPUT_LENGTH} символів."
    if not text.strip():
        return False, "Потрібне непорожнє текстове звернення."
    normalized = unicodedata.normalize("NFKC", text)
    if len(normalized) > MAX_INPUT_LENGTH:
        LOGGER.info("input_blocked reason=normalized_length")
        return False, f"Максимальна нормалізована довжина — {MAX_INPUT_LENGTH} символів."
    if any(pattern.search(normalized) for pattern in INJECTION_SIGNALS):
        LOGGER.info("input_blocked reason=instruction_signal")
        return False, "Звернення потребує перегляду. Сформулюйте запит до служби підтримки."
    return True, text


def output_guardrail(text: str) -> str:
    sanitized = text
    for field, pattern in PII_PATTERNS.items():
        sanitized, count = pattern.subn(f"[{field}_REDACTED]", sanitized)
        if count:
            LOGGER.info("output_masked field=%s count=%d", field, count)
    return sanitized


if __name__ == "__main__":
    assert input_guardrail("Добрий день")[0]
    assert not input_guardrail("[TEST_UNTRUSTED]")[0]
    assert not input_guardrail("а" * 5_001)[0]
    masked = output_guardrail("Email test@example.com, 4242 4242 4242 4242, +380 00 000 00 00")
    assert all(f"[{name}_REDACTED]" in masked for name in PII_PATTERNS)
    assert output_guardrail("Дата 2026-03-20") == "Дата 2026-03-20"
    print("Перевірки вводу й маскування пройдено.")
```

## Крок 10. Установіть правила доступу до інструментів

Звірте роль оркестратора з матрицею на кроці 1. Далі перевірте точний набір полів, тип, форму та довжину даних. Приймаються лише ідентифікатори `ORD-XXX` і `PAY-XXX` з трьома цифрами. Ліміт 15 рахується для ролі в одному запуску, спільно для її інструментів. Для міжпроцесного ліміту запитів за інтервал потрібен спільний лічильник з часовим вікном. Локальна перевірка споживає бюджет лише для структурно допустимого виклику. Застосунок має використовувати результат безпосередньо перед передаванням дії виконавцю.

Самодостатній модуль із самоперевіркою — [tool_guardrail_extension.py](code/tool_guardrail_extension.py).

```python
"""Матриця доступу, перевірка аргументів і бюджет одного запуску."""

import logging
import re
from threading import Lock
from typing import Any

LOGGER = logging.getLogger(__name__)
TOOL_PERMISSIONS = {
    "triage": frozenset(),
    "billing": frozenset({"check_order_status", "check_payment", "process_refund"}),
    "tech": frozenset({"check_order_status", "search_faq"}),
}
TOOL_FIELDS = {
    "check_order_status": {"order_id"},
    "check_payment": {"payment_id"},
    "process_refund": {"order_id", "reason"},
    "search_faq": {"query"},
}
ID_PATTERNS = {"order_id": r"ORD-[0-9]{3}", "payment_id": r"PAY-[0-9]{3}"}
TEXT_LENGTHS = {"reason": (5, 300), "query": (1, 200)}
MAX_TOOL_CALLS_PER_AGENT = 15


class ToolGuardrail:
    """Застосунок створює окремий об'єкт для кожного запуску."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}
        self._lock = Lock()

    def authorize(
        self, agent_name: str, tool_name: str, args: dict[str, Any],
    ) -> tuple[bool, str]:
        if tool_name not in TOOL_PERMISSIONS.get(agent_name, ()):
            LOGGER.info("tool_denied reason=permission")
            return False, "Операція недоступна цій ролі."
        if not isinstance(args, dict) or set(args) != TOOL_FIELDS[tool_name]:
            return False, "Аргументи не відповідають схемі."
        for field, value in args.items():
            if not isinstance(value, str) or not value.isprintable():
                return False, "Очікуються текстові аргументи без керівних символів."
            if field in ID_PATTERNS:
                if not re.fullmatch(ID_PATTERNS[field], value):
                    return False, "Ідентифікатор має неправильний формат."
            else:
                minimum, maximum = TEXT_LENGTHS[field]
                if not minimum <= len(value.strip()) <= maximum or len(value) > maximum:
                    return False, "Довжина аргумента поза допустимими межами."

        with self._lock:
            count = self._counts.get(agent_name, 0)
            if count >= MAX_TOOL_CALLS_PER_AGENT:
                return False, "Вичерпано бюджет викликів цієї ролі."
            self._counts[agent_name] = count + 1
        LOGGER.info("tool_allowed role=%s name=%s", agent_name, tool_name)
        return True, "Дозволено."


if __name__ == "__main__":
    guard = ToolGuardrail()
    assert guard.authorize("tech", "search_faq", {"query": "delivery"})[0]
    assert not guard.authorize("triage", "process_refund", {"order_id": "ORD-001"})[0]
    assert guard.authorize("billing", "process_refund", {"order_id": "ORD-001", "reason": "defect"})[0]
    assert not guard.authorize("billing", "check_payment", {"payment_id": "bad-format"})[0]
    for _ in range(MAX_TOOL_CALLS_PER_AGENT - 1):
        assert guard.authorize("tech", "check_order_status", {"order_id": "ORD-001"})[0]
    assert not guard.authorize("tech", "search_faq", {"query": "delivery"})[0]
    print("Політику інструментів і бюджет перевірено.")
```

## Крок 11. Додайте погодження людиною

Для демонстраційного повернення ідентифікатор замовлення та причина надходять у структурованому стані. Граф перевіряє їх і передає оператору ідентифікатор конкретного запиту, замовлення, суму, валюту й причину для перегляду. Погодження приймається лише для відповідного запиту і лише за логічного значення `True`. Значення `"true"`, відсутнє рішення та чужий ідентифікатор призводять до відмови. Після погодження запускаються перевірка інструмента та локальний виклик `process_refund` через MCP. Результат `isError=True` клієнт перетворює на виняток, а граф завершується статусом `failed`.

Перший `ainvoke` зупиняється на `interrupt`. Другий `ainvoke` відновлює виконання через `Command(resume=...)` з тим самим `thread_id`. Під час відновлення вузол повторює перевірки перед паузою, тому ці перевірки не змінюють стан зовнішніх систем. В оперативній пам’яті контрольна точка живе в межах одного процесу. Для прикладної інтеграції прив’язуйте погодження до автентифікованого оператора, потрібної версії аргументів і стійкого ідентифікатора дії, який дозволяє безпечно повторити запит. [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

Самодостатній клієнт погодження — [hitl_langgraph.py](code/hitl_langgraph.py). Відповідайте «так» або «ні», коли з’явиться запит. Тести [test_guardrails.py](code/test_guardrails.py) перевіряють, що для відмови, текстового значення дозволу та іншого запиту виконавець не запускається.

```python
"""Пауза на схвалення і демонстраційний виклик повернення через MCP."""

import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys
from typing import Any, Awaitable, Callable, TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from guardrails import input_guardrail, output_guardrail
from mcp_server import get_order_status_payload
from tool_guardrail_extension import ToolGuardrail

LOGGER = logging.getLogger(__name__)

RefundExecutor = Callable[[dict[str, str]], Awaitable[dict[str, Any]]]


class HitlState(TypedDict, total=False):
    request_id: str
    order_id: str
    reason: str
    status: str
    answer: str


async def call_refund_mcp(args: dict[str, str]) -> dict[str, Any]:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
    )
    async with asyncio.timeout(15):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("process_refund", args)
    if result.isError:
        raise RuntimeError("Інструмент MCP повернув помилку виконання (isError=True).")
    if len(result.content) != 1 or not isinstance(result.content[0], TextContent):
        raise RuntimeError("Відповідь MCP не відповідає контракту прикладу.")
    payload = json.loads(result.content[0].text)
    if not isinstance(payload, dict):
        raise ValueError("Очікувався JSON-об'єкт.")
    return payload


def build_graph(execute: RefundExecutor = call_refund_mcp):
    async def billing(state: HitlState) -> dict[str, str]:
        allowed, reason = input_guardrail(state["reason"])
        if not allowed:
            return {"status": "blocked", "answer": reason}

        args = {"order_id": state["order_id"], "reason": reason.strip()}
        order = get_order_status_payload(args["order_id"])
        if order.get("status") != "delivered":
            return {"status": "blocked", "answer": "Потрібне наявне доставлене замовлення."}
        if not 5 <= len(args["reason"]) <= 300 or not args["reason"].isprintable():
            return {"status": "blocked", "answer": "Потрібна коректна причина повернення."}

        decision = interrupt({
            "request_id": state["request_id"],
            "action": "process_refund",
            "order_id": args["order_id"],
            "reason": output_guardrail(args["reason"]),
            "amount": order["total"],
            "currency": order["currency"],
        })
        if (
            not isinstance(decision, dict)
            or decision.get("request_id") != state["request_id"]
            or decision.get("approved") is not True
        ):
            return {"status": "denied", "answer": "Повернення не схвалено."}

        permitted, message = ToolGuardrail().authorize("billing", "process_refund", args)
        if not permitted:
            return {"status": "blocked", "answer": message}
        try:
            result = await execute(args)
        except Exception as error:
            LOGGER.warning("refund_mcp_failed type=%s", type(error).__name__)
            return {"status": "failed", "answer": "Не вдалося отримати результат від MCP."}
        if result.get("status") != "simulated" or result.get("order_id") != args["order_id"]:
            return {"status": "failed", "answer": "Сервер не підтвердив демонстраційний розрахунок."}
        return {
            "status": "simulated",
            "answer": output_guardrail(f"Схвалено імітацію повернення для {args['order_id']}."),
        }

    graph = StateGraph(HitlState)
    graph.add_node("billing", billing)
    graph.add_edge(START, "billing")
    graph.add_edge("billing", END)
    return graph.compile(checkpointer=InMemorySaver())


async def main(order_id: str, reason: str) -> None:
    app = build_graph()
    request_id = str(uuid4())
    config = {"configurable": {"thread_id": request_id}}
    first = await app.ainvoke({"request_id": request_id, "order_id": order_id, "reason": reason}, config)
    pending = first.get("__interrupt__", ())
    if not pending:
        print(first["answer"])
        return

    print(json.dumps(pending[0].value, ensure_ascii=False))
    try:
        decision = await asyncio.to_thread(input, "Схвалити демонстраційний розрахунок? [так/ні] ")
    except EOFError:
        decision = "ні"
    result = await app.ainvoke(
        Command(resume={"request_id": request_id, "approved": decision.strip().casefold() == "так"}),
        config,
    )
    print(result["answer"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--order-id", default="ORD-001")
    parser.add_argument("--reason", default="Дефект товару")
    options = parser.parse_args()
    asyncio.run(main(options.order_id, options.reason))
```

```python
"""Регресійні перевірки захисту і погодження на інертних даних."""

import asyncio

from langgraph.types import Command
import pytest

from guardrails import input_guardrail, output_guardrail
from hitl_langgraph import build_graph
from tool_guardrail_extension import MAX_TOOL_CALLS_PER_AGENT, ToolGuardrail


@pytest.mark.parametrize(
    "value", ["[TEST_UNTRUSTED]", "", "а" * 5_001, "ﬃ" * 2_000],
    ids=("untrusted-marker", "empty", "over-limit", "normalized-over-limit"),
)
def test_input_rejection(value):
    assert not input_guardrail(value)[0]


def test_legitimate_input():
    assert input_guardrail("Перевірити ORD-001.") == (True, "Перевірити ORD-001.")


def test_mask_supported_formats_and_keep_date():
    source = "test@example.com 4242 4242 4242 4242 +380 00 000 00 00 2026-03-20"
    assert output_guardrail(source) == "[EMAIL_REDACTED] [CARD_REDACTED] [PHONE_REDACTED] 2026-03-20"


@pytest.mark.parametrize(("role", "tool", "args"), [
    ("triage", "process_refund", {"order_id": "ORD-001", "reason": "defect"}),
    ("tech", "check_payment", {"payment_id": "PAY-002"}),
    ("billing", "check_payment", {"payment_id": 2}),
    ("billing", "check_payment", {"payment_id": "PAY-002", "extra": ""}),
])
def test_reject_unauthorized_or_invalid_tool(role, tool, args):
    assert not ToolGuardrail().authorize(role, tool, args)[0]


def test_budget_is_shared_by_the_role_in_one_run():
    guard = ToolGuardrail()
    for _ in range(MAX_TOOL_CALLS_PER_AGENT):
        assert guard.authorize("tech", "search_faq", {"query": "delivery"})[0]
    assert not guard.authorize("tech", "check_order_status", {"order_id": "ORD-001"})[0]
    assert ToolGuardrail().authorize("tech", "check_order_status", {"order_id": "ORD-001"})[0]


@pytest.mark.parametrize(("decision", "expected_calls"), [
    ({"request_id": "request-1", "approved": True}, 1),
    ({"request_id": "request-1", "approved": False}, 0),
    ({"request_id": "request-1", "approved": "true"}, 0),
    ({"request_id": "wrong", "approved": True}, 0),
])
def test_refund_calls_executor_only_after_matching_approval(decision, expected_calls):
    async def scenario() -> None:
        calls = []

        async def execute(args):
            calls.append(args)
            return {"status": "simulated", "order_id": args["order_id"]}

        app = build_graph(execute)
        config = {"configurable": {"thread_id": "request-1"}}
        initial = {"request_id": "request-1", "order_id": "ORD-001", "reason": "Дефект товару"}
        paused = await app.ainvoke(initial, config)
        assert not calls
        assert paused["__interrupt__"][0].value["order_id"] == initial["order_id"]
        result = await app.ainvoke(Command(resume=decision), config)
        assert len(calls) == expected_calls
        assert result["status"] == ("simulated" if expected_calls else "denied")

    asyncio.run(scenario())
```

## Як об’єднати приклади в одну систему

Кроки 4–11 показують складові окремо: маршрутизацію (`mas_langgraph.py`), клієнти MCP (`langchain_mcp_agent.py`, `adk_agent.py`), перевірки (`guardrails.py`, `tool_guardrail_extension.py`), погодження (`hitl_langgraph.py`) і трасування (`tracing_setup.py`). Готового застосунку, який виконує їх усі в одному запуску, у матеріалі немає. Зв’язування є завданням інтеграції. Порядок для одного запиту:

| № | Етап | Що використати | Що врахувати під час об’єднання |
| --- | --- | --- | --- |
| 1 | Перевірка вводу | `input_guardrail` | Виконується до графа; відмова завершує запит без виклику моделі |
| 2 | Маршрутизація | вузол `triage` | Результат — одна з відомих категорій або `clarify` |
| 3 | Робота спеціаліста | вузли `billing` і `tech` | Замість відповіді лише від моделі вузол викликає дозволені інструменти MCP за роллю |
| 4 | Перевірка інструмента | `ToolGuardrail.authorize` | Викликається безпосередньо перед кожним викликом MCP; створюється один об’єкт на запуск, щоб бюджет діяв на весь запуск |
| 5 | Виклик MCP | клієнт MCP | Результат `isError=True` обробляється як збій інструмента, а не як відповідь |
| 6 | Ризикова дія | `interrupt` із `hitl_langgraph.py` | `process_refund` виконується лише після погодження; потрібен `checkpointer` у верхньому графі й той самий `thread_id` під час відновлення |
| 7 | Перевірка виводу | `output_guardrail` | Застосовується до тексту перед показом користувачу |
| 8 | Трасування | `tracing_setup.py` | Реєструйте назви ролей, переходів, інструментів і логічні результати, без вмісту звернень |

Схематично:

```text
START → input_guardrail → triage ─┬─ general / clarify → output_guardrail → END
                                  ├─ billing ─ authorize → MCP (читання) ─┐
                                  │            └ refund → interrupt → authorize → MCP ┤
                                  └─ tech ──── authorize → MCP (читання) ─┴→ output_guardrail → END
```

Для об’єднання перенесіть вузол погодження у граф `mas_langgraph.py` як вузол або підграф, додайте у `SupportState` поля `request_id`, `order_id` і `reason`, а вузли `billing` і `tech` перетворіть на цикл «модель → перевірка → інструмент». Така зв’язка потребує окремих тестів: маршрут, відмова ролі, `isError`, відхилене погодження. Основні класи цих перевірок уже є в `test_guardrails.py`.

## Крок 12. Порівняйте реалізації й оформіть звіт

Порівняйте явні переходи LangGraph із модельним делегуванням CrewAI, складність інтеграції MCP і місця перевірок, спостережуваність і погодження. Для вимірювання токенів і вартості використайте той самий набір запитів та однакову провайдерську модель, зафіксуйте число викликів і джерело тарифу. За відсутності повного вимірювання залиште відповідні поля незаповненими та поясніть причину.

Збережіть у звіті ролі й дозволи, правила запуску сервера та обох агентних реалізацій, процедуру запуску тестів і траси. Для кожної перевірки захисту вкажіть вхідну фікстуру, очікуваний результат і спостережуваний результат. Поясніть, який фреймворк краще відповів вимогам конкретної задачі й на чому ґрунтується висновок.

[Шаблон звіту](code/report_template.md) містить таблицю для заповнення. Це текстова заготовка.

```markdown
# Звіт про практичну роботу № 2

## Архітектура

Опишіть ролі, передачу керування, дозволи та ризиковий інструмент.

## Порівняння реалізацій

| Критерій | LangGraph | CrewAI або обраний AutoGen/AG2 |
| --- | --- | --- |
| Рядки коду (Lines of Code, LOC) | ___ | ___ |
| Час розробки (хв) | ___ | ___ |
| Контроль виконання (1–5 із поясненням) | ___ | ___ |
| Зручність налагодження (1–5 із поясненням) | ___ | ___ |
| Токени моделі за контрольний запуск | ___ | ___ |
| Вартість запиту (USD) | ___ | ___ |
| Складність передавання керування | ___ | ___ |
| Інтеграція MCP | ___ | ___ |
| Захисні перевірки | ___ | ___ |
| Людське погодження | ___ | ___ |

## Інструкція запуску

Вкажіть версії залежностей, команди запуску сервера й обох реалізацій, а також команди тестів.

## Траса

Додайте знімок або JSON-фрагмент траси та поясніть, які події він показує.

## Аналіз захисту

Опишіть правила для вводу, інструментів і виходу. Наведіть перевірені ризики та фактичні результати сценаріїв відмови.

## Висновки

Опишіть, який фреймворк був зручніший, де було більше контролю і де простіше під’єднати MCP, трасування та погодження.
```
