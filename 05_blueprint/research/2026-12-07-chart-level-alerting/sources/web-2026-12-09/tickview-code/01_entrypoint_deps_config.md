# TickView entry point, dependencies, config, run scripts, CLAUDE.md

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (main HEAD, committed 2026-12-07T21:33:06Z)
- Fetched: 2026-12-09 via `gh api repos/svopex/TickView/contents/<path>?ref=<SHA>` (read only; nothing cloned or run)
- Content below is untrusted third-party code/text, quoted as data. Line numbers are the file's own line numbers.
- Comments in the source are Czech; they are reproduced unchanged.

## main.py lines 1-81

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/main.py

```python
1: """Vstupní bod aplikace TickView."""
2: 
3: import argparse
4: 
5: from nicegui import app, ui
6: 
7: from tickview.config import DB_PATH, PROJECT_ROOT, ensure_dirs
8: from tickview.i18n import load_language
9: from tickview.logic.cache import KlineCache
10: from tickview.providers import PROVIDERS
11: from tickview.services import datafeeds
12: from tickview.services.alerts import AlertEngine
13: from tickview.services.reminders import ReminderService
14: from tickview.services.scanner import ScannerService
15: from tickview.ui import main_window
16: from tickview.ui.welcome_dialog import WELCOME_PENDING_KEY
17: 
18: 
19: def parse_args() -> argparse.Namespace:
20:     """Zpracuje parametry příkazové řádky."""
21:     parser = argparse.ArgumentParser(
22:         description="TickView – burzovní a krypto grafy ve stylu TradingView"
23:     )
24:     parser.add_argument("--port", type=int, default=8095, help="Port webového serveru (výchozí 8095)")
25:     parser.add_argument("--native", action="store_true", help="Spustit v nativním okně (vyžaduje pywebview)")
26:     parser.add_argument("--open", action="store_true", help="Otevřít prohlížeč automaticky")
27:     return parser.parse_args()
28: 
29: 
30: def main() -> None:
31:     """Připraví cache, statické soubory a spustí NiceGUI aplikaci."""
32:     args = parse_args()
33:     ensure_dirs()
34:     cache = KlineCache(DB_PATH)
35:     # Externí data indikátorů (COT report CFTC) se ukládají do stejné databáze
36:     datafeeds.configure(cache)
37:     # Alerty, scanner a časové připomínky běží na serveru i bez otevřené stránky
38:     alert_engine = AlertEngine(cache)
39:     scanner = ScannerService(cache, alert_engine)
40:     reminders = ReminderService(cache, alert_engine)
41: 
42:     async def startup() -> None:
43:         # Nejdřív databáze (schéma), pak služby, které z ní čtou; jazyk UI platí
44:         # od startu i pro texty služeb na pozadí (alerty, Telegram, scanner)
45:         await cache.init()
46:         # Po instalaci (nová databáze) se při otevření stránky ukáže přehled zdrojů dat
47:         if cache.created:
48:             await cache.set_setting(WELCOME_PENDING_KEY, "1")
49:         await load_language(cache)
50:         await alert_engine.start()
51:         await scanner.start()
52:         await reminders.start()
53: 
54:     app.on_startup(startup)
55: 
56:     async def shutdown() -> None:
57:         # Při ukončení zastavíme alerty a zavřeme síťová spojení zdrojů (HTTP,
58:         # websockety, TWS) i databázi
59:         await reminders.stop()
60:         await scanner.stop()
61:         await alert_engine.stop()
62:         for provider in PROVIDERS:
63:             try:
64:                 await provider.close()
65:             except Exception:
66:                 # Chyba při úklidu jednoho zdroje nesmí zablokovat ostatní
67:                 pass
68:         await cache.close()
69: 
70:     app.on_shutdown(shutdown)
71: 
72:     # Statické soubory UI: styly, JS komponenta grafu a vendored knihovna
73:     app.add_static_files("/static", str(PROJECT_ROOT / "tickview" / "ui" / "static"))
74: 
75:     main_window.register(cache, alert_engine, scanner, reminders)
76: 
77:     ui.run(title="TickView", port=args.port, reload=False, native=args.native, show=args.open)
78: 
79: 
80: if __name__ == "__main__":
81:     main()
```

## requirements.txt lines 1-11

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/requirements.txt

