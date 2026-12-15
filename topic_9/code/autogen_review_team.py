import asyncio

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import FunctionalTermination, TimeoutTermination
from autogen_agentchat.messages import TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.models.replay import ReplayChatCompletionClient

def approved(messages) -> bool:
    return any(
        isinstance(message, TextMessage)
        and message.source == "reviewer"
        and message.content.strip() == "APPROVE"
        for message in messages
    )

async def main() -> None:
    client = ReplayChatCompletionClient(["Навчальна чернетка.", "APPROVE"])
    try:
        team = RoundRobinGroupChat(
            [AssistantAgent("writer", model_client=client),
             AssistantAgent("reviewer", model_client=client)],
            max_turns=4,
            termination_condition=FunctionalTermination(approved) | TimeoutTermination(10),
        )
        result = await asyncio.wait_for(team.run(task="Підготуй і перевір чернетку."), timeout=12)
        print("Погоджено." if approved(result.messages) else "Потрібна ручна перевірка.")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())
