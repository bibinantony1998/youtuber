"""Logging setup and run notification helpers."""

from __future__ import annotations

import logging
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import requests

from core.config import get_secret, resolve_path


def setup_logger(name: str, log_file: str | Path | None = None) -> logging.Logger:
    """Configure console + optional file logger with clean formatting."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    if log_file:
        path = resolve_path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


def send_notification(cfg: dict[str, Any], message: str) -> None:
    """Send short run notification via configured channel (log, telegram, or email)."""
    notif = cfg.get("notifications", {})
    if not notif.get("enabled", True):
        return

    log_path = resolve_path(notif.get("log_file", "logs/notifications.log"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"[{stamp}] {message}\n")

    method = notif.get("method", "log")
    if method == "telegram":
        token = get_secret("TELEGRAM_BOT_TOKEN")
        chat_id = get_secret("TELEGRAM_CHAT_ID")
        if token and chat_id:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": message},
                    timeout=10,
                )
            except Exception:
                pass
    elif method == "email":
        host = os.environ.get("SMTP_HOST", "")
        port = int(os.environ.get("SMTP_PORT", "587"))
        user = os.environ.get("SMTP_USER", "")
        password = os.environ.get("SMTP_PASSWORD", "")
        to_addr = os.environ.get("NOTIFY_EMAIL_TO", "")
        if host and user and password and to_addr:
            try:
                msg = EmailMessage()
                msg["Subject"] = "YouTube Shorts Pipeline Notification"
                msg["From"] = user
                msg["To"] = to_addr
                msg.set_content(message)
                with smtplib.SMTP(host, port, timeout=15) as server:
                    server.starttls()
                    server.login(user, password)
                    server.send_message(msg)
            except Exception:
                pass
