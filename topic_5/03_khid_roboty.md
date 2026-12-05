# Хід роботи

Нижче — десять послідовних кроків. Виконуйте їх по черзі: пізніші комірки спираються на імена, визначені раніше. Це не один граф, який росте сам собою. Крок 5 збирає окремий `guarded_agent`, крок 6 викликає саме його, а крок 8 компілює RAG-агент зі своїм checkpointer. Пам’ять діалогу з кроку 7 до інших графів не переходить.

> Результати виконання в цьому розділі — запис оригінального прогону в лекції. Код у цьому файлі не перезапускався.



На першому етапі потрібно підготувати Python-середовище з усіма необхідними залежностями. Для роботи знадобляться:

1. LangGraph для побудови графів станів,
2. LangChain як інтеграційний шар для LLM та інструментів,
3. Pydantic v2 для схем валідації,
4. ChromaDB як векторне сховище, а також
5. pytest для тестування.



## Крок 1. Встановлення бібліотек (окрема комірка в Colab/Jupyter)

```python
# КРОК 1. Встановлення бібліотек (окрема комірка в Colab / Jupyter)
!pip install -q \
    "langgraph>=1.1" \
    "langchain>=1.2" \
    "langchain-google-genai>=2.1" \
    "langchain-community>=0.3.21" \
    "langchain-chroma>=0.2.4" \
    "langgraph-checkpoint-sqlite>=3.0" \
    "chromadb>=1.0.0" \
    "pydantic>=2.11" \
    "python-dotenv>=1.1.0" \
    "pytest>=8.3" \
    "numexpr>=2.10" \
    "wikipedia>=1.4.0"
```



Далі виконуються імпорти та налаштування API-ключа. Підтримуються OpenAI, Google Gemini, Mistral та локальні моделі через Ollama. У прикладі використовується Google Gemini, але код легко адаптується під інший провайдер.

```python
# КРОК 1 (продовження). Імпорти та налаштування
import os, json, time, logging
from datetime import datetime, timezone
from typing import Annotated, Literal, TypedDict, Optional
from operator import add as op_add

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator, model_validator

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_core.messages import (
    HumanMessage, AIMessage, SystemMessage, ToolMessage
)
from langchain_core.tools import tool, StructuredTool

from langgraph.graph import StateGraph, START, END, MessagesState
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver

from langchain_chroma import Chroma

import numexpr as ne

# Налаштування логування
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("agent")

# Завантаження API-ключа
load_dotenv()
assert os.getenv("GOOGLE_API_KEY"), "Встановіть GOOGLE_API_KEY у .env або змінних середовища"

# Ініціалізація моделі
llm = ChatGoogleGenerativeAI(
    model="gemini-3.8-flash",
   # temperature не передаємо: для Gemini 3 рекомендовано значення за замовчуванням (1.0)
    max_output_tokens=4096,
    timeout=30,
)
print("✅ Середовище підготовлено. Модель:", llm.model)
```



**Результати виконання:**

```text
✅ Середовище підготовлено. Модель: gemini-3.8-flash
```



Після виконання цього кроку у вас є робоче середовище з усіма залежностями, налаштованою LLM та системою логування.



> 💡 Встановити змінні середовища (environment variables) у Google Colab можна так:

```python
import os

# Встановлення змінної
os.environ['GOOGLE_API_KEY'] = "..."
```



## Крок 2. Реалізація інструментів із Pydantic-схемами та валідацією

На цьому етапі створюються 5 інструментів із формальними Pydantic-схемами. Кожен інструмент має типізований вхід (BaseModel з валідаторами), результат у вигляді JSON-рядка, опис для LLM та обробку помилок. Це контракт інструмента з Лекції 2, але не «сувора» валідація всього введення: без `strict=True` Pydantic може звести рядок `"10"` до числа `10`. Схеми записано в `agent_schemas.py`, щоб тести імпортували той самий код.



**Pydantic-схеми для інструментів:**

```python
# КРОК 2. Pydantic-схеми для інструментів
# %%writefile пише модуль і не виконує його. Наступна комірка імпортує ті самі класи.

%%writefile agent_schemas.py
"""Схеми входів інструментів. І агент, і pytest імпортують цей файл."""
from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


def resolve_workdir_path(path: str) -> Path:
    """Фактичний шлях файлу. Відхиляє вихід за межі cwd, зокрема через symlink."""
    raw = Path(path)
    if raw.is_absolute() or ".." in raw.parts:
        raise ValueError("Шлях має бути відносним і без '..'")
    root = Path.cwd().resolve()
    target = (root / raw).resolve()
    if not target.is_relative_to(root):
        raise ValueError(
            "Цільовий файл поза робочою директорією (зокрема через символічне посилання)"
        )
    return target


class CalcInput(BaseModel):
    """Вхідні дані для калькулятора."""
    expression: str = Field(
        ...,
        description="Математичний вираз (числа, +, -, *, /, дужки, степені)",
        min_length=1,
        max_length=200,
    )

    @field_validator("expression")
    @classmethod
    def validate_expression(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Вираз не може бути порожнім або складатися лише з пробілів")
        allowed = set("0123456789+-*/().eE^ ,")
        if not all(ch in allowed for ch in v):
            raise ValueError(f"Неприпустимі символи у виразі: {v}")
        return v


class WikiInput(BaseModel):
    """Вхідні дані для пошуку в Wikipedia."""
    query: str = Field(..., description="Пошуковий запит", min_length=2, max_length=300)
    lang: str = Field(default="uk", description="Код мови (uk, en)")

    @field_validator("lang")
    @classmethod
    def validate_lang(cls, v: str) -> str:
        if v not in ("uk", "en", "de", "fr", "es"):
            raise ValueError(f"Непідтримувана мова: {v}")
        return v


class HttpInput(BaseModel):
    """Вхідні дані для HTTP GET-запиту."""
    url: str = Field(..., description="URL для GET-запиту")
    # strict=True: рядок "10" не перетворюється на int автоматично
    timeout_sec: int = Field(default=10, ge=1, le=30, strict=True, description="Таймаут у секундах")

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("URL повинен мати схему http:// або https:// і непорожній хост")
        return v


class FileWriteInput(BaseModel):
    """Вхідні дані для запису у файл (ризикова операція)."""
    path: str = Field(..., description="Відносний шлях у робочій директорії")
    content: str = Field(..., description="Вміст для запису", max_length=10000)

    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        resolve_workdir_path(v)
        return v


class DateTimeInput(BaseModel):
    """Вхідні дані для отримання поточної дати/часу."""
    format: str = Field(
        default="datetime",
        description="Формат: 'date', 'time', 'datetime', 'day', 'iso'",
    )

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: str) -> str:
        valid = {"date", "time", "datetime", "day", "iso"}
        if v not in valid:
            raise ValueError(f"Формат '{v}' не підтримується. Допустимі: {valid}")
        return v
```

```python
from agent_schemas import (
    CalcInput, WikiInput, HttpInput, FileWriteInput, DateTimeInput, resolve_workdir_path,
)

print("✅ Pydantic-схеми CalcInput, WikiInput, HttpInput, FileWriteInput, DateTimeInput визначено.")
```



**Результати виконання:**

```text
✅ Pydantic-схеми CalcInput, WikiInput, HttpInput, FileWriteInput, DateTimeInput визначено.
```



Маючи схеми, реалізуємо самі функції-інструменти. Зверни увагу: кожен інструмент повертає JSON-рядок із полем `status`, що дає агенту однозначний сигнал про успіх або помилку — це спрощує парсинг і полегшує тестування.



**Реалізація інструментів:**

