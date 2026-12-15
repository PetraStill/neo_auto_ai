import asyncio
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.teams import Swarm
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient


async def main() -> None:
    model_client = OpenAIChatCompletionClient(
        model="gpt-4.1-mini",
        parallel_tool_calls=False,
    )


    try:
        triage = AssistantAgent(name="triage", model_client=model_client,
            handoffs=["billing", "technical", "general"],
            description="Маршрутизатор customer support запитів.",
            system_message="Ти — triage-агент. Визнач тип запиту і передай спеціалісту. "
                           "Завжди передавай контроль відповідному агенту.")


        billing = AssistantAgent(name="billing", model_client=model_client,
            handoffs=["triage"],
            system_message="Ти — billing-спеціаліст. Допомагай з оплатою та поверненнями. "
                           "Якщо запит не billing — передай triage. Якщо вирішено — DONE.")


        technical = AssistantAgent(name="technical", model_client=model_client,
            handoffs=["triage"],
            system_message="Ти — технічний спеціаліст. Допомагай з багами та інтеграціями. "
                           "Якщо не технічний — передай triage. Якщо вирішено — DONE.")


        general = AssistantAgent(name="general", model_client=model_client,
            handoffs=["triage"],
            system_message="Ти — спеціаліст загальних питань. "
                           "Якщо потрібна інша спеціалізація — передай triage. Якщо завершено — DONE.")


        support_swarm = Swarm(
            participants=[triage, billing, technical, general],
            termination_condition=TextMentionTermination("DONE", sources=["billing", "technical", "general"]) | MaxMessageTermination(12),
        )

        await Console(support_swarm.run_stream(
            task="У мене подвійне списання з картки за березень. 49,99 долара списано двічі."
        ))
    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())
