VB-00a: build the machine map of IPOS Machine B (portfolio to BUY/TRIM/HOLD). Read-only documentation run: change no code, run no pipeline, start nothing. Model: Sonnet.

WHY
The owner must be able to check every input, every calculation and every output of Machine B for real value and drift, before any verification run. This run writes only a machine-readable map. A later run renders it to HTML. Earlier documents about this machine were written by LLM chats and may be wrong: trust only the code you read now.

PRIVACY (binding; the repository is public)
- Write only into /mnt/c/GitDev/Investment/data/exports/verify_b/overview/ (gitignored). Create that folder.
- The map holds no instrument names, ISINs, share counts, euro amounts, account or depot numbers. Code quotes and config parameter values (thresholds, buffers, scalers) are fine.
- Machine B stages tickets for the owner to place by hand. You only describe that existing code; add no order fields anywhere.

READ (only these; do not explore beyond them except to resolve a function they call)
- /mnt/c/GitDev/Investment/ipos/run.py lines 1-60 and 150-320 (stages portfolio, macro_decision, action_matrix, order_staging).
- /mnt/c/GitDev/Investment/ipos/etl/portfolio_csv.py (how the Smartbroker PDF and the Zero CSV in data/inbox/ are found and parsed).
- /mnt/c/GitDev/Investment/ipos/aggregate/portfolio.py (aggregation, mapping, FX, weights persisted to DuckDB).
- /mnt/c/GitDev/Investment/configs/portfolio_mapping.yaml (structure and parameters only).
- /mnt/c/GitDev/Investment/ipos/portfolio/decision.py (sector view, tilts, gating, risk budget use).
- /mnt/c/GitDev/Investment/ipos/portfolio/returns.py (proxy returns from DuckDB, Riskfolio-Lib risk parity).
- /mnt/c/GitDev/Investment/ipos/portfolio/action_matrix.py (targets, deltas, BUY/TRIM/HOLD bands, share counts).
- /mnt/c/GitDev/Investment/ipos/portfolio/order_staging.py (tickets, batches, limit-price buffer).
- Where the outputs are written: grep ipos/export/snapshot.py, ipos/export/report.py and ipos/report/html.py for the keys portfolio, macro_portfolio_decision, action_matrix, riskfolio, staged_orders and the report sections "Portfolio vs. Stance", "Macro-to-Portfolio Decision Flow", "Action Matrix", "Riskfolio-Lib Risk Diagnostics". Read only the matching functions.
- Upstream inputs from Machine A (risk budget, regime, stance vector, confidence): record where Machine B reads them, do not trace how Machine A computes them.

WRITE /mnt/c/GitDev/Investment/data/exports/verify_b/overview/machine_b_map.json
UTF-8 JSON, exactly this shape:
{
  "machine": "B",
  "map_written_at": "<ISO timestamp>",
  "code_commit": "<output of: git -C /mnt/c/GitDev/Investment rev-parse --short HEAD>",
  "inputs": [ {
      "id": "IN-01", "name": "...", "kind": "file|config|duckdb_table|upstream_value",
      "locator": "repo-relative path, or table name, or snapshot key",
      "how_found": "plain words, e.g. newest *.pdf in data/inbox",
      "read_at": "repo/relative/path.py:LINE",
      "fields_used": ["..."],
      "what_it_means": "one plain sentence for a non-developer"
  } ],
  "stages": [ {
      "id": "ST-01", "order": 1, "name": "...",
      "purpose": "one or two plain sentences",
      "entry": "path.py:LINE of the function def",
      "called_from": "ipos/run.py:LINE",
      "inputs": ["IN-xx or ST-xx ids"],
      "outputs": ["OUT-xx ids"],
      "parameters": [ {"name": "...", "value": "...", "source": "path:LINE", "code_quote": "..."} ],
      "calculations": [ {
          "id": "CA-01", "name": "...",
          "plain_words": "how it is computed, for a non-developer",
          "formula": "e.g. target_pct = risk_parity_weight_pct / 100 * risk_budget",
          "code_ref": "path.py:LINE",
          "code_quote": "the exact text of that one line, stripped of leading/trailing spaces"
      } ],
      "fallbacks": [ {
          "condition": "what goes wrong or is missing",
          "behaviour": "what the code then does",
          "code_ref": "path.py:LINE", "code_quote": "exact line",
          "visible_in_output": "yes|no|unknown", "where_visible": "snapshot key or report section, or none"
      } ]
  } ],
  "outputs": [ {
      "id": "OUT-01", "kind": "snapshot_key|report_section",
      "locator": "e.g. action_matrix.items or report section title",
      "produced_by": "ST-xx", "written_at": "path.py:LINE",
      "fields": ["main fields"],
      "what_it_means": "one plain sentence"
  } ],
  "cross_engine_notes": [ "plain facts on where two stages compute overlapping things (for example sector targets in decision.py vs instrument targets in action_matrix.py) and whether one feeds the other, each with path:LINE" ],
  "open_questions": [ "anything you could not determine from the code; never guess" ]
}

RULES
- Every code_quote must equal the text at code_ref exactly (one line). Check each with `sed -n 'LINEp' FILE` before writing it. A quote you cannot match is dropped and named in open_questions.
- List every try/except, default value, `or 0`, `.get(..., default)` and skip branch that can change a number or drop a holding in Machine B as a fallback. Silent ones matter most.
- Record hard-coded constants (thresholds, buffers, caps, scalers) as parameters with their source line.
- Validate the file with: python3 -c "import json;json.load(open('/mnt/c/GitDev/Investment/data/exports/verify_b/overview/machine_b_map.json'))"
- Write nothing else. No edits to any other file.

Reply with one line: VB-00a OK inputs=<n> stages=<n> calculations=<n> fallbacks=<n> outputs=<n> open_questions=<n>
