"""TRACK wave 1 (indicator-and-macro-tracking.md section 11, W1): T-TRACK-01, 02, 03, 05, 14 (daily job), T-TRACK-11
(INDICATORS digest section, cap), the schema widening, F-TRACK-01 and the forced-change dry-run digest.

Prices are REAL Yahoo `1d` downloads of the nine non-covered indicator symbols (tests/fixtures/alerts/ind_*_1d.csv,
2024-12-02 to 2026-12-10, fetched 2026-12-10); a fake `yf_download` serves them cut at the run's `now`. The registry and
both universe files are the real ones. Postgres is the real engine in a throwaway schema (conftest `pg`)."""

from __future__ import annotations

import copy
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import psycopg
import pytest
import yaml

from ipos.alerts import digest as dg
from ipos.alerts import events as ev
from ipos.alerts import migrate, ops, price, track
from ipos.alerts.config import DEFAULT_UNIVERSE_PATH, load_universe
from ipos.alerts.models import StepResult
from tests.alerts.conftest import FIX
from tests.alerts.test_ops import at, make_ctx  # noqa: F401

UTC = timezone.utc
WATCH = [e.symbol for e in load_universe(DEFAULT_UNIVERSE_PATH).entries]  # the owner's universe: has ^GDAXI, no ^GSPC
NINE = ["^GSPC", "^NDX", "^RUT", "GC=F", "HG=F", "CL=F", "^VIX", "EURUSD=X", "^TNX"]
T1 = datetime(2026, 11, 16, 6, 0, tzinfo=UTC)  # first run: states are seeded
T2 = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)  # a later run: some states change


def _frame() -> pd.DataFrame:
    d = {s: pd.read_csv(FIX / f"ind_{s.replace('^', '').replace('=', '_')}_1d.csv", index_col=0, parse_dates=True)
         for s in NINE}
    return pd.concat(d, axis=1, sort=True)


FRAME = _frame()


class FakeYahoo:
    """`yf.download` stand-in over the real fixture frame, cut at `now` (no row after the run date)."""

    def __init__(self, now: datetime, last_rows: int | None = None):
        self.now, self.calls, self.last_rows = now, [], last_rows

    def __call__(self, symbols, **kw):
        self.calls.append((list(symbols), kw["interval"]))
        out = FRAME[list(symbols)]
        out = out[out.index.date <= self.now.date()]
        if kw.get("start") is not None:
            out = out[out.index >= pd.Timestamp(kw["start"]).tz_localize(None)]
        return out.iloc[-self.last_rows:] if self.last_rows else out


def run_track(conn, now, watch=WATCH, **kw):
    yf = kw.pop("yf", None) or FakeYahoo(now)
    return track.run_track(conn, watch, now, uuid4(), env={}, yf_download=yf, **kw), yf


def count(conn, sql, *a):
    return conn.execute(sql, a).fetchone()[0]


# --- loader (T-TRACK-01, T-TRACK-02) ---------------------------------------------------------------------------------------
def load(watch=WATCH):
    return track.load_indicators(track.DEFAULT_INDICATOR_UNIVERSE_PATH, track.DEFAULT_REGISTRY_PATH, watch)


def test_t_track_01_the_real_files_give_22_entries_dax_covered_and_156_rule_rows():
    inds = load()
    assert len(inds) == 22 and [e.series_id for e in inds if e.covered] == ["DAX"]
    assert {e.series_id: (e.state_key, e.family) for e in inds if e.series_id in ("SPX", "DAX", "T10Y2Y")} == {
        "SPX": ("^GSPC", "INDICATOR_RULE"), "DAX": ("^GDAXI", "SYMBOL_RULE"), "T10Y2Y": ("ind:T10Y2Y", "INDICATOR_RULE")}
    new = {e.series_id: len(track.applicable_rules(e)) for e in inds if not e.covered}
    groups = {"price": ["SPX", "NDX", "RUT", "GOLD", "COPPER", "WTI"], "level": ["VIXCLS", "EURUSD", "US10Y_STOOQ"],
              "spread": ["T10Y2Y", "T10Y3M", "HY_OAS", "IG_OAS"], "rate": ["DGS10", "DFF", "DTWEXBGS"]}
    assert [new[s] for s in groups["price"]] == [11] * 6 and [new[s] for s in groups["level"]] == [10] * 3
    assert [new[s] for s in groups["spread"]] == [5] * 4 and [new[s] for s in groups["rate"]] == [6] * 3
    assert all(new[s] == 0 for s in ("NFCI", "WALCL", "WRESBAL", "ICSA", "UMCSENT"))  # W and M: no technical rule
    assert sum(new.values()) == 134 and sum(new.values()) + len(inds) == 156  # 134 technical + IND-SCORE-BAND for all 22
    assert track.applicable_rules(next(e for e in inds if e.series_id == "DAX"))  # covered keeps its 13 elsewhere


