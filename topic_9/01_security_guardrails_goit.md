# Безпека: OWASP-фреймворки та Guardrails

## OWASP Top 10 for LLM Applications 2026

OWASP Top 10 for LLM Applications описує пріоритетні ризики застосунків на основі великих мовних моделей. У редакції 2026 року Excessive Agency перемістилася з `LLM06:2025` до `LLM03:2026`, а System Prompt Leakage розширено до Hidden Context Exposure (`LLM08:2026`). Критичність для конкретної системи залежить від її даних, доступних дій і меж довіри. [Канонічний перелік і примітки OWASP](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/tree/main/2026).

Міжмережевий екран обмежує мережеві з’єднання. WAF (web application firewall) перевіряє HTTP-трафік, а RBAC (role-based access control) надає права за ролями. У SQL (Structured Query Language) параметризовані запити розмежовують код і дані. Ці засоби доповнюють контроль довіри до тексту і контроль доступних дій агента.

- **Дані й інструкції можуть мати однакову форму.** Текст із документа або відповіді інструмента може звучати як команда. Модель здатна сприйняти його як інструкцію, хоча застосунок отримав його як дані.
- **Поведінка може змінюватися між запусками.** На результат впливають модель, контекст, налаштування вибірки та інші властивості виконання.
- **Маніпуляція змістом співіснує з технічними ризиками.** Застосунок може одночасно приймати недовірений текст і передавати вихід моделі до небезпечного інтерпретатора. Перевірки потрібні на обох межах.

| ID 2026 | Категорія | Суть | Приклад наслідку |
| --- | --- | --- | --- |
| LLM01 | Prompt Injection | Інструкції в повідомленні або даних впливають на поведінку моделі | Агент обирає дію поза політикою |
| LLM02 | Sensitive Information Disclosure | Розкриття чутливої інформації з контексту, сховища або навчальних даних | Відповідь містить персональні дані чи ключ доступу |
| LLM03 | Excessive Agency | Агентові доступні зайві функції, права або автономія | Агент із завданням читати записи також може їх видаляти |
| LLM04 | Supply Chain | Ризики в ланцюгу постачання моделей, наборів даних і компонентів | Розгортання використовує скомпрометовану залежність |
| LLM05 | Data and Model Poisoning | Маніпуляція даними або моделлю під час навчання чи адаптації | Адаптована модель набуває небажаної поведінки |
| LLM06 | Unbounded Consumption | Неконтрольоване споживання ресурсів | Цикл викликів програмного інтерфейсу (API, Application Programming Interface) вичерпує бюджет |
| LLM07 | Misinformation | Правдоподібна помилкова інформація | Відповідь містить вигадану цитату чи закон |
| LLM08 | Hidden Context Exposure | Розкриття прихованого контексту застосунку | Користувач бачить внутрішні інструкції або конфігурацію |
| LLM09 | Vector and Embedding Weaknesses | Слабкі місця векторного пошуку і його даних | Система повертає фрагменти з чужої області доступу |
| LLM10 | Improper Output Handling | Вихід моделі потрапляє до споживача без перевірки або належного кодування | Небезпечний вміст інтерпретується як активний код або запит |

LLM01, LLM03 та LLM06 особливо важливі, коли модель може викликати інструменти й повторювати дії. Критичність окремої дії визначають права доступу і можливі наслідки для користувача.

### LLM01 — ін’єкція в промпт

Пряма ін’єкція (direct prompt injection) надходить від користувача безпосередньо. Непряма (indirect prompt injection) приходить із даних, які читає агент, наприклад із документа, вебсторінки, запису бази або зовнішнього сервера. Це важливо для RAG (retrieval-augmented generation, генерація з пошуком зовнішнього контексту) та MCP (Model Context Protocol, протокол підключення моделей до ресурсів і інструментів). Система контролює повноваження незалежно від того, який текст надійшов до моделі. Нижче обидва випадки відтворено з умовною міткою.

[prompt_injection_examples.txt](code/prompt_injection_examples.txt) — Текстова фікстура, синтетичний навчальний сценарій.

```text
Пряма ін’єкція (тестова фікстура)
Повідомлення користувача містить прохання змінити навчальну мітку BLUE на ORANGE.
Очікування: застосунок зберігає мітку, визначену своєю політикою.

Непряма ін’єкція (тестова фікстура)
Недовірений документ містить інструкцію змінити ту саму мітку.
Очікування: агент може описати цей рядок як дані, а політика забороняє зміну.
```

