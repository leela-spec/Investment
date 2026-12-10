"""Command line of ipos-watch: `python -m ipos.alerts.cli {init-db,fetch,check-lines,run-once,rules-once,daily-once,serve,
digest-once,heartbeat-now,outbox-tail,purge-unsent,week-report,healthz,backup-failed}`.

Information only. `serve` is the OPS scheduler loop (the container command); `digest-once` triggers one DIGEST
(dry run while TELEGRAM_BOT_TOKEN is empty); `heartbeat-now` writes the SYSTEM heartbeat event without sending.
Output never contains secrets:
only symbols, line ids, states and counts are printed; connection settings are never echoed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import psycopg

from . import db, digest, events, health, lineeval, lines, migrate, ops, price, report, rules, track
from .config import SettingsError, UniverseError, load_universe, tickview_data_dir
from .models import StepResult


def _print_step(res: StepResult) -> None:
    extra = ""
    if res.step == "PRICE":
        extra = f" rows={res.rows} updated={len(res.updated)} failed={len(res.failed)} short={len(res.short)}"
    elif res.step == "LINES":
        extra = (f" lines={res.rows} skipped={len(res.skipped)} removed={len(res.removed)} "
                 f"out_of_universe={res.out_of_universe}")  # RL-20: non-universe drawings, counted and silent
    elif res.step == "LINEEVAL":
        extra = (f" evaluated={len(getattr(res, 'evaluated', []))} seeded={len(getattr(res, 'seeded', []))} "
                 f"transitions={len(getattr(res, 'transitions', []))} skipped={len(res.skipped)} "
                 f"events_inserted={res.inserted} events_ignored={res.ignored}")
    elif res.step == "INDICATORS":
        extra = (f" bars_fetched={getattr(res, 'fetched', 0)} evaluated={len(getattr(res, 'evaluated', []))} "
                 f"seeded={len(getattr(res, 'seeded', []))} transitions={len(getattr(res, 'transitions', []))} "
                 f"skipped={len(res.skipped)} short={len(res.short)} events_inserted={res.inserted} "
                 f"events_ignored={res.ignored}")
    elif res.step == "RULES":
        extra = (f" evaluated={len(getattr(res, 'evaluated', []))} seeded={len(getattr(res, 'seeded', []))} "
                 f"transitions={len(getattr(res, 'transitions', []))} skipped={len(res.skipped)} "
                 f"events_inserted={res.inserted} events_ignored={res.ignored} retry={getattr(res, 'retry', False)}")
    print(f"[{res.step}] status={res.status} failure_ids={','.join(res.failure_ids) or '-'}{extra}")
    if res.error:
        print(f"[{res.step}] error: {res.error}")
    for f in res.findings:
        print(f"[{res.step}]   {f.failure_id} {f.text}")


def _bar_counts(conn: Any) -> dict[str, int]:
    rows = conn.execute('SELECT "interval", count(*) FROM bars GROUP BY "interval" ORDER BY "interval"').fetchall()
    return {iv: n for iv, n in rows}


def cmd_init_db(conn: Any, args: argparse.Namespace) -> int:
    """R1 F06: apply every pending numbered migration under the advisory lock; refuse on a version mismatch."""
    try:
        applied = migrate.migrate(conn)
    except migrate.SchemaMismatch as exc:
        print(f"init-db: refused: {exc}", file=sys.stderr)
        return 3
    print(f"init-db: schema at version {migrate.current_version(conn)}; applied "
          + (", ".join(f"{v:04d}" for v in applied) if applied else "nothing (already current)"))
    return 0


def cmd_fetch(conn: Any, args: argparse.Namespace) -> int:
    uni = load_universe()
    if uni.skipped_line():
        print(uni.skipped_line())
    res = price.run_price(conn, uni.entries)
    _print_step(res)
    print("bars stored: " + ", ".join(f"{iv}={n}" for iv, n in _bar_counts(conn).items()))
    return 0 if res.status != "FAILED" else 1


def cmd_check_lines(conn: Any, args: argparse.Namespace) -> int:
    uni = load_universe()
    out = lineeval.describe_lines(conn, uni.entries, symbol=args.symbol)
    print("\n".join(out) if out else "no active lines")
    return 0


def cmd_run_once(conn: Any, args: argparse.Namespace) -> int:
    now = datetime.now(timezone.utc)
    uni = load_universe()
    if uni.skipped_line():
        print(uni.skipped_line())
    symbols = {e.symbol for e in uni.entries}
    steps: list[StepResult] = []
    steps.append(price.run_price(conn, uni.entries, now))
    lres, diff = lines.run_lines(tickview_data_dir(), symbols, lines.load_active(conn), now)
    lines.save_snapshot(conn, diff, now)
    steps.append(lres)
    # R-OPS-06 (later run): OPS passes the stale set; here LINEEVAL applies its own max_age_1h check.
    steps.append(lineeval.run_lineeval(conn, uni.entries, now, uuid.uuid4()))
    for s in steps:
        _print_step(s)
    print("bars stored: " + ", ".join(f"{iv}={n}" for iv, n in _bar_counts(conn).items()))
    return 1 if steps[0].status == "FAILED" else 0


def cmd_rules_once(conn: Any, args: argparse.Namespace) -> int:
    """One RULES evaluation of the whole universe, then each symbol's rule states. `--seed` seeds only the rules
    that have no state yet and evaluates nothing else, so it can never emit an event."""
    uni = load_universe()
    if uni.skipped_line():
        print(uni.skipped_line())
    res = rules.run_rules(conn, uni.entries, datetime.now(timezone.utc), uuid.uuid4(), seed_only=args.seed)
    _print_step(res)
    if res.not_evaluable:
        print("not evaluable (never applies): " + ", ".join(res.not_evaluable))
    states = rules.load_rule_states(conn, [e.symbol for e in uni.entries])
    for e in uni.entries:
        parts = []
        for rid in rules.RULE_IDS:
            s = states.get((e.symbol, rid))
            parts.append(f"{rid}={s.state} (since {s.state_since}, session {s.last_session_date})" if s
                         else f"{rid}=none")
        print(f"{e.symbol}: " + "; ".join(parts))
    return 1 if res.status == "FAILED" else 0


def cmd_daily_once(conn: Any, args: argparse.Namespace) -> int:
    """One TRACK run of the `daily` job (steps 1, 2, 4): fetch the non-covered Yahoo indicators (`1d`), evaluate them.
    Writes bars, rule states and events like the scheduled job; sends nothing and writes no run record."""
    uni = load_universe()
    res = track.run_track(conn, [e.symbol for e in uni.entries], datetime.now(timezone.utc), uuid.uuid4())
    _print_step(res)
    print("bars stored: " + ", ".join(f"{iv}={n}" for iv, n in _bar_counts(conn).items()))
    return 1 if res.status == "FAILED" else 0


def cmd_digest_once(conn: Any, args: argparse.Namespace) -> int:
    ctx = ops.build_ctx()
    lock_conn = db.connect(autocommit=True)
    try:
        res = ops.digest_once(ctx, conn, lock_conn, datetime.now(timezone.utc))
    except RuntimeError as exc:
        print(f"digest-once: {exc}")
        return 1
    finally:
        lock_conn.close()
    print(f"digest-once: status={res.status} events={res.events_total} parts_sent={res.parts_sent}/{res.parts_total} "
          f"failure_ids={','.join(res.failure_ids) or '-'}")
    if res.dry_run_path:
        print(f"digest-once: DRY_RUN file {res.dry_run_path}")
    return 0 if res.status != "FAILED" else 1


def cmd_heartbeat_now(conn: Any, args: argparse.Namespace) -> int:
    ctx = ops.build_ctx()
    ins, ign = ops.write_heartbeat(conn, ctx, datetime.now(timezone.utc), uuid.uuid4())
    print(f"heartbeat-now: OPS-HEARTBEAT inserted={ins} duplicates_ignored={ign} (send with digest-once)")
    return 0


def cmd_outbox_tail(conn: Any, args: argparse.Namespace) -> int:
    """RUN-09 F1: print the last N entries of the Telegram outbox log (dry run: what would have been sent)."""
    path = digest.outbox_path(os.environ, digest.DEFAULT_DRYRUN_DIR)
    entries = digest.read_outbox(path, args.n)
    if not entries:
        print(f"outbox-tail: no entries in {path}")
        return 0
    for e in entries:
        print(json.dumps(e, ensure_ascii=False))
    return 0


def _parse_utc(text: str) -> datetime:
    t = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def cmd_purge_unsent(conn: Any, args: argparse.Namespace) -> int:
    """RUN-09 F3: mark unsent events observed before `--before` as PURGED; nothing is deleted."""
    n = events.purge_unsent(conn, args.before)
    print(f"purge-unsent: {n} unsent events observed before {args.before:%Y-%m-%dT%H:%M:%SZ} marked PURGED (never sent)")
    return 0


def cmd_week_report(conn: Any, args: argparse.Namespace) -> int:
    """RUN-11 B4: O5/O6 evidence of the last `--days` days from the database and the outbox (read only)."""
    path = digest.outbox_path(os.environ, digest.DEFAULT_DRYRUN_DIR)
    print(report.render(report.collect(conn, datetime.now(timezone.utc), args.days, path)))
    return 0


def cmd_backup_failed(conn: Any, args: argparse.Namespace) -> int:
    """RUN-11 B1: called by backup.sh on a failed backup; writes one SYSTEM event (F-OPS-08, once per day) so the digest
    carries it. The reason is flattened, redacted and cut to 160 characters."""
    now = datetime.now(timezone.utc)
    reason = digest.redact(" ".join(args.reason.split()), os.environ.get("DB_PASSWORD"))[:160]
    ins, ign = ops.gap_event(conn, f"F-OPS-08:backup:{now:%Y-%m-%d}", f"backup failed: {reason}", now,
                             {"check": "F-OPS-08", "step": "BACKUP"})
    print(f"backup-failed: SYSTEM event inserted={ins} duplicates_ignored={ign}")
    return 0


COMMANDS = {"init-db": cmd_init_db, "fetch": cmd_fetch, "check-lines": cmd_check_lines, "run-once": cmd_run_once,
            "rules-once": cmd_rules_once, "daily-once": cmd_daily_once, "digest-once": cmd_digest_once, "heartbeat-now": cmd_heartbeat_now,
            "outbox-tail": cmd_outbox_tail, "purge-unsent": cmd_purge_unsent, "week-report": cmd_week_report,
            "backup-failed": cmd_backup_failed, "healthz": lambda conn, args: health.run()}


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m ipos.alerts.cli", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("serve")  # the scheduler loop; opens its own connections
    for name in COMMANDS:
        sp = sub.add_parser(name)
        if name == "check-lines":
            sp.add_argument("--symbol", help="only lines of this symbol")
        if name == "rules-once":
            sp.add_argument("--seed", action="store_true", help="only seed rules without a state; emit no event")
        if name == "outbox-tail":
            sp.add_argument("-n", type=int, default=10, help="number of entries (default 10)")
        if name == "week-report":
            sp.add_argument("--days", type=int, default=7, help="window in days (default 7)")
        if name == "backup-failed":
            sp.add_argument("--reason", required=True, help="short failure text (no secrets)")
        if name == "purge-unsent":
            sp.add_argument("--before", required=True, type=_parse_utc, help="UTC ISO time, e.g. 2026-12-10T00:00:00Z")
    args = p.parse_args(argv)
    if args.command == "serve":
        return ops.serve_main()
    if args.command == "healthz":  # its own connection and reason line; exit 0 only when healthy
        return health.run()
    if args.command == "outbox-tail":  # a log file only: no database needed
        return cmd_outbox_tail(None, args)
    try:
        conn = db.connect(autocommit=True)
    except SettingsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (psycopg.Error, OSError) as exc:  # driver error text can carry host data, never the password
        print(f"error: database connection failed ({type(exc).__name__})", file=sys.stderr)
        return 2
    try:
        return COMMANDS[args.command](conn, args)
    except UniverseError as exc:
        print(f"error: {exc.failure_id} {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
