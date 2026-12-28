import smtplib
from email.message import EmailMessage

from .i18n import translate


class MailError(Exception):
    pass


def send_code(settings, email: str, code: str, lang: str) -> None:
    if not settings.email_enabled:
        raise MailError("smtp is not configured")
    msg = EmailMessage()
    msg["From"] = settings.smtp_from or settings.smtp_user
    msg["To"] = email
    msg["Subject"] = translate(lang, "email.subject")
    msg.set_content(translate(lang, "email.body").format(code=code))
    try:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        raise MailError(str(exc)) from exc
