# Pydantic v2 для валідації входів та виходів

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52485725)  
Дата збереження — 2026-11-28

**Pydantic v2** — бібліотека Python для **валідації** та **серіалізації** даних. У tool/function calling одна модель даних може виконувати три ролі:

1. **Схема.** Генерує JSON Schema, на основі якої можна описати аргументи інструмента для конкретного API.
2. **Валідатор застосунку.** `model_validate()` перевіряє дані Python, а `model_validate_json()` розбирає й перевіряє JSON. Результат — екземпляр моделі або `ValidationError` для помилок валідації.
3. **Документація.** `Field(description=...)`, перелік допустимих значень і обмеження на кшталт `pattern` чи `ge` описують очікування для розробника й моделі.

![Три ролі Pydantic: схема, валідатор застосунку й документація](../original/images/03-01.png)

> **💡 Важлива деталь.** За замовчуванням Pydantic ігнорує зайві поля (`extra="ignore"`). Для контракту, який має відхиляти зайві ключі, задайте `ConfigDict(extra="forbid")`.

**Локальна перевірка прикладів.** Нижче наведено фактичні результати для Python 3.14.7 і Pydantic 2.14.4 (`pydantic-core` 2.50.5). Python-блоки можна виконати послідовно в одному процесі. Виклик сервісу пошуку в прикладі виходу замінено тестовою реалізацією.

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

Для прикладу залишимо ключові поля із секції 02. У цій моделі застосунку дозволено і пропуск `max_price`, і явне `None`. Обидва означають пошук без цінового фільтра. У схемі аргументів із секції 02 явне JSON `null` для цього поля відхиляється. Поля `cabin` і `currency` тут опущено, а ціну подано в USD.

```python
from typing import Self
from pydantic import field_validator, model_validator

class SearchFlightsInput(BaseModel):
    """Пошук авіарейсів між двома аеропортами."""
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(pattern=r"^[A-Z]{3}$", description="IATA-код вильоту")
    destination: str = Field(pattern=r"^[A-Z]{3}$", description="IATA-код прибуття")
    date: Date = Field(description="Дата вильоту у форматі YYYY-MM-DD")
    adults: int = Field(default=1, ge=1, le=9)
    max_price: float | None = Field(default=None, ge=0, description="Верхня межа ціни в USD")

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
{'origin': 'KBP', 'destination': 'WAW', 'date': '2027-01-15', 'adults': 1, 'max_price': None}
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

**Схема виходу**

```python
class FlightResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    airline: str
    flight_number: str
    departure_time: str
    arrival_time: str
    price_usd: float = Field(ge=0)

class SearchFlightsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flights: list[FlightResult]
    total_found: int = Field(ge=0)
    search_date: Date
```

**Використання у реалізації інструмента**

```python
def search_flights(params: SearchFlightsInput, external_api) -> dict:
    raw = external_api.search(
        origin=params.origin,
        destination=params.destination,
        date=params.date,
        adults=params.adults,
        max_price=params.max_price,
    )
    out = SearchFlightsOutput.model_validate(raw)
    return out.model_dump(mode="json")

class ExampleFlightAPI:
    def search(self, *, origin, destination, date, adults, max_price):
        return {
            "flights": [{
                "airline": "Example Air",
                "flight_number": "EX123",
                "departure_time": "09:00",
                "arrival_time": "10:30",
                "price_usd": 120,
            }],
            "total_found": 1,
            "search_date": date,
        }

result = search_flights(params, ExampleFlightAPI())
print(result)
broken = {**result, "flights": [{**result["flights"][0], "price_usd": -1}]}
show_error(lambda: SearchFlightsOutput.model_validate(broken))
```

```text
{'flights': [{'airline': 'Example Air', 'flight_number': 'EX123', 'departure_time': '09:00', 'arrival_time': '10:30', 'price_usd': 120.0}], 'total_found': 1, 'search_date': '2027-01-15'}
[(('flights', 0, 'price_usd'), 'greater_than_equal')]
```

`model_dump(mode="json")` повертає JSON-сумісний словник. `model_dump_json()` повертає рядок JSON. У цьому прикладі поля часу мають тип `str` і перевіряються як рядки. Календарна перевірка застосовується до `search_date`, оголошеного як `date`. На межі інструмента перетворіть очікуваний `ValidationError` у погоджений формат помилки.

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

<div id="k7o0q">

<div id="grid-item-0_k7o0q">

![Закритість схеми, контроль витоків та інтеграція Pydantic](../original/images/03-02.png)

</div>

<div id="grid-item-1_k7o0q">

`extra="forbid"` допомагає виявити зайві аргументи. Формат помилки визначає, які деталі можна повернути моделі. Схеми вводу й результату дають застосунку змогу перевірити дані на обох межах інструмента.

</div>

</div>
