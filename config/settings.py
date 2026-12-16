
"""Central application settings."""

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        return

    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def _get_value(name: str, default: str = "") -> str:
    # Streamlit Secrets takes priority over environment variables.
    try:
        import streamlit as st

        value = st.secrets.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    except Exception:
        pass

    return os.getenv(name, default).strip()


def _get_bool(name: str, default: bool) -> bool:
    value = _get_value(name)

    if not value:
        return default

    normalized = value.lower()

    if normalized in {"1", "true", "yes", "on"}:
        return True

    if normalized in {"0", "false", "no", "off"}:
        return False

    raise ValueError(f"{name} must be a boolean value")


@dataclass(frozen=True)
class Settings:
    app_name: str
    environment: str
    timezone: str
    log_level: str
    database_url: str
    telegram_bot_token: str
    telegram_chat_id: str
    debug: bool


def load_settings() -> Settings:
    environment = _get_value("APP_ENV", "development").lower()
    log_level = _get_value("LOG_LEVEL", "INFO").upper()

    allowed_environments = {
        "development",
        "testing",
        "production",
    }

    allowed_log_levels = {
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    }

    if environment not in allowed_environments:
        raise ValueError("APP_ENV is not supported")

    if log_level not in allowed_log_levels:
        raise ValueError("LOG_LEVEL is not supported")

    return Settings(
        app_name=_get_value(
            "APP_NAME", "Crypto Market Intelligence"
        ),
        environment=environment,
        timezone=_get_value(
            "APP_TIMEZONE", "Asia/Dhaka"
        ),
        log_level=log_level,
        database_url=_get_value("DATABASE_URL"),
        telegram_bot_token=_get_value("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=_get_value("TELEGRAM_CHAT_ID"),
        debug=_get_bool("DEBUG", False),
    )


settings = load_settings()