def test_the_needs_tags_exclude_volume_and_market_rules_for_every_indicator():
    spx = next(e for e in load() if e.series_id == "SPX")
    wide = track.applicable_rules(spx, rule_set=track.RULE_IDS_ALL)
    assert not {"RULE-LIQ-ADTV", "RULE-VOL-BREAKOUT", "RULE-VOL-IMPULSE", "RULE-MKT-REGIME", "RULE-LIQ-PRICE"} & set(wide)
    assert "RULE-TREND-STRUCT" in wide  # ohlc rules of later waves apply through the tag with no other change
    assert set(track.INDICATOR_RULE_SET) <= set(track.RULE_IDS_ALL)


def _write(tmp_path, data) -> Path:
    p = tmp_path / "u.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def _universe():
    return copy.deepcopy(yaml.safe_load(track.DEFAULT_INDICATOR_UNIVERSE_PATH.read_text(encoding="utf-8")))


def test_t_track_01_negative_a_missing_row_an_extra_row_and_an_unknown_key_abort_with_f_track_01(tmp_path):
    d = _universe()
    d["indicators"] = [r for r in d["indicators"] if r["series_id"] != "WTI"]
    with pytest.raises(track.TrackConfigError, match="registry series without a row: WTI") as e:
        track.load_indicators(_write(tmp_path, d), track.DEFAULT_REGISTRY_PATH, WATCH)
    assert e.value.failure_id == "F-TRACK-01"
    d = _universe()
    d["indicators"].append(dict(d["indicators"][0], series_id="NOPE"))
    with pytest.raises(track.TrackConfigError, match="rows without a registry series: NOPE"):
        track.load_indicators(_write(tmp_path, d), track.DEFAULT_REGISTRY_PATH, WATCH)
    d = _universe()
    d["indicators"][0]["name"] = "copied from the registry"  # R-TRACK-02: derived fields are never written here
    with pytest.raises(track.TrackConfigError, match="keys must be exactly"):
        track.load_indicators(_write(tmp_path, d), track.DEFAULT_REGISTRY_PATH, WATCH)
    d = _universe()
    d["indicators"][0]["calendar"] = None  # a Yahoo-fed series needs a calendar
    with pytest.raises(track.TrackConfigError, match="Yahoo-fed"):
        track.load_indicators(_write(tmp_path, d), track.DEFAULT_REGISTRY_PATH, WATCH)


def test_t_track_02_a_symbol_in_the_watch_universe_is_covered_and_neither_fetched_nor_evaluated(pg):
    assert next(e for e in load(WATCH + ["^GSPC"]) if e.series_id == "SPX").covered
    assert not next(e for e in load(WATCH) if e.series_id == "SPX").covered  # negative control: without ^GSPC it is tracked
    res, yf = run_track(pg, T1, WATCH + ["^GSPC"])
    assert "^GSPC" not in [s for batch, _ in yf.calls for s in batch]
    assert count(pg, "SELECT count(*) FROM rule_state WHERE symbol = '^GSPC'") == 0
    assert count(pg, "SELECT count(*) FROM rule_state") == 85  # 96 - the 11 rows of SPX; DAX adds none
    assert count(pg, "SELECT count(*) FROM rule_state WHERE symbol = '^GDAXI'") == 0


# --- one run (done-when 1 to 3, T-TRACK-03, T-TRACK-05) -----------------------------------------------------------------------------
def test_t_track_03_one_batched_1d_call_no_1h_call_and_the_watch_universe_is_untouched(pg):
    watch = list(WATCH)
    res, yf = run_track(pg, T1, watch)
    assert yf.calls and {iv for _, iv in yf.calls} == {"1d"}  # no 1h call
    assert len(yf.calls) == 1 and sorted(yf.calls[0][0]) == sorted(NINE)  # one batched call, the nine non-covered symbols
    assert count(pg, "SELECT count(*) FROM bars WHERE \"interval\" = '1h'") == 0
    assert watch == WATCH and set(NINE).isdisjoint(WATCH)  # R-TRACK-06: nothing joined ctx.entries


