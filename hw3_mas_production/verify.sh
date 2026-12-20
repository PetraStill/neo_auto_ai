set -eu
cd "$(dirname "$0")"
export PYTHONPATH="$(dirname "$PWD")" LANGSMITH_TRACING=false
export TRAVEL_BOOKINGS_FILE="$(mktemp -d)/test.json"
python -m pytest tests -q > runs/tests.txt
python -m hw3_mas_production.guardrails >runs/guard.txt
for mode in approve reject edit unknown_action; do python -m hw3_mas_production.hitl --scenario "$mode"; done
graph(){ python -m hw3_mas_production.mas_langgraph --no-llm "$@"; }
graph --demo
graph --mcp-demo
graph --persistence start
graph --persistence resume --thread-id "$(python -c 'import json;print(json.load(open("runs/persistence_start.json"))["thread_id"])')"
cp trajectory.json runs/resumed.json
python -m hw3_mas_production.evals
python -m hw3_mas_production.red_team
