import logging

from langsmith import traceable

from input_validator import InputValidator
from output_validator import OutputValidator

logger = logging.getLogger("agent_security")

@traceable(name="security_status", run_type="chain")
def record_status(status: str, query_length: int) -> str:
    logger.info("status=%s query_length=%s", status, query_length)
    return status

def secure_pipeline(user_query: str) -> str:
    checked_input = InputValidator().validate(user_query)
    if not checked_input["allowed"]:
        record_status("input_blocked", len(user_query))
        return "Запит відхилено."
    if checked_input["issues"]:
        # Політика входу: email і телефон маскуються, далі працює лише замаскований текст.
        record_status("input_pii_masked", len(user_query))
    safe_query = checked_input["sanitized"]

    # Навчальна заглушка без виклику моделі або інструмента.
    response = f"Оброблено запит про {safe_query}."
    checked_output = OutputValidator().validate(response)
    if not checked_output["allowed"]:
        record_status("output_blocked", len(user_query))
        return "Відповідь відхилено."
    status = "output_redacted" if checked_output["issues"] else "completed"
    record_status(status, len(user_query))
    return checked_output["sanitized"]

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(secure_pipeline("MCP"))
    print(secure_pipeline("Контакт: learner@example.org"))
    print(secure_pipeline("Картка 4111 1111 1111 1111"))
