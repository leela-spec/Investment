"""Machine A operator dashboard (MA-05): builds from small fixture CSVs in tmp_path.

No warehouse is needed except one test that creates a tiny ``run_log`` DuckDB file.
"""

from __future__ import annotations

import json
import math
import re
import sys

import duckdb
import pandas as pd
import pytest

from ipos.history import dashboard as dash
from ipos.history.dashboard import build_dashboard as _build_dashboard, main
from ipos.history.research import build_deny_list


def build_dashboard(history_dir, out_path, db_path=None, real_dir=None):
    """Old tests run without a real-data shadow (the default folder would load the live MA-19 files)."""
    return _build_dashboard(history_dir, out_path, db_path, real_dir, None, None, "inline")  # no markers file: the real one is not a test input

N_WEEKS = 12
WEEKS = [d.strftime("%Y-%m-%d") for d in pd.date_range("2026-01-02", periods=N_WEEKS, freq="7D")]
MODULES = ["Commodities", "Credit", "EquityRisk", "FX", "Fundamentals", "GrowthRisk", "Liquidity", "RatesLiquidity"]
PLACEHOLDER_ONLY = {"Credit", "Fundamentals", "Liquidity"}
# (series_id, module, placeholder)
SERIES = [("COPPER", "Commodities", False), ("HY_OAS", "Credit", True), ("SPX", "EquityRisk", False),
          ("EURUSD", "FX", False), ("DTWEXBGS", "FX", True), ("ICSA", "Fundamentals", True),
          ("T10Y2Y", "GrowthRisk", False), ("WALCL", "Liquidity", True), ("DGS10", "RatesLiquidity", False)]


def _mscore(j: int, i: int) -> float:
    return 30.0 + 5.0 * j + 1.7 * i


