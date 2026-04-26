"""Pluggable email sending — SMTP, SendGrid, Mailgun."""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Iterable

import requests

logger = logging.getLogger(__name__)


class EmailError(RuntimeError):
    """Raised when email delivery fails."""


def _resolve_password(provider_cfg: dict, env_var: str) -> str:
    """Prefer environment variable, fall back to config file."""
    return os.environ.get(env_var) or provider_cfg.get("password", "") or ""


def _resolve_api_key(provider_cfg: dict, env_var: str) -> str:
    return os.environ.get(env_var) or provider_cfg.get("api_key", "") or ""


def _build_message(
    sender: str,
    sender_name: str,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = f"{sender_name} <{sender}>" if sender_name else sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    return msg


def _send_smtp(
    cfg: dict,
    recipients: Iterable[str],
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    """Send via a generic SMTP server (also used for Gmail / Office365)."""
    host = cfg["host"]
    port = int(cfg.get("port", 587))
    use_tls = bool(cfg.get("use_tls", True))
    username = cfg["username"]
    password = _resolve_password(cfg, "SECURITY_AGENT_SMTP_PASSWORD")
    sender = cfg.get("from_address", username)
    sender_name = cfg.get("from_name", "")

    if not password:
        raise EmailError(
            "SMTP password not set. Provide it in config or via "
            "SECURITY_AGENT_SMTP_PASSWORD env var."
        )

    context = ssl.create_default_context()
    # Use SMTP_SSL for port 465, STARTTLS for everything else with use_tls.
    if port == 465:
        smtp_cls = lambda: smtplib.SMTP_SSL(host, port, context=context, timeout=30)
    else:
        smtp_cls = lambda: smtplib.SMTP(host, port, timeout=30)

    with smtp_cls() as server:
        server.ehlo()
        if port != 465 and use_tls:
            server.starttls(context=context)
            server.ehlo()
        server.login(username, password)

        # Send one message per recipient so addresses aren't exposed to each other.
        for recipient in recipients:
            msg = _build_message(
                sender, sender_name, recipient, subject, text_body, html_body
            )
            server.send_message(msg)
            logger.info("Sent digest to %s via SMTP", recipient)


def _smtp_preset(provider: str, cfg: dict) -> dict:
    """Apply known host/port for Gmail and Office365."""
    presets = {
        "gmail": {"host": "smtp.gmail.com", "port": 587, "use_tls": True},
        "office365": {"host": "smtp.office365.com", "port": 587, "use_tls": True},
    }
    return {**presets[provider], **cfg}


def _send_sendgrid(
    cfg: dict,
    recipients: Iterable[str],
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    api_key = _resolve_api_key(cfg, "SECURITY_AGENT_SENDGRID_API_KEY")
    if not api_key:
        raise EmailError(
            "SendGrid API key not set. Provide it in config or via "
            "SECURITY_AGENT_SENDGRID_API_KEY env var."
        )
    sender = cfg["from_address"]
    sender_name = cfg.get("from_name", "")

    for recipient in recipients:
        payload = {
            "personalizations": [{"to": [{"email": recipient}]}],
            "from": {"email": sender, "name": sender_name} if sender_name
                    else {"email": sender},
            "subject": subject,
            "content": [
                {"type": "text/plain", "value": text_body},
                {"type": "text/html", "value": html_body},
            ],
        }
        resp = requests.post(
            "https://api.sendgrid.com/v3/mail/send",
            json=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=30,
        )
        if resp.status_code >= 300:
            raise EmailError(
                f"SendGrid error for {recipient}: {resp.status_code} {resp.text}"
            )
        logger.info("Sent digest to %s via SendGrid", recipient)


def _send_mailgun(
    cfg: dict,
    recipients: Iterable[str],
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    api_key = _resolve_api_key(cfg, "SECURITY_AGENT_MAILGUN_API_KEY")
    if not api_key:
        raise EmailError(
            "Mailgun API key not set. Provide it in config or via "
            "SECURITY_AGENT_MAILGUN_API_KEY env var."
        )
    domain = cfg["domain"]
    region = cfg.get("region", "us").lower()
    base = "https://api.eu.mailgun.net" if region == "eu" else "https://api.mailgun.net"
    sender = cfg["from_address"]
    sender_name = cfg.get("from_name", "")
    from_field = f"{sender_name} <{sender}>" if sender_name else sender

    for recipient in recipients:
        resp = requests.post(
            f"{base}/v3/{domain}/messages",
            auth=("api", api_key),
            data={
                "from": from_field,
                "to": recipient,
                "subject": subject,
                "text": text_body,
                "html": html_body,
            },
            timeout=30,
        )
        if resp.status_code >= 300:
            raise EmailError(
                f"Mailgun error for {recipient}: {resp.status_code} {resp.text}"
            )
        logger.info("Sent digest to %s via Mailgun", recipient)


def send_digest(
    email_cfg: dict,
    recipients: list[str],
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    """Dispatch to the configured provider."""
    if not recipients:
        logger.info("No recipients configured — skipping email send.")
        return

    provider = email_cfg.get("provider", "smtp_generic")
    if provider not in email_cfg:
        raise EmailError(f"Provider '{provider}' has no configuration block.")
    cfg = email_cfg[provider]

    if provider == "smtp_generic":
        _send_smtp(cfg, recipients, subject, text_body, html_body)
    elif provider in ("gmail", "office365"):
        _send_smtp(_smtp_preset(provider, cfg), recipients, subject, text_body, html_body)
    elif provider == "sendgrid":
        _send_sendgrid(cfg, recipients, subject, text_body, html_body)
    elif provider == "mailgun":
        _send_mailgun(cfg, recipients, subject, text_body, html_body)
    else:
        raise EmailError(f"Unknown email provider: {provider}")
