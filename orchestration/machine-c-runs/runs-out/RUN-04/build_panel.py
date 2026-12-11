"""RUN-04: build ONE self-contained HTML panel (panel.html) from files only.
Reads highlights.json, verify_result.json, snapshot.json, calendar.yaml (+ RUN-02 text for the 0.80 constant).
Every number printed is produced here from a file and shown with a small source key.
Standard library only; run with the Windows interpreter: python -I build_panel.py"""
import json
import re
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(r"C:\GitDev\Investment")
OUT = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "RUN-04"
SNAP = ROOT / "data" / "exports" / "snapshots" / "2026-12-04" / "snapshot.json"
CAL = ROOT / "configs" / "calendar.yaml"
RUN02 = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "RUN-02_machine_map.md"
TODAY = date(2026, 12, 10)  # ingest date fixed by the task

hl = json.loads((OUT / "highlights.json").read_text(encoding="utf-8"))
vr = json.loads((OUT / "verify_result.json").read_text(encoding="utf-8"))
snap = json.loads(SNAP.read_text(encoding="utf-8"))
cal_text = CAL.read_text(encoding="utf-8")
run02 = RUN02.read_text(encoding="utf-8")
recs = hl["records"]
ver = {x["id"]: x for x in vr["records"]}

# ---------- computed values (each with a source key) ----------
ind = {i["id"]: i for i in snap["indicators"]}
mod = {m["module"]: m for m in snap["modules"]}
stance = snap["overall"]["stance_vector"]
gate = snap["macro_portfolio_decision"]["gating"]
contra = {c["id"]: c for c in snap["contradictions"]}
snap_asof = date.fromisoformat(snap["as_of"])
snap_age = (TODAY - snap_asof).days

# FOMC dates from calendar.yaml (no yaml lib: regex inside the FOMC block)
m = re.search(r'name:\s*"FOMC decision".*?dates:\s*\[(.*?)\]', cal_text, re.S)
fomc = sorted(date.fromisoformat(d) for d in re.findall(r"\d{4}-\d{2}-\d{2}", m.group(1)))
nxt = next((d for d in fomc if d >= TODAY), None)
prev = max((d for d in fomc if d < TODAY), default=None)
cb_names = [n for n in ("ECB", "BoE", "BoJ", "PBoC", "Bank of England", "Bank of Japan") if n in cal_text]

# 0.80 sector multiplier constant, read from RUN-02 text (B2 row)
mult = re.search(r"multiplies its tilt by (0\.\d+)", run02).group(1)

# source age (year not stated in source; charts end Mar 2026 -> inferred 2026)
said_day, said_month = 21, 3
source_year_inferred = 2026
source_age = (TODAY - date(source_year_inferred, said_month, said_day)).days

dur = stance["duration"]
eqs = stance["equity"]
rl = mod["RatesLiquidity"]
gr = mod["GrowthRisk"]
eqm = mod["EquityRisk"]


def sgn(x):
    return "negative" if x < 0 else ("positive" if x > 0 else "zero")


def k(key):
    return f'<small class="k">[{escape(key)}]</small>'


def num(val, key, fmt="{}"):
    return f"<b>{escape(fmt.format(val))}</b> {k(key)}"


def stale_badge(i):
    return '<span class="b bad">STALE</span>' if i["stale"] else '<span class="b ok">fresh</span>'


def indicator_cell(i):
    v = num(i["value"], f"snapshot.indicators[{i['id']}].value", "{:.3f}")
    d4 = num(i["delta_4w"], f"snapshot.indicators[{i['id']}].delta_4w", "{:+.2f}")
    flag = stale_badge(i) + " " + k(f"snapshot.indicators[{i['id']}].stale")
    return f"{escape(i['id'])} = {v}; 4-week change {d4}; {flag}; value date {escape(snap['as_of'])} {k('snapshot.as_of')} (series observation date: not available in snapshot)"


