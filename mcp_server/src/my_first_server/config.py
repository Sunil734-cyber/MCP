from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional

import certifi
from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env")
load_dotenv()


@dataclass(frozen=True)
class DBConfig:
    """TiDB / MySQL connection settings loaded from environment variables."""

    host: str
    port: int
    user: str
    password: str
    database: str
    ssl_ca: Optional[str] = None
    ssl_verify_cert: bool = True

    def to_connect_kwargs(self, include_database: bool = True) -> dict:
        """Return keyword arguments suitable for mysql.connector.connect."""
        kwargs: dict = {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
        }
        if include_database:
            kwargs["database"] = self.database
        if self.ssl_ca:
            kwargs["ssl_ca"] = self.ssl_ca
            kwargs["ssl_verify_cert"] = self.ssl_verify_cert
        return kwargs


@dataclass(frozen=True)
class ServerConfig:
    """MCP server transport and network settings."""

    transport: str
    host: str
    port: int


def get_db_config() -> DBConfig:
    """Build DBConfig from environment variables."""
    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "4000" if "tidbcloud.com" in host else "3306"))
    ssl_ca_env = os.getenv("DB_SSL_CA", "").strip()
    # TiDB Cloud requires TLS; fall back to certifi CA bundle when no custom CA path is set.
    ssl_ca = ssl_ca_env or (certifi.where() if ("tidbcloud.com" in host or port == 4000) else None)
    ssl_verify = os.getenv("DB_SSL_VERIFY_CERT", "true").strip().lower() in {"1", "true", "yes"}

    return DBConfig(
        host=host,
        port=port,
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "Leave"),
        ssl_ca=ssl_ca,
        ssl_verify_cert=ssl_verify,
    )


def _parse_port(value: str | None, default: int = 8000) -> int:
    """Parse a positive port string, falling back to default if invalid."""
    if value and value.strip().isdigit():
        return int(value.strip())
    return default


def get_server_config() -> ServerConfig:
    """Build ServerConfig from environment variables (defaults to local stdio)."""
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
    host = os.getenv("MCP_HOST", "0.0.0.0")
    port = _parse_port(os.getenv("MCP_PORT") or os.getenv("PORT"), 8000)
    return ServerConfig(transport=transport, host=host, port=port)
