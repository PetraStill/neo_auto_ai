# Розподіл ролей

Патерн *plan-and-execute* відокремлює **довгогоризонтне мислення** від **локального виконання.** Ідея проста: один компонент (Planner) формує багатокроковий план, інший (Executor) виконує кроки, а третій (Replanner) періодично оцінює прогрес і або завершує задачу, або коригує план. У LangChain/LangGraph це прямо [описано](https://blog.langchain.com/planning-agents/) як спосіб зменшити кількість викликів “великої” моделі (планувати/переплановувати рідше), а виконання делегувати дешевшому/вужчому агенту або навіть детермінованому коду.

![Схема Plan-and-Execute](images/02_plan_and_execute.png)

[*Джерело*](https://blog.langchain.com/planning-agents/)

## Shared state як інженерний контракт

**Принципи state-контракту**

**Shared state** — це не “змінні для зручності”, а **контракт між вузлами графа**, який забезпечує:

- відтворюваність (можна пояснити, що сталося на кожному кроці),
- тестованість (state можна підкладати у вузли як фікстуру),
- можливість контрольованого replanning (рішення приймаються за метриками зі state),
- накопичення історії виконання без додаткових побічних каналів.

LangGraph у прикладі *plan-and-execute* прямо задає state як `TypedDict`, де окремо ведуться `plan`, `past_steps`, `response` тощо.

## Planner: план, критерії, політики

**Structured output для плану (Pydantic v2)**

[Офіційний приклад](https://github.com/langchain-ai/langgraph/blob/23961cff61a42b52525f3b20b4094d8d2fba1744/docs/docs/tutorials/plan-and-execute/plan-and-execute.ipynb) LangGraph реалізує Planner через `Pydantic BaseModel` і `.with_structured_output(Plan)` — це важливо, бо:

- план стає **машиночитним**;
- помилки структури плану можна виявити під час валідації, а не отримувати “дивний текст”.

**Фрагмент нижче — код з офіційного туторіалу (з мінімальними правками):**

```python
from pydantic import BaseModel, Field
from typing import List
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

class Plan(BaseModel):
    """Plan to follow in future"""
    steps: List[str] = Field(description="different steps to follow, sorted order")

planner_prompt = ChatPromptTemplate.from_messages(
    [
        ("system",
         "For the given objective, come up with a simple step by step plan. "
         "This plan should involve individual tasks, that if executed correctly will yield the correct answer. "
         "Do not add any superfluous steps. The result of the final step should be the final answer."),
        ("placeholder", "{messages}"),
    ]
)

planner = (
    planner_prompt
    | ChatOpenAI(model="gpt-5.2", temperature=0).with_structured_output(Plan)
)
```

> 💡 Важлива інженерна відмінність: у плані варто вимагати не лише “кроки”, а й **done-condition** (що вважати завершеним) та **policy hints** (чи дозволено робити side-effects, чи потрібні джерела тощо). Це легко додати як поля Pydantic-моделі.

## Критерії готовності

Щоб Replanner приймав рішення **не на відчуття**, а відтворювано, критерії завершення/перепланування варто зберігати в `metrics` як числа й порівнювати з порогами. У Cohere Rerank **relevance scores нормалізовані в діапазоні [0,1]**, але самі значення не слід інтерпретувати “лінійно”, а поріг краще калібрувати на 30–50 “borderline” прикладах і брати середнє як референс. У цій секції ~0.45 — навчальний стартовий baseline, який далі підкручують під домен. Ідея “plan → execute → replan” якраз у тому, щоб після кожного кроку (або батчу кроків) оцінювати метрики/історію виконання й або завершувати, або змінювати план.

Політики в Planner — це **машинно-виконувані обмеження**, які супроводжують план і визначають рамки виконання для Executor/Replanner: які інструменти дозволені (allowlist), які дії заборонені (наприклад, будь-які записи назовні без окремого підтвердження), які ліміти діють (max_steps, max_cost, time budget), які вимоги до якості результату (мінімум джерел, мінімальний rerank/релевантність, покриття полів), і які умови “stop” або “ask user”. У LangGraph/LangChain патерні plan-and-execute саме відокремлення planning від execution робить ці політики природною частиною плану: Planner формує структурований план (structured output), а правила виконання стають частиною state-контракту, щоб Replanner міг відтворювано вирішувати “продовжувати чи коригувати”.

Окремий клас політик стосується **пам’яті та retrieval**, бо тут концентруються ризики: Planner має зафіксувати, що retrieval повинен бути permission-aware (наприклад, обов’язкові фільтри за tenant/access_level), що нові знання не можна одразу “закріплювати” в long-term (write-gate/quarantine), що діє TTL/retention для тимчасових фактів, і що обов’язкове логування retrieval-запитів/джерел. Контроль доступу, перевірка даних перед записом і журналювання retrieval відповідають рекомендаціям [OWASP](https://owasp.org/www-project-top-10-for-large-language-model-applications/assets/PDF/OWASP-Top-10-for-LLMs-v2025.pdf) щодо **Vector and Embedding Weaknesses**: слабкі місця в генерації/зберіганні/витягу embeddings можуть призводити до ін’єкцій, маніпуляції відповідями та витоків даних, тому політики доступу й контроль retrieval мають бути закладені “зверху” — на рівні плану та системних правил, а не як частина вільного тексту. Як приклад політики якості evidence, [agentic RAG](https://docs.langchain.com/oss/javascript/langgraph/agentic-rag) у LangGraph перевіряє релевантність документів в умовному переході після retrieval. Якщо документи нерелевантні, граф переписує запит і повертається до вузла, який може знову викликати retrieval — це теж політика, просто реалізована як графове правило.

![Граф агентного пошуку з перевіркою релевантності](images/02_agentic_rag.png)

[*Джерело*](https://docs.langchain.com/oss/javascript/langgraph/agentic-rag)

## Replanner: оновлення плану або завершення

> 💡 Replanner — це вузол, який після кожного (або батчу) виконаних кроків вирішує одне з двох:
>
> - повернути фінальну відповідь, якщо ціль уже досягнута,
> - повернути оновлений план, якщо потрібні додаткові дії.

У LangGraph *plan-and-execute* це зроблено через **структурований контракт**, де результат replanning завжди має форму “дії” (`Act`), а сама дія — це або `Response`, або `Plan`. Такий контракт зручний тим, що downstream-логіка не “парсить текст”, а обробляє валідований об’єкт із чіткими полями.

**Контракт Union-дії.** У базовому туторіалі використовується `Union[Response, Plan]`. Це працює, бо `Response` і `Plan` мають різні поля (`response` проти `steps`). Але в Pydantic для Union-моделей рекомендовано **discriminated union** (tagged union): додати поле-мітку (`type`) і вказати `Field(discriminator="type")`. Це дає швидшу і однозначну валідацію, кращі помилки й “чистішу” JSON Schema.

**Варіанти виходу replanner**

| Варіант | Поля | Коли повертати | Інваріанти |
| --- | --- | --- | --- |
| Response | response: str | коли вже достатньо evidence і можна завершувати | має містити фінальний текст, без потреби в додаткових tool calls |
| Plan | steps: list[str] | коли ще потрібні дії/джерела/перевірки | steps не порожній, не містить уже виконаних кроків |

**Guardrails (мінімальні правила replanner)**

| Ризик | Як проявляється | Правило в prompt/state | Де додатково “зажати” |
| --- | --- | --- | --- |
| Порожній план | модель повертає `Plan(steps=[])` | “Never return empty plan” | перевірка в коді й fallback на Response |
| Повторення кроків | replanner знов додає вже виконані steps | “Do not repeat completed steps” | фільтрація `steps` за `past_steps` у коді |
| Роздуті плани | план росте без прогресу | “Only add remaining steps” | метрика `no_progress` → “stop/ask user” |
| Непотрібні tool calls | “ще один пошук” без потреби | чіткі done-умови в metrics | budget policy + stop rules |

## Критерії replanning

Різниця між **retry** і **replan** принципова: retry повторює той самий крок через тимчасовий збій інструмента, тоді як replanning змінює стратегію (інший запит, інші джерела, інший порядок кроків). Щоб це не було “на око”, replanner має спиратися на числові та дискретні метрики в `state["metrics"]`, а не на текстові пояснення.

**Retry, Replan та Stop**

| Подія | Приклад | Правильна реакція | Що логувати |
| --- | --- | --- | --- |
| Retryable error | timeout / 503 | retry + backoff | retry_count, latency, error_type |
| Weak evidence | rerank низький, мало джерел | rewrite query / збільшити k / rerank | avg_rerank_score, sources_count, rewrite_count |
| No progress | coverage майже не росте | звузити scope / змінити план | coverage_history, progress_delta |
| Budget exhausted | steps/cost=0 | stop або “мінімально корисна відповідь” | budget_remaining, stop_reason |

**Мінімальні поля metrics і стартові пороги**

| Метрика | Тип | Діапазон | Стартовий поріг/правило |
| --- | --- | --- | --- |
| coverage_required_fields | float | 0..1 | done якщо >= 0.90 |
| coverage_history | list[float] | 0..1 | no-progress якщо за 3 кроки Δ < 0.05 |
| avg_rerank_score | float | 0..1 для Cohere Rerank | weak-evidence якщо < 0.45 (калібрується під домен) |
| sources_count | int | 0..∞ | weak-evidence якщо < 2 |
| conflicts_count | int | 0..∞ | replan якщо >= 1 (потрібне уточнення/верифікація) |
| errors_count_last_k | int | 0..k | fallback якщо >= 2, stop якщо >= 3 |
| steps_remaining | int | 0..∞ | stop якщо < 1 і ще не done |

Отже, планування перетворює довгу задачу на керований процес: явний план фіксує горизонт, Planner генерує стратегію, Executor виконує кроки з валідацією, а Replanner коригує курс за числовими метриками — а не «на відчуття». Усі три рівні (List → DAG → HTN) відповідають рівням складності задачі, і кожен крок має формальний контракт вхід/вихід/done-condition.

Але агент, який уміє планувати, зіткнеться з іншою проблемою: кожна нова сесія починається з чистого аркуша, проміжні результати зникають після перезапуску, а факти, знайдені на кроці 1, недоступні на кроці 10. Саме тут з'являється наступна опора зрілої агентної системи — керована пам'ять.
