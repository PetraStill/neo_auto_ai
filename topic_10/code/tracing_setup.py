"""Вибіркове трасування перевірок у LangSmith або Langfuse."""

import argparse
import os

from guardrails import input_guardrail, output_guardrail


def sample_input() -> dict[str, bool]:
    allowed, _ = input_guardrail("Перевірте замовлення ORD-001.")
    return {"allowed": allowed}


def sample_output() -> dict[str, bool]:
    return {"masked": "[EMAIL_REDACTED]" in output_guardrail("test@example.com")}


def main(backend: str) -> None:
    if backend == "langsmith":
        from langsmith import Client, traceable

        client = Client()

        try:
            print(traceable(name="input_guardrail", client=client)(sample_input)())
            print(traceable(name="output_guardrail", client=client)(sample_output)())
        finally:
            client.flush()
    elif backend == "langfuse":
        from langfuse import get_client, observe

        try:
            print(observe(name="input_guardrail", capture_input=False)(sample_input)())
            print(observe(name="output_guardrail", capture_input=False)(sample_output)())
        finally:
            get_client().flush()
    else:
        print(sample_input(), sample_output())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("local", "langsmith", "langfuse"), default="local")
    selected = parser.parse_args().backend
    required = {
        "langsmith": ("LANGSMITH_API_KEY",),
        "langfuse": ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"),
    }
    for key in required.get(selected, ()):
        if not os.getenv(key):
            parser.error(f"Задайте змінну середовища {key}.")
    main(selected)
