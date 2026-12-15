from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    name="local_http_demo",
    instructions="Локальна демонстрація Streamable HTTP.",
    host="127.0.0.1",
    port=8080,
)

@mcp.tool()
def health_check() -> str:
    """Перевірити стан сервера.

    Returns:
        Текстовий статус сервера.
    """
    return "OK: server is running"

@mcp.tool()
def process_data(data: str, operation: str = "count") -> str:
    """Обробити текстові дані.

    Args:
        data: Вхідний текст для обробки.
        operation: Операція над текстом:
            - "count"   — порахувати символи та слова
            - "upper"   — перевести текст у верхній регістр
            - "lower"   — перевести текст у нижній регістр
            - "reverse" — розвернути текст

    Returns:
        Результат обробки або повідомлення про помилку.
    """
    operations = {
        "count": lambda text: (
            f"Characters: {len(text)}, Words: {len(text.split())}"
        ),
        "upper": lambda text: text.upper(),
        "lower": lambda text: text.lower(),
        "reverse": lambda text: text[::-1],
    }

    func = operations.get(operation)
    if func is None:
        return (
            "Unknown operation. "
            "Supported operations: count, upper, lower, reverse."
        )

    return func(data)

if __name__ == "__main__":
    # Кінцева точка: http://127.0.0.1:8080/mcp
    mcp.run(transport="streamable-http")