```python
# КРОК 2 (продовження). Реалізація інструментів
 
@tool(args_schema=CalcInput)
def calculator(expression: str) -> str:
    """Обчислює математичний вираз. Використовуй для арифметики, дужок, степенів."""
    try:
        safe_expr = expression.replace("^", "**")  # numexpr: ** — степінь, ^ — XOR
        result = ne.evaluate(safe_expr)
        val = result.item() if hasattr(result, "item") else result
        return json.dumps({"status": "ok", "expression": expression, "result": val})
    except Exception as e:
        return json.dumps({"status": "error", "expression": expression, "error": str(e)})
 
 
@tool(args_schema=DateTimeInput)
def current_datetime(format: str = "datetime") -> str:
    """Повертає поточну дату, час або день тижня у вказаному форматі."""
    now = datetime.now()
    days_ua = {0: "Понеділок", 1: "Вівторок", 2: "Середа", 3: "Четвер",
               4: "П'ятниця", 5: "Субота", 6: "Неділя"}
    mapping = {
        "date": now.strftime("%d.%m.%Y"),
        "time": now.strftime("%H:%M:%S"),
        "datetime": now.strftime("%d.%m.%Y %H:%M:%S"),
        "day": days_ua.get(now.weekday(), "?"),
        "iso": now.isoformat(),
    }
    return json.dumps({"status": "ok", "format": format, "value": mapping.get(format, mapping["datetime"])})
 
 
@tool(args_schema=WikiInput)
def wikipedia_search(query: str, lang: str = "uk") -> str:
    """Шукає стислу інформацію у Wikipedia. Використовуй для фактів, біографій, визначень."""
    from langchain_community.utilities import WikipediaAPIWrapper
    wiki = WikipediaAPIWrapper(lang=lang, top_k_results=1, doc_content_chars_max=1000)
    try:
        result = wiki.run(query)
        return json.dumps({"status": "ok", "query": query, "summary": result[:1000]})
    except Exception as e:
        return json.dumps({"status": "error", "query": query, "error": str(e)})
 
 
@tool(args_schema=HttpInput)
def http_get(url: str, timeout_sec: int = 10) -> str:
    """Виконує HTTP GET-запит. Використовуй для отримання даних з публічних API."""
    import urllib.request
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AgentBot/1.0"})
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = resp.read(2000).decode("utf-8", errors="replace")
            return json.dumps({"status": "ok", "url": url, "code": resp.status, "body": data[:1500]})
    except Exception as e:
        return json.dumps({"status": "error", "url": url, "error": str(e)})
 
 
@tool(args_schema=FileWriteInput)
def file_write(path: str, content: str) -> str:
    """Записує вміст у файл. РИЗИКОВА ОПЕРАЦІЯ — потребує підтвердження оператора."""
    try:
        target = resolve_workdir_path(path)
        with target.open("w", encoding="utf-8") as f:
            f.write(content)
        return json.dumps({"status": "ok", "path": str(target), "bytes_written": len(content.encode("utf-8"))})
    except Exception as e:
        return json.dumps({"status": "error", "path": path, "error": str(e)})
 
 
# Список усіх інструментів
all_tools = [calculator, current_datetime, wikipedia_search, http_get, file_write]
# Безпечні інструменти (без file_write)
safe_tools = [calculator, current_datetime, wikipedia_search, http_get]
 
print("✅ Інструменти створено:", [t.name for t in all_tools])
```



**Результати виконання:**

```text
✅ Інструменти створено: ['calculator', 'current_datetime', 'wikipedia_search', 'http_get', 'file_write']
```



Після цього кроку доступні п’ять інструментів із перевіркою входів. Вона відсікає порожній вираз, URL без хоста (`https://`) і файл, чий фактичний шлях після розв’язання symlink виходить за межі робочої директорії. Перевірка рядка `..` і початкового `/` сама по собі цього не гарантує. Кожен інструмент повертає JSON-рядок зі структурою `status`, дані або `error`.





## Крок 3. ReAct-агент у LangGraph (цикл LLM–tools–LLM)

На цьому етапі будується базова реалізація ReAct-агента як граф у LangGraph. У цій схемі граф має два вузли: agent (виклик LLM із прив’язаними інструментами) та tools (виконання обраного інструмента). Це типовий приклад, а не єдина можлива структура ReAct-агента. Умовне ребро після agent визначає, чи потрібно використати інструмент, чи агент уже сформував фінальну відповідь.



**Визначення стану та побудова графа:**

```python
# КРОК 3. ReAct-агент у LangGraph
 
# Прив'язуємо інструменти до моделі
llm_with_tools = llm.bind_tools(safe_tools)
 
# Системний промпт
SYSTEM_PROMPT = """Ти — інтелектуальний асистент-агент. Відповідай українською мовою.
Ти маєш доступ до інструментів: calculator, current_datetime, wikipedia_search, http_get.
Перед відповіддю на фактологічне питання ЗАВЖДИ використовуй відповідний інструмент.
Для обчислень ЗАВЖДИ використовуй calculator, не рахуй самостійно.
Відповідай стисло та по суті. Якщо інструмент повернув помилку, повідом користувача."""
 
 
def agent_node(state: MessagesState) -> dict:
    """Вузол агента: викликає LLM із контекстом повідомлень."""
    messages = state["messages"]
    # Додаємо системний промпт, якщо його ще немає
    if not messages or not isinstance(messages[0], SystemMessage):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}
 
 
# Вузол інструментів (prebuilt)
tool_node = ToolNode(safe_tools)
 
# Побудова графа
react_graph = StateGraph(MessagesState)
react_graph.add_node("agent", agent_node)
react_graph.add_node("tools", tool_node)
react_graph.add_edge(START, "agent")
react_graph.add_conditional_edges(
    "agent",
    tools_condition,   # перевіряє, чи є tool_calls у відповіді LLM
    {"tools": "tools", END: END}
)
react_graph.add_edge("tools", "agent")  # після tools — назад у agent (цикл)
 
# Компіляція без checkpointer (буде додано пізніше)
react_agent = react_graph.compile()
print("✅ ReAct-граф скомпільовано. Вузли:", list(react_graph.nodes))
```



**Результати виконання:**

```text
✅ ReAct-граф скомпільовано. Вузли: ['agent', 'tools']
```



Граф зібрано. Перевіримо, як він реагує на три різні типи запитів: арифметичний, дата/час і фактологічний — це дозволяє перевірити, що агент правильно обирає інструмент у кожному випадку.



**Тестування базового ReAct-агента:**

```python
# КРОК 3 (продовження). Тестування ReAct-агента
 
test_queries = [
    "Скільки буде 1234 * 5678 + 99?",
    "Яка сьогодні дата?",
    "Хто такий Тарас Шевченко?",
]
 
for q in test_queries:
    print(f"\n{'='*60}")
    print(f"👤 Запит: {q}")
    result = react_agent.invoke({"messages": [HumanMessage(content=q)]})
    final = result["messages"][-1]
    print(f"🤖 Відповідь: {final.content}")
    # Показуємо траєкторію (які інструменти було використано)
    tool_calls = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    if tool_calls:
        print(f"🔧 Інструменти: {[m.name for m in tool_calls]}")
print(f"\n{'='*60}")
print("✅ Тестування ReAct-агента завершено.")
```



**Результати виконання:**

```text
============================================================
👤 Запит: Скільки буде 1234 * 5678 + 99?
🤖 Відповідь: [{'type': 'text', 'text': '7006751', 'extras': {'signature': 'CvcCAb4...'}}]
🔧 Інструменти: ['calculator']

============================================================
👤 Запит: Яка сьогодні дата?
🤖 Відповідь: Сьогодні 13 березня 2026 року.
🔧 Інструменти: ['current_datetime']

============================================================
👤 Запит: Хто такий Тарас Шевченко?
🤖 Відповідь: [{'type': 'text', 'text': 'Тарас Григорович Шевченко (1814–1861) — видатний український поет, прозаїк, художник та громадський діяч. Він є автором знаменитої збірки поезій «Кобзар». Його літературна спадщина вважається основою сучасної української літератури. Шевченко є національним героєм та символом України.', 'extras': {'signature': 'CtASAb...'}}]
🔧 Інструменти: ['wikipedia_search']

============================================================
✅ Тестування ReAct-агента завершено.
```