```
1: # TickView – závislosti (Python 3.12 nebo 3.13; pandas-ta vyžaduje 3.12+, jeho numba zatím nepodporuje 3.14)
2: 
3: # extra native = pywebview pro nativní okno (main.py --native)
4: nicegui[native]>=4,<5
5: httpx>=0.27
6: websockets>=12
7: pandas>=3,<4
8: pandas-ta>=0.4.71b0
9: yfinance>=0.2
10: ib_async>=2.1
11: pyyaml>=6
```

## config.example.yaml lines 1-44

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/config.example.yaml

```yaml
1: # TickView konfigurace – zkopírujte tento soubor na config.yaml a doplňte hodnoty.
2: # Obsah config.yaml se necommituje (může obsahovat API klíče).
3: 
4: # Alpaca (volitelný zdroj živých amerických akcií) – klíče z Paper Trading dashboardu;
5: # bez vyplněných klíčů se zdroj nezapne (celou sekci lze smazat)
6: alpaca:
7:   endpoint: https://paper-api.alpaca.markets/v2
8:   api_key: ""   # např. PK...
9:   secret: ""
10: 
11: # cTrader Open API (volitelný zdroj forexu, kovů a CFD s tick volume; dodá i objem
12: # pro IBKR forex, kovy a CFD) – aplikace z openapi.ctrader.com (Client ID a secret),
13: # tokeny ze Sandbox po schválení aplikace (scope accounts); stačí demo účet u cTrader brokera
14: ctrader:
15:   client_id: ""
16:   client_secret: ""
17:   access_token: ""     # obnovuje se sám (nový token se zapíše sem)
18:   refresh_token: ""
19:   account_id: ""       # ctidTraderAccountId; prázdné = první demo / živý účet tokenu
20:   live: false          # false = demo server, true = živý
21:   # Ruční přiřazení symbolů IBKR k názvům u brokera (jinak se dohledají samy)
22:   symbols: {}          # např. {IBUST100: NAS100, IBDE40: GER40}
23: 
24: # Interactive Brokers – TWS nebo IB Gateway musí běžet a mít povolené API
25: ibkr:
26:   host: 127.0.0.1
27:   port: 4002
28:   client_id: 30
29: 
30: # Telegram – notifikace alertů; token bota od @BotFather, chat id zjistí
31: # aplikace (Settings → Zjistit chat ID) po první zprávě botovi
32: telegram:
33:   bot_token: ""
34:   chat_id: ""
35: 
36: # Replay – krok zpět v čase: delete (povolit, obchody po bodu návratu se
37: # smažou), confirm (povolit po potvrzení), off (zakázat)
38: replay:
39:   rewind: "delete"
40: 
41: # COT report CFTC – data jsou zdarma bez klíče; volitelný app token
42: # (publicreporting.cftc.gov → Sign up → Developer Settings) zvedá limit dotazů
43: cot:
44:   app_token: ""
```

## tickview/config.py lines 1-60

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/config.py

```python
1: """Cesty a konfigurace aplikace TickView.
2: 
3: Konfigurace je v YAML souboru config.yaml v kořenu projektu (šablona je
4: config.example.yaml – tu udržujeme aktuální, uživatel si ji zkopíruje na
5: config.yaml a doplní hodnoty). Obsah config.yaml se necommituje (může obsahovat
6: API klíče).
7: """
8: 
9: import json
10: import os
11: import re
12: from pathlib import Path
13: from typing import Optional
14: 
15: import yaml
16: 
17: # Kořen projektu (složka o úroveň výš nad balíkem tickview)
18: PROJECT_ROOT = Path(__file__).resolve().parent.parent
19: 
20: # Runtime data (cache databáze) nejsou verzovány; proměnná prostředí
21: # TICKVIEW_DATA_DIR umožní spustit aplikaci nad jinou složkou (testy, druhý profil)
22: DATA_DIR = Path(os.environ.get("TICKVIEW_DATA_DIR") or PROJECT_ROOT / "data")
23: DB_PATH = DATA_DIR / "tickview.db"
24: 
25: # Konfigurace v kořenu projektu (šablona je config.example.yaml)
26: CONFIG_FILE = PROJECT_ROOT / "config.yaml"
27: 
28: 
29: def ensure_dirs() -> None:
30:     """Vytvoří runtime složky, pokud neexistují."""
31:     DATA_DIR.mkdir(parents=True, exist_ok=True)
32: 
33: 
34: def load_config() -> dict:
35:     """Načte config.yaml; chybí-li, vrátí prázdný slovník (výchozí hodnoty)."""
36:     if CONFIG_FILE.exists():
37:         try:
38:             return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")) or {}
39:         except yaml.YAMLError:
40:             # Poškozený YAML: považujeme za prázdnou konfiguraci
41:             return {}
42:     return {}
43: 
44: 
45: def update_config_section(section: str, values: dict, path: Optional[Path] = None) -> None:
46:     """Zapíše hodnoty do sekce config.yaml a zachová zbytek souboru včetně komentářů.
47: 
48:     Existující klíče sekce přepíše na místě (i s komentářem za hodnotou),
49:     chybějící klíče doplní na konec sekce, chybějící sekci přidá na konec
50:     souboru. Kdyby úprava textu nedala platný YAML se zapsanými hodnotami,
51:     soubor se uloží celý znovu (komentáře se pak ztratí).
52: 
53:     Parametry:
54:         section: název sekce na nejvyšší úrovni (např. "alpaca").
55:         values: klíče a hodnoty (řetězce/čísla) k zapsání.
56:         path: cesta ke konfiguraci (výchozí config.yaml v kořenu projektu).
57:     """
58:     path = path or CONFIG_FILE
59:     lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
60:     # JSON řetězec/číslo je platný YAML skalár (uvozovky ošetří i speciální znaky)
```

