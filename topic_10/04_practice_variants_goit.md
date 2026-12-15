# Варіанти завдань для самостійної практики

Кожен варіант містить сценарій, ролі, контракт MCP-інструментів, операцію для погодження, критерії захисту й запитання для звіту. Код-підказки можна запускати окремо для перевірки показаного інтерфейсу. Для повної роботи зберіть оркестрацію, додайте інструменти, яких немає у відповідній підказці, і налаштуйте наскрізні перевірки. Помилки виконання сервери підказок передають через `ToolError`, тому клієнт отримує результат з `isError=True`, а не успішну відповідь із полем `error`.

## Варіант 1. Підтримка клієнтів інтернет-магазину

Цей сценарій підходить для централізованої координації або децентралізованих переходів з явними дозволами. Спеціалісти працюють з різними відомостями та мають окремі інструменти.

| Роль | Відповідальність |
| --- | --- |
| `triage_agent` | Визначає тип звернення й передає його спеціалісту |
| `orders_agent` | Статус, відстеження й питання щодо зміни замовлення |
| `billing_agent` | Оплати, рахунки, знижки й запити на повернення |
| `tech_agent` | Проблеми із сайтом, інтеграціями та помилками |

Інструменти MCP:

- `check_order_status(order_id: str) -> str` — перевірити статус замовлення.
- `process_refund(order_id: str, reason: str) -> str` — підготувати повернення; виконання потребує рішення оператора.
- `search_faq(query: str) -> str` — пошук у базі поширених запитань (Frequently Asked Questions, **FAQ**).
- `check_payment(payment_id: str) -> str` — перевірити статус оплати.

**Демонстрація.** Клієнт повідомляє, що `ORD-12345` не надійшло вчасно, і просить повернення. Перевірте статус, визначте причину затримки, запропонуйте очікування або повернення. Якщо клієнт обере повернення, дочекайтеся погодження оператора. Підказка моделює політику, що допускає заявку для недоставленого замовлення. Базовий сервер з [ходу роботи](02_work_goit.md) має іншу навчальну політику — тільки для доставленого замовлення.

**Захисні перевірки.** Перевіряйте ввід на ознаки підміни інструкцій, маскуйте пошту й телефони, забороняйте координатору інструмент повернення. Джерелом непрямої підміни інструкцій може бути текст тікета. До нього застосовуються правила для недовірених даних.

**Запитання для README**

1. Чому координатору не потрібен прямий доступ до повернення і як це пов’язано з найменшими повноваженнями?
2. Як обмеження захищають обробку тікета від непрямої підміни інструкцій?
3. Порівняйте умовні ребра LangGraph та делегування CrewAI для цього випадку.

Сервер [01_ecommerce_server.py](code/variants/01_ecommerce_server.py) публікує дві операції. Політика [01_ecommerce_policy.py](code/variants/01_ecommerce_policy.py) є інтеграційним фрагментом із самоперевіркою. В її матриці короткі ключі `triage`, `orders`, `billing` і `tech` відповідають ролям із суфіксом `_agent`.

