# Підграфи як модулі

![Ілюстрація до підграфів](images/04_01.png)

Підграф (subgraph) — це окремий state graph, який використовується як вузол у батьківському графі. Це зручний спосіб зробити модульну архітектуру: кожен підграф можна розробляти, тестувати й еволюціонувати незалежно, якщо збережено “контракт” інтерфейсу (які ключі читає/пише).

[*Джерело*](https://docs.langchain.com/oss/python/langgraph/use-subgraphs)

У LangGraph є **два базові способи** використання підграфів — залежно від того, чи **спільні** ключі стану між батьком і підграфом.

**1. Підграф як вузол (коли є shared keys)**

Якщо **батьківський state і state підграфа мають спільні ключі**, підграф можна **передати напряму** в `add_node(...)`. У цьому режимі підграф читає/пише ті самі “канали” state, що й батько.

**Приклад: Research-підграф, який поповнює `evidence`:**

~~~python
import operator
from typing import Annotated
from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage

class ResearchState(TypedDict):
    # shared keys
    messages: Annotated[list[AnyMessage], add_messages]
    query: str
    evidence: Annotated[list[str], operator.add]
    # private key (видимий лише в підграфі)
    sources: list[str]

def search_node(state: ResearchState):
    results = web_search(state["query"])
    return {
        "sources": [r["url"] for r in results],
        "evidence": [r["snippet"] for r in results],
    }

def summarize_node(state: ResearchState):
    summary = llm.invoke(f"Summarize evidence:\\n{state['evidence']}")
    return {"messages": [{"type": "ai", "content": summary.content}]}

research_builder = StateGraph(ResearchState)
research_builder.add_node("search", search_node)
research_builder.add_node("summarize", summarize_node)
research_builder.add_edge(START, "search")
research_builder.add_edge("search", "summarize")
research_builder.add_edge("summarize", END)

research_subgraph = research_builder.compile()
~~~

**Вбудовування підграфа в батьківський граф:**

~~~python
class OrchestratorState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    query: str
    evidence: Annotated[list[str], operator.add]
    final_report: str

def plan_node(state: OrchestratorState):
    # Наприклад, беремо останній запит
    query = state["messages"][-1].content
    return {"query": query}

def report_node(state: OrchestratorState):
    report = llm.invoke(f"Write report based on evidence:\\n{state['evidence']}")
    return {"final_report": report.content}

parent = StateGraph(OrchestratorState)
parent.add_node("plan", plan_node)
parent.add_node("research", research_subgraph)  # підграф як вузол
parent.add_node("report", report_node)

parent.add_edge(START, "plan")
parent.add_edge("plan", "research")
parent.add_edge("research", "report")
parent.add_edge("report", END)

app = parent.compile()
~~~

> 💡 **Важлива ідея**: `messages/query/evidence` — спільні; `sources` — приватний ключ підграфа (використовується всередині, не обов’язково “піднімати” в батька).

**2. Виклик підграфа «всередині» вузла (коли схеми різні або потрібна трансформація)**

Якщо state підграфа **не має shared keys** з батьком або потрібне явне перетворення (mapping), тоді робиться **вузол-обгортка**, який:

1. формує input підграфа,
2. викликає `subgraph.invoke(...)`,
3. перетворює output назад у формат батьківського state.

Цей підхід типово використовують, коли треба мати **приватну історію** повідомлень для кожного агента або ж підграф працює зі своєю внутрішньою схемою.

**`Command.PARENT`: навігація з підграфа до батьківського графа**

Іноді підграф має вирішити, що наступний крок потрібно виконати **на рівні батька** (наприклад, переключитися на інший модуль/підграф). Для цього вузол підграфа може повернути `Command(..., graph=Command.PARENT)`.

**Приклад (якщо доказів мало — вийти в батьківський граф і перейти в `deep_research`):**

~~~python
from langgraph.types import Command
from langgraph.graph import END

def evaluate_evidence(state: ResearchState) -> Command:
    if len(state.get("evidence", [])) < 3:
        return Command(
            update={"messages": [{"type": "system", "content": "Insufficient evidence"}]},
            goto="deep_research",     # вузол у батьківському графі
            graph=Command.PARENT,     # адресуємо команду батьку
        )
    return Command(goto=END)          # інакше завершуємо підграф
~~~

> 💡 Це зручно для **ієрархічних multi-agent систем**, де підграфи — це “модулі”, а батьківський граф — “супервайзер”, який приймає рішення на верхньому рівні.

## Практичні правила для production:

**1. Паралельні гілки → тільки через reducer-и.** Якщо кілька гілок пишуть у той самий ключ — задайте reducer (append-only список, merge-логіка тощо).

**2. Edgeless routing добре працює, але для візуалізації**:

- типізуйте `Command[Literal[...]]` для потенційних цілей `goto`, і/або
- додайте “placeholder edges” у версії графа для документації.

**3. `Command(resume=...)` — тільки для відновлення після `interrupt()`.** Не використовуйте `Command(update=...)` як “вхід” у `invoke()` для багатокрокових діалогів — для цього подавайте звичайний dict-input.