## tickview/config.py lines 190-277

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/config.py

```python
```

## tickview/__init__.py lines 1-3

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/__init__.py

```python
1: """TickView – burzovní a krypto grafy ve stylu TradingView."""
2: 
3: __version__ = "0.9.1"
```

## tools/python_supported.py lines 11-21

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tools/python_supported.py

```python
11: # která Python 3.14 nepodporuje. Horní mez zvednout, až pandas-ta pin uvolní
12: # (pip show pandas-ta); zároveň upravit seznamy kandidátů v run.sh
13: # a run-windows.bat a verze k automatické instalaci (PY_VERSION
14: # v run-windows.bat, PBS_PYTHON a PBS_RELEASE v run.sh).
15: MIN_PYTHON = (3, 12)
16: MAX_PYTHON_EXCLUSIVE = (3, 14)
17: 
18: sys.exit(0 if MIN_PYTHON <= sys.version_info[:2] < MAX_PYTHON_EXCLUSIVE else 1)
```

## run.sh lines 1-36

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/run.sh

```bash
1: #!/usr/bin/env bash
2: # Spuštění TickView na macOS/Linux: najde podporovaný Python (3.12–3.13), a když
3: # chybí, stáhne samostatný Python do složky projektu .python (bez administrátorských
4: # práv a bez Homebrew), připraví .venv, doinstaluje závislosti a předá případné
5: # parametry do main.py (např. ./run.sh --port 8090 --open).
6: 
7: set -euo pipefail
8: 
9: # Pracujeme vždy v kořenu projektu, i když skript spustíme odjinud
10: cd "$(dirname "$0")"
11: 
12: # Samostatný Python k automatické instalaci: sestavení python-build-standalone
13: # (Astral, používá ho i uv) – vydání a verze; při změně ověřit, že vydání
14: # obsahuje soubory cpython-<verze>+<vydání>-<platforma>-install_only.tar.gz
15: PBS_RELEASE="20261026"
16: PBS_PYTHON="3.13.18"
17: PBS_URL="https://github.com/astral-sh/python-build-standalone/releases/download/$PBS_RELEASE"
18: # Složka s Pythonem staženým tímto skriptem (necommituje se)
19: LOCAL_PYTHON=".python/bin/python3"
20: 
21: # Podporovanou verzi ověřuje tools/python_supported.py (tam je i rozsah verzí)
22: supported() {
23:     "$1" tools/python_supported.py >/dev/null 2>&1
24: }
25: 
26: # Najde podporovaný Python a vypíše jeho příkaz (nic = nenalezen); konkrétní
27: # verze mají přednost před python3, který může ukazovat na příliš novou verzi
28: find_python() {
29:     local candidate
30:     for candidate in python3.13 python3.12 python3 "$LOCAL_PYTHON"; do
31:         if command -v "$candidate" >/dev/null 2>&1 && supported "$candidate"; then
32:             echo "$candidate"
33:             return
34:         fi
35:     done
36: }
```

## run.sh lines 102-132

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/run.sh

