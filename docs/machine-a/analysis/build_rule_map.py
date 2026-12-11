"""MA-02 / critical-path E2: build the rule-to-source map for the 126 advisor rules.

Reads (read-only, no warehouse needed):
  ipos/advisor/rule_engine.py   the 126 rules R001..R126 (imported, not copied)
  03_extract/rules.jsonl        126 seminar rules   (provenance proof, ids verified)
  03_extract/indicators.jsonl   34 seminar indicators (provenance proof, ids verified)
  configs/registry.yaml         the 22 active series and their modules
  configs/registry_120.yaml     candidate registry (series ids only, for the ranking)
  docs/machine-a/series-trace.csv  22 series rows (cross-check of the series list)

Writes:
  docs/machine-a/rule-map.csv         one row per rule (126)
  docs/machine-a/rule-map-series.csv  one row per active series (22)
Prints a summary (bucket counts, missing-input ranking, reconciliation with the
earlier shadow run) to stdout. Deterministic: no clock, no RNG, sorted output.

Run: cd /mnt/c/GitDev/Investment && ./.venv/Scripts/python.exe -I docs/machine-a/analysis/build_rule_map.py

How an advisor rule reads state: a rule is a lambda over AdvisorState and calls
s.ind(series) (score), s.val(series) (raw value), s.mod(module) (module score)
and s.module_spread.get(module). The script runs every lambda against recording
probe states and collects the keys it touches (union over probes), so
short-circuit branches are covered without parsing source text.

Classification (all evidence is an id that this script verifies exists):
  seminar      every data series the rule reads is a seminar indicator
               (SEMINAR_SERIES) and a seminar rule/indicator id is cited.
  U            partial or topic-level link only (SEMINAR_PARTIAL): the rule mixes
               seminar and non-seminar series, or names a quantity the seminar
               covers under a different series. Not proven either way.
  project-made no series the rule reads is a seminar indicator and no seminar
               rule names the topic. SPX is the seminar's "reference benchmark"
               (equity_sp500_index), not a signal source, so it does not count.
               Module scores are project aggregates and do not count either.

seminar_quality (rows that cite a seminar rule only; blank otherwise):
  clean                 cited seminar rule is verified and gives a direction.
  unverified_direction  cited seminar rule has needs_verification true (derived
                        from rules.jsonl), so the rule's direction is not backed.
  contradicts           CONTRADICTS: the advisor direction opposes the seminar
                        rule; the row is bucket U.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ipos.advisor.rule_engine import RULES, AdvisorState  # noqa: E402

# ---------------------------------------------------------------------------
# Seminar evidence tables (hand-curated; every id is verified against 03_extract)
# ---------------------------------------------------------------------------
# advisor series id -> indicators.jsonl id
_COT = "positioning_cftc_commitments_of_traders_net_positions"
SEMINAR_SERIES = {
    "T10Y2Y": "rates_yield_curve_us_10y_minus_2y_t10y2y",
    "T10Y3M": "rates_yield_curve_us_10y_minus_3m",
    "WALCL": "liquidity_fed_balance_sheet_total_assets_walcl",
    "UMCSENT": "macro_consumer_sentiment_university_of_michigan",
    "ISM_PMI": "macro_ism_manufacturing_pmi_headline",
    "ISM_NEW_ORDERS": "macro_ism_new_orders",
    "ISM_EMPLOYMENT": "macro_ism_employment",
    "ISM_INVENTORIES": "macro_ism_inventories",
    "ISM_SUPPLIER_DELIV": "macro_ism_supplier_deliveries",
    "PUTCALL_CBOE": "sentiment_cboe_put_call_ratio_pcratcbo",
    "COT_SPX_COMM": _COT, "COT_SPX_SPEC": _COT, "COT_10Y_COMM": _COT,
    "COT_10Y_SPEC": _COT, "COT_ED_SPEC": _COT, "COT_USD_IDX_SPEC": _COT,
    "COT_JPY_COMM": _COT, "COT_EUR_COMM": _COT, "COT_CRUDE_SPEC": _COT,
    "COT_GOLD_COMM": _COT, "COT_COPPER_SPEC": _COT, "COT_AGG_SPEC_Z": _COT,
}
# Series that exist in indicators.jsonl but are benchmarks, not signal sources.
BENCHMARK_ONLY = {"SPX": "equity_sp500_index"}

# rule_id -> seminar rules.jsonl ids that carry the rule's logic (rule-level proof)
SEMINAR_RULES = {
    "R008": ["rule_put_call_high_bearish_positioning_buy_signal", "rule_put_call_threshold_1_1_signal_value"],
    "R009": ["rule_put_call_high_bearish_positioning_buy_signal", "rule_put_call_threshold_1_1_signal_value"],
    "R019": ["rule_yield_curve_interpretation_growth_expectations"],
    "R020": ["rule_define_flat_and_inverse_curve", "rule_most_reliable_spreads_3m10y_and_2y10y"],
    "R021": ["rule_define_flat_and_inverse_curve", "rule_most_reliable_spreads_3m10y_and_2y10y"],
    "R022": ["rule_define_flat_and_inverse_curve", "rule_most_reliable_spreads_3m10y_and_2y10y"],
    "R093": ["rule_ism_above_50_expansion", "rule_ism_is_reliable_leading_indicator"],
    "R094": ["rule_ism_below_50_downside_risk", "rule_ism_is_reliable_leading_indicator"],
    "R095": ["rule_ism_is_reliable_leading_indicator"],
    "R096": ["rule_ism_is_reliable_leading_indicator"],
    "R099": ["rule_ism_is_reliable_leading_indicator"],
    "R100": ["rule_ism_is_reliable_leading_indicator"],
    "R101": ["rule_ism_is_reliable_leading_indicator"],
    "R105": ["rule_consumer_confidence_extremes_contrarian"],
    "R106": ["rule_consumer_confidence_extremes_contrarian"],
    "R111": ["rule_use_fed_walcl_as_qe_proxy"],
}
for _rid in ["R079", "R080", "R081", "R082", "R083", "R084", "R085", "R086",
             "R087", "R088", "R089", "R090", "R091"]:
    SEMINAR_RULES[_rid] = ["rule_positioning_cot_use_extremes"]

# Direction notes where the rule's reading differs from the seminar rule text.
DIRECTION_NOTES = {
    "R105": "seminar says consumer sentiment is contrarian at extremes; rule reads it trend-following",
    "R106": "seminar says consumer sentiment is contrarian at extremes; rule reads it trend-following",
    "R090": "COT_AGG_SPEC_Z is a project-derived aggregate; seminar names COT net positions by asset",
    "R091": "COT_AGG_SPEC_Z is a project-derived aggregate; seminar names COT net positions by asset",
}

# Cited seminar rule contradicts the advisor rule's direction -> bucket U, quality "contradicts".
CONTRADICTS = {"R105", "R106"}

# rule_id -> (seminar rules.jsonl ids, seminar indicators.jsonl ids, why not proven)
SEMINAR_PARTIAL = {
    "R006": ([], ["sentiment_cnn_fear_greed_component_stock_price_breadth"],
             "topic only: seminar has a breadth component inside CNN Fear&Greed; rule reads a different series"),
    "R007": ([], ["sentiment_cnn_fear_greed_component_stock_price_breadth"],
             "topic only: breadth divergence; seminar breadth is a Fear&Greed component, rule reads SPX_200DMA_BREADTH"),
    "R017": ([], ["sentiment_cnn_fear_greed_component_stock_price_breadth"],
             "topic only: advancers/decliners; seminar breadth is a Fear&Greed component, rule reads NYSE_ADV_DEC_50DMA"),
    "R023": (["rule_liquidity_policy_rate_cut_supports_risk_assets"], [],
             "topic only: seminar rule is about policy-rate cuts; DFF is not a seminar indicator"),
    "R102": (["rule_prefer_manufacturing_over_services_for_signal_quality"],
             ["macro_ism_manufacturing_pmi_headline"],
             "mixed: reads ISM_NONMAN_PMI (not a seminar indicator) with ISM_PMI (seminar); seminar prefers manufacturing over services"),
    "R103": (["rule_prefer_manufacturing_over_services_for_signal_quality"],
             ["macro_ism_manufacturing_pmi_headline"],
             "mixed: reads ISM_NONMAN_PMI (not a seminar indicator) with ISM_PMI (seminar); seminar prefers manufacturing over services"),
    "R112": (["rule_use_fed_walcl_as_qe_proxy"], ["liquidity_fed_balance_sheet_total_assets_walcl"],
             "mixed: reads WRESBAL (not a seminar indicator) with WALCL (seminar)"),
    "R115": (["rule_use_fed_walcl_as_qe_proxy"], ["liquidity_fed_balance_sheet_total_assets_walcl"],
             "topic only: NET_LIQ_FED is derived from WALCL minus TGA and RRP; seminar names WALCL only"),
    "R116": (["rule_use_fed_walcl_as_qe_proxy"], ["liquidity_fed_balance_sheet_total_assets_walcl"],
             "topic only: NET_LIQ_FED is derived from WALCL minus TGA and RRP; seminar names WALCL only"),
}

# Rules that read seminar series but are not a seminar signal.
PROJECT_OVERRIDE = {
    "R092": "data-availability check on the COT inputs, not a market signal; the seminar COT rule "
            "(rule_positioning_cot_use_extremes) is about extremes, not staleness",
}

PROBES = (0, 25, 50, 75, 100)


# ---------------------------------------------------------------------------
# Input discovery by recording probes
# ---------------------------------------------------------------------------
class _Spread(dict):
    def __init__(self, probe, log):
        super().__init__()
        self._p, self._log = probe, log

    def get(self, key, default=None):
        self._log["spread"].add(key)
        return self._p


class _Rec(AdvisorState):
    def __init__(self, probe, log):
        super().__init__(as_of="probe", module_scores={}, module_confidence={}, module_spread=_Spread(probe, log),
                         indicator_scores={}, indicator_values={}, regime="TRENDY", regime_confidence=50.0)
        self._p, self._log = probe, log

    def ind(self, series_id):
        self._log["series"].add(series_id)
        return self._p

    def val(self, series_id):
        self._log["series"].add(series_id)
        return self._p - 50

    def mod(self, module_id):
        self._log["module"].add(module_id)
        return self._p


def discover_inputs(rule):
    log = {"series": set(), "module": set(), "spread": set()}
    for p in PROBES:
        try:
            rule.when(_Rec(p, log))
        except Exception:  # noqa: BLE001
            pass
    # all-missing probe: guards like `if s.ind(x) is not None` touch their first key
    class _None(_Rec):
        def ind(self, series_id):
            self._log["series"].add(series_id)
            return None

        def val(self, series_id):
            self._log["series"].add(series_id)
            return None

        def mod(self, module_id):
            self._log["module"].add(module_id)
            return None
    try:
        rule.when(_None(50, log))
    except Exception:  # noqa: BLE001
        pass
    return log


class _Avail(AdvisorState):
    """State with exactly the available keys present (score 50, value 0.0)."""

    def __init__(self, series, modules):
        super().__init__(as_of="avail", module_scores={m: 50.0 for m in modules},
                         module_confidence={m: 50.0 for m in modules},
                         module_spread={m: 0.0 for m in modules},
                         indicator_scores={s: 50.0 for s in series},
                         indicator_values={s: 0.0 for s in series},
                         regime="TRENDY", regime_confidence=50.0)


# ---------------------------------------------------------------------------
def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def main():
    sem_rules = {r["id"]: r for r in load_jsonl(ROOT / "03_extract/rules.jsonl")}
    sem_inds = {r["id"]: r for r in load_jsonl(ROOT / "03_extract/indicators.jsonl")}
    reg = yaml.safe_load(open(ROOT / "configs/registry.yaml", encoding="utf-8"))["indicators"]
    series22 = {i["series_id"]: i["module_id"] for i in reg}
    modules = sorted(set(series22.values()))
    trace = list(csv.DictReader(open(ROOT / "docs/machine-a/series-trace.csv", encoding="utf-8")))
    assert sorted(t["series_id"] for t in trace) == sorted(series22), "series-trace and registry disagree"
    trace_by = {t["series_id"]: t for t in trace}

    # evidence ids must exist
    for sid, iid in SEMINAR_SERIES.items():
        assert iid in sem_inds, (sid, iid)
    assert BENCHMARK_ONLY["SPX"] in sem_inds
    for rid, ids in SEMINAR_RULES.items():
        for i in ids:
            assert i in sem_rules, (rid, i)
    for rid, (ra, ia, _) in SEMINAR_PARTIAL.items():
        for i in ra:
            assert i in sem_rules, (rid, i)
        for i in ia:
            assert i in sem_inds, (rid, i)
    # series-trace seminar_provenance must agree with the 22 that are seminar series
    for sid, t in trace_by.items():
        has = t["seminar_provenance"] != "none"
        assert has == (sid in SEMINAR_SERIES), f"provenance mismatch {sid}"
        if has:
            assert t["seminar_provenance"] == SEMINAR_SERIES[sid], sid

    reg120 = set(re.findall(r"series_id:\s*([A-Za-z0-9_]+)",
                            open(ROOT / "configs/registry_120.yaml", encoding="utf-8").read()))

    rows, reads = [], {}
    engine_nonnone = {}
    avail_state = _Avail(set(series22), set(modules))
    for rule in RULES:
        log = discover_inputs(rule)
        series = sorted(log["series"])
        mods = sorted(log["module"])
        spreads = sorted(log["spread"])
        unknown_mods = [m for m in mods + spreads if m not in modules]
        assert not unknown_mods, (rule.rule_id, unknown_mods)
        reads[rule.rule_id] = series
        needed = series + [f"module:{m}" for m in mods] + [f"module_spread:{m}" for m in spreads]
        missing = [s for s in series if s not in series22]
        present = [s for s in series if s in series22]
        if not series or not missing:
            avail = "all"
        elif present:
            avail = "some"
        else:
            avail = "none"
        evaluable = "yes" if not missing else "no"
        engine_nonnone[rule.rule_id] = rule.when(avail_state) is not None

        # --- source classification ---
        rid = rule.rule_id
        sem_series = [s for s in series if s in SEMINAR_SERIES]
        other_signal = [s for s in series if s not in SEMINAR_SERIES and s not in BENCHMARK_ONLY]
        if rid in SEMINAR_PARTIAL:
            ra, ia, why = SEMINAR_PARTIAL[rid]
            kind = "unknown"
            refs = [f"rules.jsonl:{i}" for i in ra] + [f"indicators.jsonl:{i}" for i in ia]
            ref = "U: " + why + "; refs " + ", ".join(refs)
        elif rid in SEMINAR_RULES:
            assert sem_series and not other_signal, (rid, series)
            kind = "unknown" if rid in CONTRADICTS else "seminar"
            refs = [f"03_extract/rules.jsonl:{i}" for i in SEMINAR_RULES[rid]]
            refs += sorted({f"03_extract/indicators.jsonl:{SEMINAR_SERIES[s]}" for s in sem_series})
            ref = ", ".join(refs)
            if rid in CONTRADICTS:
                ref = "U: contradicts the cited seminar rule; " + ref
            if rid in DIRECTION_NOTES:
                ref += f" [note: {DIRECTION_NOTES[rid]}]"
        elif rid in PROJECT_OVERRIDE:
            kind = "project-made"
            ref = "no seminar match: " + PROJECT_OVERRIDE[rid]
        else:
            assert not sem_series, f"{rid} reads seminar series {sem_series} but has no evidence entry"
            kind = "project-made"
            legs = ", ".join(series) if series else "module scores only"
            bench = " (SPX is a benchmark, not a seminar signal)" if "SPX" in series else ""
            ref = (f"no seminar match: reads {legs}{bench}; none is a seminar indicator and no "
                   f"03_extract/rules.jsonl rule names the topic; rule_engine.py header claims seminar "
                   f"origin but gives no seminar rule id for {rid}")

        if kind == "unknown":
            bucket = "U"
        elif kind == "seminar":
            bucket = "A" if evaluable == "yes" else "B"
        else:
            bucket = "C" if evaluable == "yes" else "D"

        # seminar_quality: only rows that cite a seminar rule (SEMINAR_RULES) carry a value.
        if rid in CONTRADICTS:
            quality = "contradicts"
        elif rid in SEMINAR_RULES:
            unverified = any(sem_rules[i].get("needs_verification") for i in SEMINAR_RULES[rid])
            quality = "unverified_direction" if unverified else "clean"
        else:
            quality = ""

        rows.append({
            "rule_id": rid, "rule_name": rule.name, "source_kind": kind, "source_ref": ref,
            "inputs_needed": ";".join(needed) if needed else "none",
            "inputs_available_in_22": avail, "missing_inputs": ";".join(missing),
            "evaluable_today": evaluable, "bucket": bucket,
            "seminar_quality": quality,
        })

    assert len(rows) == 126 and all(r["bucket"] for r in rows)
    assert len({r["rule_id"] for r in rows}) == 126

    cols = ["rule_id", "rule_name", "source_kind", "source_ref", "inputs_needed",
            "inputs_available_in_22", "missing_inputs", "evaluable_today", "bucket",
            "seminar_quality"]
    with open(ROOT / "docs/machine-a/rule-map.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # --- series map ---
    by_series = defaultdict(list)
    for rid, ser in reads.items():
        for s in ser:
            by_series[s].append(rid)
    with open(ROOT / "docs/machine-a/rule-map-series.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["series_id", "module", "rules_reading_it", "rule_ids"])
        for s in sorted(series22):
            ids = sorted(by_series.get(s, []))
            w.writerow([s, series22[s], len(ids), ";".join(ids)])

    # --- summary to stdout ---
    bc = Counter(r["bucket"] for r in rows)
    print("BUCKETS", {k: bc.get(k, 0) for k in "ABCDU"})
    sq = Counter(r["seminar_quality"] for r in rows if r["seminar_quality"])
    print("SEMINAR_QUALITY cited=%d clean=%d unverified_direction=%d contradicts=%d" % (
        sum(sq.values()), sq["clean"], sq["unverified_direction"], sq["contradicts"]))
    print("SOURCE_KIND", dict(sorted(Counter(r["source_kind"] for r in rows).items())))
    ev = sum(1 for r in rows if r["evaluable_today"] == "yes")
    print("EVALUABLE_TODAY (all series in the 22)", ev)
    print("AVAIL", dict(sorted(Counter(r["inputs_available_in_22"] for r in rows).items())))
    for b in "ABCDU":
        ids = [r["rule_id"] for r in rows if r["bucket"] == b]
        print(f"BUCKET {b} n={len(ids)} first3={ids[:3]} evaluable={sum(1 for r in rows if r['bucket']==b and r['evaluable_today']=='yes')}")

    # missing-input ranking
    miss_reads = defaultdict(set)
    sole = defaultdict(set)
    for r in rows:
        ms = [m for m in r["missing_inputs"].split(";") if m]
        for m in ms:
            miss_reads[m].add(r["rule_id"])
        if len(ms) == 1:
            sole[ms[0]].add(r["rule_id"])
    rank = sorted(miss_reads, key=lambda m: (-len(miss_reads[m]), -len(sole[m]), m))
    print("MISSING_DISTINCT", len(rank))
    print("RANK series|rules_reading|sole_unlock|in_registry_120|seminar_indicator")
    for m in rank:
        print(f"RANK {m}|{len(miss_reads[m])}|{len(sole[m])}|{'yes' if m in reg120 else 'no'}|{'yes' if m in SEMINAR_SERIES else 'no'}")

    # reconciliation vs engine behaviour on the 22
    nn = {k for k, v in engine_nonnone.items() if v}
    ev_ids = {r["rule_id"] for r in rows if r["evaluable_today"] == "yes"}
    print("ENGINE_NON_NONE_ON_22", len(nn))
    print("ENGINE_NON_NONE_BUT_MISSING_INPUT", sorted(nn - ev_ids))
    print("ALL_INPUTS_BUT_ENGINE_NONE", sorted(ev_ids - nn))
    allser = sorted({s for v in reads.values() for s in v})
    print("DISTINCT_SERIES_READ", len(allser), "in22", sum(1 for s in allser if s in series22),
          "not_in22", sum(1 for s in allser if s not in series22),
          "not_in22_in_registry_120", sum(1 for s in allser if s not in series22 and s in reg120))
    print("TRACE_MENTIONS_MISMATCH",
          [(s, trace_by[s]["advisor_rule_mentions"], len(by_series.get(s, []))) for s in sorted(series22)
           if int(trace_by[s]["advisor_rule_mentions"]) != len(by_series.get(s, []))])


if __name__ == "__main__":
    main()
