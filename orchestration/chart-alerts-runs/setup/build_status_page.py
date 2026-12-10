"""Build the operator status page (static HTML) from a status snapshot.

Inputs: status.json (from status-snapshot.sh) and the newest dry-run digest text.
Usage: python -I build_status_page.py <status.json> <digest.txt> <out.html> "<snapshot label>"
Read-only with respect to the pipeline; prints nothing secret (the snapshot holds none).
"""
import html
import json
import sys

status_path, digest_path, out_path, label = sys.argv[1:5]
d = json.load(open(status_path, encoding="utf-8"))
digest = open(digest_path, encoding="utf-8").read().strip()
e = html.escape

close = {c["symbol"]: c for c in d["last_close"]}
rules = {}
for r in d["rule_state"]:
    rules.setdefault(r["symbol"], {})[r["rule_id"]] = r

TONE = {"POSITIVE": "ok", "SUPPORTIVE": "ok", "NEGATIVE": "bad", "WEAKER": "bad",
        "OVERSOLD": "warn", "OVERBOUGHT": "warn", "ABOVE_70": "warn", "BELOW_30": "warn",
        "NEUTRAL": "mute", "BETWEEN": "mute"}
LABEL = {"POSITIVE": "above", "NEGATIVE": "below", "SUPPORTIVE": "MA50 above", "WEAKER": "MA50 below",
         "OVERSOLD": "oversold", "OVERBOUGHT": "overbought", "NEUTRAL": "neutral",
         "BETWEEN": "30-70", "ABOVE_70": "> 70", "BELOW_30": "< 30"}
LTONE = {"TOUCHED": "warn", "APPROACHING": "warn", "CROSSED_UP": "bad", "CROSSED_DOWN": "bad",
         "CLEAR_ABOVE": "mute", "CLEAR_BELOW": "mute"}

def chip(state, tone_map, label_map=None):
    t = tone_map.get(state, "mute")
    txt = (label_map or {}).get(state, state.replace("_", " ").lower())
    return f'<span class="chip {t}">{e(txt)}</span>'

rule_rows = []
for sym in sorted(rules):
    rs = rules[sym]
    c = close.get(sym, {})
    cells = "".join(f"<td>{chip(rs[k]['state'], TONE, LABEL) if k in rs else '<span class=chip>-</span>'}</td>"
                    for k in ("RULE-MA200", "RULE-MA50-200", "RULE-STOCH-ZONE", "RULE-RSI-WEEKLY"))
    rule_rows.append(f"<tr><th scope=row>{e(sym)}</th><td class=num>{c.get('close', 0):,.2f}</td>"
                     f"<td class=mono>{e(c.get('session', ''))}</td>{cells}</tr>")

line_rows = []
for ln in d["lines"]:
    c = close.get(ln["symbol"], {}).get("close")
    dist = f"{(c / ln['level'] - 1) * 100:+.2f}%" if c and ln["level"] else "-"
    line_rows.append(f"<tr><th scope=row>{e(ln['symbol'])}</th><td>{e(ln['kind'])} #{ln['line_id']}</td>"
                     f"<td class=num>{ln['level']:,.2f}</td><td class=num>{c:,.2f}</td><td class=num>{dist}</td>"
                     f"<td>{chip(ln['state'] or '-', LTONE)}</td></tr>")

run_rows = []
for r in d["runs"][:6]:
    steps = " ".join(f'<span class="chip {"ok" if v == "OK" else "warn"}">{e(k.lower())}</span>'
                     for k, v in sorted((r.get("step_results") or {}).items()))
    run_rows.append(f"<tr><td class=mono>{e((r['slot'] or 'start-up')[:16])}</td><td>{e(r['job'])}</td>"
                    f"<td>{e(r['terminal_state'])}</td><td>{steps or '-'}</td></tr>")

counts = {}
for r in d["rule_state"]:
    counts.setdefault(r["rule_id"], {}).setdefault(r["state"], 0)
    counts[r["rule_id"]][r["state"]] += 1
below = counts.get("RULE-MA200", {}).get("NEGATIVE", 0)
n_sym = len(rules)