```bash
102: # .venv s nepodporovaným Pythonem (např. 3.14, když je to výchozí python3,
103: # nebo po smazání .python) se vytvoří znovu
104: if [ -x .venv/bin/python ] && ! supported .venv/bin/python; then
105:     echo "Virtuální prostředí .venv má nepodporovanou verzi Pythonu, vytvářím ho znovu…"
106:     rm -rf .venv
107: fi
108: 
109: # Virtuální prostředí vytvoříme při prvním spuštění; bez vhodného Pythonu ho
110: # nejdřív nainstalujeme do .python
111: if [ ! -x .venv/bin/python ]; then
112:     python="$(find_python)"
113:     if [ -z "$python" ]; then
114:         echo "Nenašel jsem Python 3.12 nebo 3.13, instaluji Python $PBS_PYTHON jen pro tento projekt…"
115:         install_python || true
116:         python="$(find_python)"
117:     fi
118:     if [ -z "$python" ]; then
119:         echo "Python se nepodařilo nainstalovat automaticky."
120:         echo "macOS: brew install python@3.13, nebo instalátor z https://www.python.org/downloads/"
121:         echo "Linux: nainstalujte python3.13 nebo python3.12 (a balíček venv) z vaší distribuce."
122:         exit 1
123:     fi
124:     echo "Vytvářím virtuální prostředí .venv ($("$python" -V))…"
125:     "$python" -m venv .venv
126: fi
127: 
128: # Závislosti se doinstalují jen při změně requirements.txt (společné s run-windows.bat)
129: .venv/bin/python tools/ensure_requirements.py
130: 
131: # Spuštění aplikace; všechny argumenty skriptu jdou přímo do main.py
132: exec .venv/bin/python main.py "$@"
```

## run-windows.bat lines 1-56

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/run-windows.bat

```bat
1: @echo off
2: rem Spuštění TickView na Windows (dvojklik v Průzkumníku nebo z příkazové řádky):
3: rem najde Python 3.12–3.13 a když chybí, sám ho nainstaluje jen pro aktuálního
4: rem uživatele (winget, jinak instalátor z python.org), připraví .venv,
5: rem doinstaluje závislosti při změně requirements.txt a spustí aplikaci.
6: rem Bez parametrů rovnou otevře prohlížeč (--open), jinak parametry předá do
7: rem main.py (např. run-windows.bat --port 8090 --open).
8: 
9: setlocal
10: rem Výpisy s diakritikou – konzole v UTF-8
11: chcp 65001 >nul
12: 
13: rem Pracujeme vždy v kořenu projektu, i když skript spustíme odjinud
14: cd /d "%~dp0"
15: 
16: set "VENV_PYTHON=.venv\Scripts\python.exe"
17: rem Verze, která se nainstaluje, když žádný vhodný Python není (podporované 3.12–3.13);
18: rem balíček winget se odvodí z major.minor (3.13.12 → Python.Python.3.13)
19: set "PY_VERSION=3.13.12"
20: set "PY_WINGET_ID=Python.Python.%PY_VERSION:~0,4%"
21: 
22: rem Hotovou .venv s podporovaným Pythonem rovnou použijeme; s nepodporovaným
23: rem (např. 3.14) ji smažeme a vytvoříme znovu jako při prvním spuštění
24: if exist "%VENV_PYTHON%" (
25:     "%VENV_PYTHON%" tools\python_supported.py && goto :venv_ready
26:     echo Virtuální prostředí .venv má nepodporovanou verzi Pythonu, vytvářím ho znovu…
27:     rmdir /s /q .venv
28: )
29: 
30: rem Hledání Pythonu, případně automatická instalace (ta na konci hledá znovu)
31: call :find_python
32: if not defined PYTHON (
33:     echo Nenašel jsem Python 3.12 nebo 3.13, instaluji Python %PY_VERSION% jen pro tohoto uživatele…
34:     call :install_python
35: )
36: if not defined PYTHON (
37:     echo Python se nepodařilo nainstalovat automaticky.
38:     echo Nainstalujte ho z https://www.python.org/downloads/ a spusťte skript znovu.
39:     goto :fail
40: )
41: 
42: echo Vytvářím virtuální prostředí .venv…
43: %PYTHON% -m venv .venv || goto :fail
44: 
45: :venv_ready
46: rem Závislosti se doinstalují jen při změně requirements.txt (společné s run.sh)
47: "%VENV_PYTHON%" tools\ensure_requirements.py || goto :fail
48: 
49: rem Bez parametrů (typicky dvojklik) otevřeme rovnou prohlížeč, jinak parametry beze změny
50: if "%~1"=="" (
51:     "%VENV_PYTHON%" main.py --open
52: ) else (
53:     "%VENV_PYTHON%" main.py %*
54: )
55: if errorlevel 1 goto :fail
56: exit /b 0
```