def test_done_when_2_and_3_the_first_run_seeds_96_states_with_0_events_and_a_second_run_adds_nothing(pg):
    res, _ = run_track(pg, T1)
    assert res.step == "INDICATORS" and res.rows == 96 and len(res.seeded) == 96 and res.inserted == 0
    assert count(pg, "SELECT count(*) FROM rule_state") == 96 and count(pg, "SELECT count(*) FROM events") == 0
    per = dict(pg.execute("SELECT symbol, count(*) FROM rule_state GROUP BY 1").fetchall())
    assert sorted(per) == sorted(NINE) and sorted(per.values()) == [10, 10, 10, 11, 11, 11, 11, 11, 11]  # 66 + 30
    assert all(n >= 300 for (n,) in pg.execute("SELECT count(*) FROM bars WHERE \"interval\" = '1d' GROUP BY symbol"))
    res2, _ = run_track(pg, T1)
    assert res2.rows == 0 and res2.inserted == 0 and res2.seeded == []
    assert count(pg, "SELECT count(*) FROM rule_state") == 96 and count(pg, "SELECT count(*) FROM events") == 0


def test_t_track_05_one_real_state_change_gives_one_indicator_rule_event_and_a_rerun_adds_none(pg):
    run_track(pg, T1)
    res, _ = run_track(pg, T2)
    rows = pg.execute("SELECT family, symbol, subject_id, state_from, state_to, text, context, source_ref FROM events "
                      "WHERE symbol = 'EURUSD=X' AND subject_id = 'RULE-SYM-OVERLAP'").fetchall()
    assert len(rows) == 1  # the one weekly-overlap change of the EURUSD fixture between the two runs
    fam, sym, rule, old, new, text, ctx, ref = rows[0]
    assert (fam, old, new, ref) == ("INDICATOR_RULE", "MID", "LOW", "rules:RULE-SYM-OVERLAP")
    assert ctx["series_id"] == "EURUSD" and text.startswith("RULE-SYM-OVERLAP EURUSD=X: weekly overlap index")
    assert {r[0] for r in pg.execute("SELECT DISTINCT family FROM events").fetchall()} == {"INDICATOR_RULE"}  # no SYMBOL_RULE
    before = (count(pg, "SELECT count(*) FROM events"), count(pg, "SELECT count(*) FROM rule_state"))
    assert before[0] == res.inserted > 0
    again, _ = run_track(pg, T2)
    assert again.rows == 0 and again.inserted == 0
    assert (count(pg, "SELECT count(*) FROM events"), count(pg, "SELECT count(*) FROM rule_state")) == before


def test_t_track_05_negative_199_sessions_of_history_give_no_state_and_no_event(pg):
    res, _ = run_track(pg, T2, yf=FakeYahoo(T2, last_rows=199))
    assert count(pg, "SELECT count(*) FROM rule_state") == 0 and count(pg, "SELECT count(*) FROM events") == 0
    assert "F-RULES-01" in res.failure_ids and "F-PRICE-07" in res.failure_ids and res.status == "DEGRADED"


def test_an_invalid_indicator_universe_aborts_the_step_before_any_fetch(pg, tmp_path):
    d = _universe()
    d["indicators"] = d["indicators"][:-1]
    yf = FakeYahoo(T1)
    res = track.run_track(pg, WATCH, T1, uuid4(), env={}, yf_download=yf, universe_file=_write(tmp_path, d))
    assert res.status == "FAILED" and res.failure_ids == ["F-TRACK-01"] and "UMCSENT" in res.findings[0].text
    assert yf.calls == [] and count(pg, "SELECT count(*) FROM bars") == 0 and count(pg, "SELECT count(*) FROM rule_state") == 0


