# Pydantic v2 для валідації входів та виходів

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52485725)  
Дата збереження — 2026-11-28

**Pydantic v2** — бібліотека Python для **валідації** та **серіалізації** даних. У tool/function calling одна модель даних може виконувати три ролі:

1. **Схема.** Генерує JSON Schema, на основі якої можна описати аргументи інструмента для конкретного API.
2. **Валідатор застосунку.** `model_validate()` перевіряє дані Python, а `model_validate_json()` розбирає й перевіряє JSON. Результат — екземпляр моделі або `ValidationError` для помилок валідації.
3. **Документація.** `Field(description=...)`, перелік допустимих значень і обмеження на кшталт `pattern` чи `ge` описують очікування для розробника й моделі.

![Три ролі Pydantic: схема, валідатор застосунку й документація](images/03-01.png)

> **💡 Важлива деталь.** За замовчуванням Pydantic ігнорує зайві поля (`extra="ignore"`). Для контракту, який має відхиляти зайві ключі, задайте `ConfigDict(extra="forbid")`.

**Запуск прикладів.** Python-блоки із моделями можна виконати послідовно в одному процесі з Pydantic v2. Приклад пошуку використовує синтетичні дані. Для останнього прикладу з інструментами встановіть також `langchain-core`.

## **Що буде в JSON Schema**

`model_json_schema()` повертає словник зі схемою. За замовчуванням це схема валідації (`mode="validation"`). Для опису серіалізованого результату існує `mode="serialization"`. Перед передаванням провайдеру звірте обгортку й підтримувані ключові слова, як у секції 02. Схема аргументів, схема результату інструмента й схема структурованої відповіді моделі описують різні дані. Довільні правила з Python-валідаторів залишаються в застосунку.

**Генерація JSON Schema**

```python
from pydantic import BaseModel, ConfigDict, Field

class GetWeatherInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: str = Field(min_length=1, description="Назва міста")

schema = GetWeatherInput.model_json_schema()
print(schema["required"], schema["additionalProperties"])
print(schema["properties"]["city"]["minLength"])
```

```text
['city'] False
1
```

### **Числові обмеження**

| Pydantic `Field` | Значення | Ключ JSON Schema |
| --- | --- | --- |
| `gt=0` | Greater than (строго більше за 0) | `exclusiveMinimum: 0` |
| `ge=0` | Greater than or equal to (не менше за 0) | `minimum: 0` |
| `lt=10` | Less than (строго менше за 10) | `exclusiveMaximum: 10` |
| `le=9` | Less than or equal to (не більше за 9) | `maximum: 9` |
| `multiple_of=5` | Число має бути кратне 5, наприклад 0, 5, 10 | `multipleOf: 5` |

