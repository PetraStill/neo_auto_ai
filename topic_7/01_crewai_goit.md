# CrewAI — мультиагентні системи на основі ролей

CrewAI пропонує високорівневу абстракцію на основі ролей. Замість проєктування графів станів розробник описує агентів через метафору команди (crew): кожен агент має роль, ціль, передісторію, а crew координує їх взаємодію.

**Ключова перевага** — швидкість прототипування. Для типового командного процесу достатньо описати ролі, завдання й порядок виконання. CrewAI Flows дають змогу додати явні переходи й стан, коли стандартного процесу команди замало.

CrewAI започаткував Жуан Моура (João Moura). У прикладах використано CrewAI **1.15.0**, зокрема інтерфейс `LLM` для великих мовних моделей (англ. *large language models*, LLM). Серія 1.x також має інтеграції з Model Context Protocol (MCP), налаштування безпеки, режим міркування та клас `Flow` для керованих подіями процесів. Встановлюваний додаток `a2a` стосується протоколу Agent-to-Agent (A2A). [Випуск CrewAI 1.15.0](https://github.com/crewAIInc/crewAI/releases/tag/1.15.0)

## Інсталяція

**Приклад.** команди оболонки. [Файл](code/01_01_install_crewai.sh)

```bash
python -m pip install "crewai==1.15.0"
# Додаткові провайдери та інтеграції за потреби
python -m pip install "crewai[anthropic,google-genai,litellm,a2a]==1.15.0"
python -c 'from importlib.metadata import version; print(version("crewai"))'
```

CrewAI має нативні інтеграції з основними провайдерами: OpenAI працює одразу після `pip install crewai`, Anthropic і Gemini потребують додаткових пакетів (`crewai[anthropic]`, `crewai[google-genai]`), а для інших провайдерів, наприклад Mistral, потрібен LiteLLM (`crewai[litellm]`). Формат імені моделі: `'провайдер/модель'`, наприклад `'openai/gpt-4.1-mini'`, `'anthropic/claude-sonnet-4-6'`, `'gemini/gemini-3.8-flash'`.

## Архітектура: Agent, Task, Crew, Process

CrewAI має чотири базові абстракції. Відповідники в LangGraph у таблиці приблизні.

![Зв’язок агентів, завдань і командного процесу CrewAI](images/slide_08.png)

| Абстракція | Призначення | Ключові параметри | Аналог у LangGraph |
|----|----|----|----|
| Agent | Автономний виконавець з роллю | role, goal, backstory, tools, llm, max_iter | Вузол (node function) |
| Task | Одиниця роботи | description, expected_output, agent, context | Частина state + logic |
| Crew | Оркестратор команди | agents, tasks, process, memory, verbose | StateGraph (compiled) |
| Process | Стратегія виконання | sequential, hierarchical | Edges + routing |

## Agent: визначення ролей

`Agent` — модель Pydantic. Обов’язкові поля `role`, `goal` і `backstory` задають роль, мету й передісторію. CrewAI використовує їх для побудови інструкцій агенту. У прикладі `tools=[]`, тому агент опрацьовує надані матеріали й не має пошукового інструмента.

![Поля ролі, цілі та передісторії агента CrewAI](images/slide_10.png)

**Приклад.** фрагмент конфігурації. [Файл](code/01_02_agent.py)

```python
from crewai import Agent, LLM


llm_openai = LLM(model='openai/gpt-4.1-mini', temperature=0.2)


researcher = Agent(
    role='Senior Research Analyst',
    goal='Проаналізувати інформацію з наданих матеріалів '
         'і позначити твердження, що потребують перевірки',
    backstory=(
        'Ти — досвідчений аналітик з 10-річним досвідом у '
        'дослідженнях технологічних трендів. Ти завжди перевіряєш '
        'факти за наданими джерелами й надаєш структуровані звіти.'
    ),
    llm=llm_openai,
    tools=[],
    max_iter=15,
    max_rpm=10,
    verbose=True,
    allow_delegation=False,
    max_execution_time=300,
)
```

Поле `allow_delegation` визначає, чи може агент передати завдання іншому агенту. Коли `allow_delegation=True`, CrewAI за наявності інших доступних агентів додає інструменти `Delegate work to coworker` і `Ask question to coworker`.

## Task — визначення завдань і залежностей

Два обов’язкових поля — `description` (що робити) та `expected_output` (як повинен виглядати результат). Поле `description` може містити змінні шаблону у фігурних дужках: `{topic}`, `{company_name}`, які підставляються при виклику `crew.kickoff(inputs={...})`. У прикладі дослідник не має інструмента пошуку, тому завдання передає матеріали окремою змінною `{source_material}` і забороняє додавати факти поза ними. Щоб агент працював із живими джерелами, додайте йому пошуковий інструмент.

**Приклад.** фрагмент — потребує researcher, editor і write_task. [Файл](code/01_03_tasks.py)

```python
from crewai import Task

# Дані передаються під час запуску:
# crew.kickoff(inputs={'topic': '...', 'source_material': '...'})
research_task = Task(
    description=(
        'Проаналізуй надані матеріали про ринок AI-агентів. '
        'Використовуй лише їх: не додавай фактів, яких у матеріалах немає. '
        'Тема аналізу: {topic}\n\n'
        'Матеріали:\n{source_material}'
    ),
    expected_output=(
        'Структурований звіт у форматі markdown з трьома розділами: '
        'Фреймворки (таблиця), Тренди (список), Виклики (список). '
        'Якщо матеріалів для розділу бракує, напиши: '
        '«У наданих матеріалах даних немає».'
    ),
    agent=researcher,
)

# Задача зі structured output
from pydantic import BaseModel, Field

class ArticleMetadata(BaseModel):
    title: str = Field(description='Заголовок статті')
    summary: str = Field(description='Короткий опис (1-2 речення)')
    tags: list[str] = Field(description='Теги статті')
    word_count: int = Field(description='Кількість слів')

metadata_task = Task(
    description='Створити метадані для написаної статті.',
    expected_output='Метадані статті у структурованому форматі.',
    agent=editor,
    context=[write_task],
    output_pydantic=ArticleMetadata,
)
```

Параметр `context` — механізм залежностей між завданнями. Параметр `output_pydantic` дозволяє отримати структурований результат як Pydantic-модель. Параметр `human_input=True` призначений для Human-in-the-Loop: після відповіді агента CrewAI просить людину надати відгук і повторює виконання, доки відгук не буде порожнім.

> ⚠️ **Обмеження для CrewAI 1.15.0.** У цій версії виконавцем агента за замовчуванням став `AgentExecutor` (раніше — `CrewAgentExecutor`). У ньому бракує методів `_invoke_loop`, `_ainvoke_loop` і `_format_feedback_message`, які потрібні обробці відгуку людини. Через це в частини сценаріїв `human_input=True` завершується помилкою `'AgentExecutor' object has no attribute '_format_feedback_message'`. Помилку описано в [issue #6347](https://github.com/crewAIInc/crewAI/issues/6347); її виправлено в [PR #6465](https://github.com/crewAIInc/crewAI/pull/6465), і виправлення входить до **CrewAI 1.15.2** та новіших випусків. Версія 1.15.1 виправлення не містить.
>
> Є два способи діяти:
>
> 1. **Оновити пакет** до `crewai>=1.15.2` для завдань із `human_input=True`. Інші приклади теми перевірено на 1.15.0, тому після оновлення їх варто запустити повторно.
> 2. **Лишитися на 1.15.0** і явно задати старий виконавець `executor_class=CrewAgentExecutor`, як у прикладі нижче. Сам виконавець у цій версії позначено застарілим, тому під час створення агента з’явиться `DeprecationWarning`.
>
> Перед використанням у реальному процесі перевірте обраний шлях на власному сценарії: запустіть завдання, введіть непорожній відгук і переконайтеся, що агент повторив відповідь, а не завершився помилкою. Лише параметра `human_input=True` для погодження критичних дій недостатньо: рішення людини має бути перевірено в тесті.

**Приклад.** фрагмент — обхід для CrewAI 1.15.0. [Файл](code/01_06_human_input.py)

```python
from crewai import Agent, Task
from crewai.agents.crew_agent_executor import CrewAgentExecutor

reviewer = Agent(
    role='Reviewer',
    goal='Підготувати чернетку, яку людина може уточнити',
    backstory='Редактор, який враховує відгук людини.',
    llm='openai/gpt-4.1-mini',
    # Обхід помилки CrewAI 1.15.0 з AgentExecutor (issue #6347).
    # У CrewAI 1.15.2 і новіших цей рядок не потрібен.
    executor_class=CrewAgentExecutor,
)

review_task = Task(
    description='Підготуй короткий підсумок для теми: {topic}',
    expected_output='Підсумок із трьох речень.',
    agent=reviewer,
    human_input=True,
)
```

## Crew та Process: оркестрація команди

Два основних режими оркестрації:

- **Process.sequential** — завдання виконуються строго послідовно. Якщо `context` не задано, послідовне завдання отримує доступні попередні результати. Через `context=[...]` можна вибрати потрібні результати явно. Підходить для pipeline-задач: дослідження → аналіз → написання → редагування.
- **Process.hierarchical** — Crew створює менеджер-агента, який динамічно розподіляє завдання між агентами, контролює якість результатів та може перерозподілити завдання. Вимагає `manager_llm` або `manager_agent`.

![Послідовне виконання завдань і виконання з менеджером](images/slide_12.png)

> Приклад застосування ієрархічного режиму CrewAI для запуску критичної функції. Під час підготовки релізу нової функції завдання не завжди можна жорстко впорядкувати. Process.hierarchical з manager_agent делегує роботу адаптивно та повертає слабкі результати на доопрацювання — керована координація якості й пріоритетів, близька до роботи технічного ліда.

## Інструменти (Tools)

CrewAI підтримує декоратор `@tool` та наслідування `BaseTool`. Сторонній інструмент можна адаптувати до такого інтерфейсу. Завдання може задавати власний список інструментів. У прикладі пошук — заглушка, яка повертає навчальний текст. Калькулятор застосовує одну з явно дозволених операцій до двох чисел.

**Приклад.** фрагмент конфігурації. [Файл](code/01_04_tools.py)

```python
import operator

from crewai import Agent
from crewai.tools import BaseTool, tool
from pydantic import BaseModel, Field

OPERATIONS = {"add": operator.add, "subtract": operator.sub,
              "multiply": operator.mul, "divide": operator.truediv}


@tool("Demo Search")
def search_web(query: str) -> str:
    """Повертає демонстраційну відповідь для запиту без доступу до мережі."""
    return f"Демонстраційна заглушка пошуку. Запит: {query}"


class CalculatorInput(BaseModel):
    left: float = Field(allow_inf_nan=False)
    operation: str
    right: float = Field(allow_inf_nan=False)


class CalculatorTool(BaseTool):
    name: str = "Calculator"
    description: str = "Обчислює add, subtract, multiply або divide для двох чисел."
    args_schema: type[BaseModel] = CalculatorInput

    def _run(self, left: float, operation: str, right: float) -> str:
        calculate = OPERATIONS.get(operation)
        if calculate is None:
            return f"Невідома операція: {operation}."
        if operation == "divide" and right == 0:
            return "Ділення на нуль неможливе."
        return str(calculate(left, right))


analyst = Agent(
    role="Data Analyst",
    goal="Аналізувати надані дані та виконувати обчислення",
    backstory="Аналітик даних із математичною освітою.",
    tools=[search_web, CalculatorTool()],
    llm="openai/gpt-4.1-mini",
)
```

## Пам'ять у CrewAI

У CrewAI 1.15 використовується об’єднана система `Memory`. `memory=True` додає до команди стандартну пам’ять. Для власного сховища, області видимості чи моделі векторизації передайте налаштований об’єкт `Memory`. Поділ на короткострокову, довгострокову пам’ять і пам’ять про сутності описує старішу модель. [Документація CrewAI Memory](https://docs.crewai.com/en/concepts/memory)

## Guardrails: валідація результатів

Guardrail — функція, що перевіряє результат виконання та повертає tuple `(passed: bool, result)`. Якщо перевірка не пройдена, CrewAI повторює виконання (до `guardrail_max_retries` разів).

**Приклад.** фрагмент — потребує researcher. [Файл](code/01_05_guardrail.py)

```python
from crewai import Task
from crewai.tasks.task_output import TaskOutput
from typing import Any

def quality_guardrail(output: TaskOutput) -> tuple[bool, Any]:
    text = output.raw
    if len(text.split()) < 100:
        return (False, 'Результат занадто короткий. Потрібно мінімум 100 слів.')
    if not any(line.startswith('## ') for line in text.splitlines()):
        return (False, 'Результат не структурований. Додай заголовки другого рівня.')
    return (True, text)

research_task = Task(
    description='Дослідити тему: {topic}',
    expected_output='Структурований звіт мінімум 100 слів.',
    agent=researcher,
    guardrail=quality_guardrail,
    guardrail_max_retries=3,
)
```

[Завдання та guardrails у CrewAI](https://docs.crewai.com/en/concepts/tasks) · [Командні процеси](https://docs.crewai.com/en/concepts/processes) · [Провайдери LLM](https://docs.crewai.com/en/concepts/llms)
