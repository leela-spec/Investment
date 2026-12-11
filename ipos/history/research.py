"""Research-over-time data layer (MA-07, Slice 1: derivable from stored data).

Read-only. Builds three small frames from files that already exist:

* ``research_items``  - one row per research source item (e-mail note or document card)
* ``watch_items``     - one row per Action / Watch Register item
* ``research_weekly`` - per Friday-ending week: arrivals, items opened, items open

Privacy rule (public repository): no e-mail subject, sender, body, URL, title,
holding name, amount or file name is ever read into a frame or written out.
E-mail notes are parsed for exactly three frontmatter keys (``event_id``,
``received_at``, ``ingested_at``); document cards for ``source_id``,
``created_at``/``retrieved_at``; the register for ids, class, status, dates and
counts. ``assert_no_text`` enforces a column allow-list and rejects text-like cells.

Week convention: an item belongs to the week ending on the first Friday on or
after its date (Mon-Fri -> that Friday; Sat/Sun -> the next Friday), the
warehouse weekly ``as_of_date`` convention. An item created on Sunday 2025-12-07
therefore first counts in the week ending Friday 2025-12-12, never in an earlier
week (no look-ahead). Dates are taken as written in the stored timestamp (its own
UTC offset), not converted.

Neutral ids: ``item_id`` and ``linked_item_ids`` are written as ``<class>#<8 hex>``
(first 8 hex chars of sha256 of the stored id). The stored ids embed the source name
and instrument slug and appear nowhere in the outputs. ``assert_no_text`` also rejects
any cell that equals or contains a run-time deny-list value (instrument/topic tokens
from the register, source names from configs/research_sources.yaml).

CLI: ``python -I -m ipos.history.research [--out data/exports/machine-a/history]``
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from typing import Iterable

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
INBOX_REL = Path("data") / "inbox" / "research"
REGISTER_REL = Path("data") / "action_watch_register.json"
SECTOR_CONFIG_REL = Path("configs") / "portfolio_mapping.yaml"
SOURCES_CONFIG_REL = Path("configs") / "research_sources.yaml"
# words of a source name that carry no identity (too generic for a deny-list token)
_GENERIC_WORDS = frozenset({"research", "signals", "signal", "email", "source", "sources"})

RESEARCH_ITEM_COLUMNS = [
    "item_kind", "source_id", "received_week", "ingested_at", "linked_item_ids", "n_linked_items",
]
WATCH_ITEM_COLUMNS = [
    "item_id", "item_class", "status", "created_at", "created_week",
    "n_linked_claims", "n_evidence_refs", "sector", "module_id",
]
WEEKLY_COLUMNS = ["week_end", "n_research_arrived", "n_items_opened", "n_items_open_at_week_end"]

# Allow-list: every column any output frame may carry.
ALLOWED_COLUMNS = frozenset(RESEARCH_ITEM_COLUMNS + WATCH_ITEM_COLUMNS + WEEKLY_COLUMNS)

_FM_KEYS = ("event_id", "received_at", "ingested_at")
_FM_LINE = re.compile(r'^(event_id|received_at|ingested_at):\s*"?([^"\s]+)"?\s*$')


# --------------------------------------------------------------------------- helpers
def _parse_date(ts: str | None) -> dt.date | None:
    """Date as written in an ISO timestamp (no timezone conversion)."""
    if not ts:
        return None
    s = str(ts).strip().replace("Z", "+00:00")
    try:
        return dt.datetime.fromisoformat(s).date()
    except ValueError:
        try:
            return dt.date.fromisoformat(s[:10])
        except ValueError:
            return None


def friday_week(d: dt.date | None) -> str:
    """First Friday on or after ``d`` (ISO text, '' if None): the week ending that Friday.

    Mon-Fri map to that week's Friday; Saturday and Sunday map to the NEXT Friday, so an
    item never counts in a week that ended before it existed.
    """
    if d is None:
        return ""
    return (d + dt.timedelta(days=(4 - d.weekday()) % 7)).isoformat()


def neutral_id(item_id: str, item_class: str) -> str:
    """``<class>#<first 8 hex of sha256(item_id)>``: stable, reveals no source or instrument."""
    cls = (item_class or "ITEM").upper()
    return f"{cls}#{hashlib.sha256(item_id.encode('utf-8')).hexdigest()[:8]}"


