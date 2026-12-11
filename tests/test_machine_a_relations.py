"""Machine A relative development (MA-23): rolling correlation, lead/lag and input divergence on synthetic history."""

from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest

from ipos.history import relations as rel

N = 120
WEEKS = pd.date_range("2024-01-05", periods=N, freq="7D")


def _walk(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return 50.0 + np.cumsum(rng.normal(0, 1.0, N))


def _module_frame(scores: dict[str, np.ndarray], placeholder_only=()) -> pd.DataFrame:
    rows = []
    for k, v in scores.items():
        for t, x in zip(WEEKS, v):
            rows.append(dict(as_of_date=t, module_id=k, module_score=float(x), n_series=2,
                             n_live=0 if k in placeholder_only else 2))
    return pd.DataFrame(rows)


def _budget_frame(base: np.ndarray) -> pd.DataFrame:
    return pd.DataFrame({"as_of_date": WEEKS, "base_risk_budget": base})


def _series_frame(rows: list[tuple[str, str, np.ndarray, str]]) -> pd.DataFrame:
    out = []
    for sid, mod, v, state in rows:
        for t, x in zip(WEEKS, v):
            out.append(dict(as_of_date=t, series_id=sid, module_id=mod, score=float(x), data_state=state))
    return pd.DataFrame(out)


def test_known_three_week_lead_peaks_at_plus_three():
    x = _walk(1)
    budget = np.concatenate([np.full(3, 50.0), x[:-3]])  # budget(t) = module(t-3): the module moved 3 weeks before
    mh = _module_frame({"A": x, "B": _walk(2)})
    ll = rel.lead_lag(mh, _budget_frame(budget), max_lag=12)
    a = ll[ll["module_id"] == "A"].set_index("lag")
    assert a["corr"].idxmax() == 3
    assert a.at[3, "corr"] == pytest.approx(1.0, abs=1e-6)
    pk = rel.peak_lags(ll).set_index("module_id")
    assert pk.at["A", "lag"] == 3 and pk.at["A", "reference"] == "base_budget"
    assert abs(ll[ll["module_id"] == "B"]["corr"]).max() < 0.5  # an unrelated walk shows no strong peak


def test_lead_lag_reports_weeks_used_and_covers_lags():
    x = _walk(3)
    ll = rel.lead_lag(_module_frame({"A": x}), _budget_frame(x), max_lag=12)
    assert list(ll["lag"].unique()) == list(range(-12, 13))
    assert int(ll.loc[ll["lag"] == 0, "n_weeks"].iloc[0]) == N - 1  # 119 weekly changes
    assert int(ll.loc[ll["lag"] == 5, "n_weeks"].iloc[0]) == N - 1 - 5
    assert int(ll.loc[ll["lag"] == -5, "n_weeks"].iloc[0]) == N - 1 - 5


def test_lead_lag_spx_reference_uses_series_score():
    x = _walk(4)
    spx = np.concatenate([np.full(2, 50.0), x[:-2]])
    sh = _series_frame([("SPX", "A", spx, "live")])
    ll = rel.lead_lag(_module_frame({"A": x}), _budget_frame(_walk(5)), series_history=sh)
    d = ll[(ll["reference"] == "SPX_score") & (ll["module_id"] == "A")].set_index("lag")
    assert d["corr"].idxmax() == 2
    assert set(ll["reference"]) == {"base_budget", "SPX_score"}


def test_correlation_of_identical_series_is_one():
    x = _walk(6)
    mh = _module_frame({"A": x, "B": x.copy(), "C": -x})
    rc = rel.rolling_corr(mh, 26)
    ab = rc[(rc["module_a"] == "A") & (rc["module_b"] == "B")].dropna(subset=["corr"])
    ac = rc[(rc["module_a"] == "A") & (rc["module_b"] == "C")].dropna(subset=["corr"])
    assert len(ab) == N - 1 - 26 + 1
    assert np.allclose(ab["corr"], 1.0, atol=1e-9)
    assert np.allclose(ac["corr"], -1.0, atol=1e-9)
    assert set(rc["window_weeks"]) == {26} and set(rc["n_weeks"]) == {26}


def test_rolling_corr_needs_a_full_window_and_uses_weekly_changes():
    # same level trend, unrelated weekly changes: the levels correlate, the changes do not
    rng = np.random.default_rng(7)
    a = 50 + np.arange(N) * 0.5 + rng.normal(0, 0.2, N)
    b = 50 + np.arange(N) * 0.5 + rng.normal(0, 0.2, N)
    rc = rel.rolling_corr(_module_frame({"A": a, "B": b}), 52)
    assert rc["corr"].iloc[:52].isna().all()  # the first 52 weeks hold no complete window of weekly changes
    assert rc["corr"].abs().max() < 0.6
    assert np.corrcoef(a, b)[0, 1] > 0.99


def test_placeholder_only_modules_excluded_by_default_and_included_on_request():
    mh = _module_frame({"A": _walk(8), "B": _walk(9), "Credit": _walk(10)}, placeholder_only={"Credit"})
    assert rel.placeholder_only_modules(mh) == ["Credit"]
    rc = rel.rolling_corr(mh, 26)
    assert set(rc["module_a"]) | set(rc["module_b"]) == {"A", "B"}
    assert rel.module_changes(mh).columns.tolist() == ["A", "B"]
    ll = rel.lead_lag(mh, _budget_frame(_walk(11)))
    assert set(ll["module_id"]) == {"A", "B"}
    rc_all = rel.rolling_corr(mh, 26, include="all")
    assert "Credit" in set(rc_all["module_a"]) | set(rc_all["module_b"])
    assert set(rel.lead_lag(mh, _budget_frame(_walk(11)), include=["A", "Credit"])["module_id"]) == {"A", "Credit"}
    with pytest.raises(ValueError):
        rel.select_modules(mh, ["Nope"])


def test_input_divergence_is_score_minus_module_score_and_flags():
    mh = _module_frame({"A": np.full(N, 60.0), "Credit": np.full(N, 10.0)}, placeholder_only={"Credit"})
    sh = _series_frame([("S1", "A", np.full(N, 70.0), "live"), ("S2", "A", np.full(N, 40.0), "placeholder"),
                        ("S3", "Credit", np.full(N, 90.0), "placeholder")])
    div = rel.input_divergence(sh, mh)
    last = div[div["as_of_date"] == WEEKS[-1]].set_index("series_id")
    assert last.at["S1", "divergence"] == pytest.approx(10.0)
    assert last.at["S2", "divergence"] == pytest.approx(-20.0)
    assert last.at["S3", "divergence"] == pytest.approx(80.0)
    assert bool(last.at["S3", "module_placeholder_only"]) and bool(last.at["S2", "placeholder_input"])
    top = rel.top_divergence(div, WEEKS[-1])
    assert top["series_id"].tolist() == ["S1"]  # placeholder inputs and placeholder-only modules stay out
    assert rel.top_divergence(div, WEEKS[-1], include_placeholder=True)["series_id"].tolist() == ["S3", "S2", "S1"]


def _frames() -> dict:
    mh = _module_frame({"A": _walk(12), "B": _walk(13), "Credit": _walk(14)}, placeholder_only={"Credit"})
    return {"module": mh, "budget": _budget_frame(_walk(15)),
            "series": _series_frame([("SPX", "A", _walk(16), "live"), ("X", "B", _walk(17), "live"),
                                     ("C1", "Credit", _walk(18), "placeholder")])}


def test_outputs_are_deterministic_and_files_written(tmp_path):
    frames = _frames()
    p1 = rel.write_outputs(frames, tmp_path / "a", shadow=False)
    p2 = rel.write_outputs(frames, tmp_path / "b", shadow=False)
    assert [p.name for p in p1] == ["relations_corr.csv", "relations_leadlag.csv", "relations_divergence.csv"]
    for x, y in zip(p1, p2):
        assert x.read_bytes() == y.read_bytes()
    sh = rel.write_outputs(frames, tmp_path / "a", shadow=True)
    assert [p.name for p in sh] == ["relations_corr_shadow.csv", "relations_leadlag_shadow.csv",
                                    "relations_divergence_shadow.csv"]
    c = pd.read_csv(tmp_path / "a" / "relations_corr.csv")
    assert set(c["window_weeks"]) == {26, 52} and "Credit" not in set(c["module_a"]) | set(c["module_b"])
    cs = pd.read_csv(tmp_path / "a" / "relations_corr_shadow.csv")
    assert "Credit" in set(cs["module_a"]) | set(cs["module_b"])


def test_panel_payload_is_json_safe_and_states_window_and_weeks():
    frames = _frames()
    p = rel.panel_payload(frames, frames)
    json.dumps(p, allow_nan=False)
    d, s = p["default"], p["shadow"]
    assert d["modules"] == ["A", "B"] and s["modules"] == ["A", "B", "Credit"] and p["excluded"] == ["Credit"]
    assert d["n_weeks"] == N and d["n_changes"] == N - 1 and d["n_inputs"] == 2 and s["n_inputs"] == 3
    assert d["corr"]["26"][0] is None and d["corr"]["26"][-1] is not None  # no full window in week 1
    assert len(d["corr"]["26"][-1]) == 4 and len(s["corr"]["52"][-1]) == 9
    assert len(d["top"]) == N and all(len(t) <= rel.TOP_N for t in d["top"])
    assert d["lags"] == list(range(-12, 13)) and set(d["leadlag"]) == {"base_budget", "SPX_score"}
    assert rel.panel_payload(frames, None)["shadow"] is None
    assert not math.isnan(d["peaks"]["base_budget"][0]["corr"])


def test_cli_writes_six_files(tmp_path):
    frames = _frames()
    for name, d in (("hist", tmp_path / "hist"), ("real", tmp_path / "real")):
        d.mkdir()
        frames["module"].to_csv(d / "module_history.csv", index=False)
        frames["budget"].to_csv(d / "budget_history.csv", index=False)
        frames["series"].to_csv(d / "series_history.csv", index=False)
    assert rel.main(["--history", str(tmp_path / "hist"), "--real", str(tmp_path / "real"), "--db", "none"]) == 0
    assert len(list((tmp_path / "hist").glob("relations_*.csv"))) == 6


# ---------------------------------------------------------------------------
# MA-26: artefact weeks (holiday Fridays with stale vintages), exclusion, references, verdict, zero-weight inputs
# ---------------------------------------------------------------------------
import duckdb  # noqa: E402


def _vintage_db(path, weeks, stale: dict, disabled=("S4",), n_series=5):
    """fact_weekly with two vintages per series: ``stale`` = {week: [(series, obs_offset_days)]} hold the old vintage."""
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE dim_series (series_id VARCHAR, enabled BOOLEAN)")
    con.execute("CREATE TABLE fact_weekly (series_id VARCHAR, as_of_date DATE, value DOUBLE, vintage_id VARCHAR, "
                "obs_date DATE, ingested_at TIMESTAMP)")
    for k in range(n_series):
        sid = f"S{k}"
        con.execute("INSERT INTO dim_series VALUES (?, ?)", [sid, sid not in disabled])
        for wk in weeks:
            hit = dict(stale.get(wk, []))
            off = hit.get(sid)
            old = sid in hit
            con.execute("INSERT INTO fact_weekly VALUES (?, ?, 1.0, ?, CAST(? AS DATE) - ?, now())",
                        [sid, wk, f"{sid}@{'2026-10-02' if old else '2026-12-04'}", wk, off or 0])
    con.close()
    return path


def test_detect_artefact_weeks_rule(tmp_path):
    wk = [t.strftime("%Y-%m-%d") for t in WEEKS[:10]]
    stale = {
        wk[2]: [("S0", 0), ("S1", 0), ("S2", 0)],             # 3 enabled series, obs on the Friday -> artefact
        wk[4]: [("S0", 0), ("S1", 0)],                        # only 2 -> no
        wk[6]: [("S0", 0), ("S1", 0), ("S4", 0)],             # S4 is disabled -> only 2 enabled -> no
        wk[8]: [("S0", 1), ("S1", 1), ("S2", 1), ("S3", 1)],  # obs_date is not the Friday -> no
        wk[9]: [("S0", 0), ("S1", 0), ("S2", 0), ("S3", 0)],  # 4 -> artefact
    }
    db = _vintage_db(tmp_path / "w.duckdb", wk, stale)
    weeks, note = rel.detect_artefact_weeks(db)
    assert weeks == [wk[2], wk[9]]
    assert "2 weeks" in note
    assert rel.detect_artefact_weeks(db, min_series=2)[0] == [wk[2], wk[4], wk[6], wk[9]]  # wk[6]: 2 enabled + 1 disabled


def test_detect_artefact_weeks_skips_without_database(tmp_path):
    w, note = rel.detect_artefact_weeks(None)
    assert w == [] and "skipped" in note
    w, note = rel.detect_artefact_weeks(tmp_path / "missing.duckdb")
    assert w == [] and "skipped" in note
    bad = tmp_path / "empty.duckdb"
    duckdb.connect(str(bad)).close()
    w, note = rel.detect_artefact_weeks(bad)
    assert w == [] and "skipped" in note


def test_exclude_weeks_drops_the_week_and_the_week_after():
    mh = _module_frame({"A": _walk(20)})
    w = str(WEEKS[30].date())
    ch = rel.module_changes(mh, exclude_weeks=[w])
    assert ch["A"].isna().to_numpy().nonzero()[0].tolist() == [0, 30, 31]
    last = rel.module_changes(mh, exclude_weeks=[str(WEEKS[-1].date())])
    assert last["A"].isna().to_numpy().nonzero()[0].tolist() == [0, N - 1]
    assert rel.module_changes(mh, exclude_weeks=["1999-01-01"])["A"].isna().sum() == 1  # unknown week: no effect


def test_exclusion_default_is_unchanged_and_removes_an_artefact_correlation():
    x, y = _walk(21), _walk(22)
    a = x.copy()
    b = y.copy()
    # artefact: both modules jump together in the same week and fall back the week after
    for arr in (a, b):
        arr[60] += 25.0
    mh = _module_frame({"A": a, "B": b})
    bud = _budget_frame(_walk(23))
    base = rel.rolling_corr(mh, 26)
    same = rel.rolling_corr(mh, 26, exclude_weeks=None)
    assert base.equals(same)
    assert rel.lead_lag(mh, bud).equals(rel.lead_lag(mh, bud, exclude_weeks=None))
    wk = str(WEEKS[60].date())
    clean = rel.rolling_corr(mh, 26, exclude_weeks=[wk])
    at = lambda f, i: float(f[f["as_of_date"] == WEEKS[i]]["corr"].iloc[0])
    assert at(base, 70) > 0.9 and abs(at(clean, 70)) < 0.5  # the joint jump drives the raw value, not the clean one
    row = clean[clean["as_of_date"] == WEEKS[70]].iloc[0]
    assert row["n_weeks"] == 26 - 2  # 26-week window holds both dropped changes (week 60 and 61)
    assert clean[clean["as_of_date"] == WEEKS[26]].iloc[0]["n_weeks"] == 26  # no excluded change in that window
    assert clean["corr"].iloc[:26].isna().all()  # still no value before a full window exists
    ll = rel.lead_lag(mh, bud, exclude_weeks=[wk])
    assert int(ll.loc[(ll["lag"] == 0) & (ll["module_id"] == "A"), "n_weeks"].iloc[0]) == N - 1 - 2


def test_panel_payload_with_exclusion_states_counts():
    frames = _frames()
    weeks = [str(WEEKS[40].date()), str(WEEKS[80].date())]
    p = rel.panel_payload(frames, frames, exclude_weeks=weeks)
    json.dumps(p, allow_nan=False)
    d = p["default"]
    assert p["artefact_weeks"] == weeks and d["n_excluded"] == 2 and p["shadow"]["n_excluded"] == 2
    assert d["n_changes"] == N - 1 - 4
    assert d["n_used"]["26"][-1] == 26 and d["n_used"]["26"][41] == 24 and d["n_used"]["26"][10] is None
    plain = rel.panel_payload(frames, None)
    assert plain["default"]["n_excluded"] == 0 and plain["default"]["n_changes"] == N - 1 and plain["artefact_weeks"] == []


def test_write_outputs_clean_files_keep_old_names(tmp_path):
    frames = _frames()
    weeks = [str(WEEKS[40].date())]
    p0 = rel.write_outputs(frames, tmp_path, shadow=False)
    pc = rel.write_outputs(frames, tmp_path, shadow=False, exclude_weeks=weeks)
    ps = rel.write_outputs(frames, tmp_path, shadow=True, exclude_weeks=weeks)
    assert [p.name for p in pc] == ["relations_corr_clean.csv", "relations_leadlag_clean.csv", "relations_divergence_clean.csv"]
    assert [p.name for p in ps][0] == "relations_corr_shadow_clean.csv"
    assert all(p.exists() for p in p0)
    div = pd.read_csv(tmp_path / "relations_divergence_clean.csv")
    assert weeks[0] not in set(div["as_of_date"]) and len(div) < len(pd.read_csv(tmp_path / "relations_divergence.csv"))
    ll0, llc = pd.read_csv(tmp_path / "relations_leadlag.csv"), pd.read_csv(tmp_path / "relations_leadlag_clean.csv")
    assert llc["n_weeks"].max() < ll0["n_weeks"].max()


def test_cli_writes_clean_twins_when_the_warehouse_has_artefact_weeks(tmp_path, capsys):
    frames = _frames()
    for d in (tmp_path / "hist", tmp_path / "real"):
        d.mkdir()
        frames["module"].to_csv(d / "module_history.csv", index=False)
        frames["budget"].to_csv(d / "budget_history.csv", index=False)
        frames["series"].to_csv(d / "series_history.csv", index=False)
    wk = [t.strftime("%Y-%m-%d") for t in WEEKS[:6]]
    db = _vintage_db(tmp_path / "w.duckdb", wk, {wk[3]: [("S0", 0), ("S1", 0), ("S2", 0)]})
    assert rel.main(["--history", str(tmp_path / "hist"), "--real", str(tmp_path / "real"), "--db", str(db)]) == 0
    names = sorted(p.name for p in (tmp_path / "hist").glob("relations_*_clean.csv"))
    assert len(names) == 6 and "relations_leadlag_shadow_clean.csv" in names
    assert wk[3] in capsys.readouterr().out
    assert len(list((tmp_path / "hist").glob("relations_*.csv"))) == 12


def test_live_only_budget_is_the_first_reference_when_stored():
    x = _walk(24)
    bud = _budget_frame(_walk(25))
    bud["live_only_budget"] = np.concatenate([np.full(3, 50.0), x[:-3]])
    refs = rel.reference_changes(bud)
    assert list(refs) == ["live_only_budget", "base_budget"] and rel.REFERENCES[0] == "live_only_budget"
    ll = rel.lead_lag(_module_frame({"A": x}), bud)
    d = ll[(ll["reference"] == "live_only_budget")].set_index("lag")
    assert d["corr"].idxmax() == 3
    assert list(rel.reference_changes(_budget_frame(_walk(26)))) == ["base_budget"]  # column absent: unchanged


def test_lag_verdict_plain_sentence_both_branches():
    lags = list(range(-12, 13))
    flat = [[0.01] * 25]
    n = 100  # chance band 0.20
    z_none = [row[:] for row in flat]
    z_none[0][lags.index(4)] = 0.12
    z_none[0][lags.index(-2)] = -0.9  # strong, but the reference moved first: not "an area moved before"
    t = rel.lag_verdict(z_none, ["A"], lags, n, "budget")
    assert t.startswith("No area moved clearly before the budget in this sample (largest |r| at a lag above 0: +0.12 for A at lag +4")
    assert "chance band \u00b10.20" in t
    z_hit = [row[:] for row in flat]
    z_hit[0][lags.index(6)] = -0.35
    t2 = rel.lag_verdict(z_hit, ["A"], lags, n, "budget")
    assert t2.startswith("Beyond the chance band: A moved 6 weeks before the budget (r -0.35 at lag +6")
    assert rel.lag_verdict(z_hit, ["A"], lags, 0, "budget") == ""


def test_payload_verdict_per_reference():
    frames = _frames()
    d = rel.panel_payload(frames, None)["default"]
    assert set(d["verdict"]) == {"base_budget", "SPX_score"}
    assert all(("budget" in v or "SPX score" in v) and "chance band" in v for v in d["verdict"].values())


def test_top_divergence_drops_zero_weight_inputs():
    mh = _module_frame({"A": np.full(N, 60.0)})
    sh = _series_frame([("S1", "A", np.full(N, 70.0), "live"), ("S2", "A", np.full(N, 20.0), "live"),
                        ("S3", "A", np.full(N, 55.0), "live")])
    sh["weight_in_module"] = sh["series_id"].map({"S1": 0.5, "S2": 0.0, "S3": 0.5})  # S2: cross-check without weight
    div = rel.input_divergence(sh, mh)
    top = rel.top_divergence(div, WEEKS[-1])
    assert top["series_id"].tolist() == ["S1", "S3"]  # |S2| = 40 would lead, but it carries no weight
    assert rel.top_divergence(div, WEEKS[-1], include_placeholder=True)["series_id"].tolist() == ["S1", "S3"]
    assert "S2" in rel.top_divergence(div.assign(weight_in_module=1.0), WEEKS[-1])["series_id"].tolist()
