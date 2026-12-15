from langfuse import get_client

def main() -> None:
    client = get_client()
    prompt = client.get_prompt(name="agent_system_prompt", version=3, type="text")
    system_message = prompt.compile(agent_name="Customer Support Agent", language="Ukrainian")
    print(system_message)

if __name__ == "__main__":
    main()
