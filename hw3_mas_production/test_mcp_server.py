"""Сумісний entrypoint для pytest: делегує до tests/test_mcp_server.py."""

from .tests.test_mcp_server import *  # noqa: F401,F403

