# Просунуті патерни MCP

## Dynamic resource templates

MCP підтримує dynamic resources через URI templates. Це дозволяє серверу генерувати ресурси на основі параметрів — аналогічно параметризованим URL у REST API.


**Самодостатній сервер · MCP Python SDK 1.26.0** · [04_01_resource_templates.py](code/04_01_resource_templates.py)

```python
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
```

## MCP Server з Lifespan (startup/shutdown)

Для серверів, що потребують ініціалізації (підключення до БД, завантаження моделей), FastMCP підтримує lifespan context manager:


**Самодостатній сервер · MCP Python SDK 1.26.0 · імітація підключення** · [04_02_lifespan.py](code/04_02_lifespan.py)

```python
import logging
from contextlib import asynccontextmanager
from typing import Literal

from mcp.server.fastmcp import Context, FastMCP

logger = logging.getLogger(__name__)

@asynccontextmanager
async def app_lifespan(server: FastMCP):
    db = {"connected": True, "host": "localhost"}
    logger.info("Відкрито демонстраційне з’єднання")
    try:
        yield {"db": db}
    finally:
        db["connected"] = False
        logger.info("Закрито демонстраційне з’єднання")

mcp = FastMCP("db_server", lifespan=app_lifespan)

@mcp.tool()
def query_db(report: Literal["orders", "customers"], ctx: Context) -> str:
    """Отримати один із двох демонстраційних звітів."""
    db = ctx.request_context.lifespan_context["db"]
    if not db["connected"]:
        raise RuntimeError("Демонстраційне з’єднання закрито")
    return f"Звіт: {report}. Джерело: {db['host']}"

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="stdio")
```

## Тестування MCP Server

FastMCP 1.26.0 дозволяє напряму викликати асинхронні методи сервера без транспорту. `FastMCP.call_tool()` і результат `ClientSession.call_tool()` мають різні форми. Для числового результату з виведеною схемою прямий виклик повертає пару блоків сумісного результату й структурованих даних.


**Самодостатні локальні тести · MCP Python SDK 1.26.0** · [04_03_test_fastmcp.py](code/04_03_test_fastmcp.py)

```python
import asyncio
from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent

# ── Створення тестового сервера ──────────────────────────────────
mcp = FastMCP('test_server')

@mcp.tool()
def add(a: int, b: int) -> int:
    """Додати два числа."""
    return a + b

@mcp.resource('test://data')
def test_data() -> str:
    """Тестові дані."""
    return 'test data content'

# ── Тести ────────────────────────────────────────────────────────
async def test_list_tools():
    tools = await mcp.list_tools()
    assert len(tools) == 1
    assert tools[0].name == 'add'
    print('test_list_tools: PASSED')

async def test_call_tool():
    result = await mcp.call_tool('add', {'a': 5, 'b': 3})
    content, raw = result
    assert raw == {'result': 8}
    assert isinstance(content[0], TextContent)
    assert content[0].text == '8'
    print('test_call_tool: PASSED')

async def test_list_resources():
    resources = await mcp.list_resources()
    assert len(resources) == 1
    print('test_list_resources: PASSED')

async def test_read_resource():
    content = await mcp.read_resource('test://data')
    assert [part.content for part in content] == ['test data content']
    print('test_read_resource: PASSED')

async def run_tests():
    await test_list_tools()
    await test_call_tool()
    await test_list_resources()
    await test_read_resource()
    print('\nAll tests passed!')

if __name__ == "__main__":
    asyncio.run(run_tests())
```

## FastMCP Context: доступ до session та request

FastMCP надає об’єкт Context, через який tools та resources можуть отримати доступ до метаданих запиту, lifespan-ресурсів та інших деталей виконання. Тут SDK передає параметр з анотацією `Context` автоматично. Цей параметр доступний обробнику, але не входить до схеми аргументів, яку бачить клієнт.


**Самодостатній сервер · MCP Python SDK 1.26.0** · [04_04_context.py](code/04_04_context.py)

```python
import asyncio
from typing import Annotated

from pydantic import Field
from mcp.server.fastmcp import FastMCP, Context

mcp = FastMCP('context_demo')

@mcp.tool()
def get_session_info(ctx: Context) -> str:
    """Отримати інформацію про поточну сесію."""
    return (
        f'Server: {ctx.fastmcp.name}\n'
        f'Request ID: {ctx.request_id}'
    )

@mcp.tool()
async def log_and_process(data: str, ctx: Context) -> str:
    """Обробити дані з логуванням.

    Args:
        data: Дані для обробки.
    """
    await ctx.info('Почато оброблення тексту')
    result = f'Processed: {data.upper()}'
    return result

@mcp.tool()
async def send_progress(steps: Annotated[int, Field(ge=1, le=50)], ctx: Context) -> str:
    """Виконати задачу з відображенням прогресу.

    Args:
        steps: Кількість кроків.
    """
    for i in range(steps):
        # Надіслати progress notification клієнту
        await ctx.report_progress(
            progress=i + 1,
            total=steps,
        )
        await asyncio.sleep(0.1)
    return f'Completed {steps} steps'

if __name__ == '__main__':
    mcp.run(transport='stdio')
```

