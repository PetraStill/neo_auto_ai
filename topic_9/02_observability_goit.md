# Observability: LangSmith та Langfuse

**Спостережуваність** (observability) дає змогу робити висновки про стан агента за його зовнішніми сигналами. Під час інциденту це допомагає встановити, який компонент виконав дію, яку версію він використав і на якому кроці виникла помилка.

![Порівняння роботи агента з телеметрією та без неї](images/02_01_observability_example.png)

*Оригінальна ілюстрація зі слайда 14.*

## Траси, метрики та журнали

- **Траса (trace)** пов’язує кроки одного виконання. **Спан (span)** описує окрему операцію, наприклад виклик моделі, запуск інструмента або передачу завдання іншому агентові. Дерево спанів показує спостережувані події та їхню тривалість. Причини рішень можна відновити лише настільки, наскільки їх зафіксовано в доступних даних.
- **Метрики** дають агреговану картину. Для агента до затримки, пропускної здатності й частки помилок додають витрату токенів, частоту викликів інструментів, спрацювання захисних перевірок і результати оцінювання. Сигнал залежить від способу вимірювання. Наприклад, частка непідтверджених тверджень має сенс лише за відомого набору перевірених відповідей.
- **Журнали** фіксують події, помилки та рішення прикладної політики. Пов’язуйте їх із трасами за ідентифікаторами запуску. За замовчуванням передавайте назви операцій, коди результатів та очищені метадані. Тексти запитів, відповіді, аргументи й чутливі повідомлення про помилки потребують контролю перед експортом. [Маскування даних у LangSmith](https://docs.langchain.com/langsmith/mask-inputs-outputs).

![Спостережуваність у LangSmith та Langfuse](images/02_02_observability.png)

*Слайд 15. Повні вхідні та вихідні дані у трасі дозволяють лише визначені політика доступу, маскування й строк зберігання. Траса показує спостережувані рішення й кроки, а внутрішні міркування моделі можуть бути недоступними. SRE на зображенні означає Site Reliability Engineering, інженерію надійності сервісів.*

## LangSmith і LangGraph

LangSmith інтегрується з інструментованими викликами LangChain і LangGraph. У сучасному прикладі трасування вмикають змінною `LANGSMITH_TRACING`. `LANGSMITH_API_KEY` є обліковими даними, а `LANGSMITH_PROJECT` задає проєкт. `LANGSMITH_WORKSPACE_ID` указують, якщо потрібен конкретний робочий простір. Для чинних застосунків можуть діяти сумісні історичні змінні `LANGCHAIN_*`. Для конфіденційних даних спочатку налаштуйте приховування виду `LANGSMITH_HIDE_INPUTS=true` і `LANGSMITH_HIDE_OUTPUTS=true` або маскування на рівні клієнта. [Налаштування трасування](https://docs.langchain.com/langsmith/trace-with-langgraph), [маскування](https://docs.langchain.com/langsmith/mask-inputs-outputs).

| Функція | Що дає | Коли застосовувати |
| --- | --- | --- |
| Traces | Ієрархія інструментованих операцій, затримки, помилки й доступна інформація про використання | Діагностика конкретного запуску |
| Datasets | Набори вхідних даних, очікуваних результатів і метаданих | Регресійне оцінювання |
| Experiments | Результати запусків різних версій на спільних прикладах | Порівняння промптів, моделей або графів |
| Feedback | Оцінки людей і програмних оцінювачів | Перегляд якості та розбір випадків |
| Playground | Інтерактивна робота з промптами | Пробні запуски |
| Monitoring | Панелі та сповіщення за робочими метриками | Експлуатація |
| Online Evals | Оцінювання вибраних робочих запусків | Постійний контроль якості |

Послідовність роботи починається з трасування під час розробки. З відібраних та очищених випадків формують еталонний набір, на ньому порівнюють версії, а в експлуатації відстежують відхилення. [Консоль LangSmith](https://smith.langchain.com), [оцінювання агентів](https://docs.langchain.com/langsmith/evaluate-llm-application).

[langsmith_langgraph.py](code/langsmith_langgraph.py) — Самодостатній приклад із викликом моделі. LangGraph 1.0.10, LangSmith 0.16.12, langchain-google-genai 4.2.1.

```python
import os
from collections.abc import Callable
from typing import TypedDict

from langchain_core.messages import AnyMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

class State(TypedDict, total=False):
    messages: list[AnyMessage]
    result: str

def build_graph(answer: Callable[[list[AnyMessage]], str]):
    def agent_node(state: State) -> dict[str, str]:
        return {"result": answer(state["messages"])}

    graph = StateGraph(State)
    graph.add_node("agent", agent_node)
    graph.add_edge(START, "agent")
    graph.add_edge("agent", END)
    return graph.compile()

def main() -> None:
    model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])
    app = build_graph(lambda messages: model.invoke(messages).text)
    result = app.invoke({"messages": [HumanMessage(content="Що таке MCP?")]})
    print(result["result"])

if __name__ == "__main__":
    main()
```

### Набори даних та експерименти

Приклад створює в робочому просторі окремий тестовий набір і додає еталони через `create_examples(examples=...)`. Оцінювач повертає частку еталонних ключових слів у відповіді детермінованої заглушки. Ця проста метрика демонструє контракт оцінювача. Семантична правильність і повнота потребують окремих критеріїв. [Приклади й набори LangSmith](https://docs.langchain.com/langsmith/manage-datasets), [оцінювачі LangSmith](https://docs.langchain.com/langsmith/evaluate-llm-application).

[langsmith_experiment.py](code/langsmith_experiment.py) — Самодостатній приклад. LangSmith 0.16.12, потрібен доступ до сервісу для створення набору та експерименту. Відповіді агента детерміновані.

```python
from uuid import uuid4

from langsmith import Client
from langsmith.evaluation import evaluate

CASES = [
    {"inputs": {"query": "Що таке MCP?"}, "outputs": {"keywords": ["протокол", "інструмент"]}},
    {"inputs": {"query": "Чим A2A відрізняється від MCP?"}, "outputs": {"keywords": ["агент", "ресурс"]}},
    {"inputs": {"query": "Як увімкнути трасування LangSmith?"},
     "outputs": {"keywords": ["LANGSMITH_TRACING", "LANGSMITH_API_KEY"]}},
]
ANSWERS = {
    "Що таке MCP?": "Протокол для інтеграції з інструментами й іншими джерелами.",
    "Чим A2A відрізняється від MCP?": "A2A з’єднує агентів, а MCP дає доступ до ресурсів і інструментів.",
    "Як увімкнути трасування LangSmith?": "Встановіть LANGSMITH_TRACING і LANGSMITH_API_KEY.",
}

def demo_agent(inputs: dict) -> dict:
    return {"answer": ANSWERS.get(inputs["query"], "")}

def keyword_coverage(run, example) -> dict:
    answer = ((run.outputs or {}).get("answer") or "").casefold()
    keywords = (example.outputs or {})["keywords"]
    score = sum(word.casefold() in answer for word in keywords) / len(keywords)
    return {"key": "keyword_coverage", "score": score}

def main() -> None:
    client = Client()
    dataset = client.create_dataset(
        dataset_name=f"agent-eval-golden-demo-{uuid4().hex[:8]}",
        description="Навчальні еталонні приклади з детермінованими відповідями.",
    )
    client.create_examples(dataset_id=dataset.id, examples=CASES)
    evaluate(demo_agent, data=dataset.name, evaluators=[keyword_coverage],
             experiment_prefix="v1", client=client)
    print(f"Датасет створено: {dataset.name}")

if __name__ == "__main__":
    main()
```

> **Навчальний кейс. Діагностика викликів інструментів після оновлення моделі.** Агент DataFlow у LangGraph мав три інструменти — `query_database`, `create_chart` і `generate_report`. Після переходу з `gemini-2.5-flash` на `gemini-3.8-flash` деякі звіти почали містити вигадані дані. Ідентифікатори наведено як історичні умови кейсу. Старі траси показували послідовність «запит → база → діаграма → звіт», нові — «запит → звіт». Оновлена модель інакше використовувала описи інструментів.
>
> Команда уточнила описи та інструкцію, а необхідність підтверджених даних установила як передумову вузла звіту. У навчальному прикладі порівняння на 30 сценаріях показує відновлення показника до 98%, але джерело не пояснює, чи знаменником були сценарії, чи окремі виклики. Точний результат лишається непідтвердженим.

## Langfuse

Langfuse підтримує хмарне й самостійне розгортання. Базова платформа має відкритий код за ліцензією MIT, умови для окремих корпоративних можливостей можуть відрізнятися. У прикладах використано гілку Python SDK (software development kit, набір засобів розробки) 3.x, яка базується на OpenTelemetry. Керування промптами дає змогу фіксувати версії, а експерименти — порівнювати їх на одному наборі. [Ліцензія Langfuse](https://github.com/langfuse/langfuse/blob/main/LICENSE), [міграція на SDK v3](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v2-to-v3).

[langfuse_pipeline.py](code/langfuse_pipeline.py) — Самодостатній приклад. Langfuse SDK 3.15.0, трасування видиме після налаштування сервісу. Модель не викликається.

```python
from langfuse import get_client, observe

@observe(capture_input=False, capture_output=False)
def process_query(query: str) -> str:
    return f"Processed: {query}"

@observe(capture_input=False, capture_output=False)
def analyze_sentiment(text: str) -> str:
    return "positive" if "good" in text.casefold() else "neutral"

@observe(name="full_pipeline", capture_input=False, capture_output=False)
def pipeline(query: str) -> dict[str, str]:
    processed = process_query(query)
    return {"result": processed, "sentiment": analyze_sentiment(processed)}

if __name__ == "__main__":
    client = get_client()
    try:
        print(pipeline("This is a good test"))
    finally:
        client.flush()
```

### Керування промптами

Застосунок може отримувати конкретну версію промпту або версію за міткою (наприклад `production`). У разі фіксації `version=3` редагування у вебінтерфейсі саме по собі не перемикає код на наступну версію. Для вибору за міткою врахуйте кеш, перевірку сумісності шаблону та політику розгортання. Для прикладу потрібна текстова версія 3 з полями `{{agent_name}}` та `{{language}}`. [Версії та мітки Langfuse](https://langfuse.com/docs/prompt-management/features/prompt-version-control).

[langfuse_prompt.py](code/langfuse_prompt.py) — Самодостатній приклад. Langfuse SDK 3.15.0, потрібен доступ до сервісу й текстовий промпт потрібної версії.

```python
from langfuse import get_client

def main() -> None:
    client = get_client()
    prompt = client.get_prompt(name="agent_system_prompt", version=3, type="text")
    system_message = prompt.compile(agent_name="Customer Support Agent", language="Ukrainian")
    print(system_message)

if __name__ == "__main__":
    main()
```

### Інтеграція з LangGraph

У SDK 3.x обробник `CallbackHandler` передається через `config["callbacks"]`. Синтетичні ідентифікатори користувача й сесії передано в `metadata`. Обробник може експортувати тексти та результати інструментованих компонентів. Перед роботою з реальними даними налаштуйте маскування і перевірте фактичний вміст спанів. [Інтеграція Langfuse з LangChain і LangGraph](https://langfuse.com/integrations/frameworks/langchain).

[langfuse_langgraph.py](code/langfuse_langgraph.py) — Фрагмент інтеграції. Langfuse SDK 3.15.0 і LangChain 1.2.10, потрібен скомпільований граф.

```python
"""Фрагмент. Передайте скомпільований граф LangGraph із секції 02."""
from langchain_core.messages import HumanMessage
from langfuse import get_client
from langfuse.langchain import CallbackHandler

def invoke_with_tracing(app) -> dict:
    handler = CallbackHandler()
    try:
        return app.invoke(
            {"messages": [HumanMessage(content="Що таке MCP?")]},
            config={"callbacks": [handler], "metadata": {
                "langfuse_user_id": "demo-user",
                "langfuse_session_id": "demo-session",
                "langfuse_tags": ["training"],
            }},
        )
    finally:
        get_client().flush()
```

> **Навчальний кейс. Витрати та затримка у хмарному сервісі для бізнесу.** За умовами кейсу AgentHub підтримує 53 агенти і витрачає 12 000 доларів США за місяць. Окремі запити тривають від 200 мс до 45 с. Три агенти одного клієнта з промптами близько 12 000 токенів дають 60% витрат, а в RAG-агентів пошук займає 8–15 с.
>
> Команда працює з версіями коротших промптів, додає панелі витрат за агентами й сповіщення при понад 500 доларах США за день або P95 понад 10 секунд. P95 — 95-й перцентиль тривалості відповіді. Кейс ілюструє можливе зменшення токенів на 40%, витрат до 7 200 доларів на місяць і P95 до 6 секунд. Це умовні результати, а верхня межа окремого запиту та P95 є різними показниками.

## OpenTelemetry для агентів

OpenTelemetry (OTel) — набір відкритих специфікацій, інструментів та бібліотек для трас, метрик і журналів. Контекст траси поєднує спани агента, бази й мережевих сервісів. OTLP (OpenTelemetry Protocol) передає телеметрію до сумісного збирача або бекенду. Набір автоматично інструментованих операцій залежить від бібліотек. Поширення контексту пов’язує спани, а baggage переносить додаткові пари ключ–значення. У baggage не передавайте секрети. Доступність інтеграцій з Jaeger, Grafana Tempo, Datadog чи New Relic залежить від сигналу та протоколу. [OpenTelemetry Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/), [поширення контексту](https://opentelemetry.io/docs/concepts/context-propagation/).

[otel_trace.py](code/otel_trace.py) — Самодостатній локальний приклад. OpenTelemetry SDK 1.46.1. Експортер OTLP через gRPC потрібен лише для віддаленого експорту.

```python
import os

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

def make_provider() -> TracerProvider:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    if endpoint:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        exporter = OTLPSpanExporter(endpoint=endpoint)
    else:
        exporter = ConsoleSpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider

def traced_agent_call(tracer: trace.Tracer, query: str) -> str:
    with tracer.start_as_current_span("agent.process") as span:
        span.set_attribute("app.input_length", len(query))
        with tracer.start_as_current_span("agent.mock_model") as model_span:
            model_span.set_attribute("app.model_stub", True)
            return f"Response to: {query}"

if __name__ == "__main__":
    provider = make_provider()
    try:
        traced_agent_call(provider.get_tracer("training.agent"), "Synthetic question")
    finally:
        provider.shutdown()
```

### Як обрати платформу

| Критерій | LangSmith | Langfuse |
| --- | --- | --- |
| Розгортання | Хмарний сервіс і варіант самостійного розгортання за відповідними умовами | Хмарний сервіс або самостійне розгортання |
| Трасування | Інтеграція з LangChain і LangGraph та інші способи інструментування | Декоратор `@observe`, обробники та OpenTelemetry |
| Оцінювання | Набори, експерименти, вбудовані й власні оцінювачі | Набори, експерименти, інтерфейси для власних оцінок |
| Промпти | Керування промптами й інтерактивне тестування | Версії, мітки та порівняння результатів |
| Витрати та дані | Залежать від плану, обсягу сигналів і вимог до зберігання | Враховуйте тариф хмари або вартість підтримки власного розгортання |

Для LangGraph доцільно почати з нативної інтеграції. Якщо треба інструментувати різні фреймворки або розгорнути платформу самостійно, порівняйте сумісність OTel, вимоги до доступу й навантаження на підтримку. Для регульованих даних перевіряйте конкретний договір, точку обробки та правила зберігання. Обидві системи можуть працювати паралельно, якщо зважити подвоєння телеметрії, вартості та обсягу даних. [Ціни LangSmith](https://www.langchain.com/pricing), [розгортання Langfuse](https://langfuse.com/self-hosting).

## Додатковий матеріал — моніторинг і сповіщення

Вибірка (sampling) визначає, яку частину трас зберігають. Для лічильників помилок, спрацювань політики й отриманих оцінок використовуйте агрегування, яке не залежить від частки збережених повних трас. Окремі правила можуть зберігати очищені траси помилок. Затвердіть строк зберігання залежно від призначення, доступу, ціни та вимог до видалення.

| Рівень | Які дані збирати | Частота в навчальному сценарії |
| --- | --- | --- |
| Виклик моделі | Модель, тривалість, лічильники токенів, код результату | Агрегати для всіх викликів, деталі вибірково |
| Виклик інструмента | Назва, тривалість, статус, безпечні параметри за потреби | Агрегати для всіх викликів, деталі вибірково |
| Захисна перевірка | Назва правила, статус і безпечний код причини | Усі спрацювання |
| Зворотний зв’язок | Оцінка й ідентифікатор запуску | Кожна отримана оцінка |
| Рішення агента | Обраний крок або адресат передавання, код політики | Наприклад, 100% на тестових даних і 10% в експлуатації |
| Повна розмова | Дозволені й очищені повідомлення | Приклад 10–50%, якщо це виправдано |
| Пам’ять | Тип операції, ідентифікатор сховища і статус | Вибірково, наприклад 10% очищених подій |

Термін 30–90 днів зі слайдів придатний як вихідний приклад для планування. Матеріали інцидентів мають окрему політику доступу, зберігання й видалення.

| Метрика продуктивності | Умовна мета | Умовне сповіщення |
| --- | --- | --- |
| Затримка P50, P95, P99 | P95 до 10 с | P95 понад 15 с |
| Токени на запит | До 5 000 | Понад 10 000 |
| Виклики інструмента на запит | До 5 | Понад 10 |
| Частка помилок | До 2% | Понад 5% |
| Вартість запиту | До 0,05 долара США | Понад 0,10 долара або вдвічі вище базового рівня |

Метрики якості охоплюють відгуки кожного запиту, якщо користувач їх залишив, щоденні вибіркові оцінки релевантності й суперечностей із контекстом, а також щотижневий аналіз правильності інструментів та досягнення цілі. NPS (Net Promoter Score, індекс готовності рекомендувати) визначають окремим опитуванням. Для показника галюцинацій зафіксуйте спосіб класифікації та знаменник. Для сповіщення про падіння оцінки визначте, чи йдеться про 10% відносно бази, чи 10 відсоткових пунктів.

Метрики безпеки охоплюють кількість підозрілих запитів (наприклад понад 10 за хвилину), частку спрацювань захисних перевірок (понад 20%) і заблокованих інструментів (понад 5%), випадки можливого витоку та відхилення від базового рівня. Розрізняйте заблоковані спроби і підтверджений витік. Підтверджений витік потребує негайного розслідування. Налаштовуйте сповіщення з урахуванням вікна, мінімального обсягу вибірки й відповідального за реакцію.

Для сповіщення можна використовувати LangSmith Alerts, Langfuse Alerts або власний шлях через Prometheus і Grafana, з доставленням у PagerDuty чи Slack там, де підтримується. [LangSmith Alerts](https://docs.langchain.com/langsmith/alerts), [метрики та сповіщення Langfuse](https://langfuse.com/docs/metrics/overview).
