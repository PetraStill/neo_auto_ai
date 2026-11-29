# State Graph: фундамент LangGraph

LangGraph моделює агентний workflow як state graph — орієнтований граф, де вузли (nodes) виконують обчислення, а ребра (edges) визначають переходи між кроками. На відміну від класичного DAG (де цикли заборонені), state graph дозволяє цикли, тому ReAct-петля *Think → Act → Observe* реалізується всередині графа (без зовнішнього `while`). Центральним елементом є стан (state) — типізована структура (TypedDict / dataclass / Pydantic), яка передається між вузлами та накопичує дані, потрібні для рішень і відтворюваності виконання.

![Модель і дії обмінюються повідомленнями через спільний стан](images/01_agent_state.png)

[*Джерело*](https://blog.scottlogic.com/2024/05/13/langgraph-cycling-through-llm-applications.html)

## Визначення стану

[Стан задається як **схема**](https://docs.langchain.com/oss/python/langgraph/graph-api) (які поля існують у state) + **reducers** (як зливати оновлення, які повертають вузли). Якщо reducer не задано — значення **перезаписується**. Якщо reducer задано — LangGraph застосовує його, щоб коректно **об’єднати** нові дані зі старими.

Для історії повідомлень у діалогових агентів рекомендовано використовувати **`add_messages`**, а не `operator.add`, тому що `add_messages` не лише додає нові повідомлення, а й **уміє оновлювати існуючі** (важливо для Human-in-the-Loop редагувань). Також він підтримує [десеріалізацію](https://docs.langchain.com/oss/python/langgraph/graph-api) повідомлень із підтримуваних словникових форматів в об’єкти повідомлень LangChain. З параметром `format="langchain-openai"` вміст цих об’єктів приводиться до OpenAI-сумісного формату.

![Порівняння лінійного workflow та агентного workflow з умовним вибором](images/02_conditional_workflow.png)

[*Джерело*](https://www.scalablepath.com/machine-learning/langgraph)

```python
from typing import Annotated
from typing_extensions import TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    # messages накопичуються та можуть коректно оновлюватися (HITL)
    messages: Annotated[list[AnyMessage], add_messages]
    plan: list[str]           # default reducer: overwrite
    iteration: int            # default reducer: overwrite
    final_answer: str         # default reducer: overwrite
```

## Nodes, Edges та Conditional Routing (циклічний ReAct)

[**Node (вузол)**](https://docs.langchain.com/oss/python/langgraph/graph-api) — звичайна Python-функція (sync/async), яка **читає state** і повертає **часткове оновлення** (`dict`) або `Command`. LangGraph зливає оновлення у спільний state за правилами reducers (наприклад, `add_messages` для історії повідомлень). Вузол не має мутувати state “всередині”, а має **повертати diff-оновлення**.

[**Edge (ребро)**](https://docs.langchain.com/oss/python/langgraph/graph-api) — правило переходу між вузлами. Є два базові типи:

- **Static edge**: завжди веде в один і той самий вузол (послідовність кроків).
- **Conditional edge**: веде в різні вузли залежно від результату роутинг-функції (conditional routing).

[**Conditional routing**](https://docs.langchain.com/oss/python/langgraph/graph-api) — механізм, який визначає **наступний вузол** після виконання поточного. У класичному стилі (без Command API) routing-логіка винесена в **окрему функцію**, що повертає ім’я вузла (наприклад, `"act"`), `END` або “ключ маршруту”. Якщо в `add_conditional_edges(...)` передано словник маршрутів, він мапить ключі на реальні переходи.

![Вузли, ребра й спільний стан у циклічному графі](images/03_nodes_edges_state.png)

[*Джерело*](https://dev.to/dev_tips/build-your-first-ai-agent-with-langgraph-without-losing-your-sanity-3b31)

Як вже зазначалося на минулій лекції, LangGraph має вбудований механізм [persistence](https://docs.langchain.com/oss/python/langgraph/persistence) через checkpointers: коли граф скомпільований із checkpointer, він зберігає **checkpoint стану на кожному superstep** у межах **thread**. Це дає:

- **Persistence / fault-tolerance**: стан зберігається між перезапусками процесу, якщо checkpointer використовує постійне сховище.
- **Human-in-the-Loop**: виконання можна зупинити, отримати зовнішній ввід (approve/edit/reject) і продовжити.
- **Time-travel (replay/fork)**: можна повернутися до попереднього checkpoint та відтворити/перезапустити виконання з нього.

Актуальні на початок 2026 року checkpointers

- `InMemorySaver` — in-memory варіант для експериментів/локальної розробки (входить у `langgraph-checkpoint`).
- `SqliteSaver` / `AsyncSqliteSaver` — SQLite для локальних workflow; встановлюється окремо як `langgraph-checkpoint-sqlite`.
- `PostgresSaver` / [`AsyncPostgresSaver`](https://reference.langchain.com/python/langgraph.checkpoint.postgres/aio/AsyncPostgresSaver) — production-варіант під PostgreSQL; встановлюється як `langgraph-checkpoint-postgres`.
