"""RUN-11: `week-report` (B4), the health model (B6), the loop tick and 5-second steps (B6, B8), `backup-failed` (B1).
Nothing touches the network; the database is the private test schema of the `pg` fixture."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta, timezone

from ipos.alerts import cli, health, ops, report
from ipos.alerts.models import UniverseEntry
from tests.alerts.test_ops import Keep, at, make_ctx

UTC = timezone.utc
SAP = UniverseEntry("SAP.DE", "XETR", "SAP", False)


def _run(pg, job, slot, state="SENT_DRY_RUN", cals=("XETR",)):
    rid = uuid.uuid4()
    assert ops.start_run(pg, rid, job, slot, slot, list(cals), "t")
    ops.close_run(pg, rid, state, slot + timedelta(minutes=1))


def test_week_report_prints_the_evidence_from_database_and_outbox(pg, tmp_path, capsys, monkeypatch):
    now = at(2026, 12, 10, 12, 0)
    skip = {at(2026, 12, 9, 13, 25), at(2026, 12, 10, 8, 25)}
    slots = [at(2026, 12, 9, h, 25) for h in (12, 13, 14, 15, 16)] + [at(2026, 12, 10, h, 25) for h in (7, 8, 9, 10)]
    for s in slots:
        if s not in skip:
            _run(pg, "hourly", s, "DEGRADED" if s == at(2026, 12, 9, 15, 25) else "SENT_DRY_RUN")
    _run(pg, "heartbeat", at(2026, 12, 9, 17, 0), "SUPPRESSED")
    ops.gap_event(pg, "OPS-HEARTBEAT", "heartbeat", at(2026, 12, 9, 17, 0), {"check": "OPS-HEARTBEAT"})
    ops.gap_event(pg, "F-PRICE-03:NVDA", "symbol missing from frame", at(2026, 12, 9, 15, 25), {"check": "F-PRICE-03"})
    ops.gap_event(pg, "F-PRICE-03:NVDA", "symbol missing from frame", at(2026, 12, 10, 9, 25), {"check": "F-PRICE-03"})
    ops.gap_event(pg, "F-PRICE-01", "download returned no rows", at(2026, 12, 10, 9, 25), {"check": "F-PRICE-01"})
    outbox = tmp_path / "telegram-outbox.jsonl"
    outbox.write_text("".join(json.dumps({"ts_utc": ts, "text": "x"}) + "\n" for ts in
                              ("2026-12-01T10:00:00Z", "2026-12-09T17:30:00Z", "2026-12-09T17:30:00Z",
                               "2026-12-10T09:30:00Z")), encoding="utf-8")
    r = report.collect(pg, now, 1, outbox)
    assert r["missed_slots"] == sorted(skip)
    assert r["runs_by_state"][("hourly", "DEGRADED")] == 1 and r["runs_by_state"][("hourly", "SENT_DRY_RUN")] == 6
    assert r["heartbeats"] == {"2026-12-09": {"events": 1, "runs": 1}}
    assert r["yahoo_failures"] == {("F-PRICE-03", "NVDA"): 2, ("F-PRICE-01", "(batch)"): 1}
    assert r["events_by_family"] == {"SYSTEM": 4}
    assert r["dry_run_digests"] == 2  # the 2026-12-01 line is outside the window; two parts of one send count once
    text = report.render(r)
    assert "missed slots: 2" in text and "dry-run digests written: 2" in text
    monkeypatch.setenv("TELEGRAM_OUTBOX_PATH", str(outbox))
    monkeypatch.setattr(cli, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: now)}))
    assert cli.cmd_week_report(pg, type("A", (), {"days": 7})()) == 0
    assert "runs by terminal state:" in capsys.readouterr().out


def test_backup_failed_writes_one_redacted_system_event_per_day(pg, monkeypatch, capsys):
    monkeypatch.setenv("DB_PASSWORD", "s3cr3t-pw")
    args = type("A", (), {"reason": "pg_dump failed\nfor s3cr3t-pw " + "x" * 400})()
    assert cli.cmd_backup_failed(pg, args) == 0 and cli.cmd_backup_failed(pg, args) == 0
    rows = pg.execute("SELECT family, subject_id, text, context FROM events").fetchall()
    assert len(rows) == 1 and rows[0][0] == "SYSTEM" and rows[0][1].startswith("F-OPS-08:backup:")
    assert "s3cr3t-pw" not in rows[0][2] and len(rows[0][2]) <= 200 and rows[0][3]["check"] == "F-OPS-08"
    assert "s3cr3t-pw" not in capsys.readouterr().out


def test_tick_file_and_healthz_reasons(pg, tmp_path):
    hb = tmp_path / "heartbeat"
    ctx = make_ctx(tmp_path)[0]
    ctx.heartbeat_path = str(hb)
    env = {"HEARTBEAT_PATH": str(hb)}
    sat = at(2026, 12, 12, 10, 0)  # Saturday: no exchange open
    assert "no tick file" in health.check(env, sat, lambda: Keep(pg), [SAP])
    ops.tick(ctx, sat - timedelta(minutes=9))
    assert "last tick 9 min ago" in health.check(env, sat, lambda: Keep(pg), [SAP])
    ops.tick(ctx, sat - timedelta(minutes=1))
    assert health.check(env, sat, lambda: Keep(pg), [SAP]) is None  # tick fresh, Postgres up, no session
    mon = at(2026, 12, 14, 12, 0)  # Monday midday, XETR open, no run and no bar stored
    ops.tick(ctx, mon)
    early = at(2026, 12, 14, 8, 30)  # 30 min after the open: the run age counts from the open, so no "runs:" reason
    ops.tick(ctx, early)
    assert "runs:" not in (health.check(env, early, lambda: Keep(pg), [SAP]) or "")
    ops.tick(ctx, mon)
    assert "no hourly run recorded" in health.check(env, mon, lambda: Keep(pg), [SAP])
    _run(pg, "hourly", mon - timedelta(minutes=35))
    assert "no complete 1h bar" in health.check(env, mon, lambda: Keep(pg), [SAP])

    def down():
        raise OSError("refused")

    assert health.check(env, mon, down, [SAP]) == "postgres: not reachable (OSError)"


def test_serve_ticks_and_sleeps_in_steps_of_at_most_five_seconds(pg, tmp_path):
    ctx = make_ctx(tmp_path)[0]
    ctx.heartbeat_path = str(tmp_path / "heartbeat")
    clock = {"t": at(2026, 12, 12, 10, 0)}
    sleeps: list[float] = []

    def sleep(s):
        sleeps.append(s)
        clock["t"] += timedelta(seconds=s)

    stop = {"n": 0}

    def should_stop():
        stop["n"] += 1
        return stop["n"] > 12

    ops.serve(ctx, connect=lambda: (Keep(pg), Keep(pg)), now_fn=lambda: clock["t"], sleep_fn=sleep,
              should_stop=should_stop)
    assert sleeps and max(sleeps) <= 5.0
    assert health.tick_age(ctx.heartbeat_path, clock["t"] + timedelta(seconds=5)) is not None
    sleeps.clear()
    ops.nap(ctx, 30.0, sleep, lambda: False)
    assert sleeps == [5.0] * 6
