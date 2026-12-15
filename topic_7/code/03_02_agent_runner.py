import asyncio
from contextlib import aclosing

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from google.adk.agents import Agent

agent = Agent(
    name="assistant",
    model="gemini-3.8-flash",
    instruction="Ти — корисний помічник. Відповідай коротко й чітко.",
)


async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(text='Що таке мультиагентна система?')])
    async with Runner(agent=agent, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=4),
        )) as events:
            async for event in events:
                if event.is_final_response() and event.content:
                    for part in event.content.parts or []:
                        if part.text and not part.thought:
                            print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