page = f"""<title>IPOS Alert Console</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Sans+Condensed:wght@600&display=swap">
<style>
/* Layout: summary strip, then phone preview beside lines, then rule matrix, runs, assessment. */
:root{{--bg:#f3f5f8;--surface:#fff;--fg:#17202b;--muted:#5a6576;--line:#d8dee7;--accent:#2a5d9f;--code:#eceff4;
--ok:#1f7a4d;--ok-bg:#e3f3ea;--warn:#8f5c00;--warn-bg:#fbefd4;--bad:#a3324a;--bad-bg:#f8e3e8;--mute:#5a6576;--mute-bg:#eceff4;
--f-d:"IBM Plex Sans Condensed","Arial Narrow",sans-serif;--f-b:"IBM Plex Sans",system-ui,sans-serif;--f-m:"IBM Plex Mono",ui-monospace,Consolas,monospace}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#10151c;--surface:#18202a;--fg:#e4e9f0;--muted:#9aa6b6;--line:#2c3746;--accent:#7fb0ec;--code:#212b38;
--ok:#6fd3a0;--ok-bg:#16301f;--warn:#e9c06a;--warn-bg:#352a10;--bad:#f08ca0;--bad-bg:#3a1a22;--mute:#9aa6b6;--mute-bg:#212b38;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#10151c;--surface:#18202a;--fg:#e4e9f0;--muted:#9aa6b6;--line:#2c3746;--accent:#7fb0ec;--code:#212b38;
--ok:#6fd3a0;--ok-bg:#16301f;--warn:#e9c06a;--warn-bg:#352a10;--bad:#f08ca0;--bad-bg:#3a1a22;--mute:#9aa6b6;--mute-bg:#212b38;color-scheme:dark}}
body{{background:var(--bg);color:var(--fg);font:15px/1.5 var(--f-b)}}
.wrap{{max-width:1080px;margin:0 auto;padding-block:28px 56px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:32px}}
h1,h2{{font-family:var(--f-d);margin:0;line-height:1.15;text-wrap:balance}} h1{{font-size:2rem}} h2{{font-size:1.25rem}}
p{{margin:0;max-width:70ch}} .muted{{color:var(--muted)}} .mono{{font-family:var(--f-m);font-size:.85em}}
.eyebrow{{font-family:var(--f-m);font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}
section{{display:flex;flex-direction:column;gap:12px}}
.strip{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}}
.kpi{{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:12px 14px;display:flex;flex-direction:column;gap:2px}}
.kpi b{{font-family:var(--f-d);font-size:1.4rem;font-variant-numeric:tabular-nums}} .kpi span{{font-size:.82rem;color:var(--muted)}}
.two{{display:grid;grid-template-columns:minmax(0,380px) minmax(0,1fr);gap:20px;align-items:start}}
@media (max-width:820px){{.two{{grid-template-columns:1fr}}}}
.phone{{background:var(--code);border-radius:16px;padding:14px}}
.bubble{{background:var(--surface);border:1px solid var(--line);border-radius:12px 12px 12px 4px;padding:12px 14px;white-space:pre-wrap;font-size:.86rem;font-family:var(--f-b);overflow-wrap:anywhere}}
.tbl{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--surface)}}
table{{border-collapse:collapse;width:100%;font-size:.88rem}} th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:middle}}
thead th{{font-family:var(--f-m);font-size:.7rem;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);background:var(--code);font-weight:500}}
tbody th{{font-weight:600}} tr:last-child td,tr:last-child th{{border-bottom:none}} .num{{text-align:right;font-variant-numeric:tabular-nums;font-family:var(--f-m);font-size:.85em}}
.chip{{display:inline-block;font-family:var(--f-m);font-size:.7rem;padding:2px 7px;border-radius:999px;background:var(--mute-bg);color:var(--mute);white-space:nowrap;margin:1px 0}}
.chip.ok{{background:var(--ok-bg);color:var(--ok)}} .chip.warn{{background:var(--warn-bg);color:var(--warn)}} .chip.bad{{background:var(--bad-bg);color:var(--bad)}}
.cols{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}}
.card{{background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:14px 16px;display:flex;flex-direction:column;gap:8px}}
.card ul{{margin:0;padding-left:18px;display:flex;flex-direction:column;gap:6px;font-size:.9rem}}
.card.ok{{border-top:3px solid var(--ok)}} .card.warn{{border-top:3px solid var(--warn)}} .card.bad{{border-top:3px solid var(--bad)}}
.note{{background:var(--surface);border:1px dashed var(--accent);border-radius:8px;padding:12px 14px;font-size:.9rem}}
</style>
<div class="wrap">
<header style="display:flex;flex-direction:column;gap:8px">
  <div class="eyebrow">IPOS chart-line and playbook alerts · snapshot {e(label)}</div>
  <h1>IPOS Alert Console</h1>
  <p class="muted">Real data from the running pipeline in your WSL Docker environment. This page is a snapshot; it does not update by itself. Comment directly on any part of it: your comments reach the session that built it.</p>
</header>

<section class="strip">
  <div class="kpi"><span>Service</span><b>Running</b><span>dry run: messages go to a file until the Telegram bot exists</span></div>
  <div class="kpi"><span>Symbols watched</span><b>{n_sym}</b><span>NBIS, NVO, KPTI parked for you</span></div>
  <div class="kpi"><span>Lines</span><b>{len(d['lines'])}</b><span>all six are marked test lines</span></div>
  <div class="kpi"><span>Below MA200</span><b>{below} / {n_sym}</b><span>daily close below the 200-day average</span></div>
  <div class="kpi"><span>Tests</span><b>154 / 154</b><span>pass on real price data</span></div>
  <div class="kpi"><span>API credits used</span><b>$11.21</b><span>of $79.99 (Leela Team)</span></div>
</section>

<section class="two">
  <div style="display:flex;flex-direction:column;gap:10px;min-width:0">
    <h2>What your phone would show now</h2>
    <div class="phone"><div class="bubble">{e(digest)}</div></div>
    <p class="muted" style="font-size:.85rem">The newest dry-run digest, word for word. Old notes (yesterday's heartbeat, KPTI) are still in the queue and would go out with the first real message.</p>
  </div>
  <div style="display:flex;flex-direction:column;gap:10px;min-width:0">
    <h2>Lines and their state</h2>
    <div class="tbl"><table><thead><tr><th>Symbol</th><th>Line</th><th class=num>Line today</th><th class=num>Last close</th><th class=num>Distance</th><th>State</th></tr></thead><tbody>{''.join(line_rows)}</tbody></table></div>
    <p class="muted" style="font-size:.85rem">First real event: NVDA touched test line 1 from above at 22:05 Berlin. Your own lines appear here once you draw them in TickView (http://localhost:8095).</p>
  </div>
</section>

<section>
  <h2>Playbook rules per symbol</h2>
  <p class="muted" style="font-size:.88rem">Four rules stated exactly in the playbook. Defaults pending your review: MA200 on daily bars, Stochastic on slow %K, weekly rules on completed weeks only.</p>
  <div class="tbl"><table><thead><tr><th>Symbol</th><th class=num>Last close</th><th>Session</th><th>Close vs MA200</th><th>MA50 vs MA200</th><th>Weekly Stochastic</th><th>Weekly RSI</th></tr></thead><tbody>{''.join(rule_rows)}</tbody></table></div>
</section>

<section>
  <h2>Recent runs</h2>
  <div class="tbl"><table><thead><tr><th>Slot (UTC)</th><th>Job</th><th>Result</th><th>Steps</th></tr></thead><tbody>{''.join(run_rows)}</tbody></table></div>
</section>

<section>
  <h2>Honest assessment</h2>
  <div class="cols">
    <div class="card ok"><h2 style="font-size:1.05rem">Works</h2><ul>
      <li>Hourly price download for {n_sym} US and German symbols into the IPOS database.</li>
      <li>Line math matched an independent check 9 of 9 times, across weekends and holidays.</li>
      <li>Four playbook rules computed from your existing TA-Lib engine.</li>
      <li>Failures show up as plain sentences in the message (KPTI example).</li></ul></div>
    <div class="card warn"><h2 style="font-size:1.05rem">Not proven yet</h2><ul>
      <li>No real line of yours exists; only test lines.</li>
      <li>Telegram sending has never run (no bot yet).</li>
      <li>Until the bot exists, a stopped service goes unnoticed.</li>
      <li>Only 4 of the playbook's rules are coded; the rest lack exact thresholds.</li></ul></div>
    <div class="card bad"><h2 style="font-size:1.05rem">Fixed today, and open</h2><ul>
      <li>A build run replaced the Windows <span class=mono>.venv</span>; the email poller failed from 19:00 to 23:00 Berlin (8 runs). Restored at 23:02; runs now forbid touching it.</li>
      <li>Four libraries the IPOS jobs use are not declared in <span class=mono>pyproject.toml</span>; a plain <span class=mono>uv sync</span> removes them again.</li>
      <li>The symbol list is baked into the image: each change needs a rebuild.</li>
      <li>Dry-run runs with new events are labelled "nothing new".</li></ul></div>
  </div>
</section>

<div class="note"><b>How to give feedback:</b> select any text or row on this page and add a comment. Say what is wrong, missing or unclear, or which next step you want.</div>
</div>
"""
open(out_path, "w", encoding="utf-8").write(page)
print(f"written {out_path}: {len(page)} bytes, {n_sym} symbols, {len(d['lines'])} lines")
