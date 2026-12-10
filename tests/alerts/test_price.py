"""PRICE tests on REAL yfinance samples (fixtures saved 2026-12-09). T-PRICE-01..04 style checks."""

from __future__ import annotations

import logging
import re
from datetime import timezone
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ipos.alerts import price
from ipos.alerts.config import UniverseError, load_universe
from ipos.alerts.models import Bar, UniverseEntry
from tests.alerts.conftest import NOW, SYMS

ENTRIES = [UniverseEntry(s, c, s, False) for s, c in SYMS.items()]
REPO = Path(__file__).resolve().parents[2]


def by_sym(bars):
    out = {}
    for b in bars:
        out.setdefault(b.symbol, []).append(b)
    return out


def test_mixed_us_xetr_1h_batch_is_utc(frame_1h):
    assert str(frame_1h.index.tz) == "Europe/Berlin"  # the real batch carries one common tz
    bars, res = price.collect_bars(ENTRIES, "1h", frame_1h, "", NOW)
    assert res.failed == [] and res.rows == len(bars) > 100
    for b in bars:
        assert b.ts_utc.tzinfo is not None and b.ts_utc.utcoffset().total_seconds() == 0
    g = by_sym(bars)
    # December: XETR opens 09:00 CET = 08:00 UTC; NYSE/Nasdaq opens 09:30 EST = 14:30 UTC.
    assert {b.ts_utc.strftime("%H:%M") for b in g["SAP.DE"]} >= {"08:00", "15:00"}
    assert min(b.ts_utc.strftime("%H:%M") for b in g["SAP.DE"]) == "08:00"
    assert min(b.ts_utc.strftime("%H:%M") for b in g["NVDA"]) == "14:30"
    # negative control: the frame's wall-clock is Berlin, one hour off UTC (NVDA open shows as 15:30)
    nv_wall = frame_1h["NVDA"].dropna(how="all").index
    assert min(t.strftime("%H:%M") for t in nv_wall) == "15:30"
    # timestamps match the source instants exactly (no shift)
    src = {pd.Timestamp(t).tz_convert("UTC").to_pydatetime() for t in frame_1h["NVDA"].dropna(how="all").index}
    assert {b.ts_utc for b in g["NVDA"]} == src


def test_session_date_from_calendar(frame_1h, frame_1d):
    bars, _ = price.collect_bars(ENTRIES, "1h", frame_1h, "", NOW)
    ny = {b.session_date for b in bars if b.symbol == "NVDA"}
    for b in bars:
        cal = price.calendar(dict((e.symbol, e.calendar) for e in ENTRIES)[b.symbol])
        assert cal.is_session(pd.Timestamp(b.session_date))
        local = pd.Timestamp(b.ts_utc).tz_convert(str(cal.tz)).date()
        assert b.session_date == local
    assert len(ny) >= 4
    # 1d: ts_utc is 00:00 UTC of the session date (R-PRICE-10), complete only after the close
    d, res = price.collect_bars(ENTRIES, "1d", frame_1d, "", NOW)
    assert res.failed == []
    for b in d:
        assert b.ts_utc.hour == b.ts_utc.minute == 0 and b.ts_utc.date() == b.session_date
    nv = sorted((b for b in d if b.symbol == "NVDA"), key=lambda b: b.ts_utc)
    assert nv[-1].session_date.isoformat() == "2026-12-09" and nv[-1].complete is False
    assert all(b.complete for b in nv[:-1])
    assert len(nv) >= 300


def test_forming_bar_flag_flips_after_close(frame_1h):
    bars, _ = price.collect_bars(ENTRIES, "1h", frame_1h, "", NOW)
    nv = sorted(by_sym(bars)["NVDA"], key=lambda b: b.ts_utc)
    assert nv[-1].ts_utc.strftime("%H:%M") == "17:30" and nv[-1].complete is False
    assert all(b.complete for b in nv[:-1])
    later = NOW.replace(hour=22)
    bars2, _ = price.collect_bars(ENTRIES, "1h", frame_1h, "", later)
    assert all(b.complete for b in bars2 if b.symbol == "NVDA")  # never false after the session end


def test_all_nan_symbol_is_failure_not_filled(frame_1h):
    f = frame_1h.copy()
    f.loc[:, "SAP.DE"] = float("nan")
    bars, res = price.collect_bars(ENTRIES, "1h", f, "", NOW)
    assert res.failed == ["SAP.DE"] and "F-PRICE-02" in res.failure_ids
    assert "SAP.DE" not in {b.symbol for b in bars}  # nothing invented or forward-filled
    assert {"NVDA", "^GDAXI"} <= set(res.updated) and res.status == "DEGRADED"
    # negative control: all symbols present -> empty failed list
    _, ok = price.collect_bars(ENTRIES, "1h", frame_1h, "", NOW)
    assert ok.failed == [] and ok.status == "OK"


