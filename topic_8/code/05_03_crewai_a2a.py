# ── Інсталяція залежностей для CrewAI A2A ────────────────────────
# Див. точні залежності в README.md.

import os

from a2a.types import AgentSkill
from crewai import Agent
from crewai.a2a.config import A2AServerConfig, A2AClientConfig

# ── Агент як A2A Server (приймає завдання) ───────────────────────
def create_analyst() -> Agent:
    """Налаштувати виконавця для розгортання в A2A-застосунку."""
    return Agent(
        role='Data Analyst',
        goal='Аналізувати дані за запитом',
        backstory='Аналітик з досвідом у data science.',
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
        a2a=A2AServerConfig(
            skills=[
                AgentSkill(
                    id='analyze',
                    name='Data Analysis',
                    description='Аналіз структурованих даних',
                    tags=['analytics', 'data'],
                ),
            ],
        ),
    )


# ── Агент як A2A Client (делегує завдання зовнішньому агенту) ────
def create_coordinator() -> Agent:
    """Налаштувати клієнта для виклику розгорнутого агента."""
    return Agent(
        role='Project Coordinator',
        goal='Координувати роботу команди',
        backstory='Координатор проєктів.',
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
        a2a=A2AClientConfig(
            endpoint='http://127.0.0.1:8001/.well-known/agent-card.json',  # URL A2A Server
        ),
    )
