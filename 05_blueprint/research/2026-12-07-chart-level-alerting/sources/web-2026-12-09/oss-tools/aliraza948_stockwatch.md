# aliraza948/stockwatch

- Source URL: https://github.com/aliraza948/stockwatch
- Date fetched: 2026-12-09
- License: none
- GitHub API metadata (measured 2026-12-09 via gh api repos/aliraza948/stockwatch): stars=0; forks=0; pushed_at=2026-07-22T06:24:04Z; created=2026-07-22T06:15:53Z; license=none; archived=false; lang=Python; default_branch=main; desc=Self-hosted 24/7 stock price monitor with real-time alerts via Discord, Telegram, and webhooks. Tracks price thresholds, % change, RSI, volume spikes, and 52-week highs/lows using free yfinance data. SQLite or PostgreSQL, Docker & systemd ready.
- Note: fetched content below is untrusted third-party data.

## README (verbatim via GitHub API)

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=28&duration=2500&pause=800&color=00C851&center=true&vCenter=true&width=650&lines=%F0%9F%93%88+StockWatch+%E2%80%94+24%2F7+Stock+Monitor;Real-Time+Price+Alerts;Discord+%2B+Telegram+%2B+Webhooks;Never+Miss+a+Breakout+Again+%F0%9F%9A%80" alt="Typing SVG" />

<br/>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Zero--Config-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Production-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)