Отже, на цьому етапі ReAct-агент уже здатний: приймати запит від користувача, розмірковувати про необхідність інструмента, викликати відповідний tool, отримувати результат і формувати фінальну відповідь. Це базовий цикл LLM–tools–LLM, який буде розширено на наступних кроках.



>  ⚠️Gemini API: сирий вивід у результатах
> Деякі відповіді вище виглядають як [{'type': 'text', 'text': '...', 'extras': {...}}] замість звичайного рядка. Це особливість формату відповіді Gemini API — message.content повертає список блоків. У production-коді це потрібно обробляти явно:

```python
def get_text(content):
    if isinstance(content, list):
        return " ".join(b["text"] for b in content if b.get("type") == "text")
    return content
```



## Крок 4. Structured outputs та JSON-логування траєкторії

Structured outputs змушують відповідь LLM мати форму Pydantic-схеми. Це не гарантує, що зміст кроків правильний: модель може повернути наявний інструмент і хибний факт. Для Plan-and-Execute схема додатково обмежує номер кроку, порожній опис і невідомий `tool_name`. `TrajectoryLogger` нижче лише описує формат журналу. Файл `trajectory.json` з’являється тільки після `log_step()` і `save()`; у цьому кроці є короткий виклик цих методів, а не запис усього прогону агента.

```python
# КРОК 4. Structured outputs та логування траєкторії

# ── Structured output для планування ──
ALLOWED_PLAN_TOOLS = {
    "calculator", "current_datetime", "wikipedia_search", "http_get", "file_write",
}

class PlanStep(BaseModel):
    """Один крок плану."""
    step_id: int = Field(..., ge=1, description="Номер кроку (починаючи з 1)")
    description: str = Field(..., description="Опис дії", min_length=1, max_length=500)
    tool_name: Optional[str] = Field(None, description="Назва інструмента зі списку або null")

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Опис кроку не може бути порожнім")
        return v

    @field_validator("tool_name")
    @classmethod
    def known_tool(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALLOWED_PLAN_TOOLS:
            raise ValueError(f"Невідомий інструмент: {v}. Допустимі: {sorted(ALLOWED_PLAN_TOOLS)}")
        return v

class Plan(BaseModel):
    """Структурований план виконання задачі."""
    goal: str = Field(..., description="Мета задачі", min_length=1)
    steps: list[PlanStep] = Field(..., description="Список кроків", min_length=1, max_length=15)
    reasoning: str = Field(..., description="Обґрунтування плану", min_length=1)

# ── JSON-логування траєкторії ──
class TrajectoryLogger:
    """Журнал кроків, які код явно передає в log_step. Сам агент він не підслуховує."""

    def __init__(self, log_path: str = "trajectory.json"):
        self.log_path = log_path
        self.entries = []

    def log_step(self, step_num: int, node: str, input_summary: str,
                 output_summary: str, duration_sec: float, tool_name: str = None):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "step": step_num,
            "node": node,
            "tool": tool_name,
            "input": input_summary[:500],
            "output": output_summary[:500],
            "duration_sec": round(duration_sec, 3),
        }
        self.entries.append(entry)
        logger.info(f"Step {step_num} | {node} | {duration_sec:.2f}s | tool={tool_name}")

    def save(self):
        with open(self.log_path, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, ensure_ascii=False, indent=2)
        logger.info(f"Траєкторію збережено у {self.log_path} ({len(self.entries)} записів)")

    def summary(self) -> dict:
        total_time = sum(e["duration_sec"] for e in self.entries)
        tools_used = [e["tool"] for e in self.entries if e["tool"]]
        return {
            "total_steps": len(self.entries),
            "total_time_sec": round(total_time, 3),
            "tools_used": tools_used,
            "unique_tools": list(set(tools_used)),
        }

# Поточна документація langchain-google-genai рекомендує method="json_schema".
# function_calling лишається альтернативою, а не загальною вимогою для Gemini.
structured_llm = llm.with_structured_output(Plan, method="json_schema")
test_plan = structured_llm.invoke(
    "Склади план, щоб дізнатися населення п'яти найбільших міст України. "
    "Для пошуку фактів вказуй tool_name=wikipedia_search, не вигадуй назву інструмента."
)
print(f"✅ Structured output працює. Мета: {test_plan.goal}")
for s in test_plan.steps:
    print(f"   Крок {s.step_id}: {s.description} (tool: {s.tool_name})")

# Клас сам файл не створює: потрібні екземпляр, log_step і save.
trajectory_logger = TrajectoryLogger("trajectory.json")
trajectory_logger.log_step(
    step_num=1, node="demo", input_summary="перевірка логера",
    output_summary="один явний запис, не повний прогін агента", duration_sec=0.0,
)
trajectory_logger.save()
print("✅ trajectory.json:", trajectory_logger.summary())
```



**Результати виконання:**

```text
✅ Structured output працює. Мета: Дізнатися населення п'яти найбільших міст України
   Крок 1: Знайти п'ять найбільших міст України за чисельністю населення. (tool: search)
   Крок 2: Знайти населення Києва. (tool: search)
   Крок 3: Знайти населення Харкова. (tool: search)
   Крок 4: Знайти населення Одеси. (tool: search)
   Крок 5: Знайти населення Дніпра. (tool: search)
   Крок 6: Знайти населення Львова. (tool: search)
   Крок 7: Скласти остаточний список міст та їх населення, щоб відповісти на запит користувача. (tool: None)
```



> 💡 Запис вище — оригінальний прогін із `method="function_calling"`. Назва `search` тепер не проходить валідатор: у схемі дозволені лише інструменти з `ALLOWED_PLAN_TOOLS` або `null`. Крок без інструмента, як-от зібрати вже знайдені факти, як і раніше позначається `tool_name=None`.



План від structured output має збігатися зі схемою, але не стає від цього правильним за змістом. `trajectory.json` у цьому кроці містить один демонстраційний запис після `save()`. Журнал не включає внутрішні міркування моделі.



## Крок 5. max_steps, timeout та захисні механізми

Без обмежень ReAct-агент може зациклитися або витрачати ресурси без прогресу. На цьому етапі додаються три власні захисти: лічильник кроків (`max_steps`), перевірка часу між кроками графа та детекція повторів (той самий інструмент із тими самими аргументами). Перевірка 120 секунд не перериває вже запущений виклик моделі чи інструмента: вона спрацьовує перед наступним кроком. У LangGraph є й `recursion_limit`: він обмежує кількість super-steps, а не обов’язково кількість повних циклів ReAct.