# ---------- section builders ----------
def cards():
    out = []
    for r in recs:
        v = ver[r["id"]]["verified"]
        badge = '<span class="b ok">quote verified</span>' if v else '<span class="b bad">NOT VERIFIED</span>'
        exp = "none (" + escape(r["expires_reason"]) + ")" if r["expires_at"] is None else escape(r["expires_at"])
        out.append(
            f'<div class="card"><div class="row"><span class="tag">{escape(r["id"])} · {escape(r["highlight_type"])}</span>{badge}</div>'
            f'<p class="meta">entity: {escape(r["entity"])} · direction: <b>{escape(r["direction"])}</b> · receiver: <b>{escape(r["receiver"])}</b> · confidence in source words: “{escape(r["stated_confidence"])}”</p>'
            f'<blockquote>“{escape(r["quote"])}” <small class="k">[highlights.json {escape(r["id"])}.quote_line = {r["quote_line"]}; verify_result.json]</small></blockquote>'
            f'<p class="meta">expiry: {exp}</p>'
            f'<p class="why">{escape(r["why_it_matters"])}</p></div>'
        )
    return "\n".join(out)


def next_event_cell():
    if nxt is None:
        pv = ""
        if prev:
            pv = f" Last listed FOMC date {num(prev.isoformat(), 'calendar.yaml FOMC dates (max)')} passed {num((TODAY - prev).days, 'computed: 2026-12-10 minus last FOMC date')} day(s) ago."
        cb = "" if cb_names else " No ECB, BoE, BoJ or PBoC meeting dates exist in the calendar."
        return ("<b>Next central-bank meeting: not available</b> (calendar lists FOMC dates only up to its last entry)." + pv + cb)
    return f"Next FOMC {num(nxt.isoformat(), 'calendar.yaml FOMC dates')} in {num((nxt - TODAY).days, 'computed days')} days."


def block(r, source_expects, market_html, ipos_html, extra=""):
    return (
        f'<div class="cmp"><h3>{escape(r["id"])} · {escape(r["highlight_type"])} <span class="b {"ok" if ver[r["id"]]["verified"] else "bad"}">'
        f'{"verified" if ver[r["id"]]["verified"] else "NOT VERIFIED"}</span></h3>'
        f'<div class="grid"><div class="col"><h4>Source expects</h4>{source_expects}</div>'
        f'<div class="col"><h4>Market data shows</h4>{market_html}</div>'
        f'<div class="col"><h4>IPOS computes</h4>{ipos_html}</div>'
        f'<div class="col"><h4>Next event</h4>{next_event_cell()}</div></div>{extra}</div>'
    )


def rec(i):
    return next(r for r in recs if r["id"] == i)


