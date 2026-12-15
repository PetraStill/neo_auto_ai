# Тема 7. Фреймворки мультиагентних систем

Повна виправлена версія десяти секцій GoIT про CrewAI, Microsoft AutoGen AgentChat, Google ADK і їх порівняння з LangGraph. Додано дві сторінки для презентації та запису заняття.
## Зміст і відповідність платформі

| Секція платформи | URL | Локальний Markdown-файл | Статус опрацювання |
| --- | --- | --- | --- |
| Вступ | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850646) | [00_intro_goit.md](00_intro_goit.md) | Опрацьовано |
| CrewAI: role-based мультиагентні системи | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850647) | [01_crewai_goit.md](01_crewai_goit.md) | Опрацьовано |
| Microsoft AutoGen/AG2: group chat та code execution | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850652) | [02_autogen_ag2_goit.md](02_autogen_ag2_goit.md) | Опрацьовано |
| Google Agent Development Kit (ADK) | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850653) | [03_google_adk_goit.md](03_google_adk_goit.md) | Опрацьовано |
| Порівняння фреймворків | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850654) | [04_framework_comparison_goit.md](04_framework_comparison_goit.md) | Опрацьовано |
| Одна задача — чотири фреймворки | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850655) | [05_one_task_four_frameworks_goit.md](05_one_task_four_frameworks_goit.md) | Опрацьовано |
| Swarm-патерн: спеціалісти та правила передачі | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850656) | [06_swarm_goit.md](06_swarm_goit.md) | Опрацьовано |
| OWASP ASI10 — Rogue Agents | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850657) | [07_owasp_asi10_goit.md](07_owasp_asi10_goit.md) | Опрацьовано |
| Підсумки | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850658) | [08_summary_goit.md](08_summary_goit.md) | Опрацьовано |
| Глосарій | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/training?blockId=53850659) | [09_glossary_goit.md](09_glossary_goit.md) | Опрацьовано |
| Матеріали | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/extras) | [10_materials_goit.md](10_materials_goit.md) | Опрацьовано, збережено презентацію |
| Уроки | [Платформа](https://www.edu.goit.global/uk/learn/38442047/52000678/53224866/lessons) | [11_lessons_goit.md](11_lessons_goit.md) | Переглянуто обидва пункти, опрацьовано субтитри YouTube |

## Запуск прикладів

Запускайте команди з каталогу `topic_7`. Створіть окреме віртуальне середовище для кожної групи. Локальну перевірку виконано на Python 3.13. Після встановлення пакетів задайте потрібний ключ у середовищі зі свого менеджера секретів. У прикладах немає ключів. Команди запуску самодостатніх сценаріїв можуть звертатися до модельного API й тарифікуватися провайдером.

| Група | Прямі залежності | Змінні середовища |
| --- | --- | --- |
| CrewAI | `crewai==1.15.0`; для завдань із `human_input=True` потрібен `crewai>=1.15.2` або обхід з [01_06_human_input.py](code/01_06_human_input.py) | `OPENAI_API_KEY`; для локального запуску без телеметрії можна задати `CREWAI_DISABLE_TELEMETRY=true` |
| AutoGen | `autogen-agentchat==0.7.5`, `autogen-ext[openai,docker]==0.7.5` | `OPENAI_API_KEY`. Для прикладу виконання коду потрібний запущений Docker і образ `python:3.12-slim`. |
| Google ADK | `google-adk==2.14.0` | `GOOGLE_API_KEY`, `GOOGLE_GENAI_USE_VERTEXAI=FALSE` для Gemini Developer API. Фрагмент LiteLLM також потребує `litellm==1.113.3`, `OPENAI_API_KEY` та `ANTHROPIC_API_KEY`. |
| LangGraph | `langgraph==1.0.5`, `langchain-openai==1.1.6` | `OPENAI_API_KEY` |

Приклад підготовки середовища для CrewAI. Для інших груп змініть назву середовища та підставте залежності з таблиці.

```bash
python3.13 -m venv .venv-crewai
source .venv-crewai/bin/activate
python -m pip install "crewai==1.15.0"
```

Команди нижче виконуються в середовищі відповідної групи.

| Самодостатній приклад | Група | Команда |
| --- | --- | --- |
| [02_04_selector_team.py](code/02_04_selector_team.py) | AutoGen, OpenAI | `python code/02_04_selector_team.py` |
| [02_05_code_executor.py](code/02_05_code_executor.py) | AutoGen, OpenAI і Docker | `python code/02_05_code_executor.py` |
| [03_02_agent_runner.py](code/03_02_agent_runner.py) | ADK і Gemini | `python code/03_02_agent_runner.py` |
| [03_08_workflow.py](code/03_08_workflow.py) | ADK і Gemini | `python code/03_08_workflow.py` |
| [05_01_crewai_pipeline.py](code/05_01_crewai_pipeline.py) | CrewAI і OpenAI | `python code/05_01_crewai_pipeline.py` |
| [05_02_autogen_pipeline.py](code/05_02_autogen_pipeline.py) | AutoGen і OpenAI | `python code/05_02_autogen_pipeline.py` |
| [05_03_adk_pipeline.py](code/05_03_adk_pipeline.py) | ADK і Gemini | `python code/05_03_adk_pipeline.py` |
| [05_04_langgraph_pipeline.py](code/05_04_langgraph_pipeline.py) | LangGraph і OpenAI | `python code/05_04_langgraph_pipeline.py` |
| [06_01_autogen_swarm.py](code/06_01_autogen_swarm.py) | AutoGen і OpenAI | `python code/06_01_autogen_swarm.py` |
| [06_02_adk_handoff.py](code/06_02_adk_handoff.py) | ADK і Gemini | `python code/06_02_adk_handoff.py` |


Конфігураційні фрагменти позначено в секціях. Їх можна додати до власної програми з указаним оточенням і входами. Bash-файли в `code/` містять команди встановлення або запуску локального вебінтерфейсу. Для `adk web` потрібен каталог з пакетом агента, у якому визначено `root_agent`.

Окремі ілюстрації містяться в `images/`. [Оригінальна презентація](attachments/AAD_Topic_7.pptx) також містить слайди з фігурами й таблицями, яких немає серед окремих растрових файлів.