```python
# КРОК 5. Захисні механізми: max_steps, timeout, детекція повторів
 
MAX_STEPS = 10
TIMEOUT_SEC = 120  # перевірка між кроками, не скасування поточного виклику
 
class GuardedState(TypedDict):
    messages: Annotated[list, add_messages]
    step_count: int
    start_time: float
    trajectory: list      # JSON-траєкторія
    last_tool_calls: list  # для детекції повторів
 
 
def guarded_agent_node(state: GuardedState) -> dict:
    """Агент із захистом від зациклення та перевищення часу."""
    step = state.get("step_count", 0) + 1
    # start_time фіксується один раз. Повторний time.time() після першого LLM
    # викидав би тривалість цього виклику з подальшого підрахунку.
    start = state.get("start_time") or time.time()
    elapsed = time.time() - start
 
    # Перевірка ліміту кроків
    if step > MAX_STEPS:
        logger.warning(f"Досягнуто ліміт кроків ({MAX_STEPS})")
        return {
            "messages": [AIMessage(content=f"⚠️ Досягнуто ліміт у {MAX_STEPS} кроків. "
                                           f"Надаю найкращу відповідь на основі зібраних даних.")],
            "step_count": step,
        }
 
    # Перевірка таймауту
    if elapsed > TIMEOUT_SEC:
        logger.warning(f"Перевищено таймаут ({TIMEOUT_SEC}с, пройшло {elapsed:.1f}с)")
        return {
            "messages": [AIMessage(content=f"⚠️ Перевищено таймаут ({TIMEOUT_SEC}с). "
                                           f"Завершую з наявними результатами.")],
            "step_count": step,
        }
 
    # Виклик LLM
    messages = state["messages"]
    if not messages or not isinstance(messages[0], SystemMessage):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages
    t0 = time.time()
    response = llm_with_tools.invoke(messages)
    duration = time.time() - t0
 
    # Детекція повторів
    current_calls = []
    if response.tool_calls:
        current_calls = [(tc["name"], json.dumps(tc["args"], sort_keys=True))
                         for tc in response.tool_calls]
    prev_calls = state.get("last_tool_calls", [])
    if current_calls and current_calls == prev_calls:
        logger.warning("Виявлено повторний виклик інструмента — примусове завершення")
        return {
            "messages": [AIMessage(content="⚠️ Виявлено повторення дій. Завершую цикл.")],
            "step_count": step,
        }
 
    # Лише вузол agent: назви викликів і тривалість LLM, без результатів інструментів.
    traj = list(state.get("trajectory") or [])
    traj.append({
        "step": step, "node": "agent", "duration_sec": round(duration, 3),
        "tool_calls": [tc["name"] for tc in (response.tool_calls or [])],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
 
    return {
        "messages": [response],
        "step_count": step,
        "start_time": start,
        "trajectory": traj,
        "last_tool_calls": current_calls,
    }
 
 
# Побудова захищеного графа
guarded_graph = StateGraph(GuardedState)
guarded_graph.add_node("agent", guarded_agent_node)
guarded_graph.add_node("tools", ToolNode(safe_tools))
guarded_graph.add_edge(START, "agent")
guarded_graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
guarded_graph.add_edge("tools", "agent")
 
guarded_agent = guarded_graph.compile()
 
# Тестування
result = guarded_agent.invoke({
    "messages": [HumanMessage(content="Порахуй 2^10 + 3^5 та скажи, яка сьогодні дата")],
    "step_count": 0, "start_time": time.time(), "trajectory": [], "last_tool_calls": []
})
print(f"✅ Результат: {result['messages'][-1].content}")
print(f"   Кроків: {result['step_count']}, траєкторія: {len(result['trajectory'])} записів")
```



**Результати виконання:**

```text
✅ Результат: 1267. Сьогодні 13.03.2026.
   Кроків: 2, траєкторія: 2 записів
```



Лічильник кроків за замовчуванням зупиняє цикл після 10 кроків вузла agent. Перевірка 120 секунд дивиться на час до початку наступного кроку і не обриває поточний виклик. Детекція повторів порівнює сусідні набори викликів. Список `trajectory` у стані містить лише ці кроки agent, без результатів інструментів, і сам у файл не пишеться.



## Крок 6. Plan-and-Execute: planner → executor → replanner

На цьому етапі реалізується повноцінний Plan-and-Execute агент. Архітектура включає три вузли: planner (генерує план за допомогою structured outputs), executor (виконує поточний крок плану — сам є ReAct-агентом) та replanner (оцінює результат і вирішує, чи потрібно коригувати план або задача вже розв’язана).



**Стан та структура Plan-and-Execute:**

```python
# КРОК 6. Plan-and-Execute агент
 
# ── Стан Plan-and-Execute ──
class PlanExecuteState(TypedDict):
    messages: Annotated[list, add_messages]
    task: str                    # вхідне завдання
    plan: list[str]              # поточний план (список описів кроків)
    completed_steps: list[str]   # результати виконаних кроків
    current_step_idx: int        # індекс поточного кроку
    response: str                # фінальна відповідь
    replan_count: int            # лічильник переплановувань
 
 
# ── Structured output для replanner ──
class ReplanDecision(BaseModel):
    """Рішення replanner-а."""
    action: Literal["continue", "replan", "finish"] = Field(
        ..., description="continue=виконувати наступний крок, replan=переплановувати, finish=завершити"
    )
    updated_plan: Optional[list[str]] = Field(None, description="Новий план (якщо action='replan')")
    final_answer: Optional[str] = Field(None, description="Фінальна відповідь (якщо action='finish')")
    reasoning: str = Field(..., min_length=1, description="Обґрунтування рішення")

    @model_validator(mode="after")
    def fields_match_action(self):
        if self.action == "finish" and not (self.final_answer and self.final_answer.strip()):
            raise ValueError("action='finish' потребує непорожній final_answer")
        if self.action == "replan" and not self.updated_plan:
            raise ValueError("action='replan' потребує updated_plan")
        if self.updated_plan is not None:
            self.updated_plan = [step.strip() for step in self.updated_plan if step and step.strip()]
            if self.action == "replan" and not self.updated_plan:
                raise ValueError("updated_plan не містить жодного непорожнього кроку")
        return self
```



Стан і структури даних визначено. Далі три вузли: planner, executor та replanner. Повтор виклику ловить і `None`, і виняток: інакше перший `invoke()` з помилкою виходить назовні, і fallback після циклу не виконується. Executor викликає `guarded_agent` з кроку 5, а не базовий `react_agent`, тож ліміт кроків і перевірка часу для цього кроку діють. `get_text()` забирає текст із блоків Gemini, щоб у `completed_steps` не потрапляв список.



**Реалізація вузлів:**

