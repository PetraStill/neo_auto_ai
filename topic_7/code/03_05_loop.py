from google.adk.agents import LlmAgent, LoopAgent
from google.adk.tools import exit_loop

MODEL = "gemini-3.8-flash"

generator = LlmAgent(
    name="generator", model=MODEL,
    instruction="Ти — автор. Створи або покращ текст. "
                "Якщо є зворотний зв'язок, врахуй його: {feedback?}.",
    output_key="draft",
)

reviewer = LlmAgent(
    name="reviewer", model=MODEL,
    instruction="Ти — рецензент. Оціни текст {draft}. "
                "Якщо текст якісний, виклич tool `exit_loop`. "
                "Якщо потрібні покращення, поверни конкретний зворотний зв'язок.",
    tools=[exit_loop],
    output_key="feedback",
)

improvement_loop = LoopAgent(
    name="improvement_loop",
    sub_agents=[generator, reviewer],
    max_iterations=5,
)
