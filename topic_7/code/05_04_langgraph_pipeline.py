from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from langchain_openai import ChatOpenAI

class PipelineState(TypedDict):
    topic: str
    research: str
    article: str

llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0)

def research_node(state: PipelineState) -> dict:
    response = llm.invoke(f"Опрацюй факти з цього завдання: {state['topic']}. Поверни стислий аналіз.")
    return {"research": response.text}

def writer_node(state: PipelineState) -> dict:
    response = llm.invoke(f"Напиши статтю на основі аналізу:\n{state['research']}")
    return {"article": response.text}

builder = StateGraph(PipelineState)
builder.add_node("researcher", research_node)
builder.add_node("writer", writer_node)
builder.add_edge(START, "researcher")
builder.add_edge("researcher", "writer")
builder.add_edge("writer", END)
app = builder.compile()

if __name__ == "__main__":
    result = app.invoke({"topic": 'Підготуй коротку статтю українською про AI Agents. Використай навчальні факти: CrewAI організовує завдання та ролі, Microsoft AutoGen AgentChat обмінюється повідомленнями, Google ADK має агентів робочих процесів, а LangGraph описує переходи у графі стану.', "research": "", "article": ""})
    print(result["article"])
