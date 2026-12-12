"""Machine B holdings view with research: one row per holding of the action
matrix, plus a research cell (active notes, consensus, newest note, link).

DISPLAY ONLY. This page reads the stored snapshot (action matrix) and the
research block; it never recomputes or changes a decision weight, a target or an
order. Output: ``data/exports/verify_b/machine_b_holdings_research.html``
(git-ignored, local operator page next to the walkthrough and overview pages).

    .venv\\Scripts\\python.exe -I -m ipos.portfolio.research_view [--as-of YYYY-MM-DD]
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path

from ipos.config.load import REPO_ROOT
from ipos.export.report_facts import holdings_age
from ipos.export.research_block import build_research_block
from ipos.export.snapshot import EXPORTS_DIR

OUT_PATH = REPO_ROOT / "data" / "exports" / "verify_b" / "machine_b_holdings_research.html"

_CSS = """
:root{--bg:#fff;--fg:#1a1a1a;--muted:#666;--line:#e2e2e2;--card:#f7f7f8}
@media (prefers-color-scheme:dark){:root{--bg:#16171a;--fg:#e8e8e8;--muted:#9aa0a6;--line:#2c2e33;--card:#1e2024}}
body{font:14px/1.45 system-ui,Segoe UI,Arial,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}.sub{color:var(--muted);font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13px;margin-top:12px}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600}.num{text-align:right;font-variant-numeric:tabular-nums}
.rs{display:inline-block;padding:1px 7px;border-radius:10px;font-size:12px;font-weight:600;white-space:nowrap}
.fav{background:rgba(46,160,67,.18);color:#2a8a3e}.unfav{background:rgba(207,34,46,.16);color:#c0392b}
.mid,.na{background:rgba(128,128,128,.18);color:var(--muted)}
.act{font-weight:700}.q{font-size:12px;color:var(--muted)}
details summary{cursor:pointer;font-size:12px;color:var(--muted)}
.banner{padding:8px 12px;border-radius:6px;background:#fff4e5;border:1px solid #ffd8a8;color:#1a1a1a;margin:10px 0}
tr.has td{background:var(--card)}
"""


def _pill(n: dict) -> str:
    score = n["score"] if n.get("score") is not None else "n/a"
    return f'<span class="rs {n["score_class"]}">{n["arrow"]} {score}</span>'


def _note_html(n: dict) -> str:
    link = (f' <a href="{html.escape(n["link"])}">{html.escape(n["page"] or "source")}</a>'
            if n.get("link") else "")
    lv = f' · levels: {html.escape(n["levels_text"])}' if n.get("levels_text") else ""
    return (f'<div class="q">{_pill(n)} {html.escape(n["said_on"] or "—")}, expires '
            f'{html.escape(n["expires"] or "—")}{lv} &ldquo;{html.escape(n["quote"])}&rdquo;{link}</div>')


def _research_cell(held_by_isin: dict, isin: str, empty: str) -> str:
    h = held_by_isin.get(isin)
    if not h or not h["n_active"]:
        extra = f' <span class="q">({h["n_expired"]} expired)</span>' if h and h["n_expired"] else ""
        return f'<span class="q">{empty}</span>{extra}'
    c = h["consensus"]
    link = (f' · newest <a href="{html.escape(h["newest_link"])}">{html.escape(h["newest_said_on"])}</a>'
            if h.get("newest_link") else f' · newest {html.escape(h["newest_said_on"] or "—")}')
    head = (f'<strong>{h["n_active"]} note{"s" if h["n_active"] != 1 else ""}</strong> · consensus '
            f'{c["mean"] if c["mean"] is not None else "n/a"} <span class="q">({html.escape(c["aligned"])}, '
            f'{c["n_sources"]} source{"s" if c["n_sources"] != 1 else ""})</span>{link}')
    more = f"+{h['n_more']} more in research_markers.json" if h["n_more"] else ""
    body = "".join(_note_html(n) for n in h["notes"])
    return f'{head}<details><summary>show notes {more}</summary>{body}</details>'


def _reconciliation_html(recon: dict) -> str:
    """Export vs mapping vs matrix, from ``portfolio.reconciliation`` of the snapshot."""
    if not recon:
        return ""
    status = recon.get("status")
    bad = []
    for key, label in (("in_export_not_in_matrix", "in an export, no matrix row"),
                       ("in_export_no_module", "in an export, no module in the mapping"),
                       ("in_export_no_sector", "in an export, no sector in the mapping")):
        if recon.get(key):
            bad.append(f'<div class="banner"><strong>{label}:</strong> {html.escape(", ".join(recon[key]))}</div>')
    if recon.get("inbox_changed_since_snapshot"):
        bad.append('<div class="banner">The broker exports in the inbox changed after this snapshot was written; '
                   'the next weekly run rebuilds the matrix.</div>')
    rows = "".join(
        f'<tr><td><strong>{html.escape(r["name"] or r["instrument"])}</strong><br>'
        f'<span class="q">{html.escape(r["instrument"])}</span></td><td>{html.escape(r.get("module") or "")}</td>'
        f'<td>{html.escape(r.get("sector") or "")}</td><td>{html.escape(r.get("broker") or "")}</td></tr>'
        for r in recon.get("mapped_not_in_export", []))
    table = (
        f'<h2>Mapped, but no position in any broker export ({recon.get("n_mapped_not_in_export", 0)})</h2>'
        f'<div class="sub">{html.escape(recon.get("note", ""))}</div><table><thead><tr><th>Mapping line</th>'
        f'<th>Module</th><th>Sector</th><th>Broker (mapping)</th></tr></thead><tbody>{rows}</tbody></table>'
    ) if rows else ""
    head = (f'<h2>Holdings reconciliation: {html.escape(str(status))}</h2><div class="sub">'
            f'{recon.get("n_in_export", 0)} instruments in the exports, {recon.get("n_in_matrix", 0)} rows in the '
            f'action matrix.</div>')
    return head + "".join(bad) + table


def render(snapshot: dict, research: dict) -> str:
    as_of = snapshot["as_of"]
    items = (snapshot.get("action_matrix") or {}).get("items") or []
    held_by_isin = {h["isin"]: h for h in research.get("held", [])} if research.get("status") == "loaded" else {}
    matrix_isins = {i["instrument"] for i in items}
    rows = []
    # holdings with active research first, then by value: the page is about the research
    for it in sorted(items, key=lambda i: (
            not (held_by_isin.get(i["instrument"]) or {}).get("n_active"), -(i.get("current_value_eur") or 0))):
        has = it["instrument"] in held_by_isin and held_by_isin[it["instrument"]]["n_active"]
        rows.append(
            f'<tr class="{"has" if has else ""}"><td><strong>{html.escape(it["name"])}</strong><br>'
            f'<span class="q">{html.escape(it["instrument"])}</span></td>'
            f'<td class="act">{html.escape(it["action"])}</td>'
            f'<td class="num">&euro;{it["current_value_eur"]:,.0f}<br><span class="q">{it["current_weight_pct"]:.1f}%</span></td>'
            f'<td class="num">{it["target_weight_pct"]:.1f}%</td>'
            f'<td>{_research_cell(held_by_isin, it["instrument"], "no research")}</td></tr>')
    outside = [h for isin, h in held_by_isin.items() if isin not in matrix_isins and h["n_active"]]
    mapped_rows = [h for h in (research.get("mapped") or []) if h["n_active"]]         if research.get("status") == "loaded" else []
    mapped_by_isin = {h["isin"]: h for h in mapped_rows}
    held_by_isin = {**mapped_by_isin, **held_by_isin}
    outside = outside + mapped_rows
    out_rows = "".join(
        f'<tr class="has"><td><strong>{html.escape(h["name"] or h["isin"])}</strong><br>'
        f'<span class="q">{html.escape(h["isin"])}</span></td>'
        f'<td>{_research_cell(held_by_isin, h["isin"], "no research")}</td></tr>' for h in outside)
    if research.get("status") != "loaded":
        banner = f'<div class="banner">No research loaded: {html.escape(research.get("reason", ""))}</div>'
    else:
        banner = (f'<div class="sub">{research["counts"]["held_active"]} active notes on held instruments from '
                  f'{research["counts"]["n_documents"]} source documents; expired notes are hidden and counted. '
                  f'Markers file as of {html.escape(str(research.get("markers_as_of")))}.</div>')
        if research.get("stale_note"):
            banner += f'<div class="banner">{html.escape(research["stale_note"])}</div>'
    recon = (snapshot.get("portfolio") or {}).get("reconciliation") or {}
    mapped_missing = {r["instrument"]: r for r in recon.get("mapped_not_in_export", [])}
    reason = ("Machine C resolved these names to a holding, but there is no action-matrix row. "
              "Rows marked <em>mapped, no position in the exports</em> are mapping lines with no position in any "
              "broker export: closed, or missing from an export.")
    out_rows = "".join(
        f'<tr class="has"><td><strong>{html.escape(h["name"] or h["isin"])}</strong><br>'
        f'<span class="q">{html.escape(h["isin"])}</span>'
        + ('<br><span class="q">mapped, no position in the exports</span>'
           if h["isin"] in mapped_missing or h["isin"] in mapped_by_isin else "")
        + f'</td><td>{_research_cell(held_by_isin, h["isin"], "no research")}</td></tr>' for h in outside)
    outside_html = (
        f'<h2>Held per research, not in the action matrix</h2><div class="sub">{reason}</div>'
        f'<table><thead><tr><th>Holding</th><th>Research</th></tr></thead><tbody>{out_rows}</tbody></table>'
    ) if out_rows else ""
    recon_html = _reconciliation_html(recon)
    age = holdings_age(snapshot)
    age_banner = (f'<div class="banner">{"&#9888; " if age["level"] != "ok" else ""}{html.escape(age["text"])}</div>'
                  if age else "")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width,initial-scale=1"><title>Machine B holdings with research</title>'
        f'<style>{_CSS}</style></head><body><h1>Machine B: holdings with research ({html.escape(as_of)})</h1>'
        '<div class="sub">Action, current and target weight come from the stored snapshot and are unchanged. The '
        'research cell is display only: it never moves a weight, a target or an order. Score 0-100, 100 = most '
        f'favorable.</div>{age_banner}{banner}'
        '<table><thead><tr><th>Holding</th><th>Action</th><th class="num">Current</th><th class="num">Target</th>'
        f'<th>Research</th></tr></thead><tbody>{"".join(rows)}</tbody></table>{recon_html}{outside_html}'
        '<p class="sub"><a href="../../index.html">Start page</a> &middot; as of ' + html.escape(as_of) + '</p></body></html>'
    )


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--as-of", default=None, help="snapshot date; default = newest under data/exports/snapshots")
    ap.add_argument("--out", default=str(OUT_PATH))
    args = ap.parse_args(argv)
    if args.as_of:
        day = args.as_of
    else:
        day = sorted(p.name for p in EXPORTS_DIR.iterdir() if (p / "snapshot.json").exists())[-1]
    snap = json.loads((EXPORTS_DIR / day / "snapshot.json").read_text(encoding="utf-8"))
    research = build_research_block(dt.date.fromisoformat(day))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(snap, research), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
