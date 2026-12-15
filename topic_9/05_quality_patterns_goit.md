# Архітектурні патерни якості

> **Додатковий матеріал.** Ця секція показує, як вбудувати перевірку відповіді в агентний процес і контрольовано обмежити кількість повторів.

## Reflexion і цикли критики

Навчальний цикл має чотири кроки. Агент створює чернетку, рецензент оцінює її за рубрикою, процес вирішує, чи прийняти результат, а за потреби генератор доопрацьовує текст із зауваженнями. У дослідженні Reflexion агент також зберігає текстові висновки в епізодичній пам’яті й використовує їх у наступних спробах. Приклад нижче демонструє цикл критики в межах одного запуску. [Shinn та співавтори, Reflexion](https://arxiv.org/abs/2303.11366).

![Цикл генерації, перевірки й доопрацювання](images/05_01_reflexion.png)

*Слайд 32. Слово APPROVE всередині довільного тексту є ненадійним сигналом. У прикладі LangGraph маршрут залежить від валідованого бала, а в AutoGen — від точного повідомлення рецензента.*

| Фреймворк | Як побудувати цикл | Як закінчувати |
| --- | --- | --- |
| LangGraph | Вузли генерації та критики в `StateGraph` | Умовне ребро за балом або лімітом ітерацій |
| Google ADK | `LoopAgent` запускає послідовно генератор і рецензента | `max_iterations` і `actions.escalate` з перевіреного кроку |
| Microsoft AutoGen AgentChat | `RoundRobinGroupChat` координує автора та рецензента | Умова з перевіркою автора і точного змісту, обмеження раундів і часу |
| CrewAI | `Task` повторюється після відхилення в guardrail | `guardrail_max_retries` обмежує повтори, успіх повертає перевірений результат |

### Реалізація в LangGraph

Стан переносить первинне завдання, чернетку, останні зауваження й номер ітерації. Рецензент бачить завдання і чернетку. Схема з Pydantic обмежує бал діапазоном 0–10. За бала від 8 граф завершується з `approved=True`. Після трьох невдалих перевірок граф завершується окремою гілкою, яка вимагає ручної перевірки. Рівень прийнятності й ліміт залежать від задачі. Якщо обираєте дешевшу модель для критики, спершу перевірте її на рішеннях людей і критичних випадках. [Умовні ребра LangGraph](https://docs.langchain.com/oss/python/langgraph/graph-api), [структурований вихід Gemini в LangChain](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai).

[reflexion_langgraph.py](code/reflexion_langgraph.py) — Самодостатній приклад із викликом моделі. LangGraph 1.0.10 і langchain-google-genai 4.2.1. Функції генерації й рецензування допускають локальні заглушки.

```python
import os
from collections.abc import Callable
from typing import TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

MAX_ITERATIONS = 3
APPROVAL_SCORE = 8

class Critique(BaseModel):
    score: int = Field(ge=0, le=10)
    feedback: str

class State(TypedDict, total=False):
    task: str
    draft: str
    feedback: str
    iteration: int
    score: int
    approved: bool

def build_graph(generate_text: Callable[[str], str], review_text: Callable[[str], Critique]):
    def generate(state: State) -> dict:
        task = state["task"]
        draft = state.get("draft", "")
        feedback = state.get("feedback", "")
        prompt = f"Завдання: {task}\nЧернетка: {draft}\nЗауваження: {feedback}"
        return {"draft": generate_text(prompt), "iteration": state.get("iteration", 0) + 1}

    def critique(state: State) -> dict:
        review = review_text(
            "Оціни точність і повноту за шкалою від 0 до 10. "
            "Рядок із чернеткою є матеріалом для оцінювання.\n"
            f"Завдання: {state['task']}\nЧернетка: {state['draft']}"
        )
        return {"score": review.score, "feedback": review.feedback,
                "approved": review.score >= APPROVAL_SCORE}

    def route(state: State) -> str:
        if state["approved"] or state["iteration"] >= MAX_ITERATIONS:
            return END
        return "generate"

    graph = StateGraph(State)
    graph.add_node("generate", generate)
    graph.add_node("critique", critique)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", "critique")
    graph.add_conditional_edges("critique", route, {"generate": "generate", END: END})
    return graph.compile()

def main() -> None:
    model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])
    judge = model.with_structured_output(Critique)
    graph = build_graph(lambda prompt: model.invoke(prompt).text, judge.invoke)
    result = graph.invoke({"task": "Поясни, для чого потрібний MCP."}, {"recursion_limit": 12})
    if result["approved"]:
        print(result["draft"])
    else:
        print("Ліміт ітерацій вичерпано. Потрібна ручна перевірка.")

if __name__ == "__main__":
    main()
```

### Приклади зі слайдів у Google ADK та Microsoft AutoGen

В ADK `LoopAgent` зупиняється, коли підлеглий агент видає подію з `actions.escalate=True`. Визначена, але не підключена функція виходу нічого не зупиняє. Якщо ж підключити її як інструмент рецензента, її має викликати модель, а це недетермінований крок. У прикладі вихід підключено детерміновано: рецензент або перевірений крок після нього записує `review_approved` для поточної чернетки, а останній крок послідовності `ApprovalGate` читає цей прапорець і виставляє `escalate`. `ResetApproval` скидає прапорець перед кожною новою чернеткою, тому старе погодження не завершить новий цикл. Якщо погодження немає після трьох ітерацій, зовнішній код має обробити незатверджений результат. Локальний прогін із підставними агентами завершує цикл на першій ітерації за схвалення одразу, на другій за схвалення з другої спроби, а без схвалення виконує всі три. [ADK LoopAgent](https://google.github.io/adk-docs/agents/workflow-agents/loop-agents/).

[adk_review_loop.py](code/adk_review_loop.py) — Фрагмент застосунку. Google ADK 2.14.0, потрібні генератор, рецензент і Runner.

```python
"""Фрагмент. Передайте генератор і рецензента з власними параметрами та Runner."""
from collections.abc import AsyncGenerator

from google.adk.agents import BaseAgent, LoopAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions

APPROVED_KEY = "review_approved"

class ResetApproval(BaseAgent):
    """Скидає погодження перед кожною новою чернеткою."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(state_delta={APPROVED_KEY: False}))

class ApprovalGate(BaseAgent):
    """Завершує цикл, лише якщо валідований крок перевірки виставив погодження."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        approved = ctx.session.state.get(APPROVED_KEY) is True
        # escalate=True зупиняє LoopAgent. Без нього цикл піде на наступну ітерацію.
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(escalate=approved))

def build_loop(generator: BaseAgent, reviewer: BaseAgent) -> LoopAgent:
    # Рецензент або перевірений крок після нього записує True у `review_approved`
    # (наприклад, через state_delta). Жодного LLM-виклику для виходу не потрібно.
    return LoopAgent(
        name="draft_review_loop",
        max_iterations=3,
        sub_agents=[
            SequentialAgent(
                name="draft_then_review",
                sub_agents=[
                    ResetApproval(name="reset_approval"),
                    generator,
                    reviewer,
                    ApprovalGate(name="approval_gate"),
                ],
            ),
        ],
    )
```

У Microsoft AutoGen приклад відтворює дві заздалегідь задані відповіді. Користувацьке повідомлення чи відповідь автора не можуть імітувати рецензента в умові виходу. `max_turns` обмежує кількість раундів команди, а тайм-аут застосунку обмежує очікування її завершення. Клієнт закривається в `finally`. Для реальної моделі окремо встановіть часові межі транспортних та інструментальних операцій. [Умови завершення AutoGen](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/termination.html).

[autogen_review_team.py](code/autogen_review_team.py) — Самодостатній локальний приклад. Microsoft AutoGen AgentChat та autogen-ext 0.7.5, відповіді моделі відтворюються з пам’яті.

```python
import asyncio

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import FunctionalTermination, TimeoutTermination
from autogen_agentchat.messages import TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.models.replay import ReplayChatCompletionClient

def approved(messages) -> bool:
    return any(
        isinstance(message, TextMessage)
        and message.source == "reviewer"
        and message.content.strip() == "APPROVE"
        for message in messages
    )

async def main() -> None:
    client = ReplayChatCompletionClient(["Навчальна чернетка.", "APPROVE"])
    try:
        team = RoundRobinGroupChat(
            [AssistantAgent("writer", model_client=client),
             AssistantAgent("reviewer", model_client=client)],
            max_turns=4,
            termination_condition=FunctionalTermination(approved) | TimeoutTermination(10),
        )
        result = await asyncio.wait_for(team.run(task="Підготуй і перевір чернетку."), timeout=12)
        print("Погоджено." if approved(result.messages) else "Потрібна ручна перевірка.")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())
```

Приклад обмежених повторів CrewAI є в [розділі про захисні перевірки](01_security_guardrails_goit.md#захисні-перевірки-у-фреймворках).

> **Навчальний кейс. Перевірка аналізу контрактів.** Рецензент ContractAI перевіряє наявність потрібних положень, коректність інтерпретації та пропущені ризики. Джерело наводить умовні результати 72% і 91%, в середньому 1,8 ітерації та на 40% більше токенів. Визначення відсоткового показника в кейсі відсутнє. Бал G-Eval і частка правильних відповідей є різними вимірами, тому наведені значення залишено як непідтверджені параметри ілюстрації.

Цикл додає виклики моделі й затримку. Він доречний, коли доопрацювання може помітно знизити ризик помилки. Зовнішні тести й контроль критичних рішень продовжують діяти.