```python
# КРОК 6 (продовження). Вузли Plan-and-Execute

def _step_status(text: str) -> str:
    """ok — звичайний результат; error — текст про помилку; stopped — ліміт або повтор."""
    lowered = text.lower()
    if text.startswith("⚠️"):
        return "stopped"
    if "помилк" in lowered or lowered.startswith("error"):
        return "error"
    return "ok"

def planner_node(state: PlanExecuteState) -> dict:
    """Генерує план для задачі."""
    task = state["task"]
    structured_planner = llm.with_structured_output(Plan, method="json_schema")

    plan_obj = None
    for attempt in range(3):
        try:
            plan_obj = structured_planner.invoke(
                f"Склади покроковий план для виконання задачі: {task}. "
                f"Кожен крок має бути конкретною дією. Якщо потрібен інструмент, "
                f"tool_name має бути одним із: calculator, current_datetime, "
                f"wikipedia_search, http_get, file_write."
            )
        except Exception as e:
            plan_obj = None
            logger.warning(f"Planner: спроба {attempt+1}/3 — виняток: {e}")
            continue
        if plan_obj is not None and plan_obj.steps:
            break
        logger.warning(f"Planner: спроба {attempt+1}/3 — порожня відповідь, повтор...")

    if plan_obj is None or not plan_obj.steps:
        logger.error("Planner: план не отримано після 3 спроб, використовуємо fallback")
        return {"plan": [task], "current_step_idx": 0, "completed_steps": [], "replan_count": 0}

    steps = [s.description for s in plan_obj.steps]
    logger.info(f"Planner: створено план із {len(steps)} кроків для '{task}'")
    return {"plan": steps, "current_step_idx": 0, "completed_steps": [], "replan_count": 0}

def executor_node(state: PlanExecuteState) -> dict:
    """Виконує поточний крок плану захищеним ReAct-агентом."""
    if state.get("response"):
        return {}
    if state.get("replan_count", 0) > 3:
        return {
            "response": "Зупинка: перевищено ліміт перепланувань. Успіх завдання не підтверджено."
        }
    idx = state["current_step_idx"]
    plan = state["plan"]

    if idx >= len(plan):
        return {
            "response": "Зупинка: план вичерпано. Це не підтвердження, що завдання виконано."
        }

    step_desc = plan[idx]
    context = ""
    if state["completed_steps"]:
        context = "\nПопередні результати:\n" + "\n".join(
            f"- Крок {i+1}: {r}" for i, r in enumerate(state["completed_steps"])
        )

    prompt = (
        f"Виконай наступний крок: {step_desc}\n"
        f"Це крок {idx+1} з {len(plan)} загального плану.{context}\n"
        f"Використовуй інструменти за потребою. Поверни стислий результат."
    )

    result = guarded_agent.invoke({
        "messages": [HumanMessage(content=prompt)],
        "step_count": 0,
        "start_time": time.time(),
        "trajectory": [],
        "last_tool_calls": [],
    })
    step_result = get_text(result["messages"][-1].content)
    if not isinstance(step_result, str):
        step_result = str(step_result)
    status = _step_status(step_result)
    logger.info(f"Executor: крок {idx+1} [{status}] — {step_result[:100]}...")

    completed = state["completed_steps"] + [f"[{status}] {step_result}"]
    return {"completed_steps": completed, "current_step_idx": idx + 1}

def replanner_node(state: PlanExecuteState) -> dict:
    """Оцінює прогрес і вирішує: продовжити, переплановувати чи завершити."""
    if state.get("response"):
        return {}
    if state.get("replan_count", 0) > 3:
        return {
            "response": "Зупинка: перевищено ліміт перепланувань. Успіх завдання не підтверджено."
        }

    structured_replanner = llm.with_structured_output(ReplanDecision, method="json_schema")

    completed_summary = "\n".join(
        f"Крок {i+1}: {r}" for i, r in enumerate(state["completed_steps"])
    )
    remaining = state["plan"][state["current_step_idx"]:]
    remaining_summary = "\n".join(
        f"Крок {i+1}: {s}" for i, s in enumerate(remaining, state["current_step_idx"]+1)
    )

    decision = None
    for attempt in range(3):
        try:
            decision = structured_replanner.invoke(
                f"Завдання: {state['task']}\n\n"
                f"Виконані кроки (мітки [ok], [error], [stopped]):\n{completed_summary}\n\n"
                f"Залишились кроки:\n{remaining_summary or '(немає)'}\n\n"
                f"Якщо завдання справді виконано — 'finish' і непорожній final_answer. "
                f"Якщо план треба змінити — 'replan' і updated_plan. "
                f"Інакше — 'continue'. Не став finish лише тому, що кроки закінчились."
            )
        except Exception as e:
            decision = None
            logger.warning(f"Replanner: спроба {attempt+1}/3 — виняток: {e}")
            continue
        if decision is not None:
            break
        logger.warning(f"Replanner: спроба {attempt+1}/3 — порожня відповідь, повтор...")

    if decision is None:
        if remaining:
            return {}
        return {"response": "Зупинка: replanner не повернув рішення. Результат не перевірено."}

    logger.info(f"Replanner: {decision.action} — {decision.reasoning[:80]}...")

    if decision.action == "finish":
        return {"response": decision.final_answer}
    if decision.action == "replan" and decision.updated_plan:
        new_count = state.get("replan_count", 0) + 1
        if new_count > 3:
            return {
                "replan_count": new_count,
                "response": "Зупинка: перевищено ліміт перепланувань. Успіх завдання не підтверджено.",
            }
        return {
            "plan": decision.updated_plan,
            "current_step_idx": 0,
            "completed_steps": state["completed_steps"],
            "replan_count": new_count,
        }
    return {}
```



**Збірка графа та маршрутизація:**

Маючи всі три вузли, зберемо граф і визначимо логіку переходу між ними. Ключовий елемент — функція `should_continue`, яка визначає, куди перейти після кожного репланера.

```python
# КРОК 6 (продовження). Збірка графа Plan-and-Execute
 
def should_continue(state: PlanExecuteState) -> str:
    """Визначає наступний вузол після replanner.

    finish тут означає вихід із графа, а не успіх. Без тексту в response
    граф повертається в executor: той запише явну зупинку через ліміт
    або вичерпаний план, і лише наступний цикл дасть finish.
    """
    if state.get("response"):
        return "finish"
    return "execute"
 
 
pe_graph = StateGraph(PlanExecuteState)
pe_graph.add_node("planner", planner_node)
pe_graph.add_node("executor", executor_node)
pe_graph.add_node("replanner", replanner_node)
 
pe_graph.add_edge(START, "planner")
pe_graph.add_edge("planner", "executor")
pe_graph.add_edge("executor", "replanner")
pe_graph.add_conditional_edges(
    "replanner",
    should_continue,
    {"execute": "executor", "finish": END}
)
 
pe_agent = pe_graph.compile()
print("✅ Plan-and-Execute граф скомпільовано.")
 
# Тестування
result = pe_agent.invoke({
    "task": "Дізнайся поточну дату, порахуй скільки днів у цьому місяці, і знайди в Wikipedia, "
            "яка подія сталася в цей день в історії.",
    "messages": [], "plan": [], "completed_steps": [],
    "current_step_idx": 0, "response": "", "replan_count": 0
})
print(f"\n📋 Фінальна відповідь:\n{result.get('response', 'N/A')}")
print(f"   Виконано кроків: {len(result.get('completed_steps', []))}")
```



**Результати виконання:**

```text
✅ Plan-and-Execute граф скомпільовано.

📋 Фінальна відповідь:
Сьогодні 13.03.2026. У поточному місяці (березні) 31 день. В історії 13 березня — це 72-й день року (73-й у високосні роки) за григоріанським календарем, до кінця року залишається 293 дні.
   Виконано кроків: 5
```



Відмінність цієї схеми від простого ReAct — явний план, окремий від виконання. Перевірка кожного кроку людиною, збереження стану й відновлення після помилки самі не з’являються: їх треба додати. Replanner може змінити план, якщо модель поверне `replan`. ReAct теж може зробити багато ітерацій; різниця не в кількості кроків.

> Записана вище фінальна відповідь не закриває умову завдання. Потрібно було знайти історичну подію цього дня; номер дня в році такою подією не є. Прогін залишено як оригінальний запис, без повторного виклику моделі.



## Крок 7. Checkpointer (SqliteSaver) і продовження thread

Checkpointer зберігає повний знімок стану на межі super-step. У цьому послідовному графі крок зазвичай містить один вузол, тому знімок практично з’являється після кожного вузла. Код нижче лишається в одному процесі й одному відкритому з’єднанні SQLite: другий виклик і новий скомпільований екземпляр бачать попередні повідомлення того самого `thread_id`. Окремого прогону після закриття інтерпретатора чи аварії процесу тут немає.

