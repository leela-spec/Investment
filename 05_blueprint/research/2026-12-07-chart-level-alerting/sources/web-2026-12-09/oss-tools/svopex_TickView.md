# svopex/TickView

- Source URL: https://github.com/svopex/TickView
- Date fetched: 2026-12-09
- License: Apache-2.0
- GitHub API metadata (measured 2026-12-09 via gh api repos/svopex/TickView): stars=4; forks=2; pushed_at=2026-12-07T21:33:08Z; created=2026-11-15T22:12:27Z; license=Apache-2.0; archived=false; lang=Python; default_branch=main; desc=Free, open-source TradingView alternative in Python – local stock, forex & crypto charts with custom indicators, alerts, scanner and bar replay.
- Note: fetched content below is untrusted third-party data.

## README (verbatim via GitHub API)

# TickView

Bezplatná open-source alternativa k TradingView – desktopová a webová aplikace
v Pythonu pro svíčkové grafy akcií, ETF, forexu, futures a kryptoměn. Běží
lokálně na Windows, macOS i Linuxu; zdarma, bez registrace a bez reklam.

**Web projektu: https://svopex.github.io/TickView/** (English:
https://svopex.github.io/TickView/en/) – funkce, srovnání s TradingView,
časté otázky a instalace.

*Free, open-source TradingView alternative written in Python – local stock,
forex and crypto charts for Windows, macOS and Linux.*

![TickView – svíčkový graf BTCUSDT s indikátory EMA, SMA a RSI a watchlistem](site/img/tickview-alternativa-k-tradingview-graf-btcusdt.webp)

TickView je nezávislý projekt a není spojen se společností TradingView, Inc.;
grafy vykresluje open-source knihovna Lightweight Charts™ od TradingView
(Apache 2.0). TradingView je ochranná známka společnosti TradingView, Inc.

## Funkce

- **Grafy** – 11 typů (svíčky, Heikin Ashi, Line, Area, Baseline…), timeframy
  1s–12M podle zdroje, motiv tmavý / světlý / podle systému, časová pásma, seance RTH / ETH,
  donačítání historie při posunu doleva, snímek grafu (Download / Copy image).
- **Více grafů** – rozložení 1–16 grafů se synchronizací symbolu, intervalu, crosshairu
  a času; pojmenovaná rozložení (Save / Open layout, Autosave) s vlastními kresbami.
- **Indikátory** – 29 vestavěných (SMA, EMA, VWAP, Bollinger, RSI, MACD, Volume,
  TPO – profily sbalit / rozložit pravým tlačítkem…), COT report a vlastní v Pythonu;
  Settings (Inputs / Style / Visibility) s živým náhledem v grafu, šablony.
- **Kreslení** – nástroje jako v TradingView (čáry, kanály, Fibonacci, pitchfork, obdélník,
  štětec, text a anotace psané v grafu – poznámka, štítek, špendlík, tabulka…, emoji po kategoriích, Long / Short position, FRVP, měřič, přiblížení oblasti)
  klikem i tažením, magnet, šablony, Settings s náhledem, viditelnost podle timeframu, Cmd/Ctrl+Z.
- **Watchlist** – více seznamů, sekce, barevné vlaječky, řazení, živé ceny.
- **Alerty** – na cenu, čáru kresby nebo signál indikátoru; Telegram, webhook,
  toast a zvuk; vyhodnocuje je server i bez otevřené stránky.
- **Scanner** – indikátor se signály projde až 40 symbolů a výsledek ukáže
  tabulkou v grafu nebo alertem jen v nastavený čas před zavřením svíčky.
- **Replay** – backtest ručních obchodů v historii: příkazy s SL / TP, spread,
  skluz, komise, statistiky a export do CSV.

Rozhraní je česky i anglicky (přepínač CS / EN). Aplikace data jen zobrazuje –
brokerovi žádné příkazy neposílá.

## Instalace a spuštění

Vyžadován Python 3.12 nebo 3.13 (3.14 zatím nepodporuje `numba` z `pandas-ta`).

Stažení bez gitu – macOS / Linux, resp. Windows 10/11:

    curl -L https://github.com/svopex/TickView/archive/refs/heads/main.tar.gz | tar xz
    curl.exe -L -o TickView.zip https://github.com/svopex/TickView/archive/refs/heads/main.zip && tar -xf TickView.zip

S gitem: `git clone https://github.com/svopex/TickView.git`. Aktualizace =
stejné příkazy znovu (nebo `git pull`); `data/` ani `config.yaml` se nepřepíšou.

- **macOS / Linux:** `./run.sh` – najde vhodný Python (chybí-li, stáhne ho do
  `.python/`), vytvoří `.venv`, doinstaluje závislosti a spustí aplikaci.
