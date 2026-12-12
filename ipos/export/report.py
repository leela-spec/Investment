"""Deterministic ``report.md`` rendered from the snapshot alone (no LLM).

This is the resilience-rank-4 property: the weekly report is fully useful with
every AI option switched off. Phase 2 appends an LLM "Interpretation" section;
Phase 1 stops here.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from jinja2 import Environment

from ipos.aggregate.portfolio import portfolio_vs_stance
from ipos.export.report_facts import cluster_rows, holdings_age
from ipos.export.snapshot import EXPORTS_DIR

# Whitespace-control note, kept in Python rather than a Jinja comment on purpose:
# the environment below sets ``trim_blocks``, which eats the first newline after a
# block tag. Any template line ENDING in ``{% endif %}`` therefore swallows the
# line that follows it -- which silently collapsed the Policy/Degraded bullets
# (fixed 2026-07-27) and then the Risk budget/Breadth bullets (2026-07-29). The
# fix is Jinja's per-tag override ``{% endif +%}``, NOT an extra ``{{ nl }}``:
# appending an expression tag stops ``{% endif %}`` from being newline-adjacent,
# so the literal newline survives too and you get a blank line instead.
# ``{{ nl }}`` remains correct for bullets that live entirely inside a conditional.
_TEMPLATE = """# IPOS Weekly Report — {{ as_of }}

_Scoring version {{ scoring_version }} · schema {{ schema_version }} · code computes, LLM narrates._
{% if flags.synthetic_data %}
> 🧪 **SYNTHETIC DEMO DATA** (`--seed-offline`) — does NOT reflect real markets; for illustration only.
{% endif %}

## Overall
- **Risk budget:** {{ "%.1f"|format(overall.risk_budget) }} / 100{% if regime.base_risk_budget is not none %} (base {{ "%.1f"|format(regime.base_risk_budget) }} × regime scaler {{ regime.risk_scaler }}){% endif +%}
- **Confidence:** {{ "%.1f"|format(overall.confidence) }} / 100
- **Breadth:** {% if breadth and breadth.pct_above_50 is not none %}{{ "%.0f"|format(breadth.pct_above_50) }}% of {{ breadth.n_scored }} indicators score above 50{% if breadth.pct_improving is not none %}; {{ "%.0f"|format(breadth.pct_improving) }}% improved this week{% endif %}{% else %}n/a{% endif +%}
- **Regime:** {{ regime.label or "n/a" }}{% if regime_run %} (unchanged for {{ regime_run.weeks }} week{{ "s" if regime_run.weeks != 1 }}, since {{ regime_run.since }}){% endif %}{% if regime.confidence is not none %} (confidence {{ "%.0f"|format(regime.confidence) }}, risk_scaler {{ regime.risk_scaler }}){% endif %}{% if regime.policy_selectors %}{{ nl }}  - _Policy:_ size {{ regime.policy_selectors.position_size }} · entry {{ regime.policy_selectors.entry_style }} · trail {{ regime.policy_selectors.trailing_stop }} · stop {{ regime.policy_selectors.initial_stop }}{% endif %}{% if regime.features %}{{ nl }}  - _Classifier measurements:_ {% for k, v in regime.features|dictsort %}{{ k }} = {% if v is none %}—{% else %}{{ v }}{% endif %}{% if not loop.last %} · {% endif %}{% endfor %}{% endif %}{% if flags.degraded %}{{ nl }}- ⚠️ **Degraded run:** {{ data_quality.n_stale }} stale, {{ data_quality.n_missing }} missing series{% endif %}

{% if budget_attribution %}### What moved the risk budget
Change in the **base** budget (before the regime scaler) from {{ budget_attribution.prev_as_of }}: **{{ "%+.2f"|format(budget_attribution.delta) }}** points ({{ "%.1f"|format(budget_attribution.base_from) }} → {{ "%.1f"|format(budget_attribution.base_to) }}). Contributions are additive and sum to that change.{% if budget_attribution.basis == "backfill_budget" %} Both weeks are recomputed from the warehouse history with the same rules, as on the dashboard.{% endif +%}
{% for note in budget_attribution.get("notes", []) %}
> ⚠️ {{ note }}
{% endfor %}

