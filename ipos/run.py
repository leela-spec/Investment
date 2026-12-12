"""Stage runner for the weekly pipeline, with structured ``run_log`` history
and the fail-safe contract (C8).

Stages: pull -> canonical -> features/scores -> aggregate -> export.
Fail-safe: a missing **critical** series aborts the export so the last-good
snapshot is preserved, and writes a FAILED_ATTEMPT row; missing non-critical
series only degrade (stale flags + lower confidence), the run continues.

``as_of`` resolution reads the wall-clock (last Friday); nothing downstream of
resolution does, preserving determinism for a fixed ``as_of``.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from ipos.aggregate.contradictions import evaluate as evaluate_contradictions
from ipos.aggregate.modules import aggregate
from ipos.aggregate.portfolio import aggregate_portfolio, convert_to_eur, load_mapping, persist_portfolio_weights
from ipos.aggregate.regime import classify_from_db
from ipos.ai.bundle import narrate, write_bundle
from ipos.ai.provider import load_ai_config
from ipos.config.load import load_registry
from ipos.config.models import Registry
from ipos.etl.portfolio_csv import load_positions
from ipos.etl.pull import pull_all, pull_ohlc
from ipos.forecast import record as record_forecasts
from ipos.export.report import write_report
from ipos.export.snapshot import build_snapshot, validate, write_snapshot
from ipos.report.html import write_html
from ipos.transforms.run import build_canonical, compute
from ipos.warehouse.db import connect, init_db

log = logging.getLogger("ipos.run")

REGIME_BENCHMARK = "SPX"  # benchmark series for the regime classifier (C4)


def last_friday(today: dt.date | None = None) -> dt.date:
    d = today or dt.date.today()
    # weekday(): Mon=0 ... Fri=4
    offset = (d.weekday() - 4) % 7
    return d - dt.timedelta(days=offset)


@dataclass
class RunResult:
    as_of: dt.date
    status: str                      # OK | DEGRADED | FAILED_ATTEMPT
    synthetic: bool = False
    stages: dict = field(default_factory=dict)
    critical_missing: list[str] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    replayed: list[str] = field(default_factory=list)      # archive replay, outside the FRED-only nine
    seed_replay: list[str] = field(default_factory=list)   # replay equal to the synthetic seed
    paths: dict = field(default_factory=dict)


# Series whose replay is expected every week. Empty since 2026-12-11: a FRED key
# is live, so the nine former FRED-only series (DFF, DTWEXBGS, HY_OAS, ICSA,
# IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL) pull real data and any archive replay of
# any series is a fault that must be named. Same value as
# ipos.history.build.DOCUMENTED_PLACEHOLDERS (a test asserts equality).
FRED_ONLY_NINE: frozenset[str] = frozenset()


def replay_summary(reports) -> tuple[list[str], list[str]]:
    """(replayed archive outside ``FRED_ONLY_NINE`` (empty since 2026-12-11), every seed replay).

    A replay of any series means its live legs failed this run and must be
    named (MA-27/MA-29)."""
    replayed = sorted(r.series_id for r in reports
                      if r.from_archive and r.series_id not in FRED_ONLY_NINE)
    seed = sorted(r.series_id for r in reports if getattr(r, "seed_replay", False))
    return replayed, seed


def pull_status_detail(missing, stale, replayed, seed_replay) -> str:
    """Detail text of the pull stage row in run_log."""
    detail = f"missing={missing} stale={stale}"
    if replayed:
        detail += f" replayed archive: {replayed}"
    if seed_replay:
        detail += f" seed replay: {seed_replay}"
    return detail


def _log_stage(con, run_id, as_of, stage, status, started, rows_in=None, rows_out=None, detail=None):
    con.execute(
        """
        INSERT OR REPLACE INTO run_log
          (run_id, as_of_date, stage, status, started_at, finished_at, rows_in, rows_out, detail)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [run_id, as_of, stage, status, started, dt.datetime.now(), rows_in, rows_out, detail],
    )