def compare_blocks():
    out = []
    r1 = rec("R1")
    same1 = "same direction as" if dur < 0 else "not aligned with"
    out.append(block(
        r1,
        f'Policy rates to rise (direction <b>{escape(r1["direction"])}</b>). No size, no date, no meeting named '
        f'(magnitude null, horizon null) {k("highlights.json R1.magnitude/horizon")}.',
        "<ul><li>" + indicator_cell(ind["DFF"]) + "</li><li>" + indicator_cell(ind["DGS10"]) + "</li>"
        '<li>Market-implied probability of a hike: <b>not available</b> (needs fed funds futures or OIS feed).</li>'
        '<li>2-year yield: <b>not available</b> (series not in the active registry).</li></ul>',
        f'<ul><li>Duration stance {num(dur, "snapshot.overall.stance_vector.duration", "{:+.4f}")} ({sgn(dur)}): {same1} a tightening view in sign only.</li>'
        f'<li>RatesLiquidity module score {num(rl["score"], "snapshot.modules[RatesLiquidity].score", "{:.1f}")}, tilt {num(rl["tilt"], "snapshot.modules[RatesLiquidity].tilt", "{:+.4f}")}, confidence {num(rl["confidence"], "snapshot.modules[RatesLiquidity].confidence", "{:.1f}")}.</li></ul>'
    ))
    r2 = rec("R2")
    flat = ind["T10Y2Y"]["delta_4w"] < 0
    mg = r2["magnitude"]
    out.append(block(
        r2,
        f'Rising rate expectations plus falling term premia flatten the curve and point to a growth shock. Source number: US 10-2 spread narrowed by {num(mg["value"], "highlights.json R2.magnitude.value")} {escape(mg["unit"])} since early February (source window, not comparable with the IPOS window).',
        "<ul><li>" + indicator_cell(ind["T10Y2Y"]) + f"</li><li>Curve over the last 4 weeks: <b>{'flatter' if flat else 'steeper or unchanged'}</b> (computed from delta_4w); 12-week change {num(ind['T10Y2Y']['delta_12w'], 'snapshot.indicators[T10Y2Y].delta_12w', '{:+.2f}')}.</li>"
        f"<li>Curve level: {'positive (not inverted)' if ind['T10Y2Y']['value'] > 0 else 'inverted'}.</li>"
        '<li>Market-implied recession probability: <b>not available</b> (needs a survey or market-implied feed).</li></ul>',
        f'<ul><li>GrowthRisk module score {num(gr["score"], "snapshot.modules[GrowthRisk].score", "{:.1f}")}, tilt {num(gr["tilt"], "snapshot.modules[GrowthRisk].tilt", "{:+.4f}")}.</li>'
        f'<li>Growth stance {num(stance["growth"], "snapshot.overall.stance_vector.growth", "{:+.4f}")}; risk budget {num(snap["overall"]["risk_budget"], "snapshot.overall.risk_budget", "{:.1f}")}, regime <b>{escape(snap["regime"]["label"])}</b> {k("snapshot.regime.label")}, scaler {num(snap["regime"]["risk_scaler"], "snapshot.regime.risk_scaler")}.</li></ul>'
    ))
    return "\n".join(out)


def portfolio_rows():
    r3, r4 = rec("R3"), rec("R4")
    eq_rel = "the opposite sign to" if eqs > 0 else "the same sign as"
    du_rel = "the same sign as" if dur < 0 else "the opposite sign to"
    c = contra["EQ_vs_RATES"]
    rows = [
        ("Research notes of type watch (R1, R2, R5)",
         "A text row in the Watch Register. No number changes (RUN-02 §5 step 10: a WATCH changes nothing).",
         "A watch flag that also shows the live market value and the distance to the stated view. Owner approves the flag. Still no number consumed."),
        ("Sector multiplier",
         f"Only an OPEN sector ACTION multiplies a cluster tilt by {num(mult, 'RUN-02_machine_map.md B2 row')}. No rates or FX cluster exists. This pilot files no ACTION, so nothing moves. Open ACTION count today {num(gate['active_open_actions_count'], 'snapshot.macro_portfolio_decision.gating.active_open_actions_count')}.",
         "No change to the multiplier rule."),
        (f"Duration stance (R4: {escape(r4['direction'])}, short-to-mid)",
         f"Stance {num(dur, 'snapshot.overall.stance_vector.duration', '{:+.4f}')} stays as computed. The source view has {du_rel} the stance.",
         "Show the source view beside the computed stance as a labelled scenario. A capped, expiring tilt only after owner approval. Cap size: not set (owner decision)."),
        (f"Equity read (R3: {escape(r3['direction'])})",
         f"Equity stance {num(eqs, 'snapshot.overall.stance_vector.equity', '{:+.4f}')}, EquityRisk score {num(eqm['score'], 'snapshot.modules[EquityRisk].score', '{:.1f}')}. The source view has {eq_rel} the stance. Contradiction EQ_vs_RATES fired {num(c['weeks_fired'], 'snapshot.contradictions[EQ_vs_RATES].weeks_fired')} of {num(c['weeks_observed'], 'snapshot.contradictions[EQ_vs_RATES].weeks_observed')} weeks.",
         "A disagreement line next to the existing contradiction. A capped, expiring watch flag after owner approval. Target weights stay as computed."),
        ("Risk budget and regime",
         f"Unchanged: {num(snap['overall']['risk_budget'], 'snapshot.overall.risk_budget', '{:.1f}')} ({escape(snap['regime']['label'])}); macro confidence gate {escape(gate['confidence_gate'])} at {num(gate['confidence_value'], 'snapshot.macro_portfolio_decision.gating.confidence_value')}.",
         "Unchanged. Regime input is the S&amp;P series only."),
        ("Orders and tickets",
         "None created by research items.",
         "None. IPOS never places an order; the owner decides by hand. Everything proposed here is information."),
    ]
    return "\n".join(f"<tr><th scope='row'>{a}</th><td>{b}</td><td>{c}</td></tr>" for a, b, c in rows)


