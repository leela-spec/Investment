"""Research markers for the Machine A dashboard: read, summarise, draw (inline SVG).

A marker is one piece of research on a target (module, series, index, sector, cluster, stock), placed at the date it was
said, with a value on the dashboard's 0-100 favorable scale (100 favorable, 50 neutral, <=40 adverse, >=60 supportive).
Writer: ``python -I -m ipos.research.markers`` -> ``data/private/machine-c/research_markers.json`` (schema_version 1.0,
documented by that module). This module only reads that file; without it the page says "no research markers yet" and
draws nothing. Code computes every number; the file's own ``consensus`` block is used when present.
"""

from __future__ import annotations

import html
import json
import os
from pathlib import Path

DEFAULT_PATH = Path("data") / "private" / "machine-c" / "research_markers.json"
FAVORABLE, UNFAVORABLE = 60.0, 40.0
SCALE = [(0.0, "#9a4a0a"), (0.25, "#d9a066"), (0.5, "#c8cfd8"), (0.75, "#7aa9d2"), (1.0, "#1f5a96")]  # same as dashboard.SCALE
OUTCOME_GLYPH = {"right": "✓", "wrong": "✗", "pending": "?", "not_scoreable": ""}
OUTCOME_TEXT = {"right": "right", "wrong": "wrong", "pending": "pending", "not_scoreable": "not scoreable"}
NO_FILE = "No research markers yet: run python -I -m ipos.research.markers (writes data/private/machine-c/research_markers.json)."


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def color(value: float) -> str:
    """Hex colour of a 0-100 value on the dashboard scale (brown adverse, slate neutral, blue supportive)."""
    v = min(max(float(value) / 100.0, 0.0), 1.0)
    for (a, ca), (b, cb) in zip(SCALE, SCALE[1:]):
        if v <= b:
            t = (v - a) / (b - a)
            ra, rb = [int(ca[i:i + 2], 16) for i in (1, 3, 5)], [int(cb[i:i + 2], 16) for i in (1, 3, 5)]
            return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ra, rb))
    return SCALE[-1][1]


def state_of_value(v: float) -> str:
    return "favorable" if v >= FAVORABLE else "unfavorable" if v <= UNFAVORABLE else "neutral"


def _link(m: dict, base: Path | None, repo: Path) -> str | None:
    """Link to the record: trace page anchor, else the source file (PDF page). Relative to the dashboard folder."""
    target = m.get("trace_link")
    anchor = ""
    if target:
        target, _, frag = target.partition("#")
        anchor = f"#{frag}" if frag else ""
    else:
        target = m.get("source_path")
        loc = m.get("locator") or {}
        if target and str(target).lower().endswith(".pdf") and loc.get("page"):
            anchor = f"#page={loc['page']}"
    if not target:
        return None
    absolute = (repo / target) if not Path(target).is_absolute() else Path(target)
    if base is None:
        return str(target).replace("\\", "/") + anchor
    try:
        rel = os.path.relpath(absolute, base)
    except ValueError:  # different drive
        return absolute.as_uri() + anchor
    return rel.replace("\\", "/") + anchor


def normalise(raw: dict, base_dir: Path | None = None, repo: Path | None = None) -> dict:
    repo = repo or Path.cwd()
    out = []
    for m in raw.get("markers", []):
        if m.get("target_kind") is None or m.get("target_id") is None or m.get("score") is None or not m.get("chart_date"):
            continue
        oc = m.get("outcome") or {}
        out.append(dict(
            id=m.get("marker_id"), record=m.get("record_id"), kind=str(m["target_kind"]), tid=str(m["target_id"]), label=m.get("target_label") or m["target_id"],
            date=str(m["chart_date"])[:10], hollow=m.get("date_basis") == "ingested_on", value=float(m["score"]),
            claim=str(m.get("claim") or ""), source=str(m.get("source_title") or m.get("source_path") or ""), quote=str(m.get("quote") or ""),
            expires=m.get("effective_expires_at"), expiry_basis=m.get("expiry_basis"), status=str(m.get("status") or "active"),
            strength=m.get("strength"), reason=str(m.get("score_reason") or ""), outcome=str(oc.get("label") or "pending"),
            outcome_reason=str(oc.get("reason") or ""), url=_link(m, base_dir, repo), htype=m.get("highlight_type"),
            event_date=m.get("event_date"), affects=m.get("affects") or [], derived=False,
            stock_group=m.get("stock_group"), ticker=m.get("ticker"), source_id=m.get("source_id")))
    # a dated event has no line of its own: draw it at its event date on every line it touches (marked "derived": not counted, no consensus)
    for m in [x for x in out if x["kind"] == "event" and x["event_date"]]:
        for a in m["affects"]:
            if a.get("kind") and a.get("id"):
                out.append(dict(m, id=f'{m["id"]}>{a["id"]}', kind=str(a["kind"]), tid=str(a["id"]), label=str(a["id"]), date=str(m["event_date"])[:10],
                                hollow=False, derived=True, claim=f'Event on {m["event_date"]} ({m["label"]}): {m["claim"]}'))
    cons = {(c["target_kind"], c["target_id"]): c for c in raw.get("consensus", []) or []}
    return dict(markers=out, consensus=cons, generated=raw.get("generated_at"), as_of=raw.get("as_of"), counts=raw.get("counts") or {}, outcome_summary=raw.get("outcome_summary") or {}, holdings=raw.get("holdings") or {},
                by_target={})


