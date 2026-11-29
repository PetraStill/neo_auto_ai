# ReAct патерн — в деталях

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52488416)  
Дата збереження — 2026-11-28

ReAct (Reasoning + Acting) — підхід, який Yao та співавтори запропонували у препринті 2022 року. Модель генерує текстові міркування й дії, а зворотний зв’язок із середовища допомагає їй коригувати наступні кроки. У задачах, де потрібен пошук фактів, автори чергували думки й дії. У задачах із довгими послідовностями дій міркування могли з’являтися лише в окремих місцях. Спосіб завершення залежав від задачі. Наприклад, у задачах відповідей на запитання було передбачено дію `Finish[answer]`. [Yao та ін. — ReAct, §§2–4](https://arxiv.org/html/2210.03629)

## **Три компоненти циклу**

<div id="ahnlw">

| Компонент | У статті ReAct | У прикладі LangGraph |
| --- | --- | --- |
| **Thought (міркування)** | Текстовий крок для планування, пояснення або перегляду рішення. | Граф маршрутизує за повідомленнями й доступними полями. Публічний текст міркувань для цього не потрібен. |
| **Action (дія)** | Модель генерує дію з набору, доступного в середовищі. | Модель пропонує виклик у `AIMessage.tool_calls`. Застосунок запускає інструмент через `ToolNode`. |
| **Observation (спостереження)** | Середовище повертає дані, які модель враховує далі. | Для звичайного інструмента `ToolNode` повертає `ToolMessage` з результатом та ідентифікатором виклику. |

</div>

Деякі інтеграції окремо повертають блоки reasoning. Наприклад, Anthropic описує міркування між викликами інструментів і підсумовані блоки thinking. Доступність і форма цих блоків залежать від моделі й режиму. У наведеному графі достатньо спостерігати запити на виклик та результати. [Anthropic — Extended thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking)

## **Принципова різниця між ReAct та Chain-of-Thought**

<div id="ci0mz">

| Аспект | Chain-of-Thought у статті Wei та ін. | ReAct у статті Yao та ін. |
| --- | --- | --- |
| **Проміжні кроки** | Демонстрації спонукають модель генерувати проміжні міркування. | Міркування чергуються з діями та спостереженнями. |
| **Зовнішні дані** | Саме CoT-промптування описує спосіб генерації проміжного тексту. | Дії можуть звертатися до середовища й додавати нові дані до контексту. |
| **Застосування** | У статті досліджено арифметичні, символьні задачі й міркування зі здоровим глуздом. | У статті досліджено пошук фактів і послідовне ухвалення рішень у середовищах. |

</div>

Ілюстрація нижче порівнює стандартний промптинг із CoT. У ReAct до міркувань додаються дії та спостереження. Їхня користь залежить від доступних дій і якості отриманих даних. [Wei та ін. — Chain-of-Thought Prompting](https://arxiv.org/abs/2201.11903) · [Yao та ін. — ReAct](https://arxiv.org/abs/2210.03629)

![Стандартний промптинг і Chain-of-Thought](images/09-01.png)

[*Джерело ілюстрації — Orq.ai*](https://orq.ai/blog/what-is-chain-of-thought-prompting)

## **Повний цикл ReAct — розгорнутий приклад**

Розгляньмо запит «Порівняй прогноз для Києва та Варшави». Значення прогнозів нижче — тестові.

<div id="64bwe">

| Крок | Хто діє | Що відбувається |
| --- | --- | --- |
| 1 | Модель | Повертає `AIMessage` з викликом `get_weather(city="Kyiv")`, ID `weather_kyiv`. |
| 2 | `ToolNode` | Виконує інструмент і повертає `ToolMessage` із `tool_call_id="weather_kyiv"` та результатом `7–9 °C`. Граф додає повідомлення до стану. |
| 3 | Модель | Отримує оновлений стан і повертає виклик `get_weather(city="Warsaw")`, ID `weather_warsaw`. |
| 4 | `ToolNode` | Додає через стан результат `4–6 °C` з ідентифікатором `weather_warsaw`. |
| 5 | Модель | Отримує обидва результати й повертає текст порівняння без нових викликів. Маршрутизація завершує граф. |

</div>

Для незалежних запитів сумісна модель може сформувати кілька викликів в одному `AIMessage`. `ToolNode` підтримує паралельне виконання та повертає результат із відповідним ID для кожного виклику. У цьому прикладі виклики послідовні, щоб було видно оновлення стану. Кількість звернень до моделі залежить від того, як вона групує виклики, і від можливостей інтеграції. [LangChain — Models](https://docs.langchain.com/oss/python/langchain/models) · [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode)

### **Orchestrator, runtime і дані агента**

| Компонент | Відповідальність |
| --- | --- |
| LLM (Large Language Model) | Інтерпретує контекст, пропонує дію й аргументи або формує відповідь |
| Orchestrator | Керує workflow, маршрутизацією, залежностями, паралельними гілками, станом та відновленням. Може призупинити виконання для human-in-the-loop, наприклад підтвердження платежу |
| Runtime | Запускає вузли й функції, застосовує перевірки, тайм-аути та політику помилок, повертає результати або коди збоїв |
| Tool | Реалізує операцію через визначений контракт. Може працювати із зовнішнім API, базою даних чи локальним кодом |
| State | Дані, потрібні для поточного виконання, наприклад messages, лічильники, результати кроків і причина зупинки. Checkpoint може зберегти цей стан для відновлення |
| Memory | Дані, які агент повторно використовує для наступних рішень. У межах однієї розмови це може бути історія зі state, а між сесіями — збережені вподобання або доступна для пошуку інформація |

Оркестрація та runtime — ролі, які можуть існувати в одному процесі або фреймворку. Наприклад, у LangGraph граф визначає маршрути й схему стану, а рушій виконує вузли й застосовує оновлення. У великій системі керування воркфлоу, ізольоване виконання інструмента й виклик моделі можуть належати різним сервісам. [LangGraph — Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) · [LangGraph — Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [LangGraph — Memory](https://docs.langchain.com/oss/python/langgraph/add-memory).

| Система | Приклад оркестрації |
| --- | --- |
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/graph-api) | Граф агентних вузлів із state, reducers, умовними переходами та циклами |
| [CrewAI Flows](https://docs.crewai.com/en/concepts/flows) | Воркфлоу агентів і коду, що реагує на події й передає стан між кроками |
| [Temporal](https://docs.temporal.io/workflows) | Довготривалий застосунковий процес із відновленням виконання. Наприклад, резервування, оплата та звірення статусу |
| [Apache Airflow](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/overview.html) | Планові batch-процеси з DAG, наприклад отримання даних і перерахунок звіту |
| [Kubernetes](https://kubernetes.io/docs/concepts/overview/) | Оркестрація контейнерів і сервісів. Наприклад, запуск і масштабування реплік inference API |
| [Kubeflow Pipelines](https://www.kubeflow.org/docs/components/pipelines/overview/) | ML-воркфлоу на Kubernetes, наприклад підготовка даних, навчання, оцінювання й передавання артефактів |

## **Реалізація ReAct у LangChain та LangGraph**

У LangChain `@tool` може взяти назву й опис із функції та вивести схему аргументів з анотацій. Опис окремих параметрів із докстрінга у форматі Google Style можна розбирати через `parse_docstring=True`. Для явного контракту можна передати Pydantic-модель через `args_schema`. Перевіряйте її сумісність із сигнатурою функції й підмножиною JSON Schema в API провайдера. [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools) · [LangChain — tool](https://reference.langchain.com/python/langchain-core/tools/convert/tool)

**Інструмент із тестовими даними**

```python
from typing import Literal

from langchain_core.tools import tool

@tool
def get_weather(city: Literal["Kyiv", "Warsaw"]) -> str:
    """Повернути тестовий прогноз на два дні у градусах Цельсія."""
    forecasts = {"Kyiv": "7–9 °C", "Warsaw": "4–6 °C"}
    return forecasts[city]
```

**Підставна модель для локального запуску.** Виконайте Python-блоки в порядку появи в одному процесі. У реальній інтеграції `bind_tools()` передає опис і схему підтримуваній моделі. Інтеграція перетворює відповідь провайдера на `AIMessage` із нормалізованими `name`, `args` та `id` у `tool_calls`. У тесті ці повідомлення задані наперед. Підставна модель перевіряє, який інструмент прив’язано, і записує повідомлення, що надходять на кожному виклику.

```python
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from pydantic import Field

class ScriptedModel(GenericFakeChatModel):
    seen: list[list[BaseMessage]] = Field(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        assert [item.name for item in tools] == ["get_weather"]
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(list(messages))
        return super()._generate(
            messages, stop=stop, run_manager=run_manager, **kwargs
        )

def weather_call(city: str, call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{
        "name": "get_weather",
        "args": {"city": city},
        "id": call_id,
        "type": "tool_call",
    }])

FINAL = "У тестових даних тепліше в Києві: 7–9 °C проти 4–6 °C."
QUESTION = "Порівняй прогноз для Києва та Варшави."

def scripted_weather() -> ScriptedModel:
    return ScriptedModel(messages=iter([
        weather_call("Kyiv", "weather_kyiv"),
        weather_call("Warsaw", "weather_warsaw"),
        AIMessage(content=FINAL),
    ]))
```

**Готовий агент `create_agent`.** У LangGraph v1 `langgraph.prebuilt.create_react_agent` позначено застарілим. Для LangChain v1 офіційна заміна — `langchain.agents.create_agent`, зі статичним промптом у `system_prompt`. Цей агент використовує граф LangGraph та `ToolNode`. Внутрішні вузли й переходи можуть залежати від версії та налаштувань middleware. [LangGraph — v1 migration](https://docs.langchain.com/oss/python/migrate/langgraph-v1) · [LangChain — Agents](https://docs.langchain.com/oss/python/langchain/agents)

```python
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, ToolMessage

def model_input():
    return {"messages": [HumanMessage(content=QUESTION)]}

def verify_weather(messages, model):
    observations = [msg for msg in messages if isinstance(msg, ToolMessage)]
    expected = [("weather_kyiv", "7–9 °C"), ("weather_warsaw", "4–6 °C")]
    assert [msg.type for msg in messages] == ["human", "ai", "tool", "ai", "tool", "ai"]
    calls = [messages[i].tool_calls[0] for i in (1, 3)]
    assert [(call["name"], call["args"], call["id"]) for call in calls] == [
        ("get_weather", {"city": "Kyiv"}, "weather_kyiv"),
        ("get_weather", {"city": "Warsaw"}, "weather_warsaw"),
    ]
    assert [(msg.tool_call_id, msg.content) for msg in observations] == expected
    assert len(model.seen) == 3
    assert not any(isinstance(msg, ToolMessage) for msg in model.seen[0])
    assert [msg.tool_call_id for msg in model.seen[1] if isinstance(msg, ToolMessage)] == ["weather_kyiv"]
    assert [msg.tool_call_id for msg in model.seen[2] if isinstance(msg, ToolMessage)] == [
        "weather_kyiv", "weather_warsaw",
    ]
    assert messages[-1].content == FINAL and not messages[-1].tool_calls
    print(" → ".join(msg.type for msg in messages))
    print([(msg.tool_call_id, msg.content) for msg in observations])

model = scripted_weather()
agent = create_agent(model=model, tools=[get_weather], system_prompt="Відповідай українською.")
result = agent.invoke(model_input())
verify_weather(result["messages"], model)
```

Фактичний вивід готового агента:

```text
human → ai → tool → ai → tool → ai
[('weather_kyiv', '7–9 °C'), ('weather_warsaw', '4–6 °C')]
```

## **ReAct з нуля на LangGraph**

`StateGraph(WeatherState)` використовує **State Schema** як спільний контракт даних між вузлами. Вузол отримує поточний стан і може повернути лише змінені ключі. Для ключів без власного reducer звичайне оновлення замінює попереднє значення. Коли паралельні вузли оновлюють один ключ в одному супер-кроці, потрібен reducer, здатний об’єднати значення, або окремі ключі. LangGraph підтримує `TypedDict`, `dataclass` і Pydantic `BaseModel` як схеми стану. Pydantic-модель може виконувати runtime validation на межі, де створюється або перевіряється її екземпляр. Для критичних даних перевіряйте межі конкретного графа. [LangGraph — State and reducers](https://docs.langchain.com/oss/python/langgraph/graph-api#state).

| Представлення | Що дає |
| --- | --- |
| `dict` | Словник із довільними ключами. Сам не контролює структуру запису |
| `TypedDict` | Типізований контракт для іменованих ключів. Екземпляр під час виконання є звичайним словником без вбудованої перевірки |
| `dataclass` | Клас з атрибутами й автоматично згенерованими методами, зокрема `__init__`. Анотації не валідуються автоматично |
| Pydantic `BaseModel` | Модель даних із перевіркою та серіалізацією. Режим валідації може дозволяти приведення типів |

mypy та Pyright перевіряють анотації статично, до запуску програми. Runtime validation перевіряє фактичні дані, зокрема отримані від моделі чи зовнішнього API. [Python — TypedDict](https://docs.python.org/3/library/typing.html#typing.TypedDict) · [Python — dataclasses](https://docs.python.org/3/library/dataclasses.html) · [mypy](https://mypy.readthedocs.io/en/stable/) · [Pyright](https://github.com/microsoft/pyright).

У `WeatherState` поле `messages` накопичує історію. Редюсер `add_messages` додає нові повідомлення та замінює повідомлення з тим самим ID. Це ID самого повідомлення. Пара запиту й результату зіставляється окремо через ID у `tool_calls` та `ToolMessage.tool_call_id`. [LangGraph — add_messages](https://reference.langchain.com/python/langgraph/graph/message/add_messages) · [LangChain — Messages](https://docs.langchain.com/oss/python/langchain/messages)

Після вузла `agent` умовний перехід веде до `tools`, якщо вузол зберіг запит на виклик для виконання. `ToolNode` читає останнє `AIMessage` і для звичайного результату повертає оновлення `{"messages": [ToolMessage(...)]}`. Редюсер застосовує оновлення, а ребро `tools → agent` повертає керування моделі. У прикладі `handle_tool_errors=False` задає явну політику поширення винятків виконання. У поточному довіднику типова політика `ToolNode` перетворює помилки аргументів на повідомлення інструмента та пропускає винятки виконання. [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode)

`@tool` реєструє Python-функцію як інструмент LangChain. `bind_tools()` передає сумісній моделі визначення доступних інструментів. Модель повертає `AIMessage`, у якому `tool_calls` містить розібрані запити з іменами, аргументами та ID. `langgraph.prebuilt.tools_condition` може спрямувати граф до вузла `tools` за наявності таких викликів, інакше до завершення. Нижче використано власний router, який також враховує причини зупинки.

`langgraph.prebuilt.ToolNode` шукає назву в реєстрі, передає аргументи зареєстрованому інструменту й повертає звичайний результат як `ToolMessage` із відповідним `tool_call_id`. Декілька викликів він може виконувати паралельно. Воркфлоу має визначати, які дії незалежні, та обробляти частковий успіх. Власна обгортка може застосувати політику дозволів до виклику й перетворити очікувані помилки на повідомлення. Такий **Separation of Concerns** (розподіл відповідальності) дає змогу окремо тестувати вибір дії, маршрут і виконання. [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools) · [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode).

```python
from typing import Annotated, NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

class WeatherState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    model_calls: NotRequired[int]
    stop_reason: NotRequired[str]
    answer: NotRequired[str]

def build_graph(model, *, max_model_calls=3):
    if max_model_calls < 1:
        raise ValueError("max_model_calls має бути додатним")
    bound = model.bind_tools([get_weather])

    def call_model(state: WeatherState) -> dict:
        reply = bound.invoke(state["messages"])
        count = state.get("model_calls", 0) + 1
        if reply.invalid_tool_calls:
            return {
                "model_calls": count,
                "stop_reason": "invalid_tool_call",
                "answer": "Модель сформувала некоректний запит на виклик.",
            }
        if not reply.tool_calls:
            return {
                "messages": [reply],
                "model_calls": count,
                "stop_reason": "no_tool_calls",
                "answer": reply.text,
            }
        if count >= max_model_calls:
            return {
                "model_calls": count,
                "stop_reason": "model_call_limit",
                "answer": "Ліміт звернень до моделі вичерпано.",
            }
        return {"messages": [reply], "model_calls": count}

    def route(state: WeatherState) -> Literal["tools", "end"]:
        return "end" if state.get("stop_reason") else "tools"

    workflow = StateGraph(WeatherState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", ToolNode([get_weather], handle_tool_errors=False))
    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", route, {"tools": "tools", "end": END})
    workflow.add_edge("tools", "agent")
    return workflow.compile()
```

**Маршрут ручного графа**

```mermaid
flowchart LR
    Start([START]) --> Agent["agent (LLM)"]
    Agent -->|AIMessage.tool_calls| Tools[ToolNode]
    Tools --> Execute[Виконання інструмента]
    Execute --> Result[ToolMessage]
    Result -->|Оновлення messages| Agent
    Agent -->|Є причина завершення| End([END])
```

[Початкова схема](images/09-02.png) показує `tools → END`. У робочому циклі після виконання інструмента потрібно повернутися до `agent`, щоб модель отримала спостереження.

## **Stop Criteria: коли і чому агент завершує цикл**

| Критерій | Як працює |
| --- | --- |
| **Відповідь без викликів** | Після `AIMessage` без запитів на виконання граф іде до `END`. Текст може бути відповіддю, уточненням або поясненням обмеження. Зміст і повнота задачі перевіряються окремо. |
| **Помилка формату виклику** | У цьому прикладі `invalid_tool_calls` завершує запуск із контрольованим повідомленням. Такий запит не запускає `ToolNode`. |
| **Ліміт звернень до моделі** | `max_model_calls` рахує звернення до вузла моделі в одному запуску. Остання дозволена відповідь без викликів приймається. Запит на новий виклик на цьому кроці блокується до виконання. |
| **Ліміт LangGraph** | `recursion_limit` рахує супер-кроки графа. Якщо запас супер-кроків вичерпано до завершення, граф піднімає `GraphRecursionError`. Це окремий ліміт із версійно залежним значенням за замовчуванням. |

При вичерпанні прикладного ліміту граф зберігає `answer` і `stop_reason` окремо від історії. Відхилений запит на виклик не додається до `messages`, тож там не залишається `AIMessage.tool_calls` без відповідного результату. У наведених запусках `recursion_limit` за потреби задається явно як верхньорівневий ключ конфігурації. [LangGraph — Recursion limit](https://docs.langchain.com/oss/python/langgraph/graph-api#recursion-limit)

**Локальна перевірка ручного циклу**

```python
from langgraph.errors import GraphRecursionError

model = scripted_weather()
result = build_graph(model).invoke(model_input(), {"recursion_limit": 20})
verify_weather(result["messages"], model)
assert (result["stop_reason"], result["model_calls"], result["answer"]) == (
    "no_tool_calls", 3, FINAL,
)
print(result["stop_reason"], result["model_calls"], result["answer"])

model = scripted_weather()
limited = build_graph(model, max_model_calls=2).invoke(model_input())
assert (limited["stop_reason"], limited["model_calls"]) == ("model_call_limit", 2)
assert [msg.type for msg in limited["messages"]] == ["human", "ai", "tool"]
assert limited["messages"][-1].tool_call_id == "weather_kyiv"
assert len(model.seen) == 2
print(limited["stop_reason"], limited["model_calls"], limited["messages"][-1].tool_call_id)

model = ScriptedModel(messages=iter([AIMessage(content="Потрібне уточнення.")]))
direct = build_graph(model, max_model_calls=1).invoke(model_input())
assert [msg.type for msg in direct["messages"]] == ["human", "ai"]
assert (direct["stop_reason"], direct["model_calls"]) == ("no_tool_calls", 1)
print(direct["stop_reason"], direct["model_calls"], direct["answer"])

invalid_reply = AIMessage(content="", invalid_tool_calls=[{
    "name": "get_weather", "args": "{", "id": "bad",
    "error": "Некоректний JSON", "type": "invalid_tool_call",
}])
model = ScriptedModel(messages=iter([invalid_reply]))
invalid = build_graph(model).invoke(model_input())
assert (invalid["stop_reason"], invalid["model_calls"]) == ("invalid_tool_call", 1)
assert [msg.type for msg in invalid["messages"]] == ["human"]
print(invalid["stop_reason"], invalid["model_calls"])

try:
    build_graph(scripted_weather()).invoke(model_input(), {"recursion_limit": 1})
except GraphRecursionError:
    print("GraphRecursionError")
else:
    raise AssertionError("Очікувався GraphRecursionError")
```

Фактичний вивід:

```text
human → ai → tool → ai → tool → ai
[('weather_kyiv', '7–9 °C'), ('weather_warsaw', '4–6 °C')]
no_tool_calls 3 У тестових даних тепліше в Києві: 7–9 °C проти 4–6 °C.
model_call_limit 2 weather_kyiv
no_tool_calls 1 Потрібне уточнення.
invalid_tool_call 1
GraphRecursionError
```

**Середовище перевірки.** Python 3.14.7, LangChain 1.5.2, langchain-core 1.8.5, LangGraph 1.2.24, langgraph-prebuilt 1.1.3 і Pydantic 2.14.4. Локальний запуск перевірив виконання інструмента, ID результатів, надходження спостережень до наступного виклику моделі й завершення. Вибір виклику реальною моделлю та відповіді зовнішніх API не вимірювалися.

## **Комбінування критеріїв зупинки**

Ручний приклад реалізує ліміт звернень до моделі. Ліміт окремих інструментів, бюджет токенів, контроль повторів і дедлайн додаються окремо. Для `create_agent` LangChain v1 документує `ModelCallLimitMiddleware` і `ToolCallLimitMiddleware`. У LangGraph тайм-аути окремих вузлів доступні з версії 1.2 для асинхронних вузлів і застосовуються до спроби вузла. Як у секції 07, перевірка минулого часу між кроками не перериває вже запущений виклик. [LangChain — Prebuilt middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in) · [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)

Додаткові ліміти належать стану конкретного запуску. Для бюджету токенів можна використати метадані використання, якщо їх надає модель, і враховувати допустимий обсяг перед наступним запитом. Для виявлення повторів порівнюють операцію, нормалізовані аргументи та ознаки прогресу. У повідомленнях про зупинку достатньо погодженого коду причини. Сирі аргументи й тексти винятків залишайте поза цими повідомленнями й логами.

![Концептуальна схема перевірки лімітів кроків, токенів, часу й повторів](images/09-03.png)

Ілюстрація показує перевірки між кроками. Фактичний час роботи моделі й зовнішніх інструментів обмежують тайм-аути відповідного виклику або дедлайн виконання.
