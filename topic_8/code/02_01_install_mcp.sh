# Базове встановлення MCP Python SDK (гілка 1.x — див. примітку вище)
python -m pip install "mcp==1.26.0" tzdata


# Зручний варіант для локальної розробки та CLI-утиліт
python -m pip install "mcp[cli]==1.26.0"


# Перевірка, що FastMCP доступний
python -c "from mcp.server.fastmcp import FastMCP; print('MCP SDK OK')"


# Приклади окремих готових серверів
npm install -g @modelcontextprotocol/server-filesystem@2.3.0   # потрібен Node.js
pip install mcp-server-fetch
