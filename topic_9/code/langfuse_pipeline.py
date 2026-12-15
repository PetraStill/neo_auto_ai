from langfuse import get_client, observe

@observe(capture_input=False, capture_output=False)
def process_query(query: str) -> str:
    return f"Processed: {query}"

@observe(capture_input=False, capture_output=False)
def analyze_sentiment(text: str) -> str:
    return "positive" if "good" in text.casefold() else "neutral"

@observe(name="full_pipeline", capture_input=False, capture_output=False)
def pipeline(query: str) -> dict[str, str]:
    processed = process_query(query)
    return {"result": processed, "sentiment": analyze_sentiment(processed)}

if __name__ == "__main__":
    client = get_client()
    try:
        print(pipeline("This is a good test"))
    finally:
        client.flush()
