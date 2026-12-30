import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

TRUTHY_VALUES = {"1", "true", "yes", "on"}


def is_email_enabled() -> bool:
    return os.getenv("EMAIL_ENABLED", "false").strip().lower() in TRUTHY_VALUES


def get_celery_broker_url() -> str:
    return os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")


def get_celery_result_backend() -> Optional[str]:
    return os.getenv("CELERY_RESULT_BACKEND")


@dataclass(frozen=True)
class SMTPSettings:
    host: str
    port: int
    username: Optional[str]
    password: Optional[str]
    from_email: str
    use_tls: bool
    timeout_seconds: int


def get_smtp_settings() -> SMTPSettings:
    port = int(os.getenv("SMTP_PORT", "587"))
    return SMTPSettings(
        host=os.getenv("SMTP_HOST", ""),
        port=port,
        username=os.getenv("SMTP_USER") or None,
        password=os.getenv("SMTP_PASSWORD") or None,
        from_email=os.getenv("SMTP_FROM_EMAIL", ""),
        use_tls=os.getenv("SMTP_USE_TLS", "true").strip().lower() in TRUTHY_VALUES,
        timeout_seconds=int(os.getenv("SMTP_TIMEOUT_SECONDS", "10")),
    )
