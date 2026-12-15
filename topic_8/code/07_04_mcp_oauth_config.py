from pydantic import AnyHttpUrl
from mcp.server.auth.provider import TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP

def build_server(verifier: TokenVerifier) -> FastMCP:
    """Створити MCP resource server з перевіркою токенів від довіреного issuer."""
    return FastMCP(
        name="protected_mcp",
        token_verifier=verifier,
        auth=AuthSettings(
            issuer_url=AnyHttpUrl("https://auth.example.com/"),
            resource_server_url=AnyHttpUrl("https://mcp.example.com/mcp"),
            required_scopes=["reports:read"],
        ),
    )
