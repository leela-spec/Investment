RUN-02: Map Machine A, Machine B and the dashboard/report as RECEIVERS of research. READ-ONLY discovery.

## Binding rules
- READ-ONLY on the whole repo C:\GitDev\Investment (WSL /mnt/c/GitDev/Investment). Write ONLY the report file named under REPORT. No git commands that change state.
- Read-only, never modify: data/, Sources/. docs/machine-a/* is being edited by another session: READ it only, never write.
- Never read .env files, credentials or key files. Never run the email fetch, a scheduler, Docker or any daemon. Do not run the weekly pipeline (python -m ipos ...) — read code and existing outputs only.
- Python: /mnt/c/GitDev/Investment/.venv/Scripts/python.exe -I (Windows via WSL interop) for read-only inspection of JSON/DuckDB (open DuckDB read_only=True). Never change any venv.
- Every factual claim carries path:line. Mark inference as "Inference". Owner rule: IPOS never trades; order tickets are information only. Axiom: code computes numbers, the LLM only narrates.

## READ (start here)
- /mnt/c/GitDev/Investment/AGENTS.md (module list), /mnt/c/GitDev/Investment/ipos/run.py (stage order, ~lines 120-370)
- Machine A: configs/registry.yaml (22 indicators), ipos/aggregate/, ipos/regime/ (or wherever agg_regime/agg_module are computed), docs/machine-a/spec.md and docs/machine-a/overview.html (read only), any Machine A dashboard file (search: dashboard).
- Machine B: ipos/portfolio/decision.py, ipos/portfolio/action_matrix.py, ipos/portfolio/order_staging.py, ipos/advisor/rule_engine.py (head + how rules are evaluated).
- Outputs: ipos/export/snapshot.py, ipos/export/report.py, ipos/report/html.py, newest data/exports/snapshots/<date>/ (report.md, snapshot.json).
- Known facts (do not redo): /mnt/c/GitDev/Investment/docs/machine-c/evidence/V0_value_trace.md bottom line — research today changes 0 of 633 order fields; only labels.

## DO
1. Draw the pipeline as a stage list in run order (run.py), each with inputs, outputs (tables/files/keys), and path:line. Done when: every stage from data pull to report is listed.
2. For Machine A: list every quantity it computes (indicators, module scores, regime label, confidence, risk budget, stance vector) and every place where an EXTERNAL view could legitimately enter without breaking "code computes numbers": e.g. indicator watch thresholds, scenario overlays, forward-looking expectation inputs (market-implied vs analyst-expected), regime priors, confidence adjustment, annotations. Rate each slot: exists today / exists but unused / would need building. Done when: a slot table with path:line.
3. For Machine B: same for sector tilts, gates (allow_adds), instrument targets, action rows, staged tickets, rationale text. Name exactly why sector targets do not reach instrument targets (action_matrix.py lines). Done when: a slot table.
4. Dashboard/report: list every owner-facing panel/section (weekly report md/html and the Machine A dashboard/overview), what it shows, and which ones could display a research "highlight" (e.g. "analysts expect a rate hike; market prices X; IPOS regime says Y"). Done when: a panel table with path:line and a real excerpt from the newest report.
5. Walk ONE hypothetical highlight through all slots: "A research source says a central-bank rate hike is likely within 3 months." For each slot, say what it would touch, what number code would compute, and what the owner would see. Mark everything that does not exist yet as "would need building". Done when: a per-slot walk-through table.

## REPORT
Write /mnt/c/GitDev/Investment/orchestration/machine-c-runs/runs-out/RUN-02_machine_map.md. Bottom line first (5 lines, plain words), then sections 1-5, then a commands log.

## REPLY
One line: `RUN-02 OK <stages> stages, <slots> slots (<existing> existing)` or `RUN-02 PARTIAL <reason>`.
