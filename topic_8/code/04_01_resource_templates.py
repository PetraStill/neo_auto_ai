from mcp.server.fastmcp import FastMCP

mcp = FastMCP('dynamic_server')

# ── Статичний resource ───────────────────────────────────────────
@mcp.resource('config://app')
def get_config() -> str:
    """Конфігурація додатку."""
    return 'debug=true, version=1.0'

# ── Dynamic resource template (з параметром) ─────────────────────
@mcp.resource('users://{user_id}/profile')
def get_user_profile(user_id: str) -> str:
    """Профіль користувача за ID.

    Args:
        user_id: Ідентифікатор користувача.
    """
    profiles = {
        '1': 'Alice - Data Scientist - Kyiv',
        '2': 'Bob - Developer - Lviv',
    }
    return profiles.get(user_id, f'User {user_id} not found')

# ── Dynamic resource з кількома параметрами ──────────────────────
@mcp.resource('reports://{year}/{month}')
def get_monthly_report(year: str, month: str) -> str:
    """Місячний звіт.

    Args:
        year: Рік (наприклад, "2026").
        month: Місяць (наприклад, "03").
    """
    return f'Report for {year}-{month}: revenue=$150K, orders=1200'

if __name__ == '__main__':
    mcp.run(transport='stdio')
