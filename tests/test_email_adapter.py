"""Unit tests for Email Evidence Adapter (WF-07 Stages 1–3)."""

from pathlib import Path
import tempfile
import pytest

from ipos.evidence.email_adapter import EmailEvidenceAdapter, extract_trade_signals, parse_float_german
from ipos.evidence.register import ActionWatchRegister
from ipos.evidence.schemas import WatchItem


SAMPLE_ANALYST_SIGNAL_MD = """---
event_id: "webde_test12345"
source: "web_de_email"
source_message_id: "<test@hubspot.net>"
sender: "Chartzeit | onvista <newsletter@onvista.de>"
subject: "Chartzeit Eilmeldung: Neue Position"
received_at: "2026-11-06T10:00:00+01:00"
classification_hint: "EMAIL_ANALYST_SIGNAL"
raw_eml: "data/inbox/research/raw/test.eml"
attachment_refs: []
urls: []
---

# Chartzeit Eilmeldung: Neue Position

- **Datum:** 2026-11-06T10:00:00+01:00
- **Absender:** Chartzeit | onvista <newsletter@onvista.de>
- **Klassifizierung:** `EMAIL_ANALYST_SIGNAL`

---

# ++ Eilmeldung ++

Liebe Chartzeit-Community,

Es liegt eine neue Eilmeldung vor:

Der Euro startet mit Rückenwind in die neue Handelswoche und die Argumente für die Long-Seite werden stärker. Der Markt setzt zunehmend auf eine deutlich dovishere Fed.

Aktion
**Neue Position**

Kauf-Order Info
**Market-Order**

Order-Preis
**4,55 EUR**

Basiswert
**EUR/USD**

WKN (Aktie)
**965275**

WKN (Schein)
**FC015B**

Stopp Loss
**3,30 EUR**

Gewinn Ziel
**6,60 EUR**

Musterdepot
**Chartzeit - Trading-Ideen**
"""


def test_parse_float_german():
    assert parse_float_german("4,55 EUR") == 4.55
    assert parse_float_german("42,20") == 42.20
    assert parse_float_german("ohne") is None
    assert parse_float_german(None) is None


def test_extract_trade_signals():
    data = extract_trade_signals(SAMPLE_ANALYST_SIGNAL_MD)
    assert data["action"] == "Neue Position"
    assert data["instrument"] == "EUR/USD"
    assert data["wkn_schein"] == "FC015B"
    assert data["order_price"] == 4.55
    assert data["stop_loss"] == 3.30
    assert data["target_price"] == 6.60
    assert data["depot"] == "Chartzeit - Trading-Ideen"
    assert "dovishere Fed" in data["thesis"]


def test_email_adapter_process_and_idempotency(tmp_path: Path):
    inbox_dir = tmp_path / "inbox"
    inbox_dir.mkdir()
    receipts_dir = inbox_dir / ".ingested"
    receipts_dir.mkdir()

    reg_path = tmp_path / "action_watch_register.json"
    reg = ActionWatchRegister(path=reg_path)

    sample_file = inbox_dir / "20261106_test_signal.md"
    sample_file.write_text(SAMPLE_ANALYST_SIGNAL_MD, encoding="utf-8")

    adapter = EmailEvidenceAdapter(inbox_dir=inbox_dir, receipts_dir=receipts_dir)
    
    # 1. First run registers item
    item = adapter.process_email(sample_file, register=reg)
    assert item is not None
    assert item.item_class == "ACTION"
    assert "EUR/USD" in item.instrument_or_topic
    assert "FC015B" in item.instrument_or_topic
    assert item.invalidation_metric == "STOP_LOSS"
    assert item.target_threshold == 3.30
    assert item.status == "OPEN"

    # Verify saved to register
    assert len(reg.doc.items) == 1

    # 2. Idempotent second run skips
    item_second = adapter.process_email(sample_file, register=reg)
    assert item_second is None
    assert len(reg.doc.items) == 1
