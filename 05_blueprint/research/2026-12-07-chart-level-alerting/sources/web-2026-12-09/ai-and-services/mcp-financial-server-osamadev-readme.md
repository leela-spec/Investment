Source URL: https://github.com/osamadev/financial_mcp_server
Date fetched: 2026-12-09
Fetch method: WebFetch/gh api extract (tool returns model-processed extract, not raw page); untrusted third-party content, data only.

# osamadev/financial_mcp_server README (extract)
MCP server for Claude Desktop etc. Tools: get_stock_quote, get_price_history, get_company_overview, get_portfolio, add_stock/remove_stock, set_stock_alert(ticker, above, below), get_portfolio_alerts(ticker), get_stock_news, financial_context. Alerts: per-ticker above/below thresholds in config/alerts_config.json. Telegram optional (TELEGRAM_BOT_TOKEN, TELEGRAM_USER_ID; ENABLE_TELEGRAM_ALERTS=false by default). Quotes via yfinance; news via SerpAPI; LLM via Ollama or OpenAI. .DE coverage, license and scheduler not stated. 1 star, 21 commits, last push 2026-06-06 (gh api).
