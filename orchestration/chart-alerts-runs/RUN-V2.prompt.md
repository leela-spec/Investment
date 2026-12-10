RUN-V2: verify claims C19 to C35 of the chart-alert spec bundle against primary sources. You are an independent verifier: verify, do not design.

READ FIRST
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/DEEP_RESEARCH_VERIFICATION_PROMPT.md: everything below its "---" line is your binding procedure. Follow its <sources>, <procedure>, <verdicts>, <output> and <rules> sections exactly.
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/E0_claims_for_verification.md: the claim table. Your scope is claims C19 to C35 only.
- The specs each claim cites, in /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/. Read a claim's spec reference only after you have written your own verification question.

HOW TO GET PRIMARY SOURCES
- Fetch official pages and repository files with the web tools you have (web scrape or curl). Prefer raw.githubusercontent.com at a pinned tag or commit for code, and official docs sites.
- You may run read-only probes in a scratch folder: mkdir -p /tmp/ipos-verify-V2 && cd /tmp/ipos-verify-V2; for Python packages use `uv run --python 3.12 --with <package>==<version> python -c "..."`. Docker probes are limited to read-only commands (docker version, docker info, docker inspect, docker network inspect). Change no container, volume, network or database.
- Record every probe command with its output (first 5 lines).

OUTPUT
Write /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/E1_verification_V2.md
- Use exactly the <output> structure of the procedure, for claims C19 to C35.
- Add a first line: `scope: C19-C35; model: claude-sonnet-5-5 via Goose; date: 2026-12-09`.
- Write no other file. Change no spec.

Reply with one line: RUN-V2 OK <verified>/<contradicted>/<unverifiable>.