def run_weekly(
    as_of: dt.date | None = None,
    *,
    db_path: Path | str | None = None,
    registry: Registry | None = None,
    connectors: dict | None = None,
    seed_offline: bool = False,
    ingested_at: dt.datetime | None = None,
    ai_provider: str | None = None,
) -> RunResult:
    reg = registry or load_registry()
    aod = as_of or last_friday()
    run_id = aod.isoformat()
    ingested = ingested_at or dt.datetime.now()

    init_db(reg, db_path)

    result = RunResult(as_of=aod, status="OK")

    with connect(db_path) as con:
        # --- stage: pull (synthetic path under --seed-offline, tagged & flagged) ---
        t0 = dt.datetime.now()
        reports = pull_all(con, reg, as_of=aod, ingested_at=ingested,
                           connectors=connectors, synthetic=seed_offline)
        result.synthetic = any(r.synthetic for r in reports)
        result.stale = sorted(r.series_id for r in reports if r.stale and not r.missing)
        result.missing = sorted(r.series_id for r in reports if r.missing)
        result.critical_missing = sorted(r.series_id for r in reports if r.missing and r.critical)
        result.replayed, result.seed_replay = replay_summary(reports)
        result.stages["pull"] = {
            "series": len(reports), "missing": len(result.missing),
            "critical_missing": len(result.critical_missing), "stale": len(result.stale),
        }
        _log_stage(con, run_id, aod, "pull", "OK", t0,
                   rows_out=sum(r.rows for r in reports),
                   detail=pull_status_detail(result.missing, result.stale,
                                             result.replayed, result.seed_replay))

        # --- FAIL-SAFE: a critical series is missing -> preserve last good ---
        if result.critical_missing:
            _log_stage(con, run_id, aod, "export", "FAILED_ATTEMPT", dt.datetime.now(),
                       detail=f"critical series missing: {result.critical_missing}; "
                              f"last-good snapshot preserved")
            result.status = "FAILED_ATTEMPT"
            log.error("FAILED_ATTEMPT: critical series missing %s", result.critical_missing)
            return result

        # --- stage: canonical + features/scores ---
        t0 = dt.datetime.now()
        nweekly = build_canonical(con, aod, synthetic=seed_offline)
        _log_stage(con, run_id, aod, "canonical", "OK", t0, rows_out=nweekly)

        t0 = dt.datetime.now()
        summ = compute(con, reg, aod, forced_stale=set(result.stale))
        result.stages["score"] = summ
        _log_stage(con, run_id, aod, "score", "OK", t0, rows_out=summ.get("rows"))

        # --- stage: OHLC for the regime benchmark (best-effort; enables real
        #     ATR/range. Skipped for synthetic/offline -> close-only fallback) ---
        if not seed_offline:
            try:
                pull_ohlc(con, reg, [REGIME_BENCHMARK], as_of=aod,
                          ingested_at=ingested, connectors=connectors)
            except Exception as exc:  # never fatal
                log.warning("OHLC pull skipped: %s", exc)

        # --- stage: regime (governor; real ATR/range when OHLC present) ---
        t0 = dt.datetime.now()
        regime = classify_from_db(con, REGIME_BENCHMARK, aod)
        result.stages["regime"] = {
            "label": regime.label, "confidence": regime.confidence,
            "risk_scaler": regime.risk_scaler,
        }
        _log_stage(con, run_id, aod, "regime", "OK", t0,
                   detail=f"{regime.label} conf={regime.confidence} scaler={regime.risk_scaler}")

        # --- stage: aggregate (applies regime risk_scaler) ---
        t0 = dt.datetime.now()
        agg = aggregate(con, reg, aod, regime=regime)
        result.stages["aggregate"] = agg
        _log_stage(con, run_id, aod, "aggregate", "OK", t0, rows_out=agg.get("modules"))

        # --- stage: portfolio (optional; omitted entirely when no CSV is
        #     present -- never a hard dependency, matches the module's own
        #     fail-degraded contract). Runs BEFORE contradictions so
        #     portfolio_weight()/tilt() have data in the DB to read from. ---
        t0 = dt.datetime.now()
        positions = load_positions()
        portfolio_block = None
        if positions is not None and not positions.empty:
            positions, fx_warnings = convert_to_eur(positions, con, aod)
            mapping, unmapped_policy = load_mapping()
            portfolio_block = aggregate_portfolio(positions, mapping, unmapped_policy)
            if fx_warnings:
                portfolio_block["fx_warnings"] = fx_warnings
        n_weights = persist_portfolio_weights(con, aod, portfolio_block)
        result.stages["portfolio"] = {
            "found_csv": portfolio_block is not None,
            "modules": len(portfolio_block["modules"]) if portfolio_block else 0,
            "unmapped": len(portfolio_block["unmapped"]) if portfolio_block else 0,
        }
        _log_stage(con, run_id, aod, "portfolio", "OK", t0, rows_out=n_weights,
                   detail=("no portfolio CSV found" if portfolio_block is None
                           else f"modules={len(portfolio_block['modules'])} "
                                f"unmapped={len(portfolio_block['unmapped'])}"))

        # --- stage: evidence_ingest (WF-07 Stages 1–3) ---
        t0 = dt.datetime.now()
        evidence_ingest_summary = None
        try:
            from ipos.evidence.ingest import ingest_all_pending_evidence
            ingest_res = ingest_all_pending_evidence()
            evidence_ingest_summary = ingest_res.to_dict()
        except Exception as exc:
            log.warning("evidence ingestion failed or skipped: %s", exc)
            evidence_ingest_summary = {"error": str(exc)}

        result.stages["evidence_ingest"] = {
            "computed": evidence_ingest_summary is not None,
            "discovered": evidence_ingest_summary.get("files_discovered", 0) if evidence_ingest_summary else 0,
            "processed": evidence_ingest_summary.get("files_processed", 0) if evidence_ingest_summary else 0,
            "claims_verified": evidence_ingest_summary.get("claims_verified", 0) if evidence_ingest_summary else 0,
            "watches_registered": evidence_ingest_summary.get("watches_registered", 0) if evidence_ingest_summary else 0,
            "actions_registered": evidence_ingest_summary.get("actions_registered", 0) if evidence_ingest_summary else 0,
            "quarantined": evidence_ingest_summary.get("quarantined_count", 0) if evidence_ingest_summary else 0,
        }
        _log_stage(con, run_id, aod, "evidence_ingest", "OK", t0,
                   detail=("no evidence processed" if not evidence_ingest_summary or evidence_ingest_summary.get("files_processed", 0) == 0
                           else f"processed={evidence_ingest_summary.get('files_processed')} "
                                f"claims={evidence_ingest_summary.get('claims_verified')} "
                                f"actions={evidence_ingest_summary.get('actions_registered')} "
                                f"watches={evidence_ingest_summary.get('watches_registered')}"))

        # --- stage: macro_decision (WF-07 Stage 4 / US-06) ---
        t0 = dt.datetime.now()

        macro_decision_summary = None
        macro_decision_obj = None
        reg_info = None
        ov_info = None
        if positions is not None and not positions.empty and portfolio_block is not None:
            overall_row = con.execute(
                "SELECT risk_budget_0_100, confidence_0_100, regime_label, risk_scaler, policy_json, params_json "
                "FROM agg_regime WHERE as_of_date = ?", [aod]
            ).fetchone()
            if overall_row:
                pol = json.loads(overall_row[4]) if overall_row[4] else {}
                par = json.loads(overall_row[5]) if overall_row[5] else {}
                reg_info = {
                    "label": overall_row[2] or "UNCERTAIN",
                    "risk_scaler": overall_row[3],
                    "policy_selectors": pol,
                    "base_risk_budget": par.get("base_risk_budget"),
                }
                mod_rows = con.execute(
                    "SELECT stance_dim, stance_value FROM agg_module WHERE as_of_date = ?", [aod]
                ).fetchall()
                stance_dict = {dim: val for dim, val in mod_rows}
                ov_info = {
                    "risk_budget": overall_row[0],
                    "confidence": overall_row[1],
                    "stance_vector": stance_dict,
                }
                from ipos.portfolio.decision import MacroPortfolioDecisionEngine
                dec_engine = MacroPortfolioDecisionEngine()
                macro_decision_obj = dec_engine.evaluate_decision(
                    positions=positions,
                    regime_info=reg_info,
                    overall_info=ov_info,
                    as_of=aod,
                )
                macro_decision_summary = macro_decision_obj.to_dict()
        result.stages["macro_decision"] = {
            "computed": macro_decision_summary is not None,
            "sectors": len(macro_decision_summary.get("sector_allocations", [])) if macro_decision_summary else 0,
            "confidence_gate": macro_decision_summary.get("gating", {}).get("confidence_gate") if macro_decision_summary else "N/A",
            "allow_adds": macro_decision_summary.get("gating", {}).get("allow_adds") if macro_decision_summary else False,
        }
        _log_stage(con, run_id, aod, "macro_decision", "OK", t0,
                   detail=("no macro decision" if macro_decision_summary is None
                           else f"confidence_gate={macro_decision_summary.get('gating', {}).get('confidence_gate')} "
                                f"allow_adds={macro_decision_summary.get('gating', {}).get('allow_adds')}"))

        # --- stage: action_matrix (WF-07 Stage 5 / US-07) ---
        t0 = dt.datetime.now()
        action_matrix_summary = None
        am = None
        if positions is not None and not positions.empty and portfolio_block is not None and reg_info and ov_info:
            from ipos.portfolio.action_matrix import build_action_matrix
            riskfolio_block = None
            try:
                from ipos.portfolio.action_matrix import load_instrument_names
                from ipos.portfolio.returns import compute_portfolio_risk_diagnostics

                names_map = load_instrument_names()
                riskfolio_block = compute_portfolio_risk_diagnostics(
                    positions, con, as_of=aod, names_map=names_map
                )
            except Exception:
                riskfolio_block = None

            am = build_action_matrix(
                positions,
                reg_info,
                ov_info,
                mapping,
                as_of=aod,
                risk_diagnostics=riskfolio_block,
                use_risk_parity=True,
                macro_decision=macro_decision_obj,
            )
            action_matrix_summary = am.get("summary")
        result.stages["action_matrix"] = {
            "computed": action_matrix_summary is not None,
            "actions": action_matrix_summary.get("actions_count") if action_matrix_summary else {},
            "net_trim_eur": action_matrix_summary.get("net_trim_eur") if action_matrix_summary else 0.0,
            "net_buy_eur": action_matrix_summary.get("net_buy_eur") if action_matrix_summary else 0.0,
        }
        _log_stage(con, run_id, aod, "action_matrix", "OK", t0,
                   detail=("no action matrix" if action_matrix_summary is None
                           else f"actions={action_matrix_summary.get('actions_count')}"))

        # --- stage: order_staging (WF-07 Stage 6) ---
        t0 = dt.datetime.now()
        staged_orders_summary = None
        if am is not None and am.get("items"):
            from ipos.portfolio.order_staging import stage_orders_from_action_matrix
            staged = stage_orders_from_action_matrix(am, as_of=aod)
            staged_orders_summary = staged.get("summary")
        result.stages["order_staging"] = {
            "computed": staged_orders_summary is not None,
            "tickets_count": staged_orders_summary.get("total_tickets_count", 0) if staged_orders_summary else 0,
            "batch_1_count": staged_orders_summary.get("batch_1_capital_release_count", 0) if staged_orders_summary else 0,
            "batch_2_count": staged_orders_summary.get("batch_2_rebalance_deploy_count", 0) if staged_orders_summary else 0,
            "gated_count": staged_orders_summary.get("gated_holdings_count", 0) if staged_orders_summary else 0,
        }
        _log_stage(con, run_id, aod, "order_staging", "OK", t0,
                   detail=("no staged orders" if staged_orders_summary is None
                           else f"tickets={staged_orders_summary.get('total_tickets_count')} "
                                f"batch_1={staged_orders_summary.get('batch_1_capital_release_count')} "
                                f"batch_2={staged_orders_summary.get('batch_2_rebalance_deploy_count')} "
                                f"gated={staged_orders_summary.get('gated_holdings_count')}"))


        # --- stage: forecast log (record-before-the-verdict) ---
        #     Writes down this week's falsifiable calls so they can be scored
        #     later. Nothing reads it yet by design: the logging is time-gated
        #     and cannot be back-filled, whereas the report section can wait.
        #     Append-only, so re-running this week never rewrites an old call.
        #     Never fatal — a run must not fail over its own bookkeeping.
        t0 = dt.datetime.now()
        try:
            fc = record_forecasts(con, aod, reg.defaults.scoring_version)
            result.stages["forecast"] = fc
            _log_stage(con, run_id, aod, "forecast", "OK", t0, rows_out=fc["written"],
                       detail=(f"dims={fc['dims']}"
                               + (f" skipped={fc['skipped']}" if fc["skipped"] else "")))
        except Exception as exc:
            log.warning("forecast log skipped: %s", exc)
            _log_stage(con, run_id, aod, "forecast", "SKIPPED", t0, detail=str(exc))

        # --- stage: contradictions ---
        t0 = dt.datetime.now()
        hits = evaluate_contradictions(con, aod)
        result.stages["contradictions"] = {
            "n": len(hits), "high": sum(1 for h in hits if h["severity"] == "high"),
        }
        _log_stage(con, run_id, aod, "contradictions", "OK", t0, rows_out=len(hits),
                   detail=f"{[h['id'] for h in hits]}")

        # --- stage: export ---
        t0 = dt.datetime.now()
        snap = build_snapshot(con, reg, aod)

        # --- AI layer (last mile): bundle always written ($0 manual path);
        #     interpretation attached only if a live provider is configured ---
        ai_cfg = load_ai_config()
        if ai_provider:  # CLI/caller override
            ai_cfg.provider = ai_provider
        # record which playbook modules the week surfaces (C5 auditability)
        from ipos.ai.playbook import surfaced_playbook_refs
        snap["playbook_selection"] = surfaced_playbook_refs(snap, reg)
        # Machine C research notes (display only; a failure never breaks the report)
        try:
            from ipos.export.research_block import build_research_block
            research = build_research_block(aod)
            if research is not None:
                snap["research"] = research
        except Exception as exc:
            log.warning("research block skipped: %s", exc)
        narration = None
        try:  # AI is the last mile — a provider failure never breaks the report
            narration = narrate(snap, reg, ai_cfg, as_of=aod)
        except Exception as exc:
            log.warning("narration skipped (%s): %s", ai_cfg.provider, exc)
        if narration:
            snap.update(narration)  # interpretation + interpretation_meta
        result.stages["ai"] = {"provider": ai_cfg.provider, "narrated": bool(narration)}

        validate(snap)
        paths = write_snapshot(snap, aod)
        paths.update(write_bundle(snap, reg, ai_cfg, aod))
        paths["report"] = write_report(snap, aod)
        paths.update(write_html(con, snap, aod))
        result.paths = paths
        _log_stage(con, run_id, aod, "export", "OK", t0, detail=str(paths))

    if result.stale or result.missing:
        result.status = "DEGRADED"
    return result


if __name__ == "__main__":
    import sys
    from ipos.cli import cmd_weekly

    sys.exit(cmd_weekly(sys.argv[1:]))

