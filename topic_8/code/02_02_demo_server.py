from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.fastmcp import FastMCP

# ── Створення сервера ───────────────────────────────────────────────
mcp = FastMCP(
    "demo_server",
    instructions="Сервер для демонстрації MCP tools, resources та prompts.",
)

# ── Tool: дія, яку може виконати агент ─────────────────────────────
@mcp.tool()
def add(a: int, b: int) -> int:
    """Додати два цілі числа.

    Args:
        a: Перше число.
        b: Друге число.

    Returns:
        Сума двох чисел.
    """
    return a + b

@mcp.tool()
def get_current_time(timezone: str = "UTC") -> str:
    """Отримати поточний час у заданому часовому поясі.

    Args:
        timezone: Часовий пояс, наприклад "UTC" або "Europe/Kyiv".

    Returns:
        Поточний час у форматі ISO 8601.
    """
    try:
        tz = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"Невідомий часовий пояс: {timezone}") from error

    return datetime.now(tz).isoformat()

# ── Resource: дані для контексту агента ────────────────────────────
@mcp.resource("config://app/settings")
def get_app_settings() -> str:
    """Повернути конфігурацію демонстраційного застосунку."""
    return (
        "app_name: Demo MCP Server\n"
        "version: 1.0.0\n"
        "debug: true\n"
        "max_retries: 3"
    )

@mcp.resource("data://users/{user_id}")
def get_user(user_id: str) -> str:
    """Повернути інформацію про користувача за ID.

    Args:
        user_id: Ідентифікатор користувача.
    """
    users = {
        "1": "Alice (admin)",
        "2": "Bob (developer)",
        "3": "Carol (analyst)",
    }
    return users.get(user_id, f"User {user_id} not found")

# ── Prompt: шаблон для ефективної взаємодії ────────────────────────
@mcp.prompt()
def code_review(code: str, language: str = "python") -> str:
    """Побудувати промпт для code review.

    Args:
        code: Код для рев'ю.
        language: Мова програмування.
    """
    return (
        f"Проведи code review для наступного {language} коду:\n\n"
        f"[ПОЧАТОК КОДУ: {language}]\n"
        f"{code}\n"
        f"[КІНЕЦЬ КОДУ]\n\n"
        "Перевір:\n"
        "1. Коректність логіки\n"
        "2. Обробку помилок\n"
        "3. Безпеку\n"
        "4. Стиль коду\n"
        "5. Продуктивність"
    )

# ── Запуск сервера ─────────────────────────────────────────────────
def main() -> None:
    # Локальний запуск через stdio
    mcp.run(transport="stdio")

    # Для віддаленого доступу через Streamable HTTP:
    # mcp.run(transport="streamable-http")

if __name__ == "__main__":
    main()
