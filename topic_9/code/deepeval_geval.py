import os

from deepeval import evaluate
from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams, ToolCall

def metric_pair(model: str) -> list[GEval]:
    answer_quality = GEval(
        name="Agent Response Quality",
        evaluation_steps=[
            "Зіставити факти з еталонною відповіддю.",
            "Перевірити повноту, структуру й відсутність непідтверджених фактів.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        threshold=0.7, model=model,
    )
    tool_quality = GEval(
        name="Tool Usage Quality",
        evaluation_steps=[
            "Зіставити назву й аргументи фактичного та очікуваного викликів.",
            "Перевірити, що фінальна відповідь відповідає фактичному результату інструмента.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.TOOLS_CALLED, SingleTurnParams.EXPECTED_TOOLS,
        ],
        threshold=0.8, model=model,
    )
    return [answer_quality, tool_quality]

def example_case() -> LLMTestCase:
    return LLMTestCase(
        input="Яка ціна GOOGL у тестовій котировці за 1 січня 2026 року?",
        actual_output="У тестовій котировці GOOGL коштує 185,50 долара США.",
        expected_output="У фіктивному наборі ціна GOOGL — USD 185,50.",
        tools_called=[ToolCall(
            name="lookup_test_quote", input_parameters={"symbol": "GOOGL", "date": "2026-01-01"},
            output={"usd": 185.50},
        )],
        expected_tools=[ToolCall(
            name="lookup_test_quote", input_parameters={"symbol": "GOOGL", "date": "2026-01-01"},
        )],
    )

if __name__ == "__main__":
    evaluate(test_cases=[example_case()], metrics=metric_pair(os.environ["OPENAI_JUDGE_MODEL"]))
