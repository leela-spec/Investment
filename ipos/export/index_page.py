"""Start page of the IPOS operator pages (W2): one verdict line, how old each input is, and one link per page.

Writes ``data/exports/index.html`` and ``data/exports/versions/v3/index.html`` (same content, links relative to each file),
plus ``data/exports/versions/index.html`` (v2 and v3 side by side). Read-only on the warehouse and the research markers
file; no network, no JavaScript. Code computes every number; the page only shows them.

    .venv\\Scripts\\python.exe -I -m ipos.export.index_page [--db FILE] [--markers FILE] [--exports DIR] [--today YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXPORTS = REPO / "data" / "exports"
DEFAULT_DB = REPO / "data" / "warehouse.duckdb"
DEFAULT_MARKERS = REPO / "data" / "private" / "machine-c" / "research_markers.json"
DEFAULT_RECORDS = REPO / "data" / "private" / "machine-c" / "records"
DEFAULT_RESEARCH_PAGE = REPO / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "AGG" / "research_flow.html"
FAVORABLE, UNFAVORABLE = 60.0, 40.0
MARKET_RUN_WARN_DAYS = 9
HOLDINGS_WARN_DAYS = 14
MODULE_LABEL = {"RatesLiquidity": "Rates and liquidity", "EquityRisk": "Equity risk appetite", "GrowthRisk": "Growth and recession risk",
                "Fundamentals": "Macro fundamentals and sentiment", "FX": "US dollar and FX", "Credit": "Credit", "Liquidity": "Central bank liquidity",
                "Commodities": "Commodities"}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- facts

def _connect(db: Path):
    from ipos.history.trends import _connect as c  # retries while another session holds the write lock
    return c(db)


def market_facts(db: Path | None) -> dict:
    """Newest live run, regime, usable budget and the 8 module scores of the newest week (read-only)."""
    out = dict(week=None, run_finished=None, regime=None, budget=None, modules={}, note="")
    if db is None or not Path(db).exists():
        out["note"] = "warehouse not found"
        return out
    con = _connect(db)
    try:
        tabs = {r[0] for r in con.execute("select table_name from information_schema.tables").fetchall()}
        if "agg_regime" in tabs:
            r = con.execute("select as_of_date, regime_label, risk_budget_0_100 from agg_regime order by as_of_date desc limit 1").fetchone()
            if r:
                out.update(week=r[0], regime=r[1], budget=float(r[2]))
                if "agg_module" in tabs:
                    out["modules"] = {m: float(s) for m, s in con.execute("select module_id, module_score from agg_module where as_of_date = ?", [r[0]]).fetchall()}
        if "run_log" in tabs:
            r = con.execute("select max(finished_at) from run_log").fetchone()
            out["run_finished"] = r[0].date() if r and r[0] is not None else None
    finally:
        con.close()
    if out["run_finished"] is None:
        out["run_finished"] = out["week"]
    return out


def research_facts(path: Path | None) -> dict:
    out = dict(superseded=set(), present=False, markers=0, sources=0, records=0, newest_doc=None, holdings_asof=None, positions=None, generated=None)
    if path is None or not Path(path).exists():
        return out
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    mk = d.get("markers", [])
    dates = [m.get("said_on") or m.get("chart_date") for m in mk if (m.get("said_on") or m.get("chart_date"))]
    cnt = d.get("counts") or {}
    out["superseded"] = {f for s in d.get("sources") or [] for f in s.get("superseded_folders", [])}  # same document, older extraction
    out.update(present=True, markers=len(mk), records=cnt.get("records", len({m.get("record_id") for m in mk})),
               sources=len(d.get("sources") or []) or len({m.get("source_id") for m in mk if m.get("source_id")}),
               newest_doc=max(dates)[:10] if dates else None, holdings_asof=(d.get("holdings") or {}).get("as_of"),
               positions=(d.get("holdings") or {}).get("n_positions"), generated=str(d.get("generated_at") or "")[:19])
    return out


def age_days(day, today: dt.date) -> int | None:
    if day is None:
        return None
    if isinstance(day, str):
        day = dt.date.fromisoformat(day[:10])
    return (today - day).days


def verdict(mf: dict) -> str:
    """One plain sentence from the newest week: regime, usable budget, how many of the 8 macro areas are favorable / unfavorable."""
    if mf["week"] is None:
        return "No market run found yet."
    mods = mf["modules"]
    fav = sum(1 for v in mods.values() if v >= FAVORABLE)
    unf = sum(1 for v in mods.values() if v <= UNFAVORABLE)
    s = f"{mf['regime']}, usable risk budget {mf['budget']:.0f} of 100"
    if mods:
        s += f"; {fav} of {len(mods)} macro areas favorable, {unf} unfavorable"
        worst = sorted(mods.items(), key=lambda kv: kv[1])[:1]
        if unf and worst:
            s += f" (weakest: {MODULE_LABEL.get(worst[0][0], worst[0][0])} {worst[0][1]:.0f})"
    return s + "."


# ---------------------------------------------------------------- pages

def find_pages(exports: Path, records: Path, research_page: Path, superseded: set[str] | None = None) -> list[dict]:
    """Every page the operator can open, with the file it points to (None = not built yet)."""
    def first(*c):
        return next((p for p in c if p and Path(p).exists()), None)
    traces = [t for t in sorted(Path(records).glob("*/trace.html")) if t.parent.name not in (superseded or set())] if Path(records).exists() else []
    pages = [
        dict(name="Dashboard v3", file=first(exports / "versions" / "v3" / "dashboard.html"),
             text="Macro areas, sectors, clusters and research markers: what is favorable, what is not and which way it moves."),
        dict(name="Dashboard (live file)", file=first(exports / "machine-a" / "dashboard.html"),
             text="The same dashboard at its working path; rebuilt on every run."),
        dict(name="Weekly report", file=first(exports / "latest.html"),
             text="The full weekly report: budget, stance per cluster, holdings against stance, order tickets (information only)."),
        dict(name="Holdings and research (Machine B)", file=first(exports / "verify_b" / "machine_b_holdings_research.html"),
             text="Each holding with its action and what the research says about it."),
        dict(name="Research flow", file=first(research_page),
             text="Where each piece of research lands and whether its quotes were checked."),
    ]
    for t in traces:
        pages.append(dict(name=f"Document trace: {t.parent.name}", file=t, text="Every research record of one document with its quote and page link."))
    if not traces:
        pages.append(dict(name="Document traces", file=None, text="Every research record of one document with its quote and page link."))
    return pages


CSS = """body{font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:13px;color:#1f2933;background:#f6f7f9;margin:0;padding:0 18px 40px}
h1{font-size:22px;margin:16px 0 2px}.sub{color:#5b6674;margin-bottom:10px}
.panel{background:#fff;border:1px solid #d9dee4;border-radius:6px;padding:12px 16px;margin:14px 0;max-width:980px}
.panel h2{font-size:16px;margin:0 0 6px}
.verdict{font-size:18px;font-weight:600;border-left:6px solid #5b6674;padding:6px 12px;background:#fff;border-radius:4px;max-width:980px;margin:10px 0}
.v-favorable{border-left-color:#1f5a96}.v-unfavorable{border-left-color:#9a4a0a}
.cells{display:flex;flex-wrap:wrap;gap:10px}
.cell{border:1px solid #d9dee4;border-left:6px solid #c8cfd8;border-radius:4px;padding:6px 12px;min-width:170px}
.cell .l{font-size:11px;color:#5b6674;text-transform:uppercase;letter-spacing:.04em}.cell .v{font-size:22px;font-weight:600}.cell .s{font-size:12px;color:#5b6674}
.cell.ok{border-left-color:#1f5a96}.cell.bad{border-left-color:#9a4a0a;background:#fdf8f3}.cell .w{font-size:12px;font-weight:600;color:#9a4a0a}
ul.links{list-style:none;margin:0;padding:0}ul.links li{padding:7px 0;border-top:1px solid #d9dee4}ul.links li:first-child{border-top:0}
ul.links a{font-weight:600;color:#1f5a96}ul.links .t{color:#5b6674;font-size:12px}ul.links li.off a,ul.links li.off .nm{color:#7a8594;font-weight:600}.off .t{color:#7a8594}
.note{color:#5b6674;font-size:12px}footer{color:#4a5563;font-size:12px;margin-top:18px;line-height:1.5}
table.v{border-collapse:collapse;max-width:980px;background:#fff;border:1px solid #d9dee4}.v th,.v td{border-top:1px solid #d9dee4;padding:8px 12px;text-align:left;vertical-align:top}.v th{background:#f0f1f3;font-size:12px}
@media (max-width:640px){body{padding:0 10px 30px}.cell{min-width:140px}.verdict{font-size:16px}}"""


def _cell(label: str, value: str, sub: str, state: str = "", warn: str = "") -> str:
    w = f'<div class="w">{esc(warn)}</div>' if warn else ""
    return f'<div class="cell {state}"><div class="l">{esc(label)}</div><div class="v">{esc(value)}</div><div class="s">{esc(sub)}</div>{w}</div>'


def _rel(target: Path, out_file: Path) -> str:
    return os.path.relpath(target, out_file.parent).replace("\\", "/")


def render_index(mf: dict, rf: dict, pages: list[dict], out_file: Path, today: dt.date, generated: str, exports: Path = DEFAULT_EXPORTS) -> str:
    v = verdict(mf)
    mods = mf["modules"]
    fav = sum(1 for x in mods.values() if x >= FAVORABLE)
    unf = sum(1 for x in mods.values() if x <= UNFAVORABLE)
    vcls = "v-unfavorable" if unf > fav else "v-favorable" if fav > unf else ""
    run_age = age_days(mf["run_finished"], today)
    h_age = age_days(rf["holdings_asof"], today)
    d_age = age_days(rf["newest_doc"], today)
    cells = [
        _cell("Last market run", "n/a" if run_age is None else f"{run_age} days", f"finished {mf['run_finished']}; newest week {mf['week']}",
              "bad" if run_age is None or run_age > MARKET_RUN_WARN_DAYS else "ok",
              "" if run_age is not None and run_age <= MARKET_RUN_WARN_DAYS else f"OLD: more than {MARKET_RUN_WARN_DAYS} days"),
        _cell("Holdings export", "n/a" if h_age is None else f"{h_age} days", f"as of {rf['holdings_asof'] or 'unknown'}; {rf['positions'] or '?'} positions",
              "bad" if h_age is None or h_age > HOLDINGS_WARN_DAYS else "ok",
              "" if h_age is not None and h_age <= HOLDINGS_WARN_DAYS else f"OLD: more than {HOLDINGS_WARN_DAYS} days; trade sizes rest on it"),
        _cell("Newest research document", "n/a" if d_age is None else f"{d_age} days", f"said on {rf['newest_doc'] or 'unknown'}"),
        _cell("Research markers", str(rf["markers"]) if rf["present"] else "none yet",
              f"from {rf['records']} records in {rf['sources']} source documents" if rf["present"] else "file research_markers.json not found"),
    ]
    items = []
    for p in pages:
        if p["file"]:
            items.append(f'<li><a href="{esc(_rel(Path(p["file"]), out_file))}">{esc(p["name"])}</a><div class="t">{esc(p["text"])}</div></li>')
        else:
            items.append(f'<li class="off"><span class="nm">{esc(p["name"])}</span> <span class="note">(not built yet)</span><div class="t">{esc(p["text"])}</div></li>')
    vf = exports / "versions" / "index.html"
    vlink = f'<p class="note">All versions: <a href="{esc(_rel(vf, out_file))}">v2 (frozen) and v3 side by side</a>.</p>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>IPOS start page</title><style>{CSS}</style></head><body><h1>IPOS: start here</h1>'
            f'<div class="sub">Market week {esc(mf["week"])} · pages below are one click away; each links back here.</div>'
            f'<div class="verdict {vcls}">{esc(v)}</div>'
            f'<div class="panel"><h2>How old is the data?</h2><div class="cells">{"".join(cells)}</div></div>'
            f'<div class="panel"><h2>Pages</h2><ul class="links">{"".join(items)}</ul>{vlink}</div>'
            f'<footer>Run stamp: generated {esc(generated)} · newest market week {esc(mf["week"])} · market run finished {esc(mf["run_finished"])} · '
            f'research markers file {esc(rf["generated"] or "absent")}.<br><b>Information only. IPOS never trades.</b></footer></body></html>')


def render_versions(exports: Path, out_file: Path) -> str:
    v2 = sorted((exports / "versions" / "v2").glob("*.html")) if (exports / "versions" / "v2").exists() else []
    v3 = sorted((exports / "versions" / "v3").glob("*.html")) if (exports / "versions" / "v3").exists() else []

    def lst(files):
        return "<br>".join(f'<a href="{esc(_rel(f, out_file))}">{esc(f.stem.replace("_", " "))}</a>' for f in files) or '<span class="note">nothing here yet</span>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>IPOS page versions</title><style>{CSS}</style></head><body><h1>IPOS page versions</h1>'
            '<div class="sub">v2 and v3 side by side. Open v3 for daily use; v2 stays as it was when frozen.</div>'
            '<table class="v"><thead><tr><th>Version</th><th>What it is</th><th>Pages</th></tr></thead><tbody>'
            f'<tr><th>v3</th><td>Current pages: verdict first, state changes, sector heat table, research split, start page.</td><td>{lst(v3)}</td></tr>'
            f'<tr><th>v2 (frozen)</th><td>The pages as they were before the v3 changes; kept for comparison and not rebuilt.</td><td>{lst(v2)}</td></tr>'
            f'</tbody></table><footer><a href="{esc(_rel(exports / "index.html", out_file))}">Back to the start page</a><br>'
            '<b>Information only. IPOS never trades.</b></footer></body></html>')


def build(exports: Path = DEFAULT_EXPORTS, db: Path | None = DEFAULT_DB, markers: Path | None = DEFAULT_MARKERS,
          records: Path = DEFAULT_RECORDS, research_page: Path = DEFAULT_RESEARCH_PAGE, today: dt.date | None = None) -> list[Path]:
    today = today or dt.date.today()
    mf, rf = market_facts(db), research_facts(markers)
    pages = find_pages(exports, records, research_page, rf["superseded"])
    gen = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    written = []
    for out in (exports / "index.html", exports / "versions" / "v3" / "index.html"):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_index(mf, rf, pages, out, today, gen, exports), encoding="utf-8")
        written.append(out)
    vi = exports / "versions" / "index.html"
    vi.write_text(render_versions(exports, vi), encoding="utf-8")
    written.append(vi)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write the IPOS start page and the versions index.")
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--markers", default=str(DEFAULT_MARKERS))
    ap.add_argument("--exports", default=str(DEFAULT_EXPORTS))
    ap.add_argument("--today", default=None)
    a = ap.parse_args(argv)
    for p in build(Path(a.exports), Path(a.db), Path(a.markers), today=dt.date.fromisoformat(a.today) if a.today else None):
        print(f"wrote {p} ({p.stat().st_size / 1e3:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