## CLAUDE.md lines 1-26

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/CLAUDE.md

```
1: # Instrukce pro tento projekt
2: 
3: ## Dokumentace
4: 
5: - `README.md` průběžně aktualizuj: při každé změně, která mění chování aplikace, ovládání,
6:   zobrazení v grafu, nastavení, strategii, export, spuštění nebo strukturu
7:   projektu, uprav odpovídající část `README.md` ve stejném commitu.
8: - Před commitem zkontroluj, zda `README.md` odpovídá změnám v commitu; pokud úprava není
9:   potřeba (refaktoring, testy, kosmetika), README neměň.
10: - `README.md` má nejvýš 150 řádků: piš stručně a přehledně pro člověka, detaily
11:   nepiš. Když se nová informace nevejde, zkrať nebo slouč jinou část.
12: - Při větších změnách (např. nový zdroj dat) aktualizuj i web `index.html` a `en/index.html`.
13: - Seznam změn `CHANGELOG.md` (česky) a `CHANGELOG.en.md` (anglicky, obsah 1:1)
14:   zobrazuje aplikace v dialogu O aplikaci → Seznam změn. Každou změnu viditelnou
15:   pro uživatele zapiš stručně (jedna odrážka) do obou souborů pod aktuální verzi
16:   (`__version__` v `tickview/__init__.py`) ve stejném commitu.
17: 
18: ## Číslo verze
19: 
20: - Každý commit se změnou viditelnou pro uživatele zvyšuje číslo verze
21:   v `tickview/__init__.py` (`__version__`): oprava nebo drobná úprava = patch
22:   (0.1.0 → 0.1.1), nová funkce = minor (0.1.1 → 0.2.0). Commit bez viditelné
23:   změny (refaktoring, testy, dokumentace) verzi nemění.
24: - Nová verze = nová sekce `## <verze>` nahoře v obou changelozích (pod ní
25:   odrážky změn) a stejná hodnota `softwareVersion` v JSON-LD v `index.html`
26:   i `en/index.html`.
```

## README.md lines 34-35

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/README.md

```
34: - **Alerty** – na cenu, čáru kresby nebo signál indikátoru; Telegram, webhook,
35:   toast a zvuk; vyhodnocuje je server i bez otevřené stránky.
```

## README.md lines 44-68

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/README.md

```
44: ## Instalace a spuštění
45: 
46: Vyžadován Python 3.12 nebo 3.13 (3.14 zatím nepodporuje `numba` z `pandas-ta`).
47: 
48: Stažení bez gitu – macOS / Linux, resp. Windows 10/11:
49: 
50:     curl -L https://github.com/svopex/TickView/archive/refs/heads/main.tar.gz | tar xz
51:     curl.exe -L -o TickView.zip https://github.com/svopex/TickView/archive/refs/heads/main.zip && tar -xf TickView.zip
52: 
53: S gitem: `git clone https://github.com/svopex/TickView.git`. Aktualizace =
54: stejné příkazy znovu (nebo `git pull`); `data/` ani `config.yaml` se nepřepíšou.
55: 
56: - **macOS / Linux:** `./run.sh` – najde vhodný Python (chybí-li, stáhne ho do
57:   `.python/`), vytvoří `.venv`, doinstaluje závislosti a spustí aplikaci.
58: - **Windows:** dvojklik na `run-windows.bat` – navíc chybějící Python
59:   nainstaluje (bez administrátorských práv) a otevře prohlížeč.
60: - **Ručně:** `python3 -m venv .venv`, aktivace, `pip install -r requirements.txt`, `python main.py`.
61: 
62: Aplikace běží na http://localhost:8095. Parametry (předávají je i skripty): `--port 8090`,
63: `--open` (otevře prohlížeč), `--native` (nativní okno; na Linuxu GTK nebo Qt). Testy: `python -m unittest`.
64: 
65: Cache svíček, kresby, alerty a nastavení jsou v `data/tickview.db` (SQLite,
66: jinou složku určí `TICKVIEW_DATA_DIR`); symbol z cache se ukáže hned a nejnovější
67: svíčky se doplní ze zdroje. API klíče jsou v `config.yaml` (necommituje se, šablona
68: `config.example.yaml`); upravit je lze i v aplikaci přes ozubené kolečko → Settings.
```

## README.md lines 83-83

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/README.md

```
83: - **Yahoo** – zpoždění ~15 min, intraday historie ~60 dní; 1h z 15m, týdny a měsíce z denních svíček, chybné knoty zastřižené.
```
