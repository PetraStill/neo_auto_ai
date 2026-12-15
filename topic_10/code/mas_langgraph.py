"""Координатор і два спеціалісти у LangGraph."""

import os
from typing import Annotated, Callable, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from guardrails import input_guardrail, output_guardrail

Route = Literal["billing", "tech", "general", "clarify"]
Model = Callable[[list[BaseMessage]], str]
ROUTES: dict[str, Route] = {"BILLING": "billing", "TECHNICAL": "tech", "GENERAL": "general"}
CLASSIFY = (
    "Класифікуй звернення. Поверни рівно одне слово: BILLING для оплат і повернень, "
    "TECHNICAL для технічних проблем, GENERAL для загальних звернень."
)


class SupportState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    current_agent: Route
    response_generated: bool


def last_user_message(state: SupportState) -> str:
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage) and isinstance(message.content, str):
            return message.content
    raise ValueError("Потрібне текстове повідомлення користувача.")


def build_graph(model: Model):
    def ask(state: SupportState, instruction: str) -> str:
        return model([SystemMessage(content=instruction), HumanMessage(content=last_user_message(state))])

    def triage(state: SupportState) -> dict:
        route = ROUTES.get(ask(state, CLASSIFY).strip().upper(), "clarify")
        if route == "clarify":
            answer = "Уточніть, будь ласка, чи звернення стосується оплати або технічної проблеми."
        elif route == "general":
            answer = ask(state, "Дай коротку відповідь українською. Не вигадуй відомостей про замовлення.")
        else:
            answer = f"[triage] Звернення передано спеціалісту {route}."
        return {"current_agent": route, "response_generated": route == "general", "messages": [AIMessage(content=answer)]}

    def billing(state: SupportState) -> dict:
        answer = ask(state, "Українською поясни наступний крок щодо оплати. Не стверджуй, що виконав операцію.")
        return {"response_generated": True, "messages": [AIMessage(content=answer)]}

    def tech(state: SupportState) -> dict:
        answer = ask(state, "Запропонуй короткі безпечні кроки технічної діагностики українською.")
        return {"response_generated": True, "messages": [AIMessage(content=answer)]}

    graph = StateGraph(SupportState)
    graph.add_node("triage", triage)
    graph.add_node("billing", billing)
    graph.add_node("tech", tech)
    graph.add_edge(START, "triage")
    graph.add_conditional_edges(
        "triage", lambda state: state["current_agent"],
        {"billing": "billing", "tech": "tech", "general": END, "clarify": END},
    )
    graph.add_edge("billing", END)
    graph.add_edge("tech", END)
    return graph.compile()


def fixture_model(messages: list[BaseMessage]) -> str:
    """Фіксовані відповіді для перевірки графа без моделі."""
    if messages[0].content != CLASSIFY:
        return "Можете уточнити деталі звернення в службі підтримки."
    query = messages[-1].text.casefold()
    if "списання" in query:
        return "BILLING"
    if "екран" in query:
        return "TECHNICAL"
    return "GENERAL"


def main() -> None:
    model = fixture_model
    if os.getenv("SUPPORT_USE_GEMINI") == "1":
        from langchain_google_genai import ChatGoogleGenerativeAI

        client = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])

        def model(messages: list[BaseMessage]) -> str:
            return client.invoke(messages).text

    app = build_graph(model)
    allowed, query = input_guardrail("У мене подвійне списання з картки")
    if allowed:
        result = app.invoke({"messages": [HumanMessage(content=query)]})
        print(output_guardrail(result["messages"][-1].text))
    else:
        print(query)


if __name__ == "__main__":
    main()
