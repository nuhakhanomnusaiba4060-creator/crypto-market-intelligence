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

def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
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
    environment = os.getenv("APP_ENV", "development").strip().lower()
    log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()

    allowed_environments = {"development", "testing", "production"}
    allowed_log_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}

    if environment not in allowed_environments:
        raise ValueError("APP_ENV is not supported")

    if log_level not in allowed_log_levels:
        raise ValueError("LOG_LEVEL is not supported")

    return Settings(
        app_name=os.getenv(
            "APP_NAME", "Crypto Market Intelligence"
        ).strip(),
        environment=environment,
        timezone=os.getenv("APP_TIMEZONE", "Asia/Dhaka").strip(),
        log_level=log_level,
        database_url=os.getenv("DATABASE_URL", "").strip(),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        debug=_get_bool("DEBUG", False),
    )

settings = load_settings()
