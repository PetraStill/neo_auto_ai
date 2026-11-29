# Механізм Human-in-the-Loop

Механізм **Human-in-the-Loop (HITL)** у LangGraph базується на динамічних **interrupts**: виконання графа може бути **призупинене всередині вузла** (або всередині інструмента/tool), щоб отримати зовнішнє рішення (людина, оператор, модератор, комплаєнс-служба). Після відновлення вузол запускається з початку, а виклик `interrupt()` повертає передане рішення. На відміну від **статичних breakpoints** (`interrupt_before` / `interrupt_after`), які “паузають” **до/після** заданих вузлів, [`interrupt()`](https://docs.langchain.com/oss/python/langgraph/interrupts) є **динамічним**: його можна поставити будь-де в коді вузла й викликати лише за умови, що цього вимагає поточний стан/контекст.

**Передумови: persistence, checkpointer, `thread_id`.** Interrupts працюють поверх вбудованого шару **persistence**. Для коректної паузи/відновлення потрібні:

1. **Checkpointer** (пам’ять/БД), який зберігає стан на кожному superstep, щоб відновити виконання пізніше.
2. **`thread_id`** у конфігу: це “персистентний курсор” (ключ), за яким checkpointer знаходить потрібний стан і продовжує виконання саме того workflow. Повторне використання того ж `thread_id` означає “продовжити цей же потік”, новий `thread_id` — “почати новий потік з чистого стану”.
3. **Payload має бути JSON-serializable** (рядок/об’єкт/масив тощо) — саме він повертається назовні, щоб клієнт (UI/сервер) міг показати його людині.

**Як працює `interrupt(payload)` на рівні runtime.** Коли під час виконання вузла викликається `interrupt(payload)`, відбувається такий протокол:

1. **Виконання призупиняється** у точці виклику [`interrupt()`](https://docs.langchain.com/oss/python/langgraph/interrupts).
2. Поточний стан графа **зберігається checkpointer-ом** (checkpoint на рівні thread), щоб можна було відновити виконання “пізніше і в тому ж контексті”.
3. Значення `payload` **повертається викликачу** у полі `__interrupt__` (це сигнал, що граф “чекає на зовнішнє рішення”).
4. Граф **чекає** (потенційно необмежено довго), доки клієнт не виконає resume.
5. Відновлення здійснюється повторним викликом графа з **`Command(resume=...)`**, і саме це значення стає **результатом** `interrupt()` усередині вузла. ([docs.langchain.com](https://docs.langchain.com/oss/python/langgraph/interrupts))

Ключова семантика для інженерного мислення: **вузол при resume стартує з початку** (тобто код до `interrupt()` виконується повторно), а `interrupt()` повертає вже передане `resume`-значення. Це потрібно враховувати при дизайні вузлів і побічних ефектів.

> 💡 **Важливо:** `Command(resume=...)` — варіант `Command` для відновлення через `invoke()/stream()`. Під час відновлення можна також передати `update`. Параметри `update/goto/graph` використовують у командах, які повертають вузли.

## Базовий патерн HITL: approval gate (approve / edit / reject)

Найтиповіший кейс — **approval gate** перед критичною дією (лист, платіж, зміна БД, запуск джоби). Нижче показано повний workflow:

- **draft**: LLM готує чернетку листа;
- **approval**: `interrupt()` повертає payload для людини (чернетка + інструкція);
- **send**: виконується лише після approve/edit; при reject — завершення.

**Код графа:**

~~~python
import json
import sqlite3
from typing_extensions import TypedDict
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langgraph.checkpoint.sqlite import SqliteSaver  # для SQLite checkpointer

class EmailAgentState(TypedDict):
    user_request: str
    draft_email: dict | None           # {"to": str, "subject": str, "body": str}
    approval_decision: Literal["pending", "approve", "edit", "reject"]
    sent: bool

def draft_node(state: EmailAgentState) -> dict:
    """Генерує чернетку листа (LLM може бути будь-який)."""
    prompt = (
        "Draft a professional email as JSON with keys: to, subject, body.\\n"
        f"User request: {state['user_request']}"
    )
    response = llm.invoke(prompt)  # llm: будь-яка ChatModel
    draft = json.loads(response.content)
    return {"draft_email": draft, "approval_decision": "pending"}

def approval_node(state: EmailAgentState) -> Command[Literal["send", END]]:
    """HITL gate: зупиняє виконання і чекає рішення людини."""
    draft = state["draft_email"]

    human_response = interrupt({
        "action": "send_email",
        "draft": draft,
        "instruction": (
            "Review the email and respond with JSON: "
            "{'decision': 'approve'|'edit'|'reject', 'edits'?: {'to'?, 'subject'?, 'body'?}}"
        ),
    })

    decision = human_response.get("decision", "reject")

    if decision == "approve":
        return Command(update={"approval_decision": "approve"}, goto="send")

    if decision == "edit":
        edits = human_response.get("edits", {})
        updated = {**draft, **edits}
        return Command(
            update={"draft_email": updated, "approval_decision": "edit"},
            goto="send",
        )

    return Command(update={"approval_decision": "reject"}, goto=END)

def send_node(state: EmailAgentState) -> dict:
    """Критична дія — лише після approval."""
    draft = state["draft_email"]
    send_email_api(draft["to"], draft["subject"], draft["body"])
    return {"sent": True}

builder = StateGraph(EmailAgentState)
builder.add_node("draft", draft_node)
builder.add_node("approval", approval_node)
builder.add_node("send", send_node)

builder.add_edge(START, "draft")
builder.add_edge("draft", "approval")
builder.add_edge("send", END)

# Для interrupt потрібен checkpointer + thread_id
conn = sqlite3.connect("email_agent.db", check_same_thread=False)
checkpointer = SqliteSaver(conn)
app = builder.compile(checkpointer=checkpointer)
~~~

У цьому фрагменті `interrupt()` переносить назовні “що саме треба підтвердити” (чернетка + інструкція), а подальша маршрутизація реалізується через `Command(goto=...)` після resume. Механіка “payload → **interrupt** → Command(resume=...) → return value of interrupt()” є базовою для HITL у LangGraph.

**Клієнтський сценарій: запуск до interrupt і `resume`**

~~~python
from langgraph.types import Command

config = {"configurable": {"thread_id": "email-001"}}

# 1) Перший запуск: дійде до interrupt і поверне __interrupt__
result = app.invoke(
    {"user_request": "Send the weekly report to alice@company.com"},
    config=config,
)

# 2) Якщо граф на паузі — забираємо payload для UI
if "__interrupt__" in result:
    interrupt_payload = result["__interrupt__"][0].value  # те, що передали в interrupt(...)
    # ... показати людині, отримати рішення ...
    human_decision = {"decision": "approve"}  # або "edit"/"reject"

    # 3) Resume: передаємо відповідь людини
    final = app.invoke(Command(resume=human_decision), config=config)
    print("Sent:", final.get("sent", False))
~~~

> 💡 **Два ключові правила:**
>
> - resume має використовувати **той самий** `thread_id`;
> - значення `Command(resume=...)` стає значенням `human_response = interrupt(...)` всередині вузла.

## Стрімінг у UI: як “ловити” interrupt під час `stream()`

Для інтерактивних інтерфейсів (Streamlit/веб-клієнт) зручно одночасно стрімити повідомлення та оновлення графа. Практичний шаблон: `stream_mode=["messages", "updates"]` і перевірка `__interrupt__` у “updates”.

~~~python
from langgraph.types import Command

config = {"configurable": {"thread_id": "email-001"}}
initial_input = {"user_request": "Send the report to alice@company.com"}

for mode, chunk in app.stream(
    initial_input,
    config=config,
    stream_mode=["updates"],
):
    if mode == "updates" and "__interrupt__" in chunk:
        payload = chunk["__interrupt__"][0].value
        # ... показати payload людині ...
        human_decision = {"decision": "approve"}
        # відновлення — новим викликом stream/invoke
        final = app.invoke(Command(resume=human_decision), config=config)
        break
~~~

**Множинні `interrupt()` у межах одного вузла: детермінізм і валідація**

Один вузол може містити **кілька interrupt-кроків** (наприклад, “перевірити план”, потім “перевірити бюджет”). LangGraph зіставляє resume-значення з interrupt-викликами **за порядком** їх появи у вузлі; тому порядок має бути [**детермінованим** між запусками](https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/langgraph/types.py). Практичний і безпечний патерн — “форма з валідацією” (повторювати `interrupt()` у циклі, доки введення не стане валідним). Саме так документується “Validating human input”: при кожному невдалому resume вузол знову ставить уточнене питання й знову повертає `__interrupt__`.

~~~python
from langgraph.types import interrupt

def multi_step_approval(state: dict) -> dict:
    plan_ok = interrupt({"step": "plan_review", "plan": state["plan"]})
    if plan_ok.get("decision") != "approve":
        return {"status": "plan_rejected"}

    budget_ok = interrupt({"step": "budget_review", "estimated_cost": state["estimated_cost"]})
    if budget_ok.get("decision") != "approve":
        return {"status": "budget_rejected"}

    return {"status": "fully_approved"}
~~~

## Кілька interrupt одночасно (паралельні гілки): resume “мапою” за ID

У fan-out сценаріях може трапитися, що **кілька паралельних гілок** викличуть `interrupt()` у тому самому суперстепі. Щоб відновити **кілька interrupt одним викликом**, передайте відповіді у вигляді мапи: `interrupt_id → resume_value`. Це гарантує, що кожна відповідь буде застосована до “свого” interrupt.

**Production-рекомендації для HITL через `interrupt()`:**

1. **Не виконуйте незворотні побічні ефекти до approval.** Оскільки вузол при resume запускається з початку, код до `interrupt()` може виконуватися повторно; side-effects мають бути або **після approval**, або **ідемпотентні** (з дедуп-ключами).
2. **Завжди задавайте стабільний `thread_id`.** Це ключ відновлення стану (і базова одиниця “workflow-екземпляра”).
3. **Використовуйте durable checkpointer в production** (Postgres/CosmosDB тощо), а не in-memory.
4. За потреби застосовуйте **шифрування persisted state** через encrypted serializer (актуально, коли payload містить чутливі дані).

Ці принципи роблять HITL-контур керованим: пауза, інтерфейс “людина приймає рішення”, відновлення, трасування й повторюваність виконання досягаються без ручного збереження стану та без “зовнішніх while-циклів” у клієнті.
