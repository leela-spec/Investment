"""RUN-17a tests: R1 findings F03 (gap events, in test_ops), F04, F07, F08, F09, F17, F19, F20."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
import requests

from ipos.alerts import db, digest as dg, lineeval as le, lines, logfmt, ops, price
from ipos.alerts.models import Finding
from tests.alerts.conftest import DRAWINGS_BASE, DRAWINGS_LAYOUT, NOW as FIXTURE_NOW, SYMS
from tests.alerts.test_digest import Http
from tests.alerts.test_lineeval import ENTRY, mk_line
from tests.alerts.test_lines import BTC, UNIV, add_raw, row7_options, snapshot
from tests.alerts.test_ops import at, make_ctx, runs, sys_events
from tests.alerts.conftest import add_drawing

UTC = timezone.utc
REPO = Path(__file__).resolve().parents[2]
PINNED = (REPO / "05_blueprint/research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/tickview-code/"
          "02_storage_schema_cache_py.md")


# --- F17 logfmt -----------------------------------------------------------------------------------------------------
def test_logfmt_quotes_free_text_and_keeps_plain_values_bare():
    text = logfmt.line("STEP_FAILED", "r1", step="PRICE", error='ValueError: bad "x" = 1\nnext', empty="", n=3)
    assert " step=PRICE " in text and " n=3" in text and ' empty=""' in text
    assert 'error="ValueError: bad \\"x\\" = 1\\nnext"' in text and "\n" not in text
    # round trip: a logfmt reader (key=value or key="json") recovers the original value
    m = re.search(r'error=("(?:[^"\\]|\\.)*")', text)
    assert json.loads(m.group(1)) == 'ValueError: bad "x" = 1\nnext'


def test_ops_and_digest_share_the_one_log_helper():
    assert ops.log is logfmt.log and dg.log is logfmt.log


# --- F04 connection options, Yahoo timeout, run deadline --------------------------------------------------------------
def test_every_postgres_connection_gets_timeouts_and_keepalives(monkeypatch):
    import psycopg

    seen = []
    monkeypatch.setattr(psycopg, "connect", lambda **kw: seen.append(kw) or object())
    env = {"DB_HOST": "h", "DB_PORT": "5432", "DB_DATABASE": "d", "DB_USERNAME": "u", "DB_PASSWORD": "pw"}
    db.connect(env, autocommit=True)
    kw = seen[0]
    assert kw["connect_timeout"] == 10 and kw["application_name"] == "ipos-watch" and kw["autocommit"] is True
    assert "statement_timeout=60000" in kw["options"] and "idle_in_transaction_session_timeout=120000" in kw["options"]
    assert kw["keepalives"] == 1 and kw["keepalives_idle"] == 30
    db.connect(env, connect_timeout=3)  # the caller overrides
    assert seen[1]["connect_timeout"] == 3


def test_yahoo_download_gets_a_timeout():
    seen = {}

    def fake(symbols, **kw):
        seen.update(kw)
        import pandas as pd
        return pd.DataFrame()

    price.download_batch(["NVDA"], "1d", None, fake)
    assert seen["timeout"] == price.YAHOO_TIMEOUT_S == 15


def test_run_deadline_ends_a_hanging_step_as_degraded_with_a_system_event(pg, locks, tmp_path):
    ctx, calls = make_ctx(tmp_path)
    ctx.run_deadline_s = 1.0
    ctx.steps.lines = lambda *a, **k: time.sleep(30)  # a hang inside a step
    t0 = time.monotonic()
    ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 13, 25), at(2026, 12, 9, 13, 26))
    assert time.monotonic() - t0 < 10  # interrupted, not waited out
    state, fails, err = pg.execute("SELECT terminal_state, failure_ids, error_summary FROM runs").fetchone()
    assert state == "DEGRADED" and "F-OPS-09" in fails and "deadline" in err and "LINES" in err
    row = pg.execute("SELECT text, context->>'step' FROM events WHERE subject_id = 'F-OPS-09:deadline'").fetchone()
    assert "deadline" in row[0] and row[1] == "LINES"
    assert pg.execute("SELECT count(*) FROM runs WHERE terminal_state = 'RUNNING'").fetchone()[0] == 0
    assert pg.execute("SELECT 1").fetchone() == (1,)  # the connection survived the interrupted run
    # the lock was released: the next run proceeds
    ctx.steps.lines = lambda *a, **k: __import__("ipos.alerts.models", fromlist=["StepResult"]).StepResult("LINES")
    again = ops.run_hourly(ctx, pg, locks, at(2026, 12, 9, 14, 25), at(2026, 12, 9, 14, 26))
    assert again is not None and "F-OPS-03" not in again.failure_ids


# --- F07 getMe probe --------------------------------------------------------------------------------------------------
class Resp:
    def __init__(self, status, body=None):
        self.status_code, self.ok, self._b = status, status < 400, body

    def json(self):
        if self._b is None:
            raise ValueError("no json")
        return self._b


def test_probe_bot_results_and_never_leaks_the_token():
    env = {"TELEGRAM_BOT_TOKEN": "111:SECRET", "TELEGRAM_CHAT_ID": "42"}
    assert dg.probe_bot(env, lambda url, timeout: Resp(200, {"ok": True})) is None
    assert "401" in dg.probe_bot(env, lambda url, timeout: Resp(401, {"ok": False}))
    assert "ok=false" in dg.probe_bot(env, lambda url, timeout: Resp(200, {"ok": False}))

    def boom(url, timeout):
        raise requests.ConnectionError(f"failed to reach {url}")

    msg = dg.probe_bot(env, boom)
    assert "network error" in msg and "SECRET" not in msg and "111:" not in msg


def test_probe_bot_without_a_token_makes_no_call():  # dry run
    def never(*a, **k):
        raise AssertionError("no call without a token")

    assert dg.probe_bot({"TELEGRAM_BOT_TOKEN": "  "}, never) is None
    assert dg.probe_bot({}, never) is None


def test_startup_writes_a_system_event_when_getme_fails_and_skips_the_probe_in_dry_run(pg, locks, tmp_path, monkeypatch):
    monkeypatch.setattr("ipos.alerts.sender.requests.post", Http([200, 200]))
    ctx, _ = make_ctx(tmp_path, token=True)
    ctx.telegram_probe = lambda env: "HTTP 401 (token rejected or revoked)"
    rec = ops.run_startup(ctx, pg, locks, at(2026, 12, 9, 13, 30))
    assert "F-DIGEST-02" in rec.failure_ids
    text = pg.execute("SELECT text FROM events WHERE subject_id = 'F-DIGEST-02:getMe'").fetchone()[0]
    assert "getMe" in text and "401" in text

    ctx2, _ = make_ctx(tmp_path / "dry")  # no token: dry run, the probe must not run
    calls = []
    ctx2.telegram_probe = lambda env: calls.append(1) or "x"
    ops.run_startup(ctx2, pg, locks, at(2026, 12, 9, 14, 30))
    assert calls == []


# --- F20 outbox retention ------------------------------------------------------------------------------------------------
def test_outbox_keeps_the_newest_5000_lines(tmp_path):
    path = tmp_path / "telegram-outbox.jsonl"
    path.write_text("".join(json.dumps({"i": i}) + "\n" for i in range(5000)), encoding="utf-8")
    part = dg.Part("hello", ("e1",), ("SYSTEM",))
    dg.write_outbox([part, part, part], datetime(2026, 12, 9, 12, tzinfo=UTC), path)
    lines_ = path.read_text(encoding="utf-8").splitlines()
    assert len(lines_) == dg.OUTBOX_KEEP == 5000
    assert json.loads(lines_[0]) == {"i": 3} and json.loads(lines_[-1])["part"] == 3  # oldest three dropped
    assert not (tmp_path / "telegram-outbox.jsonl.tmp").exists()
    assert dg.trim_outbox(path) == 0 and dg.trim_outbox(tmp_path / "missing") == 0


# --- F08 TickView guards --------------------------------------------------------------------------------------------------
def test_renamed_source_label_keeps_the_snapshot_instead_of_removing_every_line(tv):
    d, conn = tv
    add_drawing(conn, 1, "NVDA", "hline", [{"time": 1_765_000_000, "price": 190.0}])
    add_drawing(conn, 2, "SAP.DE", "hline", [{"time": 1_765_000_000, "price": 150.0}])
    _, diff = lines.run_lines(d, UNIV, {}, FIXTURE_NOW)
    previous = snapshot(diff)
    assert len(previous) == 2
    conn.execute("UPDATE drawings SET source = 'yahoo2'")
    conn.commit()
    res, diff2 = lines.run_lines(d, UNIV, previous, FIXTURE_NOW)
    assert diff2.keep_snapshot and diff2.removed_ids == [] and res.failure_ids == ["F-LINES-05"]
    assert res.status == "DEGRADED" and "2 active lines kept" in res.findings[0].text
    # negative control: one valid universe drawing remains, so the other line's removal is reported as before
    conn.execute("DELETE FROM drawings WHERE id = 2")
    conn.execute("UPDATE drawings SET source = 'yahoo', symbol = 'NVDA' WHERE id = 1")
    conn.commit()
    res3, diff3 = lines.run_lines(d, UNIV, previous, FIXTURE_NOW)
    assert not diff3.keep_snapshot and len(diff3.removed_ids) == 1 and res3.failure_ids == ["F-LINES-03"]


@pytest.mark.parametrize("options,why", [
    ("not json{", "not valid JSON"),
    ("[1, 2]", "not a JSON object"),
    (json.dumps({"levels": "0.5"}), "levels is not a list"),
    (json.dumps({"levels": [{"visible": True}]}), "no numeric value"),
    (json.dumps({"levels": [0.5]}), "not an object"),
])
def test_unreadable_fib_options_skip_the_drawing_instead_of_default_levels(tv, options, why):
    d, conn = tv
    conn.execute("INSERT INTO drawings (id, source, symbol, timeframe, kind, points, layout, options) "
                 "VALUES (7, 'yahoo', 'NVDA', '1D', 'fib', ?, 'x', ?)", (json.dumps(BTC), options))
    conn.commit()
    res, diff = lines.run_lines(d, UNIV, {}, FIXTURE_NOW)
    assert diff.upserts == [] and res.failure_ids == ["F-LINES-06"]
    assert "options unreadable" in res.findings[0].text and why in res.findings[0].text


def test_a_valid_fib_and_a_null_options_row_still_work(tv):
    d, conn = tv
    add_raw(conn, 1, "yahoo", "NVDA", "fib", BTC, "1D", row7_options())
    add_raw(conn, 2, "yahoo", "NVDA", "fib", BTC, "1D", None)  # NULL options -> default levels (RL-18)
    res, diff = lines.run_lines(d, UNIV, {}, FIXTURE_NOW)
    assert res.failure_ids == [] and len(diff.upserts) == 7 + 7


def _pinned_tickview_schema() -> str:
    """The drawings CREATE TABLE, its index and the drawings migrations, taken from the pinned TickView text."""
    text = PINNED.read_text(encoding="utf-8")
    code = "\n".join(re.sub(r"^\d+: ?", "", ln) for ln in text.splitlines() if re.match(r"^\d+:", ln))
    create = re.search(r"CREATE TABLE IF NOT EXISTS drawings \(.*?\n\);", code, re.S).group(0)
    index = re.search(r"CREATE INDEX IF NOT EXISTS idx_drawings\n\s+ON drawings \([^)]*\);", code).group(0)
    alters = re.findall(r"^ALTER TABLE drawings ADD COLUMN [^;]+;$", code, re.M)
    layout_idx = re.search(r"^CREATE INDEX IF NOT EXISTS idx_drawings_layout ON drawings \(layout\);$", code, re.M).group(0)
    assert len(alters) == 4  # color, text, options, layout
    return "\n".join([create, index, *alters, layout_idx])


def test_contract_pinned_tickview_schema_satisfies_check_schema_and_matches_the_test_copy(tmp_path):
    """F08: the schema is built from the pinned `cache.py` text (commit 8056c2f), not from a hand copy."""
    assert lines.TICKVIEW_COMMIT[:7] == "8056c2f" and "8056c2f193ebdf" in PINNED.read_text(encoding="utf-8")
    pinned = tmp_path / "pinned"
    pinned.mkdir()
    conn = sqlite3.connect(pinned / "tickview.db")
    conn.executescript(_pinned_tickview_schema())
    conn.execute(f"PRAGMA user_version={lines.EXPECTED_USER_VERSION}")  # cache.py:282 (E1 V1 C02; not in the excerpt)
    conn.execute("INSERT INTO drawings (source, symbol, timeframe, kind, points, layout) VALUES "
                 "('yahoo', 'NVDA', '1D', 'hline', ?, 'a')", (json.dumps([{"time": 1_765_000_000, "price": 190.0}]),))
    conn.commit()
    conn.close()
    ro = lines.open_ro(pinned)
    cols = lines.check_schema(ro)  # raises F-LINES-02 when a required column is missing
    ro.close()
    assert set(cols) == {"id", "source", "symbol", "timeframe", "kind", "points", "color", "text", "options", "layout"}
    assert set(cols) == set(lines.REQUIRED_COLUMNS) | set(lines.OPTIONAL_COLUMNS)
    res, diff = lines.run_lines(pinned, UNIV, {}, FIXTURE_NOW)
    assert res.status == "OK" and len(diff.upserts) == 1
    # the hand-copied test schema must equal the pinned one, column for column
    hand = sqlite3.connect(":memory:")
    hand.executescript(DRAWINGS_BASE + DRAWINGS_LAYOUT)
    ref = sqlite3.connect(":memory:")
    ref.executescript(_pinned_tickview_schema())
    info = lambda c: [r[1:] for r in c.execute("PRAGMA table_info(drawings)")]  # noqa: E731
    assert info(hand) == info(ref)


# --- F09 LINEEVAL per-symbol isolation ---------------------------------------------------------------------------------
def test_one_failing_symbol_does_not_starve_the_others(pg, daily, hourly, monkeypatch):
    from ipos.alerts import lines as lines_mod

    for sym in ("NVDA", "SAP.DE"):
        price.upsert_bars(pg, daily[sym])
        price.upsert_bars(pg, hourly[sym])
    lns = [mk_line(1, "NVDA", "hline", (datetime(2026, 12, 1, tzinfo=UTC), 180.0)),
           mk_line(2, "SAP.DE", "hline", (datetime(2026, 12, 1, tzinfo=UTC), 150.0))]
    lines_mod.save_snapshot(pg, lines_mod.SnapshotDiff(upserts=lns), lns[0].read_at)
    real = le.evaluate_line

    def flaky(line, *a, **k):
        if line.symbol == "NVDA":
            raise ZeroDivisionError("synthetic engine fault")
        return real(line, *a, **k)

    monkeypatch.setattr(le, "evaluate_line", flaky)
    res = le.run_lineeval(pg, [ENTRY["NVDA"], ENTRY["SAP.DE"]], FIXTURE_NOW, uuid4())
    assert "F-LINEEVAL-06" in res.failure_ids and "NVDA" in res.skipped
    assert 2 in res.evaluated  # SAP.DE sorts after NVDA and was still evaluated
    assert any("ZeroDivisionError" in f.text for f in res.findings if f.failure_id == "F-LINEEVAL-06")
    assert res.status == "DEGRADED"
