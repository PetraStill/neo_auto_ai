"""Async-версія ReAct агента з AsyncSqliteSaver."""

from __future__ import annotations

from typing import Any

from .config import build_llm
from .react_agent import build_react_graph, initial_react_state


async def run_async_react(user_query: str, thread_id: str = "async-demo") -> dict[str, Any]:
    """Запустити ReAct в асинхронному режимі через ainvoke."""
    try:
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    except Exception as error:  # noqa: BLE001
        raise RuntimeError("AsyncSqliteSaver недоступний у поточній версії залежностей.") from error

    llm = build_llm()
    async with AsyncSqliteSaver.from_conn_string("task_001_async_state.db") as checkpointer:
        app = build_react_graph(llm=llm, checkpointer=checkpointer)
        config = {"configurable": {"thread_id": thread_id}}
        result = await app.ainvoke(initial_react_state(user_query), config=config)
        return {
            "thread_id": thread_id,
            "final_message": str(result["messages"][-1].content),
            "steps": result.get("step_count", 0),
            "stop_reason": result.get("stop_reason", ""),
        }

