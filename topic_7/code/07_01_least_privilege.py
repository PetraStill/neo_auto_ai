from crewai import Agent

# Антипатерн: надмірні повноваження
bad_agent = Agent(
    role="Researcher", goal="Дослідити тему",
    backstory="Аналітик.",
    tools=[read_local_note, delete_local_note, deploy_service],
    allow_delegation=True,
)

# Правильний підхід: лише необхідні права
good_agent = Agent(
    role="Researcher", goal="Дослідити тему",
    backstory="Аналітик.",
    tools=[read_local_note],
    allow_delegation=False,
    max_iter=5, max_execution_time=30, max_rpm=10,
)