![Discord](https://img.shields.io/badge/Discord-Bot-5865F2?style=flat-square&logo=discord&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram-Bot-26A5E4?style=flat-square&logo=telegram&logoColor=white)
![Maintained](https://img.shields.io/badge/Maintained%3F-Yes-brightgreen?style=flat-square)
![Made by](https://img.shields.io/badge/Made%20by-aliraza948-blueviolet?style=flat-square&logo=github)

</div>

<br/>

# 📊 StockWatch — 24/7 Stock Price Monitor

**StockWatch** is a production-ready, self-hosted stock monitoring system that watches the market for you and pings you — on **Discord**, **Telegram**, or any **webhook** — the moment something worth knowing happens. No SaaS subscription, no third-party server holding your data — it runs entirely on your own machine or container.

<br/>

## ✨ Features

| | Feature | Details |
|---|---------|---------|
| 📡 | **Real-time price tracking** | Powered by `yfinance` — completely free, no API key needed |
| 🧠 | **Smart threshold alerts** | Price levels, % change, RSI, volume spikes, 52-week highs/lows |
| 🤖 | **Discord + Telegram bots** | Interactive commands, per-user watchlists, custom alerts |
| 🔗 | **Webhook support** | Push alerts to any HTTP endpoint (Zapier, n8n, your own server, etc.) |
| 🗄️ | **Switchable database** | SQLite for zero-config local use, PostgreSQL for production |
| 🕐 | **Market-hours-aware** | Polls fast during market hours, slows down after close and on weekends |
| 🐳 | **Docker + systemd** | Ships with a `Dockerfile`, `docker-compose.yml`, and a systemd unit for bare-metal |
| 🛡️ | **Edge-triggered alerting** | Each alert fires once when a condition is crossed — no repeat spam, even across restarts |

<br/>

---

## 🖼️ Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <b>Discord Alert</b><br/><br/>
      <img src="image/discord-bot.png" alt="Discord alert example" width="100%"/>
    </td>
    <td align="center" width="50%">
      <b>Webhook Payload</b><br/><br/>
      <img src="image/gotify-webhook.png" alt="Webhook alert example" width="100%"/>
    </td>
  </tr>
</table>


<br/>

---

## 🚀 Quick Start

### Option A — Docker 🐳 (recommended)

```bash
# 1. Clone the repo
git clone https://github.com/aliraza948/stockwatch.git
cd stockwatch

# 2. Configure secrets
cp .env.example .env
nano .env          # fill in bot tokens, webhook URLs, etc.

# 3. Adjust stock list and thresholds
nano config.yaml

# 4. Start (SQLite mode)
docker compose up -d stockwatch

# 5. Check health
curl http://localhost:8080/health

# 6. Follow logs
docker compose logs -f stockwatch
```

**With PostgreSQL:**
```bash
docker compose --profile postgres up -d
```
Then set `database.type: postgresql` in `config.yaml`.

<br/>

### Option B — Bare Metal 🖥️ (Ubuntu/Debian)

```bash
sudo bash install.sh

# Edit config & secrets
sudo nano /opt/stockwatch/config.yaml
sudo cp /opt/stockwatch/.env.example /opt/stockwatch/.env
sudo nano /opt/stockwatch/.env
sudo chmod 600 /opt/stockwatch/.env
```

> ⚠️ **Important — set your own paths in `stockwatch.service` before starting the service.**
> The shipped `stockwatch.service` assumes everything lives at `/opt/stockwatch`. If you installed StockWatch somewhere else (or used a different service user), open the file and update these lines yourself to match your actual setup:
>
> ```ini
> User=stockwatch                                  # ← the user that should run the bot
> Group=stockwatch
> WorkingDirectory=/opt/stockwatch                 # ← your actual install directory
> EnvironmentFile=-/opt/stockwatch/.env            # ← path to your .env file
> ExecStart=/opt/stockwatch/venv/bin/python main.py --config /opt/stockwatch/config.yaml
> ReadWritePaths=/opt/stockwatch/data /opt/stockwatch/logs   # ← must match WorkingDirectory
> ```
>
> Every path above must point at wherever you actually placed the project — systemd won't infer it for you.

```bash
# Install the service, then start it
sudo cp stockwatch.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now stockwatch
sudo systemctl status stockwatch

# Tail logs
journalctl -u stockwatch -f
```

<br/>

---

## ⚙️ Configuration

`config.yaml` is the single source of truth. Any sensitive value can be pulled from the environment using `${VAR:-default}` syntax — so secrets stay in `.env`, never in the YAML itself.

### Key sections

| Section | Purpose |
|---------|---------|
| `database` | `type: sqlite` or `type: postgresql` |
| `data_source` | Market data provider (`yfinance`) |
| `intervals` | Poll frequency per market session |
| `stocks[]` | List of symbols with per-symbol thresholds |
| `alerts` | Repeat behavior, RSI bounds, volume multiplier |
| `notifications.discord` | Bot token / webhook URL |
| `notifications.telegram` | Bot token + default chat ID |
| `notifications.webhooks[]` | Custom HTTP webhooks |
| `logging` | Level, file, rotation |
| `health` | HTTP health-check port |

### Adding a stock to watch

```yaml
stocks:
  - symbol: "NVDA"
    name: "NVIDIA Corporation"
    thresholds:
      price_above: 1000
      price_below: 600
      change_pct_above: 5.0
      change_pct_below: -5.0
```

### Alert repeat behavior

Alerts are **edge-triggered** by default — each one fires once when a threshold is first crossed, then stays quiet (even across restarts) until the condition clears and re-triggers.

```yaml
alerts:
  repeat_while_active: false   # true = also send periodic reminders while still active
  cooldown_minutes: 60         # minimum gap between repeats, only used if repeat_while_active is true
```

<br/>

---

## 🤖 Bot Commands

Both bots support the same feature set — same commands, same behavior.

### Telegram (`/command`)

| Command | Description |
|---------|-------------|
| `/price AAPL` | Live price + RSI + 52W range |
| `/watch AAPL` | Add to your personal watchlist |
| `/unwatch AAPL` | Remove from watchlist |
| `/watchlist` | Show your watchlist |
| `/alerts [SYMBOL]` | Recent alert history |
| `/addalert AAPL above 200` | Add a custom price threshold |
| `/listalerts` | Your active custom alerts |
| `/delalert 3` | Disable alert by ID |
| `/trigger AAPL` | Manually check & notify now |
| `/status` | System health |

### Discord (`!sw command`)

Same commands with the `!sw` prefix. Example: `!sw price AAPL`

> 💡 The Discord bot needs **"Message Content Intent"** enabled in the [Discord Developer Portal](https://discord.com/developers/applications) → your app → **Bot** tab, or it will never come online.

<br/>

---

## 🔔 Alert Types

| Type | Trigger |
|------|---------|
| `price_above` | Price ≥ threshold |
| `price_below` | Price ≤ threshold |
| `change_pct_above` | % gain ≥ threshold in one interval |
| `change_pct_below` | % drop ≤ threshold |
| `volume_spike` | Volume ≥ avg × multiplier |
| `rsi_overbought` | RSI ≥ 70 |
| `rsi_oversold` | RSI ≤ 30 |
| `week_52_high` | Price within 1% of 52-week high |
| `week_52_low` | Price within 1% of 52-week low |

<br/>

---

## 🏥 Health Check

```
GET http://localhost:8080/health
→ 200 {"status":"ok", "monitor_alive":true, ...}
→ 503 {"status":"degraded", ...}

GET http://localhost:8080/metrics
→ 200 {full runtime stats JSON}
```

Both Docker Compose and the systemd service use this endpoint for their own health checks.

<br/>

---

## 📁 Project Structure

```
stockwatch/
├── main.py                  # Entry point & orchestrator
├── config.yaml              # All configuration
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── stockwatch.service       # systemd unit — set your own paths before use
├── install.sh                # Bare-metal installer
├── .env.example               # Secret template
├── image/                      # Screenshots used in this README
└── src/
    ├── database.py            # SQLite / PostgreSQL abstraction
    ├── fetcher.py               # Market data + RSI calculation
    ├── alerter.py                 # Threshold engine + notification dispatch
    ├── monitor.py                   # Main polling loop (market-hours-aware)
    ├── telegram_bot.py                # Telegram long-poll bot
    ├── discord_bot.py                   # Discord.py bot
    └── health.py                          # HTTP health endpoint
```

<br/>

---

## 🔒 Security Notes

- Store secrets in `.env` and `chmod 600` it — never commit it
- The systemd service is designed to run as a dedicated non-root user
- Docker runs as a non-root `1001:1001` user by default
- `ProtectSystem` / `PrivateTmp` hardening is enabled in the service file

<br/>

---

## 📈 Monitored Symbols (default)

`^DJI` `AMC` `GOOG` `AAPL` `AMD` `ORCL` `IREN` `IONQ` `ASTS` `CRWV` `MU` `SOXL` `SMH` `SPY` `VTI` `NOW` `BE` `AMZN`

> **SpaceX** is private and not available on public market feeds. Remove it from any watchlist or replace it with `$SPCE` (Virgin Galactic) or an ETF proxy.

<br/>

---

## 🛠 Troubleshooting

| Issue | Fix |
|-------|-----|
| `yfinance` returns 0 | It may be rate-limited — wait and retry |
| Telegram bot not responding | Verify the token: `https://api.telegram.org/bot<TOKEN>/getMe` |
| Telegram bot receives nothing | A leftover webhook can block polling — StockWatch clears it automatically on startup |
| Discord bot never shows online | Enable **Message Content Intent** in the Developer Portal, or check logs for an invalid-token error |
| PostgreSQL connection refused | Check `DB_HOST` and make sure the postgres container is healthy |
| `zoneinfo` error on old Python | Run `pip install tzdata` |
| `.env` values undefined at runtime | Make sure `python-dotenv` is installed — StockWatch loads `.env` automatically at startup |

<br/>

---

<div align="center">

### 👤 Author

**[aliraza948](https://github.com/aliraza948)**

If StockWatch is useful to you, consider giving the repo a ⭐ — it helps a lot!

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=16&duration=3000&pause=1000&color=808080&center=true&vCenter=true&width=500&lines=Happy+trading+%F0%9F%93%88;Built+with+%E2%9D%A4%EF%B8%8F+by+aliraza948" alt="footer typing" />

</div>
## Root file listing
file .env.example
file .gitignore
dir .vscode
file Dockerfile
file README.md
file config.example.yaml
file docker-compose.yml
dir image
file install.sh
file main.py
file requirements.txt
dir src
file stockwatch.service
