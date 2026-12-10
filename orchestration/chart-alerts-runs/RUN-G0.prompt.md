RUN-G0: smoke test for the Goose route. Change no file except the report below.

1. Read C:\GitDev\Investment\HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md section 0 (path in WSL: /mnt/c/GitDev/Investment/HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md).
2. Write /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-G0.md with exactly these lines:
   - `handover_rule_HC-01:` the first 12 words of rule HC-01.
   - `agents_md_loaded:` yes if your context contains the phrase "No Automated Trading", else no.
   - `global_rules_loaded:` yes if your context contains the phrase "apex_contract", else no.
   - `docker_ok:` the first line of `docker --version`.
   - `qmd_in_wsl:` the first line of `command -v qmd || echo missing`.
3. Reply with one line: RUN-G0 OK.
