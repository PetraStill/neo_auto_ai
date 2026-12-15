import asyncio
from contextlib import aclosing

from google.adk import Agent, Workflow
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

MODEL = "gemini-3.8-flash"


def prepare_request(node_input: str) -> str:
    """Детермінований вузол без виклику моделі: готує запит для дослідника."""
    return f"Виділи ключові тези з матеріалу:\n{node_input.strip()}"


researcher = Agent(
    name="researcher", model=MODEL,
    instruction="Ти — дослідник. Виділи ключові тези й познач відомості, "
                "які слід перевірити.",
)

writer = Agent(
    name="writer", model=MODEL,
    instruction="Ти — технічний автор. На основі отриманих тез напиши "
                "коротку чернетку статті.",
)

# Кожен вузол отримує результат попереднього як node_input.
root_agent = Workflow(
    name="content_workflow",
    edges=[("START", prepare_request, researcher, writer)],
)


async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(
        text="CrewAI описує ролі, Microsoft AutoGen AgentChat обмінюється "
             "повідомленнями, Google ADK будує агентів і графи.")])
    async with Runner(agent=root_agent, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=6),
        )) as events:
            async for event in events:
                # Відповідь дослідника теж є фінальною для його вузла,
                # тому результат конвеєра беремо від останнього вузла.
                # Шлях вузла має вигляд "content_workflow@1/writer@1".
                node_name = event.node_info.path.rsplit("/", 1)[-1].split("@", 1)[0]
                if (event.is_final_response() and event.content
                        and node_name == "writer"):
                    for part in event.content.parts or []:
                        if part.text and not part.thought:
                            print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
