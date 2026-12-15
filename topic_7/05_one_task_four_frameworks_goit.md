# Одна задача — чотири фреймворки

Чотири приклади виконують одне завдання. Дослідник структурує задані факти, а автор готує коротку статтю українською. У всіх прикладах використано той самий вхідний матеріал. Це демонстрація передавання даних: жодному агенту не надано пошуку в інтернеті.

![Підказки з презентації щодо вибору фреймворку](images/slide_31.png)

## CrewAI

Автор отримує результат дослідника через `context=[research_task]`. Результат команди доступний у `CrewOutput.raw`.

**Приклад.** самодостатній — CrewAI і OpenAI. [Файл](code/05_01_crewai_pipeline.py)

```python
from crewai import Agent, Task, Crew, Process, LLM

llm = LLM(model="gpt-4.1-mini")

researcher = Agent(role="Researcher", goal="Дослідити тему та зібрати факти",
    backstory="Досвідчений аналітик.", llm=llm)
writer = Agent(role="Writer", goal="Написати статтю на основі дослідження",
    backstory="Технічний автор.", llm=llm)

research_task = Task(description="Виділи й структуруй факти із завдання: {topic}",
    expected_output="Стислий звіт з фактами.", agent=researcher)
article_task = Task(description="Написати статтю на основі результатів.",
    expected_output="Готова стаття.", agent=writer, context=[research_task])

crew = Crew(agents=[researcher, writer], tasks=[research_task, article_task],
    process=Process.sequential, verbose=True)

if __name__ == "__main__":
    result = crew.kickoff(inputs={"topic": 'Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.'})
    print(result.raw)
```

## AutoGen AgentChat

Дослідник і автор працюють у груповому чаті. Завершувати роботу маркером може автор. Ліміт повідомлень діє незалежно від маркера, а відповідь вибирається за джерелом повідомлення.

**Приклад.** самодостатній — AutoGen і OpenAI. [Файл](code/05_02_autogen_pipeline.py)

```python
import asyncio
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.messages import TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.models.openai import OpenAIChatCompletionClient


async def main() -> None:
    model_client = OpenAIChatCompletionClient(
        model="gpt-4.1-mini",
    )
    try:
        researcher = AssistantAgent(name="researcher", model_client=model_client,
            system_message="Структуруй факти з запиту й передай аналіз авторові.")
        writer = AssistantAgent(name="writer", model_client=model_client,
            system_message="Напиши статтю на основі дослідження. Коли завершиш — TERMINATE.")
        team = RoundRobinGroupChat(participants=[researcher, writer],
            termination_condition=TextMentionTermination("TERMINATE", sources=["writer"]) | MaxMessageTermination(6))

        result = await team.run(task='Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.')
        articles = [
            message.content for message in result.messages
            if isinstance(message, TextMessage) and message.source == "writer"
        ]
        if not articles:
            raise RuntimeError(f"Автор не підготував статтю: {result.stop_reason}")
        print(articles[-1].rstrip().removesuffix("TERMINATE").rstrip())
    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())
```

## Google ADK

Перший агент пише в `research`, а його наступник читає цей ключ в інструкції. Після завершення потоку приклад читає статтю з `session.state["article"]`.

**Приклад.** самодостатній — ADK і Gemini. [Файл](code/05_03_adk_pipeline.py)

```python
import asyncio
from contextlib import aclosing

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.adk.agents import LlmAgent, SequentialAgent

researcher = LlmAgent(name="researcher", model="gemini-3.8-flash",
    instruction="Підготуй стислий аналіз на основі фактів із запиту.", output_key="research")
writer = LlmAgent(name="writer", model="gemini-3.8-flash",
    instruction="Напиши статтю на основі матеріалу {research}.", output_key="article")
pipeline = SequentialAgent(name="pipeline", sub_agents=[researcher, writer])



async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(text='Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.')])
    async with Runner(agent=pipeline, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=6),
        )) as events:
            async for event in events:
                pass  # Вичерпуємо потік, щоб завершити збереження стану.
        session = await sessions.get_session(app_name="demo", user_id="u1", session_id="s1")
        if session is None or 'article' not in session.state:
            raise RuntimeError("Агент не зберіг очікуваний результат.")
        print(session.state['article'])


if __name__ == "__main__":
    asyncio.run(main())
```

## LangGraph

Вузли явно повертають зміни стану. Перший записує `research`, другий читає його й повертає `article`.

**Приклад.** самодостатній — LangGraph і OpenAI. [Файл](code/05_04_langgraph_pipeline.py)

```python
from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from langchain_openai import ChatOpenAI

class PipelineState(TypedDict):
    topic: str
    research: str
    article: str

llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0)

def research_node(state: PipelineState) -> dict:
    response = llm.invoke(f"Опрацюй факти з цього завдання: {state['topic']}. Поверни стислий аналіз.")
    return {"research": response.text}

def writer_node(state: PipelineState) -> dict:
    response = llm.invoke(f"Напиши статтю на основі аналізу:\n{state['research']}")
    return {"article": response.text}

builder = StateGraph(PipelineState)
builder.add_node("researcher", research_node)
builder.add_node("writer", writer_node)
builder.add_edge(START, "researcher")
builder.add_edge("researcher", "writer")
builder.add_edge("writer", END)
app = builder.compile()

if __name__ == "__main__":
    result = app.invoke({"topic": 'Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.', "research": "", "article": ""})
    print(result["article"])
```
