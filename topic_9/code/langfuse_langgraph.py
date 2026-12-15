"""Фрагмент. Передайте скомпільований граф LangGraph із секції 02."""
from langchain_core.messages import HumanMessage
from langfuse import get_client
from langfuse.langchain import CallbackHandler

def invoke_with_tracing(app) -> dict:
    handler = CallbackHandler()
    try:
        return app.invoke(
            {"messages": [HumanMessage(content="Що таке MCP?")]},
            config={"callbacks": [handler], "metadata": {
                "langfuse_user_id": "demo-user",
                "langfuse_session_id": "demo-session",
                "langfuse_tags": ["training"],
            }},
        )
    finally:
        get_client().flush()
