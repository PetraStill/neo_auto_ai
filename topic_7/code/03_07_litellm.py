from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.models.lite_llm import LiteLlm

researcher = LlmAgent(name="researcher", model="gemini-3.8-flash",
    instruction="Досліди тему й підготуй набір тез.", output_key="research")

writer = LlmAgent(name="writer", model=LiteLlm(model="openai/gpt-4.1-mini"),
    instruction="На основі матеріалу {research} напиши чернетку.", output_key="article_en")

reviewer = LlmAgent(name="reviewer",
    model=LiteLlm(model="anthropic/claude-sonnet-4-6"),
    instruction="Перевір текст {article_en}. Поверни редакторський відгук.", output_key="review")

multi_model_pipeline = SequentialAgent(
    name="multi_model_pipeline",
    sub_agents=[researcher, writer, reviewer],
)
