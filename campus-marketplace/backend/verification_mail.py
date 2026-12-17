"""Deliver school email verification links by SMTP or through the local console."""

import os
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode, urlsplit

LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1")


def app_link(**fragment) -> str:
    origin = os.getenv("PUBLIC_APP_URL", "").rstrip("/")
    url = urlsplit(origin)
    if not url.hostname or url.path or url.query or url.fragment or url.username:
        raise OSError("Set PUBLIC_APP_URL to the app origin")
    if url.scheme != "https" and not (
        url.scheme == "http" and url.hostname in LOOPBACK_HOSTS
    ):
        raise OSError("PUBLIC_APP_URL must use HTTPS outside local testing")
    return f"{origin}/#{urlencode(fragment)}"


def send_verification(address: str, token: str) -> None:
    link = app_link(verify_email=token)
    if os.getenv("LOCAL_EMAIL_VERIFICATION") == "1":
        if (
            urlsplit(link).hostname not in LOOPBACK_HOSTS
            or os.getenv("COOKIE_SECURE") == "1"
        ):
            raise OSError(
                "Local email verification requires a localhost development setup"
            )
        print(f"Local school email verification link: {link}", flush=True)
        return
    send_mail(
        address,
        "Verify your m4rk3t school email",
        f"Open this link while signed in to your m4rk3t account:\n{link}\n\n"
        "This link expires in 30 minutes. If you did not create an account, ignore this email.",
    )


def send_password_reset(address: str, token: str) -> None:
    link = app_link(reset_password=token)
    send_mail(
        address,
        "Reset your m4rk3t password",
        f"Open this link to choose a new password:\n{link}\n\n"
        "This link expires in 30 minutes. Ignore it if you did not request a reset.",
    )


def send_mail(address: str, subject: str, body: str) -> None:
    host = os.getenv("SMTP_HOST")
    sender = os.getenv("SMTP_FROM")
    if not host or not sender:
        raise OSError("Email delivery requires SMTP_HOST and SMTP_FROM")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = address
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=5) as relay:
        relay.starttls(context=ssl.create_default_context())
        if username := os.getenv("SMTP_USERNAME"):
            relay.login(username, os.environ["SMTP_PASSWORD"])
        relay.send_message(message)
