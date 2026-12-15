from mcp.server.fastmcp import FastMCP
import json

mcp = FastMCP(
    name='analytics_db',
    instructions='Сервер для аналітичної бази даних. Надає доступ до продажів та клієнтів.',
)

# Демонстраційний набір даних у пам’яті
SALES_DATA = [
    {'month': 'Jan', 'revenue': 150000, 'orders': 1200},
    {'month': 'Feb', 'revenue': 175000, 'orders': 1350},
    {'month': 'Mar', 'revenue': 210000, 'orders': 1500},
]

CUSTOMERS = [
    {'id': 1, 'name': 'TechCorp', 'segment': 'enterprise', 'revenue': 50000},
    {'id': 2, 'name': 'StartupAI', 'segment': 'startup', 'revenue': 15000},
    {'id': 3, 'name': 'DataInc', 'segment': 'enterprise', 'revenue': 35000},
]

@mcp.tool()
def query_sales(period: str = 'all') -> str:
    """Отримати дані про продажі.

    Args:
        period: Період (наприклад, "Jan", "Q1", "all").

    Returns:
        JSON з даними продажів.
    """
    period = period.strip().lower()
    if period in {'all', 'q1'}:
        return json.dumps(SALES_DATA, ensure_ascii=False)
    data = [s for s in SALES_DATA if s['month'].lower() == period]
    if not data:
        raise ValueError("Невідомий період; використайте Jan, Feb, Mar, Q1 або all")
    return json.dumps(data, ensure_ascii=False)

@mcp.tool()
def query_customers(segment: str = 'all') -> str:
    """Отримати дані про клієнтів.

    Args:
        segment: Сегмент ("enterprise", "startup", "all").

    Returns:
        JSON з даними клієнтів.
    """
    segment = segment.strip().lower()
    if segment == 'all':
        return json.dumps(CUSTOMERS, ensure_ascii=False)
    data = [c for c in CUSTOMERS if c['segment'] == segment]
    return json.dumps(data, ensure_ascii=False)

@mcp.resource('analytics://summary')
def get_summary() -> str:
    """Зведення за демонстраційною базою даних."""
    total_revenue = sum(s['revenue'] for s in SALES_DATA)
    total_orders = sum(s['orders'] for s in SALES_DATA)
    total_customers = len(CUSTOMERS)
    return (
        f'Загальний дохід: ${total_revenue:,}\n'
        f'Загальна кількість замовлень: {total_orders}\n'
        f'Кількість клієнтів: {total_customers}'
    )

if __name__ == '__main__':
    mcp.run(transport='stdio')
