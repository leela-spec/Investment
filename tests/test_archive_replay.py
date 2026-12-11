"""MA-29: archive replay must not serve seed data as real.

* Change A - replay picks the newest archive file across the whole source
  chain (by pull date in the file name), not the first source that has one.
* Change B - a replay equal to the synthetic seed is stored under a
  ``synthetic@`` vintage and flagged ``seed_replay``; a real replay keeps the
  plain ``<ID>@<as_of>`` vintage.
* Change C - the run status names replayed series outside the known
  FRED-only nine.

Fakes only: tmp_path archives, temp DuckDB files, no network, never the real
``data/archive`` or ``data/warehouse.duckdb``."""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from ipos.config.load import load_registry
from ipos.config.models import RegistryEntry, Source
from ipos.etl import base
from ipos.etl.base import archive_write, run_fallback
from ipos.etl.fixtures import SEED_ANCHOR, frame_equals_seed, generate_series
from ipos.etl.pull import SeriesPullReport, pull_all
from ipos.history.build import DOCUMENTED_PLACEHOLDERS
from ipos.run import FRED_ONLY_NINE, pull_status_detail, replay_summary
from ipos.warehouse.db import connect, init_db

AS_OF = SEED_ANCHOR
NINE = {"DFF", "DTWEXBGS", "HY_OAS", "ICSA", "IG_OAS", "NFCI", "UMCSENT", "WALCL", "WRESBAL"}


@pytest.fixture(autouse=True)
def _isolate_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "ARCHIVE_ROOT", tmp_path / "archive")


def _dead(entry, source, start, end):
    raise ConnectionError("offline")


def _entry(series_id="TST", sources=None):
    return RegistryEntry(
        series_id=series_id, name="test", asset_class="Rates",
        sources=sources or [Source(type="fred", locator="X"),
                            Source(type="ustreasury", locator="Y")],
        higher_is_better=True, scoring_method="percentile", module_id="RatesLiquidity",
    )


def _df(v0):
    return pd.DataFrame({"obs_date": [dt.date(2026, 11, 13), dt.date(2026, 11, 20)],
                         "value": [v0, v0 + 1.0]})


# --- Change A: recency across the chain ------------------------------------

def test_replay_prefers_newest_file_across_sources():
    entry = _entry()
    archive_write("fred", "TST", _df(1.0), dt.date(2026, 7, 24))
    archive_write("ustreasury", "TST", _df(50.0), dt.date(2026, 11, 20))
    res = run_fallback(entry, {"fred": _dead, "ustreasury": _dead}, pull_date=dt.date(2026, 11, 27))
    assert res.from_archive and res.stale
    assert res.source_type == "ustreasury"
    assert list(res.df["value"]) == [50.0, 51.0]
    assert "ustreasury:archive-replay" in res.attempts


def test_replay_tie_goes_to_chain_order():
    entry = _entry()
    archive_write("fred", "TST", _df(1.0), dt.date(2026, 11, 20))
    archive_write("ustreasury", "TST", _df(50.0), dt.date(2026, 11, 20))
    res = run_fallback(entry, {"fred": _dead, "ustreasury": _dead}, pull_date=dt.date(2026, 11, 27))
    assert res.source_type == "fred"
    assert list(res.df["value"]) == [1.0, 2.0]


def test_replay_older_first_source_only_still_replays():
    entry = _entry()
    archive_write("fred", "TST", _df(1.0), dt.date(2026, 7, 24))
    res = run_fallback(entry, {"fred": _dead, "ustreasury": _dead}, pull_date=dt.date(2026, 11, 27))
    assert res.from_archive and res.source_type == "fred"


def test_replay_without_any_archive_is_empty_errored():
    res = run_fallback(_entry(), {"fred": _dead, "ustreasury": _dead}, pull_date=dt.date(2026, 11, 27))
    assert not res.ok and res.stale and not res.from_archive and res.error


# --- Change B: seed guard ---------------------------------------------------

