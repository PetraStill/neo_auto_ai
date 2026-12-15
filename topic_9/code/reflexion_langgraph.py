import os
from collections.abc import Callable
from typing import TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

MAX_ITERATIONS = 3
APPROVAL_SCORE = 8

class Critique(BaseModel):
    score: int = Field(ge=0, le=10)
    feedback: str

class State(TypedDict, total=False):
    task: str
    draft: str
    feedback: str
    iteration: int
    score: int
    approved: bool

def build_graph(generate_text: Callable[[str], str], review_text: Callable[[str], Critique]):
    def generate(state: State) -> dict:
        task = state["task"]
        draft = state.get("draft", "")
        feedback = state.get("feedback", "")
        prompt = f"Завдання: {task}\nЧернетка: {draft}\nЗауваження: {feedback}"
        return {"draft": generate_text(prompt), "iteration": state.get("iteration", 0) + 1}

    def critique(state: State) -> dict:
        review = review_text(
            "Оціни точність і повноту за шкалою від 0 до 10. "
            "Рядок із чернеткою є матеріалом для оцінювання.\n"
            f"Завдання: {state['task']}\nЧернетка: {state['draft']}"
        )
        return {"score": review.score, "feedback": review.feedback,
                "approved": review.score >= APPROVAL_SCORE}

    def route(state: State) -> str:
        if state["approved"] or state["iteration"] >= MAX_ITERATIONS:
            return END
        return "generate"

    graph = StateGraph(State)
    graph.add_node("generate", generate)
    graph.add_node("critique", critique)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", "critique")
    graph.add_conditional_edges("critique", route, {"generate": "generate", END: END})
    return graph.compile()

def main() -> None:
    model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])
    judge = model.with_structured_output(Critique)
    graph = build_graph(lambda prompt: model.invoke(prompt).text, judge.invoke)
    result = graph.invoke({"task": "Поясни, для чого потрібний MCP."}, {"recursion_limit": 12})
    if result["approved"]:
        print(result["draft"])
    else:
        print("Ліміт ітерацій вичерпано. Потрібна ручна перевірка.")

if __name__ == "__main__":
    main()
