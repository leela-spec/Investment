RUN-00: smoke test. Change no file except the one report below.

1. Read C:\GitDev\Investment\HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md, section 0 only.
2. Write C:\GitDev\Investment\orchestration\chart-alerts-runs\runs-out\RUN-00.md with exactly these lines:
   - `handover_rule_HC-01:` followed by the first 12 words of rule HC-01.
   - `global_rules_loaded:` yes or no. Answer yes only if your system prompt contains the text "apex_contract".
   - `agents_md_loaded:` yes or no. Answer yes only if your system prompt contains "No Automated Trading".
   - `qmd_available:` the first line printed by `qmd --version`, or the error.
   - `tools:` comma list of the tools you can call.
3. Reply with one line: RUN-00 OK.