| Module | Contribution (score pts) |
|---|---|
{% for c in budget_attribution.contributions %}| {{ c.module }} | {{ "%+.2f"|format(c.contribution) }} |
{% endfor %}
{% endif %}
### Stance vector
| Dimension | Tilt |
|---|---|
{% for dim, val in stance_sorted %}| {{ dim }} | {{ "%+.2f"|format(val) }} |
{% endfor %}

## Modules
| Module | Score | Tilt | Confidence |
|---|---|---|---|
{% for m in modules_sorted %}| {{ m.module }} | {{ "%.1f"|format(m.score) }} | {{ "%+.2f"|format(m.tilt) }} | {{ "%.1f"|format(m.confidence) }} |
{% endfor %}

## Portfolio vs. Stance
{% if portfolio and portfolio.freshness and portfolio.freshness.stale %}> ⚠️ **Portfolio CSV is {{ portfolio.freshness.age_days }} days old** — this comparison may be out of date.
{% endif %}
{% if portfolio and portfolio.fx_warnings %}> ⚠️ **Currency conversion skipped** for {{ portfolio.fx_warnings|length }} position(s) — **excluded from every weight below**: {{ portfolio.fx_warnings|join(" · ") }}
{% endif %}
{% if portfolio_rows %}| Module | Your weight | Suggested tilt | Read |
|---|---|---|---|
{% for r in portfolio_rows %}| {{ r.module }} | {{ "%.1f"|format(r.weight_pct) }}% | {{ "%+.2f"|format(r.tilt) }} | {{ r.read }} |
{% endfor %}{% if portfolio.unmapped %}
_Unmapped in `configs/portfolio_mapping.yaml` (not counted toward any module's weight): {{ portfolio.unmapped|map(attribute='instrument')|join(", ") }}_
{% endif %}
_Total portfolio value: €{{ "%.0f"|format(portfolio.total_value_eur) }}_
{% else %}_Drop a portfolio CSV export in `data/inbox/` (`portfolio*.csv`) to compare your actual exposure against this week's stance vector._
{% endif %}
{% if action_matrix and action_matrix.summary %}
{% if action_matrix.summary.macro_decision %}
{% set md = action_matrix.summary.macro_decision %}

{% macro hold_age() %}{% if holdings_age %}> {{ "⚠️ " if holdings_age.level != "ok" }}{{ holdings_age.text }}
{% endif %}{% endmacro %}
{% set recon = portfolio.reconciliation if portfolio else none %}
{% if recon %}
## Holdings reconciliation
{{ hold_age() }}
**{{ recon.status|replace("_", " ") }}** · {{ recon.n_in_export }} positions in the broker exports, {{ recon.n_in_matrix }} in the action matrix, {{ recon.n_mapped_not_in_export }} mapping line{{ "s" if recon.n_mapped_not_in_export != 1 }} with no position · export total €{{ "%.0f"|format(recon.inbox_total_eur) }}, matrix total €{{ "%.0f"|format(recon.snapshot_total_eur) }}{% if recon.inbox_changed_since_snapshot %} · **the export changed since this snapshot**{% endif %}

_{{ recon.note }}_
{% if recon.mapped_not_in_export %}
Mapping lines with no position: {% for m in recon.mapped_not_in_export %}{{ m.name }} (`{{ m.instrument }}`){% if not loop.last %}, {% endif %}{% endfor %}

{% endif %}
{% endif %}
## Macro-to-Portfolio Decision Flow (WF-07 Stage 4)
{{ hold_age() }}_Two different measures per cluster: **Macro tilt** is Machine B's stance from this report's modules; **Price trend** is the sector price trend the dashboard shows. They can disagree._

_Macro Confidence: **{{ "%.1f"|format(md.macro_confidence) }}%** (Gate: **{{ md.gating.confidence_gate }}**) · Rebalancing Stance: **{{ "ADDITIONS PERMITTED" if md.gating.allow_adds else "ADDITIONS GATED (TRIMS / EXITS ONLY)" }}** · Active Research Alerts: **{{ md.gating.active_open_actions_count }}**_

| Sector Cluster | Current (€ / %) | Macro Tilt | Macro tilt (Machine B) | Price trend (sector prices) | Target % | Delta % | Active Research Alerts | Rationale |
|---|---|---|---|---|---|---|---|---|
{% for sa in md.sector_allocations %}| **{{ sa.display_name }}** | €{{ "%.0f"|format(sa.current_value_eur) }} ({{ "%.1f"|format(sa.current_weight_pct) }}%) | {{ "%.2f"|format(sa.macro_tilt_multiplier) }}x | {% if sa.headwind_tailwind == "TAILWIND" %}🟢 **TAILWIND**{% elif sa.headwind_tailwind == "HEADWIND" %}🔴 **HEADWIND**{% else %}⚪ NEUTRAL{% endif %} | {% set tr = cluster_trend_rows.get(sa.sector_id) %}{% if tr %}{{ tr.word }} {{ tr.arrow }}{% else %}—{% endif %} | {{ "%.1f"|format(sa.target_weight_pct) }}% | {{ "%+.1f"|format(sa.delta_weight_pct) }}% | {% if sa.active_register_items %}`{{ sa.active_register_items|join(", ") }}`{% else %}—{% endif %} | {{ sa.rationale }} |
{% endfor %}
{% endif %}

## Action Matrix (Monday Execution & Stop Policies)
{{ hold_age() }}_Capital: €{{ "%.0f"|format(action_matrix.summary.total_value_eur) }} · Regime: {{ action_matrix.summary.regime_label }} (scaler {{ action_matrix.summary.risk_scaler }}) · Risk Budget: {{ "%.1f"|format(action_matrix.summary.risk_budget) }}% · Target Cash/Defensive: {{ "%.1f"|format(action_matrix.summary.target_cash_weight_pct) }}% (€{{ "%.0f"|format(action_matrix.summary.target_cash_value_eur) }}){% if action_matrix.summary.gated_adds_count > 0 %} · Gated Additions: {{ action_matrix.summary.gated_adds_count }}{% endif %}_

| Instrument | Holding / Asset | Sector | Current (€ / %) | Target % | Delta (€) | Action | Stop Policy | Research | Notes |
|---|---|---|---|---|---|---|---|---|---|
{% for it in action_matrix['items'] %}{% set rsi = (research.by_instrument.get(it.instrument) if research and research.status == "loaded" else none) %}| `{{ it.instrument }}` | **{{ it.name }}** | {{ it.sector_name }} | €{{ "%.0f"|format(it.current_value_eur) }} ({{ "%.1f"|format(it.current_weight_pct) }}%) | {{ "%.1f"|format(it.target_weight_pct) }}% | {{ "%+.0f"|format(it.delta_value_eur) }} | **{{ it.action }}**{% if it.action_units != 0 %} ({{ "%+d"|format(it.action_units) }}){% endif %} | {{ it.trailing_stop }} | {% if rsi %}{{ rsi.n_active }} note{{ "s" if rsi.n_active != 1 }}{% if rsi.mean is not none %} · {{ rsi.mean }}{% endif %}{% if rsi.newest_link %} · [{{ rsi.newest_said_on }}]({{ rsi.newest_link }}){% endif %}{% else %}—{% endif %} | {{ it.notes }} |
{% endfor %}
{% if action_matrix.risk_diagnostics and action_matrix.risk_diagnostics.asset_diagnostics %}

### Riskfolio-Lib Risk Diagnostics & Risk Parity
{{ hold_age() }}_Reading note: the Risk Status compares each holding's risk contribution with its own risk-parity share. It is a different test from the Action Matrix, which trims or adds to reach the target from the risk budget. A holding can read BALANCED here and still be trimmed above._

_Engine: Riskfolio-Lib v{{ action_matrix.risk_diagnostics.summary.riskfolio_version }} · Solver: {{ action_matrix.risk_diagnostics.summary.solver_engine }} · Active Positions: {{ action_matrix.risk_diagnostics.summary.active_positions_count }}_

| Holding / Asset | Proxy | Capital Wt | Volatility (Ann.) | Risk Contribution | Risk Skew | RP Wt | HRP Wt | Status |
|---|---|---|---|---|---|---|---|---|
{% for ad in action_matrix.risk_diagnostics['asset_diagnostics'] %}| **{{ ad.name }}** | `{{ ad.proxy }}` | {{ "%.1f"|format(ad.capital_weight_pct) }}% | {{ "%.1f"|format(ad.volatility_annualized_pct) }}% | **{{ "%.1f"|format(ad.risk_contribution_pct) }}%** | {{ "%.2f"|format(ad.risk_skew_ratio) }}x | {{ "%.1f"|format(ad.risk_parity_weight_pct) }}% | {{ "%.1f"|format(ad.hrp_weight_pct) if ad.hrp_weight_pct is defined else "—" }}% | {% if ad.risk_skew_ratio > 1.25 %}⚠️ **HIGH RISK SKEW**{% elif ad.risk_skew_ratio < 0.75 %}🛡️ DIVERSIFIER{% else %}BALANCED{% endif %} |
{% endfor %}
{% endif %}
{% endif %}
{% if staged_orders and staged_orders.summary and staged_orders.summary.total_tickets_count > 0 %}

## Staged Broker Order Tickets (WF-07 Stage 6)
{{ hold_age() }}_Sovereign Manual Execution Gate · Total Executable Tickets: **{{ staged_orders.summary.total_tickets_count }}** · Capital Release (Batch 1): **€{{ "%.0f"|format(staged_orders.summary.batch_1_estimated_release_eur) }}** · Capital Deployment (Batch 2): **€{{ "%.0f"|format(staged_orders.summary.batch_2_estimated_deploy_eur) }}** · Net Cash Impact: **€{{ "%+.0f"|format(staged_orders.summary.net_estimated_cash_change_eur) }}**_

> ⚠️ **Sovereign Execution Notice**: Orders are staged strictly for manual review and sovereign entry into broker portals. Zero automated trade execution.

{% if staged_orders.batch_1_tickets %}
### Batch 1: Capital Release & Risk Reduction (Execute First)
_Defensive TRIM / SELL actions to liberate cash and reduce portfolio volatility before rebalancing._

| Priority | Broker | Action | Instrument | Holding / Asset | Shares | Ref Price | Limit Price (Buffer -{{ "%.1f"|format(staged_orders.summary.price_buffer_pct) }}%) | Est. Value (€) | Order Type | TIF | Stop Policy |
|---|---|---|---|---|---|---|---|---|---|---|---|
{% for t in staged_orders.batch_1_tickets %}| **#{{ t.priority }}** | `{{ t.broker }}` | **{{ t.action }}** | `{{ t.instrument }}` | **{{ t.name }}** | {{ t.shares }} | €{{ "%.2f"|format(t.reference_price_eur) }} | €{{ "%.4f"|format(t.limit_price_eur) }} | €{{ "%.2f"|format(t.estimated_consideration_eur) }} | {{ t.order_type }} | {{ t.time_in_force }} | {{ t.trailing_stop_policy }} |
{% endfor %}
{% endif %}

{% if staged_orders.batch_2_tickets %}
### Batch 2: Capital Deployment & Rebalancing (Execute Second)
_Permitted additions to reach target portfolio weights funded by Batch 1 capital release._

| Priority | Broker | Action | Instrument | Holding / Asset | Shares | Ref Price | Limit Price (Cap +{{ "%.1f"|format(staged_orders.summary.price_buffer_pct) }}%) | Est. Value (€) | Order Type | TIF | Stop Policy |
|---|---|---|---|---|---|---|---|---|---|---|---|
{% for t in staged_orders.batch_2_tickets %}| **#{{ t.priority }}** | `{{ t.broker }}` | **{{ t.action }}** | `{{ t.instrument }}` | **{{ t.name }}** | {{ t.shares }} | €{{ "%.2f"|format(t.reference_price_eur) }} | €{{ "%.4f"|format(t.limit_price_eur) }} | €{{ "%.2f"|format(t.estimated_consideration_eur) }} | {{ t.order_type }} | {{ t.time_in_force }} | {{ t.trailing_stop_policy }} |
{% endfor %}
{% endif %}

{% if staged_orders.gated_holdings %}
### Gated Additions (No Orders Placed)
_Additions restricted by macro policy to preserve capital in caution regimes._

| Broker | Instrument | Holding / Asset | Sector | Current (€ / %) | Target Delta (€ / %) | Gating Rationale |
|---|---|---|---|---|---|---|
{% for g in staged_orders.gated_holdings %}| `{{ g.broker }}` | `{{ g.instrument }}` | **{{ g.name }}** | {{ g.sector_name }} | €{{ "%.0f"|format(g.current_value_eur) }} | €{{ "%+.0f"|format(g.delta_value_eur) }} ({{ "%+.1f"|format(g.delta_weight_pct) }}%) | {{ g.notes }} |
{% endfor %}
{% endif %}
{% endif %}

{% macro rs_note(n) -%}
{{ n.arrow }} {{ n.score if n.score is not none else "n/a" }} · {{ n.claim_by or "" }} · said {{ n.said_on or "—" }} · expires {{ n.expires or "—" }}{% if n.levels_text %} · levels: {{ n.levels_text }}{% endif %} · “{{ n.quote }}”{% if n.link %} ([{{ n.page or "source" }}]({{ n.link }})){% endif %}
{%- endmacro %}
## Research notes
_Display only: nothing here moves a weight or an order._
{% if not research %}

**No research loaded:** this snapshot carries no research block. Re-render with `python -m ipos.export.research_block --as-of {{ as_of }}`.
{% elif research.status != "loaded" %}

**No research loaded:** {{ research.reason }}
{% else %}
{{ research.counts.active }} active notes from {{ research.counts.n_documents }} source documents · held {{ research.counts.held_active }} · candidates {{ research.counts.candidate_active }} · Machine A modules {{ research.counts.module_active }} · other targets {{ research.counts.other_active }} (see the dashboard). Hidden: {{ research.counts.expired }} expired, {{ research.counts.undated }} without a date.
{% if research.stale_note %}

> ⚠️ {{ research.stale_note }}
{% endif %}

### Held instruments
{% if research.held %}{% for h in research.held %}- **{{ h.name }}**{% if h.ticker %} `{{ h.ticker }}`{% endif %} · {{ h.n_active }} active note{{ "s" if h.n_active != 1 }} · consensus {{ h.consensus.mean if h.consensus.mean is not none else "n/a" }} ({{ h.consensus.label }}){% if h.n_expired %} · {{ h.n_expired }} expired hidden{% endif +%}
{% for n in h.notes %}  - {{ rs_note(n) }}
{% endfor %}{% if h.n_more %}  - +{{ h.n_more }} more active note{{ "s" if h.n_more != 1 }} in `research_markers.json`
{% endif %}{% endfor %}{% else %}_No active research note on a held instrument._
{% endif %}

{% if research.mapped %}
### In mapping, not in latest export
_Holdings as of {{ research.holdings_as_of }}; a mapping line with no position in the export is not counted as held._
{% for h in research.mapped %}- **{{ h.name }}**{% if h.ticker %} `{{ h.ticker }}`{% endif %} · {{ h.n_active }} active note{{ "s" if h.n_active != 1 }} · consensus {{ h.consensus.mean if h.consensus.mean is not none else "n/a" }} ({{ h.consensus.label }}){% if h.n_expired %} · {{ h.n_expired }} expired hidden{% endif +%}
{% for n in h.notes %}  - {{ rs_note(n) }}
{% endfor %}{% if h.n_more %}  - +{{ h.n_more }} more active note{{ "s" if h.n_more != 1 }} in `research_markers.json`
{% endif %}{% endfor %}
{% endif %}

### Research candidates
_Not held; nothing changes in Machine B until you add a name._

{% if research.candidates %}{% for d in research.candidates %}
**{{ d.source_title }}** · said {{ d.said_on }}{% if d.n_expired %} · {{ d.n_expired }} expired hidden{% endif +%}

{% for c in d.names %}- **{{ c.name }}** · {{ c.n_active }} note{{ "s" if c.n_active != 1 }} · consensus {{ c.consensus.mean if c.consensus.mean is not none else "n/a" }} ({{ c.consensus.label }})
{% for n in c.notes %}  - {{ rs_note(n) }}
{% endfor %}{% if c.n_more %}  - +{{ c.n_more }} more active note{{ "s" if c.n_more != 1 }} in `research_markers.json`
{% endif %}{% endfor %}{% endfor %}{% else %}_No active research note on a name you do not hold._
{% endif %}

### Machine A modules
{% if research.modules %}| Module | Active notes | Sources | Consensus | Strongest note | Expired hidden |
|---|---|---|---|---|---|
{% for m in research.modules %}| {{ m.module }} | {{ m.n_active }} | {{ m.consensus.n_sources }} | {{ m.consensus.mean if m.consensus.mean is not none else "n/a" }} ({{ m.consensus.label }}) | {% if m.strongest %}{{ m.strongest.arrow }} {{ m.strongest.score }} “{{ m.strongest.quote_short }}”{% if m.strongest.link %} ([{{ m.strongest.page or "source" }}]({{ m.strongest.link }})){% endif %}{% else %}—{% endif %} | {{ m.n_expired }} |
{% endfor %}{% else %}_No active research note on a Machine A module._
{% endif %}
{% endif %}

{% if action_watch_register and (action_watch_register.active_watches or action_watch_register.active_actions) %}

## Active Research Theses & Watch Register
_Tracked qualitative macro hypotheses & falsifiable triggers (WF-07 Stage 3)_

> **Decision boundary:** WATCH items are monitoring-only. They do not change target weights or create staged orders; only an operator-approved open ACTION can affect portfolio policy.

| Item ID | Class | Topic / Instrument | Action / Invalidation Trigger | Status | Rationale | Evidence |
|---|---|---|---|---|---|---|
{% for w in action_watch_register.active_watches %}| `{{ w.item_id }}` | **{{ w.item_class }}** | `{{ w.instrument_or_topic }}` | {{ w.action_or_condition }} | `{{ w.status }}` | {{ w.reason_short }} | {{ w.evidence_refs|join(", ") }} |
{% endfor %}{% for a in action_watch_register.active_actions %}| `{{ a.item_id }}` | **{{ a.item_class }}** | `{{ a.instrument_or_topic }}` | {{ a.action_or_condition }} | `{{ a.status }}` | {{ a.reason_short }} | {{ a.evidence_refs|join(", ") }} |
{% endfor %}
{% endif %}

## Top movers (Δscore vs prior week)
{% if top_movers %}| Indicator | Δscore 1w |
|---|---|
{% for mv in top_movers %}| {{ mv.id }} | {{ "%+.1f"|format(mv.delta_score_1w) }} |
{% endfor %}{% else %}_No prior week available for comparison._
{% endif %}

## Contradictions
{% if contradictions %}{% for c in contradictions %}- **[{{ c.severity }}]** {{ c.summary }}{% if c.weeks_observed and c.weeks_observed > 1 %} _(fired {{ c.weeks_fired }} of the last {{ c.weeks_observed }} weeks)_{% endif %}{{ bullets(c) }}
{% endfor %}{% else %}_None flagged this week._
{% endif %}

## Events this / next week
{% if events %}| Date | When | Event | Category |
|---|---|---|---|
{% for e in events %}| {{ e.date }}{% if e.approximate %}~{% endif %} | {{ e.when.replace("_", " ") }} | {{ e.name }} | {{ e.category }} |
{% endfor %}{% else %}_No scheduled macro events in the window._
{% endif %}

## Indicators
Δ value = change in the indicator's own units (not comparable between indicators).
Δscore 1w/1m/1q/1y = change in the 0-100 score, which _is_ comparable.
Level %ile = where the raw level sits in its own trailing ~3-year distribution.
It is **not** direction-adjusted: for an inverted indicator (e.g. VIXCLS, HY_OAS)
a high percentile means a _low_ score. `hist` = weeks of history behind it.

| ID | Module | Value | Δ value 1w | 4w | 12w | Level %ile | z | hist | Trend | Score | Δscore 1w | 1m | 1q | 1y | Conf | Stale |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
{% for i in indicators %}| {{ i.id }} | {{ i.module }} | {{ i.value }} | {{ i.delta_1w if i.delta_1w is not none else "—" }} | {{ i.delta_4w if i.delta_4w is not none else "—" }} | {{ i.delta_12w if i.delta_12w is not none else "—" }} | {{ "%.0f"|format(i.pctile_156w) if i.pctile_156w is not none else "—" }} | {{ "%+.2f"|format(i.z_104w) if i.z_104w is not none else "—" }} | {{ i.history_weeks or "—" }} | {{ i.trend }} | {{ "%.1f"|format(i.score) }} | {{ sd(i, "1w") }} | {{ sd(i, "4w") }} | {{ sd(i, "12w") }} | {{ sd(i, "52w") }} | {{ "%.0f"|format(i.confidence) }} | {{ "yes" if i.stale else "" }} |
{% endfor %}

## Data quality
- Indicators: {{ data_quality.n_indicators }}
- Stale: {{ data_quality.n_stale }}{% if data_quality.stale_series %} ({{ data_quality.stale_series|join(", ") }}){% endif %}
- Missing: {{ data_quality.n_missing }}{% if data_quality.missing_series %} ({{ data_quality.missing_series|join(", ") }}){% endif %}
{% if playbook_selection %}- Playbook modules surfaced for narration: {{ playbook_selection|join(", ") }}
{% endif %}"""


def _score_delta(indicator: dict, horizon: str) -> str:
    """Format one score-horizon delta for the markdown table."""
    v = (indicator.get("score_deltas") or {}).get(horizon)
    return f"{v:+.1f}" if v is not None else "—"


def _detail_bullets(contradiction: dict) -> str:
    """Indented markdown bullets naming what triggered a contradiction —
    built in Python because Jinja's ``trim_blocks`` eats the newline after a
    block tag, which would collapse nested loop output onto one line.
    Underscore keys are machine-readable refs, not display."""
    items = [
        (k, v) for k, v in (contradiction.get("details") or {}).items()
        if not k.startswith("_")
    ]
    return "".join(f"\n  - {k} = {v}" for k, v in items)


def render_report(snapshot: dict) -> str:
    env = Environment(trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)
    tmpl = env.from_string(_TEMPLATE)
    return tmpl.render(
        sd=_score_delta,
        bullets=_detail_bullets,
        nl="\n",
        as_of=snapshot["as_of"],
        scoring_version=snapshot["scoring_version"],
        schema_version=snapshot["schema_version"],
        overall=snapshot["overall"],
        regime=snapshot.get("regime", {}),
        flags=snapshot["flags"],
        stance_sorted=sorted(snapshot["overall"]["stance_vector"].items()),
        modules_sorted=sorted(snapshot["modules"], key=lambda m: m["module"]),
        portfolio_rows=portfolio_vs_stance(snapshot),
        portfolio=snapshot.get("portfolio"),
        action_matrix=snapshot.get("action_matrix"),
        staged_orders=snapshot.get("staged_orders"),
        action_watch_register=snapshot.get("action_watch_register"),
        research=snapshot.get("research"),
        holdings_age=holdings_age(snapshot),
        cluster_trend_rows=cluster_rows(snapshot),
        regime_run=snapshot.get("regime_run"),
        top_movers=snapshot["top_movers"],
        contradictions=snapshot["contradictions"],
        events=snapshot.get("events", []),
        indicators=snapshot["indicators"],
        data_quality=snapshot["data_quality"],
        breadth=snapshot.get("breadth"),
        budget_attribution=snapshot.get("budget_attribution"),
        playbook_selection=snapshot.get("playbook_selection"),
    )


def write_report(snapshot: dict, as_of: dt.date, base_dir: Path | None = None) -> str:
    out_dir = (base_dir or EXPORTS_DIR) / as_of.isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.md"
    path.write_text(render_report(snapshot), encoding="utf-8")
    return str(path)
