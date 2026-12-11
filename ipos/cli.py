"""Command-line entry points (C8). One idempotent CLI; Windows Task Scheduler
invokes ``ipos-weekly``.

Subcommands: init, pull, score, weekly, doctor, backfill, replay. Each ``cmd_*``
is a console-script entry point (see pyproject); ``main`` is the ``ipos``
dispatcher.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import sys
from pathlib import Path


def _load_dotenv() -> None:
    """Minimal .env loader (no dependency) — populates os.environ if a .env
    file sits at the repo root and the key is not already set."""
    from ipos.config.load import REPO_ROOT

    env = REPO_ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip())


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _parse_as_of(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s) if s else None


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--as-of", help="Friday week key YYYY-MM-DD (default: last Friday)")
    parser.add_argument("--db", help="path to warehouse.duckdb (default: data/warehouse.duckdb)")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument(
        "--seed-offline", action="store_true",
        help="seed synthetic archive so the pipeline runs with no network (demo/offline)",
    )


# --- entry points -----------------------------------------------------------

def cmd_init(argv: list[str] | None = None) -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(prog="ipos-init", description="Create/upgrade the warehouse and sync dim_series.")
    p.add_argument("--db")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from ipos.config.load import load_registry
    from ipos.warehouse.db import init_db

    report = init_db(load_registry(), args.db)
    print(f"ipos-init: schema={report['schema_version']} "
          f"migrations={report['migrations_applied'] or 'none'} "
          f"dim_series={report['dim_series_synced']}")
    return 0


def cmd_pull(argv: list[str] | None = None) -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(prog="ipos-pull", description="Pull observations into fact_observation.")
    _common(p)
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    import datetime as _dt

    from ipos.config.load import load_registry
    from ipos.etl.pull import pull_all
    from ipos.run import last_friday
    from ipos.warehouse.db import connect, init_db

    reg = load_registry()
    aod = _parse_as_of(args.as_of) or last_friday()
    init_db(reg, args.db)
    with connect(args.db) as con:
        reports = pull_all(con, reg, as_of=aod, ingested_at=_dt.datetime.now(),
                           synthetic=args.seed_offline)
    missing = [r.series_id for r in reports if r.missing]
    stale = [r.series_id for r in reports if r.stale and not r.missing]
    print(f"ipos-pull {aod}: {len(reports)} series, "
          f"{sum(r.rows for r in reports)} rows, missing={missing or 'none'}, stale={stale or 'none'}")
    return 0


def cmd_score(argv: list[str] | None = None) -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(prog="ipos-score", description="Canonicalize, compute features, and score.")
    _common(p)
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from ipos.aggregate.modules import aggregate
    from ipos.config.load import load_registry
    from ipos.run import last_friday
    from ipos.transforms.run import build_canonical, compute
    from ipos.warehouse.db import connect

    reg = load_registry()
    aod = _parse_as_of(args.as_of) or last_friday()
    with connect(args.db) as con:
        build_canonical(con, aod)
        summ = compute(con, reg, aod)
        agg = aggregate(con, reg, aod)
    print(f"ipos-score {aod}: {summ} risk_budget={agg.get('risk_budget')}")
    return 0


def cmd_weekly(argv: list[str] | None = None) -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(prog="ipos-weekly", description="Full weekly run (pull->score->aggregate->export).")
    _common(p)
    p.add_argument("--provider", help="AI narration provider override: none|manual|file|anthropic")
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from ipos.run import run_weekly

    res = run_weekly(
        as_of=_parse_as_of(args.as_of), db_path=args.db, seed_offline=args.seed_offline,
        ai_provider=args.provider,
    )
    print(f"ipos-weekly {res.as_of}: status={res.status}")
    if res.status == "FAILED_ATTEMPT":
        print(f"  critical series missing: {res.critical_missing}; last-good snapshot preserved.", file=sys.stderr)
        return 2
    if res.missing:
        print(f"  missing (degraded): {res.missing}")
    if res.stale:
        print(f"  stale (degraded): {res.stale}")
    if res.replayed:
        print(f"  replayed archive: {res.replayed}")
    if res.seed_replay:
        print(f"  seed replay (stored as synthetic, not real): {res.seed_replay}")
    print(f"  snapshot: {res.paths.get('snapshot')}")
    print(f"  report:   {res.paths.get('report')}")
    return 0


def cmd_doctor(argv: list[str] | None = None) -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(prog="ipos-doctor", description="Health check: config, DB, source freshness.")
    p.add_argument("--db")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from ipos.config.load import load_registry
    from ipos.warehouse.db import DEFAULT_DB_PATH, connect

    reg = load_registry()
    print(f"config: OK — {len(reg.active())} active indicators, {len(reg.modules)} modules")
    print(f"FRED_API_KEY: {'present' if os.environ.get('FRED_API_KEY') else 'MISSING (Phase 1 needs it for live FRED)'}")
    db = Path(args.db) if args.db else DEFAULT_DB_PATH
    if not db.exists():
        print(f"warehouse: MISSING at {db} — run ipos-init")
        return 1
    with connect(db, read_only=True) as con:
        n = con.execute("SELECT count(*) FROM dim_series WHERE enabled").fetchone()[0]
        last = con.execute("SELECT max(as_of_date) FROM agg_regime").fetchone()[0]
        syn_obs = con.execute(
            "SELECT count(*) FROM fact_observation WHERE vintage_id LIKE 'synthetic@%'"
        ).fetchone()[0]
        syn_weekly = con.execute(
            "SELECT count(*) FROM fact_weekly WHERE vintage_id LIKE 'synthetic@%'"
        ).fetchone()[0]
        agg_weeks = con.execute("SELECT count(DISTINCT as_of_date) FROM agg_module").fetchone()[0]
    print(f"warehouse: OK — {n} enabled series, last snapshot week: {last or 'none yet'}")

    # Synthetic (--seed-offline) rows in a real warehouse: inert for a series
    # that also has real history, but where real history is missing they become
    # the canonical value and produce scores indistinguishable from real ones
    # (fact_score has no vintage column). Third occurrence found 2026-07-27.
    if syn_weekly:
        print(f"synthetic data: [!] {syn_weekly} CANONICAL row(s) are synthetic -- these FEED "
              f"SCORING. Run `python scripts/purge_synthetic.py` (dry run) to inspect.")
    elif syn_obs:
        print(f"synthetic data: {syn_obs} synthetic observation(s) present but none reached "
              f"fact_weekly (inert). `python scripts/purge_synthetic.py` removes them.")
    else:
        print("synthetic data: none — warehouse is clean")

    # The aggregate layer is only written for the week a run executes, so the
    # report's regime path / stance history is as deep as ipos-replay made it.
    if agg_weeks < 8:
        print(f"aggregate history: {agg_weeks} week(s) — too shallow for the report's regime "
              f"path and stance sparklines. Run `ipos-replay --weeks 26`.")
    else:
        print(f"aggregate history: {agg_weeks} week(s) of module/stance/regime rows")
    return 1 if syn_weekly else 0


def cmd_backfill(argv: list[str] | None = None) -> int:
    _load_dotenv()
    from ipos.backfill import main as backfill_main

    return backfill_main(argv)


def cmd_replay(argv: list[str] | None = None) -> int:
    """Rebuild the aggregate layer (module scores, stance, regime) for past
    weeks from scores already stored — no network. Gives the report its
    regime trail and stance/module history."""
    _load_dotenv()
    p = argparse.ArgumentParser(
        prog="ipos-replay",
        description="Recompute agg_module/agg_regime for past weeks from stored scores.",
    )
    p.add_argument("--weeks", type=int, default=None,
                   help=f"how many recent scored weeks to rebuild (default: {'26'})")
    p.add_argument("--db")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--allow-synthetic", action="store_true",
                   help="also rebuild weeks whose canonical values are synthetic "
                        "(demo/offline only — never for a real warehouse)")
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from ipos.config.load import load_registry
    from ipos.replay import DEFAULT_WEEKS, replay_aggregates
    from ipos.warehouse.db import connect

    reg = load_registry()
    with connect(args.db) as con:
        rep = replay_aggregates(
            con, reg, weeks=args.weeks or DEFAULT_WEEKS,
            allow_synthetic=args.allow_synthetic,
        )
    if not rep["weeks"]:
        print("ipos-replay: no scored weeks found — run ipos-score/ipos-weekly first")
        return 1
    print(f"ipos-replay: rebuilt {rep['done']}/{rep['weeks']} weeks "
          f"({rep['first']} .. {rep['last']})")
    if rep["skipped_synthetic"]:
        print(f"  skipped {len(rep['skipped_synthetic'])} week(s) with synthetic "
              f"canonical data: {rep['skipped_synthetic'][0]} .. "
              f"{rep['skipped_synthetic'][-1]}")
    if rep["failed"]:
        print(f"  failed: {rep['failed']}", file=sys.stderr)
    return 0


def cmd_ingest_evidence(argv: list[str] | None = None) -> int:
    """Ingest pending research drops from data/inbox/research/ into the Action/Watch Register."""
    _load_dotenv()
    p = argparse.ArgumentParser(
        prog="ipos-ingest-evidence",
        description="Ingest research drops into the Action/Watch Register.",
    )
    p.add_argument("--inbox", help="Path to research inbox directory (default: data/inbox/research)")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from ipos.evidence.ingest import ingest_all_pending_evidence

    inbox_path = Path(args.inbox) if args.inbox else None
    res = ingest_all_pending_evidence(inbox_dir=inbox_path)
    print(
        f"ipos-ingest-evidence: discovered={res.files_discovered}, processed={res.files_processed}, "
        f"skipped={res.files_skipped_receipt}, claims={res.claims_verified}, "
        f"watches={res.watches_registered}, actions={res.actions_registered}, "
        f"quarantined={res.quarantined_count}"
    )
    if not args.inbox:
        # PDFs / markdown / text in the inbox become stored text documents (no register rows)
        from ipos.evidence.document_store import format_report, ingest_inbox_documents

        print(format_report(ingest_inbox_documents()))
    if res.errors:
        for err in res.errors:
            print(f"  [ERROR] {err}", file=sys.stderr)
        return 1
    return 0


def cmd_fixture_acceptance(argv: list[str] | None = None) -> int:
    """Run the pinned offline fixture acceptance path."""
    p = argparse.ArgumentParser(
        prog="ipos fixture-acceptance",
        description="Validate pinned research and portfolio fixtures offline.",
    )
    p.add_argument(
        "--manifest",
        default="configs/fixture_acceptance.yaml",
        help="Pinned fixture manifest",
    )
    p.add_argument(
        "--output",
        help="New output directory (default: timestamped implementation-runs path)",
    )
    args = p.parse_args(argv)
    from ipos.config.load import REPO_ROOT
    from ipos.fixture_acceptance import FixtureAcceptanceError, run_fixture_acceptance

    if args.output:
        output = Path(args.output)
    else:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        output = REPO_ROOT / "implementation-runs" / "fixture-acceptance" / stamp
    try:
        result = run_fixture_acceptance(Path(args.manifest), output)
    except FixtureAcceptanceError as exc:
        print(f"ipos fixture-acceptance: FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"ipos fixture-acceptance: {result['status']} — {output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(prog="ipos", description="Investment Process OS CLI.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("init", "pull", "score", "weekly", "doctor", "backfill", "replay", "ingest-evidence", "fixture-acceptance"):
        sub.add_parser(name, add_help=False)
    if not argv:
        p.print_help()
        return 1
    cmd, rest = argv[0], argv[1:]
    dispatch = {
        "init": cmd_init, "pull": cmd_pull, "score": cmd_score,
        "weekly": cmd_weekly, "doctor": cmd_doctor, "backfill": cmd_backfill,
        "replay": cmd_replay, "ingest-evidence": cmd_ingest_evidence,
        "fixture-acceptance": cmd_fixture_acceptance,
    }
    if cmd not in dispatch:
        p.print_help()
        return 1
    return dispatch[cmd](rest)


if __name__ == "__main__":
    raise SystemExit(main())