def test_missing_symbol_and_partial_rows(frame_1h):
    f = frame_1h.drop(columns="SAP.DE", level=0)
    bars, res = price.collect_bars(ENTRIES, "1h", f, "", NOW)
    assert res.failed == ["SAP.DE"] and "F-PRICE-03" in res.failure_ids
    g = frame_1h.copy()
    g.loc[g["NVDA"].dropna().index[3], ("NVDA", "Close")] = float("nan")
    n = len(g["NVDA"].dropna(how="all"))
    bars, res = price.collect_bars(ENTRIES, "1h", g, "", NOW)
    assert len(by_sym(bars)["NVDA"]) == n - 1 and "F-PRICE-03" in res.failure_ids


def test_zero_row_frame_is_failure_with_logger_capture():
    def fake_download(symbols, **kw):  # yfinance on HTTP 429: logs, returns an empty frame
        logging.getLogger("yfinance").error("Too Many Requests. Rate limited. Try after a while.")
        return pd.DataFrame()

    frame, log = price.download_batch(["NVDA", "SAP.DE"], "1h", None, fake_download)
    assert "Rate limited" in log
    bars, res = price.collect_bars(ENTRIES, "1h", frame, log, NOW)
    assert bars == [] and res.status == "FAILED" and res.failure_ids == ["F-PRICE-01"]
    assert sorted(res.failed) == sorted(SYMS)
    assert "Rate limited" in res.findings[0].text
    assert "\n" not in res.findings[0].text


def test_download_exception_is_failure():
    def boom(symbols, **kw):
        raise TimeoutError("read timed out")

    frame, log = price.download_batch(["NVDA"], "1d", None, boom)
    assert frame is None and "TimeoutError" in log
    _, res = price.collect_bars(ENTRIES, "1d", frame, log, NOW)
    assert res.status == "FAILED" and res.failure_ids == ["F-PRICE-01"]


def test_download_call_contract():
    seen = {}

    def spy(symbols, **kw):
        seen.update(kw, symbols=symbols)
        return pd.DataFrame()

    price.download_batch(["NVDA", "SAP.DE"], "1d", None, spy)
    assert seen["auto_adjust"] is False and "session" not in seen  # R-PRICE-03/04
    assert seen["symbols"] == ["NVDA", "SAP.DE"] and seen["interval"] == "1d"


def test_duplicate_timestamp_yields_one_row_per_key(frame_1d):
    f = pd.concat([frame_1d, frame_1d.iloc[[-2]]])
    bars, _ = price.collect_bars(ENTRIES, "1d", f, "", NOW)
    keys = [(b.symbol, b.interval, b.ts_utc) for b in bars]
    assert len(keys) == len(set(keys))


def test_upsert_collapses_duplicates_and_uses_conflict_key(frame_1d):
    class Cur:
        def __init__(self): self.rows = []
        def executemany(self, sql, rows): self.sql, self.rows = sql, list(rows)
        def __enter__(self): return self
        def __exit__(self, *a): return False

    class Tx(Cur): pass

    class Conn:
        def __init__(self): self.cur = Cur()
        def transaction(self): return self.cur
        def cursor(self): return self.cur

    bars, _ = price.collect_bars(ENTRIES, "1d", frame_1d, "", NOW)
    conn = Conn()
    n = price.upsert_bars(conn, bars + bars[:5])
    assert n == len(bars) == len(conn.cur.rows)
    assert 'ON CONFLICT (symbol, "interval", ts_utc) DO UPDATE' in conn.cur.sql


def test_plan_start_window():
    from datetime import datetime, timedelta
    now = datetime(2026, 12, 9, 18, tzinfo=timezone.utc)
    assert price.plan_start("1h", now, None, False) == now - timedelta(days=price.INITIAL_1H_DAYS)
    last = now - timedelta(hours=30)
    assert price.plan_start("1h", now, last, False) == last
    assert price.plan_start("1h", now, now - timedelta(days=900), False) == now - timedelta(days=price.MAX_1H_DAYS)
    assert price.plan_start("1d", now, now, True) == now - timedelta(days=price.BACKFILL_1D_DAYS)


# --- universe (R-PRICE-01/02, DF12) -------------------------------------------------------------
def test_df12_skip_rule_on_real_config():
    path = REPO / "configs" / "alert_universe.yaml"
    u = load_universe(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))["universe"]
    flagged = [r["symbol"] for r in raw if r.get("needs_owner_check") is True]
    active = [r["symbol"] for r in raw if r.get("needs_owner_check") is not True]
    assert [e.symbol for e in u.entries] == active          # order kept, flagged ones excluded
    assert sorted(e.symbol for e in u.skipped) == sorted(flagged)
    assert not {e.symbol for e in u.entries} & {e.symbol for e in u.skipped}
    line = u.skipped_line()
    assert "\n" not in line and all(e.symbol in line for e in u.skipped)  # one SYSTEM line, all skipped


