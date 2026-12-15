python -m pip install "crewai==1.15.0"
# Додаткові провайдери та інтеграції за потреби
python -m pip install "crewai[anthropic,google-genai,litellm,a2a]==1.15.0"
python -c 'from importlib.metadata import version; print(version("crewai"))'
