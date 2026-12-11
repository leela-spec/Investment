"""Email Research & Analyst Signal Evidence Adapter (WF-07 Stages 1–3).

Ingests research and analyst trade signals from data/inbox/research/*.md into
the single-writer ActionWatchRegister (data/action_watch_register.json).

Governing Axioms:
1. Deterministic Extraction: Extracts WKN, underlying asset, action, limit/order price,
   stop loss, and target levels using robust structured patterns.
2. Injection Defense: Uses sanitize_malicious_instruction to defang and quarantine
   any adversarial triggers before register upsert.
3. Strict Lifecycle: New analyst signals enter as OPEN candidate items; stops become
   invalidation metrics.
4. Idempotency: Content-addressed receipt tracking ensures zero duplicate registrations.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import yaml

from ipos.evidence.claims import sanitize_malicious_instruction
from ipos.evidence.register import ActionWatchRegister
from ipos.evidence.schemas import WatchItem

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RESEARCH_INBOX = REPO_ROOT / "data" / "inbox" / "research"
RECEIPTS_DIR = DEFAULT_RESEARCH_INBOX / ".ingested"

logger = logging.getLogger("ipos.email_adapter")


def parse_float_german(val_str: Optional[str]) -> Optional[float]:
    """Parse German currency/number strings like '42,20 EUR' or '3,30' into float."""
    if not val_str:
        return None
    cleaned = val_str.strip().replace("EUR", "").replace("USD", "").replace("€", "").replace("$", "").strip()
    cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_trade_signals(markdown_body: str) -> Dict[str, Any]:
    """Extract structured trade parameters from email markdown body."""
    body_clean = markdown_body.replace("\r\n", "\n")
    fields: Dict[str, Any] = {}

    # 1. Action (e.g. Neue Position, Nachkauf, Verkauf)
    action_match = re.search(r"Aktion\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["action"] = action_match.group(1).strip() if action_match else "TRADE_SIGNAL"

    # 2. Basiswert / Instrument
    basis_match = re.search(r"Basiswert\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["instrument"] = basis_match.group(1).strip() if basis_match else None

    # 3. WKNs
    wkn_aktie = re.search(r"WKN\s*\([^\)]*Aktie[^\)]*\)\s*\n\s*\*\*\[?([A-Z0-9]+)\]?", body_clean, re.I)
    wkn_schein = re.search(r"WKN\s*\([^\)]*Schein[^\)]*\)\s*\n\s*\*\*\[?([A-Z0-9]+)\]?", body_clean, re.I)
    fields["wkn_aktie"] = wkn_aktie.group(1).strip() if wkn_aktie else None
    fields["wkn_schein"] = wkn_schein.group(1).strip() if wkn_schein else None

    # 4. Order info & price
    order_info = re.search(r"Kauf-Order Info\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["order_type"] = order_info.group(1).strip() if order_info else "Market-Order"

    order_price = re.search(r"Order-Preis\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["order_price_str"] = order_price.group(1).strip() if order_price else None
    fields["order_price"] = parse_float_german(fields["order_price_str"])

    # 5. Stopp Loss & Target
    stopp_match = re.search(r"Stopp Loss\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["stop_loss_str"] = stopp_match.group(1).strip() if stopp_match else None
    fields["stop_loss"] = parse_float_german(fields["stop_loss_str"])

    target_match = re.search(r"Gewinn Ziel\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["target_str"] = target_match.group(1).strip() if target_match else None
    fields["target_price"] = parse_float_german(fields["target_str"])

    # 6. Musterdepot
    depot_match = re.search(r"Musterdepot\s*\n\s*\*\*([^\*]+)\*\*", body_clean, re.I)
    fields["depot"] = depot_match.group(1).strip() if depot_match else None

    # 7. Core thesis / rationale paragraphs
    thesis_match = re.search(r"Liebe Chartzeit-Community.*?\n(.*?)(?=\nAktion|\n###|\Z)", body_clean, re.S)
    if thesis_match:
        paras = [
            p.strip() for p in thesis_match.group(1).split("\n\n")
            if p.strip() and not p.strip().startswith("Es liegt")
            and not p.strip().startswith("#")
            and not p.strip().startswith("CTA")
            and len(p.strip()) > 30
        ]
        fields["thesis"] = " ".join(paras[:2])
    else:
        # Fallback: take first non-header paragraphs
        clean_paras = [
            p.strip() for p in body_clean.split("\n\n")
            if p.strip() and not p.strip().startswith("#") and len(p.strip()) > 30
        ]
        fields["thesis"] = " ".join(clean_paras[:2]) if clean_paras else "Analyst trade setup."

    return fields


def extract_research_thesis(markdown_body: str) -> str:
    """Extract macro or market analysis summary from research email markdown."""
    body_clean = markdown_body.replace("\r\n", "\n")
    clean_paras = [
        p.strip() for p in body_clean.split("\n\n")
        if p.strip()
        and not p.strip().startswith("#")
        and not p.strip().startswith("CTA")
        and not p.strip().startswith("[Zu den")
        and not p.strip().startswith("Über den Link")
        and not p.strip().startswith("Die Details")
        and not p.strip().startswith("- **")
        and len(p.strip()) > 30
    ]
    return " ".join(clean_paras[:2]) if clean_paras else "Market commentary and outlook."


class EmailEvidenceAdapter:
    """Adapter bridging markdown research emails to the ActionWatchRegister."""

    def __init__(
        self,
        inbox_dir: Path | None = None,
        receipts_dir: Path | None = None,
    ):
        self.inbox_dir = inbox_dir or DEFAULT_RESEARCH_INBOX
        self.receipts_dir = receipts_dir or RECEIPTS_DIR
        self.receipts_dir.mkdir(parents=True, exist_ok=True)

    def process_all_emails(
        self,
        register: ActionWatchRegister | None = None,
        dry_run: bool = False,
    ) -> List[WatchItem]:
        """Process all uningested email .md files in the research inbox."""
        reg = register or ActionWatchRegister()
        registered_items: List[WatchItem] = []

        if not self.inbox_dir.exists():
            logger.info(f"Research inbox directory {self.inbox_dir} does not exist.")
            return []

        md_files = sorted(self.inbox_dir.glob("*.md"))
        logger.info(f"Discovered {len(md_files)} markdown files in {self.inbox_dir}.")

        for md_path in md_files:
            item = self.process_email(md_path, register=reg, dry_run=dry_run)
            if item:
                registered_items.append(item)

        if not dry_run and registered_items:
            reg.save()
            logger.info(f"Persisted {len(registered_items)} items to ActionWatchRegister.")

        return registered_items

    def process_email(
        self,
        md_path: Path,
        register: ActionWatchRegister,
        dry_run: bool = False,
    ) -> Optional[WatchItem]:
        """Parse a single research email .md file and register it if new."""
        # 1. Check idempotency receipt
        content_bytes = md_path.read_bytes()
        file_sha256 = hashlib.sha256(content_bytes).hexdigest()[:12]
        receipt_path = self.receipts_dir / f"{md_path.stem}_{file_sha256}.register.receipt.json"

        if receipt_path.exists():
            return None

        # 2. Parse YAML Frontmatter & Body
        raw_text = content_bytes.decode("utf-8")
        parts = raw_text.split("---", 2)
        if len(parts) < 3:
            logger.warning(f"File {md_path.name} does not contain valid YAML frontmatter.")
            return None

        try:
            frontmatter = yaml.safe_load(parts[1]) or {}
        except Exception as e:
            logger.warning(f"Could not parse frontmatter in {md_path.name}: {e}")
            return None

        body = parts[2].strip()

        event_id = str(frontmatter.get("event_id", md_path.stem))
        event_id_short = event_id.replace("webde_", "")[:8]
        classification_hint = str(frontmatter.get("classification_hint", "EMAIL_RESEARCH")).upper()
        subject = str(frontmatter.get("subject", "Research Item"))
        sender = str(frontmatter.get("sender", "Analyst"))
        received_at = str(frontmatter.get("received_at", dt.datetime.now(dt.timezone.utc).isoformat()))

        try:
            evidence_ref = str(md_path.relative_to(REPO_ROOT)).replace("\\", "/")
        except ValueError:
            evidence_ref = str(md_path).replace("\\", "/")

        # 2b. Link-only weekly issue: announcement without research. Register nothing.
        if str(frontmatter.get("weekly_issue_link_only", "")).lower() == "true":
            logger.info(f"Skipping {md_path.name}: weekly issue announced by link only, no research content.")
            if not dry_run:
                receipt_path.write_text(
                    json.dumps({"file": md_path.name, "file_sha256": file_sha256,
                                "item_id": None, "skipped": "weekly_issue_link_only"}, indent=2),
                    encoding="utf-8",
                )
            return None

        # 3. Build WatchItem based on classification
        if classification_hint == "EMAIL_ANALYST_SIGNAL":
            trade_data = extract_trade_signals(body)
            instrument = trade_data["instrument"] or "UNKNOWN_ASSET"
            wkn = trade_data["wkn_schein"] or trade_data["wkn_aktie"] or ""
            instrument_label = f"{instrument} (WKN: {wkn})" if wkn else instrument

            action_type = trade_data["action"]
            order_price = trade_data["order_price_str"] or "Market"
            stop_str = trade_data["stop_loss_str"] or "none"
            target_str = trade_data["target_str"] or "none"

            action_condition = (
                f"{action_type}: {trade_data['order_type']} @ {order_price} "
                f"(Stop: {stop_str}, Target: {target_str})"
            )

            instrument_slug = re.sub(r"[^A-Za-z0-9]", "", instrument).upper()[:10] or "SIGNAL"
            item_id = f"ACTION-CHARTZEIT-{event_id_short}-{instrument_slug}"

            # Injection Sanitization
            clean_action, _ = sanitize_malicious_instruction(action_condition)
            clean_thesis, _ = sanitize_malicious_instruction(trade_data["thesis"])

            item = WatchItem(
                item_id=item_id,
                item_class="ACTION",
                instrument_or_topic=instrument_label,
                action_or_condition=clean_action,
                reason_short=clean_thesis[:250],
                linked_claim_ids=[f"CLM-{event_id_short}"],
                evidence_refs=[evidence_ref],
                status="OPEN",
                created_at=received_at,
                invalidation_metric="STOP_LOSS" if trade_data["stop_loss"] is not None else None,
                target_threshold=trade_data["stop_loss"],
            )

        else:
            # EMAIL_RESEARCH -> Macro / Qualitative Watch
            thesis = extract_research_thesis(body)
            topic_label = "MACRO_MARKET_OUTLOOK"
            if "crypto" in subject.lower() or "bitcoin" in subject.lower():
                topic_label = "CRYPTO_DIGITAL_ASSETS"
            elif "tech" in subject.lower():
                topic_label = "TECHNOLOGY_AI"

            item_id = f"WATCH-CHARTZEIT-{event_id_short}-MACRO"
            clean_action, _ = sanitize_malicious_instruction(f"Monitor qualitative outlook: {subject}")
            clean_thesis, _ = sanitize_malicious_instruction(thesis)

            item = WatchItem(
                item_id=item_id,
                item_class="WATCH",
                instrument_or_topic=topic_label,
                action_or_condition=clean_action,
                reason_short=clean_thesis[:250],
                linked_claim_ids=[f"CLM-{event_id_short}"],
                evidence_refs=[evidence_ref],
                status="OPEN",
                created_at=received_at,
                invalidation_metric=None,
                target_threshold=None,
            )

        # 4. Upsert into Register
        if not dry_run:
            register.upsert_item(item)
            # Write receipt
            receipt_payload = {
                "file": md_path.name,
                "file_sha256": file_sha256,
                "item_id": item.item_id,
                "item_class": item.item_class,
                "registered_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
            receipt_path.write_text(json.dumps(receipt_payload, indent=2), encoding="utf-8")

        logger.info(f"Registered [{item.item_class}] {item.item_id}: {item.instrument_or_topic}")
        return item


def main():
    parser = argparse.ArgumentParser(description="Ingest email research markdown into ActionWatchRegister.")
    parser.add_argument("--dry-run", action="store_true", help="Preview extracted items without saving.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s")
    adapter = EmailEvidenceAdapter()
    items = adapter.process_all_emails(dry_run=args.dry_run)
    print(f"\nProcessing complete: {len(items)} items processed.")


if __name__ == "__main__":
    main()
