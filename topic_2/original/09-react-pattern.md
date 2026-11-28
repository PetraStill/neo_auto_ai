# ReAct патерн — в деталях

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52488416)  
Дата збереження — 2026-11-28

У вступі ми зазначили, що ReAct є базовим патерном агентної поведінки, який природно виникає, щойно інструменти стають доступними. Тепер розглянемо цей патерн детально: його формальну структуру, внутрішню механіку, відмінності від суміжних підходів та практичну реалізацію в коді.

ReAct (Reasoning + Acting) — патерн, запропонований Yao et al. у 2022 році ([стаття](https://arxiv.org/pdf/2210.03629) «ReAct: Synergizing Reasoning and Acting in Language Models»).

  

> **Його ключова ідея: модель чергує три типи кроків у циклі, поки не досягне фінальної відповіді або не вичерпає ліміт ітерацій.**

  

На відміну від «простого» промптингу, де модель генерує відповідь за один прохід, ReAct перетворює LLM на ітеративний агент, здатний отримувати нову інформацію через інструменти та коригувати свої рішення на основі спостережень.

  

## **Три компоненти циклу**

<div id="ahnlw">

| Компонент | Опис | Приклад |
|----|----|----|
| **Thought (Міркування)** | LLM аналізує поточну ситуацію, наявну інформацію та формує рішення про наступний крок. Це внутрішній «ланцюг думок» (chain-of-thought), який може бути як явним текстом, так і неявною частиною генерації. | «Користувач запитує про погоду в Києві. Мені потрібно викликати get_weather з параметром city='Kyiv'.» |
| **Action (Дія)** | LLM генерує структурований виклик інструменту (tool call) з конкретними параметрами. Runtime виконує інструмент відповідно до контракту. | get_weather(city="Kyiv", unit="celsius") |
| **Observation (Спостереження)** | Результат виконання інструменту повертається моделі як нове повідомлення (ToolMessage). Ця інформація стає частиною контексту для наступної ітерації. | {"temp": 5, "condition": "cloudy", "humidity": 78} |

</div>

  

> ⚠️ **Важливий нюанс:**  
> У сучасних реалізаціях на базі tool calling API компонент Thought часто є неявним. Модель виконує міркування всередині свого генеративного процесу, а назовні повертає лише Action (tool call) або Final Answer (текстову відповідь). В [оригінальній роботі](https://arxiv.org/pdf/2210.03629) Yao et al. Thought був явним текстовим кроком. У Anthropic API з'явилася функція [interleaved thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking), яка робить Thought знову явним і доступним для інспекції розробником.

  

  

## **Принципова різниця між ReAct та Chain-of-Thought**

Chain-of-Thought (CoT) та ReAct вирішують різні задачі. CoT покращує якість міркувань за рахунок «розгортання» проміжних кроків у тексті, але не виходить за межі інформації, наявної у контексті. ReAct додає до міркувань дії — можливість отримати нові дані ззовні. Це фундаментальна відмінність:

<div id="ci0mz">

| Аспект | Chain-of-Thought | ReAct |
|----|----|----|
| **Що генерує** | Лише текст (міркування) | Міркування + виклики інструментів |
| **Зовнішня інформація** | Тільки з контексту промпту та ваг моделі | Отримує нові дані через tools у реальному часі |
| **Режим генерації** | Одноразовий прохід | Ітеративний цикл до завершення або ліміту |
| **Фактичні помилки** | Галюцинації — модель «вигадує» факти | Може перевірити факти через перевірювані виклики |
| **Типове застосування** | Логічні задачі, математика, reasoning benchmarks | Задачі з потребою у зовнішніх даних, API, діях |
| **Кількість кроків** | 1 (або фіксована кількість у multi-step CoT) | Від 1 до max_steps, визначається динамічно |

</div>

  

  

![](images/09-01.png)

[*Джерело*](https://orq.ai/blog/what-is-chain-of-thought-prompting)

  

На практиці ці підходи не є взаємовиключними: ReAct-агент використовує chain-of-thought всередині кожного Thought-кроку. Тобто CoT — це «двигун міркувань», а ReAct — «цикл, який з'єднує міркування з діями».

  

## **Повний цикл ReAct — розгорнутий приклад**

Розглянемо покроковий приклад опрацювання та реалізації запиту: «*Порівняй погоду в Києві та Варшаві і порадь, де краще провести вихідні*».

<div id="64bwe">

| \# | Тип | Зміст |
|----|----|----|
| 1 | **Thought** | Мені потрібно дізнатися погоду в двох містах. Почну з Києва. |
| 2 | **Action** | get_weather(city="Kyiv", unit="celsius", include_forecast=True) |
| 3 | **Observation** | {"temp": 5, "forecast": \[{"day": "Sat", "temp": 7}, {"day": "Sun", "temp": 9}\]} |
| 4 | **Thought** | Маю дані для Києва. Тепер потрібна погода у Варшаві. |
| 5 | **Action** | get_weather(city="Warsaw", unit="celsius", include_forecast=True) |
| 6 | **Observation** | {"temp": 3, "forecast": \[{"day": "Sat", "temp": 4}, {"day": "Sun", "temp": 6}\]} |
| 7 | **Thought** | Маю дані обох міст. Київ тепліший (7-9°C проти 4-6°C). Можу сформувати рекомендацію. |
| 8 | **Final Answer** | У Києві на вихідних буде тепліше: 7-9°C проти 4-6°C у Варшаві. Для прогулянок рекомендую Київ. |

</div>

  

> ⚠️ **Зверніть увагу!**  
> Кроки 2 і 5 могли б виконуватися паралельно, якщо модель підтримує parallel tool calling (GPT-5.2, Claude Sonnet 5.5, Gemini 3.x). У такому разі модель повертає два tool_call блоки за один response, а runtime виконує обидва виклики і повертає обидва результати. Це зменшує кількість раундтрипів з 8 до 6 кроків.

  

  

## **Реалізація ReAct у LangChain та LangGraph**

LangGraph — це фреймворк для побудови stateful workflow на основі графів, розроблений командою LangChain. Він надає як низькорівневий API (StateGraph — вузли, ребра, conditional routing), так і prebuilt-компоненти для типових патернів. ReAct-агент — найбільш використовуваний prebuilt-патерн у LangGraph.

  

- **Декоратор** **`@tool`** **у LangChain.**

Перш ніж будувати агента, потрібно визначити інструменти. У попередніх розділах ми розглядали контракт інструмента, JSON Schema та Pydantic-валідацію. LangChain надає декоратор `@tool` з модуля `langchain_core.tools`, який автоматизує цей процес: він перетворює звичайну Python-функцію в об'єкт Tool, витягуючи назву з імені функції, опис із docstring та JSON Schema з type annotations.

  

- **Базовий** **`@tool`** **з docstring.**

``` python
from langchain_core.tools import tool

@tool
def get_weather(city: str, unit: str = "celsius") -> str:
    """Отримати поточну погоду для заданого міста.

    Args:
        city: Назва міста англійською
        unit: Одиниця виміру температури (celsius або fahrenheit)
    """
    weather_data = {"Kyiv": 5, "Warsaw": 3, "London": 8}
    temp = weather_data.get(city, 15)
    return f"Температура у {city}: {temp}°{'C' if unit == 'celsius' else 'F'}, хмарно"

# Автоматично створений Tool:
print(get_weather.name)         # "get_weather"
print(get_weather.description)  # "Отримати поточну погоду для заданого міста."
```

  

Декоратор `@tool` генерує ту саму JSON Schema, яку ми раніше описували вручну у розділі «Tool як контракт». Type hints перетворюються на properties, default-значення — на default у схемі, а docstring — на description. Це «єдине джерело правди», про яке ми говорили у розділі про Pydantic.

  

- **`@tool`** **з Pydantic-схемою (args_schema).**

Для складніших параметрів з валідацією, `enum`, `pattern` та обмеженнями (все, що ми розглядали у розділі про Pydantic v2) використовується `args_schema`:

``` python
from pydantic import BaseModel, Field, ConfigDict
from langchain_core.tools import tool
from enum import Enum

class CabinClass(str, Enum):
    economy = "economy"
    business = "business"
    first = "first"

class SearchFlightsArgs(BaseModel):
    """Аргументи для пошуку рейсів."""
    model_config = ConfigDict(extra="forbid")
    
    origin: str = Field(
        description="IATA-код аеропорту вильоту (3 великі літери)",
        pattern=r"^[A-Z]{3}$"
    )
    destination: str = Field(
        description="IATA-код аеропорту прибуття (3 великі літери)",
        pattern=r"^[A-Z]{3}$"
    )
    date: str = Field(description="Дата вильоту у форматі YYYY-MM-DD")
    cabin: CabinClass = Field(
        default=CabinClass.economy,
        description="Клас обслуговування"
    )

@tool(args_schema=SearchFlightsArgs)
def search_flights(origin: str, destination: str,
                   date: str, cabin: str = "economy") -> str:
    """Пошук доступних авіарейсів між аеропортами на задану дату."""
    return f"Знайдено 3 рейси {origin}->{destination} на {date}"
```

  

Тут Pydantic-модель `SearchFlightsArgs` виконує одночасно три ролі, про які ми говорили:

- JSON Schema для моделі (щоб вона знала, які параметри передавати);
- runtime-валідатор (перевірка `pattern`, `enum`, `extra='forbid'` до виконання);
- документація (description кожного поля видно у моделях).

  

- **create_react_agent: готовий ReAct-агент на LangGraph**

LangChain надає готову реалізацію ReAct-агента через create_agent з модуля langchain.agents (вона замінила застарілу create_react_agent з langgraph.prebuilt). Ця функція створює граф із двома основними вузлами (agent для виклику LLM і tools для виконання інструментів) та умовним ребром між ними (conditional edge), яке перевіряє наявність tool calls.

``` python
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain.agents import create_agent


# ── Інструменти (визначені раніше) ──
@tool
def get_weather(city: str, unit: str = "celsius") -> str:
    """Отримати поточну погоду для заданого міста.
    
    Args:
        city: Назва міста англійською
        unit: Одиниця виміру (celsius або fahrenheit)
    """
    weather_data = {"Kyiv": 5, "Warsaw": 3, "London": 8}
    temp = weather_data.get(city, 15)
    return f"Температура у {city}: {temp}°C, хмарно"


@tool
def calculate(expression: str) -> str:
    """Обчислити математичний вираз.
    
    Args:
        expression: Вираз, наприклад '2 + 2 * 3'
    """
    try:
        import ast
        return str(ast.literal_eval(expression))
    except (ValueError, SyntaxError):
        try:
            # Безпечне обчислення без доступу до builtins
            return str(eval(expression, {"__builtins__": {}}, {}))
        except Exception as e:
            return f"Помилка обчислення: {e}"


# ── Створення агента ──
model = ChatOpenAI(model="gpt-5.4-mini")  # GPT-5.x — reasoning-моделі, temperature не передаємо


agent = create_agent(
    model=model,
    tools=[get_weather, calculate],
    system_prompt="Ти — корисний асистент. Відповідай українською.",
)


# ── Виклик ──
result = agent.invoke({
    "messages": [
        {"role": "user",
         "content": "Яка різниця температур між Києвом та Лондоном?"}
    ]
})


for msg in result["messages"]:
    content = msg.text[:200] if msg.text else str(msg.tool_calls)
    print(f"[{msg.type}] {content}")
```

  

> 💡У LangGraph v1.0+ (з жовтня 2025) з'явився новий API create_agent з модуля langchain.agents, який пропонує гнучку систему middleware. Функцію create_react_agent з langgraph.prebuilt позначено як застарілу (deprecated): вона ще працює, але її планують прибрати в LangGraph 2.0. Офіційна заміна — create_agent (у ньому параметр prompt називається system_prompt). Для нових проєктів використовуйте create_agent.

  

  

## **ReAct з нуля на LangGraph**

Для production-систем часто потрібен повний контроль над поведінкою агента: кастомна логіка маршрутизації, лічильники кроків, обробка помилок, интеграція з audit trail. LangGraph надає для цього StateGraph API, який дозволяє побудувати ReAct-граф вручну.

  

- **Визначення стану графа**

Стан графа (state) — це TypedDict, який зберігає весь контекст між вузлами. Reducer add_messages автоматично конкатенує нові повідомлення до списку:

``` python
from typing import Annotated, Sequence, TypedDict
from langchain_core.messages import BaseMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

class AgentState(TypedDict):
    """Стан ReAct-агента."""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    step_count: int
```

  

- **Вузол LLM (agent node)**

``` pf
def call_model(state: AgentState) -> dict:
    """Вузол виклику LLM з інструментами."""
    model_with_tools = model.bind_tools([get_weather, calculate])
    response = model_with_tools.invoke(state["messages"])
    return {
        "messages": [response],
        "step_count": state.get("step_count", 0) + 1
    }
```

  

- **Conditional routing: ключовий елемент ReAct**

Функція `should_continue` — це conditional edge, яке реалізує логіку «чи продовжувати цикл». Саме тут втілюються stop criteria, про які ми говорили у вступі:

``` pf
def should_continue(state: AgentState) -> str:
    """Визначити наступний вузол: tools або END."""
    last_message = state["messages"][-1]
    
    # Stop criterion 1: Максимум кроків
    if state.get("step_count", 0) >= 10:
        return "end"
    
    # Stop criterion 2: Є tool calls → продовжуємо
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"
    
    # Stop criterion 3: Немає tool calls → фінальна відповідь
    return "end"
```

  

- **Збирання та компіляція графа**

``` makefile
tool_node = ToolNode([get_weather, calculate])

workflow = StateGraph(AgentState)
workflow.add_node("agent", call_model)
workflow.add_node("tools", tool_node)

workflow.set_entry_point("agent")
workflow.add_conditional_edges(
    "agent",
    should_continue,
    {"tools": "tools", "end": END}
)
workflow.add_edge("tools", "agent")  # Після tools → назад до agent

graph = workflow.compile()
```

  

- **Візуалізація графа**

<div id="8rcci">

<div id="grid-item-0_8rcci">

![](images/09-02.png)

  

</div>

<div id="grid-item-1_8rcci">

Граф має два вузли та три ребра. Conditional edge з agent перевіряє: якщо є tool_calls і ліміт кроків не вичерпано — переходимо до tools; інакше — до END. Ребро tools → agent є безумовним: після виконання інструментів завжди повертаємося до LLM для наступного Thought.

</div>

</div>

  

  

## **Stop Criteria: коли і чому агент повинен зупинитися**

У вступі ми зазначили, що без обмежень агент може витрачати ресурси без прогресу або повторювати ті самі дії. Тепер розглянемо критерії зупинки систематично. У production-системах це не «необов'язкова оптимізація», а обов'язковий елемент архітектури — так само, як тайм-аути для HTTP-запитів, які ми розглядали в розділі про wrapper.

<div id="vc395">

| Критерій | Опис | Реалізація |
|----|----|----|
| **Max Steps** | Жорсткий ліміт на кількість ітерацій циклу. Запобігає зациклюванню та необмеженій витраті ресурсів. Аналог timeout для HTTP. | if step_count \>= MAX_STEPS: return fallback_response |
| **Достатність (Sufficiency)** | Модель сама визначає, що має достатньо інформації, і не генерує tool calls. Це найприродніший критерій зупинки. | if not response.tool_calls: return response.content |
| **Неможливість (Impossibility)** | Модель визнає, що не може виконати задачу з наявними інструментами або інформацією. | Модель відповідає текстом: «Не можу виконати цей запит, оскільки...» |
| **Loop Detection** | Виявлення, що агент повторює ті самі дії без прогресу. Порівняння останніх N tool calls. | if last_N_calls_identical: return «Зациклювання виявлено» |
| **Token Budget** | Обмеження загальної кількості витрачених токенів або грошей. Захист від «розумних, але дорогих» циклів. | if total_tokens \> TOKEN_BUDGET: return budget_exceeded |
| **Timeout** | Обмеження загального часу виконання. Захист від повільних зовнішніх сервісів та тривалих ланцюжків. | if elapsed \> TIMEOUT: return timeout_response |

</div>

  

  

## **StopController: комбінований контролер зупинки**

На практиці жоден окремий критерій не є достатнім. StopController об'єднує всі критерії в єдиний інтерфейс, який викликається на кожній ітерації:

``` python
import time

class StopController:
    """Контролер критеріїв зупинки ReAct-агента.
    
    Об'єднує max_steps, token budget, timeout та loop detection
    в єдиний інтерфейс. Виклик should_stop() на кожній ітерації
    повертає (bool, str) — чи зупинятися та причину.
    """
    
    def __init__(
        self,
        max_steps: int = 10,
        max_tokens: int = 50_000,
        timeout: float = 120.0,
        max_repeats: int = 3
    ):
        self.max_steps = max_steps
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_repeats = max_repeats
        self.start_time = time.time()
        self.total_tokens = 0
        self.tool_call_history: list[str] = []
    
    def should_stop(
        self,
        step: int,
        tokens_used: int,
        last_tool_call: str | None
    ) -> tuple[bool, str]:
        """Перевірити всі критерії зупинки.
        
        Returns:
            (True, причина) якщо треба зупинитися,
            (False, "") якщо можна продовжувати.
        """
        self.total_tokens += tokens_used
        
        # 1. Max steps
        if step >= self.max_steps:
            return True, f"Досягнуто ліміт кроків ({self.max_steps})"
        
        # 2. Token budget
        if self.total_tokens >= self.max_tokens:
            return True, f"Вичерпано бюджет токенів ({self.max_tokens})"
        
        # 3. Timeout
        elapsed = time.time() - self.start_time
        if elapsed > self.timeout:
            return True, f"Таймаут ({self.timeout}s)"
        
        # 4. Loop detection
        if last_tool_call:
            self.tool_call_history.append(last_tool_call)
            recent = self.tool_call_history[-self.max_repeats:]
            if (len(recent) == self.max_repeats
                    and len(set(recent)) == 1):
                return True, f"Зациклювання: {last_tool_call}"
        
        return False, ""
```

  

StopController інтегрується в ReAct-цикл (або в conditional edge LangGraph-графа) через виклик `should_stop()` після кожного кроку. Якщо будь-який критерій спрацював, агент повертає fallback-відповідь з поясненням причини зупинки.

![](images/09-03.png)