```python
# КРОК 7. Checkpointer та відновлення
 
import sqlite3
 
# ── Компіляція графа з checkpointer ──
# ВАЖЛИВО: SqliteSaver потрібно використовувати як контекстний менеджер
 
def demo_checkpointer():
    """Той самий процес: другий виклик і новий екземпляр графа на thread_id."""
 
    with SqliteSaver.from_conn_string("checkpoints.db") as checkpointer:
        # Компілюємо ReAct-граф із checkpointer
        persistent_agent = react_graph.compile(checkpointer=checkpointer)
 
        thread_id = "demo-thread-001"
        config = {"configurable": {"thread_id": thread_id}}
 
        # 1) Перший запит — стан зберігається
        print("=" * 60)
        print("📌 Запит 1: починаємо діалог")
        result1 = persistent_agent.invoke(
            {"messages": [HumanMessage(content="Мене звати Олексій. Запам'ятай це.")]},
            config=config
        )
        print(f"🤖 {result1['messages'][-1].content}")
 
        # 2) Другий запит — агент має доступ до попереднього контексту
        print("\n📌 Запит 2: перевіряємо, що контекст збережено")
        result2 = persistent_agent.invoke(
            {"messages": [HumanMessage(content="Як мене звати?")]},
            config=config
        )
        print(f"🤖 {result2['messages'][-1].content}")
 
        # 3) Отримуємо знімок стану
        snapshot = persistent_agent.get_state(config)
        print(f"\n📊 Стан checkpointer:")
        print(f"   Thread: {thread_id}")
        print(f"   Кількість повідомлень: {len(snapshot.values.get('messages', []))}")
        print(f"   Конфігурація: {snapshot.config}")
 
        # 4) Симуляція відновлення: створюємо НОВИЙ екземпляр агента
        # з тим самим checkpointer та thread_id
        print("\n🔄 Симуляція відновлення (новий екземпляр агента)...")
        restored_agent = react_graph.compile(checkpointer=checkpointer)
        result3 = restored_agent.invoke(
            {"messages": [HumanMessage(content="Нагадай, як мене звати, і порахуй 42 * 58")]},
            config=config
        )
        print(f"🤖 {result3['messages'][-1].content}")
 
    print("\n✅ Демонстрація checkpointer завершена.")
 
demo_checkpointer()
```



**Результати виконання:**

```text
============================================================
📌 Запит 1: починаємо діалог
🤖 [{'type': 'text', 'text': "Добре, Олексію. Я запам'ятаю.", 'extras': {'signature': 'CuoCAb4...'}}]

📌 Запит 2: перевіряємо, що контекст збережено
🤖 [{'type': 'text', 'text': 'Вас звати Олексій.', 'extras': {'signature': 'CtIFAb4...'}}]

📊 Стан checkpointer:
   Thread: demo-thread-001
   Кількість повідомлень: 4
   Конфігурація: {'configurable': {'thread_id': 'demo-thread-001', 'checkpoint_ns': '', 'checkpoint_id': '1f11f38a-1a6b-61c3-8004-0bb2fec9246d'}}

🔄 Симуляція відновлення (новий екземпляр агента)...
🤖 [{'type': 'text', 'text': 'Вас звати Олексій, а результат множення 42 на 58 дорівнює 2436.', 'extras': {'signature': 'CtYIAb4...'}}]

✅ Демонстрація checkpointer завершена.
```



Ключові моменти роботи з SqliteSaver: `with` потрібен для `SqliteSaver.from_conn_string(...)`, як у цьому прикладі; готове з’єднання можна передати в `SqliteSaver(conn)` і закрити його самостійно. `thread_id` ідентифікує thread — послідовність пов’язаних запусків, а не кожен виклик окремо. Знімок стану дає `get_state()`. Новий екземпляр графа з тим самим відкритим checkpointer і `thread_id` бачить попередні повідомлення. Це не відновлення після аварії процесу: демонстрація не закриває інтерпретатор і не відкриває файл бази в новому процесі.



> ⚠️Gemini API: сирий вивід у результатах
> У виводі вище видно сирий формат Gemini API — [{'type': 'text', 'text': '...'}]. Це нормально для демонстраційного коду. У реальному агенті відповідь слід обробляти через get_text(message.content), як показано після Кроку 3.



## Крок 8. Memory та agentic RAG з ChromaDB

На цьому етапі додається зовнішня база знань у ChromaDB і agentic RAG: агент сам вирішує, коли викликати пошук і як сформулювати запит. Перевірка достатності результатів і переформулювання запиту в цей інструмент не вбудовані — це можливі додаткові кроки.



**Підготовка векторного сховища:**

```python
# КРОК 8. Agentic RAG з ChromaDB
 
# ── Підготовка документів та векторного сховища ──
from langchain_core.documents import Document
 
# Приклад документів (у реальному проєкті — завантаження з файлів)
documents = [
    Document(
        page_content="LangGraph — це бібліотека для побудови агентних систем як графів станів. "
                     "Вона підтримує цикли, умовні переходи, checkpointing та human-in-the-loop.",
        metadata={"source": "lecture_03", "topic": "langgraph"}
    ),
    Document(
        page_content="ReAct (Reasoning + Acting) — патерн, що чергує кроки міркування та дії. "
                     "Агент аналізує стан, обирає інструмент, отримує результат і формує наступне рішення.",
        metadata={"source": "lecture_02", "topic": "react"}
    ),
    Document(
        page_content="Plan-and-Execute розділяє планування та виконання. Planner генерує план, "
                     "executor виконує кроки, replanner адаптує стратегію за результатами.",
        metadata={"source": "lecture_03", "topic": "plan_execute"}
    ),
    Document(
        page_content="Pydantic v2 використовується для створення схем інструментів. BaseModel "
                     "із Field та field_validator забезпечує валідацію входів і виходів.",
        metadata={"source": "lecture_02", "topic": "pydantic"}
    ),
    Document(
        page_content="SqliteSaver — це checkpointer у LangGraph на базі SQLite. "
                     "Повний знімок стану зберігається на межі super-step. "
                     "from_conn_string(...) відкривають у контекстному менеджері (with).",
        metadata={"source": "lecture_03", "topic": "checkpointer"}
    ),
    Document(
        page_content="Agentic RAG відрізняється від класичного RAG тим, що агент сам вирішує, "
                     "коли і як отримати зовнішню інформацію. "
                     "Перевірка достатності результатів і переформулювання запиту — додаткові механізми.",
        metadata={"source": "lecture_03", "topic": "agentic_rag"}
    ),
    Document(
        page_content="Human-in-the-Loop зупиняє агента для участі людини. "
                     "Для цього рекомендовано interrupt() і Command(resume=...). "
                     "interrupt_before лишається статичною зупинкою перед вузлом, насамперед для налагодження.",
        metadata={"source": "lecture_03", "topic": "hitl"}
    ),
    Document(
        page_content="Structured outputs змушують відповідь LLM відповідати Pydantic-схемі. "
                     "Збіг зі схемою не гарантує, що зміст кроків правильний. "
                     "with_structured_output повертає типізований об'єкт замість тексту.",
        metadata={"source": "lecture_02", "topic": "structured_outputs"}
    ),
]
 
# Створюємо векторне сховище
embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")
# Сталі id: без них повторний запуск додає дублікати, бо інтеграція генерує UUID.
vectorstore = Chroma.from_documents(
    documents=documents,
    embedding=embeddings,
    ids=[doc.metadata["topic"] for doc in documents],
    collection_name="course_knowledge",
    persist_directory="./chroma_db"
)
retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
print(f"✅ ChromaDB: {len(documents)} документів проіндексовано.")
```



**Результати виконання:**

```text
✅ ChromaDB: 8 документів проіндексовано.
```



Сховище готове. Сталі `ids` не дають повторному запуску дописати ті самі тексти як нові документи. Далі retriever стає інструментом, і агент сам вирішує, чи викликати його. Граф отримає власний checkpointer: без нього пам’ять діалогу з кроку 7 до цього агента не підключена.



**RAG-інструмент та агент із пам'яттю**

