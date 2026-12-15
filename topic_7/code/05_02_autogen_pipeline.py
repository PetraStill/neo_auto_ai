import asyncio
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.messages import TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.models.openai import OpenAIChatCompletionClient


async def main() -> None:
    model_client = OpenAIChatCompletionClient(
        model="gpt-4.1-mini",
    )
    try:
        researcher = AssistantAgent(name="researcher", model_client=model_client,
            system_message="Структуруй факти з запиту й передай аналіз авторові.")
        writer = AssistantAgent(name="writer", model_client=model_client,
            system_message="Напиши статтю на основі дослідження. Коли завершиш — TERMINATE.")
        team = RoundRobinGroupChat(participants=[researcher, writer],
            termination_condition=TextMentionTermination("TERMINATE", sources=["writer"]) | MaxMessageTermination(6))

        result = await team.run(task='Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.')
        articles = [
            message.content for message in result.messages
            if isinstance(message, TextMessage) and message.source == "writer"
        ]
        if not articles:
            raise RuntimeError(f"Автор не підготував статтю: {result.stop_reason}")
        print(articles[-1].rstrip().removesuffix("TERMINATE").rstrip())
    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())