def build_deny_list(repo_root: Path | str = REPO_ROOT) -> list[str]:
    """Lower-case strings that must not appear in any output cell, built at run time.

    * register ``instrument_or_topic`` values that are NOT canonical sector keys (those are
      free text that can name a holding): the whole value plus its alphanumeric tokens
      (>= 4 chars, at least one letter);
    * source names from configs/research_sources.yaml: each ``name`` and its words
      (>= 4 chars, generic words excluded).
    """
    root = Path(repo_root)
    keys = _sector_keys(root)
    deny: set[str] = set()

    def add_tokens(text: str) -> None:
        for t in re.split(r"[^A-Za-z0-9]+", text):
            if len(t) >= 4 and re.search(r"[A-Za-z]", t) and t.lower() not in _GENERIC_WORDS:
                deny.add(t.lower())

    for it in _load_register_items(root):
        topic = str(it.get("instrument_or_topic", "")).strip()
        if topic and topic not in keys:
            deny.add(topic.lower())
            add_tokens(topic)
    path = root / SOURCES_CONFIG_REL
    if path.exists():
        try:
            import yaml
            doc = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
        except Exception:  # noqa: BLE001 - unreadable config: no source names to deny
            doc = {}
        for src in doc.get("sources", []) if isinstance(doc, dict) else []:
            name = str(src.get("name", "")).strip() if isinstance(src, dict) else ""
            if name:
                deny.add(name.lower())
                add_tokens(name)
    return sorted(deny)


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _email_frontmatter(path: Path) -> dict[str, str]:
    """Read only event_id / received_at / ingested_at from a note's frontmatter."""
    out: dict[str, str] = {}
    with path.open(encoding="utf-8-sig") as fh:
        if fh.readline().strip() != "---":
            return out
        for line in fh:
            if line.strip() == "---":
                break
            m = _FM_LINE.match(line.rstrip("\n"))
            if m:
                out[m.group(1)] = m.group(2)
    return out


def _load_register_items(repo_root: Path) -> list[dict]:
    """Raw register items. (The ActionWatchRegister loader builds a fresh document with
    'now' defaults on any parse problem, which is not pure; read the JSON directly.)"""
    doc = _read_json(Path(repo_root) / REGISTER_REL)
    if not isinstance(doc, dict):
        return []
    return [i for i in doc.get("items", []) if isinstance(i, dict)]


def _sector_keys(repo_root: Path) -> frozenset[str]:
    """Canonical sector keys (``sector_definitions`` in configs/portfolio_mapping.yaml)."""
    path = Path(repo_root) / SECTOR_CONFIG_REL
    if not path.exists():
        return frozenset()
    keys, inside = [], False
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if re.match(r"^sector_definitions:\s*(#.*)?$", line):
            inside = True
            continue
        if inside:
            if line and not line[0].isspace() and not line.startswith("#"):
                break
            m = re.match(r"^  ([A-Z][A-Z0-9_]+):\s*$", line)
            if m:
                keys.append(m.group(1))
    return frozenset(keys)


def _sector_to_module(repo_root: Path) -> dict[str, str]:
    """Stored sector -> module map. None exists in configs/ (sector_definitions carry a
    ``primary_stance_driver`` stance dimension, not a module_id), so this is empty and
    ``module_id`` stays blank."""
    return {}