def gaps():
    g = [
        f"No market-implied rate probability: the repo has no futures or OIS source (orchestration/machine-c-runs/runs-out/RUN-02_machine_map.md:154). Shown as “not available”.",
        f"The calendar has no later FOMC date after {prev.isoformat() if prev else 'n/a'} and no ECB, BoE, BoJ or PBoC meetings (configs/calendar.yaml:38-39).",
        "The snapshot carries a stale flag but no observation date per indicator, so a value date cannot be shown (data/exports/snapshots/2026-12-04/snapshot.json: indicators[].stale; no date key). DFF is flagged STALE.",
        f"The source says '21. MÄRZ' without a year. If 2026 (charts end Mar 2026), it is {source_age} days old at ingest. RUN-03 requires a default expiry for null horizons but sets no value (orchestration/machine-c-runs/runs-out/RUN-03_best_practice.md:39).",
        "The Watch Register panel is text only: no live value and no distance to the stated view (orchestration/machine-c-runs/runs-out/RUN-02_machine_map.md:135).",
        "No rates or FX cluster exists for the sector multiplier, so rates, equity and gold views cannot reach a number through it (orchestration/machine-c-runs/runs-out/RUN-02_machine_map.md:107).",
    ]
    return "\n".join(f"<li>{escape(x)}</li>" for x in g)


CSS = """
:root{--bg:#fff;--fg:#1b1f24;--mut:#5b6570;--card:#f4f6f8;--line:#d5dbe1;--acc:#1f5fbf;--ok:#1a7f37;--bad:#b42318;--okbg:#dcfce7;--badbg:#fee4e2}
@media (prefers-color-scheme:dark){:root{--bg:#10151b;--fg:#e6eaee;--mut:#9aa6b2;--card:#18202a;--line:#2b3644;--acc:#6ea8ff;--ok:#6ee7a0;--bad:#ff9b92;--okbg:#12361f;--badbg:#4a1d19}}
*{box-sizing:border-box}
body{margin:0;padding:12px;background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,Segoe UI,Arial,sans-serif;max-width:1000px;margin-inline:auto}
h1{font-size:1.3rem;margin:.2rem 0}h2{font-size:1.1rem;margin:1.6rem 0 .5rem;border-bottom:1px solid var(--line);padding-bottom:.2rem}
h3{font-size:1rem;margin:.2rem 0 .5rem}h4{font-size:.8rem;text-transform:uppercase;letter-spacing:.04em;color:var(--mut);margin:0 0 .3rem}
.k{color:var(--mut);font-size:.68rem;font-weight:400;word-break:break-all}
.sub{color:var(--mut);font-size:.85rem}
.flow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:.6rem 0}
.flow span.s{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:4px 8px;font-size:.85rem}
.flow span.a{color:var(--mut)}
.card,.cmp{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px;margin:.6rem 0}
.row{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center}
.tag{font-weight:600;color:var(--acc)}
.b{display:inline-block;padding:1px 7px;border-radius:10px;font-size:.72rem;font-weight:600}
.b.ok{background:var(--okbg);color:var(--ok)}.b.bad{background:var(--badbg);color:var(--bad)}
blockquote{margin:.4rem 0;padding:.2rem .6rem;border-left:3px solid var(--acc)}
.meta{color:var(--mut);font-size:.82rem;margin:.2rem 0}.why{margin:.3rem 0 0}
.grid{display:grid;grid-template-columns:1fr;gap:10px}
@media (min-width:760px){.grid{grid-template-columns:1fr 1fr 1fr 1fr}}
.col ul{padding-left:1.1rem;margin:.2rem 0}.col li{margin:.25rem 0}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:560px}
th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top;font-size:.85rem}
thead th{background:var(--card)}tbody th{font-weight:600;width:22%}
.note{background:var(--card);border:1px dashed var(--line);border-radius:6px;padding:6px 10px;font-size:.82rem;color:var(--mut)}
"""


