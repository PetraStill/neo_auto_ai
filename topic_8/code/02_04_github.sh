# Задайте GITHUB_PERSONAL_ACCESS_TOKEN у середовищі зі сховища секретів.
# ── Запуск GitHub MCP Server ─────────────────────────────────────
# Через Docker (офіційний образ від GitHub):
docker run -i --rm -e GITHUB_PERSONAL_ACCESS_TOKEN -e GITHUB_READ_ONLY=1 ghcr.io/github/github-mcp-server
