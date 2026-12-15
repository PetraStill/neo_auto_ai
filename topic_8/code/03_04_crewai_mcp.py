import os
import sys
from pathlib import Path

from crewai import Agent, Crew, Task
from crewai.mcp.config import MCPServerStdio
from crewai.mcp.filters import create_static_tool_filter

def main() -> None:
    server = MCPServerStdio(
        command=sys.executable,
        args=[str(Path(__file__).with_name("02_02_demo_server.py"))],
        tool_filter=create_static_tool_filter(allowed_tool_names=["add"]),
    )
    analyst = Agent(
        role="Асистент з арифметики",
        goal="Обчислити суму за допомогою MCP",
        backstory="Перевіряє результат за допомогою інструмента add.",
        mcps=[server],
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
        max_iter=4,
    )
    task = Task(
        description="Обчисли 2 + 3 за допомогою інструмента add.",
        expected_output="Значення суми та назва використаного інструмента.",
        agent=analyst,
    )
    print(Crew(agents=[analyst], tasks=[task]).kickoff())

if __name__ == "__main__":
    main()
