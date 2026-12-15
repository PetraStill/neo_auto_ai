import hashlib
import hmac
from pathlib import Path
from urllib.parse import urlsplit

def verify_mcp_artifact(path: Path, expected_sha256: str) -> bool:
    """Звірити локальний пакет з хешем, отриманим із довіреного маніфесту."""
    with path.open("rb") as artifact:
        actual = hashlib.file_digest(artifact, "sha256").hexdigest()
    return hmac.compare_digest(actual, expected_sha256.lower())

def validate_agent_card(card: dict, trusted_origin: str) -> None:
    """Звірити опубліковані інтерфейси картки A2A 1.0 з дозволеним джерелом."""
    origin = urlsplit(trusted_origin)
    interfaces = card.get("supportedInterfaces")
    skills = card.get("skills")
    if not isinstance(card.get("name"), str) or not isinstance(card.get("description"), str):
        raise ValueError("Відсутні обов’язкові метадані картки")
    if not isinstance(skills, list) or not isinstance(interfaces, list) or not interfaces:
        raise ValueError("Відсутні навички або інтерфейси картки")
    if origin.scheme != "https" or not origin.hostname or origin.username is not None:
        raise ValueError("Джерело має бути дозволеним HTTPS origin")
    for interface in interfaces:
        endpoint = urlsplit(interface["url"])
        if (
            endpoint.scheme != origin.scheme
            or endpoint.hostname != origin.hostname
            or (endpoint.port or 443) != (origin.port or 443)
            or endpoint.username is not None
            or endpoint.password is not None
        ):
            raise ValueError("Адреса інтерфейсу поза дозволеним джерелом")