def test_frame_equals_seed():
    entry = _entry("T10Y3M")
    seed = generate_series(entry)
    assert frame_equals_seed(entry, seed)
    assert frame_equals_seed(entry, seed.assign(value=seed["value"] + 1e-12))
    assert not frame_equals_seed(entry, seed.assign(value=seed["value"] + 1e-6))
    assert not frame_equals_seed(entry, seed.iloc[1:])            # shorter
    assert not frame_equals_seed(entry, seed.iloc[0:0])           # empty
    shifted = seed.copy()
    shifted["obs_date"] = [d + dt.timedelta(days=7) for d in shifted["obs_date"]]
    assert not frame_equals_seed(entry, shifted)                  # same values, other dates


def _registry(*ids):
    reg = load_registry()
    return reg.model_copy(update={"entries": [reg.by_id(i) for i in ids]})


def _vintages(db):
    with connect(db, read_only=True) as con:
        return dict(con.execute(
            "SELECT series_id, any_value(vintage_id) FROM fact_observation GROUP BY 1"
        ).fetchall())


def test_replayed_seed_is_stored_synthetic_replayed_real_keeps_real_vintage(tmp_path):
    reg = _registry("T10Y3M", "SPX")
    db = tmp_path / "w.duckdb"
    init_db(reg, db)
    # T10Y3M: only the seed file under the first source (the MA-27 situation)
    archive_write("fred", "T10Y3M", generate_series(reg.by_id("T10Y3M")), dt.date(2026, 7, 24))
    # SPX: a real (non-seed) archive
    spx = generate_series(reg.by_id("SPX"))
    archive_write("stooq", "SPX", spx.assign(value=spx["value"] * 1.01), dt.date(2026, 11, 20))
    with connect(db) as con:
        reports = pull_all(con, reg, as_of=dt.date(2026, 11, 27),
                           ingested_at=dt.datetime(2026, 11, 28, 7, 0, 0),
                           connectors={"fred": _dead, "stooq": _dead,
                                       "ustreasury": _dead, "yahoo": _dead, "manual_csv": _dead})
    by = {r.series_id: r for r in reports}
    assert by["T10Y3M"].from_archive and by["T10Y3M"].seed_replay
    assert by["SPX"].from_archive and not by["SPX"].seed_replay
    assert not by["T10Y3M"].synthetic and not by["SPX"].synthetic
    assert by["T10Y3M"].rows > 0 and not by["T10Y3M"].missing   # rows kept, only relabelled
    v = _vintages(db)
    assert v["T10Y3M"] == "synthetic@T10Y3M@2026-11-27"
    assert v["SPX"] == "SPX@2026-11-27"


def test_live_pull_equal_to_seed_is_not_relabelled(tmp_path):
    """Only archive replays are guarded; a live pull keeps its real vintage
    (the golden/fixture connectors return the seed live)."""
    reg = _registry("T10Y3M")
    db = tmp_path / "w.duckdb"
    init_db(reg, db)
    live = lambda e, s, a, b: generate_series(e)  # noqa: E731
    with connect(db) as con:
        reports = pull_all(con, reg, as_of=AS_OF, ingested_at=dt.datetime(2026, 7, 18),
                           connectors={"fred": live, "ustreasury": live})
    assert not reports[0].seed_replay and not reports[0].from_archive
    assert _vintages(db)["T10Y3M"] == f"T10Y3M@{AS_OF.isoformat()}"


def test_recency_plus_guard_real_newer_archive_is_not_seed(tmp_path):
    """The MA-27 case end to end: seed under fred, real under ustreasury ->
    the real file is replayed and the vintage stays real."""
    reg = _registry("T10Y3M")
    db = tmp_path / "w.duckdb"
    init_db(reg, db)
    e = reg.by_id("T10Y3M")
    seed = generate_series(e)
    archive_write("fred", "T10Y3M", seed, dt.date(2026, 7, 24))
    archive_write("ustreasury", "T10Y3M", seed.assign(value=seed["value"] + 0.05), dt.date(2026, 11, 20))
    with connect(db) as con:
        reports = pull_all(con, reg, as_of=dt.date(2026, 11, 27),
                           ingested_at=dt.datetime(2026, 11, 28),
                           connectors={"fred": _dead, "ustreasury": _dead})
    assert reports[0].source_type == "ustreasury" and not reports[0].seed_replay
    assert _vintages(db)["T10Y3M"] == "T10Y3M@2026-11-27"


