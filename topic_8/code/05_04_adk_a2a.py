import os

from google.adk import Agent
from google.adk.a2a.utils.agent_to_a2a import to_a2a

root_agent = Agent(
    name="report_generator",
    model=os.environ["GOOGLE_MODEL"],
    instruction=(
        "Ти генератор звітів. Створюй аналітичні звіти "
        "на основі наданих даних."
    ),
)

# Створити A2A-сумісний застосунок на основі ADK-агента
a2a_app = to_a2a(root_agent, host="127.0.0.1", port=8001)

# Далі застосунок можна віддати через uvicorn, наприклад:
# python -m uvicorn --app-dir code 05_04_adk_a2a:a2a_app --host 127.0.0.1 --port 8001
#
# Після запуску Agent Card буде доступна за адресою:
# http://127.0.0.1:8001/.well-known/agent-card.json
