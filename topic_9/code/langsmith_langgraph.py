import os
from collections.abc import Callable
from typing import TypedDict

from langchain_core.messages import AnyMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

class State(TypedDict, total=False):
    messages: list[AnyMessage]
    result: str

def build_graph(answer: Callable[[list[AnyMessage]], str]):
    def agent_node(state: State) -> dict[str, str]:
        return {"result": answer(state["messages"])}

    graph = StateGraph(State)
    graph.add_node("agent", agent_node)
    graph.add_edge(START, "agent")
    graph.add_edge("agent", END)
    return graph.compile()

def main() -> None:
    model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])
    app = build_graph(lambda messages: model.invoke(messages).text)
    result = app.invoke({"messages": [HumanMessage(content="Що таке MCP?")]})
    print(result["result"])

if __name__ == "__main__":
    main()