def load(path: Path | None, base_dir: Path | None = None, repo: Path | None = None) -> dict | None:
    """None when the file is absent or unreadable."""
    if path is None or not Path(path).exists():
        return None
    try:
        return normalise(json.loads(Path(path).read_text(encoding="utf-8")), base_dir, repo)
    except (OSError, ValueError, AttributeError, KeyError):
        return None


def for_target(mk: dict | None, ids: set[str], kinds: set[str]) -> list[dict]:
    if not mk:
        return []
    return [m for m in mk["markers"] if m["tid"] in ids and m["kind"] in kinds]


def _median(vals: list[float]) -> float:
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def voices_of(markers: list[dict]) -> list[dict]:
    """One voice per source document: the mean score of its active markers on this target (a document that says the same
    thing ten times is still one voice)."""
    by: dict[str, list[dict]] = {}
    for m in markers:
        if m["status"] != "expired" and not m.get("derived"):
            by.setdefault(m.get("source_id") or m.get("record") or m.get("source", ""), []).append(m)
    return [dict(source_id=k, source_title=ms[0].get("source", ""), n_markers=len(ms), score=sum(x["value"] for x in ms) / len(ms)) for k, ms in by.items()]


def consensus(markers: list[dict], from_file: dict | None = None) -> dict | None:
    """Row summary from ACTIVE markers: voices (one per source document), median, spread, split, aligned.

    ``aligned`` needs 2 or more voices (documents) that are all favorable or all unfavorable; one document is never a consensus."""
    act = [m for m in markers if m["status"] != "expired" and not m.get("derived")]
    if not act:
        return None
    voices = ([dict(v) for v in from_file["voices"]] if from_file and from_file.get("voices") else voices_of(markers))
    scores = [float(v["score"]) for v in voices]
    n_src = (int(from_file["n_sources"]) if from_file and from_file.get("n_sources") is not None else None if from_file else (len(voices) if voices else None))
    split = {s: sum(1 for x in scores if state_of_value(x) == s) for s in ("favorable", "neutral", "unfavorable")}
    if from_file and from_file.get("aligned") is not None:
        aligned = from_file["aligned"]
    else:
        aligned = (("unfavorable" if all(x <= UNFAVORABLE for x in scores) else "favorable" if all(x >= FAVORABLE for x in scores) else "mixed")
                   if len(scores) >= 2 else "none")
    return dict(n=int(from_file.get("n_markers", from_file.get("n_active"))) if from_file else len(act), sources=n_src, voices=voices,
                mean=(float(from_file["mean"]) if from_file and from_file.get("mean") is not None else (sum(scores) / len(scores) if scores else 0.0)),
                median=_median(scores) if scores else None, spread=(max(scores) - min(scores)) if scores else None, split=split, aligned=aligned,
                vmin=min(scores) if scores else None, vmax=max(scores) if scores else None,
                outcomes={o: sum(1 for m in act if m["outcome"] == o) for o in OUTCOME_TEXT})


def is_alert(c: dict | None) -> bool:
    """Early warning: 2+ independent sources aligned favorable or unfavorable (one source is dimmed, not highlighted)."""
    return bool(c) and c["aligned"] in ("favorable", "unfavorable") and c["sources"] is not None and c["sources"] >= 2


def _short(title: str, n: int = 26) -> str:
    return title if len(title) <= n else title[: n - 1].rstrip() + "…"