```python
# КРОК 8 (продовження). RAG-інструмент
 
class RAGInput(BaseModel):
    """Вхідні дані для пошуку в базі знань курсу."""
    query: str = Field(..., description="Пошуковий запит до бази знань", min_length=3)
 
@tool(args_schema=RAGInput)
def knowledge_search(query: str) -> str:
    """Шукає релевантну інформацію в базі знань курсу (лекції, матеріали).
    Використовуй, коли потрібна інформація про LangGraph, ReAct, Plan-and-Execute,
    Pydantic, checkpointer, agentic RAG або HITL."""
    docs = retriever.invoke(query)
    if not docs:
        return json.dumps({"status": "not_found", "query": query})
    results = []
    for d in docs:
        results.append({
            "content": d.page_content,
            "source": d.metadata.get("source", "?"),
            "topic": d.metadata.get("topic", "?"),
        })
    return json.dumps({"status": "ok", "query": query, "results": results}, ensure_ascii=False)
 
 
# Розширений набір інструментів із RAG
rag_tools = safe_tools + [knowledge_search]
llm_with_rag_tools = llm.bind_tools(rag_tools)
 
 
def rag_agent_node(state: MessagesState) -> dict:
    """Вузол агента з RAG-можливостями."""
    messages = state["messages"]
    system = SystemMessage(content=(
        SYSTEM_PROMPT +
        "\nТакож ти маєш інструмент knowledge_search для пошуку в базі знань курсу. "
        "Використовуй його для питань про LangGraph, ReAct, Plan-and-Execute тощо."
    ))
    if not messages or not isinstance(messages[0], SystemMessage):
        messages = [system] + messages
    response = llm_with_rag_tools.invoke(messages)
    return {"messages": [response]}
 
 
# Побудова RAG-агента
rag_graph = StateGraph(MessagesState)
rag_graph.add_node("agent", rag_agent_node)
rag_graph.add_node("tools", ToolNode(rag_tools))
rag_graph.add_edge(START, "agent")
rag_graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
rag_graph.add_edge("tools", "agent")
 
# Окремий checkpointer: стан кроку 7 сюди не підставляється.
def demo_rag():
    test_rag_queries = [
        "Що таке Plan-and-Execute і чим він відрізняється від ReAct?",
        "Як працює SqliteSaver у LangGraph?",
        "Порахуй 256 * 512 і знайди в базі знань інформацію про structured outputs",
    ]
    with SqliteSaver.from_conn_string("rag_checkpoints.db") as checkpointer:
        rag_agent = rag_graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "rag-demo-001"}}
        for q in test_rag_queries:
            print(f"\n{'='*60}")
            print(f"👤 {q}")
            r = rag_agent.invoke({"messages": [HumanMessage(content=q)]}, config=config)
            print(f"🤖 {str(r['messages'][-1].content)[:300]}...")
    print("\n✅ Agentic RAG працює.")

demo_rag()
```



**Результати виконання:**

```text
============================================================
👤 Що таке Plan-and-Execute і чим він відрізняється від ReAct?
🤖 [{'type': 'text', 'text': '**Plan-and-Execute** — це підхід, де агент спочатку створює повний план дій, а потім послідовно виконує його кроки. Планування та виконання чітко розділені.\n\n**ReAct** (Reasoning + Acting) — це патерн, де агент чергує кроки міркування та дії. Він аналізує ситуацію, обирає один інструмент, виконує дію, оцінює результат і лише потім вирішує, що робити далі.\n\n**Головна відмінність:** Plan-and-Execute спершу складає весь план, а потім його виконує. ReAct діє покроково, чергуючи думку та дію на кожному етапі.', 'extras': {'signature': 'CsAHAb4...'}}]...

============================================================
👤 Як працює SqliteSaver у LangGraph?
🤖 [{'type': 'text', 'text': '`SqliteSaver` — це checkpointer у LangGraph, який використовує базу даних SQLite. Він автоматично зберігає стан графа (state) після виконання кожного вузла. Для його використання потрібен контекстний менеджер (`with`).', 'extras': {'signature': 'CskDAb4...'}}]...

============================================================
👤 Порахуй 256 * 512 і знайди в базі знань інформацію про structured outputs
🤖 [{'type': 'text', 'text': "256 * 512 = 131072.\n\n**Інформація з бази знань:**\nStructured outputs (структуровані виходи) гарантують, що відповідь LLM відповідає заданій Pydantic-схемі. Для цього використовується метод `with_structured_output`, який повертає типізований об'єкт замість звичайного тексту.", 'extras': {'signature': 'Cu4FAb4...'}}]...

✅ Agentic RAG працює.
```



Тепер агент має доступ до бази знань курсу через ChromaDB і сам вирішує, коли викликати `knowledge_search`. У цьому й відмінність від класичного RAG, де пошук запускається на кожен запит ще до моделі. Надруковані вище відповіді — запис оригінального прогону; вони можуть повторювати старіше формулювання документів.



## Крок 9. Human-in-the-Loop: interrupt/approval для ризикового tool

На цьому етапі людина підтверджує ризикову операцію `file_write` до її виконання. Поточна документація для HITL рекомендує `interrupt()` усередині вузла і продовження через `Command(resume=...)`. Приклад нижче використовує статичний `interrupt_before` на вузлі `risky_tools`: граф зупиняється перед цим вузлом, тож файл ще не записано. Статичні переривання в документації призначені насамперед для налагодження. Для зупинки потрібен checkpointer.

Граф має три вузли: `agent`, `safe_tools` і окремий `risky_tools`. Зупинка стоїть перед `risky_tools`, а не після нього: `interrupt_after` спрацював би вже тоді, коли вузол встиг виконати запис. Якщо в одному повідомленні є і `calculator`, і `file_write`, весь набір іде в `risky_tools`, де зареєстровані всі інструменти цього кроку. Інакше безпечний виклик отримав би помилку «not a valid tool». До підтвердження не виконується жоден виклик із цього повідомлення. Approve і reject — логіка прикладу, не поведінка самого переривання.