# --------------------------------------------------------------------------- a. research items
def research_items(repo_root: Path | str = REPO_ROOT) -> pd.DataFrame:
    """One row per research source item; no text fields.

    ``source_id`` is the neutral id ``<kind>#<8 hex sha256 of the stored id>`` (no provider or tool name).

    * ``email``: ``data/inbox/research/*.md``; key = ``event_id``; ``received_week`` from
      ``received_at``; linked items = register items whose ``linked_claim_ids`` contain
      ``CLM-<first 8 hex of event_id>``.
    * ``document``: top-level ``data/inbox/research/*.json`` cards with a ``source_id``;
      ``received_week`` from ``created_at`` (fallback ``retrieved_at``); ``ingested_at`` is the
      earliest ``.ingested/*.receipt.json`` for that source; linked items = register items
      holding a claim id in a receipt's ``claims_processed``.
    """
    root = Path(repo_root)
    inbox = root / INBOX_REL
    items = _load_register_items(root)
    by_claim: dict[str, list[str]] = {}
    for it in items:
        for cid in it.get("linked_claim_ids") or []:
            by_claim.setdefault(str(cid), []).append(neutral_id(str(it.get("item_id", "")), str(it.get("item_class", ""))))

    rows: list[dict] = []
    if inbox.is_dir():
        for p in sorted(inbox.glob("*.md")):
            fm = _email_frontmatter(p)
            eid = fm.get("event_id")
            if not eid:
                continue
            short = eid.split("_", 1)[-1][:8]
            linked = sorted(set(by_claim.get(f"CLM-{short}", [])))
            rows.append({
                "item_kind": "email", "source_id": neutral_id(eid, "email"),
                "received_week": friday_week(_parse_date(fm.get("received_at"))),
                "ingested_at": fm.get("ingested_at", ""),
                "linked_item_ids": ";".join(linked), "n_linked_items": len(linked),
            })

        receipts: dict[str, list[dict]] = {}
        rdir = inbox / ".ingested"
        if rdir.is_dir():
            for rp in sorted(rdir.glob("*.receipt.json")):
                if rp.name.endswith(".register.receipt.json"):
                    continue
                r = _read_json(rp)
                if isinstance(r, dict) and r.get("source_id"):
                    receipts.setdefault(str(r["source_id"]), []).append(r)

        for p in sorted(inbox.glob("*.json")):
            card = _read_json(p)
            if not isinstance(card, dict) or not card.get("source_id") or "claims" not in card:
                continue
            sid = str(card["source_id"])
            recs = receipts.get(sid, [])
            ing = sorted(str(r["ingested_at"]) for r in recs if r.get("ingested_at"))
            claim_ids = {str(c) for r in recs for c in (r.get("claims_processed") or [])}
            linked = sorted({i for c in claim_ids for i in by_claim.get(c, [])})
            d = _parse_date(card.get("created_at")) or _parse_date(card.get("retrieved_at"))
            rows.append({
                "item_kind": "document", "source_id": neutral_id(sid, "document"), "received_week": friday_week(d),
                "ingested_at": ing[0] if ing else "",
                "linked_item_ids": ";".join(linked), "n_linked_items": len(linked),
            })

    df = pd.DataFrame(rows, columns=RESEARCH_ITEM_COLUMNS)
    return df.sort_values(["received_week", "item_kind", "source_id"], kind="mergesort").reset_index(drop=True)


# --------------------------------------------------------------------------- b. watch items
def watch_items(repo_root: Path | str = REPO_ROOT) -> pd.DataFrame:
    """One row per register item.

    ``sector``: the stored ACTION topic, but only when it is a canonical sector key
    (``sector_definitions``); the stored value is otherwise free text that can name a holding,
    so it is blanked. ``module_id``: from the sector->module map, which does not exist in
    configs/ today, so it is always blank.
    """
    root = Path(repo_root)
    keys = _sector_keys(root)
    s2m = _sector_to_module(root)
    rows = []
    for it in _load_register_items(root):
        cls = str(it.get("item_class", ""))
        sector = ""
        if cls == "ACTION":
            topic = str(it.get("instrument_or_topic", "")).strip()
            sector = topic if topic in keys else ""
        created = str(it.get("created_at", ""))
        rows.append({
            "item_id": neutral_id(str(it.get("item_id", "")), cls), "item_class": cls,
            "status": str(it.get("status", "")), "created_at": created,
            "created_week": friday_week(_parse_date(created)),
            "n_linked_claims": len(it.get("linked_claim_ids") or []),
            "n_evidence_refs": len(it.get("evidence_refs") or []),
            "sector": sector, "module_id": s2m.get(sector, ""),
        })
    df = pd.DataFrame(rows, columns=WATCH_ITEM_COLUMNS)
    if df["item_id"].duplicated().any():
        raise ValueError("neutral item id collision")
    return df.sort_values(["created_at", "item_id"], kind="mergesort").reset_index(drop=True)


