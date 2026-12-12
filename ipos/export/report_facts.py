"""Small facts the html and markdown report templates share, so both formats say
the same thing in the same words.

* ``holdings_age``: how old the broker export behind every ticket and decision
  block is, with a level that drives the warning colour (over 30 days = stale).
* ``cluster_rows``: per portfolio cluster, Machine B's macro tilt (TAILWIND /
  HEADWIND / NEUTRAL, from the decision flow) next to the sector PRICE TREND
  (Favorable / Neutral / Unfavorable, the measure the dashboard shows). They are
  different measures and the report names both.
"""

from __future__ import annotations

import datetime as dt

STALE_DAYS = 30
AGING_DAYS = 14

#: Same words as the dashboard's state chips (``ipos/history/trends.py``).
TREND_WORD = {"favorable": "Favorable", "neutral": "Neutral", "unfavorable": "Unfavorable"}
TREND_ARROW = {"improving": "↑", "worsening": "↓", "stable": "→"}


def holdings_age(snapshot: dict) -> dict | None:
    fr = (snapshot.get("portfolio") or {}).get("freshness")
    if not fr or fr.get("age_days") is None:
        return None
    days = int(fr["age_days"])
    as_of = dt.date.fromisoformat(snapshot["as_of"])
    day = as_of - dt.timedelta(days=days)
    level = "stale" if days > STALE_DAYS else ("aging" if days > AGING_DAYS else "ok")
    text = f"holdings as of {day.isoformat()} ({days} days)"
    if level != "ok":
        text += f": older than {STALE_DAYS if level == 'stale' else AGING_DAYS} days, check the broker before acting on any ticket below"
    return {"date": day.isoformat(), "days": days, "level": level, "text": text}


def cluster_rows(snapshot: dict) -> dict[str, dict]:
    """cluster id -> {word, arrow, score, css} for the price-trend verdict."""
    out = {}
    trend = (snapshot.get("cluster_trend") or {}).get("clusters") or {}
    for cid, c in trend.items():
        state = c.get("state") or "neutral"
        out[cid] = {"word": TREND_WORD.get(state, state), "css": state,
                    "arrow": TREND_ARROW.get(c.get("direction") or "", ""),
                    "score": c.get("score_mean"), "n_favorable": c.get("n_favorable"),
                    "n_unfavorable": c.get("n_unfavorable")}
    return out
