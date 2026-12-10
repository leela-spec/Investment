"""DIGEST: render the unsent events as one Telegram message and send it (digest-sender.md).

Requirements: R-DIGEST-01 (nothing unsent -> SUPPRESSED), 02/03 (layout, split at 3,900 characters at
symbol-group boundaries), 04 (only `send_telegram_message`), 05/06 (send, then mark per part in one transaction;
stop at the first failed part), 07 (retry `TelegramDispatchError` only), 08 (failure ids and attempts go to OPS in
process), 09 (only the event fields of section 2: no holdings, size, cash or order data), 10 (the token never reaches
a log, a row or an error text), 11 (`_ * ` [` become a space), 12 (dry run while the token is empty, DF14), 13 (one
digest per trigger). Owns the table `digests`. Information only: this module never places an order.
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence
from zoneinfo import ZoneInfo

import psycopg
import requests

from .sender import (DEFAULT_TELEGRAM_API_URL, TelegramConfigError, TelegramDispatchError, TelegramError,
                     send_telegram_message)

from . import events as ev
from .logfmt import log
from .models import COMPUTE_ERRORS

BERLIN = ZoneInfo("Europe/Berlin")  # display_timezone
MAX_CHARS = 3900  # house bound (digest-sender.md section 8)
SEND_ATTEMPTS = 3  # to verify (spec 8); 3 x 30 s stays far below the 60-minute slot
RETRY_WAIT_S = 30.0
FOOTER = "Information only. IPOS places no orders."
SECTIONS = (("SYSTEM", "SYSTEM"), ("CHART_LINE", "CHART LINES"), ("SYMBOL_RULE", "SYMBOL RULES"),
            ("INDICATOR_RULE", "INDICATORS"))  # R-TRACK-22: after SYMBOL RULES
MAX_LINES = {"INDICATOR_RULE": 12}  # R-TRACK-22 / spec section 8 `max_lines`; surplus becomes one "+N more" line
HEADING_BY_CONTEXT = {"INDICATOR_RULE": "series_id"}  # families whose block heading is a context key, not the symbol
DEFAULT_DRYRUN_DIR = "/app-data/alert-digests"  # named volume ipos-alerts-data (DF14)
OUTBOX_KEEP = 5000  # R1 F20: newest outbox lines kept
DIGEST_ERRORS: tuple[type[BaseException], ...] = (psycopg.Error, *COMPUTE_ERRORS)
OUTBOX_NAME = "telegram-outbox.jsonl"  # RUN-09 F1: `/app-data/telegram-outbox.jsonl` with the default dry-run dir
CHAT_PLACEHOLDER = "<unset>"  # the outbox never holds a token or chat id value
_MD_CONTROL = re.compile(r"[_*`\[]")
_BOT_URL = re.compile(r"/bot[^/\s'\"]+")
_PART_RESERVE = 99  # packing assumes "part 99/99" so the final "part i/k" line never overflows


def sanitize(text: str) -> str:
    """R-DIGEST-11: replace `_ * ` [` with a space. Stored event text stays unchanged."""
    return _MD_CONTROL.sub(" ", text)


def redact(text: str, *secrets: Optional[str]) -> str:
    """R-DIGEST-10: secret values and the bot URL segment become `***` in anything stored or logged."""
    for s in secrets:
        if s:
            text = text.replace(s, "***")
    return _BOT_URL.sub("/bot***", text)




# --- render (steps 2-4) ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Line:
    event_id: str
    text: str  # already sanitized
    when: str  # HH:MM or MM-DD HH:MM (Berlin)


@dataclass(frozen=True)
class Block:
    family: str
    symbol: Optional[str]  # None for SYSTEM (the heading: the symbol, or the series_id for INDICATOR_RULE)
    lines: tuple[Line, ...]
    overflow: int = 0  # R-TRACK-22: events beyond MAX_LINES, shown as one "+N more changes" line, still marked sent
    extra_ids: tuple[str, ...] = ()  # event ids of the overflow events


@dataclass(frozen=True)
class Part:
    text: str
    event_ids: tuple[str, ...]
    family_set: tuple[str, ...]


def _when(observed: datetime, now_b: datetime) -> str:
    o = observed.astimezone(BERLIN)
    return o.strftime("%H:%M") if o.date() == now_b.date() else o.strftime("%m-%d %H:%M")


def group(events: Sequence[Mapping[str, Any]], now: datetime) -> list[Block]:
    """Step 2: SYSTEM, CHART_LINE, SYMBOL_RULE, then INDICATOR_RULE; within a family headings A to Z; lines by
    observed_at. A family in MAX_LINES keeps its first `max_lines` lines and ends with one overflow block."""
    now_b = now.astimezone(BERLIN)
    out: list[Block] = []
    for fam, _title in SECTIONS:
        rows = [e for e in events if e["family"] == fam]
        by_sym: dict[Optional[str], list[Mapping[str, Any]]] = {}
        key = HEADING_BY_CONTEXT.get(fam)
        for e in sorted(rows, key=lambda r: (r["observed_at"], r["event_id"])):
            head = None if fam == "SYSTEM" else ((e.get("context") or {}).get(key) if key else None) or e["symbol"]
            by_sym.setdefault(head, []).append(e)
        blocks: list[Block] = []
        for sym in sorted(by_sym, key=lambda s: s or ""):
            lines = tuple(Line(e["event_id"], sanitize(e["text"]), _when(e["observed_at"], now_b)) for e in by_sym[sym])
            blocks.append(Block(fam, None if sym is None else sanitize(sym), lines))
        cap = MAX_LINES.get(fam)
        if cap is not None and sum(len(b.lines) for b in blocks) > cap:
            kept: list[Block] = []
            left, surplus = cap, []
            for b in blocks:
                take = b.lines[:left]
                left -= len(take)
                surplus += [ln.event_id for ln in b.lines[len(take):]]
                if take:
                    kept.append(Block(fam, b.symbol, take))
            blocks = kept + [Block(fam, None, (), len(surplus), tuple(surplus))]
        out.extend(blocks)
    return out


def render(blocks: Sequence[Block], total: int, now: datetime, idx: int = 1, count: int = 1) -> str:
    """The literal template of digest-sender.md section 3; the `part` line only when count > 1."""
    out = [f"IPOS alerts {now.astimezone(BERLIN):%Y-%m-%d %H:%M} Berlin | {total} events"]
    if count > 1:
        out.append(f"part {idx}/{count}")
    out.append("")
    for fam, title in SECTIONS:
        bl = [b for b in blocks if b.family == fam]
        if not bl:
            continue
        out.append(f"{title} ({sum(len(b.lines) + b.overflow for b in bl)})")
        for b in bl:
            if b.symbol is not None:
                out.append(b.symbol)
            out.extend(f"- {ln.text} ({ln.when})" for ln in b.lines)
            if b.overflow:
                out.append(f"+{b.overflow} more changes (see dashboard)")
        out.append("")
    out.append(FOOTER)
    return "\n".join(out)


def _fits(blocks: Sequence[Block], total: int, now: datetime, limit: int) -> bool:
    return len(render(blocks, total, now, _PART_RESERVE, _PART_RESERVE)) <= limit


def _truncate(b: Block, ln: Line, total: int, now: datetime, limit: int) -> Line:
    """F-DIGEST-06: cut a line that cannot fit even alone and end it with `...`."""
    empty = Block(b.family, b.symbol, (Line(ln.event_id, "", ln.when),))
    room = limit - len(render([empty], total, now, _PART_RESERVE, _PART_RESERVE))
    return Line(ln.event_id, ln.text[: max(room - 3, 0)] + "...", ln.when)


def render_parts(events: Sequence[Mapping[str, Any]], now: datetime, max_chars: int = MAX_CHARS
                 ) -> tuple[list[Part], list[str]]:
    """Steps 2-4. Returns (parts, truncated event ids). Split only at symbol-group boundaries (R-DIGEST-03);
    a group larger than one part is split between its lines and its heading repeats."""
    total = len(events)
    blocks = group(events, now)
    truncated: list[str] = []
    if len(render(blocks, total, now)) <= max_chars:  # exactly max_chars or less is never split
        groups = [blocks]
    else:
        groups = []
        cur: list[Any] = []
        for b in blocks:
            if _fits(cur + [b], total, now, max_chars):
                cur = cur + [b]
                continue
            if cur:
                groups.append(cur)
                cur = []
            if _fits([b], total, now, max_chars):
                cur = [b]
                continue
            piece: list[Line] = []
            for ln in b.lines:
                if _fits(cur + [Block(b.family, b.symbol, tuple(piece + [ln]))], total, now, max_chars):
                    piece.append(ln)
                    continue
                if piece:
                    groups.append(cur + [Block(b.family, b.symbol, tuple(piece))])
                    cur, piece = [], []
                if not _fits([Block(b.family, b.symbol, (ln,))], total, now, max_chars):
                    ln = _truncate(b, ln, total, now, max_chars)
                    truncated.append(ln.event_id)
                piece.append(ln)
            cur = cur + [Block(b.family, b.symbol, tuple(piece))]
        if cur:
            groups.append(cur)
    k = len(groups)
    parts = [Part(render(g, total, now, i, k), tuple(ln.event_id for b in g for ln in b.lines)
                  + tuple(x for b in g for x in b.extra_ids),
                  tuple(dict.fromkeys(b.family for b in g))) for i, g in enumerate(groups, 1)]
    return parts, truncated


# --- send, then mark (steps 5-7) --------------------------------------------------------------------------------
@dataclass
class DigestResult:
    """In-process report to OPS (R-DIGEST-08). status: SUPPRESSED, SENT, DRY_RUN or FAILED."""

    status: str
    events_total: int = 0
    parts_total: int = 0
    parts_sent: int = 0
    events_sent: int = 0
    attempts: int = 0
    failure_ids: list[str] = field(default_factory=list)
    error: Optional[str] = None
    dry_run_path: Optional[str] = None  # the file written now, or the newest existing file when nothing was new
    dry_run_written: bool = False
    truncated: list[str] = field(default_factory=list)


DRYRUN_KEEP = 48  # RL-12: newest dry-run files kept
_DRYRUN_GLOB = "????-??-??T??-??-??Z.md"


def dry_run_files(directory: Path | str) -> list[Path]:
    """Dry-run files, oldest first (the names are UTC timestamps, so name order is time order)."""
    return sorted(Path(directory).glob(_DRYRUN_GLOB))


def prune_dry_runs(directory: Path | str, keep: int = DRYRUN_KEEP) -> int:
    """RL-12: keep the newest `keep` dry-run files and delete older ones; returns the number deleted."""
    old = dry_run_files(directory)[:-keep] if keep > 0 else dry_run_files(directory)
    for f in old:
        f.unlink()
    return len(old)


def events_since_last_dry_run(unsent: Sequence[Mapping[str, Any]], directory: Path | str) -> tuple[bool, Optional[Path]]:
    """RL-12: (new events arrived after the newest dry-run file was written, that file or None)."""
    files = dry_run_files(directory)
    if not files:
        return True, None
    written = datetime.fromtimestamp(files[-1].stat().st_mtime, tz=timezone.utc)
    return any(e["created_at"] > written for e in unsent), files[-1]


def write_dry_run(parts: Sequence[Part], now: datetime, directory: Path | str, events_total: int) -> Path:
    """DF14: the message goes to `<UTC time>.md`, marked DRY_RUN; nothing is sent, nothing is marked."""
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{now.astimezone(timezone.utc):%Y-%m-%dT%H-%M-%SZ}.md"
    body = "\n\n---\n\n".join(p.text for p in parts)
    head = (f"DRY_RUN: not sent (TELEGRAM_BOT_TOKEN is empty); {events_total} events stay unsent and go out with "
            f"the first real send.\n\n")
    path.write_text(head + body + "\n", encoding="utf-8")
    return path


def outbox_path(env: Mapping[str, str], directory: Path | str) -> Path:
    """RUN-09 F1: `TELEGRAM_OUTBOX_PATH`, else `telegram-outbox.jsonl` beside the dry-run directory (/app-data)."""
    return Path(env.get("TELEGRAM_OUTBOX_PATH") or Path(directory).parent / OUTBOX_NAME)


def write_outbox(parts: Sequence[Part], now: datetime, path: Path | str) -> int:
    """RUN-09 F1: append one JSON line per would-be Bot API call (`sendMessage`, one per part). Text in full; chat id
    is a placeholder and no token appears anywhere. Returns the number of lines appended."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    ts = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with p.open("a", encoding="utf-8") as fh:
        for i, part in enumerate(parts, 1):
            fh.write(json.dumps({"ts_utc": ts, "method": "sendMessage", "chat_id": CHAT_PLACEHOLDER,
                                 "parse_mode": "Markdown", "text": part.text, "event_ids": list(part.event_ids),
                                 "part": i, "parts": len(parts)}, ensure_ascii=False) + "\n")
    trim_outbox(p)
    return len(parts)


def trim_outbox(path: Path | str, keep: int = OUTBOX_KEEP) -> int:
    """R1 F20: keep the newest `keep` lines of the outbox file; returns the number of lines dropped. The rewrite goes
    through a temporary file and an atomic replace, so a crash never leaves a half-written outbox."""
    p = Path(path)
    if not p.exists():
        return 0
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    if len(lines) <= keep:
        return 0
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text("".join(lines[-keep:]), encoding="utf-8")
    os.replace(tmp, p)
    return len(lines) - keep


def read_outbox(path: Path | str, n: int = 10) -> list[dict[str, Any]]:
    """RUN-09 F1: the last `n` outbox entries, oldest first; a missing file is an empty list."""
    p = Path(path)
    if not p.exists() or n <= 0:
        return []
    lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines[-n:]]


def probe_bot(env: Mapping[str, str], get: Optional[Callable[..., Any]] = None, timeout: float = 10.0) -> Optional[str]:
    """R1 F07: one Bot API `getMe` call with the configured token. Returns None when the token is accepted, else a
    redacted reason (never the token or the bot URL). No message is sent. Without a token it returns None and makes no
    call (dry run, DF14)."""
    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        return None
    get = get or requests.get
    url = f"{DEFAULT_TELEGRAM_API_URL}/bot{token}/getMe"
    chat = env.get("TELEGRAM_CHAT_ID")
    try:
        res = get(url, timeout=timeout)
        status, ok = res.status_code, bool(res.ok)
        body = res.json() if ok else {}
    except requests.RequestException as exc:
        return redact(f"network error: {type(exc).__name__}: {exc}", token, chat)[:200]
    except ValueError:
        return "answer is not valid JSON"
    if not ok:
        return f"HTTP {status} (token rejected or revoked)" if status in (401, 404) else f"HTTP {status}"
    if not body.get("ok"):
        return "Bot API answered ok=false"
    return None


_INSERT_DIGEST = ("INSERT INTO digests (digest_id, run_id, part_no, part_count, event_count, char_count, sent_at) "
                  "VALUES (%s, %s, %s, %s, %s, %s, %s)")


def _send_part(send: Callable[..., Any], part: Part, token: str, chat: str, thread: str, res: DigestResult,
               run_id: Any, send_attempts: int, retry_wait_s: float, sleep: Callable[[float], None]) -> bool:
    """R-DIGEST-07: retry `TelegramDispatchError` up to `send_attempts`; never retry `TelegramConfigError`."""
    for attempt in range(1, send_attempts + 1):
        res.attempts += 1
        try:
            send(part.text, token, chat, thread or None)
            return True
        except TelegramConfigError as exc:  # F-DIGEST-02
            res.failure_ids.append("F-DIGEST-02")
            res.error = redact(f"{type(exc).__name__}: {exc}", token, chat)
            log("DIGEST_CONFIG", run_id, error=res.error)
            return False
        except (TelegramError, requests.RequestException, OSError) as exc:  # R1 F19: dispatch or transport failure
            res.error = msg = redact(f"{type(exc).__name__}: {exc}", token, chat)
            if isinstance(exc, TelegramDispatchError) and attempt < send_attempts:
                sleep(retry_wait_s)
                continue
            rejected = "Telegram API error HTTP 400" in msg
            res.failure_ids.append("F-DIGEST-03" if rejected else "F-DIGEST-01")  # F-DIGEST-03 acts as 01
            if rejected:
                log("DIGEST_REJECTED", run_id, chars=len(part.text), families=",".join(part.family_set))
            return False
    return False


def send_digest(conn: Any, run_id: Any, now: datetime, env: Optional[Mapping[str, str]] = None,
                sender: Optional[Callable[..., Any]] = None, sleep: Callable[[float], None] = time.sleep,
                dryrun_dir: Optional[Path | str] = None, send_attempts: int = SEND_ATTEMPTS,
                retry_wait_s: float = RETRY_WAIT_S, max_chars: int = MAX_CHARS) -> DigestResult:
    """One digest per trigger (R-DIGEST-13). `now` is the clock; `conn` is in autocommit mode."""
    env = os.environ if env is None else env
    token, chat, thread = (env.get(k) or "" for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_THREAD_ID"))
    send = sender or send_telegram_message
    unsent = ev.list_unsent(conn)
    if not unsent:
        return DigestResult("SUPPRESSED")
    parts, truncated = render_parts(unsent, now, max_chars)
    res = DigestResult("SENT", len(unsent), len(parts), truncated=truncated)
    for eid in truncated:
        log("DIGEST_TRUNCATED", run_id, event_id=eid)
    if not token.strip():  # DF14: no token, no F-DIGEST-02
        directory = dryrun_dir or env.get("DIGEST_DRYRUN_DIR") or DEFAULT_DRYRUN_DIR
        res.status = "DRY_RUN"
        fresh, last = events_since_last_dry_run(unsent, directory)  # RL-12: one file per change
        outbox = outbox_path(env, directory)
        if fresh or not outbox.exists():  # F1: one outbox entry set per change; a missing log is filled once
            write_outbox(parts, now, outbox)
        if fresh:
            path = write_dry_run(parts, now, directory, len(unsent))
            res.dry_run_path, res.dry_run_written = str(path), True
            log("DIGEST_DRY_RUN", run_id, parts=len(parts), events=len(unsent), file=path)
        else:
            res.dry_run_path = str(last)
            log("DIGEST_DRY_RUN_UNCHANGED", run_id, events=len(unsent), file=last)
        prune_dry_runs(directory)
        return res
    for i, part in enumerate(parts, 1):
        digest_id = str(uuid.uuid4())
        if not _send_part(send, part, token, chat, thread, res, run_id, send_attempts, retry_wait_s, sleep):
            break  # R-DIGEST-06: stop at the first failed part; later parts keep digest_id NULL
        try:  # R-DIGEST-05: insert the Digest row and mark the events in one transaction, only after the 2xx
            with conn.transaction():
                conn.execute(_INSERT_DIGEST, (digest_id, str(run_id), i, len(parts), len(part.event_ids),
                                              len(part.text), now))
                ev.mark_sent(conn, part.event_ids, digest_id)
        except DIGEST_ERRORS as exc:  # F-DIGEST-04: accepted, not marked; resent
            res.failure_ids.append("F-DIGEST-04")
            res.error = redact(f"{type(exc).__name__}: {exc}", token, chat)
            log("DIGEST_MARK_FAILED", run_id, part=i)
            break
        res.parts_sent += 1
        res.events_sent += len(part.event_ids)
    if res.failure_ids:
        res.status = "FAILED"
        if res.parts_sent:
            res.failure_ids.append("F-DIGEST-05")  # part 1.. sent, a later part failed
        res.failure_ids = list(dict.fromkeys(res.failure_ids))
        log("DIGEST_FAILED", run_id, failures=",".join(res.failure_ids), attempts=res.attempts)
    return res