def test_a_failed_download_keeps_the_stored_states_and_reports_the_symbols(pg):
    run_track(pg, T1)
    states = pg.execute("SELECT symbol, rule_id, state FROM rule_state ORDER BY 1, 2").fetchall()
    res = track.run_track(pg, WATCH, T2, uuid4(), env={}, yf_download=lambda *a, **k: None)  # yfinance returned nothing
    assert "F-PRICE-01" in res.failure_ids and sorted(res.failed) == sorted(NINE) and res.status == "DEGRADED"
    assert pg.execute("SELECT symbol, rule_id, state FROM rule_state ORDER BY 1, 2").fetchall() == states
    assert count(pg, "SELECT count(*) FROM events") == 0


# --- the daily job in OPS (T-TRACK-14, runs.job CHECK) -------------------------------------------------------------------------------
def test_t_track_14_next_job_lists_a_daily_job_at_0705_berlin_on_saturday_and_sunday():
    sat, sun = datetime(2026, 12, 12, 0, 0, tzinfo=ops.BERLIN), datetime(2026, 12, 13, 0, 0, tzinfo=ops.BERLIN)
    for day in (sat, sun):
        t, kind = ops.next_job(day.astimezone(UTC))
        assert kind in ("daily", "hourly")
        assert t <= day.replace(hour=7, minute=5).astimezone(UTC)
        assert ops.next_daily(day.astimezone(UTC)) == day.replace(hour=7, minute=5).astimezone(UTC)
        assert ops.next_daily(day.astimezone(UTC)).astimezone(ops.BERLIN).strftime("%a %H:%M") == day.strftime("%a") + " 07:05"
    after = datetime(2026, 12, 12, 7, 5, tzinfo=ops.BERLIN).astimezone(UTC)
    assert ops.next_daily(after) == datetime(2026, 12, 13, 7, 5, tzinfo=ops.BERLIN).astimezone(UTC)  # DST-safe, daily
    summer = datetime(2027, 7, 3, 3, 0, tzinfo=UTC)  # Saturday in CEST: 07:05 Berlin is 05:05Z
    assert ops.next_daily(summer) == datetime(2027, 7, 3, 5, 5, tzinfo=UTC)
    assert ops.next_job(datetime(2026, 12, 12, 5, 30, tzinfo=UTC)) == (datetime(2026, 12, 12, 6, 5, tzinfo=UTC), "daily")


def test_a_daily_run_records_job_daily_runs_indicators_and_leaves_ctx_entries_alone(pg, locks, tmp_path):
    ctx, _ = make_ctx(tmp_path)
    before = list(ctx.entries)
    ctx.steps.track = lambda conn, entries, now, run_id: track.run_track(
        conn, [e.symbol for e in entries], now, run_id, {}, FakeYahoo(now))
    rec = ops.run_daily(ctx, pg, locks, T2, T2)
    job, state, fails, done, steps = pg.execute("SELECT job, terminal_state, failure_ids, finished_at IS NOT NULL, "
                                                "step_results FROM runs").fetchone()
    assert job == "daily" and done and steps["INDICATORS"] in ("OK", "DEGRADED") and ctx.entries == before
    assert count(pg, "SELECT count(*) FROM rule_state") == 96
    assert rec is not None and not set(NINE) & {e.symbol for e in ctx.entries}  # R-TRACK-06
    assert ops.run_daily(ctx, pg, locks, T2, T2) is None  # one run per slot (migration 0003 key covers the new job)


def test_a_raising_track_step_is_failed_and_the_daily_run_goes_on(pg, locks, tmp_path):
    ctx, _ = make_ctx(tmp_path)

    def boom(*a):
        raise RuntimeError("track exploded")

    ctx.steps.track = boom
    rec = ops.run_daily(ctx, pg, locks, T2, T2)
    assert "F-OPS-09" in rec.failure_ids
    assert pg.execute("SELECT step_results->>'INDICATORS' FROM runs").fetchone()[0] == "FAILED"


# --- schema widening (migration 0004) and the event contract ------------------------------------------------------------------------
def _event(family, symbol, **kw):
    ctx = kw.pop("context", {})
    return ev.Event(family, symbol, kw.pop("subject", "RULE-MA200"), "POSITIVE", "NEGATIVE", T2, None, None,
                    kw.pop("text", "x"), "rules:RULE-MA200", uuid4(), T2.date(), ctx)


