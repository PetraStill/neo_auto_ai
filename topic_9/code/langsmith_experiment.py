from uuid import uuid4

from langsmith import Client
from langsmith.evaluation import evaluate

CASES = [
    {"inputs": {"query": "Що таке MCP?"}, "outputs": {"keywords": ["протокол", "інструмент"]}},
    {"inputs": {"query": "Чим A2A відрізняється від MCP?"}, "outputs": {"keywords": ["агент", "ресурс"]}},
    {"inputs": {"query": "Як увімкнути трасування LangSmith?"},
     "outputs": {"keywords": ["LANGSMITH_TRACING", "LANGSMITH_API_KEY"]}},
]
ANSWERS = {
    "Що таке MCP?": "Протокол для інтеграції з інструментами й іншими джерелами.",
    "Чим A2A відрізняється від MCP?": "A2A з’єднує агентів, а MCP дає доступ до ресурсів і інструментів.",
    "Як увімкнути трасування LangSmith?": "Встановіть LANGSMITH_TRACING і LANGSMITH_API_KEY.",
}

def demo_agent(inputs: dict) -> dict:
    return {"answer": ANSWERS.get(inputs["query"], "")}

def keyword_coverage(run, example) -> dict:
    answer = ((run.outputs or {}).get("answer") or "").casefold()
    keywords = (example.outputs or {})["keywords"]
    score = sum(word.casefold() in answer for word in keywords) / len(keywords)
    return {"key": "keyword_coverage", "score": score}

def main() -> None:
    client = Client()
    dataset = client.create_dataset(
        dataset_name=f"agent-eval-golden-demo-{uuid4().hex[:8]}",
        description="Навчальні еталонні приклади з детермінованими відповідями.",
    )
    client.create_examples(dataset_id=dataset.id, examples=CASES)
    evaluate(demo_agent, data=dataset.name, evaluators=[keyword_coverage],
             experiment_prefix="v1", client=client)
    print(f"Датасет створено: {dataset.name}")

if __name__ == "__main__":
    main()
