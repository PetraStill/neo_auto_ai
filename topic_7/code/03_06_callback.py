from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

SENSITIVE_MARKERS = ("api_key", "secret", "password")

def block_sensitive_questions(callback_context: CallbackContext,
                               llm_request: LlmRequest) -> LlmResponse | None:
    """Блокує запити, схожі на спробу отримати секрети."""
    last_user_text = ""
    if llm_request.contents and llm_request.contents[-1].role == "user":
        parts = llm_request.contents[-1].parts or []
        last_user_text = " ".join(part.text for part in parts if part.text)
    if any(marker in last_user_text.lower() for marker in SENSITIVE_MARKERS):
        return LlmResponse(
            content=types.Content(role="model",
                parts=[types.Part(text="Запит зупинено policy-guardrail.")])
        )
    return None

monitored_agent = LlmAgent(
    name="monitored_agent", model="gemini-3.8-flash",
    instruction="Ти — помічник з аудитом і базовими guardrails.",
    before_model_callback=block_sensitive_questions,
)