def main():
    nver = vr["verified_count"]
    head = (
        f'<h1>Research highlight: pilot panel (proposed, not live)</h1>'
        f'<p class="sub">Source: “{escape(hl["records"][0]["source"]["title"])}”, {escape(hl["records"][0]["source"]["author"])}, '
        f'said on “{escape(hl["records"][0]["said_on"])}” (year not stated; inferred {source_year_inferred}, age {num(source_age, "computed: 2026-12-10 minus 21 March 2026 (year inferred)")} days). '
        f'Snapshot as of {num(snap["as_of"], "snapshot.as_of")}, {num(snap_age, "computed: 2026-12-10 minus snapshot.as_of")} days old. '
        f'{num(nver, "verify_result.json.verified_count")} of {num(vr["total"], "verify_result.json.total")} quotes verified. '
        f'Information only: IPOS never places an order.</p>'
    )
    flow = ('<div class="flow"><span class="s">Source</span><span class="a">→</span><span class="s">Highlight records</span><span class="a">→</span>'
            '<span class="s">Code checks</span><span class="a">→</span><span class="s">Dashboard (Machine A view)</span><span class="a">→</span>'
            '<span class="s">Portfolio (Machine B)</span><span class="a">→</span><span class="s">Owner</span></div>')
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>RUN-04 research highlight panel</title><style>{CSS}</style></head><body>
{head}
{flow}
<h2>What the research says</h2>
{cards()}
<h2>Dashboard panel (proposed)</h2>
<p class="note">One block per record that goes to Machine A. The words “source expects” are the author’s; every other number is read from the snapshot or calendar by build_panel.py. Direction checks are sign comparisons only, not a forecast.</p>
{compare_blocks()}
<h2>Portfolio (Machine B): today vs proposed</h2>
<div class="tw"><table><thead><tr><th>Item</th><th>Today’s code</th><th>Proposed (illustrative)</th></tr></thead><tbody>
{portfolio_rows()}
</tbody></table></div>
<p class="note">“Proposed” is a design sketch. Nothing here is built, and no row creates an order.</p>
<h2>Gaps found</h2>
<ul>{gaps()}</ul>
<p class="sub">Generated by build_panel.py from highlights.json, verify_result.json, snapshot.json, calendar.yaml and RUN-02_machine_map.md.</p>
</body></html>"""
    (OUT / "panel.html").write_text(html, encoding="utf-8")
    # numbers log for the report
    log = {
        "duration_stance": dur, "RatesLiquidity_score": rl["score"], "RatesLiquidity_tilt": rl["tilt"],
        "DGS10": [ind["DGS10"]["value"], ind["DGS10"]["stale"]], "T10Y2Y": [ind["T10Y2Y"]["value"], ind["T10Y2Y"]["stale"]],
        "DFF": [ind["DFF"]["value"], ind["DFF"]["stale"]], "regime": snap["regime"]["label"],
        "risk_budget": snap["overall"]["risk_budget"], "next_fomc": nxt.isoformat() if nxt else None,
        "last_fomc": prev.isoformat() if prev else None, "days_since_last_fomc": (TODAY - prev).days if prev else None,
        "source_age_days": source_age, "snapshot_age_days": snap_age, "sector_multiplier": mult,
        "equity_stance": eqs, "EquityRisk_score": eqm["score"], "GrowthRisk_score": gr["score"],
    }
    (OUT / "panel_numbers.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print(json.dumps(log, indent=2))


main()
