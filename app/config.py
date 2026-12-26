import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

APP_VERSION = "0.1.0"
STATIC_VERSION = "11"

TZ_CHOICES = (
    "UTC",
    "Europe/Kaliningrad",
    "Europe/Moscow",
    "Europe/Samara",
    "Asia/Yekaterinburg",
    "Asia/Novosibirsk",
    "Asia/Krasnoyarsk",
    "Asia/Irkutsk",
    "Asia/Yakutsk",
    "Asia/Vladivostok",
)


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    timezone: str
    data_dir: Path
    db_path: Path
    secret_key: str
    default_lang: str
    cookie_secure: bool
    scheduler_enabled: bool

    @classmethod
    def load(cls) -> "Settings":
        data_dir = Path(os.getenv("APP_DATA_DIR", "data"))
        return cls(
            host=os.getenv("APP_HOST", "127.0.0.1"),
            port=_int_env("APP_PORT", 8000),
            timezone=os.getenv("APP_TIMEZONE", "Europe/Moscow"),
            data_dir=data_dir,
            db_path=data_dir / os.getenv("APP_DB_NAME", "app.db"),
            secret_key=os.getenv("APP_SECRET_KEY", "dev-insecure-secret"),
            default_lang=os.getenv("APP_LANG_DEFAULT", "ru"),
            cookie_secure=os.getenv("APP_COOKIE_SECURE", "0") in ("1", "true", "yes"),
            scheduler_enabled=os.getenv("APP_SCHEDULER", "1") in ("1", "true", "yes"),
        )
