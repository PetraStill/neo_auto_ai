# Edgeless pattern: граф майже без ребер

Command API дозволяє мінімізувати explicit edges і зробити граф «керованим рішеннями» (decision-driven). Зазвичай залишають лише **START → router** (або entry point), а далі — routing повністю всередині вузлів.

~~~python
from langgraph.graph import StateGraph, START
# END імпортуйте там, де потрібне завершення

graph = StateGraph(AgentState)

graph.add_node("router", router_node)
graph.add_node("search", search_node)
graph.add_node("calculate", calculate_node)
graph.add_node("respond", respond_node)

graph.add_edge(START, "router")

app = graph.compile()
~~~

**Коли це корисно**:

- supervisor/handoff архітектури (агенти «передають естафету» один одному);
- динамічні сценарії, де важко або незручно моделювати всі conditional edges;
- швидке прототипування складних multi-agent систем із мінімальною “павутиною” ребер.
