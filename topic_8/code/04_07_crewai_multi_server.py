import os
import sys
from pathlib import Path

from crewai import Agent
from crewai.mcp.config import MCPServerStdio

def create_agent() -> Agent:
    directory = Path(__file__).parent
    return Agent(
        role="Асистент з аналітики",
        goal="Готувати звіти й виконувати розрахунки",
        backstory="Має інструменти для арифметики й продажів.",
        mcps=[
            MCPServerStdio(command=sys.executable, args=[str(directory / script)])
            for script in ("02_02_demo_server.py", "06_01_analytics_db.py")
        ],
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
    )