У пошуку рейсів `Field(ge=1, le=9)` використовує включні межі для кількості дорослих, а `Field(ge=0)` допускає нульову межу ціни. [Pydantic — Numeric constraints](https://pydantic.dev/docs/validation/latest/concepts/fields/#numeric-constraints).

### **Обов’язковість, допустимість `None` і значення за замовчуванням**

У JSON Schema `required` визначає наявність ключа. Тип поля визначає, чи допустиме JSON-значення `null`. Анотація `default` сама не підставляє значення під час валідації JSON Schema. Pydantic підставляє значення за замовчуванням у створюваний екземпляр, якщо поле пропущене.

| Оголошення поля в Pydantic v2 | Поле можна пропустити | Допускає `None` | Значення за замовчуванням |
| --- | --- | --- | --- |
| `count: int` | Ні | Ні | Відсутнє |
| `count: int = 1` | Так | Ні | `1` |
| `limit: int \| None` | Ні | Так | Відсутнє |
| `limit: int \| None = None` | Так | Так | `None` |

У Pydantic v2 `Optional[T]` означає `T | None`. У v1 така анотація без явного значення за замовчуванням могла отримати неявне `None`. Якщо пропуск поля і явне `None` дають однакове значення атрибута, їх можна розрізнити через `model_fields_set`. У v2 значення за замовчуванням типово не валідуються. Для перевірки можна задати `Field(validate_default=True)` або `ConfigDict(validate_default=True)`.

```python
from pydantic import ValidationError

class FieldExamples(BaseModel):
    count: int
    adults: int = 1
    limit: int | None
    max_price: float | None = None

class UncheckedDefault(BaseModel):
    count: int = Field(default=0, ge=1)

class CheckedDefault(BaseModel):
    count: int = Field(default=0, ge=1, validate_default=True)

def show_error(run):
    try:
        run()
    except ValidationError as exc:
        print([(error["loc"], error["type"]) for error in exc.errors()])
    else:
        raise AssertionError("Очікувався ValidationError")

show_error(lambda: FieldExamples())
show_error(lambda: FieldExamples(count=None, adults=None, limit=None))
omitted = FieldExamples(count=2, limit=None)
explicit = FieldExamples(count=2, limit=None, max_price=None)
print(omitted.adults, omitted.max_price, "max_price" in omitted.model_fields_set)
print(explicit.adults, explicit.max_price, "max_price" in explicit.model_fields_set)
print(UncheckedDefault().count)
show_error(CheckedDefault)
```

```text
[(('count',), 'missing'), (('limit',), 'missing')]
[(('count',), 'int_type'), (('adults',), 'int_type')]
1 None False
1 None True
0
[(('count',), 'greater_than_equal')]
```

### **Строгий режим**

У звичайному режимі Pydantic може привести рядок `"2"` до `int`. Строгість можна задати на рівні виклику (`strict=True`), поля (`Field(strict=True)`) чи конфігурації (`ConfigDict(strict=True)`). Правила залежать від типу та способу подання даних. Наприклад, у строгому режимі ISO-рядок дати приймається з JSON, а для того самого поля у словнику Python потрібен об’єкт `date`. Локальний строгий режим Pydantic і строгий режим генерації в API провайдера налаштовуються окремо.

```python
from datetime import date as Date

class StrictExample(BaseModel):
    adults: int
    date: Date

print(StrictExample.model_validate({"adults": "2", "date": "2027-01-15"}).adults)
show_error(lambda: StrictExample.model_validate(
    {"adults": "2", "date": "2027-01-15"}, strict=True
))
show_error(lambda: StrictExample.model_validate_json(
    '{"adults": "2", "date": "2027-01-15"}', strict=True
))
print(StrictExample.model_validate_json(
    '{"adults": 2, "date": "2027-01-15"}', strict=True
))
```

```text
2
[(('adults',), 'int_type'), (('date',), 'date_type')]
[(('adults',), 'int_type')]
adults=2 date=datetime.date(2027, 1, 15)
```

## **Кастомні правила валідації: `field_validator` і `model_validator`**

- **Валідатори полів** перевіряють або нормалізують значення. `mode="before"` отримує сирий ввід до перевірки типу й обмежень. Типовий `mode="after"` отримує вже перевірене значення.
- **Валідатори моделі** можуть перевіряти умови між полями. Валідатор `mode="after"` отримує екземпляр і має повернути його після перевірки.

**Вхід для пошуку рейсів**

У цій моделі є всі поля зі [схеми пошуку в секції 02](02-instrument-yak-kontrakt.md). `max_price` задає загальну межу для всіх дорослих у вибраній валюті. Пропуск поля та явне `None` вимикають фільтр. Валідація Pydantic може нормалізувати ввід і приводити типи, тому множина прийнятих сирих значень може відрізнятися від перевірки JSON Schema на стороні API.

Декоратор застосовується до функції під час її визначення й може зареєструвати її або повернути заміну. Wrapper — функція-обгортка, яка викликає вихідну функцію й додає поведінку. `@classmethod` робить метод прив’язаним до класу, тому першим аргументом `normalize_iata` отримує `cls`. У цьому прикладі `@field_validator` реєструє метод для двох полів, а `@model_validator` — перевірку зв’язку між ними (cross-field validation).

| Режим | Валідатор поля | Валідатор моделі |
| --- | --- | --- |
| `before` | Отримує сире значення до перевірки поля | Працює із сирим вводом для всієї моделі |
| `after` | Отримує валідоване й типізоване значення | Отримує створену модель для перевірки інваріантів |
| `plain` | Повертає значення без подальшої вбудованої перевірки типу поля | Недоступний |
| `wrap` | Отримує handler і може викликати його, обробити виняток або повернути результат достроково | Дає такий самий контроль на рівні моделі |

Для прикладу нижче послідовність така: **Raw input → Normalization → Built-in validation → Cross-field validation → Validated model**. `mode="before"` потрібен, щоб `kbp` стало `KBP` до перевірки `pattern`. Типовий `mode="after"` отримав би значення лише після успішної перевірки шаблону. `isinstance(value, str)` залишає нерядкові значення вбудованому валідатору. [Pydantic — Validators](https://pydantic.dev/docs/validation/latest/concepts/validators/).

```python
from typing import Literal, Self

from pydantic import field_validator, model_validator

Cabin = Literal["economy", "premium_economy", "business", "first"]
Currency = Literal["USD", "EUR", "UAH"]

class SearchFlightsInput(BaseModel):
    """Пошук авіарейсів між двома аеропортами."""
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(pattern=r"^[A-Z]{3}$", description="IATA-код вильоту")
    destination: str = Field(pattern=r"^[A-Z]{3}$", description="IATA-код прибуття")
    date: Date = Field(description="Дата вильоту у форматі YYYY-MM-DD")
    adults: int = Field(default=1, ge=1, le=9)
    cabin: Cabin = Field(default="economy", description="Клас обслуговування")
    currency: Currency = Field(default="USD", description="Валюта загальної ціни")
    max_price: float | None = Field(
        default=None, ge=0, description="Верхня межа загальної ціни у вибраній валюті"
    )

    @field_validator("origin", "destination", mode="before")
    @classmethod
    def normalize_iata(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def check_different_airports(self) -> Self:
        if self.origin == self.destination:
            raise ValueError("Аеропорти вильоту та прибуття мають відрізнятися")
        return self

raw_args = {"origin": " kbp ", "destination": "waw", "date": "2027-01-15"}
params = SearchFlightsInput.model_validate(raw_args)
print(params.model_dump(mode="json"))
print(SearchFlightsInput.model_validate({**raw_args, "max_price": 0}).max_price)
print(SearchFlightsInput.model_validate({**raw_args, "max_price": None}).max_price)
show_error(lambda: SearchFlightsInput.model_validate({**raw_args, "destination": "KBP"}))
show_error(lambda: SearchFlightsInput.model_validate({**raw_args, "origin": "Kyiv"}))
show_error(lambda: SearchFlightsInput.model_validate({**raw_args, "date": "2027-02-30"}))
show_error(lambda: SearchFlightsInput.model_validate({**raw_args, "timezone": "UTC"}))
```

```text
{'origin': 'KBP', 'destination': 'WAW', 'date': '2027-01-15', 'adults': 1, 'cabin': 'economy', 'currency': 'USD', 'max_price': None}
0.0
None
[((), 'value_error')]
[(('origin',), 'string_pattern_mismatch')]
[(('date',), 'date_from_datetime_parsing')]
[(('timezone',), 'extra_forbidden')]
```

Що тут важливо:

- `pattern`, `min_length` і `max_length` дають у JSON Schema відповідно `pattern`, `minLength` і `maxLength`. Шаблон перевіряє форму коду. Наявність коду в довіднику й доступність маршруту застосунок перевіряє окремо.
- Нормалізація `strip().upper()` виконується перед перевіркою шаблону. Провайдер може відхилити сирий рядок на кшталт `" kbp "` за схемою ще до локальної нормалізації. Правило `origin != destination` виконує валідатор моделі.
- Для очікуваної помилки у валідаторі піднімайте `ValueError`. Pydantic включає її у `ValidationError`. У v2 `TypeError` із валідатора передається далі як `TypeError`.

## **Валідація виходів інструмента: стабільний формат результатів**

Застосунок може перевірити дані зовнішнього API перед тим, як повернути їх як успішний результат інструмента. Валідний об’єкт серіалізується у погоджений формат. Помилку даних обробляє застосунок.

Тип у контракті має відповідати операціям над значенням. Запланована дата пошуку, локальний час у розкладі та фактичний момент вильоту мають різну семантику. Типізація допомагає перевіряти дані на межі API й працювати з ними в коді.

| Тип | Семантика | Приклад |
| --- | --- | --- |
| `str` | Текст довільної форми | Назва авіакомпанії |
| `date` | Календарна дата без часу | Дата пошуку за локальним календарем аеропорту |
| `time` | Час доби без дати, з необов’язковим `tzinfo` | Щоденний час відкриття стійки |
| `datetime` | Дата й час, із часовою інформацією або без неї | Значення з системи розкладів |
| `timedelta` | Різниця між двома моментами або тривалість | Переліт тривалістю 90 хвилин |
| `AwareDatetime` | Pydantic вимагає часову інформацію | Виліт `2027-01-15T23:30:00+02:00` |
| `NaiveDatetime` | Pydantic вимагає відсутність часової інформації | Локальна мітка, для якої пояс зберігається окремо |

У `FlightResult` використано `AwareDatetime`, щоб дані містили дату, час і UTC offset. Рейс може прибути наступного календарного дня. Для тривалості порівнюйте моменти, приведені до UTC. Для майбутніх локальних розкладів зберігайте також ідентифікатор зони IANA, наприклад `Europe/Warsaw`, та враховуйте правила переходу на літній час. Рядкові поля на кшталт `"09:00"` самі не дають інформації про дату й зону. [Python — datetime](https://docs.python.org/3/library/datetime.html) · [Pydantic — AwareDatetime](https://pydantic.dev/docs/validation/latest/api/pydantic/types/#pydantic.types.AwareDatetime).

**Схема виходу**

```python
from pydantic import AwareDatetime

class FlightResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    airline: str
    flight_number: str
    departure_time: AwareDatetime
    arrival_time: AwareDatetime
    price: float = Field(ge=0)

class SearchFlightsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flights: list[FlightResult]
    total_found: int = Field(ge=0)
    search_date: Date
    currency: Currency
```

**Використання у реалізації інструмента**

У сигнатурі `def search_flights(params: SearchFlightsInput) -> dict:` ім’я `params` — звичайний параметр. Анотація визначає очікуваний тип для розробника й аналізатора коду, а `-> dict` описує результат. Python сам не перевіряє ці анотації під час виклику. `SearchFlightsInput.model_validate(raw_args)` виконує runtime validation та повертає один об’єкт із полями, доступними через `params.origin`, `params.max_price` тощо. Для невалідних даних Pydantic піднімає `ValidationError`. У прикладі нижче другим аргументом передаємо залежність `external_api`, щоб замінити її в тесті.

```python
def search_flights(params: SearchFlightsInput, external_api) -> dict:
    raw = external_api.search(
        origin=params.origin,
        destination=params.destination,
        date=params.date,
        adults=params.adults,
        cabin=params.cabin,
        currency=params.currency,
        max_price=params.max_price,
    )
    out = SearchFlightsOutput.model_validate(raw)
    return out.model_dump(mode="json")

class ExampleFlightAPI:
    """Тестовий набір з одним рейсом і двома місцями в economy."""
    def search(self, *, origin, destination, date, adults, cabin, currency, max_price):
        unit_prices = {"USD": 120, "EUR": 110, "UAH": 4800}
        price = unit_prices[currency] * adults
        flights = []
        if (
            (origin, destination, date) == ("KBP", "WAW", Date(2027, 1, 15))
            and cabin == "economy"
            and adults <= 2
            and (max_price is None or price <= max_price)
        ):
            flights.append({
                "airline": "Example Air",
                "flight_number": "EX123",
                "departure_time": "2027-01-15T23:30:00+02:00",
                "arrival_time": "2027-01-16T00:05:00+01:00",
                "price": price,
            })
        return {
            "flights": flights,
            "total_found": len(flights),
            "search_date": date,
            "currency": currency,
        }

fixture_api = ExampleFlightAPI()
result = search_flights(params, fixture_api)
print(result)
budget = SearchFlightsInput.model_validate({**raw_args, "max_price": 100})
assert search_flights(budget, fixture_api)["total_found"] == 0
broken = {**result, "flights": [{**result["flights"][0], "price": -1}]}
show_error(lambda: SearchFlightsOutput.model_validate(broken))
```

```text
{'flights': [{'airline': 'Example Air', 'flight_number': 'EX123', 'departure_time': '2027-01-15T23:30:00+02:00', 'arrival_time': '2027-01-16T00:05:00+01:00', 'price': 120.0}], 'total_found': 1, 'search_date': '2027-01-15', 'currency': 'USD'}
[(('flights', 0, 'price'), 'greater_than_equal')]
```

`model_dump(mode="json")` повертає JSON-сумісний словник. `model_dump_json()` повертає рядок JSON. У тестовому сервісі маршрут і дата вибирають рейс, клас і кількість пасажирів визначають доступність, а валюта й кількість пасажирів визначають загальну ціну. `max_price` фільтрує саме цю ціну, включно з межею `0`. Розклад і тарифи синтетичні. Для виробничих розрахунків грошей окремо визначають представлення суми, наприклад цілими одиницями найменшого номіналу або `Decimal`.

Голий `raise` в `except ValidationError` повторно піднімає виняток. Структурований контейнер створює код межі інструмента. Помилку вводу варто відрізняти від невалідної відповіді залежності.

```python
def run_flight_search(raw_args: dict, external_api) -> dict:
    try:
        params = SearchFlightsInput.model_validate(raw_args)
    except ValidationError:
        return {"ok": False, "error": {"code": "invalid_arguments"}}

    try:
        return {"ok": True, "data": search_flights(params, external_api)}
    except ValidationError:
        return {"ok": False, "error": {"code": "invalid_upstream_payload"}}
```

## **Практичні агентні деталі: закритість схеми, витоки, сумісність**

**Закритість схеми.** `extra="ignore"` відкидає додаткові поля, `extra="allow"` зберігає їх, а `extra="forbid"` відхиляє. Для моделі з `extra="forbid"` Pydantic генерує `additionalProperties: false`. Якщо окрема вкладена модель також має бути закритою, налаштуйте її явно або успадкуйте відповідну конфігурацію.

**Витоки даних у помилках.** `hide_input_in_errors=True` прибирає значення й тип вводу з друкованого представлення `ValidationError`. Для `errors()` і `json()` параметр `include_input` за замовчуванням дорівнює `True`. Для відповіді моделі формуйте власний контейнер помилки з дозволених полів. Навіть без `input` деталі можуть лишитися в повідомленні власного валідатора, контексті або шляху до поля.

```python
class HiddenInput(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    count: int

try:
    HiddenInput.model_validate({"count": "synthetic-value"})
except ValidationError as exc:
    print("synthetic-value" in str(exc))
    print("input" in exc.errors()[0], "input" in exc.errors(include_input=False)[0])
    print('"input"' in exc.json(), '"input"' in exc.json(include_input=False))
```

```text
False
True False
True False
```

**Сумісність зі structured output і tools у LangChain.** У `create_agent` Pydantic-модель може описувати структуровану відповідь, доступну як `structured_response`. Залежно від можливостей моделі та інтеграції LangChain використовує `ProviderStrategy` або `ToolStrategy`. Для опису входу інструмента можна скористатися підказками типів і докстрінгом або передати Pydantic-модель як `args_schema`. Таку модель LangChain може використати для перевірки аргументів перед запуском функції. Формат відповіді, валідація аргументів і перевірка результату інструмента залишаються окремими етапами.

### **Реєстрація інструмента з `StructuredTool`**

`StructuredTool.from_function()` із `langchain_core.tools` реєструє callable. `args_schema` вказує, які поля LangChain публікує як контракт входу та яку Pydantic-модель використовує для його перевірки. При передачі словника LangChain викликає Python-функцію з полями як keyword arguments. Тому функція з одним аргументом `params` потребує адаптера. `external_api` передаємо через замикання, поза схемою. `idempotency_key` чи інші внутрішні параметри також можна передавати прикладним кодом, коли вони не належать до моделі.

```python
from langchain_core.tools import StructuredTool, tool

def register_flight_tool(external_api):
    def invoke_search(**kwargs) -> dict:
        """Повернути доступні рейси з цінами для всіх зазначених дорослих."""
        return run_flight_search(kwargs, external_api)

    return StructuredTool.from_function(
        func=invoke_search,
        name="search_flights",
        args_schema=SearchFlightsInput,
    )

@tool(parse_docstring=True)
def count_travelers(adults: int, children: int = 0) -> int:
    """Порахувати кількість пасажирів.

    Args:
        adults: Кількість дорослих.
        children: Кількість дітей.
    """
    return adults + children

flight_tool = register_flight_tool(fixture_api)
assert flight_tool.invoke(raw_args)["data"]["total_found"] == 1
assert count_travelers.invoke({"adults": 2}) == 2
```

У варіанті з `@tool` LangChain виводить схему з імен параметрів, type hints і значень за замовчуванням. Докстрінг дає опис інструмента, а `parse_docstring=True` читає описи параметрів у стилі Google. З явною схемою `SearchFlightsInput` є Single Source of Truth (SSOT, єдиним джерелом істини) для форми аргументів у цьому адаптері. Повторну перевірку в `run_flight_search` може виконувати й звичайний Python-клієнт цього прикладу. JSON Schema, яку бачить LLM, не відтворює довільний Python-код валідатора. Помилки перевірки в самому LangChain виникають до виклику адаптера й обробляються політикою фреймворку. [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools) · [LangChain — StructuredTool](https://reference.langchain.com/python/langchain-core/tools/structured/StructuredTool).

<div id="k7o0q">

<div id="grid-item-0_k7o0q">

![Закритість схеми, контроль витоків та інтеграція Pydantic](images/03-02.png)

</div>

<div id="grid-item-1_k7o0q">

`extra="forbid"` допомагає виявити зайві аргументи. Формат помилки визначає, які деталі можна повернути моделі. Схеми вводу й результату дають застосунку змогу перевірити дані на обох межах інструмента.

</div>

</div>