def strip_svg(voices: list[dict], median: float | None, w: int = 74, h: int = 12) -> str:
    """Dot strip 0-100 of the voices (one dot per source) with a tick at the median; bands 40/60 as in the charts."""
    x = lambda v: 2 + (w - 4) * v / 100.0
    o = [f'<svg class="cstrip" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="scores of the sources, 0 to 100">',
         f'<rect x="{x(0):.1f}" y="3" width="{x(UNFAVORABLE) - x(0):.1f}" height="6" fill="#f6e4d2"/>',
         f'<rect x="{x(FAVORABLE):.1f}" y="3" width="{x(100) - x(FAVORABLE):.1f}" height="6" fill="#dfeaf5"/>']
    if median is not None:
        o.append(f'<line x1="{x(median):.1f}" x2="{x(median):.1f}" y1="1" y2="{h - 1}" stroke="#1f2933" stroke-width="1.4"/>')
    for v in voices:
        o.append(f'<circle cx="{x(float(v["score"])):.1f}" cy="6" r="2.6" fill="{color(float(v["score"]))}" stroke="#1f2933" stroke-width=".6">'
                 f'<title>{esc(v["source_title"])}: {float(v["score"]):.0f} ({v["n_markers"]} markers)</title></circle>')
    o.append("</svg>")
    return "".join(o)


def chip_html(c: dict | None) -> str:
    """Honest chip: one source says "1 source" and is never called consensus; two or more show n, median, spread, split and a dot strip."""
    if not c:
        return ""
    if c["sources"] is None:  # file without n_sources: markers only
        return f'<span class="chip dim" title="active research markers on this row">{c["n"]} marker{"" if c["n"] == 1 else "s"} · mean {c["mean"]:.0f}</span>'
    if c["sources"] < 2:
        title = c["voices"][0]["source_title"] if c["voices"] else ""
        rng = "" if c["vmin"] is None else (f' · scores {c["vmin"]:.0f}' if c["vmax"] == c["vmin"] else f' · scores {c["vmin"]:.0f} to {c["vmax"]:.0f}')
        return (f'<span class="chip dim" title="one document is one voice, not a consensus">1 source{(" (" + esc(_short(title)) + ")") if title else ""}'
                f' · {c["n"]} marker{"" if c["n"] == 1 else "s"}{rng}</span>')
    sp = c["split"]
    split = f'{sp["favorable"]} favorable / {sp["neutral"]} neutral / {sp["unfavorable"]} unfavorable'
    cls = f' al-{c["aligned"]}' if is_alert(c) else ""
    head = f'{c["sources"]} sources aligned {esc(c["aligned"])}' if is_alert(c) else f'{c["sources"]} sources, {"mixed" if c["aligned"] == "mixed" else esc(c["aligned"])}'
    return (f'<span class="chip{cls}" title="one voice per source document; split: {esc(split)}">{strip_svg(c["voices"], c["median"])} {head} · '
            f'median {c["median"]:.0f} · spread {c["spread"]:.0f} · {esc(split)}</span>')


def tooltip(m: dict) -> str:
    bits = [f'{m["date"]} · value {m["value"]:.0f} ({state_of_value(m["value"])})' + (" · date = ingested (said date unknown)" if m["hollow"] else ""),
            m["claim"], f'source: {m["source"]}' if m["source"] else "",
            f'expires: {m["expires"] or "no date"}' + (f' ({m["expiry_basis"]})' if m["expiry_basis"] else "") + (" · EXPIRED" if m["status"] == "expired" else ""),
            f'quote: "{m["quote"]}"' if m["quote"] else "", f'outcome: {OUTCOME_TEXT.get(m["outcome"], m["outcome"])}'
            + (f' ({m["outcome_reason"]})' if m["outcome_reason"] else ""), "click: open the record" if m["url"] else ""]
    return "\n".join(b for b in bits if b)


def svg_marker(m: dict, x: float, y: float, r: float = 8.0, numbers: bool = True) -> str:
    """One marker: circle coloured by value (hollow = date from ingest), number inside, outcome glyph, tooltip, link to the record."""
    op = ' opacity=".4"' if m["status"] == "expired" else ""
    fill = "var(--card,#fff)" if m["hollow"] else color(m["value"])
    ring = {"right": "stroke-width:2.4", "wrong": "stroke-width:2.4;stroke-dasharray:2 2"}.get(m["outcome"], "stroke-width:1")
    stroke = color(m["value"]) if m["hollow"] else "var(--mk-ring,#1f2933)"
    body = f'<circle class="mk" cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" style="{ring}"{op}/>'
    if numbers:
        body += (f'<text class="mkn" x="{x:.1f}" y="{y + 3:.1f}" text-anchor="middle"{op}>{m["value"]:.0f}</text>'
                 f'<text class="mko" x="{x + r + 1.5:.1f}" y="{y + 3.5:.1f}"{op}>{OUTCOME_GLYPH.get(m["outcome"], "")}</text>')
    g = f'<g class="mkg"><title>{esc(tooltip(m))}</title>{body}</g>'
    return f'<a href="{esc(m["url"])}" target="_blank" rel="noopener">{g}</a>' if m["url"] else g