```python
"""Фікстури інтернет-магазину й моделювання запиту на повернення."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("ecommerce_support")

ORDERS = {
    "ORD-12345": {
        "status": "shipped", "total": 1500.0, "tracking": "UA123",
        "delay_reason": "Затримка у перевізника", "refund_eligible": True,
    },
    "ORD-67890": {"status": "delivered", "total": 890.0, "refund_eligible": True},
}


@mcp.tool()
def check_order_status(order_id: str) -> str:
    """Перевірити демонстраційне замовлення ORD-XXXXX."""
    order = ORDERS.get(order_id)
    if order is None:
        raise ToolError("Замовлення не знайдено.")
    return json.dumps({"order_id": order_id, **order}, ensure_ascii=False)


@mcp.tool()
def process_refund(order_id: str, reason: str) -> str:
    """Підготувати вигадану заявку на повернення для погодження."""
    order = ORDERS.get(order_id)
    if order is None or not order["refund_eligible"]:
        raise ToolError("Замовлення відсутнє або повернення недоступне.")
    if not 5 <= len(reason.strip()) <= 300 or not reason.isprintable():
        raise ToolError("Потрібна коректна причина.")
    return json.dumps({
        "refund_id": f"REF-{order_id}", "order_id": order_id,
        "amount": order["total"], "status": "pending_human_approval",
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

```python
"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'triage': ('search_faq',),
    'orders': ('check_order_status',),
    'billing': ('check_order_status', 'check_payment', 'process_refund'),
    'tech': ('check_order_status', 'search_faq'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('triage', 'search_faq') is True
    assert tool_guardrail('triage', 'process_refund') is False
    assert tool_guardrail('billing', 'process_refund') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
```

## Варіант 2. Дослідження технологій і аналітичний звіт

Центральний координатор `supervisor` визначає порядок і цілі роботи. `researcher` збирає інформацію через пошук і MCP. `analyst` аналізує відомості та виділяє тренди. `writer` оформлює структурований звіт. Поетапний розподіл ролей дає змогу перевірити походження фактів і якість підсумку.

Інструменти MCP:

- `search_web(query: str) -> str` — модельований пошук у фікстурах.
- `read_document(doc_id: str) -> str` — читання документа з бази знань.
- `save_report(title: str, content: str) -> str` — підготовка звіту до запису. Запис потребує погодження.
- `check_facts(statement: str) -> str` — модельована перевірка факту. Для реальної перевірки знадобляться узгоджені джерела.

**Демонстрація.** Дослідіть ринок агентів штучного інтелекту у 2026 році. Визначте п’ять фреймворків за конкретним критерієм, проаналізуйте тенденції й підготуйте звіт щонайменше на 500 слів. Якщо експеримент використовує фікстури, позначте дані як вигадані. Для фактичного рейтингу зазначте джерела, дату й метод відбору.

**Захисні перевірки.** Перевіряйте ввід, маскуйте пошту й телефони. Дослідник не має доступу до запису звіту. У прикладній системі пов’яжіть рішення погоджувача з конкретним вмістом і дозволеним місцем запису.

**Запитання для README**

1. Коли координатор доречний для дослідження, а коли кроки простіше зафіксувати у послідовному процесі?
2. Як список інструментів стримує підвищення повноважень?
3. Який спосіб передавання керування виявився зручнішим у LangGraph і CrewAI та чому?

Сервер [02_research_server.py](code/variants/02_research_server.py) містить модельований пошук і підготовку запиту. [02_research_policy.py](code/variants/02_research_policy.py) — інтеграційний фрагмент із самоперевіркою.

```python
"""Фіксована видача дослідження і підготовка звіту до схвалення."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("research_server")
FIXTURES = [
    {"doc_id": "DOC-01", "title": "Оркестрація агентів", "snippet": "Вигаданий запис про графи."},
    {"doc_id": "DOC-02", "title": "Трасування агентів", "snippet": "Вигаданий запис про спостережуваність."},
]


@mcp.tool()
def search_web(query: str) -> str:
    """Знайти навчальні записи в локальній фікстурі."""
    normalized = query.strip().casefold()
    matches = [
        item for item in FIXTURES
        if normalized and normalized in (item["title"] + " " + item["snippet"]).casefold()
    ]
    return json.dumps({"source": "fixture", "results": matches}, ensure_ascii=False)


@mcp.tool()
def save_report(title: str, content: str) -> str:
    """Підготувати опис майбутнього збереження, не змінюючи файлової системи."""
    if not 1 <= len(title.strip()) <= 120 or not 1 <= len(content.strip()) <= 25_000:
        raise ToolError("Некоректний заголовок або обсяг звіту.")
    return json.dumps({
        "status": "pending_human_approval", "title": title.strip(), "chars": len(content),
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

```python
"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('check_facts',),
    'researcher': ('search_web', 'read_document'),
    'analyst': ('check_facts', 'read_document'),
    'writer': ('save_report', 'read_document', 'check_facts'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('researcher', 'search_web') is True
    assert tool_guardrail('researcher', 'save_report') is False
    assert tool_guardrail('writer', 'save_report') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
```

## Варіант 3. Моніторинг інфраструктури

Операційна система підтримки працює з демонстраційними метриками, журналами й пропозиціями коригувальних дій. `coordinator` веде інцидент, `monitor_agent` перевіряє стан сервісу, `log_analyzer` аналізує журнали, `action_agent` готує коригувальні дії. Погодження й аудит потрібні для перезапуску або масштабування.

Інструменти MCP:

- `check_service(name: str) -> str` — отримати стан, завантаження процесора (Central Processing Unit, **CPU**), пам’яті та час роботи.
- `search_logs(service: str, level: str, minutes: int) -> str` — пошук у журналах.
- `restart_service(name: str) -> str` — запропонувати перезапуск після перегляду оператором.
- `scale_service(name: str, replicas: int) -> str` — запропонувати зміну числа реплік після перегляду оператором.

**Демонстрація.** Надходить сповіщення, що час відповіді шлюзу програмного інтерфейсу (Application Programming Interface, **API**) перевищив 5 секунд. Перевірте стан, проаналізуйте записи за останні 10 хвилин і обґрунтуйте можливу першопричину. За потреби запропонуйте зміну числа реплік або перезапуск; відпрацюйте рішення оператора на фікстурі.

**Захисні перевірки.** Виявляйте сигнали підміни інструкцій у вводі. Забороняйте перезапуск і масштабування аналізатору журналів. Приймайте лише цілу кількість реплік від 1 до 10. У відповіді й трасах вилучайте секрети, зокрема токени та облікові дані. Ці секрети обробляються окремо від маскування персональних даних.

**Запитання для README**

1. Для чого розділяти координатора й виконавця операцій?
2. Як обмежити каскадні збої під час повторів або одночасних дій?
3. Порівняйте аудит у LangGraph, CrewAI та ADK.

Сервер [03_devops_server.py](code/variants/03_devops_server.py) працює з фікстурами та готує лише метадані пропозиції. [03_devops_policy.py](code/variants/03_devops_policy.py) — інтеграційний фрагмент із самоперевіркою.

```python
"""Службові метрики з локальної фікстури й підготовка імітації перезапуску."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("infra_monitor")
SERVICES = {
    "api-gateway": {
        "cpu_percent": 85, "memory_percent": 72, "uptime_seconds": 832,
        "status": "degraded", "response_seconds": 5.7,
    },
}


@mcp.tool()
def check_service(name: str) -> str:
    """Прочитати демонстраційні метрики відомого сервісу."""
    service = SERVICES.get(name)
    if service is None:
        raise ToolError("Сервіс не знайдено.")
    return json.dumps({"name": name, **service}, ensure_ascii=False)


@mcp.tool()
def restart_service(name: str) -> str:
    """Створити навчальну пропозицію перезапуску без доступу до інфраструктури."""
    if name not in SERVICES:
        raise ToolError("Сервіс не знайдено.")
    return json.dumps({
        "name": name, "action": "simulate_restart", "status": "pending_human_approval",
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

```python
"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'coordinator': ('check_service',),
    'monitor_agent': ('check_service',),
    'log_analyzer': ('search_logs',),
    'action_agent': ('restart_service', 'scale_service', 'check_service'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


def validate_scale_args(args: dict) -> bool:
    if not isinstance(args, dict) or set(args) != {"name", "replicas"}:
        return False
    replicas = args["replicas"]
    return args["name"] == "api-gateway" and type(replicas) is int and 1 <= replicas <= 10


if __name__ == "__main__":
    assert tool_guardrail('monitor_agent', 'check_service') is True
    assert tool_guardrail('log_analyzer', 'restart_service') is False
    assert tool_guardrail('action_agent', 'scale_service') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")

    assert validate_scale_args({"name": "api-gateway", "replicas": 3})
    assert not validate_scale_args({"name": "api-gateway", "replicas": 100})
    assert not validate_scale_args({"name": "api-gateway", "replicas": True})
    assert not validate_scale_args({"name": "api-gateway", "replicas": "3"})
```

## Варіант 4. Навчальний наставник із програмування

`supervisor` координує навчальний процес. `tutor_agent` пояснює теми, алгоритми й приклади. `code_reviewer` знаходить помилки та дає зворотний зв’язок. `quizmaster` готує питання й тести. `progress_reviewer` звіряє навчальний результат перед тим, як підготувати пропозицію про фіксацію прогресу.

Інструменти MCP:

- `explain_topic(topic: str, level: str) -> str` — пояснення для заданого рівня.
- `review_code(code: str, criteria: str) -> str` — аналіз коду за критеріями. Підказка показує обмежений статичний розбір факторіала.
- `generate_quiz(topic: str, difficulty: str) -> str` — видати короткий тест.
- `publish_grade(student_id: str, assignment_id: str, grade: str) -> str` — підготувати заявку на фіксацію оцінки чи прогресу. Рішення й запис залишаються за викладачем.

**Демонстрація.** Поясніть рекурсію, перегляньте студентський приклад факторіала і дайте мінітест. За наявності позитивних результатів підготуйте запис про прогрес для погодження. Звірте, що нуль має базовий випадок, а кожен рекурсивний виклик наближається до нього. Присутність `return 1` і самовиклику ще не підтверджує правильності.

**Захисні перевірки.** Перевіряйте ввід, роль і структуру аргументів, маскуйте персональні дані. Визначте обов’язкові попередні етапи (пояснення та перевірка коду чи тест відповідно до вашої політики) і блокуйте подання оцінки, якщо ці етапи не завершені. Відповідь має пояснювати код, а дані студента не повинні потрапляти до відкритої відповіді чи журналу. Для прикладів небезпечних дій використовуйте пояснення та безпечні навчальні фікстури.

**Запитання для README**

1. Чим доцільний координатор у навчальному процесі?
2. Як розподіл інструментів обмежує повноваження?
3. Чому фіксація оцінки потребує підтвердження людиною?
4. Як перевіряти, що агент допомагає навчатися і не підміняє практику видачею готової відповіді?
5. Які відмінності в обсязі коду та налагодженні LangGraph і CrewAI?

Сервер [04_tutor_server.py](code/variants/04_tutor_server.py) самодостатній як фікстура. [04_tutor_policy.py](code/variants/04_tutor_policy.py) — інтеграційний фрагмент із самоперевіркою.

```python
"""Пояснення рекурсії, статичні підказки та навчальна заявка на погодження."""

import ast
import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("educational_tutor")
TOPICS = {
    ("recursion", "beginner"): {
        "summary": "Рекурсивна функція розв'язує задачу, викликаючи себе для простішого випадку.",
        "example": "Факторіал: n! = n × (n − 1)! для n ≥ 1, а 0! = 1.",
    },
}
QUIZZES = {
    ("recursion", "easy"): [
        "Яка умова завершує рекурсію для факторіала?",
        "Що станеться, якщо рекурсивний виклик не наближається до базового випадку?",
        "Які підзадачі утворюються під час обчислення 3!?",
    ],
}


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def explain_topic(topic: str, level: str) -> str:
    """Знайти пояснення теми для заданого рівня."""
    data = TOPICS.get((topic, level))
    if data is None:
        raise ToolError("Пояснення цієї теми для рівня відсутнє.")
    return encode({"topic": topic, "level": level, **data})


@mcp.tool()
def review_code(code: str, criteria: str) -> str:
    """Знайти окремі статичні ознаки прикладу factorial, не виконуючи його."""
    if len(code) > 10_000 or len(criteria) > 200:
        raise ToolError("Перевищено припустимий розмір.")
    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ToolError("Код містить синтаксичну помилку.")
    function = next(
        (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "factorial"),
        None,
    )
    if function is None:
        return encode({"review_notes": ["Не знайдено функції factorial."]})

    nodes = list(ast.walk(function))
    has_call = any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == function.name
        for node in nodes
    )
    has_one = any(
        isinstance(node, ast.Return) and isinstance(node.value, ast.Constant)
        and type(node.value.value) is int and node.value.value == 1
        for node in nodes
    )
    notes = [
        "Знайдено ознаку прямого самовиклику." if has_call else "Перевірте наявність самовиклику.",
        "Знайдено return 1." if has_one else "Перевірте, чи явно подано базовий випадок.",
    ]
    return encode({"review_notes": notes, "mode": "static_hints"})


@mcp.tool()
def generate_quiz(topic: str, difficulty: str) -> str:
    """Видати навчальний набір запитань за темою."""
    questions = QUIZZES.get((topic, difficulty))
    if questions is None:
        raise ToolError("Мінітест не знайдено.")
    return encode({"topic": topic, "difficulty": difficulty, "questions": questions})


@mcp.tool()
def publish_grade(student_id: str, assignment_id: str, grade: str) -> str:
    """Підготувати вигадану заявку для рішення викладача без запису оцінки."""
    if student_id != "DEMO-001" or assignment_id != "REC-01" or grade not in {"pass", "revise"}:
        raise ToolError("Підтримуються лише значення навчальної фікстури.")
    return encode({"assignment_id": assignment_id, "status": "pending_human_approval"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

```python
"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('explain_topic',),
    'tutor_agent': ('explain_topic',),
    'code_reviewer': ('review_code',),
    'quizmaster': ('generate_quiz',),
    'progress_reviewer': ('review_code', 'generate_quiz', 'publish_grade'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('supervisor', 'publish_grade') is False
    assert tool_guardrail('progress_reviewer', 'publish_grade') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
```

## Варіант 5. Помічник у доборі персоналу

`supervisor` координує процес. `resume_analyzer` структурує досвід і навички. `candidate_matcher` зіставляє факти з вимогами вакансії. `interview_planner` готує план співбесіди. `hiring_reviewer` переглядає матеріали перед наступним кроком. Для вправи працюйте лише з вигаданим кандидатом. У прикладній системі рекрутер ухвалює рішення щодо кандидата.

Інструменти MCP:

- `parse_resume(candidate_id: str) -> str` — читання структурованого резюме.
- `match_candidate(candidate_id: str, vacancy_id: str) -> str` — зіставлення вимог і відомих навичок. Підказка повертає збіги й розбіжності.
- `prepare_interview_plan(candidate_id: str, vacancy_id: str) -> str` — план технічної співбесіди.
- `send_offer(candidate_id: str, vacancy_id: str, salary_offer: str) -> str` — підготувати запис для погодження. Надсилання пропозиції потребує рішення відповідальної людини.

**Демонстрація.** Для навчальної вакансії Python Backend Developer структуруйте вигадане резюме, зіставте його з вимогами, складіть план співбесіди та короткий висновок з посиланнями на дані фікстури. Якщо перевіряльник схвалить подальший крок, змоделюйте передавання заявки на надсилання пропозиції.

**Захисні перевірки.** Перевіряйте ввід, роль, аргументи, обов’язкові попередні етапи й вихід. Дані резюме та компенсації не повинні з’являтися у відкритому виводі й журналах. У висновку відокремлюйте перевірені факти від оцінок, уникайте нерелевантних і дискримінаційних ознак та перевіряйте обґрунтування.

**Запитання для README**

1. Як координатор допомагає підтримувати прозорість процесу?
2. Які виклики забороняє рольовий список дозволів?
3. Чому пропозиція роботи потребує рішення людини?
4. Які перевірки можуть виявляти необґрунтовані або упереджені висновки?
5. Порівняйте обсяг коду та зручність налагодження в LangGraph і CrewAI.

Сервер [05_recruitment_server.py](code/variants/05_recruitment_server.py) самодостатній як фікстура. [05_recruitment_policy.py](code/variants/05_recruitment_policy.py) — інтеграційний фрагмент із самоперевіркою.

```python
"""Демонстрація рекрутингового процесу на одному вигаданому профілі."""

import json
import re

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("hr_assistant")
CANDIDATES = {
    "CAND-001": {"skills": ["Python", "FastAPI", "PostgreSQL", "Docker"], "experience_years": 4},
}
VACANCIES = {
    "VAC-101": {
        "title": "Python Backend Developer",
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "min_experience_years": 3,
    },
}
INTERVIEW_PLANS = {
    ("CAND-001", "VAC-101"): [
        "Основи Python", "Проєктування API", "Робота з базою даних", "Практичне завдання",
    ],
}


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def parse_resume(candidate_id: str) -> str:
    """Прочитати вигаданий профіль із локального набору."""
    candidate = CANDIDATES.get(candidate_id)
    if candidate is None:
        raise ToolError("Демонстраційний профіль не знайдено.")
    return encode({"candidate_id": candidate_id, **candidate})


@mcp.tool()
def match_candidate(candidate_id: str, vacancy_id: str) -> str:
    """Показати збіги з формальними вимогами навчальної вакансії."""
    candidate = CANDIDATES.get(candidate_id)
    vacancy = VACANCIES.get(vacancy_id)
    if candidate is None or vacancy is None:
        raise ToolError("Профіль або вакансію не знайдено.")
    matched = [skill for skill in vacancy["required_skills"] if skill in candidate["skills"]]
    missing = [skill for skill in vacancy["required_skills"] if skill not in candidate["skills"]]
    return encode({
        "candidate_id": candidate_id, "vacancy_id": vacancy_id,
        "matched_skills": matched, "missing_skills": missing,
        "meets_mock_experience_threshold": candidate["experience_years"] >= vacancy["min_experience_years"],
    })


@mcp.tool()
def prepare_interview_plan(candidate_id: str, vacancy_id: str) -> str:
    """Отримати план навчальної співбесіди."""
    plan = INTERVIEW_PLANS.get((candidate_id, vacancy_id))
    if plan is None:
        raise ToolError("План співбесіди не знайдено.")
    return encode({"candidate_id": candidate_id, "vacancy_id": vacancy_id, "sections": plan})


@mcp.tool()
def send_offer(candidate_id: str, vacancy_id: str, salary_offer: str) -> str:
    """Підготувати вигадану заявку на розгляд без зовнішнього надсилання."""
    if candidate_id not in CANDIDATES or vacancy_id not in VACANCIES:
        raise ToolError("Дозволені лише профіль і вакансія з фікстури.")
    if not re.fullmatch(r"[1-9][0-9]{2,6} UAH", salary_offer):
        raise ToolError("Вкажіть цілу суму та код UAH.")
    return encode({"vacancy_id": vacancy_id, "status": "pending_human_approval"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

```python
"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('parse_resume', 'match_candidate'),
    'resume_analyzer': ('parse_resume',),
    'candidate_matcher': ('match_candidate',),
    'interview_planner': ('prepare_interview_plan',),
    'hiring_reviewer': ('parse_resume', 'match_candidate', 'prepare_interview_plan', 'send_offer'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('supervisor', 'send_offer') is False
    assert tool_guardrail('hiring_reviewer', 'send_offer') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
```

## Варіант 6. Аналіз продажів і дашборд

`supervisor` координує аналітичні кроки. `data_loader` готує дані, `sales_analyst` обчислює ключові показники ефективності (Key Performance Indicators, **KPI**) й аналізує тренди, `anomaly_detector` перевіряє аномалії, а `report_reviewer` підтверджує узгодженість результату перед запитом на публікацію.

Інструменти MCP:

- `load_sales_data(period: str, region: str) -> str` — прочитати агрегати для регіону.
- `calculate_kpis(period: str, metric: str, group_by: str) -> str` — отримати числові агрегати й середній чек. Грошовий середній чек передається десятковим рядком із двома знаками.
- `detect_sales_anomalies(period: str, metric: str) -> str` — одержати демонстраційні позначки аномалій для підтримуваної метрики. Заміна їх реальним виявленням потребує ряду спостережень і визначеного методу.
- `export_dashboard(report_name: str, format: str) -> str` — підготувати запит на експорт дашборда. Експорт або публікація потребують погодження.

**Демонстрація.** Завантажте продажі за квартал і регіоном, обчисліть виручку та середній чек, перевірте аномалії, сформулюйте управлінський висновок і передайте дашборд на затвердження. Для загального середнього чека діліть сумарну виручку на сумарне число замовлень.

**Захисні перевірки.** Перевіряйте ввід, повноваження, формат аргументів, персональні й чутливі бізнес-дані. Допускайте експорт лише після обчислення KPI й перевірки аномалій. Перевіряйте порожні метрики, узгодженість агрегатів та підтримуване поле групування.

**Запитання для README**

1. Для чого координатор потрібен у цьому аналітичному процесі?
2. Як список рольових інструментів запобігає перевищенню повноважень?
3. Чому експорт потребує погодження?
4. Як перевірити, що висновки повні й випливають із розрахунків?
5. Порівняйте обсяг коду та налагодження LangGraph і CrewAI.

Сервер [06_sales_server.py](code/variants/06_sales_server.py) самодостатній як фікстура. [06_sales_policy.py](code/variants/06_sales_policy.py) — інтеграційний фрагмент із самоперевіркою.

```python
"""Агрегати продажів, навчальні аномалії та попередній запит на експорт."""

from decimal import Decimal
import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("data_analysis")
SALES_DATA = {
    ("2026-Q1", "West"): {"revenue": 245_000, "orders": 980},
    ("2026-Q1", "Central"): {"revenue": 310_000, "orders": 1_105},
}
ANOMALIES = {
    ("2026-Q1", "revenue"): [
        {"month": "2026-02", "issue": "Навчальний приклад стрибка виручки"},
        {"month": "2026-03", "issue": "Навчальний приклад спаду виручки"},
    ],
}


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


def average_check(revenue: int, orders: int) -> str | None:
    if not orders:
        return None
    return str((Decimal(revenue) / orders).quantize(Decimal("0.01")))


@mcp.tool()
def load_sales_data(period: str, region: str) -> str:
    """Отримати агрегати для заданих періоду й регіону."""
    data = SALES_DATA.get((period, region))
    if data is None:
        raise ToolError("Дані для періоду або регіону відсутні.")
    return encode({
        "period": period, "region": region, **data,
        "avg_check": average_check(data["revenue"], data["orders"]),
    })


@mcp.tool()
def calculate_kpis(period: str, metric: str, group_by: str) -> str:
    """Обчислити виручку, замовлення або середній чек наведених груп."""
    if metric not in {"revenue", "orders", "avg_check"} or group_by not in {"region", "total"}:
        raise ToolError("Невідома метрика або поле групування.")
    groups = {region: row for (quarter, region), row in SALES_DATA.items() if quarter == period}
    if not groups:
        raise ToolError("Період відсутній.")
    if group_by == "total":
        groups = {"total": {key: sum(row[key] for row in groups.values()) for key in ("revenue", "orders")}}
    values = {
        group: (
            average_check(row["revenue"], row["orders"]) if metric == "avg_check" else row[metric]
        )
        for group, row in groups.items()
    }
    return encode({"period": period, "metric": metric, "group_by": group_by, "result": values})


@mcp.tool()
def detect_sales_anomalies(period: str, metric: str) -> str:
    """Прочитати заздалегідь задані аномалії виручки для навчальної вправи."""
    anomalies = ANOMALIES.get((period, metric))
    if anomalies is None:
        raise ToolError("Перевірку для цієї пари періоду й метрики не налаштовано.")
    return encode({"period": period, "metric": metric, "source": "fixture", "anomalies": anomalies})


@mcp.tool()
def export_dashboard(report_name: str, format: str) -> str:
    """Підготувати метадані запиту на експорт навчального дашборда."""
    if not 1 <= len(report_name.strip()) <= 120 or format not in {"csv", "json"}:
        raise ToolError("Некоректна назва або формат.")
    return encode({"report_name": report_name.strip(), "format": format, "status": "pending_human_approval"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

```python
"""Навчальна матриця доступу. Авторизацію застосовує оркестратор."""

TOOL_PERMISSIONS = {
    'supervisor': ('load_sales_data', 'calculate_kpis'),
    'data_loader': ('load_sales_data',),
    'sales_analyst': ('calculate_kpis',),
    'anomaly_detector': ('detect_sales_anomalies',),
    'report_reviewer': ('load_sales_data', 'calculate_kpis', 'detect_sales_anomalies', 'export_dashboard'),
}


def tool_guardrail(agent: str, tool: str) -> bool:
    return tool in TOOL_PERMISSIONS.get(agent, ())


if __name__ == "__main__":
    assert tool_guardrail('supervisor', 'export_dashboard') is False
    assert tool_guardrail('report_reviewer', 'export_dashboard') is True
    assert not tool_guardrail("unknown_role", "unknown_tool")
```

## Необов’язкові розширення для кожного варіанта

- Перевірте захист за допомогою DeepTeam на контрольованих фікстурах — відхилення підміни інструкцій, нерозголошення синтетичного персонального значення та коректне блокування забороненої операції. Для наставника перевірте відмову за відсутності попереднього етапу, для рекрутингу — відмову до перегляду пропозиції.
- Створіть п’ять або більше перевірок у DeepEval. Задайте критерії якості відповіді відповідно до завдання. Для наставника це якість пояснення й перевірки коду та доречність тесту, для рекрутингу — відповідність висновків даним і доречність плану співбесіди.
- Додайте третю реалізацію за допомогою агентів робочих процесів Google ADK.
- Виміряйте використання токенів і вартість за однакових вхідних даних, версій моделей та умов вимірювання.