@pytest.mark.parametrize("body", [
    "universe:\n  - {symbol: A, calendar: XXXX, name: A, in_holdings: false}\n",
    "universe:\n  - {symbol: A, calendar: XETR, name: A}\n",
    "universe:\n  - {symbol: A, calendar: XETR, name: A, in_holdings: false, extra: 1}\n",
    "universe:\n  - {symbol: A, calendar: XETR, name: A, in_holdings: false}\n"
    "  - {symbol: A, calendar: XETR, name: A, in_holdings: false}\n",
    "universe: [unclosed\n",
    "nothing: 1\n",
])
def test_invalid_universe_aborts(tmp_path, body):
    p = tmp_path / "u.yaml"
    p.write_text(body)
    with pytest.raises(UniverseError) as ei:
        load_universe(p)
    assert ei.value.failure_id == "F-PRICE-05"


def test_valid_universe_loads(tmp_path):
    p = tmp_path / "u.yaml"
    p.write_text("universe:\n  - {symbol: A, calendar: XETR, name: A, in_holdings: true}\n")
    u = load_universe(p)
    assert u.entries == [UniverseEntry("A", "XETR", "A", True)] and u.skipped_line() is None


# --- schema and db are import-safe and consistent ----------------------------------------------------
def _cols(table: str) -> list[str]:
    sql = (REPO / "ipos" / "alerts" / "migrations" / "0001_init.sql").read_text()
    block = re.search(rf"CREATE TABLE IF NOT EXISTS {table} \((.*?)\n\);", sql, re.S).group(1)
    return [m.group(1).strip('"') for m in re.finditer(r'^\s{4}("?\w+"?)\s', block, re.M)
            if m.group(1) not in ("PRIMARY", "CHECK")]


def test_schema_columns_match_models():
    import dataclasses
    from ipos.alerts.models import Line
    assert _cols("bars") == [f.name for f in dataclasses.fields(Bar)]
    assert _cols("lines") == [f.name for f in dataclasses.fields(Line)]
    sql = "\n".join(f.read_text() for f in sorted((REPO / "ipos" / "alerts" / "migrations").glob("*.sql")))
    assert re.search(r"PRIMARY KEY \(symbol, \"interval\", ts_utc\)", sql)
    code = re.sub(r"--.*", "", sql)  # comments may mention the owner rule
    assert not re.search(r"\b(cash|order|position|quantity|shares_held|in_holdings)\b", code, re.I)


def test_db_module_import_safe_and_env_errors_name_keys_only():
    from ipos.alerts import db
    from ipos.alerts.config import SettingsError, db_settings
    with pytest.raises(SettingsError) as ei:
        db.connect({"DB_HOST": "h", "DB_PASSWORD": "s3cret"})
    assert "DB_PORT" in str(ei.value) and "s3cret" not in str(ei.value)
    s = db_settings({"DB_HOST": "h", "DB_PORT": "5432", "DB_DATABASE": "d", "DB_USERNAME": "u", "DB_PASSWORD": "pw"})
    assert "pw" not in repr(s)


def test_complete_flag_uses_the_data_delay_allowance(frame_1h):  # RL-04
    assert price.DATA_DELAY_ALLOWANCE.total_seconds() == 20 * 60
    def last_flag(now):
        bars, _ = price.collect_bars(ENTRIES, "1h", frame_1h, "", now)
        nv = sorted(by_sym(bars)["NVDA"], key=lambda b: b.ts_utc)
        return [b for b in nv if b.ts_utc.strftime("%H:%M") == "16:30"][-1].complete  # bar ends 17:30

    assert last_flag(NOW.replace(minute=29)) is False  # 17:29: the bar ends 17:30
    assert last_flag(NOW.replace(minute=49)) is False  # 17:49: the bar ended only 19 minutes ago
    assert last_flag(NOW.replace(minute=50)) is True  # 17:50: ended exactly 20 minutes ago


def test_price_calendar_uses_the_explicit_end_of_ops():  # RL-13
    from datetime import datetime, timezone

    from ipos.alerts import ops

    now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    for code in ("XNYS", "XNAS", "XETR"):
        cal = price.calendar(code, now)
        assert cal.last_session >= pd.Timestamp("2027-12-09")  # the library default would end near 2027-12 at import
        assert cal is ops.calendar_for(code, now)  # one end for PRICE, LINEEVAL and OPS
    assert price.calendar_end(now) == datetime(2028, 1, 5).date()  # 2026-12-01 + 400 days
    assert price.calendar("XETR").last_session >= pd.Timestamp.now().normalize() + pd.Timedelta(days=365)
