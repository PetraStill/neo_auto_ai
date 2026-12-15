import asyncio
import os
import sys
from pathlib import Path

from google.adk import Agent, Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.genai import types
from mcp import StdioServerParameters

async def main() -> None:
    script = Path(__file__).with_name("02_02_demo_server.py")
    toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(command=sys.executable, args=[str(script)])
        ),
        tool_filter=["add", "get_current_time"],
    )
    try:
        agent = Agent(
            name="mcp_assistant",
            model=os.environ["GOOGLE_MODEL"],
            instruction="Користуйся інструментами для арифметики й часу. Відповідай українською.",
            tools=[toolset],
        )
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="mcp_demo", user_id="u1")
        msg = types.Content(role="user", parts=[types.Part(text="Порахуй 2 + 3.")])
        async with Runner(agent=agent, app_name="mcp_demo", session_service=sessions) as runner:
            async for event in runner.run_async(
                user_id="u1", session_id=session.id, new_message=msg
            ):
                if event.is_final_response() and event.content:
                    for part in event.content.parts or []:
                        if part.text:
                            print(part.text)
    finally:
        await toolset.close()

if __name__ == "__main__":
    asyncio.run(main())
