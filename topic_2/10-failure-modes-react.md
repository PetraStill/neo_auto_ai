# Failure Modes ReAct-агентів та стратегії захисту

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52493587)  
Дата збереження — 2026-11-28

Помилку в ReAct-циклі варто діагностувати за трьома питаннями: **який сигнал отримав застосунок, що могло його спричинити і яку дію слід дозволити далі**. В оригінальній статті ReAct автори спостерігали повторювані дії та труднощі після неінформативного пошуку. Таблиця нижче розширює цей опис для застосунків із сучасним tool calling. [Yao та ін. — ReAct, §3.3 і додаток E.1](https://arxiv.org/html/2210.03629)

<div id="ljbm4">

| Збій | Як розпізнати | Ймовірна причина | Що робить застосунок |
| --- | --- | --- | --- |
| **Зациклювання (looping)** | Одна операція з еквівалентними нормалізованими аргументами повторюється без зміни результату чи прогресу. Новий `tool_call_id` сам по собі нічого не каже про прогрес. | Результат неінформативний, тимчасовий стан не пояснено або модель не змінила план. | Перевіряє прогрес і блокує зайвий виклик до виконання. За політикою запуску завершує цикл або спрямовує його на дозволений запасний шлях. |
| **Невідомий або заборонений інструмент** | Назви немає в реєстрі або вона є, але операція недоступна в поточному контексті. | Помилка моделі, застарілий опис чи зміна доступності або прав. | Розрізняє внутрішні причини, відхиляє запит і повертає погоджений код, якщо це дозволяє політика розкриття. Підказки можуть містити лише дозволені альтернативи. |
| **Невалідні аргументи** | Інтеграція позначає нерозібраний виклик у `AIMessage.invalid_tool_calls`, або розібраний запит відхиляє валідація схеми чи правил предметної області. | Некоректний JSON, пропущене поле, зайвий ключ, невірний тип або значення, що порушує правило задачі. | Невалідний протокол обробляє до `ToolNode`, як у секції 09. Для розібраного виклику з ID повертає коротку помилку без сирих даних. Новий запит із виправленими аргументами можливий у межах бюджету. |
| **Пропуск потрібного інструмента** | Модель повертає відповідь без виклику на етапі, де воркфлоу вимагає зовнішні дані або виконання дії. | Вибір залишено моделі, інструмент недоступний або бракує аргументів. | Уточнює вхід або переводить процес на явно визначений крок читання. За потреби використовує режим обов’язкового виклику, якщо він доступний. Для дій з побічними ефектами застосовує дозволи та підтвердження із секції 08. |
| **Надмірні дії без прогресу (thrashing)** | Інструменти або аргументи змінюються, але не з’являються потрібні дані й етап задачі не просувається. | Нечітка підціль, надто широкий набір інструментів або суперечливі результати. | Вимірює прогрес за станом задачі, застосовує бюджет і за потреби завершує запуск, пропонує уточнення або дозволений простіший сценарій. |
| **Збій інструмента або сервісу** | Статус HTTP, тайм-аут, код доменної помилки або виняток у коді. Окремий сигнал — вичерпання дозволених повторів. | Тимчасове перевантаження, постійна відмова, помилка обробки або невідомий результат дії після обриву. | Повторює лише дозволені тимчасові збої, якщо повтор безпечний. Після вичерпання політики позначає відсутні дані, обирає дозволену альтернативу або завершує запуск. Неочікуваний виняток передає обробнику збоїв запуску. |
| **Вичерпання ліміту** | Вичерпано лічильник звернень до моделі, інструментів, бюджет токенів чи дедлайн. LangGraph окремо сигналізує про ліміт супер-кроків через `GraphRecursionError`. | Тривалий маршрут, великий пакет викликів або бюджет, замалий для поточної задачі. Ліміт може спрацювати і без зациклювання. | Перевіряє залишок перед новим викликом з урахуванням розміру пакета. Зберігає код причини зупинки та повертає підтверджений частковий результат або повідомлення про обмеження. |
| **Переповнення контексту** | Новий запит наближається до вікна моделі. Можливі відмова API або обрізання залежно від API та конфігурації. Окремо перевіряється ліміт генерації відповіді. | Довга історія, великі результати інструментів або великі описи інструментів. | Оцінює майбутній запит і резервує місце для відповіді. Скорочує результати за дозволеними полями, підсумовує завершені частини або вилучає цілі групи «виклик і результати», зберігаючи валідну історію. |

</div>

**Вибір інструмента і схема вирішують різні задачі.** `tool_choice` керує тим, чи модель має запропонувати виклик і з якого набору. У OpenAI `required` вимагає один або більше викликів. В інших API назви, доступність і семантика режимів залежать від інтеграції та моделі. Строгий режим стосується підтримуваної схеми аргументів. Застосунок окремо перевіряє доступ і вирішує, які дії виконувати. [OpenAI — Function calling](https://developers.openai.com/api/docs/guides/function-calling) · [Anthropic — Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)

**Повтор моделі й повтор HTTP-запиту обліковуються окремо.** Кілька спроб Tenacity можуть належати одному виклику інструмента, а новий `tool_call_id` може позначати повтор тієї самої логічної дії. Як у секції 07, HTTP 503 указує на поточну недоступність і може містити `Retry-After`. За невідомого результату дії зі зміною стану застосунок спочатку звіряє статус. Якщо сервіс підтримує ідемпотентність, повтор тієї самої операції використовує той самий ключ. [RFC 9110, §§9.2.2 і 15.6.4](https://www.rfc-editor.org/rfc/rfc9110) · [LangGraph — Fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)

**Ліміт запуску й контекстне вікно теж мають різні одиниці.** У секції 09 прикладний ліміт рахує звернення до моделі, а `recursion_limit` — супер-кроки. Контекстне вікно застосовується до одного запиту й залежить від моделі. Скорочуючи історію, не залишайте повідомлення із запитом на виклик без відповідних результатів. Якщо ліміт відхиляє виклик до запису, причину можна тримати окремо від історії, як у секції 09. [LangGraph — Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api#recursion-limit) · [LangGraph — Memory](https://docs.langchain.com/oss/python/langgraph/add-memory) · [OpenAI — Conversation state](https://developers.openai.com/api/docs/guides/conversation-state#managing-the-context-window)

### **Метрики навантаження та пропускної здатності**

| Метрика | Одиниця та приклад |
| --- | --- |
| QPS (Queries Per Second) | Пошукові запити за секунду, наприклад до vector database |
| RPS (Requests Per Second) | Запити за секунду, наприклад HTTP-запити до inference API. Якщо кожен запит містить рівно один пошук, QPS і RPS для цієї межі можуть збігатися |
| TPS (Transactions Per Second) | Транзакції за секунду, наприклад підтверджені транзакції сховища. У метриках LLM ту саму абревіатуру іноді використовують для *tokens per second*, тому підписуйте одиницю |
| RPM (Requests Per Minute) | Запити за хвилину, зокрема квота провайдера |
| TPM (Tokens Per Minute) | Токени за хвилину, зокрема квота провайдера. Склад токенів і спосіб обліку визначає API |
| Tokens per second (tok/s) | Швидкість обробки або генерації токенів. Уточнюйте, чи це швидкість однієї відповіді, чи сумарна пропускна здатність сервера |
| Latency | Час одного виклику або всього запуску. Для стримінгу окремо вимірюють Time to First Token (TTFT) та затримку між вихідними подіями |
| Throughput | Фактично завершена робота за одиницю часу. Наприклад, відповіді або вихідні токени за секунду |

Виміряна інтенсивність вхідного трафіку описує поточне **навантаження**. Максимальна стійка пропускна здатність — найбільша швидкість завершення роботи, яку система підтримує за визначених навантаження, конфігурації, цільової затримки й частки помилок. Якщо система отримує 80 RPS, а завершує 60 RPS без відхилень, черга зростає. Один запуск агента може породжувати кілька модельних запитів, пошуків RAG і повторів, тому QPS пошуку та RPS inference варто вимірювати окремо.

**Scalability** описує, як змінюється здатність обробляти роботу зі збільшенням ресурсів або навантаження. **Capacity planning** визначає необхідні ресурси за прогнозом трафіку й цілями сервісу. Профіль запитів має враховувати довжину контексту, конкурентність, кількість пошуків на запуск і сплески повторів. **Load balancing** розподіляє запити між доступними репліками. Він допомагає використовувати їхню сукупну місткість, а ліміти провайдерів, черги й вузькі місця в залежностях слід вимірювати окремо. [OpenAI — Rate limits](https://developers.openai.com/api/docs/guides/rate-limits/) · [vLLM — Metrics](https://docs.vllm.ai/en/latest/design/metrics/) · [vLLM — Benchmark CLI](https://docs.vllm.ai/en/latest/benchmarking/cli/).

## **Як збої виникають в одній траєкторії**

> **Навчальний сценарій.** У понеділок 9 листопада 2026 року агент готує звіт за попередній календарний тиждень, 2–8 листопада. Доступні `get_sales_data`, `get_product_ranking`, `compare_periods` і `generate_report`. Воркфлоу визначає межі календарного тижня. Наведені нижче дії ілюструють політики застосунку.

<div id="46d88">

| Крок | Що сталося | Як реагує застосунок |
| --- | --- | --- |
| 1 | Запропоновано `fetch_weekly_stats`, якого немає в реєстрі. | Інструмент не запускається. Для виклику з валідним ID формується `unknown_tool`. |
| 2 | Запропоновано `get_sales_data(week_start="минулий тиждень")`. | Валідація відхиляє аргумент. Відомий із розкладу початок тижня застосунок може передати сам, як `2026-11-02`. |
| 3 | Точний виклик повертає `pending_sync`. Модель пропонує той самий виклик знову. | Воркфлоу бачить явний стан очікування. За цією політикою він блокує негайний повтор, позначає дані як недоступні зараз і переходить до незалежних джерел або відкладає задачу. Граф не покладається на порожній список, щоб вгадати стан синхронізації. |
| 4 | Незалежне джерело порівняння періодів повертає HTTP 503. | Безпечні повтори читання обмежено політикою з секції 07. Якщо джерело залишається недоступним, застосунок позначає блок порівняння як неповний і використовує підтверджені дані рейтингу, якщо вони є. |
| 5 | Для складання звіту накопичилося багато результатів. | Перед запитом до моделі застосунок відбирає агрегати, статуси і тільки потрібні повідомлення. Звіт явно позначає відсутні дані. Якщо бюджет запуску вичерпано, застосунок не запускає новий виклик. |

</div>

Частковий звіт доречний, якщо він містить перевірені дані та чіткі позначки про відсутні частини. Якщо бракує всіх обов’язкових даних, застосунок може завершити запуск із відповідною причиною або відкласти звіт.

## **Defense-in-depth: багатошаровий захист**

1. **Перед виконанням.** Перевірте ім’я, аргументи, фактичні дозволи на ресурс і, за потреби, підтвердження конкретної дії. Перевіряйте й мінімізуйте недовірений результат перед передаванням моделі, як у секції 08.
2. **Під час виконання.** Розділіть помилки, які модель може виправити, тимчасові збої залежностей і неочікувані винятки застосунку. Кодом задайте обмежені повтори, бюджети та запасні маршрути.
3. **Спостережуваність.** Як у секціях 07–08, зберігайте дозволені метадані: ідентифікатор запуску чи виклику, відому назву інструмента, код рішення, кількість спроб і тривалість. Сирі аргументи, результати, винятки та секрети вилучайте також із трасування. Інформація про повтори й прогрес може жити у стані запуску. Журналювати можна сам факт повтору та код причини.

## **Безпечне виконання інструментів через `ToolNode`**

У поточному довіднику `ToolNode` типово перетворює помилку аргументів на повідомлення інструмента й повторно піднімає винятки виконання. У прикладі задано `handle_tool_errors=False` та власний синхронний `wrap_tool_call`, щоб перетворювати лише очікувані збої на фіксовані коди. Відсутність інструмента в реєстрі, відсутність дозволу, помилка схеми та відома недоступність мають окремі гілки. Для асинхронного виконання довідник також описує `awrap_tool_call`. [LangGraph — ToolNode](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode) · [LangGraph — ToolInvocationError](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolInvocationError)

Навчальний граф виконує один вузол із підставним запитом моделі. `CallPolicy` імітує довірений контекст, який визначає застосунок. Перевірки конкретного ресурсу та підтвердження дій із секції 08 потрібні у відповідних робочих інструментах. `DependencyUnavailable` тут означає вже класифіковану недоступність. HTTP-адаптер і політика його повторів залишаються на рівні секції 07. Після виконання звичайний `ToolMessage` зберігає `tool_call_id`, а повний цикл повертає результат у модель через стан, як у секції 09.

```python
import json
from dataclasses import dataclass
from datetime import date

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.prebuilt.tool_node import ToolInvocationError
from pydantic import BaseModel, ConfigDict, Field, field_validator

class SalesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    week_start: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

    @field_validator("week_start")
    @classmethod
    def validate_week_start(cls, value: str) -> str:
        if date.fromisoformat(value).weekday() != 0:
            raise ValueError("Початок тижня має бути понеділком.")
        return value

@dataclass(frozen=True)
class CallPolicy:
    allowed_tools: frozenset[str]

class DependencyUnavailable(Exception):
    pass

def build_tool_graph(load_sales):
    @tool(args_schema=SalesArgs)
    def get_sales_data(week_start: str) -> str:
        """Повернути стан і підсумок продажів за тиждень."""
        return json.dumps(load_sales(date.fromisoformat(week_start)), ensure_ascii=False)

    def failure(call, code):
        return ToolMessage(
            content=json.dumps({"error": code}),
            tool_call_id=call["id"],
            status="error",
        )

    def guard(request, execute):
        call = request.tool_call
        if request.tool is None:
            return failure(call, "unknown_tool")
        if call["name"] not in request.runtime.context.allowed_tools:
            return failure(call, "tool_forbidden")
        try:
            return execute(request)
        except ToolInvocationError:
            return failure(call, "invalid_arguments")
        except DependencyUnavailable:
            return failure(call, "dependency_unavailable")

    safe_tool_node = ToolNode(
        [get_sales_data], wrap_tool_call=guard, handle_tool_errors=False,
    )
    graph = StateGraph(MessagesState, context_schema=CallPolicy)
    graph.add_node("tools", safe_tool_node)
    graph.add_edge(START, "tools")
    graph.add_edge("tools", END)
    return graph.compile()
```

**Локальна перевірка.** Наступний блок продовжує попередній. Підставна залежність повертає лише відомі тестові поля, а значення для перевірки витоку є синтетичним.

```python
attempts = []
private_value = "synthetic-private-value"

def load_sales(week_start):
    attempts.append(week_start)
    if week_start == date(2026, 11, 2):
        return {"status": "pending_sync"}
    if week_start == date(2026, 11, 9):
        raise DependencyUnavailable(private_value)
    if week_start == date(2026, 11, 16):
        raise RuntimeError("unexpected test failure")
    return {"status": "ready", "total": 120}

graph = build_tool_graph(load_sales)

def invoke(call_id, name, args, *, permitted=True):
    message = AIMessage(content="", tool_calls=[{
        "type": "tool_call", "id": call_id, "name": name, "args": args,
    }])
    names = frozenset({"get_sales_data"}) if permitted else frozenset()
    result = graph.invoke({"messages": [message]}, context=CallPolicy(names))
    observation = result["messages"][-1]
    assert isinstance(observation, ToolMessage)
    assert observation.tool_call_id == call_id
    assert private_value not in observation.content
    return observation.status, json.loads(observation.content)

cases = [
    ("unknown", "fetch_weekly_stats", {}, True, "error", {"error": "unknown_tool"}),
    ("denied", "get_sales_data", {"week_start": "2026-11-23"}, False,
     "error", {"error": "tool_forbidden"}),
    ("invalid", "get_sales_data", {"week_start": private_value}, True,
     "error", {"error": "invalid_arguments"}),
    ("missing", "get_sales_data", {}, True,
     "error", {"error": "invalid_arguments"}),
    ("not_monday", "get_sales_data", {"week_start": "2026-11-03"}, True,
     "error", {"error": "invalid_arguments"}),
    ("extra", "get_sales_data", {"week_start": "2026-11-23", "extra": True}, True,
     "error", {"error": "invalid_arguments"}),
    ("pending", "get_sales_data", {"week_start": "2026-11-02"}, True,
     "success", {"status": "pending_sync"}),
    ("unavailable", "get_sales_data", {"week_start": "2026-11-09"}, True,
     "error", {"error": "dependency_unavailable"}),
    ("ok", "get_sales_data", {"week_start": "2026-11-23"}, True,
     "success", {"status": "ready", "total": 120}),
]
for call_id, name, args, allow, expected_status, expected_body in cases:
    status, body = invoke(call_id, name, args, permitted=allow)
    assert (status, body) == (expected_status, expected_body)
    print(call_id, status, json.dumps(body))

try:
    invoke("unexpected", "get_sales_data", {"week_start": "2026-11-16"})
except RuntimeError as exc:
    assert str(exc) == "unexpected test failure"
    print("unexpected propagated", type(exc).__name__)
else:
    raise AssertionError("Очікувався RuntimeError")

assert attempts == [
    date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 23), date(2026, 11, 16),
]
print("backend_calls", len(attempts))
```

**Фактичний вивід**

```text
unknown error {"error": "unknown_tool"}
denied error {"error": "tool_forbidden"}
invalid error {"error": "invalid_arguments"}
missing error {"error": "invalid_arguments"}
not_monday error {"error": "invalid_arguments"}
extra error {"error": "invalid_arguments"}
pending success {"status": "pending_sync"}
unavailable error {"error": "dependency_unavailable"}
ok success {"status": "ready", "total": 120}
unexpected propagated RuntimeError
backend_calls 4
```

Запуск виконано на Python 3.14.7, LangGraph 1.2.24, langgraph-prebuilt 1.1.3, langchain-core 1.8.5 та Pydantic 2.14.4. Невідомі, заборонені й невалідні виклики не звернулися до підставної залежності. Ідентифікатори результатів збіглися з ідентифікаторами запитів. Виняток програмної помилки залишився винятком, а тестове приватне значення не потрапило в `ToolMessage`. Локальний запуск охопив вузол виконання. Траєкторію звіту, повтори HTTP та ліміти повного циклу розглянуто окремо.