- **Windows:** dvojklik na `run-windows.bat` – navíc chybějící Python
  nainstaluje (bez administrátorských práv) a otevře prohlížeč.
- **Ručně:** `python3 -m venv .venv`, aktivace, `pip install -r requirements.txt`, `python main.py`.

Aplikace běží na http://localhost:8095. Parametry (předávají je i skripty): `--port 8090`,
`--open` (otevře prohlížeč), `--native` (nativní okno; na Linuxu GTK nebo Qt). Testy: `python -m unittest`.

Cache svíček, kresby, alerty a nastavení jsou v `data/tickview.db` (SQLite,
jinou složku určí `TICKVIEW_DATA_DIR`); symbol z cache se ukáže hned a nejnovější
svíčky se doplní ze zdroje. API klíče jsou v `config.yaml` (necommituje se, šablona
`config.example.yaml`); upravit je lze i v aplikaci přes ozubené kolečko → Settings.

## Zdroje dat

Přehled zdrojů: Settings → Přehled zdrojů dat; hledání nabízí jen připojené zdroje.

| Zdroj | Trhy | Živá data | Potřebuje |
|---|---|---|---|
| Binance | krypto | websocket | nic |
| Yahoo Finance | akcie, ETF, indexy, forex, futures | polling | nic |
| Alpaca | americké akcie (IEX) | websocket 1m, jinak polling | API klíče (Basic zdarma) |
| Interactive Brokers | akcie, forex, kovy, CFD, futures | podle předplatného | běžící TWS / IB Gateway |
| cTrader | forex, kovy, CFD s tick volume | WebSocket | registrace Open API |
| CFTC | COT report (týdně) | – | nic (app token volitelně) |

- **Yahoo** – zpoždění ~15 min, intraday historie ~60 dní; 1h z 15m, týdny a měsíce z denních svíček, chybné knoty zastřižené.
- **Alpaca** – klíče v Settings → Alpaca nebo v sekci `alpaca` v `config.yaml`,
  platí po restartu; bez klíčů se zdroj nepřidá.
- **Interactive Brokers** – výchozí `127.0.0.1:7497`, clientId 30 (obsazený →
  zkusí další). Forex `EUR.USD`, kovy a CFD (`XAUUSD`, `IBDE40`…), zahraniční akcie
  s burzou a měnou (`VWCE@IBIS2.EUR`), futures `ES1!` nebo `KOŘEN1!@BURZA` (bez
  cenové úpravy, roll před expirací). Chybné knoty (MIDPOINT, obchody akcií) se
  zastřihují. Předplatná dat: Settings → Interactive Brokers → „Jak na předplatné dat“.
- **cTrader** – účet u brokera není potřeba, stačí registrace na
  https://openapi.ctrader.com. Tam založit aplikaci, Client ID, Secret, Access
  a Refresh token vložit do Settings → cTrader; token se obnovuje sám. Dodává
  i objem pro forex, kovy a CFD z IBKR (ruční mapování `ctrader.symbols`).
- **COT** – trh se odvodí ze symbolu (futures, forex, kovy, indexy, krypto),
  jinak se zadá kód CFTC; report platí v grafu až od zveřejnění (pátek 15:30 NY).

## Vlastní indikátory

Každý indikátor má adresář `tickview/indicators/custom/<název>/` se souborem
`indicator.py` (třída odvozená od `Indicator` z `tickview/indicators/api.py`
a proměnná `INDICATOR`), `README.md` s popisem a testy v `tests/` (včetně
`__init__.py`; `python -m unittest` je najde). Indikátor importuje jen
`tickview.indicators.api` a pandas / numpy, dostane svíčky, parametry
a `Context` a vrací `Result` – čáry, úsečky, značky, signály pro scanner
a alerty, tabulky, pozadí panelu a profily TPO. Externí data (COT) si vyžádá
v `data_requirements`. Nový indikátor = nový adresář; chyba importu nebo jiná
`API_VERSION` se ukáže v kategorii Vlastní a ostatní indikátory fungují dál.

## Struktura projektu

- `main.py` – vstupní bod (CLI parametry, spuštění UI); `run.sh`,
  `run-windows.bat` a `tools/` – spouštění, kontrola verze Pythonu a překladů
- `tickview/providers/` – zdroje dat za rozhraním `DataProvider` (`base.py`);
  nový zdroj = modul + řádek v `__init__.py`
- `tickview/logic/` – logika bez UI: cache SQLite, alerty, scanner, replay,
  COT, objem, styly a šablony, watchlisty, rozložení, seance
- `tickview/services/` – služby na pozadí: alerty, scanner, replay,
  připomínky, notifikace (Telegram, webhook), COT a objem
