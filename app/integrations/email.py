import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core import config


class EmailProviderError(Exception):
    """Base email provider error."""


class EmailTransientError(EmailProviderError):
    """Retryable email delivery error."""


class EmailPermanentError(EmailProviderError):
    """Non-retryable email delivery error."""


class EmailProvider(Protocol):
    def send_email(self, *, to_email: str, subject: str, body: str) -> None: ...


class SMTPEmailProvider:
    def __init__(self, settings: config.SMTPSettings) -> None:
        self._settings = settings

    def send_email(self, *, to_email: str, subject: str, body: str) -> None:
        if not self._settings.host or not self._settings.from_email:
            raise EmailPermanentError("SMTP provider is not configured")

        message = EmailMessage()
        message["From"] = self._settings.from_email
        message["To"] = to_email
        message["Subject"] = subject
        message.set_content(body)

        try:
            with smtplib.SMTP(
                self._settings.host,
                self._settings.port,
                timeout=self._settings.timeout_seconds,
            ) as smtp:
                if self._settings.use_tls:
                    smtp.starttls()
                if self._settings.username and self._settings.password:
                    smtp.login(self._settings.username, self._settings.password)
                smtp.send_message(message)
        except smtplib.SMTPRecipientsRefused as exc:
            raise EmailPermanentError("Email recipient was rejected") from exc
        except smtplib.SMTPAuthenticationError as exc:
            raise EmailPermanentError("SMTP authentication failed") from exc
        except smtplib.SMTPResponseException as exc:
            if exc.smtp_code >= 500:
                raise EmailPermanentError("SMTP server rejected the message") from exc
            raise EmailTransientError("SMTP server returned a temporary error") from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise EmailTransientError("SMTP delivery failed temporarily") from exc


def get_email_provider() -> EmailProvider:
    return SMTPEmailProvider(config.get_smtp_settings())
