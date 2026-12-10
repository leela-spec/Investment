"""RUN-11 B4: `week-report`, the one-clean-week evidence (O5, O6, A3) from the database and the outbox only.

Sections: runs by terminal state; missed hourly slots; heartbeats per Berlin day; Yahoo (F-PRICE) failures per symbol;
events by family; dry-run digests written (distinct send times in the outbox). Read-only: every query is a SELECT.
Missed slots are the slots that `ops.decide_slot` marks as running (in session or post-close; RULES catch-up slots are
not counted as expected) and that have no hourly run record. The exchanges come from `runs.exchanges_due`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from . import digest, ops

UTC = timezone.utc


def collect(conn: Any, now: datetime, days: int, outbox: Path | str) -> dict[str, Any]:
    since = now - timedelta(days=days)
    out: dict[str, Any] = {"since": since, "now": now, "days": days}
    out["runs_by_state"] = {(r[0], r[1]): r[2] for r in conn.execute(
        "SELECT job, terminal_state, count(*) FROM runs WHERE started_at >= %s GROUP BY 1, 2 ORDER BY 1, 2",
        (since,)).fetchall()}
    cals = sorted({c for (arr,) in conn.execute(
        "SELECT exchanges_due FROM runs WHERE job = 'hourly' AND started_at >= %s AND exchanges_due IS NOT NULL",
        (since,)).fetchall() for c in arr})
    have = {r[0] for r in conn.execute("SELECT scheduled_for FROM runs WHERE job = 'hourly' AND scheduled_for >= %s",
                                       (since,)).fetchall()}
    missed: list[datetime] = []
    t = ops.next_slot(since)
    while t < now - ops.LATE_SLOT and cals:  # a slot younger than the late limit may still be waiting to run
        if t not in have and ops.decide_slot(t, cals).run:
            missed.append(t)
        t += timedelta(hours=1)
    out["missed_slots"] = missed
    beats: dict[str, dict[str, int]] = {}
    for d, n in conn.execute(
            "SELECT (observed_at AT TIME ZONE 'Europe/Berlin')::date, count(*) FROM events WHERE family = 'SYSTEM' "
            "AND subject_id = 'OPS-HEARTBEAT' AND observed_at >= %s GROUP BY 1", (since,)).fetchall():
        beats.setdefault(str(d), {})["events"] = n
    for d, n in conn.execute(
            "SELECT (started_at AT TIME ZONE 'Europe/Berlin')::date, count(*) FROM runs WHERE job = 'heartbeat' "
            "AND started_at >= %s GROUP BY 1", (since,)).fetchall():
        beats.setdefault(str(d), {})["runs"] = n
    out["heartbeats"] = beats
    out["yahoo_failures"] = {(r[0], r[1]): r[2] for r in conn.execute(
        "SELECT split_part(subject_id, ':', 1), coalesce(nullif(split_part(subject_id, ':', 2), ''), '(batch)'), "
        "count(*) FROM events WHERE family = 'SYSTEM' AND subject_id LIKE 'F-PRICE-%%' AND observed_at >= %s "
        "GROUP BY 1, 2 ORDER BY 3 DESC, 2, 1", (since,)).fetchall()}
    out["events_by_family"] = {r[0]: r[1] for r in conn.execute(
        "SELECT family, count(*) FROM events WHERE observed_at >= %s GROUP BY 1 ORDER BY 1", (since,)).fetchall()}
    entries = digest.read_outbox(outbox, 10 ** 9)
    stamps = {e["ts_utc"] for e in entries if e.get("ts_utc") and
              datetime.strptime(e["ts_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC) >= since}
    out["dry_run_digests"] = len(stamps)
    return out


def render(r: dict[str, Any]) -> str:
    ln = [f"week-report: {r['days']} day(s), {r['since']:%Y-%m-%d %H:%M}Z to {r['now']:%Y-%m-%d %H:%M}Z"]
    ln.append("runs by terminal state:")
    ln += [f"  {job:<10} {st:<13} {n}" for (job, st), n in r["runs_by_state"].items()] or ["  none"]
    m = r["missed_slots"]
    ln.append(f"missed slots: {len(m)}" + ("" if not m else " (" + ", ".join(f"{s:%m-%d %H:%M}Z" for s in m[:12])
                                           + (", ..." if len(m) > 12 else "") + ")"))
    ln.append("heartbeats per Berlin day (event/run):")
    ln += [f"  {d}  event={v.get('events', 0)} run={v.get('runs', 0)}" for d, v in sorted(r["heartbeats"].items())] or ["  none"]
    ln.append("Yahoo failures per symbol (F-PRICE events):")
    ln += [f"  {sym:<10} {fid}  {n}" for (fid, sym), n in r["yahoo_failures"].items()] or ["  none"]
    ln.append("events by family: " + (", ".join(f"{k}={v}" for k, v in r["events_by_family"].items()) or "none"))
    ln.append(f"dry-run digests written: {r['dry_run_digests']}")
    return "\n".join(ln)
