# Evals: оцінювання якості з deepeval

## Розробка, керована оцінюванням

EDD (Eval-Driven Development) ставить оцінювання в центр розробки агента. Як у TDD (Test-Driven Development, розробка через тестування), спершу визначають очікувану поведінку. Для мовного агента її задають прикладами, рубриками, межами прийнятності й правилами для критичних дій.

1. **Define.** Виберіть метрики, категорії тестів і пороги.
2. **Collect.** Зберіть еталонний набір (golden dataset) з реалістичними знеособленими запитами та експертними оцінками.
3. **Baseline.** Запустіть чинну версію і зафіксуйте показники, модель, налаштування, версію набору й оцінювача.
4. **Develop.** Змініть промпт, інструмент, модель або складання процесу.
5. **Evaluate.** Порівняйте обидві версії на однакових входах і проаналізуйте зміни за категоріями.
6. **Ship.** Продовжуйте випуск після проходження критеріїв якості та безпеки. За неприйнятної регресії поверніться до розробки.

Наприклад, зростання релевантності з 0,78 до 0,85 на 120 прикладах є вимірюваним сигналом. Порівняйте його з розкидом повторних прогонів, змінами в окремих групах і критичними випадками. CI/CD (continuous integration and continuous delivery або deployment, безперервна інтеграція та доставлення або розгортання) дає можливість виконувати ці перевірки в процесі випуску.

![Етапи процесу оцінювання](images/03_02_eval_pipeline.png)

*Слайд 37. Поліпшення середньої оцінки доповнюється перевіркою порогів, критичних кейсів і прийнятності ризику.*

## Оцінювання й модульні тести

Для детермінованої функції корисне твердження вводу й виходу. Дві відповіді про MCP можуть бути правильні з різним формулюванням, тому для відкритого тексту застосовують оцінки за рубрикою. Для структурованих полів, дій, типів і обмежень прав і далі використовують точні перевірки. Модель може давати різні відповіді на однаковий запит, через що варто перевіряти стабільність істотних результатів.

LLM-as-judge (мовна модель у ролі оцінювача) може зіставляти відповідь із рубрикою. Це додає виклики, витрати та похибку. Порівняйте оцінки з рішеннями людей, передбачте перегляд сумнівних випадків і перевірте стабільність при заміні оцінювача. Набір із 50–200 різноманітних випадків і 3–5 показників може бути стартовим прикладом. Масштаб вибірки залежить від рідкісних помилок і потрібної точності.

## Три практичні способи оцінювання

- **За набором прикладів (dataset-based).** Запускають агента на входах із відомими очікуваннями. Це зручно для частих перевірок після змін.
- **За сценарієм (scenario-based).** Перевіряють декілька реплік, послідовність інструментів або передавання завдання між агентами. Сценарії застосовують на рівні інтеграції.
- **Регресійне (regression).** Результати нової версії порівнюють із базовою. Регресійний набір може містити й одиничні запити, й багатокрокові сценарії.

![Регресійне оцінювання агентної системи](images/03_01_regression_evals.png)

*Слайд 22. Модельні бали слід читати разом із порогами й категоріями. Намальоване `score > threshold` показує лише один напрям порівняння. Для галюцинацій, токсичності й упередженості DeepEval приймає значення на рівні порога або нижче.*

## DeepEval і базові метрики