# --- Change C: status line ---------------------------------------------------

def _rep(sid, *, from_archive=False, seed=False):
    return SeriesPullReport(series_id=sid, critical=False, rows=5, source_type="fred",
                            from_archive=from_archive, stale=from_archive, error=None,
                            warnings=[], seed_replay=seed)


def test_no_expected_replays_while_fred_is_live():
    # 2026-12-11: the nine FRED series pull live; no series replays by design.
    assert FRED_ONLY_NINE == DOCUMENTED_PLACEHOLDERS == frozenset()


def test_replay_summary_names_every_replayed_series():
    reports = [_rep("DFF", from_archive=True, seed=True),
               _rep("HY_OAS", from_archive=True, seed=True),
               _rep("T10Y3M", from_archive=True, seed=True),
               _rep("SPX", from_archive=True),
               _rep("DGS10")]
    replayed, seed = replay_summary(reports)
    assert replayed == ["DFF", "HY_OAS", "SPX", "T10Y3M"]
    assert seed == ["DFF", "HY_OAS", "T10Y3M"]


def test_pull_status_detail_wording():
    assert pull_status_detail([], ["A"], [], []) == "missing=[] stale=['A']"
    d = pull_status_detail([], ["A", "T10Y3M"], ["T10Y3M"], ["A", "T10Y3M"])
    assert "replayed archive: ['T10Y3M']" in d
    assert "seed replay: ['A', 'T10Y3M']" in d


# --- end to end: the weekly run keeps its status rules ----------------------

def test_weekly_run_all_dead_reports_replays_and_keeps_degraded_status(tmp_path, monkeypatch):
    import ipos.export.report as report_mod
    import ipos.export.snapshot as snap_mod
    from ipos.run import run_weekly

    monkeypatch.setattr(snap_mod, "EXPORTS_DIR", tmp_path / "exports")
    monkeypatch.setattr(report_mod, "EXPORTS_DIR", tmp_path / "exports")
    reg = load_registry()
    # the production situation: a seed file under the FIRST source of every
    # series; T10Y3M additionally has a newer real file under ustreasury
    for e in reg.active():
        archive_write(e.sources[0].type, e.series_id, generate_series(e), dt.date(2026, 7, 24))
    t = reg.by_id("T10Y3M")
    real = generate_series(t)
    archive_write("ustreasury", "T10Y3M", real.assign(value=real["value"] + 0.05), dt.date(2026, 11, 20))

    dead = {k: _dead for k in ("fred", "stooq", "manual_csv", "dbnomics", "ustreasury", "yahoo")}
    res = run_weekly(as_of=AS_OF, db_path=tmp_path / "w.duckdb", registry=reg, connectors=dead,
                     ingested_at=dt.datetime(2026, 7, 18, 8, 0, 0))

    assert res.status == "DEGRADED"                       # exit rule unchanged: not FAILED_ATTEMPT
    assert not res.missing and not res.critical_missing
    assert "T10Y3M" not in res.seed_replay               # real newer archive was replayed
    assert "T10Y3M" in res.replayed                      # ...and is named
    assert set(res.replayed) == {e.series_id for e in reg.active()}  # every replay is named
    assert NINE <= set(res.seed_replay)                  # the seed-only nine are seed replays
    with connect(tmp_path / "w.duckdb", read_only=True) as con:
        detail = con.execute(
            "SELECT detail FROM run_log WHERE stage='pull' AND as_of_date=?", [AS_OF]).fetchone()[0]
    assert "replayed archive: [" in detail and "seed replay: [" in detail
