import asyncio
from contextlib import aclosing

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.adk.agents import LlmAgent

billing_agent = LlmAgent(name="billing_specialist", model="gemini-3.8-flash",
    description="Обробляє питання щодо оплат та повернень.",
    disallow_transfer_to_peers=True,  # лише повернення до triage
    instruction="Ти — billing-спеціаліст. Якщо запит про оплату, поясни подальші кроки й заверши відповідь. Якщо запит іншого типу, передай triage.")

technical_agent = LlmAgent(name="technical_specialist", model="gemini-3.8-flash",
    description="Обробляє технічні проблеми.",
    disallow_transfer_to_peers=True,  # лише повернення до triage
    instruction="Ти — технічний спеціаліст. Якщо запит технічний, запропонуй наступний крок і заверши відповідь. Інакше передай triage.")

triage_agent = LlmAgent(name="triage", model="gemini-3.8-flash",
    description="Маршрутизатор customer support.",
    instruction="Передай питання про оплату billing_specialist, а технічне — technical_specialist. "
                "Для інших питань відповідай самостійно; якщо класифікація непевна, постав уточнення.",
    sub_agents=[billing_agent, technical_agent],
)


async def main() -> None:
    sessions = InMemorySessionService()
    await sessions.create_session(app_name="demo", user_id="u1", session_id="s1")
    message = types.Content(role="user", parts=[types.Part(text='З моєї картки двічі списали 49,99 долара. Що робити?')])
    async with Runner(agent=triage_agent, app_name="demo", session_service=sessions) as runner:
        async with aclosing(runner.run_async(
            user_id="u1", session_id="s1", new_message=message,
            run_config=RunConfig(max_llm_calls=8),
        )) as events:
            async for event in events:
                if event.is_final_response() and event.content:
                    for part in event.content.parts or []:
                        if part.text and not part.thought:
                            print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
