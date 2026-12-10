# Machine A analysis scripts

Read-only scripts behind the numbers in [findings.md](../findings.md), [playbook-value.html](../playbook-value.html) and [decision-d3-bands.html](../decision-d3-bands.html). Each opens the warehouse with `read_only=True` and writes nothing into the repository, except `build_series_trace.py` and `build_research_pack_data.py`, which regenerate files under `docs/machine-a/`.

Run from the repository root with `.venv\Scripts\python.exe -I <script>`. The scripts were written as scratch files and have absolute paths to `C:\GitDev\Investment`.

| Script | What it shows |
|---|---|
| `probe_warehouse.py` | the frozen series, vintages and archive file for the 9 placeholder inputs |
| `sensitivity_real_fred.py` | the budget with real FRED data against the reported budget (needs network) |
| `backtest_regime_scaler.py` | regime accuracy and the scaler against a constant half position |
| `shadow_advisor.py` | the unwired advisor run on the latest stored week: fired, false and not-evaluated rules, coverage |
| `build_series_trace.py` | rewrites `series-trace.csv` |
| `build_research_pack_data.py` | rewrites the data files of `research-pack/` |
| `d3_band_statistics.py`, `d3_histograms.py` | the band statistics shown on the D3 page |

## Failure guards

- Do not run these against a different warehouse without changing the paths.
- Do not write to `data/warehouse.duckdb`. Keep `read_only=True`.
