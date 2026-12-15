from crewai import Agent, Task
from crewai.agents.crew_agent_executor import CrewAgentExecutor

reviewer = Agent(
    role='Reviewer',
    goal='Підготувати чернетку, яку людина може уточнити',
    backstory='Редактор, який враховує відгук людини.',
    llm='openai/gpt-4.1-mini',
    # Обхід помилки CrewAI 1.15.0 з AgentExecutor (issue #6347).
    # У CrewAI 1.15.2 і новіших цей рядок не потрібен.
    executor_class=CrewAgentExecutor,
)

review_task = Task(
    description='Підготуй короткий підсумок для теми: {topic}',
    expected_output='Підсумок із трьох речень.',
    agent=reviewer,
    human_input=True,
)