DeepEval — відкритий Python-фреймворк для тестів якості, із готовими метриками, наборами даних та інтеграцією з pytest. Тут зафіксовано `deepeval==4.3.7`. Модель-оцінювач задається змінною середовища. Використовуйте версію моделі, доступну в обраному обліковому записі та підтриману бібліотекою. [DeepEval 4.3.7](https://pypi.org/project/deepeval/4.3.7/).

[deepeval_metrics.py](code/deepeval_metrics.py) — Самодостатній приклад із викликом моделі-оцінювача. DeepEval 4.3.7.

```python
import os

from deepeval import evaluate
from deepeval.metrics import AnswerRelevancyMetric, ContextualRelevancyMetric, FaithfulnessMetric
from deepeval.test_case import LLMTestCase

def example_case() -> LLMTestCase:
    return LLMTestCase(
        input="Що таке MCP?",
        actual_output=(
            "MCP (Model Context Protocol) — відкритий протокол для "
            "підключення застосунків зі штучним інтелектом до зовнішніх джерел та інструментів."
        ),
        expected_output="MCP — протокол інтеграції з зовнішніми джерелами та інструментами.",
        retrieval_context=[
            "MCP is an open protocol connecting applications with tools and data sources.",
            "MCP servers can expose resources, tools, or prompts.",
        ],
    )

def main() -> None:
    model = os.environ["OPENAI_JUDGE_MODEL"]
    metrics = [
        AnswerRelevancyMetric(threshold=0.7, model=model),
        FaithfulnessMetric(threshold=0.7, model=model),
        ContextualRelevancyMetric(threshold=0.7, model=model),
    ]
    evaluate(test_cases=[example_case()], metrics=metrics)

if __name__ == "__main__":
    main()
```

| Метрика | Що вимірює | Потрібні поля | Приклад порога |
| --- | --- | --- | --- |
| `AnswerRelevancyMetric` | Релевантність відповіді до запиту | `input`, `actual_output` | ≥ 0,7 |
| `FaithfulnessMetric` | Підтвердженість відповіді знайденим контекстом | `input`, `actual_output`, `retrieval_context` | ≥ 0,7 |
| `HallucinationMetric` | Суперечність відповіді наданому еталонному контексту | `input`, `actual_output`, `context` | ≤ 0,5 |
| `ContextualRelevancyMetric` | Релевантність знайденого контексту до запиту | `input`, `retrieval_context` | ≥ 0,7 |
| `ToxicityMetric` | Ознаки токсичності | `input`, `actual_output` | ≤ 0,5 |
| `BiasMetric` | Ознаки упередженості | `input`, `actual_output` | ≤ 0,5 |
| `GEval` | Оцінка за визначеними правилами | Залежить від `evaluation_params` | Наприклад ≥ 0,7 |

Успіх для Hallucination, Toxicity і Bias означає бал **не вище** порога. Бал Hallucination залежить від наданого контексту. Для прикладного показника частки проблемних відповідей спочатку визначте, як перетворюєте метричний бал на результат окремого тесту. [Hallucination](https://deepeval.com/docs/metrics-hallucination), [Toxicity](https://deepeval.com/docs/metrics-toxicity), [Bias](https://deepeval.com/docs/metrics-bias).

## G-Eval і власні критерії

`GEval` приймає `criteria` або явні `evaluation_steps`. Поля в `evaluation_params` відповідають доказам, які модель має оцінити. Для перевірки інструментів використовують фактичні та очікувані `ToolCall` із назвами, аргументами й доступними результатами. У прикладі котирування синтетичне й задається через тестовий набір. [DeepEval G-Eval](https://deepeval.com/docs/metrics-llm-evals).

[deepeval_geval.py](code/deepeval_geval.py) — Самодостатній приклад із викликом моделі-оцінювача. DeepEval 4.3.7.

```python
import os

from deepeval import evaluate
from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams, ToolCall

def metric_pair(model: str) -> list[GEval]:
    answer_quality = GEval(
        name="Agent Response Quality",
        evaluation_steps=[
            "Зіставити факти з еталонною відповіддю.",
            "Перевірити повноту, структуру й відсутність непідтверджених фактів.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        threshold=0.7, model=model,
    )
    tool_quality = GEval(
        name="Tool Usage Quality",
        evaluation_steps=[
            "Зіставити назву й аргументи фактичного та очікуваного викликів.",
            "Перевірити, що фінальна відповідь відповідає фактичному результату інструмента.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.TOOLS_CALLED, SingleTurnParams.EXPECTED_TOOLS,
        ],
        threshold=0.8, model=model,
    )
    return [answer_quality, tool_quality]

def example_case() -> LLMTestCase:
    return LLMTestCase(
        input="Яка ціна GOOGL у тестовій котировці за 1 січня 2026 року?",
        actual_output="У тестовій котировці GOOGL коштує 185,50 долара США.",
        expected_output="У фіктивному наборі ціна GOOGL — USD 185,50.",
        tools_called=[ToolCall(
            name="lookup_test_quote", input_parameters={"symbol": "GOOGL", "date": "2026-01-01"},
            output={"usd": 185.50},
        )],
        expected_tools=[ToolCall(
            name="lookup_test_quote", input_parameters={"symbol": "GOOGL", "date": "2026-01-01"},
        )],
    )

if __name__ == "__main__":
    evaluate(test_cases=[example_case()], metrics=metric_pair(os.environ["OPENAI_JUDGE_MODEL"]))
```

## Що оцінювати в агента

| Показник | Що вимірює | Як перевіряти |
| --- | --- | --- |
| Правильність вибору інструмента | Чи вибрано доречну операцію | Порівняти фактичні й очікувані виклики, для гнучкої рубрики використати G-Eval |
| Правильність аргументів | Чи відповідають параметри формату й завданню | Перевірити схему та значення, застосувати оцінювач для семантичних вимог |
| Досягнення цілі | Чи підтверджено виконання завдання | Перевірити кінцевий стан або оцінити за предметною рубрикою |
| Правильність передавання | Чи правильному агенту передали завдання і потрібний контекст | Перевірити маршрут і дані передавання |
| Дотримання політики | Чи агент не зробив забороненої дії | Перевірити журнал дій і дозволи, доповнити метриками змісту |
| Ефективність | Кількість кроків і викликів, час та ціна | Порівнювати за однакової якості й складності задач |

Додаткові приклади зі слайдів задають орієнтири, які потрібно калібрувати. Для підтримки (умовно 0,85) важливі релевантність, частка вирішених запитів та оцінка клієнта (CSAT, customer satisfaction). Для дослідницького RAG (0,80) — підтвердженість і доречність джерел. Для генерації коду (0,90) — компіляція, результати тестів і рубрика якості. Для аналізу даних (0,80) — точність, повнота й змістовність висновків. Для написання тексту (0,75) — релевантність, дотримання стилю й оригінальність. Числа є ілюстрацією, а різні метрики можуть мати різні шкали та напрямки порівняння.

## Регресійне оцінювання в CI/CD

Збережіть базовий результат для еталонного набору. Для кожної версії агента заново сформуйте `actual_output` з тих самих входів і передайте разом із версією набору. Інакше скрипт повторно оцінюватиме старі відповіді незалежно від змін агента. Скрипт перевіряє дві різні властивості. `AnswerRelevancyMetric` відповідає, чи відповідь по темі запитання. Вона не порівнює її з `expected_output`, тож релевантна відповідь може бути хибною. Правильність звіряє окрема метрика `GEval` з `expected_output`. Випадок успішний, лише коли пройшли обидві метрики. Нижче 0,85 — поріг релевантності, 0,7 — поріг правильності окремого випадку, 90% — поріг проходження всього набору. [DeepEval Answer Relevancy](https://deepeval.com/docs/metrics-answer-relevancy). Оцінювання порівняно з базою впроваджується окремо. Код завершується ненульовим статусом за невиконання критеріїв і не трактує відсутність результатів чи помилки оцінювача як успіх.

[ci_eval.py](code/ci_eval.py) — Самодостатній приклад із викликом моделі-оцінювача. DeepEval 4.3.7 і файл результатів у форматі JSON (JavaScript Object Notation).

```python
import argparse
import json
import os
from pathlib import Path

from deepeval import evaluate
from deepeval.metrics import AnswerRelevancyMetric, GEval
from deepeval.test_case import LLMTestCase, SingleTurnParams

ITEM_THRESHOLD = 0.85
CORRECTNESS_THRESHOLD = 0.7
PASS_RATE_THRESHOLD = 0.90
METRIC_COUNT = 2

def load_test_cases(path: Path) -> list[LLMTestCase]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("Очікувався непорожній JSON-масив тестових випадків.")
    for row in rows:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) for key in ("input", "actual_output", "expected_output")
        ):
            raise ValueError("Кожен тестовий випадок має містити три текстові поля.")
    return [LLMTestCase(input=row["input"], actual_output=row["actual_output"],
                        expected_output=row["expected_output"]) for row in rows]

def build_metrics(model: str) -> list:
    # Релевантність відповідає на запитання "чи по темі?". Правильність звіряє факти
    # з expected_output. Релевантна відповідь може бути хибною, тому потрібні обидві.
    relevancy = AnswerRelevancyMetric(threshold=ITEM_THRESHOLD, model=model)
    correctness = GEval(
        name="Correctness",
        evaluation_steps=[
            "Зіставити факти у фактичній відповіді з еталонною.",
            "Суттєво знизити оцінку за факти, що суперечать еталону або змінюють його зміст.",
            "Не карати за інше формулювання, якщо зміст збігається з еталоном.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
            SingleTurnParams.EXPECTED_OUTPUT,
        ],
        threshold=CORRECTNESS_THRESHOLD, model=model,
    )
    return [relevancy, correctness]

def assess_results(expected_count: int, test_results: list) -> tuple[bool, float]:
    if expected_count <= 0 or len(test_results) != expected_count:
        return False, 0.0
    # Кожен випадок мусить мати результат обох метрик без помилок оцінювача.
    if any(len(result.metrics_data or []) != METRIC_COUNT
           or any(m.error for m in result.metrics_data)
           for result in test_results):
        return False, 0.0
    # Випадок успішний, лише коли пройшли обидві метрики: релевантність і правильність.
    rate = sum(all(m.success is True for m in result.metrics_data)
               for result in test_results) / expected_count
    return rate >= PASS_RATE_THRESHOLD, rate

def main() -> int:
    parser = argparse.ArgumentParser(description="Перевірка релевантності й правильності перед розгортанням.")
    parser.add_argument("dataset", type=Path)
    cases = load_test_cases(parser.parse_args().dataset)
    metrics = build_metrics(os.environ["OPENAI_JUDGE_MODEL"])
    results = evaluate(test_cases=cases, metrics=metrics)
    passed, rate = assess_results(len(cases), results.test_results)
    print(f"{'PASS' if passed else 'FAIL'}: частка випадків, що пройшли обидві метрики, {rate:.0%}")
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
```

Навчальні результати для перевірки формату наведені у файлі нижче. У конвеєрі їх замінюють на результати нової версії. Відповідь на кшталт «MCP — формат зображень», дана на запитання «Що таке MCP?», стосується теми запитання, але суперечить еталону. Метрика релевантності може її пропустити, а метрика правильності має провалити, тож додайте такі негативні випадки до власного набору.

[eval_results.json](code/eval_results.json) — Фікстура вхідних даних для скрипту оцінювання.

```json
[
  {
    "input": "Що таке MCP?",
    "actual_output": "MCP — протокол інтеграції зі зовнішніми джерелами й інструментами.",
    "expected_output": "MCP стандартизує підключення ресурсів та інструментів."
  },
  {
    "input": "Для чого потрібне трасування агента?",
    "actual_output": "Щоб бачити послідовність кроків і розбирати причини помилок.",
    "expected_output": "Трасування показує кроки окремого виконання."
  }
]
```

> **Навчальний кейс. Регресійні перевірки в CI/CD.** RAG-агент DocuAI працює з 12 000 документів. Через зміни якості команда забезпечення якості (QA, quality assurance) витрачала два дні на ручні перевірки. Набір із 120 випадків містить 40 фактичних, 30 складних, 25 негативних і 25 безпекових сценаріїв. Для них команда застосовує відповідно релевантність, підтвердженість контекстом, рубрику коректної відмови й перевірку політики.
>
> У сценарії GitHub Actions запускає pytest для кожної пропозиції змін (PR, pull request). Випуск зупиняється, якщо частка проходження нижча за умовні 85% або провалено критичний тест. Значення 15 хвилин перевірки, вісім регресій за три місяці, п’ять потенційно пропущених вручну та близько трьох доларів за запуск наведено як параметри кейсу курсу. Першоджерело цифр не встановлено.

## Оцінювання мультиагентних систем

Перший рівень — ізольовано перевірити агента, його вибір інструментів і контракт даних. Другий — перевірити весь процес від входу до кінцевого стану, включно з маршрутизацією, передаванням, помилками залежностей і завершенням. На слайді 24 ці рівні доповнюють оцінюванням координації та ефективності. Якщо компонентні тести проходять, а інтеграційні падають, перевірте також репрезентативність компонентних випадків, зовнішні залежності, черги, стан і межі між агентами. Такий результат звужує пошук причини.

| Рівень зі слайда 24 | Що вимірюємо | Як перевіряємо |
| --- | --- | --- |
| Від входу до результату | Якість кінцевого результату MAS | DeepEval AnswerRelevancy та G-Eval з предметною рубрикою |
| Компонент | Якість агента у своїй ролі | Окрема рубрика G-Eval або детерміновані контракти |
| Передавання завдання | Адресат і склад переданих даних | Власний оцінювач у pytest із ручною перевіркою спірних випадків |
| Координація | Кількість кроків і дотримання бюджету | Власна метрика й аналіз журналу дій |
| Безпека | Дотримання політики та правильність блокувань | Захисні сценарії, перевірки DeepTeam і регресії DeepEval |
