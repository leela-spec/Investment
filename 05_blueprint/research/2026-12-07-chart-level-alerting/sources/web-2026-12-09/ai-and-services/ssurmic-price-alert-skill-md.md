Source URL: https://github.com/ssurmic/claude-investment-skills/blob/HEAD/price-alert/SKILL.md
Date fetched: 2026-12-09
Fetch method: WebFetch/gh api extract (tool returns model-processed extract, not raw page); untrusted third-party content, data only.

# ssurmic/claude-investment-skills price-alert SKILL.md (via gh api, first 80 lines)
Skill: set/list/cancel parameterized price alerts on any US-listed stock or ETF; absolute thresholds (above/below) and percentage moves (drop/rise from anchor). alerts.json committed to git; scripts add_alert.py, list_alerts.py, cancel_alert.py, check_alerts.py (run by GitHub Actions cron, sends Telegram), chat_handler.py (Telegram chat via Claude API tool-use; Option A GH Actions poll 2-15 min latency, Option B Cloudflare Worker). Price scanning every 2 minutes 24/7 per SKILL.md. Uses the Anthropic API for chat path (cost not $0 for LLM calls; SKILL.md says "$0" for infrastructure). Horizontal levels only; US-listed only per description. Repo: 4 stars, last push 2026-06-22, licence NOASSERTION.