def test_events_accept_the_two_new_families_and_refuse_a_symbol_mismatch(pg):
    pg.execute("INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, run_id) "
               "VALUES (%s, 'INDICATOR_RULE', '^GSPC', 'RULE-MA200', 'NEGATIVE', now(), 't', 'r', gen_random_uuid())", ("1" * 64,))
    pg.execute("INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, run_id) "
               "VALUES (%s, 'MACRO_RULE', NULL, 'R020', 'FIRED', now(), 't', 'r', gen_random_uuid())", ("2" * 64,))
    for fam, sym in (("MACRO_RULE", "^GSPC"), ("INDICATOR_RULE", None), ("SYMBOL_RULE", None), ("SYSTEM", "^GSPC")):
        with pytest.raises(psycopg.errors.CheckViolation):
            pg.execute("INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, "
                       "run_id) VALUES (%s, %s, %s, 's', 'x', now(), 't', 'r', gen_random_uuid())", ("3" * 64, fam, sym))
    with pytest.raises(psycopg.errors.CheckViolation):
        pg.execute("INSERT INTO events (event_id, family, symbol, subject_id, state_to, observed_at, text, source_ref, run_id) "
                   "VALUES (%s, 'BOGUS', NULL, 's', 'x', now(), 't', 'r', gen_random_uuid())", ("4" * 64,))


def test_runs_accept_the_daily_job_and_refuse_an_unknown_one(pg):
    pg.execute("INSERT INTO runs (run_id, job, scheduled_for, started_at, terminal_state) VALUES (gen_random_uuid(), 'daily', "
               "now(), now(), 'RUNNING')")
    with pytest.raises(psycopg.errors.CheckViolation):
        pg.execute("INSERT INTO runs (run_id, job, started_at, terminal_state) VALUES (gen_random_uuid(), 'weekly', now(), "
                   "'RUNNING')")


def test_event_validation_follows_the_family_table(pg):
    ev.validate(_event("INDICATOR_RULE", "^GSPC", context={"close": 1.0, "series_id": "SPX", "score": 70.0}))
    ev.validate(_event("MACRO_RULE", None, subject="R020", context={"rulebook": "x", "severity": "high"}))
    for bad in (_event("MACRO_RULE", "^GSPC"), _event("INDICATOR_RULE", None),
                _event("INDICATOR_RULE", "^GSPC", context={"cash": 1}), _event("MACRO_RULE", None, context={"close": 1})):
        with pytest.raises(ev.EventError):
            ev.validate(bad)
    assert ev.make_event_id("INDICATOR_RULE", "^GSPC", "RULE-MA200", "NEGATIVE", date(2026, 12, 9))  # dedupe key unchanged


def test_ind_score_band_is_a_valid_rule_state_id_and_an_unknown_id_is_still_refused(pg):
    from ipos.alerts.rules import RuleState, save_rule_state
    st = RuleState("ind:T10Y2Y", "IND-SCORE-BAND", "NEUTRAL", date(2026, 12, 4), date(2026, 12, 4), {}, T2, uuid4())
    save_rule_state(pg, st)
    assert count(pg, "SELECT count(*) FROM rule_state WHERE symbol = 'ind:T10Y2Y'") == 1
    with pytest.raises(ValueError, match="not in the catalogue"):
        save_rule_state(pg, RuleState("x", "RULE-NOPE", "A", date(2026, 12, 4), date(2026, 12, 4), {}, T2, uuid4()))


# --- digest (T-TRACK-11, done-when 4) -----------------------------------------------------------------------------------------------------
NOW = datetime(2026, 12, 10, 6, 30, tzinfo=UTC)


def _ind_row(i, series="SPX", at_=NOW - timedelta(minutes=30)):
    return {"event_id": f"{i:064x}", "family": "INDICATOR_RULE", "symbol": "^GSPC", "text": f"change {i}",
            "observed_at": at_ - timedelta(seconds=i), "digest_id": None, "context": {"series_id": series}}