Метод ctx.report_progress() дозволяє серверу повідомляти клієнта про прогрес довготривалих операцій. Це особливо корисно для tools, що обробляють великі обсяги даних або виконують мережеві запити. У 1.x клієнт має надати маркер прогресу для конкретного виклику. Прогрес не є гарантією доставки чи можливості відновити виконання.

## MCP з async tools: робота з базами даних та API

Для I/O-bound операцій (HTTP-запити, робота з БД) FastMCP підтримує async tools. Це дозволяє серверу ефективно обробляти кілька запитів одночасно.


**Самодостатній сервер · MCP Python SDK 1.26.0 та aiosqlite 0.22.1** · [04_05_async_tools.py](code/04_05_async_tools.py)

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import aiosqlite
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("async_demo")
# Повний список джерел визначає застосунок. Клієнт передає лише назву.
SOURCES = {"example": "https://example.com/"}
REPORTS = {"orders": "SELECT id, label FROM orders ORDER BY id"}

@mcp.tool()
async def fetch_url(source: Literal["example"]) -> str:
    """Прочитати до 5000 символів із дозволеного HTTPS-джерела."""
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        async with client.stream("GET", SOURCES[source]) as response:
            response.raise_for_status()
            chunks = []
            remaining = 5000
            async for chunk in response.aiter_text():
                chunks.append(chunk[:remaining])
                remaining -= len(chunks[-1])
                if remaining == 0:
                    break
            return "".join(chunks)

@mcp.tool()
async def query_db(report: Literal["orders"]) -> str:
    """Прочитати звіт про замовлення з локальної демонстраційної SQLite."""
    with TemporaryDirectory() as workdir:
        path = Path(workdir) / "demo.db"
        async with aiosqlite.connect(path) as database:
            await database.execute("CREATE TABLE orders (id INTEGER, label TEXT)")
            await database.execute("INSERT INTO orders VALUES (?, ?)", (1, "Демо"))
            await database.commit()
        async with aiosqlite.connect(path.as_uri() + "?mode=ro", uri=True) as database:
            database.row_factory = aiosqlite.Row
            async with database.execute(REPORTS[report]) as cursor:
                return json.dumps([dict(row) for row in await cursor.fetchall()], ensure_ascii=False)

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

Захисні межі прикладу — фіксований набір дозволених джерел, заборона перенаправлень і проміжна база з повторним відкриттям у режимі `mode=ro`. Для запиту до SQL (Structured Query Language) інструмент приймає назву звіту, а сервер вибирає наперед визначений запит. Для реальної бази додайте права читання в самій базі, обмеження обсягу результату й параметри замість конкатенації рядків. [OWASP MCP Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html)

## MCP Server з HTTP transport (Streamable HTTP)

Для віддаленого розгортання MCP-сервера підходить Streamable HTTP transport замість stdio (детальне порівняння transport-механізмів — у розділі «MCP Transport» вище). Це дозволяє серверу працювати як HTTP-сервіс, до якого можуть підключатися кілька клієнтів одночасно.


**Самодостатній сервер · MCP Python SDK 1.26.0 · локальний HTTP** · [04_06_streamable_http.py](code/04_06_streamable_http.py)

```python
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
```


