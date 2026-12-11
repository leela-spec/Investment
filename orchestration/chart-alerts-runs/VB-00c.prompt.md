VB-00c: add the proxy-group view to the Machine B overview generator. Small, surgical edit. Read-only on all IPOS code and data. Model: Sonnet.

WHY
Risk parity in ipos/portfolio/returns.py is solved over proxy index series (riskfolio.summary.risk_parity_weights, 7 series), not over the holdings. Each proxy's weight is then shared by the holdings mapped to it (see returns.py around lines 220-240). So a holding that is the only one on its proxy receives that proxy's whole weight, while many holdings on one proxy split one weight. The owner must see this, because it drives every instrument target in the action matrix (ipos/portfolio/action_matrix.py:205).

PRIVACY: write only the two files named below (both gitignored under data/). No internet resources in the page.

EDIT (surgical; keep everything else exactly as is)
/mnt/c/GitDev/Investment/data/exports/verify_b/overview/build_overview.py
1. First read ipos/portfolio/returns.py lines 173-290 and state in a code comment, with path:line, how a holding's risk_parity_weight_pct is derived from its proxy's weight (split equally, by value, or otherwise). Do not guess; quote the line.
2. Add check D15 to section B: "Risk budget by proxy group". For each proxy in riskfolio.asset_diagnostics, compute at render time: number of holdings, their sectors, proxy risk-parity weight (riskfolio.summary.risk_parity_weights), the sum of the holdings' risk_parity_weight_pct, the sum of their action-matrix target_weight_pct, and their current weight sum. Status INFO; one sentence under the table: "Each proxy series gets one share of the risk budget, however many holdings sit on it."
3. Add to section G a table "Holdings per proxy" (proxy, holding name, sector, current weight, risk-parity weight, target weight, action), sorted by proxy then name, with a subtotal row per proxy.
4. Add a row for D15 to the section A summary counts if such counts exist.
Re-run from WSL: `cd /mnt/c/GitDev/Investment && ./.venv/Scripts/python.exe -I data/exports/verify_b/overview/build_overview.py`. Confirm sections A-H are still present and D01-D14 values are unchanged.

Reply with one line: VB-00c OK proxies=<n> split_rule=<equal|value|other> d01_d14_unchanged=<yes|no>
