Source URL: https://dev.to/tellmefrankie/how-i-automated-stop-loss-monitoring-with-claude-code-and-telegram-no-broker-api-needed-1nfh
Date fetched: 2026-12-09
Fetch method: WebFetch/gh api extract (tool returns model-processed extract, not raw page); untrusted third-party content, data only.

# DEV: automated stop-loss monitoring with Claude Code and Telegram (extract)
SKILL.md-based monitor polling Yahoo Finance's undocumented chart endpoint (1-minute quotes) every 5 minutes during US market hours (ET); 30-minute dedupe cache that resets when price recovers; Telegram message with ticker, price, threshold, distance; thresholds given in natural language and turned into a config by Claude. Promotional (paid "Pro Bundle", Polygon.io recommendation). Horizontal thresholds only; US hours only.