def stock_note(m: dict, holdings: dict | None) -> str:
    """Stock rows say what the stock is to the owner: held (latest broker export), candidate, or only in the mapping."""
    if m["kind"] != "stock":
        return ""
    asof = (holdings or {}).get("as_of")
    g = m.get("stock_group")
    if g == "HELD":
        return f' (held, holdings as of {asof})' if asof else " (held)"
    if g == "MAPPED_NOT_IN_EXPORT":
        return f" (in mapping, not in latest export {asof})" if asof else " (in mapping, not in latest export)"
    return f" ({str(g).lower()})" if g else ""


def where_html(mk: dict | None, link_for) -> str:
    """Compact 'Where research is' list: target, markers, consensus. ``link_for(kind, tid)`` -> anchor or None."""
    if not mk:
        return f'<div class="empty">{esc(NO_FILE)}</div>'
    groups: dict[tuple[str, str], list[dict]] = {}
    real = [m for m in mk["markers"] if not m.get("derived")]
    for m in real:
        groups.setdefault((m["kind"], m["tid"]), []).append(m)
    rows = []
    for (k, t), ms in groups.items():
        c = consensus(ms, mk["consensus"].get((k, t)))
        rows.append((k + stock_note(ms[0], mk.get("holdings")), t, ms[0]["label"], len(ms), c))
    rows.sort(key=lambda r: (0 if is_alert(r[4]) else 1, -(r[4]["n"] if r[4] else 0), r[0], r[1]))
    body = []
    for k, t, lab, n, c in rows:
        a = link_for(k.split(" ", 1)[0], t)
        name = f'<a href="#{esc(a)}">{esc(lab)}</a>' if a else esc(lab)
        body.append(f'<tr class="{"al-row al-" + c["aligned"] if is_alert(c) else ""}"><td>{esc(k)}</td><td>{name}</td><td>{n}</td>'
                    f'<td>{chip_html(c) or "<span class=\'na\'>all expired</span>"}</td>'
                    f'<td>{c["outcomes"]["right"] if c else 0} / {c["outcomes"]["wrong"] if c else 0} / {c["outcomes"]["pending"] if c else 0}</td></tr>')
    cnt = mk.get("counts", {})
    head = (f'<p class="note">{len(real)} markers from {cnt.get("records", "?")} research records on {len(rows)} targets; file as of '
            f'{esc(mk.get("as_of") or "?")}. Value = 0 to 100 favorable scale. A document is one voice however many markers it has: '
            f'"1 source" is not a consensus; "aligned" needs 2 or more source documents. Outcome column: right / wrong / pending of the active markers.</p>')
    return (head + '<table class="rp"><thead><tr><th>Kind</th><th>Target</th><th>Markers</th><th>Consensus</th><th>Right / wrong / pending</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table>')


def scorecard_html(mk: dict | None, min_n: int = 10) -> str:
    """Outcome scorecard: the raw list of markers whose outcome is known, with n. No hit rate before ``min_n`` known outcomes."""
    if not mk:
        return ""
    ms = [m for m in mk["markers"] if not m.get("derived")]
    cnt = {o: sum(1 for m in ms if m["outcome"] == o) for o in OUTCOME_TEXT}
    scored = [m for m in ms if m["outcome"] in ("right", "wrong")]
    osum = mk.get("outcome_summary") or {}
    nxt = osum.get("next_scoreable_on")
    head = (f'<p class="note"><b>Outcome scorecard.</b> ' + ("Nothing has been scored yet. " if not scored else
            f'{len(scored)} scored: {cnt["right"]} right, {cnt["wrong"]} wrong. ')
            + f'Of {len(ms)} markers, {cnt["pending"]} are pending' + (f' (next scoreable on {esc(nxt)})' if nxt else "")
            + f' and {cnt["not_scoreable"]} are not scoreable. ')
    if len(scored) >= min_n:
        head += f'Hit rate {100.0 * cnt["right"] / len(scored):.0f}% (n = {len(scored)}).</p>'
    else:
        head += f'Hit rate is not shown: n = {len(scored)}, it needs at least {min_n}.</p>'
    if not scored:
        return head
    rows = "".join(f'<tr><td>{esc(m["date"])}</td><td>{esc(m["label"])}</td><td>{esc(OUTCOME_TEXT[m["outcome"]])}</td><td>{esc(m["claim"])}'
                   f'<div class="sub">{esc(m["outcome_reason"])}</div></td><td>{esc(m["source"])}</td></tr>' for m in sorted(scored, key=lambda x: x["date"]))
    return (head + '<table class="rp"><thead><tr><th>Said</th><th>Target</th><th>Outcome</th><th>Claim</th><th>Source</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>")