- `tickview/indicators/` – rozhraní (`api.py`), vestavěné (`builtin.py`), COT,
  registr a výpočet; vlastní indikátory v `custom/`
- `tickview/ui/` – NiceGUI stránka (`main_window.py`), graf (`chart_pane.py`,
  `lightweight_chart.py`), dialogy a `static/` (JS grafu, CSS, vendored
  Lightweight Charts 4.2.3)
- `tickview/i18n.py` + `tickview/locales/` – překlady: české texty jsou klíče;
  nové texty vždy přes `tr()` / `N_()`, v JS `tvTr()` se slovníkem `js.py`
  (úplnost hlídá `tools/i18n_check.py`)
- `tests/` – unit testy; `CHANGELOG.md` (+ `.en.md`) – změny podle verzí (O aplikaci);
  commit s viditelnou změnou zvýší `__version__` (oprava = patch, funkce = minor) a zapíše ji do obou changelogů
- `index.html`, `en/`, `site/` – web projektu (aplikace ho nepoužívá)

## Web projektu (GitHub Pages)

Statický web `index.html` (cs) a `en/index.html` (en) se sdílenými assety
v `site/`; obsah obou verzí udržujeme 1:1. Nasazení: Settings → Pages →
větev `main`, složka `/ (root)`. Náhled: `python3 -m http.server`. Při úpravách:

- změna souborů v `site/` → zvýšit `?v=` u odkazů na CSS a JS v obou HTML;
- změna FAQ → text na stránce i v JSON-LD `FAQPage`;
- nová verze aplikace → `softwareVersion` v JSON-LD;
- změna obsahu → `lastmod` v `sitemap.xml`.

E-mail je v `data-email` obrácený a v base64 (skládá ho `site/script.js`);
`llms.txt` je popis pro jazykové modely, `632709df….txt` klíč IndexNow.

## Licence

Copyright 2026 Svopex. Projekt je licencovaný pod [Apache License 2.0](LICENSE).
Vendored knihovna Lightweight Charts v `tickview/ui/static/` má vlastní licenci
Apache-2.0 (Copyright TradingView, Inc.).

## Root file listing
file .gitattributes
file .gitignore
file .nojekyll
file 632709df962ce1f96f4daba2fbbb760d.txt
file CHANGELOG.en.md
file CHANGELOG.md
file CLAUDE.md
file LICENSE
file README.md
file config.example.yaml
dir en
file index.html
file llms.txt
file main.py
file requirements.txt
file run-windows.bat
file run.sh
dir site
file sitemap.xml
dir tests
dir tickview
dir tools

## Key source excerpt: tickview/logic/alerts.py lines 112-190 (line_price, condition_met) fetched 2026-12-09
```python
def line_price(kind: str, points: list[dict], time_s: float) -> Optional[float]:
    """Cena čáry kresby v čase (alert na kresbu).

    Horizontální linie a polopřímka mají cenu stálou, šikmé čáry se lineárně
    interpolují podle času (i mimo úsek mezi body – čára se prodlužuje).

    Parametry:
        kind: druh kresby (viz LINE_KINDS).
        points: body kresby [{"time": s, "price": cena}, …].
        time_s: čas v sekundách UTC.

    Vrací cenu, nebo None (neznámá kresba, chybějící body, svislá čára).
    """
    if kind not in LINE_KINDS or not points:
        return None
    try:
        if kind in ("hline", "hray"):
            return float(points[0]["price"])
        if len(points) < 2:
            return None
        t1, p1 = float(points[0]["time"]), float(points[0]["price"])
        t2, p2 = float(points[1]["time"]), float(points[1]["price"])
    except (KeyError, TypeError, ValueError):
        return None
    if t1 == t2:
        return None
    return p1 + (p2 - p1) * (time_s - t1) / (t2 - t1)


def condition_met(
    condition: str,
    previous: Optional[float],
    current: float,
    level: float,
    previous_level: Optional[float] = None,
) -> bool:
    """Splňuje cena podmínku alertu?

    Překřížení se posuzuje podle znaménka rozdílu ceny a úrovně před a po
    změně, takže funguje i pro pohyblivou úroveň (šikmá čára); dotyk úrovně
    zespodu/shora se počítá jako překřížení.

    Parametry:
        condition: id podmínky (viz CONDITIONS).
        previous: předchozí cena (None = první hodnota, překřížení nelze určit).
        current: aktuální cena.
        level: úroveň alertu v čase aktuální ceny.
        previous_level: úroveň v čase předchozí ceny (None = stejná jako level).
    """
    if condition == "greater":
        return current > level
    if condition == "less":
        return current < level
    if previous is None:
        return False
    before = previous - (level if previous_level is None else previous_level)
    after = current - level
    crossed_up = before < 0 <= after
    crossed_down = before > 0 >= after
    if condition == "crossing_up":
        return crossed_up
    if condition == "crossing_down":
        return crossed_down
    if condition == "crossing":
        return crossed_up or crossed_down
    return False


class AlertTracker:
    """Stav vyhodnocení jednoho alertu nad živými svíčkami.

    Pamatuje si předchozí cenu (překřížení), rozpracovaný bar (trigger „Once
    Per Bar Close“) a poslední spuštění (omezení na bar / minutu).

    Parametry:
        condition: id podmínky.
        trigger: id způsobu spouštění.
        step_ms: délka baru timeframu alertu v ms.
    """
```

