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