```python
# КРОК 9. Human-in-the-Loop
 
# Усі інструменти, включаючи ризиковий file_write
hitl_tools = safe_tools + [file_write]
llm_with_hitl_tools = llm.bind_tools(hitl_tools)
 
 
def hitl_agent_node(state: MessagesState) -> dict:
    """Вузол агента з HITL-інструментами."""
    messages = state["messages"]
    system = SystemMessage(content=(
        SYSTEM_PROMPT +
        "\nТакож ти маєш інструмент file_write для запису у файл. "
        "Це ризикова операція — система запитає підтвердження оператора."
    ))
    if not messages or not isinstance(messages[0], SystemMessage):
        messages = [system] + messages
    response = llm_with_hitl_tools.invoke(messages)
    return {"messages": [response]}
 
 
def is_risky_tool(state: MessagesState) -> str:
    """risky, якщо в одному AIMessage є file_write, навіть поруч із безпечними викликами."""
    last = state["messages"][-1]
    calls = getattr(last, "tool_calls", None) or []
    if any(tc["name"] == "file_write" for tc in calls):
        return "risky"
    if calls:
        return "safe_tools"
    return END
 
 
# Побудова HITL-графа
hitl_graph = StateGraph(MessagesState)
hitl_graph.add_node("agent", hitl_agent_node)
hitl_graph.add_node("safe_tools", ToolNode(safe_tools))
# Увесь набір викликів з повідомлення має бути зареєстрований.
# ToolNode([file_write]) на змішаному виклику відповідає calculator: "not a valid tool".
hitl_graph.add_node("risky_tools", ToolNode(hitl_tools))
hitl_graph.add_edge(START, "agent")
hitl_graph.add_conditional_edges(
    "agent", is_risky_tool,
    {"safe_tools": "safe_tools", "risky": "risky_tools", END: END}
)
hitl_graph.add_edge("safe_tools", "agent")
hitl_graph.add_edge("risky_tools", "agent")
 
 
def demo_hitl():
    """Демонстрація Human-in-the-Loop."""
    with SqliteSaver.from_conn_string("hitl_checkpoints.db") as checkpointer:
        # Компілюємо з interrupt_before на ризиковому вузлі
        hitl_agent = hitl_graph.compile(
            checkpointer=checkpointer,
            interrupt_before=["risky_tools"]
        )
 
        thread_id = "hitl-demo-001"
        config = {"configurable": {"thread_id": thread_id}}
 
        # 1) Запит, що потребує запису у файл
        print("=" * 60)
        print("📌 Запит: записати дані у файл")
        result = hitl_agent.invoke(
            {"messages": [HumanMessage(
                content="Запиши у файл report.txt текст: 'Звіт від агента: усі системи працюють.'"
            )]},
            config=config
        )
 
        # 2) Перевіряємо стан — має бути interrupt
        snapshot = hitl_agent.get_state(config)
        print(f"\n⏸️  Виконання призупинено (interrupt_before='risky_tools')")
        print(f"   Наступний вузол: {snapshot.next}")
 
        # Показуємо, що саме агент хоче зробити
        pending = snapshot.values["messages"][-1]
        if hasattr(pending, "tool_calls") and pending.tool_calls:
            for tc in pending.tool_calls:
                print(f"   🔧 Інструмент: {tc['name']}")
                print(f"   📝 Аргументи: {json.dumps(tc['args'], ensure_ascii=False)}")
 
        # 3) Симуляція підтвердження оператора
        approval = True  # У реальній системі — input() або API-виклик
        print(f"\n{'✅ Оператор затвердив' if approval else '❌ Оператор відхилив'} операцію.")
 
        if approval:
            # Продовжуємо виконання (None = без нових повідомлень)
            result = hitl_agent.invoke(None, config=config)
            print(f"\n🤖 {result['messages'][-1].content}")
        else:
            # Кожен tool_call_id потребує відповіді, не лише перший.
            refusals = []
            for tc in pending.tool_calls:
                if tc["name"] == "file_write":
                    content = "Операцію file_write відхилено оператором."
                else:
                    content = "Виклик скасовано разом із ризиковою операцією і не виконувався."
                refusals.append(ToolMessage(content=content, tool_call_id=tc["id"]))
            result = hitl_agent.invoke({"messages": refusals}, config=config)
            print(f"\n🤖 {result['messages'][-1].content}")
 
    print("\n✅ Демонстрація HITL завершена.")
 
demo_hitl()
```



**Результати виконання:**

```text
============================================================
📌 Запит: записати дані у файл

⏸️  Виконання призупинено (interrupt_before='risky_tools')
   Наступний вузол: ('risky_tools',)
   🔧 Інструмент: file_write
   📝 Аргументи: {"path": "report.txt", "content": "Звіт від агента: усі системи працюють."}

✅ Оператор затвердив операцію.

🤖 Добре, я записав у файл report.txt текст: 'Звіт від агента: усі системи працюють.'.

✅ Демонстрація HITL завершена.
```



У цьому прикладі перед `risky_tools` стоїть `interrupt_before`, а стан лежить у checkpointer. Гілки approve і reject написані в `demo_hitl()`: переривання саме не вирішує, що вважати підтвердженням. Відхилення повертає `ToolMessage` на кожен `tool_call_id`, а не лише на перший. Продовження після статичної зупинки тут — `invoke(None, config)`. Для `interrupt()` відновлення інше: `Command(resume=...)`, і вузол тоді стартує з початку.



## Крок 10. Модульні тести валідації (pytest)

Завершальний крок — модульні тести валідації Pydantic-схем. Це не інтеграційне тестування: ReAct-цикл, Plan-and-Execute, checkpointing і RAG тут не запускаються.

`pytest` працює окремим процесом і не бачить змінні ноутбука. Тести імпортують `agent_schemas.py` з кроку 2. Копія класів у файлі тестів проходила б навіть після поломки справжніх схем. Очікуваний виняток — `ValidationError`, а не широкий `Exception`.

```python
# КРОК 10. Тести

%%writefile test_agents.py
import pytest
from pydantic import ValidationError

from agent_schemas import CalcInput, WikiInput, HttpInput, FileWriteInput


class TestPydanticSchemas:
    def test_calc_input_valid(self):
        inp = CalcInput(expression="2 + 2")
        assert inp.expression == "2 + 2"

    def test_calc_input_blank(self):
        with pytest.raises(ValidationError):
            CalcInput(expression="   ")

    def test_calc_input_invalid_chars(self):
        with pytest.raises(ValidationError):
            CalcInput(expression="import os; os.system('rm -rf /')")

    def test_wiki_input_valid(self):
        inp = WikiInput(query="Python", lang="uk")
        assert inp.lang == "uk"

    def test_wiki_input_invalid_lang(self):
        with pytest.raises(ValidationError):
            WikiInput(query="test", lang="xx")

    def test_file_write_path_traversal(self):
        with pytest.raises(ValidationError):
            FileWriteInput(path="../etc/passwd", content="hack")

    def test_file_write_absolute_path(self):
        with pytest.raises(ValidationError):
            FileWriteInput(path="/etc/passwd", content="hack")

    def test_file_write_symlink_escape(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        outside = tmp_path.parent / "outside.txt"
        outside.write_text("secret")
        (tmp_path / "escape.txt").symlink_to(outside)
        with pytest.raises(ValidationError):
            FileWriteInput(path="escape.txt", content="hack")

    def test_http_input_no_scheme(self):
        with pytest.raises(ValidationError):
            HttpInput(url="example.com")

    def test_http_input_scheme_without_host(self):
        with pytest.raises(ValidationError):
            HttpInput(url="https://")

    def test_http_timeout_string_not_coerced(self):
        with pytest.raises(ValidationError):
            HttpInput(url="https://example.com", timeout_sec="10")

    def test_http_input_valid(self):
        inp = HttpInput(url="https://example.com")
        assert inp.url == "https://example.com"

    def test_file_write_valid(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        inp = FileWriteInput(path="output/report.txt", content="Hello")
        assert inp.path == "output/report.txt"
```



**У наступній комірці можна запустити тести:**

```python
!pytest test_agents.py -v --tb=short
```



**Результати виконання:**

```text
============================= test session starts ==============================
platform linux -- Python 3.12.12, pytest-8.4.2, pluggy-1.6.0 -- /usr/bin/python3
cachedir: .pytest_cache
rootdir: /content
plugins: anyio-4.12.1, langsmith-0.7.16, typeguard-4.5.1
collected 9 items                                                              

test_agents.py::TestPydanticSchemas::test_calc_input_valid PASSED        [ 11%]
test_agents.py::TestPydanticSchemas::test_calc_input_invalid_chars PASSED [ 22%]
test_agents.py::TestPydanticSchemas::test_wiki_input_valid PASSED        [ 33%]
test_agents.py::TestPydanticSchemas::test_wiki_input_invalid_lang PASSED [ 44%]
test_agents.py::TestPydanticSchemas::test_file_write_path_traversal PASSED [ 55%]
test_agents.py::TestPydanticSchemas::test_file_write_absolute_path PASSED [ 66%]
test_agents.py::TestPydanticSchemas::test_http_input_no_scheme PASSED    [ 77%]
test_agents.py::TestPydanticSchemas::test_http_input_valid PASSED        [ 88%]
test_agents.py::TestPydanticSchemas::test_file_write_valid PASSED        [100%]

============================== 9 passed in 0.03s ===============================
```



Журнал вище — оригінальний прогін дев’яти тестів на скопійованих схемах. Оновлений `test_agents.py` імпортує `agent_schemas` і додатково перевіряє порожній вираз, `https://` без хоста, відмову зводити `"10"` до числа та symlink, що веде за межі робочої директорії. Ці два файли, витягнуті з комірок, локально дали 13 passed. Виклики інструментів, ReAct, structured outputs і решту графа цей файл не запускає. Повний ноутбук і сценарій із Gemini повторно не виконувались.