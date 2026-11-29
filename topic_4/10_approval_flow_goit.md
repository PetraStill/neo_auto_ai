# Approval Flow

У production-агента **approval flow** є формалізованим протоколом взаємодії людини з агентом, який застосовується перед виконанням **критичних дій** (наприклад, фінансових транзакцій, змін у БД, відправки листів, викликів адміністративних API). На відміну від бінарного “yes/no”, описаний production-протокол фіксує три класи рішень: **approve** (погодити дію без змін), **edit** (внести контрольовані зміни до параметрів дії й погодити), **reject** (відхилити дію з причиною). Реалізаційно в LangGraph цей протокол найприродніше оформлюється як **HITL-вузол** з `interrupt()` та подальшим відновленням через `Command(resume=...)`: при `interrupt()` виконання зупиняється, стан зберігається через persistence layer, а payload, що підлягає розгляду, повертається виклику графа в полі `__interrupt__`. ([docs.langchain.com](https://docs.langchain.com/oss/python/langgraph/interrupts))

**Ключова відмінність production-approval від “ручної зупинки”** полягає в тому, що контроль об’єктів погодження є структурованим. Людина оцінює не “переконливий текст агента”, а формалізовану пропозицію дії (тип операції, сума, валюта, отримувач, причина, оцінка ризику) і надає структуровану відповідь, яка стає значенням, що повертається з `interrupt()` після resume. ([docs.langchain.com](https://docs.langchain.com/oss/python/langgraph/interrupts))

## Семантика interrupt/resume та вимоги до коректної реалізації

Функція `interrupt()` є динамічним механізмом HITL: вона може викликатися в будь-якому місці коду вузла (зокрема, умовно), при цьому LangGraph “заморожує” виконання саме в точці виклику та зберігає стан через checkpointer. Відновлення після переривання здійснюється повторним викликом графа з `Command(resume=...)`, за потреби разом із `update`. Поля `update/goto/graph` також призначені для повернення з вузлів/тулів. Для нового повідомлення діалогу подають звичайний input-словник. ([docs.langchain.com](https://docs.langchain.com/oss/python/langgraph/interrupts))

Після resume вузол, у якому був `interrupt()`, **перезапускається з початку**: код до точки виклику виконується повторно. Тому побічні ефекти до `interrupt()` мають бути ідемпотентними або повністю перенесеними в окремий вузол-виконавець (наприклад, `execute`), що стартує лише після погодження. Це фундаментальна вимога до проєктування approval gate. ([docs.langchain.com](http://docs.langchain.com/))

## Контракт відповіді рев’юера (approve/edit/reject)

| Рішення | Смисл | Мінімально необхідні поля відповіді | Результат у графі |
| --- | --- | --- | --- |
| **approve** | дія погоджена без змін | `decision="approve"`, `approver_id` | перехід до виконання (execute) |
| **edit** | погодження із внесенням змін | `decision="edit"`, `approver_id`, `edits={...}` | оновлення параметрів дії + перехід до execute |
| **reject** | дія відхилена | `decision="reject"`, `approver_id`, `reason` | фіксація відхилення + завершення (`END="__end__"`) (LangChain Reference Docs) |

У production-практиці "edit" повинен бути **контрольованим**: редагування застосовується лише до дозволених полів (allow-list), інакше approval flow перетворюється на канал неконтрольованих змін параметрів критичної дії.

## Приклад: фінансовий агент з risk-routing та approval flow

Наведений нижче приклад демонструє повний цикл:

- аналіз запиту й побудова транзакції;
- автоматична маршрутизація за ризиком через `Command(goto=...)`;
- HITL-перевірка через `interrupt()` з варіантами approve/edit/reject;
- аудит-лог кожного рішення;
- виконання транзакції в окремому вузлі.

Для історії повідомлень використано стандартний reducer `add_messages`, який коректно об'єднує повідомлення й уміє оновлювати їх за ID (на відміну від "сліпого" `operator.add`, що погано узгоджується з ручними правками стану під HITL).

~~~python
"""
Фінансовий workflow з Human-in-the-Loop (LangGraph 1.0+).

Залежності:
    pip install langgraph langgraph-checkpoint-sqlite langchain-core

Для production замініть SqliteSaver на PostgresSaver:
    pip install langgraph-checkpoint-postgres
"""

import operator
import sqlite3
from datetime import datetime, timezone
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt

# Окремий пакет: pip install langgraph-checkpoint-sqlite
from langgraph.checkpoint.sqlite import SqliteSaver

# ═══════════════════════════════════════════
# 1. State schema (контракт даних)
# ═══════════════════════════════════════════
class FinanceState(TypedDict):
    """Типізований стан workflow — єдине джерело істини для всіх вузлів."""

    # Історія повідомлень (reducer: add_messages — дедуплікація за ID)
    messages: Annotated[list[AnyMessage], add_messages]

    # Параметри запланованої транзакції
    transaction: dict  # {"type","amount","currency","recipient","reason"}

    # Оцінка ризику (0.0 .. 1.0)
    risk_score: float

    # Аудит-лог рішень (append-only reducer)
    approval_log: Annotated[list[dict], operator.add]

    # Поточний статус workflow
    status: str

# ═══════════════════════════════════════════
# 2. Доменно-специфічні заглушки
# ═══════════════════════════════════════════
def llm_parse_transaction(user_text: str) -> dict:
    """Парсинг наміру користувача у структуру транзакції (заглушка для LLM-виклику)."""
    return {
        "type": "transfer",
        "amount": 15_000.0,
        "currency": "UAH",
        "recipient": "ФОП Петренко",
        "reason": "Оплата послуг консалтингу",
    }

def calculate_risk_score(transaction: dict) -> float:
    """Оцінка ризику транзакції (заглушка для ML-моделі або rule engine)."""
    amount = float(transaction.get("amount", 0))
    if amount > 50_000:
        return 0.85
    if amount > 5_000:
        return 0.45
    return 0.10

def execute_transaction(transaction: dict) -> str:
    """Виконання транзакції — єдине місце побічного ефекту (заглушка)."""
    tx_type = transaction.get("type", "unknown")
    amount = transaction.get("amount", 0)
    currency = transaction.get("currency", "???")
    recipient = transaction.get("recipient", "N/A")
    return f"{tx_type} {amount} {currency} → {recipient} [OK]"

# ═══════════════════════════════════════════
# 3. Вузли графа
# ═══════════════════════════════════════════

RISK_THRESHOLD: float = 0.30
AMOUNT_AUTO_LIMIT: float = 1_000.0
EDITABLE_FIELDS: frozenset[str] = frozenset(["amount", "currency", "recipient", "reason"])

def analyze_request(state: FinanceState) -> dict:
    user_msg = state["messages"][-1].content
    tx = llm_parse_transaction(user_msg)
    risk = calculate_risk_score(tx)
    return {"transaction": tx, "risk_score": float(risk), "status": "analyzed"}

def risk_gate(state: FinanceState) -> Command[Literal["auto_approve", "human_review"]]:
    amount = float(state["transaction"].get("amount", 0))
    if state["risk_score"] < RISK_THRESHOLD and amount < AMOUNT_AUTO_LIMIT:
        return Command(goto="auto_approve")
    return Command(goto="human_review")

def auto_approve(state: FinanceState) -> dict:
    return {
        "status": "auto_approved",
        "approval_log": [{
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "approver": "system",
            "decision": "approve",
            "mode": "auto",
            "risk_score": state["risk_score"],
        }],
    }

def human_review(state: FinanceState) -> Command[Literal["execute", "__end__"]]:
    tx = state["transaction"]
    risk = state["risk_score"]

    review_payload = {
        "action": "financial_transaction",
        "transaction": {
            "type": tx.get("type"),
            "amount": tx.get("amount"),
            "currency": tx.get("currency"),
            "recipient": tx.get("recipient"),
            "reason": tx.get("reason"),
        },
        "risk_score": risk,
        "prompt": "Review this transaction and choose: approve / edit / reject.",
        "options": ["approve", "edit", "reject"],
        "editable_fields": sorted(EDITABLE_FIELDS),
    }

    response = interrupt(review_payload)

    if not isinstance(response, dict):
        response = {"decision": "reject", "reason": "Invalid response type"}

    decision = str(response.get("decision", "reject")).strip().lower()
    if decision not in {"approve", "edit", "reject"}:
        decision = "reject"

    log_entry: dict = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "approver": response.get("approver_id", "unknown"),
        "decision": decision,
        "mode": "human",
        "risk_score": risk,
    }

    if decision == "approve":
        return Command(update={"status": "approved", "approval_log": [log_entry]}, goto="execute")

    if decision == "edit":
        edits = response.get("edits", {})
        if not isinstance(edits, dict):
            edits = {}
        safe_edits = {k: v for k, v in edits.items() if k in EDITABLE_FIELDS}
        updated_tx = {**tx, **safe_edits}
        log_entry["edits"] = safe_edits
        return Command(
            update={"transaction": updated_tx, "status": "edited_and_approved", "approval_log": [log_entry]},
            goto="execute",
        )

    log_entry["reason"] = response.get("reason", "No reason provided")
    return Command(update={"status": "rejected", "approval_log": [log_entry]}, goto=END)

def execute(state: FinanceState) -> dict:
    result = execute_transaction(state["transaction"])
    return {"status": f"executed: {result}"}

# ═══════════════════════════════════════════
# 4. Побудова графа
# ═══════════════════════════════════════════
def build_graph(checkpointer=None) -> CompiledStateGraph:
    builder = StateGraph(FinanceState)

    builder.add_node("analyze", analyze_request)
    builder.add_node("risk_gate", risk_gate)
    builder.add_node("auto_approve", auto_approve)
    builder.add_node("human_review", human_review)
    builder.add_node("execute", execute)

    builder.add_edge(START, "analyze")
    builder.add_edge("analyze", "risk_gate")
    builder.add_edge("auto_approve", "execute")
    builder.add_edge("execute", END)

    return builder.compile(checkpointer=checkpointer)

# ═══════════════════════════════════════════
# 5. Точка входу (демо)
# ═══════════════════════════════════════════
if __name__ == "__main__":
    conn = sqlite3.connect("finance.db", check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    app = build_graph(checkpointer=checkpointer)

    config = {"configurable": {"thread_id": "demo-thread-001"}}

    print("▶ Крок 1: Аналіз запиту")
    for event in app.stream(
        {"messages": [HumanMessage(content="Переказати 15000 UAH на рахунок ФОП Петренко")]},
        config=config,
        stream_mode="updates",
    ):
        print(f"  {event}")

    snapshot = app.get_state(config)
    if snapshot.tasks and any(t.interrupts for t in snapshot.tasks):
        interrupt_payload = snapshot.tasks[0].interrupts[0].value
        print(f"\n⏸ Очікує рев'ю: {interrupt_payload}")

        print("\n▶ Крок 3: Resume (approve)")
        reviewer_response = {"decision": "approve", "approver_id": "fin_manager_01"}
        for event in app.stream(
            Command(resume=reviewer_response),
            config=config,
            stream_mode="updates",
        ):
            print(f"  {event}")

    final = app.get_state(config)
    print(f"\n✅ Фінальний статус: {final.values.get('status')}")
    print(f"📋 Аудит-лог: {final.values.get('approval_log')}")
~~~

> 💡 **Залежність для SQLite persistence.** Реалізація `SqliteSaver` постачається окремим пакетом `langgraph-checkpoint-sqlite` (наприклад, версія 3.0.3 від 19 січня 2026).

## Інваріанти production-approval, які реалізує приклад

По-перше, відокремлено пропозицію дії та її виконання: `human_review` лише погоджує, редагує або відхиляє, а `execute` є єдиною точкою побічного ефекту. Така декомпозиція робить контроль явним і сумісним із властивістю `interrupt`/`resume`, де вузол після resume запускається з початку.

По-друге, approval payload є структурованим (тип, сума, валюта, отримувач, причина, `risk_score`), а дозволені для редагування поля задані як незмінний `frozenset` на рівні модуля (`EDITABLE_FIELDS`). Це мінімізує ризик ситуацій, коли рев'юер підтверджує дію через переконливе пояснення агента замість перевірки конкретних параметрів.

По-третє, протокол підтримує аудит-лог як append-only канал стану: кожне рішення (auto/human) записується з часовою міткою, ідентифікатором рев'юера, режимом і (за потреби) причиною відхилення або дифом редагувань.

По-четверте, побудову графа винесено у фабричну функцію `build_graph(checkpointer=...)`, що відокремлює топологію workflow від управління життєвим циклом checkpointer-з'єднання. Це усуває типову помилку, коли `SqliteSaver` закривається після виходу з `with`-блоку, а скомпільований граф залишається з недійсним з'єднанням.
