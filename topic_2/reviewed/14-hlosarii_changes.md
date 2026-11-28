# Журнал змін — Глосарій

Дата перевірки — 2026-11-29

Визначення зіставлено з перевіреними секціями 01–13. Збережено всі терміни оригіналу та порядок тематичних блоків.

- **Було** → Tool calling описано лише як виконання в середовищі застосунку, а Gemini — загально як інтерфейс із підтримкою multi-tool.  
  **Стало** → Відокремлено запит моделі, клієнтське виконання, результат і серверні інструменти. Для Gemini названо повідомлення `generateContent` та Interactions API й уточнено межі автоматичного виконання в Python SDK.  
  **Чому** → Автоматизація в SDK може виконувати Python-функцію в процесі застосунку, а серверні інструменти запускає провайдер. Можливості виклику залежать від API, моделі й SDK. Toolformer описує окремий спосіб донавчання. У ReAct повернений результат стає спостереженням.  
  **Секції** → 01, 02, 04, 05, 09, 13.  
  **Джерело** → [OpenAI, Function calling](https://developers.openai.com/api/docs/guides/function-calling), [Google, Function calling](https://ai.google.dev/gemini-api/docs/function-calling), [Google Gen AI SDK для Python](https://googleapis.github.io/python-genai/), [Yao та ін., ReAct, § 2](https://arxiv.org/html/2210.03629#S2).

- **Було** → Формат результату та очікувані помилки подано як універсальні складові визначення функції. JSON Schema описано без розрізнення обов’язковості, `null` і типового значення.  
  **Стало** → Визначення функції для моделі відокремлено від ширшого контракту застосунку. Уточнено три властивості полів, підтримку окремої схеми результату та залежність обмежень генерації від API.  
  **Чому** → JSON Schema перевіряє форму даних. Результат, побічні ефекти й правила повтору можуть бути окремою домовленістю. Наприклад, MCP у версії 2025-11-25 має необов’язкове поле `outputSchema`.  
  **Секції** → 02, 04, 06, 08, 13.  
  **Джерело** → [JSON Schema, Draft 2020-12, Validation](https://json-schema.org/draft/2020-12/json-schema-validation), [JSON Schema, Annotations](https://json-schema.org/understanding-json-schema/reference/annotations), [MCP, Tools, 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).

- **Було** → JSON mode і Structured Outputs не визначено. SDK описано як пакет з усім необхідним для розробки.  
  **Стало** → Додано коротке розмежування JSON mode, структурованої фінальної відповіді й строгих аргументів функції на прикладі OpenAI. Визначення SDK прив’язано до клієнтських функцій і відмінностей між версіями.  
  **Чому** → Гарантії залежать від моделі, API, режиму та підтримуваної схеми. Допоміжні функції SDK можуть формувати запит або обробляти виклики.  
  **Секції** → 01, 04, 13.  
  **Джерело** → [OpenAI, Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI, Function calling](https://developers.openai.com/api/docs/guides/function-calling), [Google Gen AI SDK для Python](https://googleapis.github.io/python-genai/).

- **Було** → Pydantic v2 описано як валідатор і генератор схеми без меж цих механізмів.  
  **Стало** → Уточнено, де застосовуються Python-валідатори і від чого залежить приведення типів у строгому режимі. Підтримку згенерованої схеми визначає провайдер.  
  **Чому** → У строгому режимі правила для Python-входу і JSON-входу можуть різнитися. Довільна обробка в Python не зводиться до правил, які провайдер застосовує під час генерації.  
  **Секції** → 03, 04, 13.  
  **Джерело** → [Pydantic, Strict Mode](https://docs.pydantic.dev/latest/concepts/strict_mode/), [Pydantic, JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/).

- **Було** → HTTP/2 згадано без контексту конфігурації. Tenacity приписано повторення типових HTTP-збоїв, а паузи з backoff описано як завжди зростаючі.  
  **Стало** → Уточнено опційність HTTP/2 і межі фазових тайм-аутів. Для Tenacity розділено політику повтору та безпечність операції. Приклад із jitter описує зростання вікна, з якого обирають паузу.  
  **Чому** → HTTPX вимагає явного ввімкнення HTTP/2. Tenacity повторює за налаштованою умовою. За `wait_random_exponential` конкретна пауза може бути коротшою за попередню.  
  **Секції** → 07, 08, 09, 10, 13.  
  **Джерело** → [HTTPX, HTTP/2 Support](https://www.python-httpx.org/http2/), [HTTPX, Timeouts](https://www.python-httpx.org/advanced/timeouts/), [Tenacity, API Reference](https://tenacity.readthedocs.io/en/latest/api.html), [Stripe, Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

- **Було** → Unit-тест обов’язково ізолювався від усіх залежностей. Mock і RESPX описано загально як підміни.  
  **Стало** → Модульний тест визначено за тим, що саме він перевіряє. Уточнено перевірку викликів у `unittest.mock`. RESPX описано окремо від `MockTransport`, використаного в курсі.  
  **Чому** → Підміни дають контроль над залежностями. Реальний мережевий час і фази обміну потребують окремої перевірки.  
  **Секції** → 07, 13.  
  **Джерело** → [Python, unittest](https://docs.python.org/3/library/unittest.html), [Python, unittest.mock](https://docs.python.org/3/library/unittest.mock.html), [RESPX, User Guide](https://lundberg.github.io/respx/guide/), [HTTPX, Mock Transports](https://www.python-httpx.org/advanced/transports/#mock-transports).

- **Було** → Граничні випадки названо рідкісними за визначенням. Формулювання про Hypothesis могло означати вичерпну перевірку. Pact описано як усунення потреби в наскрізних тестах.  
  **Стало** → Граничні випадки визначено за межею або переходом, а property-based тести — за пошуком контрприкладів у заданій області. Pact пов’язано з перевіркою сумісності інтерфейсу.  
  **Чому** → Генерація прикладів і спрощення контрприкладів допомагають знаходити збої. Успішний запуск стосується перевірених прикладів. Контрактний тест перевіряє взаємодію в межах контракту.  
  **Секції** → 07, 13.  
  **Джерело** → [Hypothesis, Documentation](https://hypothesis.readthedocs.io/en/latest/), [Pact, Introduction](https://docs.pact.io/).

Секції 11–12 звірено щодо межі між викликом інструмента та керуванням планом. Окремих словникових статей про планування в оригіналі немає. [LangChain, Plan-and-Execute Agents](https://www.langchain.com/blog/planning-agents).
