"""Thin Telegram Bot API sender of the alert image (R1 F13).

Same call as `ipos.export.telegram.send_telegram_message` (sendMessage, Markdown, link preview off, optional thread id),
without that module's import chain (`ipos.export.snapshot` -> duckdb, pydantic, jsonschema). The weekly digest keeps
using the original module; this one serves DIGEST of ipos-watch only. Information only: it sends text, never an order.
"""

from __future__ import annotations

import os
from typing import Any

import requests

DEFAULT_TELEGRAM_API_URL = "https://api.telegram.org"


class TelegramError(Exception):
    """Base exception for Telegram send errors."""


class TelegramConfigError(TelegramError):
    """Bot token or chat id missing."""


class TelegramDispatchError(TelegramError):
    """Telegram rejected the message or could not be reached."""


def send_telegram_message(text: str, bot_token: str | None = None, chat_id: str | None = None,
                          thread_id: str | int | None = None, api_url: str = DEFAULT_TELEGRAM_API_URL,
                          timeout: float = 10.0) -> dict[str, Any]:
    """Dispatch one text message to the Telegram Bot API; returns the decoded `ok` response."""
    token = bot_token or os.environ.get("TELEGRAM_BOT_TOKEN")
    cid = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    tid = thread_id or os.environ.get("TELEGRAM_THREAD_ID")
    if not token:
        raise TelegramConfigError("TELEGRAM_BOT_TOKEN is required to send Telegram digest.")
    if not cid:
        raise TelegramConfigError("TELEGRAM_CHAT_ID is required to send Telegram digest.")
    url = f"{api_url.rstrip('/')}/bot{token}/sendMessage"
    payload: dict[str, Any] = {"chat_id": cid, "text": text, "parse_mode": "Markdown", "disable_web_page_preview": True}
    if tid:
        try:
            payload["message_thread_id"] = int(tid)
        except ValueError:
            payload["message_thread_id"] = str(tid)
    try:
        res = requests.post(url, json=payload, timeout=timeout)
    except requests.exceptions.RequestException as exc:
        raise TelegramDispatchError(f"Network error sending message to Telegram: {exc}") from exc
    if not res.ok:
        raise TelegramDispatchError(f"Telegram API error HTTP {res.status_code}: {res.text[:300]}")
    try:
        data = res.json()
    except ValueError as exc:
        raise TelegramDispatchError(f"Invalid JSON returned by Telegram API: {exc}") from exc
    if not data.get("ok"):
        raise TelegramDispatchError(f"Telegram API returned ok=false: {data}")
    return data