Сервер слухає тільки локальний інтерфейс. Для віддаленого доступу застосуйте перевірку Origin, захищене з’єднання та авторизацію. Стан сесії залежить від конфігурації та версії. [Правила Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
## Composing MCP Servers: multi-server архітектура

У реальних системах агент часто підключається до кількох MCP-серверів одночасно. Наприклад: filesystem для роботи з файлами, PostgreSQL для даних, GitHub для коду. Кожен фреймворк підтримує це по-різному.


**Фрагмент програми · Google ADK 2.14.0 · передайте керування Runner усередині контексту** · [04_07_adk_multi_server.py](code/04_07_adk_multi_server.py)

```python
import os
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from google.adk import Agent
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from mcp import StdioServerParameters

@asynccontextmanager
async def multi_mcp_agent():
    async with AsyncExitStack() as stack:
        toolsets = []
        for script, names in [
            ("02_02_demo_server.py", ["add"]),
            ("06_01_analytics_db.py", ["query_sales"]),
        ]:
            params = StdioServerParameters(
                command=sys.executable, args=[str(Path(__file__).with_name(script))]
            )
            toolset = McpToolset(
                connection_params=StdioConnectionParams(server_params=params),
                tool_filter=names,
            )
            stack.push_async_callback(toolset.close)
            toolsets.append(toolset)

        yield Agent(
            name="multi_mcp_assistant",
            model=os.environ["GOOGLE_MODEL"],
            instruction="Користуйся відповідним інструментом для підрахунків і звітів.",
            tools=toolsets,
        )
```

**Фрагмент програми · CrewAI 1.15.0 · передайте агента завданню Task** · [04_07_crewai_multi_server.py](code/04_07_crewai_multi_server.py)

```python
import os
import sys
from pathlib import Path

from crewai import Agent
from crewai.mcp.config import MCPServerStdio

def create_agent() -> Agent:
    directory = Path(__file__).parent
    return Agent(
        role="Асистент з аналітики",
        goal="Готувати звіти й виконувати розрахунки",
        backstory="Має інструменти для арифметики й продажів.",
        mcps=[
            MCPServerStdio(command=sys.executable, args=[str(directory / script)])
            for script in ("02_02_demo_server.py", "06_01_analytics_db.py")
        ],
        llm=f"gemini/{os.environ['GOOGLE_MODEL']}",
    )
```

## Налагодження інтеграцій MCP: типові проблеми та рішення

Налагодження інтеграцій MCP має свою специфіку: проблеми можуть бути на рівні transport (з’єднання), protocol (JSON-RPC), server (логіка tools), або agent (LLM не розуміє tool). Систематичний підхід до налагодження:

| Симптом | Можлива причина | Як діагностувати | Рішення |
|----|----|----|----|
| Агент не бачить MCP tools | Помилка підключення до сервера | MCP Inspector:`npx @modelcontextprotocol/inspector` | Перевірити `command`, `args`, `env`у `StdioServerParameters` |
| Tool call повертає помилку | Невалідні arguments від LLM | Вивести дозволені поля й типи в stderr без секретів | Покращити `description` та `type hints` у tool |
| Агент не викликає потрібний tool | Погана description інструменту | Перевірити tool description через `list_tools()` | Переписати description з прикладами використання(див. сценарій SupportAI вище) |
| Timeout при tool call | Сервер працює повільно | Виміряти час виконання tool окремо | Оптимізувати серверну логіку; збільшити timeout |
| Resource повертає порожній результат | Невірний URI або параметри | Спробувати `read_resource()` напряму через MCP Inspector | Перевірити URI format та template parameters |
| Server падає при запуску | Помилка в Python коді або залежностях | Запустити сервер вручну:`python server.py` | Виправити помилку; встановити залежності |
| LLM "галюцинує" параметри | Нечіткий JSON Schema | Перевірити автоматично згенерований schema | Додати `Field(description=...)` або docstring з прикладами |

## Рекомендований порядок налагодження

1.  Запустити сервер вручну і перевірити, що він стартує без помилок;
2.  Протестувати через MCP Inspector — всі tools видимі та працюють;
3.  Протестувати через Python MCP Client (ClientSession) — tool calls повертають правильні результати;
4.  Підключити до агента та перевірити, що LLM правильно розуміє tools.

## Logging та tracing для MCP

Для production MCP-серверів критично важливе журналювання. FastMCP підтримує вбудоване логування через параметр log_level. Для детального трасування рекомендується додати власне логування в кожен tool.


**Самодостатній сервер · MCP Python SDK 1.26.0 · журнали в stderr** · [04_08_logging.py](code/04_08_logging.py)

```python
import logging
from mcp.server.fastmcp import FastMCP

# ── Налаштування логування ───────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
)
logger = logging.getLogger('mcp_server')

mcp = FastMCP(name='logged_server', log_level='INFO')

@mcp.tool()
def search(query: str) -> str:
    """Пошук даних.

    Args:
        query: Пошуковий запит.
    """
    logger.info("Пошуковий запит отримано")
    return f"Результати для: {query}"

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

Для MCP-серверів, що працюють через stdio, логи потрібно направляти у stderr (а не stdout, який зайнятий JSON-RPC комунікацією). FastMCP робить це автоматично.

## Performance considerations для MCP

MCP-інтеграції додають latency до кожного tool call. Для оптимізації:

- **Кешування:** якщо MCP resource рідко змінюється, кешуйте результати на стороні клієнта. У редакції 2025-11-25 окремий сервер може оголосити підписки на зміни ресурсів. Для 2026-07-28 звірте можливості й механізм оновлень конкретного клієнта.
- **Batch operations:** замість 10 окремих tool calls, створіть один tool, що обробляє batch запитів. Наприклад, bulk_search(queries: list\[str\]) замість 10 x search(query).
- **Connection pooling:** для HTTP transport тримайте з’єднання відкритим (keep-alive). Для stdio — запускайте сервер один раз і перевикористовуйте.
- **Lazy loading:** не завантажуйте всі resources при ініціалізації. Використовуйте resource templates для on-demand отримання даних.
- **Timeout management:** встановлюйте розумні timeouts для кожного tool call. Тайм-аут залежить від транспорту, SDK та виклику. У `ClientSession` можна явно задати `read_timeout_seconds` як `timedelta`, а для окремого виклику — `read_timeout_seconds` у `call_tool()`. Для повільних tools (БД-запитів, API calls) може знадобитися збільшення.

*Ми розглянули MCP як протокол підключення агента до зовнішніх ресурсів (agent-to-tool). Тепер перейдемо до протоколу міжагентної комунікації — Agent-to-Agent Protocol (A2A), який вирішує іншу фундаментальну проблему: як агенти різних фреймворків та організацій взаємодіють між собою.*