def test_t_track_11_forty_events_render_one_section_of_12_lines_and_a_surplus_line_and_all_are_marked_sent(pg):
    ids = []
    for i in range(40):
        e = ev.Event("INDICATOR_RULE", "^GSPC", f"RULE-{i:02d}", "A", "B", NOW - timedelta(minutes=30), None, None,
                     f"change {i}", f"rules:{i}", uuid4(), NOW.date(), {"series_id": "SPX"})
        ev.insert_events(pg, [e])
        ids.append(ev.make_event_id(e.family, e.symbol, e.subject_id, e.state_to, e.session_date))
    sent = []
    res = dg.send_digest(pg, uuid4(), NOW, {"TELEGRAM_BOT_TOKEN": "123456:PLACEHOLDER", "TELEGRAM_CHAT_ID": "1"},
                         sender=lambda text, *a: sent.append(text), sleep=lambda s: None)
    assert res.status == "SENT" and res.parts_sent == len(sent) == 1
    text = sent[0]
    assert text.count("INDICATORS (40)") == 1 and text.count("\nSPX\n") == 1
    assert len(re.findall(r"^- change \d+", text, re.M)) == 12 and "+28 more changes (see dashboard)" in text
    assert count(pg, "SELECT count(*) FROM events WHERE digest_id IS NOT NULL") == 40  # the surplus is marked sent too
    assert count(pg, "SELECT count(*) FROM events WHERE digest_id IS NULL") == 0 and len(ids) == 40


def test_t_track_11_negative_five_events_have_no_overflow_line():
    parts, _ = dg.render_parts([_ind_row(i) for i in range(5)], NOW)
    assert len(parts) == 1 and "more changes" not in parts[0].text and "INDICATORS (5)" in parts[0].text


def test_the_indicators_section_follows_symbol_rules_and_each_block_is_headed_by_series_id():
    rows = [_ind_row(1, "VIXCLS"), _ind_row(2, "SPX"), _ind_row(3, "SPX"),
            {"event_id": "a" * 64, "family": "SYMBOL_RULE", "symbol": "NVDA", "text": "NVDA closed below MA200",
             "observed_at": NOW - timedelta(minutes=10), "digest_id": None, "context": {}}]
    parts, _ = dg.render_parts(rows, NOW)
    text = parts[0].text
    assert text.index("SYMBOL RULES (1)") < text.index("INDICATORS (3)")
    lines = text.splitlines()
    assert lines.index("SPX") < lines.index("VIXCLS") and "^GSPC" not in lines  # heading = series_id, A to Z
    assert text.count("- change") == 3


def test_done_when_4_a_forced_state_change_shows_an_indicators_block_in_the_dry_run_digest(pg, tmp_path):
    run_track(pg, T2)  # seed on today's data: 96 states, 0 events
    assert count(pg, "SELECT count(*) FROM events") == 0
    # force a change: flip the stored MA200 state of ^GSPC and move its cursor one session back; the next run re-evaluates
    # that session on the real bars and finds the opposite state
    pg.execute("UPDATE rule_state SET state = CASE state WHEN 'POSITIVE' THEN 'NEGATIVE' ELSE 'POSITIVE' END, "
               "last_session_date = last_session_date - 1 WHERE symbol = '^GSPC' AND rule_id = 'RULE-MA200'")
    res, _ = run_track(pg, T2 + timedelta(days=1), yf=FakeYahoo(T2))
    assert res.inserted == 1 and [t[:2] for t in res.transitions] == [("^GSPC", "RULE-MA200")]
    d = dg.send_digest(pg, uuid4(), T2 + timedelta(days=1), {"TELEGRAM_BOT_TOKEN": ""}, dryrun_dir=tmp_path / "dry")
    assert d.status == "DRY_RUN" and d.dry_run_written
    body = Path(d.dry_run_path).read_text(encoding="utf-8")
    assert "INDICATORS (1)" in body and "\nSPX\n" in body and "MA200 filter" in body
    assert "SYMBOL RULES" not in body and "^GSPC" not in body.split("INDICATORS (1)")[1].splitlines()[1]
    print("\n" + body)


# --- the container ships what TRACK reads -----------------------------------------------------------------------------------------------
def test_the_image_and_compose_carry_the_registry_and_the_indicator_universe():
    root = Path(__file__).resolve().parents[2]
    dockerfile = (root / "deploy/chart-alerts/ipos-watch/Dockerfile").read_text(encoding="utf-8")
    ignore = (root / "deploy/chart-alerts/ipos-watch/Dockerfile.dockerignore").read_text(encoding="utf-8")
    compose = (root / "deploy/chart-alerts/compose.yaml").read_text(encoding="utf-8")
    for name in ("registry.yaml", "indicator_universe.yaml"):
        assert f"configs/{name}" in dockerfile and f"!configs/{name}" in ignore
        assert f"configs/{name}\n        target: /config/{name}\n        read_only: true" in compose
    assert (root / "configs/registry.yaml").is_file()
