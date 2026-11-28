# Журнал змін — Pydantic v2 для валідації входів та виходів

Перевірено 28 листопада 2026 року. Усі сім Python-блоків перевірено послідовним локальним запуском на Python 3.14.7, Pydantic 2.14.4 і pydantic-core 2.50.5. У перевіреній копії наведено фактичний вивід. Для зовнішнього пошуку використано локальну тестову реалізацію.

## 1. Генерація схеми й межі контракту

- **Було** → `GetWeatherInput` використано без оголошення. Згенеровану схему запропоновано безпосередньо передавати провайдеру.
- **Стало** → додано модель міста й виконуваний приклад. Розрізнено схеми валідації та серіалізації, схему аргументів, схему результату інструмента і структуровану відповідь моделі.
- **Чому** → `model_json_schema()` повертає словник. Режим і можливості цільового API визначають, яку схему можна передати. Локально приклад надрукував `['city'] False` і `1`, тобто обов’язковий ключ `city`, заборону зайвих полів і мінімальну довжину.
- **Джерело** → [Pydantic — JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/), [Pydantic — Models](https://docs.pydantic.dev/latest/concepts/models/), [OpenAI — Supported schemas](https://developers.openai.com/api/docs/guides/structured-outputs#supported-schemas).

## 2. Обов’язковість, `None` і значення за замовчуванням

- **Було** → `Optional[float] = None` названо опціональним без пояснення пропуску поля, явного `None` і ролі дефолту.
- **Стало** → додано таблицю чотирьох комбінацій і локальний приклад із `model_fields_set` та `validate_default=True`. Терміни узгоджено із секцією 02.
- **Чому** → у Pydantic v2 `Optional[T]` дозволяє `None`, а можливість пропустити ключ визначає дефолт. У локальному запуску пропущений `limit` дав `missing`, явне `None` для `adults` — `int_type`. Пропущений і явно заданий `max_price` обидва дали `None` у моделі та різний стан у `model_fields_set`. Невалідне значення за замовчуванням `0` пройшло без перевірки дефолту й дало `greater_than_equal` з увімкненою перевіркою.
- **Джерело** → [Pydantic — Migration guide](https://docs.pydantic.dev/latest/migration/#required-optional-and-nullable-fields), [Pydantic — Fields](https://docs.pydantic.dev/latest/concepts/fields/#validate-default-values), [Pydantic — Models](https://docs.pydantic.dev/latest/concepts/models/), [JSON Schema — Annotations](https://json-schema.org/understanding-json-schema/reference/annotations).

## 3. Строгий режим

- **Було** → описано перетворення сирих даних у типізований об’єкт без пояснення строгого режиму.
- **Стало** → показано способи ввімкнути строгість і різницю між `model_validate()` та `model_validate_json()`. Строгість API провайдера описано окремо.
- **Чому** → звичайний режим локально перетворив `"2"` на `2`. Строгий виклик для словника відхилив рядки для `int` і `date`. Строгий виклик для JSON відхилив рядок для `int`, а ISO-дату прийняв.
- **Джерело** → [Pydantic — Strict Mode](https://docs.pydantic.dev/latest/concepts/strict_mode/), [Pydantic — Conversion Table](https://docs.pydantic.dev/latest/concepts/conversion_table/), [OpenAI — Function calling, Strict mode](https://developers.openai.com/api/docs/guides/function-calling#strict-mode).

## 4. Нормалізація та бізнес-правила пошуку рейсів

- **Було** → валідатор поля мав типовий режим `after`, хоча опис обіцяв нормалізацію нижнього регістру перед перевіркою IATA-шаблону. Вхід називався `departure_date`, а ціна мала бути більшою за нуль.
- **Стало** → нормалізацію перенесено в `mode="before"`. Назву `date`, дефолт `adults=1` і межу `max_price >= 0` узгоджено із секцією 02. Локальну модель позначено як спрощений варіант у USD без `cabin` і `currency`, який допускає явне `None` для `max_price`.
- **Чому** → валідатор `after` не виконується для рядка, відхиленого перевіркою `pattern`. Локально `" kbp "` стало `KBP`, `0` дало `0.0`, а однакові аеропорти дали `value_error`. Некоректний код, невалідну календарну дату й зайвий ключ відхилено. У v2 `TypeError` у валідаторі не конвертується в `ValidationError`.
- **Джерело** → [Pydantic — Validators](https://docs.pydantic.dev/latest/concepts/validators/), [Pydantic — Fields](https://docs.pydantic.dev/latest/concepts/fields/), [Pydantic — Migration guide](https://docs.pydantic.dev/latest/migration/).

## 5. Валідація та серіалізація результату

- **Було** → приклад звертався до невизначеного `external_api`, а опис давав загальну гарантію правильного формату.
- **Стало** → сервіс передається явно. Для запуску додано тестову реалізацію, валідацію вкладеного результату й вивід JSON-сумісного словника. Пояснено межі перевірки полів часу типу `str`.
- **Чому** → перевірка виконується під час `model_validate()`, а `model_dump(mode="json")` серіалізує дані. Локальний результат містив дату `'2027-01-15'` і ціну `120.0`. Від’ємну ціну відхилено з кодом `greater_than_equal` за шляхом `('flights', 0, 'price_usd')`.
- **Джерело** → [Pydantic — Models](https://docs.pydantic.dev/latest/concepts/models/), [Pydantic — Serialization](https://docs.pydantic.dev/latest/concepts/serialization/), [Pydantic — Configuration](https://docs.pydantic.dev/latest/api/config/).

## 6. Зайві поля, помилки та LangChain

- **Було** → для приховування входу наведено посилання на обговорення в GitHub. Інтеграцію LangChain подано як єдиний механізм типобезпечного обміну.
- **Стало** → використано документацію API для `hide_input_in_errors` і `include_input`. Пояснено, де налаштовується закритість вкладеної моделі. Для LangChain розрізнено `args_schema`, `ProviderStrategy` та `ToolStrategy`.
- **Чому** → локально синтетичне значення було приховане у `str(exc)`. Поле `input` було присутнє за замовчуванням у `errors()` і `json()` та зникло з `include_input=False`. Стратегії LangChain описують різні способи отримання структурованої відповіді залежно від підтримки моделі та інтеграції.
- **Джерело** → [Pydantic — Configuration](https://docs.pydantic.dev/latest/api/config/), [Pydantic Core — ValidationError](https://docs.pydantic.dev/latest/api/pydantic_core/#pydantic_core.ValidationError), [LangChain — Structured output](https://docs.langchain.com/oss/python/langchain/structured-output), [LangChain — Tools](https://docs.langchain.com/oss/python/langchain/tools).

## 7. Відносні посилання на ілюстрації

- **Було** → `images/03-01.png` і `images/03-02.png` ведуть до файлів відносно папки `original/`.
- **Стало** → у перевіреній копії використано `../original/images/03-01.png` і `../original/images/03-02.png`.
- **Чому** → з папки `reviewed/` обидва шляхи мають вести до наявних оригінальних PNG.
- **Джерело** → [Ілюстрація 1](../original/images/03-01.png), [Ілюстрація 2](../original/images/03-02.png).