## Key source excerpt: tickview/services/notify.py (Telegram sendMessage per alert) lines 1-60
```python
"""Odesílání notifikací alertů: Telegram bot a webhook (HTTP POST).

Telegram: token bota a chat id jsou v config.yaml (sekce telegram) – nikdy
v kódu ani v databázi. Webhook se posílá jako v TradingView: zpráva, která je
platný JSON, jde jako application/json, jinak jako text/plain.
"""

from typing import Optional

import httpx

from tickview.config import load_config
from tickview.logic.alerts import webhook_payload

# Adresa Telegram Bot API (token se doplní do cesty)
TELEGRAM_API = "https://api.telegram.org"
# Časový limit jednoho odeslání (s) – pomalá služba nesmí blokovat další alerty
SEND_TIMEOUT_S = 10.0


def telegram_settings(config: Optional[dict] = None) -> tuple[str, str]:
    """Vrátí (bot_token, chat_id) z config.yaml; chybějící hodnoty jako prázdné řetězce."""
    section = (config if config is not None else load_config()).get("telegram") or {}
    return str(section.get("bot_token") or "").strip(), str(section.get("chat_id") or "").strip()


def telegram_configured(config: Optional[dict] = None) -> bool:
    """Je Telegram nastavený (token i chat id)?"""
    token, chat_id = telegram_settings(config)
    return bool(token and chat_id)


def _api_error(response: httpx.Response) -> str:
    # Popis chyby z odpovědi Bot API ({"ok": false, "description": …}), jinak HTTP stav
    try:
        description = response.json().get("description")
    except ValueError:
        description = None
    return description or f"HTTP {response.status_code}"


async def send_telegram(client: httpx.AsyncClient, token: str, chat_id: str, text: str) -> None:
    """Pošle zprávu přes Telegram bota (sendMessage); chyba vyhodí RuntimeError s popisem.

    Parametry:
        client: sdílený HTTP klient.
        token: token bota od @BotFather.
        chat_id: id chatu / skupiny / kanálu, kam bot píše.
        text: text zprávy (Telegram povoluje nejvýš 4096 znaků).
    """
    response = await client.post(
        f"{TELEGRAM_API}/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": True},
        timeout=SEND_TIMEOUT_S,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Telegram: {_api_error(response)}")


async def find_telegram_chat_id(client: httpx.AsyncClient, token: str) -> Optional[str]:
```

## Key source excerpt: tickview/providers/yahoo.py (.DE suffix handling) grep
```
1:"""Datový zdroj Yahoo Finance (yfinance): akcie, ETF, indexy, forex.
4:živá aktualizace probíhá dotazováním v intervalu (polling).
13:import yfinance as yf
27:    poll_latest_candles,
28:    poll_seconds_for,
50:    ".DE": "Europe/Berlin",
69:    ".DE": "EUR",
94:    """Yahoo Finance – historie přes yfinance, živá data pollingem; data bývají zpožděná."""
99:    # Zdroj posílá data pollingem a bývají zpožděná → štítek zůstává „zpožděno“
142:        """Vrátí poslední cenu a denní změnu (%) z denních svíček (polling)."""
195:        """Měny podle tvaru symbolu: EURUSD=X (EUR, USD), JPY=X (USD, JPY), BTC-EUR (–, EUR), SAP.DE (–, EUR)."""
212:        """Pásmo burzy podle přípony symbolu (AAPL → New York, SAP.DE → Berlín)."""
252:            # yfinance spravuje cookies/impersonaci, raw HTTP API vrací 429
271:        """Převede výstup yfinance na seznam svíček s časem UTC v ms."""
274:        # yfinance vrací MultiIndex sloupce i pro jeden symbol → srovnáme
338:        u ETF z Londýna) – fetch_history a polling je zastřihnou (clip_spikes)."""
373:            # Chybné knoty jako v historii – stačí konec dat s okolím (polling posílá
379:        return poll_latest_candles(fetch_latest, poll_seconds_for(timeframe))
```
