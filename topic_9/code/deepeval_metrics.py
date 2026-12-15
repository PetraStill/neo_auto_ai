import os

from deepeval import evaluate
from deepeval.metrics import AnswerRelevancyMetric, ContextualRelevancyMetric, FaithfulnessMetric
from deepeval.test_case import LLMTestCase

def example_case() -> LLMTestCase:
    return LLMTestCase(
        input="Що таке MCP?",
        actual_output=(
            "MCP (Model Context Protocol) — відкритий протокол для "
            "підключення застосунків зі штучним інтелектом до зовнішніх джерел та інструментів."
        ),
        expected_output="MCP — протокол інтеграції з зовнішніми джерелами та інструментами.",
        retrieval_context=[
            "MCP is an open protocol connecting applications with tools and data sources.",
            "MCP servers can expose resources, tools, or prompts.",
        ],
    )

def main() -> None:
    model = os.environ["OPENAI_JUDGE_MODEL"]
    metrics = [
        AnswerRelevancyMetric(threshold=0.7, model=model),
        FaithfulnessMetric(threshold=0.7, model=model),
        ContextualRelevancyMetric(threshold=0.7, model=model),
    ]
    evaluate(test_cases=[example_case()], metrics=metrics)

if __name__ == "__main__":
    main()
