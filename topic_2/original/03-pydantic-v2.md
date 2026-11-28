# Pydantic v2 для валідації входів та виходів

Джерело — [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/52002479/training?blockId=52485725)  
Дата збереження — 2026-11-28

**Pydantic v2** — бібліотека Python для **валідації** та **серіалізації** даних. Її практична цінність у tool/function calling полягає в тому, що одна модель даних може одночасно виконувати три ролі:

1.  **Схема**: автоматично генерує **JSON Schema**, яку можна використати в описі інструмента (щоб модель генерувала аргументи у правильному форматі).
2.  **Валідатор runtime**: приймає «сирі» дані (dict/JSON) і перетворює їх у типізований об’єкт або кидає `ValidationError`.
3.  **Документація**: `Field(description=...)`, `enum`, обмеження (`min_length`, `pattern`, `gt/ge`) і докстрінги формують чіткі очікування для розробника та для LLM.

  

![](images/03-01.png)

  

> **💡Важлива деталь:** за замовчуванням Pydantic ігнорує зайві поля (`extra='ignore'`). Для інструментів зазвичай доцільніше «закривати» схему і забороняти зайві ключі (`extra='forbid'`), щоб помилки ловилися рано й явно.

  

  

## **Що буде в JSON Schema**

Pydantic вміє згенерувати JSON Schema з моделі через `model_json_schema()`.

Це означає, що одна модель стає джерелом правди і для:

- опису `parameters` інструмента,
- runtime-валідації аргументів.

  

**Генерація JSON Schema**

``` routeros
import json

schema = GetWeatherInput.model_json_schema()
print(json.dumps(schema, indent=2, ensure_ascii=False))
```

  

`model_json_schema()` повертає словник зі схемою, яку можна:

- безпосередньо віддати провайдеру як schema для tool calling / structured output;
- або перетворити на «parameters» для інструмента.

  

  

## **Кастомні правила валідації:** **`field_validator`** **і** **`model_validator`**

Валідація в Pydantic має два головні рівні:

- **field validators** — перевіряють або нормалізують окремі поля;
- **model validators** — перевіряють умови між полями (інваріанти моделі).

  

**Вхід для пошуку рейсів (краще через** **`pattern`, ніж тільки** **`min_length/max_length`):**

``` python
from datetime import date
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
from pydantic import field_validator, model_validator

class SearchFlightsInput(BaseModel):
    """Пошук авіарейсів між двома аеропортами."""
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(
        description="IATA код аеропорту вильоту (3 великі літери)",
        pattern=r"^[A-Z]{3}$"
    )
    destination: str = Field(
        description="IATA код аеропорту прибуття (3 великі літери)",
        pattern=r"^[A-Z]{3}$"
    )
    departure_date: date = Field(description="Дата вильоту")
    max_price: Optional[float] = Field(
        default=None,
        gt=0,  # якщо задано — має бути > 0
        description="Макс. ціна (USD), опціонально"
    )

    @field_validator("origin", "destination")
    @classmethod
    def normalize_iata(cls, v: str) -> str:
        # нормалізація корисна: модель може прислати "kbp"
        v = v.strip().upper()
        return v

    @model_validator(mode="after")
    def check_not_same_airport(self):
        if self.origin == self.destination:
            raise ValueError("Аеропорт вильоту і прибуття не можуть збігатися")
        return self
```

  

Що тут важливо:

- `pattern` у `Field` транслюється у JSON Schema як `pattern`, а `min_length/max_length` — як `minLength/maxLength`. Це дає і LLM-підказку, і runtime-валідацію.
- `field_validator` використовується не лише для «reject», а й для **нормалізації** (`strip().upper()`). Це зменшує кількість зайвих повторів викликів через дрібні помилки формату.
- `model_validator(mode="after")` перевіряє інваріант «origin != destination». Це типова задача саме для model-level правил.
- Pydantic при помилках піднімає `ValidationError`, а у власних валідаторах коректно піднімати `ValueError/AssertionError`, які будуть зібрані в `ValidationError`.

  

  

  

## **Валідація виходів інструмента: стабільний формат результатів**

Валідація виходу потрібна для двох речей:

1.  Гарантувати, що інструмент **ніколи не поверне «дивний» формат**, який зламає наступні кроки.
2.  Перетворити «сирі» дані (з API) у типізований об’єкт і серіалізувати його однаково.

  

**Схема виходу:**

``` angelscript
from datetime import date
from pydantic import BaseModel, Field, ConfigDict

class FlightResult(BaseModel):
    airline: str
    flight_number: str
    departure_time: str
    arrival_time: str
    price_usd: float = Field(gt=0)

class SearchFlightsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flights: list[FlightResult]
    total_found: int = Field(ge=0)
    search_date: date
```

  

**Використання у реалізації інструмента:**

``` csharp
from pydantic import ValidationError

def search_flights(params: SearchFlightsInput) -> dict:
    raw = external_api.search(
        params.origin, 
        params.destination, 
        params.departure_date
        )
    try:
        out = SearchFlightsOutput.model_validate(raw)
    except ValidationError as e:
        # тут доцільно перетворити e у стандартизований error-container
        # (ok=false)
        raise

    # Повернення “JSON-ready” структури:
    return out.model_dump(mode="json")
```

  