# --------------------------------------------------------------------------- c. weekly
def research_weekly(research: pd.DataFrame, watch: pd.DataFrame) -> pd.DataFrame:
    """Per Friday-ending week, continuous from first to last week seen in either frame.

    * ``n_research_arrived``: research items with that ``received_week``.
    * ``n_items_opened``: register items with that ``created_week``.
    * ``n_items_open_at_week_end``: items with ``created_week <= week`` and ``status == OPEN``.
      The register has no resolve date (no ``resolved_at``/``updated_at``), so an item that is
      not OPEN today is excluded from every week, including weeks before it changed status.
    """
    weeks = [w for w in list(research["received_week"]) + list(watch["created_week"]) if w]
    if not weeks:
        return pd.DataFrame(columns=WEEKLY_COLUMNS)
    first, last = dt.date.fromisoformat(min(weeks)), dt.date.fromisoformat(max(weeks))
    grid = [(first + dt.timedelta(days=7 * i)).isoformat() for i in range(((last - first).days // 7) + 1)]
    arrived = research["received_week"].value_counts()
    opened = watch["created_week"].value_counts()
    open_w = watch.loc[watch["status"] == "OPEN", "created_week"]
    rows = [{
        "week_end": w,
        "n_research_arrived": int(arrived.get(w, 0)),
        "n_items_opened": int(opened.get(w, 0)),
        "n_items_open_at_week_end": int((open_w <= w).sum()) if len(open_w) else 0,
    } for w in grid]
    return pd.DataFrame(rows, columns=WEEKLY_COLUMNS)


# --------------------------------------------------------------------------- privacy
def assert_no_text(df: pd.DataFrame, allowed: Iterable[str] = ALLOWED_COLUMNS,
                   deny: Iterable[str] | None = None) -> None:
    """Raise ValueError if ``df`` has a column outside the allow-list, a cell that looks like
    text content (contains '@', a URL scheme, or a path separator), or (when ``deny`` is given)
    a cell that equals or contains a deny-list value (case-insensitive; see ``build_deny_list``)."""
    deny_l = [d.lower() for d in (deny or []) if d]
    extra = [c for c in df.columns if c not in set(allowed)]
    if extra:
        raise ValueError(f"disallowed columns: {extra}")
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]):
            for v in df[c]:
                if isinstance(v, str) and ("@" in v or "://" in v or "/" in v or "\\" in v):
                    raise ValueError(f"text-like value in column {c!r}")
                if isinstance(v, str) and deny_l and any(d in v.lower() for d in deny_l):
                    raise ValueError(f"deny-listed value in column {c!r}")


# --------------------------------------------------------------------------- CLI
def write_all(repo_root: Path | str = REPO_ROOT, out: Path | str | None = None) -> dict[str, pd.DataFrame]:
    root = Path(repo_root)
    out_dir = Path(out) if out else root / "data" / "exports" / "machine-a" / "history"
    ri, wi = research_items(root), watch_items(root)
    frames = {"research_items": ri, "watch_items": wi, "research_weekly": research_weekly(ri, wi)}
    deny = build_deny_list(root)
    for df in frames.values():
        assert_no_text(df, deny=deny)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in frames.items():
        df.to_csv(out_dir / f"{name}.csv", index=False, lineterminator="\n")
    return frames


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=None, help="output dir (default data/exports/machine-a/history)")
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    a = ap.parse_args(argv)
    f = write_all(a.repo_root, a.out)
    print(f"research={len(f['research_items'])} items={len(f['watch_items'])} weeks={len(f['research_weekly'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
