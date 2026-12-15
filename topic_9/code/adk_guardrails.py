"""Фрагмент для Google ADK. Runner і бізнес-авторизація належать застосунку."""
import os

from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

from input_validator import InputValidator
from output_validator import OutputValidator
from tool_guardrail import ToolGuardrail

def notice(text: str) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))

def input_guard(callback_context: CallbackContext, llm_request: LlmRequest) -> LlmResponse | None:
    # Політика входу: ін'єкцію, завеликий обсяг, SSN і номери карток блокуємо,
    # email і телефон маскуємо. Ліміт довжини діє на всі текстові частини одного
    # повідомлення разом, а не на кожну частину окремо.
    validator = InputValidator()
    checked_contents = []
    for content in llm_request.contents:
        parts = list(content.parts or [])
        text_positions = [i for i, part in enumerate(parts) if part.text and not part.thought]
        result = validator.validate_parts([parts[i].text for i in text_positions])
        if not result["allowed"]:
            return notice("Вхід не пройшов перевірку.")
        emptied = set()
        for i, text in zip(text_positions, result["sanitized_parts"]):
            if text != parts[i].text:
                # Фрагмент даних, розділених між частинами, може повністю зникнути.
                # Порожню текстову частину не передаємо моделі.
                parts[i] = types.Part(text=text)
                if not text:
                    emptied.add(i)
        parts = [part for i, part in enumerate(parts) if i not in emptied]
        checked_contents.append(types.Content(role=content.role, parts=parts))
    # Модель отримує лише копію із замаскованим текстом. Історію сесії не змінюємо.
    llm_request.contents = checked_contents
    return None

def output_guard(callback_context: CallbackContext, llm_response: LlmResponse) -> LlmResponse | None:
    parts = llm_response.content.parts if llm_response.content else []
    # Перевіряємо також збіги на межі текстових частин.
    text = "".join(part.text for part in parts or [] if part.text and not part.thought)
    result = OutputValidator().validate(text)
    if not result["allowed"]:
        return notice("Відповідь не пройшла перевірку.")
    if result["issues"]:
        return notice(result["sanitized"])
    return None

def build_agent(session_guard: ToolGuardrail) -> Agent:
    def tool_guard(tool: BaseTool, args: dict, tool_context: ToolContext) -> dict | None:
        if not session_guard.check(tool.name, args)["allowed"]:
            return {"error": "Інструмент або аргументи відхилено."}
        return None

    def order_status(order_id: str) -> dict:
        """Повертає фіктивний статус навчального замовлення."""
        return {"order_id": order_id, "status": "training_demo"}

    return Agent(
        name="guarded_agent", model=os.environ["GEMINI_MODEL"],
        instruction="Відповідай на запитання про статус навчального замовлення.",
        tools=[order_status],
        before_model_callback=input_guard,
        before_tool_callback=tool_guard,
        after_model_callback=output_guard,
    )