def _write_fixture(h, research: bool = True, manifest: bool = True, rules: bool = True):
    h.mkdir(parents=True, exist_ok=True)
    mrows, brows, rrows, srows = [], [], [], []
    for i, wk in enumerate(WEEKS):
        scores = {k: _mscore(j, i) for j, k in enumerate(MODULES)}
        base = sum(scores.values()) / len(MODULES)
        row = dict(as_of_date=wk, base_risk_budget=base, overall_confidence=80.0 - i, dispersion=10.0 + i / 10)
        for k in MODULES:
            row[f"contrib_{k}"] = (scores[k] - 50.0) / len(MODULES)
        row.update(live_only_budget=base, n_live_modules=5)
        brows.append(row)
        for j, k in enumerate(MODULES):
            ph_only = k in PLACEHOLDER_ONLY
            mrows.append(dict(as_of_date=wk, module_id=k, stance_dim=k.lower(), module_score=scores[k],
                              module_confidence=70.0, tilt=0.1, change_4w=(4 * 1.7 if i >= 4 else math.nan),
                              change_12w=math.nan, n_series=2 if k == "FX" else 1, n_live=0 if ph_only else 1,
                              placeholder_weight_share=1.0 if ph_only else (0.5 if k == "FX" else 0.0),
                              live_only_score=math.nan if ph_only else scores[k] + (3.0 if k == "FX" else 0.0)))
        scaler = 0.5 if i % 3 else 0.8
        rrows.append(dict(as_of_date=wk, regime_label=["CHOPPY", "TRENDY", "UNCERTAIN"][i % 3], regime_confidence=60.0,
                          risk_scaler=scaler, base_risk_budget=base, scaled_risk_budget=base * scaler, atr_source="ohlc"))
        for sid, mod, ph in SERIES:
            srows.append(dict(as_of_date=wk, series_id=sid, score=20.0 + 3 * i + len(sid), confidence=75.0, stale=ph,
                              module_id=mod, weight_in_module=1.0, data_state="placeholder" if ph else "live",
                              data_basis="placeholder" if ph else "real"))
    b = pd.DataFrame(brows)
    b["change_1w"] = b["base_risk_budget"].diff(1)
    b["change_4w"] = b["base_risk_budget"].diff(4)
    b.to_csv(h / "budget_history.csv", index=False)
    pd.DataFrame(mrows).to_csv(h / "module_history.csv", index=False)
    pd.DataFrame(srows).to_csv(h / "series_history.csv", index=False)
    pd.DataFrame(rrows).to_csv(h / "regime_history.csv", index=False)
    if research:
        pd.DataFrame([
            dict(item_kind="email", source_id="EMAIL#aaaa1111", received_week=WEEKS[2], ingested_at="2026-01-20T00:00:00",
                 linked_item_ids="WATCH-X-1", n_linked_items=1),
            dict(item_kind="email", source_id="EMAIL#cccc3333", received_week=WEEKS[2], ingested_at="2026-01-20T01:00:00",
                 linked_item_ids="", n_linked_items=0),
            dict(item_kind="document", source_id="DOCUMENT#bbbb2222", received_week=WEEKS[5], ingested_at="2026-02-10T00:00:00",
                 linked_item_ids="ACTION-Y-2", n_linked_items=1)]).to_csv(h / "research_items.csv", index=False)
        pd.DataFrame([
            dict(item_id="WATCH-X-1", item_class="WATCH", status="OPEN", created_at="2026-01-17", created_week=WEEKS[2],
                 n_linked_claims=1, n_evidence_refs=0, sector=None, module_id=None),
            dict(item_id="ACTION-Y-2", item_class="ACTION", status="CLOSED", created_at="2026-02-07",
                 created_week=WEEKS[5], n_linked_claims=1, n_evidence_refs=0, sector=None, module_id=None)]
        ).to_csv(h / "watch_items.csv", index=False)
    if rules:
        _write_rules(h)
    if manifest:
        man = {"as_of": WEEKS[-1], "first_week": WEEKS[0], "last_week": WEEKS[-1], "git_commit": "abc1234",
               "row_counts": {"budget_history.csv": N_WEEKS, "module_history.csv": N_WEEKS * 8,
                              "series_history.csv": N_WEEKS * len(SERIES), "regime_history.csv": N_WEEKS},
               "parity": {"mismatches": [
                   {"column": "risk_budget_0_100", "computed": 12.0, "stored": 15.5, "week": WEEKS[3]},
                   {"column": "confidence_0_100", "computed": 70.0, "stored": 66.0, "week": WEEKS[3]}]}}
        (h / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    return h


# (rule_id, bucket, reads_placeholder, is_data_gap, fires)
RULES = [("R001", "C", False, False, lambda i: True), ("R002", "A", True, False, lambda i: i >= 6),
         ("R003", "D", False, False, lambda i: False), ("R092", "U", False, True, lambda i: True),
         ("R010", "C", False, False, lambda i: i % 2 == 0), ("R020", "B", False, False, None)]  # None = not evaluable


def _write_rules(h):
    hits, weekly = [], []
    for i, wk in enumerate(WEEKS):
        fired = []
        for rid, bucket, ph, gap, fn in RULES:
            res = "not_evaluable" if fn is None else ("fired" if fn(i) else "false")
            if res == "fired":
                fired.append((rid, ph, gap))
            hits.append(dict(as_of_date=wk, rule_id=rid, result=res, severity="low", rulebook="EQUITY", bucket=bucket,
                             reads_placeholder=ph, is_data_gap=gap))
        weekly.append(dict(as_of_date=wk, n_fired=len(fired), n_false=sum(1 for r in RULES if r[4] and not r[4](i)),
                           n_not_evaluable=1, n_fired_live_only=sum(1 for _, ph, gap in fired if not ph and not gap),
                           n_data_gap=sum(1 for _, _, gap in fired if gap), fired_rule_ids=";".join(r for r, _, _ in fired)))
    pd.DataFrame(hits).to_csv(h / "rule_hits_history.csv", index=False)
    pd.DataFrame(weekly).to_csv(h / "rules_weekly.csv", index=False)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("dash")
    h = _write_fixture(root / "history")
    out = build_dashboard(h, root / "out" / "dashboard.html", None)
    return h, out, out.read_text(encoding="utf-8")


def _strip_plotlyjs(html: str) -> str:
    return re.sub(r'<script id="plotlyjs".*?</script>', "", html, flags=re.S)


def _text(html: str, eid: str) -> str:
    m = re.search(rf'id="{eid}"[^>]*>([^<]*)<', html)
    assert m, eid
    return m.group(1)


def test_builds_and_has_all_panels(built):
    _, out, html = built
    assert out.exists() and out.name == "dashboard.html"
    for i in range(1, 10):
        assert f'id="p{i}"' in html
    for fid in ("fig-p2", "fig-p3", "fig-p4", "fig-p5", "fig-p6", "fig-p7", "fig-p9", "fig-p11"):
        assert f'id="{fid}"' in html
    assert html.count("How to read:") == 12  # P0-P9, P11 and P12 (P10 only with the real-data shadow)
    assert html.index('id="p0"') < html.index('id="p1"')  # P0, the trend panel, is first
    assert html.count("Data date:") == 12


def test_offline_no_cdn_plotly_once(built):
    _, _, html = built
    assert '<script src="http' not in html
    assert "<script src=" not in html
    # plotly.js itself mentions a default CDN URL in a config string; page code outside the bundle must not.
    assert "cdn." not in _strip_plotlyjs(html)
    assert html.count('id="plotlyjs"') == 1
    assert html.count("* plotly.js v") == 1


def test_p1_equals_last_fixture_row(built):
    h, _, html = built
    b = pd.read_csv(h / "budget_history.csv").iloc[-1]
    r = pd.read_csv(h / "regime_history.csv").iloc[-1]
    assert _text(html, "p1-base") == f"{b['base_risk_budget']:.1f}"
    assert _text(html, "p1-scaled") == f"{r['scaled_risk_budget']:.1f}"
    assert _text(html, "p1-regime") == r["regime_label"]
    assert _text(html, "p1-conf") == f"{b['overall_confidence']:.0f}"
    assert _text(html, "p1-c1") == f"▲ {b['change_1w']:+.1f}"
    assert _text(html, "p1-c4") == f"▲ {b['change_4w']:+.1f}"
    assert _text(html, "p1-week") == WEEKS[-1]
    assert _text(html, "p1-open") == "1"  # one OPEN watch item in the fixture
    assert "Live 5/9 · Placeholder 4/9" in html
    assert "3 of 8 modules placeholder-only" in html


def test_placeholder_labels(built):
    _, _, html = built
    assert "[PLACEHOLDER]" in html
    assert html.count("[placeholder-only]") >= 3
    assert "Credit [placeholder-only]" in html or "Credit</b> [placeholder-only]" in html
    assert "[partly placeholder]" in html  # FX holds one placeholder input


def test_diverging_scale_and_d3_label_not_traffic_lights(built):
    _, _, html = built
    page = _strip_plotlyjs(html)
    assert "D3 default, not decided" in page
    for bad in ("#ff0000", "#00ff00", "traffic"):
        assert bad not in page.lower().replace("no red-amber-green", "")


def test_stored_differs_hollow_marker_with_both_values(built):
    _, _, html = built
    assert "Stored differs from recomputed" in html
    assert "circle-open" in html
    assert "stored 15.50" in html and "recomputed 12.00" in html


def test_replay_data_and_selector(built):
    h, _, html = built
    m = re.search(r'<script id="replay-data" type="application/json">(.*?)</script>', html, re.S)
    data = json.loads(m.group(1))
    b = pd.read_csv(h / "budget_history.csv")
    wk = WEEKS[7]
    assert data["weeks"] == WEEKS
    assert data["base"][data["weeks"].index(wk)] == pytest.approx(b.loc[b["as_of_date"] == wk, "base_risk_budget"].iloc[0])
    assert 'id="p8-select"' in html and 'id="p8-slider"' in html and "ipos_show_week" in html
    targets = json.loads(re.search(r'<script id="replay-targets" type="application/json">(.*?)</script>', html).group(1))
    assert set(targets) == {"fig-p2", "fig-p3", "fig-p5", "fig-p6", "fig-p9", "fig-p11"}
    assert len(targets["fig-p3"]) == 8 and len(targets["fig-p9"]) == 2


def test_p6_markers_ids_only(built):
    _, _, html = built
    assert "WATCH-X-1" in html and "ACTION-Y-2" in html and "DOCUMENT#bbbb2222" in html
    assert "sparse by fact" in html
    assert "Only 2 e-mails, 1 document and 2 watch/action items exist" in html


def test_footer(built):
    _, _, html = built
    assert "Information only. IPOS never places orders." in html
    assert "abc1234" in html
    for d in ("D3", "D4", "D5"):
        assert d in html.split("<footer>")[1]
    assert "budget_history.csv: 12 rows" in html


def test_deterministic_apart_from_generation_time(tmp_path):
    h = _write_fixture(tmp_path / "history")
    a = build_dashboard(h, tmp_path / "a.html", None).read_text(encoding="utf-8")
    b = build_dashboard(h, tmp_path / "b.html", None).read_text(encoding="utf-8")
    strip = lambda s: re.sub(r'<div id="gen-time">.*?</div>', "", s)
    assert strip(a) == strip(b)


def test_research_layer_absent_shows_message(tmp_path):
    h = _write_fixture(tmp_path / "history", research=False)
    html = build_dashboard(h, tmp_path / "d.html", None).read_text(encoding="utf-8")
    assert "No research layer found: run python -I -m ipos.history.research" in html
    assert 'id="p6"' in html
    assert _text(html, "p1-open") == "n/a"


def test_missing_manifest_and_no_db_note(tmp_path):
    h = _write_fixture(tmp_path / "history", manifest=False)
    html = build_dashboard(h, tmp_path / "d.html", None).read_text(encoding="utf-8")
    assert "run-status strip skipped" in html
    assert "Stored differs from recomputed" not in html  # no manifest -> no hollow-marker trace


def test_run_log_strip_from_db(tmp_path):
    h = _write_fixture(tmp_path / "history")
    db = tmp_path / "w.duckdb"
    con = duckdb.connect(str(db))
    con.execute("CREATE TABLE run_log (run_id VARCHAR, as_of_date DATE, stage VARCHAR, status VARCHAR, "
                "started_at TIMESTAMP, finished_at TIMESTAMP, rows_in INTEGER, rows_out INTEGER, detail VARCHAR, "
                "PRIMARY KEY (run_id, stage))")
    con.execute(f"INSERT INTO run_log VALUES ('r1','{WEEKS[-1]}','pull','OK','2026-03-01 10:00:00',NULL,NULL,1,NULL),"
                f"('r2','{WEEKS[-2]}','pull','FAILED_ATTEMPT','2026-02-22 10:00:00',NULL,NULL,1,NULL)")
    con.close()
    html = build_dashboard(h, tmp_path / "d.html", db).read_text(encoding="utf-8")
    assert "run_log holds 2 weeks" in html
    assert "Run degraded" in html and "Run OK" in html


def test_cli(tmp_path, capsys):
    h = _write_fixture(tmp_path / "history")
    out = tmp_path / "x" / "dash.html"
    assert main(["--history", str(h), "--out", str(out), "--db", "none", "--real", str(tmp_path / "no_real")]) == 0
    assert out.exists()


def test_missing_history_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        build_dashboard(tmp_path / "nope", tmp_path / "o.html", None)


# ---------------------------------------------------------------- MA-11 (dashboard v2)
def _replay(html: str) -> dict:
    return json.loads(re.search(r'<script id="replay-data" type="application/json">(.*?)</script>', html, re.S).group(1))


def _targets(html: str) -> dict:
    return json.loads(re.search(r'<script id="replay-targets" type="application/json">(.*?)</script>', html).group(1))


def test_placeholder_only_marked_in_p2_p4_p8_and_named_in_p1(built):
    """Item 1 (M1/RM-11): every view marks the modules with n_live == 0 in the latest week."""
    _, _, html = built
    for k in PLACEHOLDER_ONLY:
        assert f'"name":"{k} [placeholder-only] contribution"' in html          # P2 legend
        assert f'"y":["{k} [placeholder-only]"' in html                          # P4 lollipop label
        assert f'<td style="text-align:left">{k} [placeholder-only]</td>' in html  # P8 table row
    for k in set(MODULES) - PLACEHOLDER_ONLY:
        assert f"{k} [placeholder-only]" not in html
        assert f'"name":"{k} contribution"' in html
    assert "3 of 8 modules placeholder-only (Credit, Fundamentals, Liquidity)" in html  # P1 note names them
    data = _replay(html)
    assert data["phonly"] == sorted(PLACEHOLDER_ONLY)
    assert data["phnames"][-1] == sorted(PLACEHOLDER_ONLY)
    assert "D.phonly.indexOf(k)" in html  # replay table keeps the mark


def test_p1_scaled_cell_shows_base_times_scaler_and_driver_line(built):
    """Item 2 (M4, m3)."""
    h, _, html = built
    b = pd.read_csv(h / "budget_history.csv").iloc[-1]
    r = pd.read_csv(h / "regime_history.csv").iloc[-1]
    assert _text(html, "p1-scaledsub") == f"{b['base_risk_budget']:.1f} x {r['risk_scaler']:.2f} ({r['regime_label']})"
    drv = _text(html, "p1-drivers")
    # contributions at the last week: (score - 50) / 8 with score = 30 + 5 j + 1.7 * 11
    assert drv.startswith("Up: RatesLiquidity +4.2, Liquidity [placeholder-only] +3.6 · Down: Commodities -0.2 · ")
    assert drv.endswith(f"live-only budget {b['live_only_budget']:.1f} (5 modules)")
    data = _replay(html)
    assert data["scalesub"][5].endswith("(UNCERTAIN)") and " x 0.50 " in data["scalesub"][5]
    assert len(data["drivers"]) == N_WEEKS and "live-only budget" in data["drivers"][0]
    assert "set('p1-drivers',D.drivers[i])" in html and "set('p1-scaledsub',D.scalesub[i])" in html  # replay


def test_p4_right_title_dispersion_median_percentile(built):
    """Item 3 (m4): dispersion = 10 + i/10, so the last week is the maximum and week 5 sits in the middle."""
    h, _, html = built
    disp = pd.read_csv(h / "budget_history.csv")["dispersion"]
    last = _replay(html)["disp_title"][-1]
    assert last == (f"Dispersion {disp.iloc[-1]:.1f} (median of 12 weeks {disp.median():.1f}, lower than 0% of weeks) "
                    "and overall confidence")
    assert last in html  # P4 right subplot title
    mid = _replay(html)["disp_title"][5]
    assert mid.startswith("Dispersion 10.5 (median of 12 weeks") and "lower than 50% of weeks" in mid


def test_confidence_line_and_choppy_tint(built):
    """Item 4 (m5)."""
    _, _, html = built
    assert "Overall confidence (right axis, 0-100)" in html and '"yaxis":"y2"' in html
    assert "#f4f4f4" not in _strip_plotlyjs(html)  # CHOPPY shading is a darker neutral tint


def test_p6_same_lane_week_count_label_and_neutral_ids(built):
    """Items 5 and 12: two e-mails in one week -> one marker 'x2'; hover lists neutral ids only."""
    _, _, html = built
    assert '"text":["x2"]' in html
    assert "x2 in week " + WEEKS[2] in html
    assert "EMAIL#aaaa1111" in html and "EMAIL#cccc3333" in html
    for bad in ("srcprefix", "karakeep", "srcname"):
        assert bad not in _strip_plotlyjs(html).lower()
    # run-time deny list (register + source names): check the research-lane strings only, because
    # generic words of a real source name can legitimately occur in page chrome
    lane = " ".join(re.findall(r'"([^"]*(?:EMAIL#|DOCUMENT#|ACTION#| in week )[^"]*)"', _strip_plotlyjs(html))).lower()
    assert lane
    for bad in build_deny_list():
        assert bad not in lane


def test_p7_run_strip_since_run_log_and_fresh_label(tmp_path):
    """Item 6 (m7)."""
    h = _write_fixture(tmp_path / "history")
    db = tmp_path / "w.duckdb"
    con = duckdb.connect(str(db))
    con.execute("CREATE TABLE run_log (run_id VARCHAR, as_of_date DATE, stage VARCHAR, status VARCHAR, "
                "started_at TIMESTAMP, finished_at TIMESTAMP, rows_in INTEGER, rows_out INTEGER, detail VARCHAR, "
                "PRIMARY KEY (run_id, stage))")
    con.execute(f"INSERT INTO run_log VALUES ('r1','{WEEKS[-1]}','pull','OK','2026-03-01 10:00:00',NULL,NULL,1,NULL),"
                f"('r2','{WEEKS[-3]}','pull','OK','2026-02-22 10:00:00',NULL,NULL,1,NULL)")
    con.close()
    html = build_dashboard(h, tmp_path / "d.html", db).read_text(encoding="utf-8")
    assert f"run_log starts {WEEKS[-3]}" in html
    # the strip holds only the 3 weeks since run_log starts: one empty week (WEEKS[-2]), not 9
    strip = re.search(r'"name":"No run recorded \(empty\)".*?"x":\[(.*?)\]', html, re.S) or \
        re.search(r'"x":\[([^\]]*)\][^{}]*"name":"No run recorded \(empty\)"', html, re.S)
    assert strip and strip.group(1).count('"') == 2 and WEEKS[-2] in strip.group(1)
    assert '"text":["fresh"' in html  # live series with 0 weeks since last real observation
    assert '"text":["0"' not in html


def test_footer_working_tree_note(tmp_path, monkeypatch):
    """Item 7 (m8)."""
    h = _write_fixture(tmp_path / "history")
    monkeypatch.setattr(dash, "_history_dirty", lambda: True)
    assert "built from working tree (uncommitted)" in build_dashboard(h, tmp_path / "a.html", None).read_text(encoding="utf-8")
    monkeypatch.setattr(dash, "_history_dirty", lambda: False)
    assert "built from working tree" not in build_dashboard(h, tmp_path / "b.html", None).read_text(encoding="utf-8")


def test_how_to_lines_say_brown_not_amber(built):
    """Item 8 (m9)."""
    _, _, html = built
    page = _strip_plotlyjs(html).lower()
    assert "amber" not in page and "brown" in page


def test_p9_rules_over_time(built):
    """Item 9: stacked bars (live-only / reads placeholder / data gap), heat strip, note, replay marker."""
    h, _, html = built
    assert "Which playbook rules fired, week by week? (shadow only, not used in the budget)" in html
    assert "6 rules, 1 cannot run on today&#x27;s inputs" in html or "6 rules, 1 cannot run on today's inputs" in html
    assert "rules do not change any number on this page (decision D2 open)" in html
    for name in ("fired, live inputs only", "data gap, not a market signal", "[reads placeholder]"):
        assert name in html
    # heat strip rows: rules that fired at least once, grouped by bucket A, C, D, U (R003 never fires, R020 not evaluable)
    key = '"ticktext":["A \\u00b7 R002'
    assert key in html
    ticks, _ = json.JSONDecoder().raw_decode(html[html.index(key) + len('"ticktext":'):])
    assert ticks == ['A · R002 [reads placeholder]', 'C · R001', 'C · R010', 'U · R092 [data gap]']
    # market hits = n_fired - n_data_gap, never raw n_fired
    wk = pd.read_csv(h / "rules_weekly.csv")
    data = _replay(html)
    for i in (0, 5, 11):
        market = int(wk["n_fired"][i] - wk["n_data_gap"][i])
        assert f"{market} market hits ({int(wk['n_fired_live_only'][i])} on live inputs" in data["rules_line"][i]
    assert _text(html, "p1-rules").startswith("Rules fired (rules view, not in the budget): ")
    assert "1 data gap (not a market signal)" in _text(html, "p1-rules")
    assert len(_targets(html)["fig-p9"]) == 2


def test_p9_absent_files_message(tmp_path):
    h = _write_fixture(tmp_path / "history", rules=False)
    html = build_dashboard(h, tmp_path / "d.html", None).read_text(encoding="utf-8")
    assert "No rules history found" in html and "python -I -m ipos.history.rules" in html
    assert 'id="p9"' in html and 'id="fig-p9"' not in html
    assert "fig-p9" not in _targets(html)
    assert _text(html, "p1-week") == WEEKS[-1]
    # one of the two files missing is enough
    h2 = _write_fixture(tmp_path / "h2")
    (h2 / "rule_hits_history.csv").unlink()
    assert "No rules history found" in build_dashboard(h2, tmp_path / "e.html", None).read_text(encoding="utf-8")


def test_replay_updates_p3_titles_and_p4_lollipop(built):
    """Item 10: per-week module changes and score/base values are embedded; JS rewrites P3 titles and P4 traces."""
    h, _, html = built
    data = _replay(html)
    m = pd.read_csv(h / "module_history.csv")
    k, i = "Commodities", 7
    row = m[(m["module_id"] == k) & (m["as_of_date"] == WEEKS[i])].iloc[0]
    assert data["c4m"][k][i] == pytest.approx(row["change_4w"]) and data["c12m"][k][i] is None
    assert data["c4m"][k][2] is None  # no 4w change before week 4
    assert data["p3head"]["Credit"] == '<b title="Credit">Credit spreads</b> [placeholder-only]'
    assert data["p3head"]["FX"] == '<b title="FX">US dollar and FX</b> [partly placeholder]'
    js = next(x for x in html.split("<script>") if "function p3t(i)" in x)
    for needle in ("function p3t(i)", "function p4t(i)", "'annotations['+j+'].text'", "Plotly.restyle(el,{x:[[prev,now]]",
                   "p3t(i); p4t(i);", "D.mods[k][i-4]-D.base[i-4]", "D.disp_title[i]"):
        assert needle in js, needle
    assert "now vs 4 weeks ago" not in html
    assert f"Module score minus base budget: {WEEKS[-1]} vs 4 weeks before ({WEEKS[-5]})" in html


# ---------------------------------------------------------------- MA-20 (real-data shadow)
AFFECTED = ["Credit", "FX", "Fundamentals", "Liquidity", "RatesLiquidity"]
SHADOW_WEEKS = WEEKS[4:]  # earlier weeks have no shadow
CUT = 7                   # fixture weeks before WEEKS[CUT] count as "short window"


def _write_shadow(r):
    r.mkdir(parents=True, exist_ok=True)
    rows = []
    for n, wk in enumerate(SHADOW_WEEKS):
        i = n + 4
        row = dict(as_of_date=wk, base_placeholder=40.0 + i, base_real=35.0 + i, scaled_placeholder=20.0 + i,
                   scaled_real=17.0 + i, base_diff=-5.0, scaled_diff=-3.0 if i % 2 else 2.0)
        for j, k in enumerate(MODULES):
            ph = _mscore(j, i)
            diff = (10.0 + j) if k in AFFECTED else 0.0
            row[f"{k}_score_placeholder"] = ph
            row[f"{k}_score_real"] = ph - diff
            row[f"{k}_score_diff"] = -diff
            row[f"{k}_tilt_sign_differs"] = bool(k in AFFECTED and (i % 2 == 0 or k == "Credit"))
        rows.append(row)
    pd.DataFrame(rows).to_csv(r / "compare.csv", index=False)
    (r / "manifest.json").write_text(json.dumps({"as_of": WEEKS[-1]}), encoding="utf-8")
    return r


@pytest.fixture(scope="module")
def shadowed(tmp_path_factory):
    root = tmp_path_factory.mktemp("dash_shadow")
    h = _write_fixture(root / "history")
    r = _write_shadow(root / "history_real")
    mp = pytest.MonkeyPatch()
    mp.setattr(dash, "SHORT_WINDOW_END", WEEKS[CUT])
    try:
        out = _build_dashboard(h, root / "out" / "dashboard.html", None, r)
        html = out.read_text(encoding="utf-8")
    finally:
        mp.undo()
    return root, h, r, html


def _traces_json(html: str, div_id: str) -> list[dict]:
    m = re.search(rf'id="{div_id}".*?Plotly\.newPlot\(\s*"{div_id}",\s*(\[.*?\]),\s*\{{"', html, re.S)
    assert m, div_id
    return json.loads(m.group(1))


def test_loader_none_when_absent_and_affected_from_compare(tmp_path, shadowed):
    assert dash.load_real_shadow(tmp_path / "nope") is None
    assert dash.load_real_shadow(None) is None
    (tmp_path / "empty").mkdir()
    assert dash.load_real_shadow(tmp_path / "empty") is None
    sh = dash.load_real_shadow(shadowed[2])
    assert sh["affected"] == AFFECTED
    assert len(sh["compare"]) == len(SHADOW_WEEKS)
    assert sh["compare"]["Credit_tilt_sign_differs"].dtype == bool


def test_shadow_p1_line_and_labels(shadowed):
    _, _, _, html = shadowed
    line = __import__("html").unescape(_text(html, "p1-shadow"))
    assert line.startswith("With real FRED data for the 4 placeholders (shadow, not used): scaled ")
    assert f"scaled {17.0 + 11:.1f}, base {35.0 + 11:.1f}" in line
    # three biggest module changes: RatesLiquidity (+17), Liquidity (+16), Fundamentals (+14) are 3 of the 5
    assert "biggest module changes (placeholder -> real): RatesLiquidity" in line and line.count(" -> ") == 4  # 3 changes + the "placeholder -> real" key
    assert "Credit on short window" not in line  # latest week is after the cut
    assert "shadow, not used" in html and "real FRED shadow, not used" in html


def test_shadow_p2_dotted_lines_and_lighter_segment(shadowed):
    _, _, _, html = shadowed
    tr = _traces_json(html, "fig-p2")
    sh = [t for t in tr if "real FRED shadow, not used" in t.get("name", "")]
    names = [t["name"] for t in sh]
    assert "Base budget, real data (real FRED shadow, not used)" in names
    assert "Scaled budget, real data (real FRED shadow, not used)" in names
    assert any(n.startswith("Lighter: Credit on short window") for n in names)
    assert all(t["line"]["dash"] == "dot" for t in sh)
    late = next(t for t in sh if t["name"].startswith("Base budget"))
    assert late["x"][0] == WEEKS[CUT] and late["y"][-1] == pytest.approx(35.0 + 11)
    early = [t for t in sh if t["name"].startswith("Lighter")]
    assert early[0]["opacity"] < 1 and early[0]["x"][0] == WEEKS[4]


def test_shadow_p3_only_affected_modules_with_title(shadowed):
    _, _, _, html = shadowed
    tr = _traces_json(html, "fig-p3")
    sh = [t for t in tr if "real FRED data (shadow, not used)" in t.get("name", "")]
    assert {t["name"].split(" ")[0] for t in sh} == set(AFFECTED)
    assert all(t["line"]["dash"] == "dot" for t in sh)
    data = _replay(html)
    assert set(data["shadow"]["title"]) == set(AFFECTED)
    j = MODULES.index("Credit")
    assert data["shadow"]["title"]["Credit"][-1] == f"real-data shadow: {_mscore(j, 11) - (10.0 + j):.1f} (not used)"
    assert "real-data shadow: " in html.split('id="fig-p3"')[1].split("</section>")[0]
    assert "D.shadow.title[k][i]" in html


def test_shadow_p10_panel(shadowed):
    _, _, _, html = shadowed
    assert 'id="p10"' in html and 'id="fig-p10"' in html
    assert "How much do the placeholders bend the numbers?" in html
    assert html.count("How to read:") == 13 and html.count("Data date:") == 13
    p10 = html.split('id="p10"')[1].split("</section>")[0]
    assert "real FRED shadow, not used" in p10 and "Credit on short window" in p10 and "HY/IG" in p10
    tr = _traces_json(html, "fig-p10")
    left = [t for t in tr if t["type"] == "bar" and t.get("orientation") != "h"]
    assert sum(len(t["x"]) for t in left) == len(SHADOW_WEEKS)
    right = [t for t in tr if t.get("orientation") == "h"]
    flips = {}
    for t in right:
        for k, v in zip(t["y"], t["x"]):
            flips[k] = flips.get(k, 0) + v
    assert flips["Credit"] == len(SHADOW_WEEKS)
    assert flips["Commodities"] == 0 and set(flips) == set(MODULES)
    assert f"at least one module flips its tilt sign in {len(SHADOW_WEEKS)} of {len(SHADOW_WEEKS)} weeks" in html


def test_shadow_replay_json_carries_shadow_only_for_shadow_weeks(shadowed):
    _, _, _, html = shadowed
    data = _replay(html)["shadow"]
    i_late, i_early = len(WEEKS) - 1, 1
    assert data["scaled"][i_late] == pytest.approx(17.0 + 11) and data["base"][i_late] == pytest.approx(35.0 + 11)
    assert data["line"][i_late].startswith("With real FRED data for the 4 placeholders (shadow, not used)")
    assert data["line"][i_early] == "no shadow for this week"
    assert data["scaled"][i_early] is None and data["mods"]["Credit"][i_early] is None
    assert data["title"]["Credit"][i_early] == "real-data shadow: none this week"
    i_short = 5  # shadow week before the (patched) cut
    assert data["line"][i_short].endswith("(Credit on short window)")
    assert "if(D.shadow)set('p1-shadow',D.shadow.line[i]);" in html


def test_shadow_does_not_change_stored_numbers(shadowed, built):
    _, _, _, html = shadowed
    base = built[2]
    a, b = _replay(html), _replay(base)
    b_noshadow = {k: v for k, v in a.items() if k != "shadow"}
    assert b_noshadow == b
    for eid in ("p1-base", "p1-scaled", "p1-regime", "p1-conf"):
        assert _text(html, eid) == _text(base, eid)


def test_shadow_absent_message_and_page_unchanged(built, tmp_path):
    _, _, html = built  # built with real_dir=None
    assert _text(html, "p1-shadow") == "No real-data shadow found"
    assert 'id="p10"' not in html and "fig-p10" not in html
    page = _strip_plotlyjs(html)
    # P12 (MA-23) carries its own labelled shadow toggle, disabled with a message when history_real is absent
    page = re.sub(r'<section class="panel" id="p12">.*?</section>', "", page, flags=re.S).replace(dash.JS_P12, "")
    assert "shadow, not used" not in page and "real FRED" not in page and "real-data shadow:" not in page
    assert "shadow" not in _replay(html)
    assert html.count("How to read:") == 12
    missing = _build_dashboard(_write_fixture(tmp_path / "history"), tmp_path / "o.html", None,
                               tmp_path / "does_not_exist", None, None, "inline").read_text(encoding="utf-8")
    strip = lambda t: re.sub(r'<a href="[^"]*">Start page</a>', "", re.sub(r'<div id="gen-time">.*?</div>', "", t))  # the start-page link depends on where the file sits
    assert strip(missing) == strip(html)


def test_shadow_cli_flag(tmp_path):
    h = _write_fixture(tmp_path / "history")
    r = _write_shadow(tmp_path / "history_real")
    out = tmp_path / "x" / "dash.html"
    assert main(["--history", str(h), "--out", str(out), "--db", "none", "--real", str(r)]) == 0
    assert 'id="fig-p10"' in out.read_text(encoding="utf-8")


# ---------------------------------------------------------------- MA-22 (P11 index explorer)
def _registry_series():
    from ipos.config.load import load_registry
    return load_registry().entries


def _p11_history(h):
    """Rewrite series_history.csv with all 22 registry series (the 9 frozen ones are placeholders)."""
    ph = {"DTWEXBGS", "HY_OAS", "IG_OAS", "WALCL", "WRESBAL", "ICSA", "UMCSENT", "NFCI", "DFF"}
    mods = ["Commodities", "Credit", "EquityRisk", "FX", "Fundamentals", "GrowthRisk", "Liquidity", "RatesLiquidity"]
    rows = []
    for k, e in enumerate(_registry_series()):
        for i, wk in enumerate(WEEKS):
            rows.append(dict(as_of_date=wk, series_id=e.series_id, score=10.0 + 3 * i + k, confidence=75.0,
                             stale=e.series_id in ph, module_id=mods[k % 8] if e.series_id != "HY_OAS" else "Credit",
                             weight_in_module=0.5, data_state="placeholder" if e.series_id in ph else "live",
                             data_basis="placeholder" if e.series_id in ph else "real"))
    pd.DataFrame(rows).to_csv(h / "series_history.csv", index=False)
    return sorted(ph)


def _write_fact_weekly(path, ids, weeks, shadow_for=()):
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE fact_weekly (series_id VARCHAR, as_of_date DATE, value DOUBLE, vintage_id VARCHAR, "
                "obs_date DATE, ingested_at TIMESTAMP)")
    for k, sid in enumerate(ids):
        for i, wk in enumerate(weeks):
            v = (100.0 + k * 7 + i * 0.123456 + (50.0 if sid in shadow_for else 0.0))
            con.execute("INSERT INTO fact_weekly VALUES (?, ?, ?, 'v', ?, now())", [sid, wk, v, wk])
    con.close()


@pytest.fixture(scope="module")
def p11(tmp_path_factory):
    root = tmp_path_factory.mktemp("dash_p11")
    h = _write_fixture(root / "history")
    ph = _p11_history(h)
    ids = [e.series_id for e in _registry_series()]
    main, shadow = root / "w.duckdb", root / "shadow.duckdb"
    _write_fact_weekly(main, ids, WEEKS)
    _write_fact_weekly(shadow, ids, WEEKS, shadow_for=ph)
    w = _build_dashboard(h, root / "with_shadow.html", main, None, shadow)
    n = _build_dashboard(h, root / "no_shadow.html", main, None, None)
    return root, ph, w.read_text(encoding="utf-8"), n.read_text(encoding="utf-8"), w, h, main, shadow


def _p11json(html: str) -> dict:
    return json.loads(re.search(r'<script id="p11-data" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_p11_panel_present_and_after_p5(p11):
    _, _, html, _, *_ = p11
    assert 'id="p11"' in html and 'id="fig-p11"' in html and 'id="p11-select"' in html
    assert html.index('id="p5"') < html.index('id="p11"') < html.index('id="p6"')
    assert "How has one index moved" in html
    assert 'data-w="52"' in html and 'data-w="156"' in html and 'data-w="260"' in html
    assert "D3 default, not decided" in html.split('id="p11"')[1].split('id="p6"')[0]


def test_p11_json_holds_22_series_with_registry_meta(p11):
    _, ph, html, _, *_ = p11
    data = _p11json(html)
    assert len(data["series"]) == 22 and data["weeks"] == WEEKS
    reg = {e.series_id: e for e in _registry_series()}
    for r in data["series"]:
        e = reg[r["id"]]
        assert r["name"] == e.name and r["unit"] == e.unit and r["method"] == e.scoring_method
        assert r["hib"] == e.higher_is_better and len(r["v"]) == len(WEEKS) and len(r["s"]) == len(WEEKS)
        assert r["ph"] == (r["id"] in ph)
    # 4 significant digits: base 100 + 0.123456 * i
    r = next(x for x in data["series"] if x["id"] == "T10Y2Y")
    assert r["v"][1] == pytest.approx(r["v"][0] + 0.123, abs=0.06) and all(len(repr(x).replace(".", "").lstrip("0")) <= 5 for x in r["v"])


def test_p11_shadow_arrays_only_for_placeholders_with_shadow_db(p11):
    _, ph, html_w, html_n, *_ = p11
    w, n = _p11json(html_w), _p11json(html_n)
    for r in w["series"]:
        if r["id"] in ph:
            assert r["sh"] is not None and len(r["sh"]) == len(r["v"]) and r["sh"][0] != r["v"][0]
        else:
            assert r["sh"] is None
    assert w["has_shadow"] is True and n["has_shadow"] is False
    assert all(r["sh"] is None for r in n["series"]) and all(r["v"] for r in n["series"])
    assert "real FRED data (shadow, not used)" in html_w.split('id="p11"')[1].split('id="p6"')[0]
    assert "shadow, not used" not in _strip_plotlyjs(html_n).split('id="p11"')[1].split('id="p6"')[0]
    assert "[PLACEHOLDER] stand-in data" in html_n


def test_p11_default_is_first_module_first_series(p11):
    _, _, html, _, *_ = p11
    data = _p11json(html)
    first = data["series"][0]
    assert data["default"] == first["id"] and first["module"] == min(r["module"] for r in data["series"])
    assert f'<option value="{first["id"]}" selected>' in html
    assert first["id"] in re.search(r'id="p11-title"[^>]*>([^<]*)<', html).group(1)
    assert "[PLACEHOLDER]</option>" in html and "higher is better:" in html


def test_p11_title_changes_and_replay_hook(p11):
    _, _, html, _, *_ = p11
    data = _p11json(html)
    r = data["series"][0]
    title = dash.p11_title(data, r)
    assert f'unit: {r["unit"]}' in title and "4-week change" in title and "52-week change n/a" in title
    assert f'value {dash._sig_txt(r["v"][-1])}' in title
    assert "ipos_p11_week" in html and "window.ipos_p11_week(w)" in html
    targets = json.loads(re.search(r'<script id="replay-targets" type="application/json">(.*?)</script>', html).group(1))
    assert targets["fig-p11"] == [1]


def test_p11_page_size_under_12mb_and_offline(p11):
    *_, w, _h, _m, _s = p11
    assert w.stat().st_size < 12_000_000
    html = w.read_text(encoding="utf-8")
    assert html.count("<script src=") == 0 and html.count('id="plotlyjs"') == 1


def test_load_index_values_limits_weeks_and_read_only(p11):
    *_, h, main, shadow = p11
    ids = [e.series_id for e in _registry_series()]
    got = dash.load_index_values(main, shadow, weeks=5, placeholders={"HY_OAS"})
    assert got["weeks"] == WEEKS[-5:] and set(got["series"]) == set(ids)
    assert got["series"]["HY_OAS"]["shadow"] is not None and got["series"]["SPX"]["shadow"] is None
    inferred = dash.load_index_values(main, shadow, weeks=None)  # shadow differs -> placeholders found without a list
    assert inferred["series"]["HY_OAS"]["shadow"] is not None and inferred["series"]["SPX"]["shadow"] is None
    assert dash.load_index_values(main, None)["has_shadow"] is False
    assert dash.load_index_values(None)["series"] == {}
    assert dash._sig(1234.5678) == 1235 and dash._sig(0.00123456) == 0.001235 and dash._sig(float("nan")) is None


def test_p11_without_warehouse_shows_scores_only(tmp_path):
    h = _write_fixture(tmp_path / "history")
    html = build_dashboard(h, tmp_path / "o.html", None).read_text(encoding="utf-8")
    data = _p11json(html)
    assert data["has_raw"] is False and "raw values unavailable" in html
    assert all(any(x is not None for x in r["s"]) for r in data["series"])


# ---------------------------------------------------------------------------
# P12 (MA-23): which areas move together, and which moved first
# ---------------------------------------------------------------------------
P12_WEEKS = 60


@pytest.fixture(scope="module")
def p12(tmp_path_factory):
    """60 weeks with wobbling module scores (enough for the 26w and 52w windows), plus a real-FRED shadow folder."""
    root = tmp_path_factory.mktemp("dash_p12")
    mp, me = pytest.MonkeyPatch(), sys.modules[__name__]
    mp.setattr(me, "WEEKS", [d.strftime("%Y-%m-%d") for d in pd.date_range("2025-01-03", periods=P12_WEEKS, freq="7D")])
    mp.setattr(me, "N_WEEKS", P12_WEEKS)
    mp.setattr(me, "_mscore", lambda j, i: 30.0 + 5.0 * j + 1.7 * i + 6.0 * math.sin(i * (j + 1) * 0.7 + j))
    try:
        h = _write_fixture(root / "history", research=False, manifest=False, rules=False)
        real = root / "real"
        real.mkdir()
        m = pd.read_csv(h / "module_history.csv")
        m["n_live"] = m["n_series"]
        m["placeholder_weight_share"] = 0.0
        m.to_csv(real / "module_history.csv", index=False)
        pd.read_csv(h / "budget_history.csv").to_csv(real / "budget_history.csv", index=False)
        s = pd.read_csv(h / "series_history.csv")
        s["data_state"], s["data_basis"], s["stale"] = "live", "real", False
        s.to_csv(real / "series_history.csv", index=False)
        with_shadow = _build_dashboard(h, root / "with.html", None, real)
        without = _build_dashboard(h, root / "without.html", None, None)
    finally:
        mp.undo()
    return with_shadow.read_text(encoding="utf-8"), without.read_text(encoding="utf-8")


def _p12_section(html: str) -> str:
    m = re.search(r'<section class="panel" id="p12">.*?</section>', html, re.S)
    assert m
    return m.group(0)


def _p12json(html: str) -> dict:
    return json.loads(re.search(r'<script id="p12-data" type="application/json">(.*?)</script>', html, re.S).group(1))


def test_p12_panel_after_p4_before_p5_with_controls_and_guide(p12):
    html, _ = p12
    assert html.index('id="p4"') < html.index('id="p12"') < html.index('id="p5"')
    sec = _p12_section(html)
    for eid in ("fig-p12-corr", "fig-p12-lag", "fig-p12-div", "p12-window", "p12-ref", "p12-shadow"):
        assert f'id="{eid}"' in sec, eid
    assert "Which areas move together, and which moved first?" in sec
    assert '<option value="26">26 weeks</option>' in sec and '<option value="52">52 weeks</option>' in sec
    assert "include placeholder-only modules (real FRED shadow, not used)" in sec
    assert "a peak at lag +k means this area moved k weeks before the base budget (live modules only) in this sample" in sec
    assert "ipos_p12_week" in html  # the week replay (P8) reaches P12
    assert "26-week window ending" in _text(html, "p12-corr-note") and "26 weeks used" in _text(html, "p12-corr-note")
    assert "weekly changes" in _text(html, "p12-lag-note") and "59 weekly changes" in _text(html, "p12-lag-note")


def test_p12_wording_has_no_forecast_or_trade_words(p12):
    html, _ = p12
    visible = re.sub(r"<script.*?</script>", " ", _p12_section(html), flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    assert not re.search(r"predict|signal|\bbuy\b|\bsell\b|forecast", visible, re.I), visible
    assert not re.search(r"predict|signal|\bbuy\b|\bsell\b", dash.JS_P12, re.I)
    assert "moved before" in visible or "moved k weeks before" in visible


def test_p12_default_excludes_placeholder_only_and_shadow_includes_them(p12):
    html, _ = p12
    p = _p12json(html)
    assert p["excluded"] == sorted(PLACEHOLDER_ONLY)
    live = sorted(set(MODULES) - PLACEHOLDER_ONLY)
    assert p["default"]["modules"] == live
    assert p["shadow"]["modules"] == MODULES
    assert p["default"]["n_weeks"] == P12_WEEKS and p["shadow"]["n_weeks"] == P12_WEEKS
    n = len(live)
    flat26, flat52 = p["default"]["corr"]["26"], p["default"]["corr"]["52"]
    assert flat26[24] is None and len(flat26[-1]) == n * n and flat26[-1][0] == 1.0
    assert flat52[50] is None and flat52[-1] is not None
    # the visible heatmap labels carry no placeholder-only module in the default state
    corr_fig = re.search(r'id="fig-p12-corr".*?</script>', html, re.S).group(0)
    assert json.loads(re.search(r'"y":(\[[^\]]*\])', corr_fig).group(1)) == live
    assert "left out as placeholder-only: Credit, Fundamentals, Liquidity" in _text(html, "p12-corr-note")
    assert "(shadow, not used)" in dash.JS_P12 and "SHADOW: real FRED data (history_real), not used" in dash.JS_P12


def test_p12_lag_heatmap_spans_minus_12_to_plus_12_and_top4_inputs(p12):
    html, _ = p12
    d = _p12json(html)["default"]
    assert d["lags"][0] == -12 and d["lags"][-1] == 12 and len(d["lags"]) == 25
    assert set(d["leadlag"]) == {"live_only_budget", "base_budget", "SPX_score"}
    assert len(d["leadlag"]["base_budget"]["z"]) == 5 and len(d["leadlag"]["base_budget"]["z"][0]) == 25
    assert d["leadlag"]["base_budget"]["n"][0][12] == P12_WEEKS - 1  # lag 0: 59 weekly changes
    assert d["leadlag"]["base_budget"]["n"][0][0] == P12_WEEKS - 1 - 12
    assert all(len(t) <= 4 for t in d["top"]) and len(d["top"][-1]) == 4
    # live inputs of live modules only: the placeholder series HY_OAS, DTWEXBGS, ICSA, WALCL never appear by default
    assert not {r[0] for t in d["top"] for r in t} & {"HY_OAS", "DTWEXBGS", "ICSA", "WALCL"}
    assert "weekly changes" in _text(html, "p12-peaks") and "chance" in _text(html, "p12-peaks")


def test_p12_without_shadow_disables_toggle_and_says_so(p12):
    _, html = p12
    sec = _p12_section(html)
    assert 'id="p12-shadow" disabled' in sec
    assert "No real FRED shadow history found" in sec
    assert _p12json(html)["shadow"] is None


def test_p12_inline_json_has_no_nan_and_page_stays_offline(p12):
    html, _ = p12
    raw = re.search(r'<script id="p12-data" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert "NaN" not in raw and "Infinity" not in raw
    assert "https://cdn" not in _strip_plotlyjs(html)


# ---------------------------------------------------------------------------
# MA-26: artefact weeks (holiday Fridays), P11 headline, short-window cut, P12 reference/verdict, labels
# ---------------------------------------------------------------------------
STALE_WEEKS = [WEEKS[3], WEEKS[-1]]


def _vintage_db(path, stale_weeks, ids=("S0", "S1", "S2", "S3")):
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE dim_series (series_id VARCHAR, enabled BOOLEAN)")
    con.execute("CREATE TABLE fact_weekly (series_id VARCHAR, as_of_date DATE, value DOUBLE, vintage_id VARCHAR, "
                "obs_date DATE, ingested_at TIMESTAMP)")
    for sid in ids:
        con.execute("INSERT INTO dim_series VALUES (?, TRUE)", [sid])
        for i, wk in enumerate(WEEKS):
            con.execute("INSERT INTO fact_weekly VALUES (?, ?, ?, ?, ?, now())",
                        [sid, wk, 100.0 + i, f"{sid}@{'2026-10-02' if wk in stale_weeks else '2026-12-04'}", wk])
    con.close()
    return path


@pytest.fixture(scope="module")
def artefact(tmp_path_factory):
    root = tmp_path_factory.mktemp("dash_artefact")
    h = _write_fixture(root / "history")
    db = _vintage_db(root / "w.duckdb", STALE_WEEKS)
    out = _build_dashboard(h, root / "out.html", db, None)
    return out.read_text(encoding="utf-8")


def test_artefact_weeks_hatched_on_p2_p3_p11_with_hover_note(artefact):
    html = artefact
    note = "stale-vintage data in this week (holiday Friday); fix drafted, see docs/machine-a/holiday-vintage-fix.md"
    for div_id, n_traces in (("fig-p2", 1), ("fig-p3", 8), ("fig-p11", 1)):
        bars = [t for t in _traces_json(html, div_id) if t.get("name") == dash.ARTEFACT_NAME]
        assert len(bars) == n_traces, div_id
        assert all(t["x"] == STALE_WEEKS and t["hovertemplate"] == note + "<extra></extra>" for t in bars), div_id
        assert all(t["marker"]["pattern"]["shape"] == "/" for t in bars)
    assert "2 holiday-Friday weeks hold stale-vintage data" in html
    assert "https://cdn" not in _strip_plotlyjs(html) and html.count('id="plotlyjs"') == 1


def test_artefact_p1_line_follows_the_selected_week(artefact):
    html = artefact
    rep = _replay(html)
    assert [i for i, t in enumerate(rep["artefact"]) if t] == [3, N_WEEKS - 1]
    assert rep["artefact"][3] == dash.ARTEFACT_P1
    p1 = re.search(r'<p class="warn" id="p1-artefact"([^>]*)>([^<]*)</p>', html)
    assert p1 and "display:none" not in p1.group(1) and p1.group(2) == dash.ARTEFACT_P1  # latest week is an artefact week
    assert "p1-artefact" in dash.JS and "D.artefact[i]" in dash.JS
    assert "holiday-vintage check: 2 weeks" in html


def test_artefact_p12_excludes_weeks_and_says_how_many(artefact):
    html = artefact
    p = _p12json(html)
    assert p["artefact_weeks"] == STALE_WEEKS and p["default"]["n_excluded"] == 2
    assert p["default"]["n_changes"] == (N_WEEKS - 1) - 3  # changes into/out of week 3 and the (last) week 11 are dropped
    assert "2 artefact weeks excluded" in html.split('id="p12-corr-note"')[1].split("</p>")[0]
    assert "2 artefact weeks excluded" in html.split('id="p12-lag-note"')[1].split("</p>")[0]
    assert "artefact weeks excluded" in dash.JS_P12 and "n_used" in dash.JS_P12


def test_no_warehouse_skips_the_check_with_a_note_and_no_hatch(built):
    _, _, html = built
    assert dash.ARTEFACT_NAME not in html
    assert "holiday-vintage check skipped" in html.lower()
    assert re.search(r'id="p1-artefact" style=display:none>', html)
    assert "Correlations include any stale-vintage holiday weeks." in _p12_section(html)
    assert all(t == "" for t in _replay(html)["artefact"])


# ---- F2 / F3 (P11)
def test_p11_headline_for_placeholder_series_says_stand_in_and_shows_real_value(p11):
    _, ph, html, _, *_ = p11
    data = _p11json(html)
    r = next(x for x in data["series"] if x["ph"] and x["sh"])
    t = dash.p11_title(data, r)
    first, second = t.split("\n")[1], t.split("\n")[2]
    assert f"Latest ({data['weeks'][-1]}): stand-in value {dash._sig_txt(r['v'][-1])}" in first
    assert second == ("[PLACEHOLDER] stand-in value above is frozen; real FRED value (shadow, not used): "
                      f"{dash._sig_txt(r['sh'][-1])} on {data['weeks'][-1]}")
    live = next(x for x in data["series"] if not x["ph"])
    lt = dash.p11_title(data, live)
    assert "stand-in" not in lt and "[PLACEHOLDER]" not in lt
    assert "stand-in value above is frozen" in dash.JS_P11 and "P.shadow_value_label" in dash.JS_P11
    assert data["shadow_value_label"] == "real FRED value (shadow, not used)"


def test_p11_shadow_note_only_for_series_with_a_shadow_line(p11):
    _, _, html, no_shadow_html, *_ = p11
    assert re.search(r'id="p11-shadow-note" style=display:none>', html)  # default series (live) has no purple line
    assert 'id="p11-shadow-note"' not in no_shadow_html
    assert "p11-shadow-note" in dash.JS_P11 and "style.display=hasSh" in dash.JS_P11


# ---- F4
def _hy_frame(n):
    return pd.DataFrame({"as_of_date": pd.date_range("2024-01-05", periods=n, freq="7D"), "series_id": "HY_OAS",
                         "score": 50.0})


def test_short_window_end_is_the_first_week_with_52_observations():
    f = _hy_frame(60)
    assert dash.short_window_end(f) == "2024-12-27"  # the 52nd weekly row
    assert dash.short_window_end(f, min_obs=3) == "2024-01-19"
    assert dash.short_window_end(_hy_frame(51)) is None and dash.short_window_end(None) is None
    other = f.assign(series_id="X")
    assert dash.short_window_end(other) is None
    assert dash.SHORT_WINDOW_END == "2024-12-06"  # the default for the live history_real (52nd HY_OAS row)


def test_build_takes_the_cut_from_the_real_history_and_words_the_p10_caveat(tmp_path, monkeypatch):
    h = _write_fixture(tmp_path / "history")
    r = _write_shadow(tmp_path / "history_real")
    for f in ("module_history.csv", "budget_history.csv", "series_history.csv"):
        (r / f).write_bytes((h / f).read_bytes())
    monkeypatch.setattr(dash, "SHORT_WINDOW_END", "1999-01-01")
    monkeypatch.setattr(dash, "short_window_end", lambda series: WEEKS[CUT])
    html = _build_dashboard(h, tmp_path / "o.html", None, r).read_text(encoding="utf-8")
    p10 = html.split('id="p10"')[1].split("</section>")[0]
    assert dash.SHORT_WINDOW_END == "1999-01-01"  # the build restores the module default after use
    assert f"weeks before {WEEKS[CUT]} ({CUT - 4} weeks, drawn lighter) have under 52 weeks of HY/IG window; " in p10
    assert f"every week before {WEEKS[-1]} has less than the 156-week scoring window, so Credit differences before then may be exaggerated." in p10
    assert "overstate" not in p10


# ---- F5 / F6 (P12)
def test_p12_default_reference_is_the_live_only_budget_with_labelled_options(p12):
    html, _ = p12
    p = _p12json(html)
    sec = _p12_section(html)
    assert p["default_ref"] == "live_only_budget" and list(p["default"]["leadlag"])[0] == "live_only_budget"
    opts = re.search(r'<select id="p12-ref">(.*?)</select>', sec).group(1)
    assert opts.index("live_only_budget") < opts.index("base_budget") < opts.index("SPX_score")
    assert '<option value="live_only_budget">base budget (live modules only)</option>' in opts
    assert '<option value="base_budget">base budget (includes the 3 placeholder-only modules)</option>' in opts
    assert "of the live-modules budget is built" not in sec  # wording check below
    assert "the live-modules budget is built from the same module scores" in _text(html, "p12-peaks")
    assert "against the weekly change of the base budget (live modules only)" in _text(html, "p12-lag-note")
    assert "st.ref=P.default_ref" in dash.JS_P12


def test_p12_lag_verdict_sentence_and_numbers_in_cells(p12):
    html, _ = p12
    p = _p12json(html)
    v = __import__("html").unescape(re.search(r'id="p12-verdict"[^>]*><b>([^<]*)</b>', html).group(1))
    assert "chance band" in v
    assert v.startswith(("No area moved clearly before the budget in this sample (largest |r| at a lag above 0: ",
                         "Beyond the chance band: "))
    assert p["default"]["verdict"]["live_only_budget"] == v
    lag_fig = re.search(r'id="fig-p12-lag".*?</script>', html, re.S).group(0)
    assert '"texttemplate":"%{z:.2f}"' in lag_fig  # numbers in the heatmap cells
    assert "p12-verdict" in dash.JS_P12 and "v.verdict" in dash.JS_P12


# ---- F7 / F8 / F9
def test_p12_top_inputs_skip_zero_weight_series_in_the_page(tmp_path):
    h = _write_fixture(tmp_path / "history")
    s = pd.read_csv(h / "series_history.csv")
    s.loc[s["series_id"] == "SPX", "weight_in_module"] = 0.0
    s.to_csv(h / "series_history.csv", index=False)
    html = _build_dashboard(h, tmp_path / "o.html", None, None).read_text(encoding="utf-8")
    assert "SPX" not in {r[0] for t in _p12json(html)["default"]["top"] for r in t}


def test_p12_date_line_names_the_real_fred_shadow_not_used(p12):
    html, _ = p12
    m = re.search(r'<p class="date">Data date: ([^<]*)</p>', _p12_section(html))
    assert "(real FRED shadow, not used: " in m.group(1) and "(shadow: " not in m.group(1)


def test_shadow_p3_traces_use_the_shadow_purple_not_the_module_hue(shadowed):
    _, _, _, html = shadowed
    sh = [t for t in _traces_json(html, "fig-p3") if "real FRED data (shadow, not used)" in t.get("name", "")]
    assert sh and {t["line"]["color"] for t in sh} == {dash.SHADOW_COLORS["base"]}
    assert "Dotted purple line" in html and "(placeholder -> real)" in __import__("html").unescape(_text(html, "p1-shadow"))


def test_v3_plotly_file_nav_plain_titles_and_run_stamp(tmp_path):
    """v3: plotly.js is one shared file next to the page, a sticky section bar with plain names, no P-codes in titles, a run stamp and a start-page link."""
    h = _write_fixture(tmp_path / "history")
    out = tmp_path / "sub" / "dashboard.html"
    _build_dashboard(h, out, None, None, None, None, "file")
    html = out.read_text(encoding="utf-8")
    assert (out.parent / "plotly.min.js").stat().st_size > 1_000_000
    assert '<script id="plotlyjs" src="plotly.min.js"></script>' in html and "Plotly.newPlot" in html and len(html) < 3_000_000
    nav = re.search(r'<nav class="stickynav".*?</nav>', html, flags=re.S).group(0)
    for plain in ("Verdict", "What changed", "Macro areas", "Sectors", "Research", "Holdings", "Budget history"):
        assert f">{plain}</a>" in nav
    assert not re.search(r"<h2[^>]*>\s*P\d+ ·", html) and 'title="internal panel id P3"' in html
    assert "(prototype)" not in html and "Slice 1" not in html
    stamp = re.search(r'<div id="gen-time">.*?</div>', html, flags=re.S).group(0)
    assert "Run stamp:" in stamp and "newest market week" in stamp and "Start page" in stamp