Пояснення:

- `model_validate()` приймає dict/об’єкти й, валідуючи, формує модель. Це базовий спосіб валідації даних у v2.
- Для повернення результату назовні корисно використовувати **серіалізацію**: `model_dump(mode="json")` або `model_dump_json()`. Pydantic прямо розрізняє «Python mode» і «JSON mode» серіалізації.

  

  

## **Практичні агентні деталі: закритість схеми, витоки, сумісність**

В агентних системах важливо не лише «намалювати» JSON Schema для інструмента, а й зробити так, щоб ця схема реально працювала як бар’єр від типових збоїв: зайвих полів, небезпечних або чутливих значень у повідомленнях про помилки та різної поведінки фреймворків у режимі structured output і tool calling. Саме тут Pydantic v2 дає кілька дуже практичних ручок керування.

  

Поняття **«closed schema»** у щоденній інженерній практиці означає просту річ: модель даних повинна приймати **лише ті поля, які явно визначені**, і відхиляти будь-які «дописані» ключі. У Pydantic це контролюється параметром `extra`, який може бути `ignore`, `allow` або `forbid`, і за замовчуванням поводиться як `ignore` (тобто зайві поля не вважаються помилкою.) Для інструментів таке «ковтання» зайвих полів зазвичай небажане: LLM може випадково додати `lang`, `timezone`, `currency_symbol` або іншу «зручність», яку бекенд не очікує, і тоді виникають або тихі баги, або неочікувана логіка дефолтів.

  

Тому `extra="forbid"` фактично перетворює модель на закритий контракт: якщо LLM згенерує щось зайве, runtime отримає керовану `ValidationError`, а не напівкоректний виклик із прихованими відхиленнями. Це також узгоджується з ідеєю JSON Schema `additionalProperties: false`: «ніяких ключів поза `properties`». Pydantic прямо [документує](https://docs.pydantic.dev/2.0/api/config/) поведінку `extra` і те, що дефолт — `ignore`.

  

Друга практична тема — **витоки даних у помилках**. У звичайних Python-сервісах детальний текст валідаційної помилки може бути корисним для розробника, але в агентних сценаріях цей текст часто повертається назад у «контекст» моделі й потім мимоволі потрапляє в логіку наступних кроків або в аудиторний чи користувацький вивід. Якщо у вхідних даних є потенційно чутливі значення (API-токени, адреси, ідентифікатори, PII), то їх небажано показувати навіть у повідомленні про валідацію.

  

У Pydantic v2 є опція `hide_input_in_errors`, яка приховує введене значення та його тип у тексті помилки (тобто прибирає `input_value=...` і `input_type=...` із повідомлення). Це хороший «мінімальний запобіжник» для ситуацій, коли помилка від інструмента повертається моделі у вигляді Observation.

Тут є тонкість, яку варто розуміти: документація описує [приховування](https://github.com/pydantic/pydantic/issues/7461) саме в друкованому представленні помилки, але в окремих сценаріях серіалізації (`errors()`/`json()`) поведінка може відрізнятися, про що є обговорення в репозиторії Pydantic. Тому в системах із підвищеними вимогами до приватності краще не покладатися лише на цю опцію, а додатково робити «редакцію» (redaction) полів у власному error-container перед поверненням моделі.

  

Третя тема — **сумісність зі structured output та tools у LangChain**. Тут Pydantic зручний тим, що може бути «єдиною точкою правди» і для входів інструмента, і для виходу або структурованої відповіді. LangChain у [документації](https://docs.langchain.com/oss/python/langchain/structured-output) явно вказує, що у structured output як схема може виступати Pydantic-модель, а результат повертається вже як валідований екземпляр цієї моделі (тобто типи, required і обмеження справді перевіряються). Це зменшує кількість ручного парсингу та робить помилки передбачуваними: або валідний об’єкт, або контрольована помилка, яку можна перетворити на стандартний error-container.

Для інструментів LangChain підкреслюється, що **type hints формують схему входу**, а опис (docstring) допомагає моделі правильно застосовувати інструмент. У «структурованих інструментах» (`StructuredTool`) використовується `args_schema` як Pydantic BaseModel: ця модель одночасно повідомляє агенту, які аргументи потрібні, і валідує їх перед виконанням логіки інструмента. Тобто та сама Pydantic-модель працює і як контракт для LLM і як runtime-фільтр.

<div id="k7o0q">

<div id="grid-item-0_k7o0q">

![](images/03-02.png)

  

</div>

<div id="grid-item-1_k7o0q">

У підсумку ці три елементи — «закритість» (extra="forbid"), контроль витоків у помилках (hide_input_in_errors + редагування) та узгоджена інтеграція з LangChain (Pydantic як schema і як args_schema) — разом формує дуже практичну основу для стійкої агентної поведінки. Вони зменшують «плаваючі» виклики інструментів, прибирають клас проблем із зайвими полями, роблять помилки безпечнішими для повернення в контекст моделі й дають єдиний механізм типобезпечного обміну даними між LLM і runtime.

</div>

</div>
