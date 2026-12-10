"""Send one plain-text message over SMTP with STARTTLS."""

import smtplib
import ssl
from email.message import EmailMessage

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class MailSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VARTTI_")

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str
    smtp_password: SecretStr
    mail_to: str


def send(settings: MailSettings, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_user
    message["To"] = settings.mail_to
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        smtp.send_message(message)