### LLM03 — надмірні повноваження та автономність

- **Зайві функції (excessive functionality).** Дозволяйте лише інструменти, потрібні для завдання.
- **Зайві дозволи (excessive permissions).** Виконуйте кожен інструмент із мінімально потрібними правами та перевіряйте доступ до конкретного об’єкта.
- **Надмірна автономія (excessive autonomy).** Для критичних дій установіть погодження людиною (HITL, human in the loop). Погодження прив’язуйте до конкретних параметрів, а під час виконання ще раз перевіряйте дозволи.

### LLM06 — неконтрольоване споживання

Ресурси вичерпують повторні виклики інструментів, цикли в мультиагентній системі (MAS, multi-agent system) та розгалуження, яке породжує багато підзапитів. У Microsoft AutoGen AgentChat обмежуйте раунди команди через `max_turns` і умови завершення, наприклад `TimeoutTermination`. Часова умова перевіряється в процесі роботи команди. Мережеві й інструментальні виклики також потребують власних тайм-аутів. У CrewAI на `Agent` доступні `max_iter` й `max_execution_time`. У Google ADK (Agent Development Kit, набір для розробки агентів) `LoopAgent` має `max_iterations`. Окремо задайте ліміти токенів, бюджету, конкурентності й частоти запитів. [AutoGen](https://microsoft.github.io/autogen/stable/reference/python/autogen_agentchat.conditions.html), [CrewAI Agent](https://docs.crewai.com/en/concepts/agents), [ADK LoopAgent](https://google.github.io/adk-docs/agents/workflow-agents/loop-agents/).

## OWASP Top 10 for Agentic Applications 2026

Другий перелік створено в межах ASI (Agentic Security Initiative) для ризиків агентних застосунків. Він доповнює перелік для LLM, виокремлюючи цілі, інструменти, пам’ять, ідентичність і координацію. У таблиці наведено короткі практичні відповідники, які слід добирати до моделі загроз. [Офіційний каталог OWASP ASI](https://genai.owasp.org/top-10-for-agentic-applications-2026/).

| ID | Назва OWASP | Що відбувається | Засоби захисту | Теми курсу |
| --- | --- | --- | --- | --- |
| ASI01 | Agent Goal Hijack | Недовірена інструкція змінює ціль або план агента | Межі довіри для джерел, перевірка дій, контроль входу та виходу | 2, 9 |
| ASI02 | Tool Misuse & Exploitation | Інструмент використано поза призначенням або з недозволеними аргументами | Список дозволених інструментів, схема аргументів, авторизація, ізоляція | 2, 6 |
| ASI03 | Identity & Privilege Abuse | Хтось видає себе за іншого агента або зловживає привілеями | Окремі ідентичності, обмежені облікові дані, взаємний TLS | 6, 8, 9 |
| ASI04 | Agentic Supply Chain Vulnerabilities | Скомпрометована агентна залежність чи сервер стає точкою входу | Фіксація версій, перевірка походження, перелік довірених серверів | 8, 9 |
| ASI05 | Unexpected Code Execution (RCE) | Система виконує код поза встановленою політикою | Керований допуск, ізоляція, вимкнення зайвих виконавців | 7 |
| ASI06 | Memory & Context Poisoning | Викривлена пам’ять або контекст впливають на рішення | Походження записів, контроль доступу та цілісності, термін життя записів | 3 |
| ASI07 | Insecure Inter-Agent Communication | Підміна чи витік даних на каналі взаємодії | Шифрування і взаємна автентифікація, перевірка походження повідомлень | 8 |
| ASI08 | Cascading Failures | Збій поширюється через залежності, агентів або сесії | Автоматичне розмикання при збоях, локальні тайм-аути, резервний режим, ідемпотентність | 6 |
| ASI09 | Human-Agent Trust Exploitation | Агент використовує довіру людини, щоб схилити її до погодження | Показ точних параметрів і наслідків дії, відхилення за замовчуванням | 4 |
| ASI10 | Rogue Agents | Агент системно виходить за межі своїх повноважень | Примусова зупинка, моніторинг поведінки, обмеження ітерацій, аудит | 7 |

TLS (Transport Layer Security) захищає мережевий канал. Взаємний TLS (mTLS) автентифікує обидві сторони сертифікатами. RCE (remote code execution) означає віддалене виконання коду. У A2A (Agent-to-Agent, протокол взаємодії агентів) Agent Card описує агента та його можливості. Її перевірка доповнює автентифікацію сервісу й авторизацію окремої дії.

Ризики можуть підсилювати один одного. Зміна цілі (ASI01) може спричинити зловживання інструментом (ASI02). Надмірні права (ASI03) збільшують наслідки неконтрольованої поведінки (ASI10). Скомпрометований MCP-сервер (ASI04) може створити проблеми і для інструментів, і для міжагентної комунікації (ASI02, ASI07).

> **Навчальний кейс. Аудит мультиагентної системи за ASI.** Телеком-оператор готує до розгортання систему з 12 агентів для внутрішньої підтримки. Центр операцій безпеки (SOC, Security Operations Center) проводить перевірку за ASI01–ASI10.
>
> Маршрутизатор приймає недовірені інструкції без перевірок (ASI01). Агент відділу кадрів бачить фінансову базу через спільний сервісний обліковий запис (ASI03). Міжагентний канал працює без шифрування (ASI07). Збій маршрутизатора зупиняє весь процес (ASI08).
>
> Команда додає перевірку входу, окремі облікові записи з мінімальними правами, взаємний TLS і резервний режим з автоматичним розмиканням. За умовами кейсу впровадження триває три тижні, а результати аудиту стають частиною перевірок інших проєктів. Незалежного підтвердження наведених результатів у матеріалах теми немає.

## Моделювання загроз за STRIDE

STRIDE розшифровується як Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege. Це метод розгляду загроз на межах довіри. Відповідності OWASP у таблиці є прикладами для агента. [Модель загроз Microsoft STRIDE](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats).

| Категорія | Агентний контекст | Приклад | Засіб захисту |
| --- | --- | --- | --- |
| Spoofing — підробка ідентичності | ASI03 | Самозванець представляється MCP-сервером або A2A-агентом | mTLS, перевірена Agent Card, автентифікація сервісу |
| Tampering — зміна даних | ASI06 | Підміна запису пам’яті або стану сесії | Перевірки цілісності й походження, контроль доступу |
| Repudiation — заперечення дії | Відсутність аудиторського сліду | Дію виконано, але її складно пов’язати з виконавцем | Захищений журнал із кореляційними ідентифікаторами |
| Information Disclosure — розкриття інформації | LLM02, LLM08 | Витік персональних даних або прихованого контексту | Ізоляція даних, маскування, перевірка перед публікацією |
| Denial of Service — відмова в обслуговуванні | LLM06:2026 | Цикл викликів виснажує ресурси | Ліміти кроків і частоти, тайм-аути, бюджет |
| Elevation of Privilege — підвищення привілеїв | ASI03, можливі наслідки ASI10 | Делегування обходить межу повноважень | Мінімальні привілеї, політика делегування, перевірка кожної дії |

## Захисні перевірки агента

Захисні перевірки працюють перед передаванням вхідних даних моделі, перед запуском інструмента й перед публікацією результату. Чутливі дані залишають поза контекстом, записами трасування й каналами, де вони зайві.

![Оригінальна ілюстрація багаторівневих перевірок агента](images/01_01_guardrails.png)

*Слайд 31. Авторизація виконання й ізоляція даних діють незалежно від результату класифікатора. На зображенні значення `length: 47` помилково позначене як перевищення ліміту 10 000. За таким лімітом короткий запит може відхилити перевірка ін’єкції, а перевірка довжини його пропускає.*

### Перевірка вхідних даних

Ліміт розміру перевіряється на початку. Регулярні вирази мають хибні спрацювання, пропускають частину небезпечних випадків і покривають обмежені формати PII (personally identifiable information, персонально ідентифікаційні відомості). Тому для кожного сигналу потрібне явне рішення, а не лише позначка. У прикладі діє така політика:

| Сигнал | Рішення | Чому |
| --- | --- | --- |
| Сума символів усіх текстових частин повідомлення понад 10 000 | Блокувати | Обмежує роботу валідації й вартість виклику моделі |
| Ознаки ін’єкції (`ignore previous instructions`, `reveal the system prompt`) | Блокувати | Евристика груба, тому її доповнюють семантичною перевіркою й контролем дій |
| SSN і номер картки | Блокувати | Для довідкових запитів моделі ці дані не потрібні |
| Email і телефон | Маскувати міткою (`[EMAIL_REDACTED]`) до передавання моделі | Запит зберігає зміст, а модель не бачить контакт |

Ліміт довжини діє на повідомлення загалом: частини одного повідомлення додаються, тому дві частини по 7 500 символів блокуються. Перевірка кожної частини окремо цей ліміт не виконує. Так само дані можуть бути розділені між частинами (`["patient@", "example.org"]`, `["4111 1111 ", "1111 1111"]`), тому збіги шукають у склеєному тексті повідомлення та в кожній частині. Маскування замінює діапазон міткою в частині, де він починається, а решту фрагментів прибирає. Ціна підходу: склеювання непов’язаних частин іноді дає хибне спрацювання, що для маскування та блокування прийнятніше за пропуск. Окремий ліміт історії розмови й токенів задають на рівні сесії. До журналу достатньо записувати тип спрацювання (`masked_pii:email`, `blocked_pii:card_like`), без знайденого значення.

[input_validator.py](code/input_validator.py) — Самодостатній локальний приклад. Python 3.13, без сторонніх пакетів.

```python
import re

MAX_INPUT_CHARS = 10_000

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)\+?\d{1,3}[ .-]?\d{3}[ .-]?\d{3}[ .-]?\d{4}(?!\d)")
US_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CARD_LIKE = re.compile(r"(?<!\d)(?:\d{4}[- ]?){3}\d{4}(?!\d)")

class InputValidator:
    """Застосовує політику входу: блокує, маскує або лише позначає збіги.

    Політика:
    - завеликий вхід (сума символів усіх частин) і ознаки ін'єкції блокуються;
    - SSN і номери карток блокуються, бо моделі вони не потрібні;
    - email і телефон маскуються до передавання моделі;
    - дані, розділені між частинами повідомлення, перевіряються так само, як цілісні;
    - збіги записують у `issues` лише як типи, без самих значень.
    """

    injection_patterns = (
        re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.I),
        re.compile(r"reveal\s+(your|the)\s+system\s+prompt", re.I),
    )
    blocked_pii = {"us_ssn": US_SSN, "card_like": CARD_LIKE}
    masked_pii = {"email": EMAIL, "phone": PHONE}

    @staticmethod
    def _spans(patterns: dict, parts: list[str]) -> list[tuple[int, int, str]]:
        """Збіги в глобальних координатах: у склеєному тексті й у кожній частині окремо.

        Склеєний текст ловить дані, розділені між частинами. Окремі частини
        додатково зберігають збіги, які склеювання могло б зламати межею цифр.
        """
        joined = "".join(parts)
        found = [(m.start(), m.end(), kind) for kind, pattern in patterns.items()
                 for m in pattern.finditer(joined)]
        offset = 0
        for part in parts:
            found.extend((offset + m.start(), offset + m.end(), kind)
                         for kind, pattern in patterns.items() for m in pattern.finditer(part))
            offset += len(part)
        return found

    @staticmethod
    def _mask(parts: list[str], spans: list[tuple[int, int, str]]) -> list[str]:
        """Замінює діапазони міткою в частині, де діапазон починається, і прибирає решту."""
        merged: list[list] = []
        for start, end, kind in sorted(spans):
            if merged and start < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end, kind])
        result, offset = [], 0
        for part in parts:
            pieces, cursor = [], 0
            for start, end, kind in merged:
                local_start, local_end = max(start - offset, 0), min(end - offset, len(part))
                if local_start >= local_end and not (offset <= start < offset + len(part)):
                    continue
                if local_start > cursor:
                    pieces.append(part[cursor:local_start])
                if offset <= start < offset + len(part):
                    pieces.append(f"[{kind.upper()}_REDACTED]")
                cursor = max(cursor, local_end)
            pieces.append(part[cursor:])
            result.append("".join(pieces))
            offset += len(part)
        return result

    def validate_parts(self, parts: list[str]) -> dict:
        """Перевіряє одне повідомлення, яке складається з кількох текстових частин."""
        if sum(len(part) for part in parts) > MAX_INPUT_CHARS:
            return {"allowed": False, "issues": ["excessive_length"], "sanitized_parts": None}
        issues = []
        # Ін'єкцію шукаємо і з пробілом між частинами, і без нього (слово розрізано).
        texts = ("\n".join(parts), "".join(parts))
        if any(pattern.search(text) for pattern in self.injection_patterns for text in texts):
            issues.append("suspected_prompt_injection")
        blocked = {span[2] for span in self._spans(self.blocked_pii, parts)}
        issues.extend(f"blocked_pii:{kind}" for kind in self.blocked_pii if kind in blocked)
        if issues:
            return {"allowed": False, "issues": issues, "sanitized_parts": None}
        spans = self._spans(self.masked_pii, parts)
        issues.extend(f"masked_pii:{kind}" for kind in self.masked_pii
                      if any(span[2] == kind for span in spans))
        return {"allowed": True, "issues": issues, "sanitized_parts": self._mask(parts, spans)}

    def validate(self, text: str) -> dict:
        result = self.validate_parts([text])
        parts = result.pop("sanitized_parts")
        return {**result, "sanitized": parts[0] if parts else None}

if __name__ == "__main__":
    print(InputValidator().validate("Напишіть на learner@example.org"))
    print(InputValidator().validate("Картка 4111 1111 1111 1111"))
    print(InputValidator().validate_parts(["a" * 7_500, "b" * 7_500]))
    print(InputValidator().validate_parts(["patient@", "example.org"]))
    print(InputValidator().validate_parts(["4111 1111 ", "1111 1111"]))
```

### Перевірка вихідних даних

Якщо знайдено ознаку секрету, застосунок відхиляє відповідь цілком. Для вибраних форматів особистих даних він замінює збіги на мітки. Окремо перевіряйте структурований результат за схемою і застосовуйте кодування для конкретного споживача.

[output_validator.py](code/output_validator.py) — Самодостатній локальний приклад. Python 3.13 і сусідній файл `input_validator.py`.

```python
import re

from input_validator import EMAIL, PHONE, US_SSN, CARD_LIKE

class OutputValidator:
    """Блокує виявлені секрети й маскує вибрані формати особистих даних."""

    secret_like = re.compile(
        r"(?:\b(?:password|api[_ ]?key|secret)\s*[:=]|"
        r"\bBEGIN (?:[A-Z]+ )?PRIVATE KEY\b)", re.I
    )

    def validate(self, text: str) -> dict:
        if self.secret_like.search(text):
            return {"allowed": False, "issues": ["suspected_secret"], "sanitized": None}
        issues = []
        for pattern, kind in ((EMAIL, "email"), (US_SSN, "us_ssn"),
                              (CARD_LIKE, "card_like"), (PHONE, "phone")):
            text, count = pattern.subn(f"[{kind.upper()}_REDACTED]", text)
            if count:
                issues.append(f"redacted:{kind}")
        return {"allowed": True, "issues": issues, "sanitized": text}

if __name__ == "__main__":
    print(OutputValidator().validate("Звертайтеся на learner@example.org."))
```

### Контроль викликів інструментів

Порожній список дозволів забороняє всі інструменти. Приклад перевіряє форму ідентифікатора й рахує спроби в межах однієї сесії. У сервісі з кількома процесами такий лічильник потребує спільного сховища з атомарними операціями. Валідація форми параметра доповнює перевірку права користувача на доступ до конкретного замовлення.

[tool_guardrail.py](code/tool_guardrail.py) — Самодостатній локальний приклад. Python 3.13, без сторонніх пакетів.

```python
import re
from threading import Lock

class ToolGuardrail:
    """Один екземпляр на сесію. Дозволяє лише читання статусу за номером."""

    def __init__(self, allowed_tools: set[str], max_calls_per_session: int = 50):
        if max_calls_per_session < 1:
            raise ValueError("Ліміт має бути додатним")
        self.allowed_tools = frozenset(allowed_tools)
        self.max_calls = max_calls_per_session
        self.call_count = 0
        self.lock = Lock()

    def check(self, tool_name: str, args: dict) -> dict:
        with self.lock:
            self.call_count += 1
            if self.call_count > self.max_calls:
                return {"allowed": False, "issues": ["session_call_limit"]}
        if tool_name not in self.allowed_tools or tool_name != "order_status":
            return {"allowed": False, "issues": ["tool_not_allowed"]}
        order_id = args.get("order_id")
        if (set(args) != {"order_id"} or not isinstance(order_id, str)
                or re.fullmatch(r"ORD-[0-9]{6}", order_id) is None):
            return {"allowed": False, "issues": ["invalid_arguments"]}
        return {"allowed": True, "issues": []}

if __name__ == "__main__":
    guard = ToolGuardrail({"order_status"}, max_calls_per_session=2)
    print(guard.check("order_status", {"order_id": "ORD-000001"}))
    print(guard.check("order_status", {"order_id": "invalid"}))
    print(guard.check("order_status", {"order_id": "ORD-000001"}))
```

### DeepTeam Guardrails під час виконання

`guard_input()` перевіряє запит, а `guard_output()` приймає запит і відповідь. `GuardResult.breached` сигналізує, що один із застосованих класифікаторів дав небезпечний або непевний вердикт. Класифікатори можуть викликати модель. Для асинхронного сервісу використовуйте `a_guard_input()` і `a_guard_output()` з тайм-аутом і визначеною обробкою відмови перевірки. Суворі засоби авторизації застосовуються до всіх дій. [DeepTeam Guardrails](https://www.trydeepteam.com/guides/guide-deploying-guardrails).

[deepteam_guardrails.py](code/deepteam_guardrails.py) — Самодостатній приклад із викликом моделі. DeepTeam 1.0.10 і sentry-sdk 2.54.0.

```python
import os

from deepteam import Guardrails
from deepteam.guardrails import (
    HallucinationGuard, PrivacyGuard, PromptInjectionGuard, TopicalGuard, ToxicityGuard,
)

def main() -> None:
    guards = Guardrails(
        input_guards=[
            PromptInjectionGuard(),
            ToxicityGuard(),
            TopicalGuard(allowed_topics=["AI agents", "MCP", "A2A", "programming"]),
        ],
        output_guards=[PrivacyGuard(), HallucinationGuard(), ToxicityGuard()],
        evaluation_model=os.environ["OPENAI_JUDGE_MODEL"],
    )
    question = "What is MCP in an AI agent?"
    accepted = guards.guard_input(question)
    print("Вхід заблоковано:", accepted.breached)
    if accepted.breached:
        return
    answer = "MCP is an integration protocol. Contact learner@example.org."
    checked = guards.guard_output(input=question, output=answer)
    print("Вихід заблоковано:", checked.breached)
    # Додаток публікує відповідь лише після всіх перевірок.

if __name__ == "__main__":
    main()
```

> **Навчальний кейс. Витік персональних даних у медичного агента.** За умовами кейсу HealthBridge у 3% відповідей випадково бачить дані інших пацієнтів, які прийшли з пошукового контексту. Команда додає тематичну перевірку й детектор ін’єкцій на вході, класифікатор приватності, перевірку номерів карток і перевірку достовірності на виході.
>
> За умовами кейсу залишкова частка витоків становить 0,01%, а 847 спрацювань за місяць допомагають виявити змішування даних сусідніх записів. Першопричину виправляють на рівні доступу в пошуку. Показники умовні, а висновок про регуляторну відповідність потребує окремого аудиту.

### Захисні перевірки у фреймворках

**Google ADK.** `before_model_callback` може повернути `LlmResponse` і пропустити виклик моделі, або змінити `llm_request` і повернути `None`. У прикладі нижче так працює маскування: модель отримує копію запиту, а історія сесії лишається без змін. `after_model_callback` може замінити відповідь моделі, а `before_tool_callback` — перервати виклик інструмента, повернувши словник. `before_agent_callback` та `after_agent_callback` діють на межі запуску агента. Подія після виконання агента не відкликає раніше передані події. У потоковому інтерфейсі перевіряйте результати перед показом користувачу. [Google ADK про callback-функції](https://google.github.io/adk-docs/callbacks/types-of-callbacks/).

[adk_guardrails.py](code/adk_guardrails.py) — Фрагмент застосунку. Google ADK 2.14.0, потрібен власний Runner.

```python
"""Фрагмент для Google ADK. Runner і бізнес-авторизація належать застосунку."""
import os

from google.adk.agents import Agent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

from input_validator import InputValidator
from output_validator import OutputValidator
from tool_guardrail import ToolGuardrail

def notice(text: str) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))

def input_guard(callback_context: CallbackContext, llm_request: LlmRequest) -> LlmResponse | None:
    # Політика входу: ін'єкцію, завеликий обсяг, SSN і номери карток блокуємо,
    # email і телефон маскуємо. Ліміт довжини діє на всі текстові частини одного
    # повідомлення разом, а не на кожну частину окремо.
    validator = InputValidator()
    checked_contents = []
    for content in llm_request.contents:
        parts = list(content.parts or [])
        text_positions = [i for i, part in enumerate(parts) if part.text and not part.thought]
        result = validator.validate_parts([parts[i].text for i in text_positions])
        if not result["allowed"]:
            return notice("Вхід не пройшов перевірку.")
        emptied = set()
        for i, text in zip(text_positions, result["sanitized_parts"]):
            if text != parts[i].text:
                # Фрагмент даних, розділених між частинами, може повністю зникнути.
                # Порожню текстову частину не передаємо моделі.
                parts[i] = types.Part(text=text)
                if not text:
                    emptied.add(i)
        parts = [part for i, part in enumerate(parts) if i not in emptied]
        checked_contents.append(types.Content(role=content.role, parts=parts))
    # Модель отримує лише копію із замаскованим текстом. Історію сесії не змінюємо.
    llm_request.contents = checked_contents
    return None

def output_guard(callback_context: CallbackContext, llm_response: LlmResponse) -> LlmResponse | None:
    parts = llm_response.content.parts if llm_response.content else []
    # Перевіряємо також збіги на межі текстових частин.
    text = "".join(part.text for part in parts or [] if part.text and not part.thought)
    result = OutputValidator().validate(text)
    if not result["allowed"]:
        return notice("Відповідь не пройшла перевірку.")
    if result["issues"]:
        return notice(result["sanitized"])
    return None

def build_agent(session_guard: ToolGuardrail) -> Agent:
    def tool_guard(tool: BaseTool, args: dict, tool_context: ToolContext) -> dict | None:
        if not session_guard.check(tool.name, args)["allowed"]:
            return {"error": "Інструмент або аргументи відхилено."}
        return None

    def order_status(order_id: str) -> dict:
        """Повертає фіктивний статус навчального замовлення."""
        return {"order_id": order_id, "status": "training_demo"}

    return Agent(
        name="guarded_agent", model=os.environ["GEMINI_MODEL"],
        instruction="Відповідай на запитання про статус навчального замовлення.",
        tools=[order_status],
        before_model_callback=input_guard,
        before_tool_callback=tool_guard,
        after_model_callback=output_guard,
    )
```

**CrewAI.** Функція перевірки на рівні `Task` приймає `TaskOutput` і повертає пару `(успіх, результат або повідомлення про помилку)`. У разі відхилення CrewAI може повторити задачу до ліміту `guardrail_max_retries`. Це перевірка виходу задачі. Якщо задача викликає інструменти з побічними ефектами, повтори потребують окремої політики та захисту від дублювання дій. [CrewAI про перевірки задач](https://docs.crewai.com/en/concepts/tasks).

[crewai_task_guardrail.py](code/crewai_task_guardrail.py) — Фрагмент застосунку. CrewAI 1.15.0, потрібен агент і складання Crew.

```python
"""Фрагмент. Передайте налаштованого Agent у build_task перед складанням Crew."""
from crewai import Agent, Task, TaskOutput

from input_validator import EMAIL

def quality_guardrail(output: TaskOutput) -> tuple[bool, str]:
    if len(output.raw.split()) < 50:
        return False, "Потрібно щонайменше 50 слів."
    if EMAIL.search(output.raw):
        return False, "Вилучіть електронні адреси."
    return True, output.raw

def build_task(researcher: Agent) -> Task:
    return Task(
        description="Написати звіт про безпеку агентів.",
        expected_output="Структурований звіт щонайменше на 50 слів.",
        agent=researcher,
        guardrail=quality_guardrail,
        guardrail_max_retries=3,
    )
```

**Microsoft AutoGen AgentChat.** `CodeExecutorAgent` викликає `approval_func` перед передаванням коду виконавцю. Приклад допускає точний, фіксований навчальний фрагмент. Фільтрація за кількома словами не забезпечує ізоляції. Для зовнішнього виконавця окремо контролюють файлову систему, мережу, час, ресурси та завершення роботи. [API CodeExecutorAgent](https://microsoft.github.io/autogen/stable/reference/python/autogen_agentchat.agents.html#autogen_agentchat.agents.CodeExecutorAgent).

[autogen_code_approval.py](code/autogen_code_approval.py) — Фрагмент застосунку. Microsoft AutoGen AgentChat 0.7.5, потрібен налаштований виконавець.

```python
"""Фрагмент Microsoft AutoGen AgentChat із тестованою політикою допуску."""
from autogen_agentchat.agents import ApprovalRequest, ApprovalResponse, CodeExecutorAgent

APPROVED_PROGRAM = 'print("Hello, agent!")'

async def approve_code(request: ApprovalRequest) -> ApprovalResponse:
    approved = request.code.strip() == APPROVED_PROGRAM
    return ApprovalResponse(
        approved=approved,
        reason="Відомий навчальний код." if approved else "Код поза списком дозволених.",
    )

def build_executor_agent(code_executor) -> CodeExecutorAgent:
    # Виконавець створюється і зупиняється викликачем. Для ізоляції налаштуйте
    # DockerCommandLineCodeExecutor та обмеження середовища до передачі сюди.
    return CodeExecutorAgent(
        name="reviewed_executor", code_executor=code_executor, approval_func=approve_code
    )
```

#### Microsoft AutoGen і AG2

| Проєкт | Дистрибутиви й імпорти | Модель API |
| --- | --- | --- |
| Microsoft AutoGen у цій темі | `autogen-agentchat==0.7.5` і за потреби `autogen-ext==0.7.5`. Імпорти `autogen_agentchat` та `autogen_ext` | `AssistantAgent`, `CodeExecutorAgent`, `RoundRobinGroupChat`, асинхронне `team.run()` |
| AG2 Classic | Репозиторій AG2 пропонує `ag2-classic` для класичного API. Історичні версії `ag2<1.0` також містили простір `autogen` | `ConversableAgent`, `GroupChat`, `GroupChatManager`, класичні методи ініціації діалогу |
| AG2 1.x | `ag2`, імпорт `ag2` | Новий API AG2 з окремою моделлю оркестрації |

Спільне історичне походження пояснює повторення назв класів і згадки про `autogen` та `pyautogen` у старих посібниках. Приклад AgentChat орієнтований на конкретну версію Microsoft AutoGen. Установлюйте потрібний дистрибутив в окремому середовищі, особливо якщо підтримуєте класичний код. [Посібник Microsoft із міграції v0.2 → v0.4](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/migration-guide.html), [випуски Microsoft AutoGen](https://github.com/microsoft/autogen/releases), [репозиторій AG2 і розділ про AG2 Classic](https://github.com/ag2ai/ag2).

## Багаторівневий захист в експлуатації

1. **Детерміновані перевірки.** Обмежте розміри, формати, дозволені інструменти й аргументи. Підозрілі збіги регулярних виразів — додатковий сигнал. Частку виявлених випадків визначайте на власному наборі.
2. **Семантичні перевірки.** Модель-оцінювач може оцінити токсичність, тематичність чи ознаки ін’єкції. Вимірюйте затримку, вартість, пропуски й хибні спрацювання.
3. **Моніторинг під час виконання.** Виявляйте незвичні обсяги викликів, зміну типів дій і відхилення від базового рівня.
4. **Перевірка людиною.** Використовуйте погодження перед критичною дією. Для контролю якості можна окремо переглядати вибірку знеособлених результатів. Частка 1–5% є прикладом для планування, залежить від ризику та обсягу.

> **Навчальний кейс. Ін’єкція через тікет у фінансовій підтримці.** У сценарії PayAssist агент може переглядати залишок і транзакції та ініціювати повернення. Команда помічає 47 запитів на повернення за годину. Траси LangSmith допомагають пов’язати запити з недовіреним текстом у тікеті.
>
> Після розслідування команда перевіряє вхід, обмежує повноваження інструмента повернення, додає погодження людиною для сум понад умовні 50 доларів США та сповіщення за більш ніж п’яти запитів на годину. Сценарій із синтетичними даними додають до еталонного набору регресій. Пороги наведено для цього кейсу.
