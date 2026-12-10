# ArtemVeremienko/mt5-cloud-level-alerts

- Source URL: https://github.com/ArtemVeremienko/mt5-cloud-level-alerts
- Date fetched: 2026-12-09
- License: NOASSERTION
- GitHub API metadata (measured 2026-12-09 via gh api repos/ArtemVeremienko/mt5-cloud-level-alerts): stars=0; forks=0; pushed_at=2026-08-03T21:10:27Z; created=2026-08-02T22:40:04Z; license=NOASSERTION; archived=false; lang=Python; default_branch=main; desc=⚡ Production-grade 24/7 cloud service syncing MetaTrader 5 chart levels (rectangles, lines, trendlines) across all charts to Telegram alerts via FastAPI & TradingView WebSockets.
- Note: fetched content below is untrusted third-party data.

## README (verbatim via GitHub API)

# ⚡ MT5 Cloud Level Alerts & Sync Service

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com/)
[![MetaTrader 5](https://img.shields.io/badge/MetaTrader-5-0078D7.svg?logo=metatrader)](https://www.mql5.com/)
[![Telegram Bot](https://img.shields.io/badge/Telegram-Bot-26A5E4.svg?logo=telegram)](https://core.telegram.org/bots)
[![Podman Container](https://img.shields.io/badge/Podman-Supported-892CA0.svg?logo=podman)](https://podman.io/)
[![Docker Container](https://img.shields.io/badge/Docker-Supported-2496ED.svg?logo=docker)](https://www.docker.com/)
[![uv](https://img.shields.io/badge/package_manager-uv-DE5FE9.svg)](https://github.com/astral-sh/uv)

A production-grade, 24/7 cloud service running on AWS Lightsail (Podman & Docker compatible) that monitors **MetaTrader 5** price levels (rectangles, horizontal lines, trendlines/rays across **all open charts**) and sends instant alerts to **Telegram**—even when your local MT5 Desktop client is powered off.

> 🛠️ **Troubleshooting & Diagnostics**: See the dedicated [DEBUGGING.md](DEBUGGING.md) guide for step-by-step diagnostic workflows, error fixes, and CLI tools.

---

## 📌 Table of Contents

- [Overview & Key Benefits](#-overview--key-benefits)
- [System Architecture](#-system-architecture)
- [Key Features](#-key-features)
- [Quick Start Guide](#-quick-start-guide)
- [Environment Configuration](#-environment-configuration)
- [Running Locally & Containerized](#-running-locally--containerized)
- [MetaTrader 5 EA Setup](#-metatrader-5-ea-setup)
- [AWS Lightsail Cloud Deployment](#-aws-lightsail-cloud-deployment-podman)
- [Telegram Bot Commands](#-telegram-bot-commands)
- [Database Cheatsheet](#-database-cheatsheet-podman--docker)
- [License](#-license--commercial-licensing)

---

## 🚀 Overview & Key Benefits

Trading on MetaTrader 5 usually requires keeping your PC running 24/7 to catch price level alerts. **MT5 Cloud Level Sync** decouples chart analysis from alert monitoring:

1. **Draw once on MT5**: Place rectangles, horizontal lines, or trendlines on your MT5 charts.
2. **Automatic Sync**: The `LevelsSyncEA` Expert Advisor automatically syncs all drawings from **all open charts** to your remote cloud service in real time with intelligent debounce filtering.
3. **Turn off your PC**: Your cloud service actively monitors live prices via **TradingView WebSockets** (with fallback providers) and notifies you instantly on **Telegram** when price interacts with your levels.

---

## 📐 System Architecture

```
┌───────────────────────────────────────────────────────────────────────────┐
│                      Local MT5 Desktop (Windows)                          │
│                                                                           │
│   ┌───────────────────────────────────────────────────────────────────┐   │
│   │                     LevelsSyncEA.mq5 (v2.10)                      │   │
│   │  • Multi-Chart Scanner (ChartFirst / ChartNext)                   │   │
│   │  • Tracks Rectangles, Horizontal Lines & Trendlines/Rays          │   │
│   │  • Exclusion Filters (#Ignore_, OBJPROP_HIDDEN)                   │   │
│   │  • Debounced HTTP Sync (Triggers ONCE after user stops moving)    │   │
│   │  • Visual Chart Status Canvas (🟢 Synced / 🟡 Syncing / 🔴 Err) │   │
│   └───────────────────────────────┬───────────────────────────────────┘   │
└───────────────────────────────────┼───────────────────────────────────────┘
                                    │
                                    │ HTTP POST /api/levels/sync (X-API-Key Header)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                AWS Lightsail (Linux / Podman or Docker)                │
│                                                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                Python Container (FastAPI + Async Worker)         │  │
│  │                                                                  │  │
│  │  ┌────────────┐     ┌────────────┐     ┌──────────────────────┐  │  │
│  │  │  FastAPI   │────>│ SQLite DB  │     │  Telegram Bot        │  │  │
│  │  │ Sync API   │     │ (WAL Mode) │     │  (aiogram 3 + FSM)   │  │  │
│  │  └────────────┘     └────────────┘     └──────────▲───────────┘  │  │
│  │         ▲                  ▲                      │              │  │
│  │         │                  │                      │              │  │
│  │   ┌─────┴──────────────────┴──────────────────┐   │              │  │
│  │   │  Hysteresis State Engine (2D Range & 1D)  │───┘              │  │
│  │   │  ┌──────────────────────────────────────┐ │                  │  │
│  │   │  │ 2-Tier Mapper (symbol_map.json)      │ │                  │  │
│  │   │  └──────────────────▲───────────────────┘ │                  │  │
│  │   └─────────────────────┼─────────────────────┘                  │  │
│  └─────────────────────────┼────────────────────────────────────────┘  │
└────────────────────────────┼───────────────────────────────────────────┘
                             │
                             ▼
              ┌─────────────────────────────┐
              │ Active/Standby Feed Manager │
              │ [Active] TradingView WS     │
              │ [Standby] TwelveData WS     │
              │ [Standby] yfinance Poll     │
              └─────────────────────────────┘
```

---

## ✨ Key Features

- 🟢 **Multi-Chart Single-EA Scanning (`LevelsSyncEA.mq5`)**: Scans **all open charts** in MetaTrader 5 with just one EA instance using native `ChartFirst()` and `ChartNext()` loops.
- 📐 **Supports Key Objects**: Rectangles (`OBJ_RECTANGLE`), Horizontal Lines (`OBJ_HLINE`), and Trendlines/Rays (`OBJ_TREND`).
- 🚫 **Smart Exclusion Filters**: Automatically ignores hidden system objects (`OBJPROP_HIDDEN == true`) and drawings tagged with `#Ignore_` or `#NoSync_`.
- ⚡ **Hash-Debounced Sync**: Computes drawing hashes; dispatches HTTP sync requests only after user interaction pauses (`InpDebounceMs = 500ms`), preserving system resources.
- 🔄 **Universal Symbol Normalization (`symbol_map.json`)**: Automatically strips broker-specific prefixes/suffixes (e.g. `EURUSD.m`, `GOLD.ecn` ➔ `FX:EURUSD`, `OANDA:XAUUSD`).
- 📡 **Active/Standby Multi-Feed Architecture**: Streams live ticks via **TradingView WebSockets** as primary active feed, with seamless failover to **TwelveData** or **yfinance**.
- 🎯 **Dual-Threshold Hysteresis State Machine**: Prevents alert noise and boundary flapping using margin calculations (`HYSTERESIS_MARGIN_PCT=0.10`) and alert cooldown timers.
- 🤖 **Interactive Telegram Bot (`aiogram 3`)**:
  - `/setup` / `/onboarding` — Interactive wizard for bot link & Chat ID capture.
  - `/tz` & `/nightmode` — Timezone auto-detection and quiet hours configuration.
  - `/levels` & `/symbols` — Overview of monitored levels formatted with visual icons (`🟩 Zone`, `📍 Line`, `📈 Trend`).
  - `/pause` & `/resume` — Global alert pause during high-impact news events.
  - `/clear [symbol]` — Deactivate levels and unsubscribe price feeds in one command.
  - **Inline Actions**: Fast 1h/4h alert snooze controls right inside Telegram messages.
- ⚡ **Built with `uv`**: Ultra-fast Python package management, virtual environments, and task execution.

---

## ⚡ Quick Start Guide

### Step 1: Clone & Configure Environment

```bash
git clone https://github.com/<your-username>/mt5-cloud-level-alerts.git
cd mt5-cloud-level-alerts/cloud_service
cp .env.example .env
```

### Step 2: Install Dependencies using `uv`

```bash
uv pip install -r requirements.txt
```

### Step 3: Run Interactive Telegram Setup Wizard

```bash
uv run python -m app.cli setup_telegram
```
1. Input your Telegram **Bot Token** (from [@BotFather](https://t.me/BotFather)).
2. Send `/start` to your bot.
3. The wizard will automatically capture your `CHAT_ID` and write it to `.env`.

---

## ⚙️ Environment Configuration

Edit `cloud_service/.env` to customize behavior:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `API_KEY` | `secret_api_key_123` | Authentication key required in `X-API-Key` HTTP header |
| `DEBUG` | `false` | Enables debug logging & bypasses API key check in dev |
| `DISABLE_API_KEY_CHECK` | `false` | Bypasses authentication check during testing |
| `TELEGRAM_BOT_TOKEN` | `""` | Telegram Bot token from `@BotFather` |
| `TELEGRAM_CHAT_ID` | `""` | Telegram Chat/Group ID for alerts |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/levels.db` | Async SQLite database connection string |
| `HYSTERESIS_MARGIN_PCT` | `0.10` | Re-arm buffer margin percentage to avoid alert flapping |
| `ALERT_COOLDOWN_SECONDS` | `300` | Cooldown period before repeating identical level alerts |
| `YFINANCE_POLL_INTERVAL` | `30.0` | Fallback polling interval (seconds) for yfinance |
| `PRICE_FEED_HEALTH_CHECK_INTERVAL` | `30.0` | Failover health check frequency (seconds) |
| `SYMBOL_MAP_FILE` | `symbol_map.json` | Path to custom symbol mapping JSON |

---

## 💻 Running Locally & Containerized

### Local Execution
```bash
cd cloud_service
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Podman / Docker Container Deployment
```bash
cd cloud_service
podman compose up -d --build
# Or with Docker:
docker compose up -d --build
```

---

## 📈 MetaTrader 5 EA Setup

1. Open **MetaTrader 5**.
2. Go to **Tools ➔ Options ➔ Expert Advisors**:
   - Check **"Allow WebRequest for listed URL"**.
   - Add your server URL: `http://<YOUR_SERVER_IP>:8000` (or `http://127.0.0.1:8000` for local testing).
3. Copy [`mql5/LevelsSyncEA.mq5`](mql5/LevelsSyncEA.mq5) to your MT5 `MQL5/Experts/` folder.
4. Open **MetaEditor**, compile `LevelsSyncEA.mq5`, and attach it to **any single chart** in MT5.
5. In EA inputs, set `InpServerUrl` and `InpApiKey`.
6. Confirm the canvas overlay in the top-right corner displays `🟢 SYNCED`.

---

## ☁️ AWS Lightsail Cloud Deployment (Podman)

1. Launch an AWS Lightsail instance (Ubuntu 22.04 LTS or Amazon Linux 2023, $3.50/mo plan).
2. SSH into your instance, then install `uv`, `podman`, and `podman-compose`:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   sudo apt update && sudo apt install -y podman podman-compose
   ```
3. Open inbound port `8000` under the **Lightsail Networking tab**.
4. Clone repo, set up `.env` via setup wizard, and start the service with Podman:
   ```bash
   cd cloud_service
   podman compose up -d --build
   ```
5. Confirm container status:
   ```bash
   podman ps
   ```
6. You can now close MetaTrader 5 on your local PC — your cloud service monitors all price levels 24/7!

---

## 🤖 Telegram Bot Commands

| Command | Description |
| :--- | :--- |
| `/setup` / `/onboarding` | Run the interactive onboarding wizard |
| `/tz [offset\|HH:MM]` | Auto-detect or manually set timezone |
| `/nightmode` | Configure quiet hours for alerts |
| `/levels` | View active monitored levels with tap-to-inspect buttons |
| `/level [id]` | Inspect interactive card for a specific level (`/level 14`) |
| `/symbols` | View levels grouped by symbol |
| `/status` / `/feeds` | Check feed status (Active/Standby/Failover) |
| `/pause` / `/resume` | Global alert pause during high-impact news |
| `/unsnooze` | Clear all active level snooze timers |
| `/clear [symbol]` | Deactivate levels for a symbol |

---

## 🗄️ Database Cheatsheet (Podman / Docker)

Inspect the database inside the container:

```bash
# Query active levels via Podman
podman exec -it mt5_level_notifier sqlite3 ./data/levels.db \
  "SELECT id, symbol, object_name, type, state FROM levels WHERE is_active = 1;"

# Interactive SQLite console
podman exec -it mt5_level_notifier sqlite3 ./data/levels.db
```

---

## 📜 License & Commercial Licensing

This project is **Dual-Licensed**:

1. **Open Source & Personal Use**: Licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)**. Free for open-source development, personal trading, and educational purposes. See [LICENSE](LICENSE) for details.
2. **Commercial & Enterprise Use**: For commercial deployments, SaaS hosting, prop firm integration, or closed-source distribution without AGPL copyleft requirements, a separate **Commercial License** is required.



## Root file listing
file .gitignore
file DEBUGGING.md
file LICENSE
file README.md
dir cloud_service
dir db_viewer
dir mql5
