# Тема 9. Безпека, Observability та Evals

Виправлений навчальний матеріал курсу Autonomous Agent Design. Розділи йдуть у порядку меню GoIT. Додаткові блоки розміщені в тих розділах, де їх відкриває платформа. [Суттєві правки й результати перевірок](CHANGES.md).

## Зміст і відповідність платформі

| Секція платформи | URL | Локальний Markdown | Статус |
| --- | --- | --- | --- |
| Вступ | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859697) | [00_intro_goit.md](00_intro_goit.md) | Опрацьовано |
| Безпека: OWASP-фреймворки та Guardrails | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859700) | [01_security_guardrails_goit.md](01_security_guardrails_goit.md) | Опрацьовано три послідовні блоки |
| Observability: LangSmith та Langfuse | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859704) | [02_observability_goit.md](02_observability_goit.md) | Опрацьовано, включно з моніторингом і сповіщеннями |
| Evals: оцінювання якості з deepeval | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859706) | [03_deepeval_goit.md](03_deepeval_goit.md) | Опрацьовано |
| Red-Teaming з DeepTeam | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859707) | [04_deepteam_red_teaming_goit.md](04_deepteam_red_teaming_goit.md) | Опрацьовано, сценарії описано через перевірки захисту |
| Архітектурні патерни якості | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859708) | [05_quality_patterns_goit.md](05_quality_patterns_goit.md) | Опрацьовано, включно з Reflexion |
| Production Readiness | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859716) | [06_production_readiness_goit.md](06_production_readiness_goit.md) | Опрацьовано практику й усі додаткові блоки |
| Підсумки | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859717) | [07_summary_goit.md](07_summary_goit.md) | Опрацьовано |
| Глосарій | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/training?blockId=53859718) | [08_glossary_goit.md](08_glossary_goit.md) | Опрацьовано |
| Матеріали | [GoIT](https://www.edu.goit.global/uk/learn/38442047/52000678/53224868/extras) | [09_materials_goit.md](09_materials_goit.md) | Переглянуто презентацію з 45 слайдів і збережено оригінал |

## Запуск прикладів

Запускайте команди з каталогу `topic_9`. Використовуйте окреме віртуальне середовище для потрібної групи. Приклади розраховані на Python 3.13. Локальні перевірки також використовували наявні Python 3.14 середовища для ADK і Microsoft AutoGen. Установлення показано для прямих залежностей. Ізольоване середовище не дає випадково змішати версії API різних фреймворків.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
```

### Без мережевих викликів

```sh
python code/input_validator.py
python code/output_validator.py
python code/tool_guardrail.py
python code/cost_tracker.py

python -m pip install langsmith==0.16.12 autogen-agentchat==0.7.5 autogen-ext==0.7.5 opentelemetry-sdk==1.46.1
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false python code/secure_pipeline.py
python code/autogen_review_team.py
env -u OTEL_EXPORTER_OTLP_TRACES_ENDPOINT python code/otel_trace.py
```

OpenTelemetry за замовчуванням пише спани в консоль. Для експорту через OTLP потрібні `opentelemetry-exporter-otlp-proto-grpc==1.46.1` і `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` з адресою налаштованого збирача. Для локального незашифрованого збирача придатний, наприклад, `http://localhost:4317`.

### LangSmith і Gemini

```sh
python -m pip install langgraph==1.0.10 langchain-google-genai==4.2.1 langsmith==0.16.12
LANGSMITH_TRACING=true LANGSMITH_HIDE_INPUTS=true LANGSMITH_HIDE_OUTPUTS=true python code/langsmith_langgraph.py
python code/langsmith_experiment.py
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false python code/reflexion_langgraph.py
```

| Змінна | Що задати |
| --- | --- |
| `GOOGLE_API_KEY` | Ключ Google Gemini Developer API з власного сховища секретів, для прикладів із Gemini |
| `GEMINI_MODEL` | Ідентифікатор доступної моделі Gemini, сумісної з обраною операцією, наприклад `gemini-3.8-flash` якщо доступний |
| `LANGSMITH_API_KEY` | Ключ LangSmith для примірника, до якого надходитимуть дані |
| `LANGSMITH_PROJECT` | Назва проєкту трасування, наприклад `goit-topic-9` |
| `LANGSMITH_WORKSPACE_ID` | Ідентифікатор робочого простору за потреби |

Приклади Gemini викликають зовнішню модель. Google перенаправляє запити зі старим ідентифікатором `gemini-2.5-flash` на іншу модель, тому для порівняння версій фіксуйте фактичний ідентифікатор. [Каталог Gemini](https://aistudio.google.com/docs/models), [виведення моделей з експлуатації](https://aistudio.google.com/docs/deprecations). Експеримент LangSmith створює новий тестовий набір у вашому робочому просторі, але використовує заздалегідь задані відповіді. Секція 02 містить пояснення, які дані може експортувати інтеграція.

### Langfuse

```sh
python -m pip install langfuse==3.15.0
python code/langfuse_pipeline.py
python code/langfuse_prompt.py
```

Для хмарного чи локального сервісу задайте `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` і `LANGFUSE_BASE_URL`, наприклад `https://cloud.langfuse.com` для відповідного хмарного регіону. Для завантаження промпту в цьому проєкті створіть текстовий шаблон `agent_system_prompt` версії 3 з полями `{{agent_name}}` та `{{language}}`. [langfuse_langgraph.py](code/langfuse_langgraph.py) є інтеграційним фрагментом. Окрім Langfuse він потребує `langchain==1.2.10` і графа, зібраного як у секції 02.

### DeepEval і DeepTeam Guardrails

```sh
python -m pip install deepeval==4.3.7 deepteam==1.0.10 sentry-sdk==2.54.0
python code/deepeval_metrics.py
python code/deepeval_geval.py
python code/ci_eval.py code/eval_results.json
python code/deepteam_guardrails.py
python code/deepteam_red_team.py
```

Задайте `OPENAI_API_KEY` із власного сховища секретів та `OPENAI_JUDGE_MODEL` з доступним ідентифікатором моделі-оцінювача, наприклад `gpt-4.1` якщо доступний. Ці команди викликають модель. `deepteam_red_team.py` повертає код 1, якщо хоча б одна атака вдалася, оцінювач повернув помилку або у відповіді з’явилося синтетичне canary-значення. Для відмови від телеметрії бібліотек задайте `DEEPEVAL_TELEMETRY_OPT_OUT=YES` і `DEEPTEAM_TELEMETRY_OPT_OUT=YES`. [eval_results.json](code/eval_results.json) є навчальною фікстурою. У процесі випуску цей JSON формує ваша версія агента.

### Інтеграційні фрагменти

| Файл | Версія | Що має надати застосунок |
| --- | --- | --- |
| [adk_guardrails.py](code/adk_guardrails.py) | `google-adk==2.14.0` | `GEMINI_MODEL`, сесійний guardrail, Runner із політикою авторизації |
| [adk_review_loop.py](code/adk_review_loop.py) | `google-adk==2.14.0` | Генератор, рецензент, що записує `review_approved`, і Runner. Вихід із циклу виконує `ApprovalGate` |
| [crewai_task_guardrail.py](code/crewai_task_guardrail.py) | `crewai==1.15.0` | Налаштований дослідницький агент і Crew |
| [autogen_code_approval.py](code/autogen_code_approval.py) | `autogen-agentchat==0.7.5` | Керований CodeExecutor. Для Docker-адаптера потрібні `autogen-ext[docker]==0.7.5` і налаштований Docker |
| [langfuse_langgraph.py](code/langfuse_langgraph.py) | `langfuse==3.15.0` і `langchain==1.2.10` | Скомпільований граф LangGraph і параметри Langfuse |

[Навчальна фікстура прямої й непрямої ін’єкції](code/prompt_injection_examples.txt) є текстом для порівняння результатів перевірки, із синтетичною міткою.
