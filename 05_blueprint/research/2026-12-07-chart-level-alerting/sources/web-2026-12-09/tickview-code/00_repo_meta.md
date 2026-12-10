# TickView repo metadata (GitHub API) and NiceGUI default host

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a
- Fetched: 2026-12-09 via gh api (read only)

## Commands and results

### gh api repos/svopex/TickView --jq {...}
```
{"created_at":"2026-11-15T22:12:27Z","default_branch":"main","full_name":"svopex/TickView","language":"Python","license":"Apache-2.0","open_issues_count":0,"pushed_at":"2026-12-07T21:33:08Z","size":6810,"stargazers_count":4}
```
### commit count (Link header last page with per_page=1)
```
rel=last page=134  (gh api 'repos/svopex/TickView/commits?per_page=1' -i)
commits per day (gh api .../commits --paginate --jq .commit.author.date[0:10] | sort | uniq -c):
2026-11-15:19 2026-11-16:1 2026-11-17:32 2026-11-18:13 2026-11-19:3 2026-11-20:9 2026-11-25:6 2026-11-26:6 2026-11-27:20 2026-11-30:7 2026-12-01:2 2026-12-02:8 2026-12-04:7 2026-12-07:1 
```
### contributors / releases / tags / issues
```
contributors:
svopex1	117
releases: 0  tags: 0  issues(all): 0
```
### file tree at SHA (paths excluding site/, locales, static assets)
```
.gitattributes
.gitignore
.nojekyll
632709df962ce1f96f4daba2fbbb760d.txt
CHANGELOG.en.md
CHANGELOG.md
CLAUDE.md
LICENSE
README.md
config.example.yaml
en/index.html
index.html
llms.txt
main.py
requirements.txt
run-windows.bat
run.sh
sitemap.xml
tests/__init__.py
tests/test_alerts.py
tests/test_cot.py
tests/test_ctrader.py
tests/test_i18n.py
tests/test_layouts.py
tests/test_logic.py
tests/test_replay.py
tests/test_scanner.py
tests/test_tpo.py
tests/test_volume.py
tickview/__init__.py
tickview/config.py
tickview/i18n.py
tickview/indicators/__init__.py
tickview/indicators/api.py
tickview/indicators/builtin.py
tickview/indicators/compute.py
tickview/indicators/cot.py
tickview/indicators/custom/__init__.py
tickview/indicators/custom/svopex_ttw/README.md
tickview/indicators/custom/svopex_ttw/__init__.py
tickview/indicators/custom/svopex_ttw/indicator.py
tickview/indicators/custom/svopex_ttw/pine/svopex_ttw_v9.pine
tickview/indicators/custom/svopex_ttw/tests/__init__.py
tickview/indicators/custom/svopex_ttw/tests/test_svopex_ttw.py
tickview/indicators/custom/svopex_ttw/tests/ttw_reference.py
tickview/indicators/registry.py
tickview/indicators/tpo.py
tickview/logic/__init__.py
tickview/logic/alerts.py
tickview/logic/cache.py
tickview/logic/cot.py
tickview/logic/indicator_templates.py
tickview/logic/layouts.py
tickview/logic/reminders.py
tickview/logic/replay.py
tickview/logic/saved_layouts.py
tickview/logic/scanner.py
tickview/logic/sessions.py
tickview/logic/styles.py
tickview/logic/volume.py
tickview/logic/watchlists.py
tickview/providers/__init__.py
tickview/providers/alpaca.py
tickview/providers/base.py
tickview/providers/binance.py
tickview/providers/ctrader.py
tickview/providers/ibkr.py
tickview/providers/ibkr_futures.py
tickview/providers/ibkr_stocks.py
tickview/providers/yahoo.py
tickview/services/__init__.py
tickview/services/alerts.py
tickview/services/cot.py
tickview/services/datafeeds.py
tickview/services/listeners.py
tickview/services/notify.py
tickview/services/reminders.py
tickview/services/replay.py
tickview/services/scanner.py
tickview/services/volume.py
tickview/ui/__init__.py
tickview/ui/about_dialog.py
tickview/ui/brush_fields.py
tickview/ui/channel_fields.py
tickview/ui/chart_pane.py
tickview/ui/color_button.js
tickview/ui/color_button.py
tickview/ui/dialog_preview.py
tickview/ui/fib_fields.py
tickview/ui/frvp_fields.py
tickview/ui/ibkr_data_dialog.py
tickview/ui/icons.py
tickview/ui/lightweight_chart.py
tickview/ui/main_window.py
tickview/ui/notify_fields.py
tickview/ui/param_form.py
tickview/ui/plot_style_button.js
tickview/ui/plot_style_button.py
tickview/ui/plot_style_fields.py
tickview/ui/reminders_dialog.py
tickview/ui/replay_panel.py
tickview/ui/templates.py
tickview/ui/visibility_fields.py
tickview/ui/welcome_dialog.py
tools/ensure_requirements.py
tools/i18n_check.py
tools/python_supported.py
```
### absence checks
```
gh api repos/svopex/TickView/git/trees/8056c2f193ebdfdf64c2223ac44e1ebc7756013a?recursive=1 --jq .tree[].path | grep -i 'docker|systemd|.service|.github|pyproject|setup.|Makefile|compose' -> no match (grep exit 1)
gh api repos/svopex/TickView/contents/.github -> HTTP 404 Not Found
```
### latest commit messages (first 12, Czech)
```
8056c2f193	2026-12-07T21:33:06Z	Zobrazuje štítky Long / Short position jen po najetí myší nebo při výběru jako v TradingView.
2f8fe7b6b7	2026-12-04T10:41:04Z	Přidává anotace ve skupině Text jako v TradingView (poznámka, cenová poznámka, špendlík, tabulka, bublina, komentář, cenový štítek, rozcestník, vlaječka).
85e84237dd	2026-12-04T09:25:01Z	Zvětšuje výběr emoji a upravuje vzhled Settings textu jako v TradingView (výchozí písmo 14, označený text, záložky s proužkem).
f6c0c2d99c	2026-12-04T09:15:48Z	Přidává psaní textu přímo v grafu a lupu s mínusem pro návrat do výchozího zobrazení, přesouvá koš na konec lišty a vystřeďuje emoji.
59bbb12475	2026-12-04T08:59:14Z	Přidává výběr emoji po kategoriích s velikostí měnitelnou tažením, krok zpět Cmd/Ctrl+Z, tlačítka Měřič a Přiblížit oblast, trvalý štětec a Settings nástroje v panelu oblíbených.
5922b5fc1b	2026-12-04T08:22:09Z	Vyhlazuje tah štětce a přidává jeho nastavení jako v TradingView (čára, šipky na koncích, pozadí, sekce Štětce).
21e8f57d6e	2026-12-04T08:10:46Z	Zrychluje výběr kreslicího nástroje: přepíná se hned v prohlížeči a kliknutí se při zaneprázdnění neztratí.
000793bed7	2026-12-04T08:02:45Z	Začíná kreslit už stiskem tlačítka myši: kresbu lze natáhnout tažením jako v TradingView.
3fe39f71cc	2026-12-02T23:28:18Z	Skládá týdenní a měsíční svíčky Yahoo z denních: mizí falešné čáry z chybných cen v týdnech se svátkem (např. VWRL.L).
a6d762d916	2026-12-02T23:10:34Z	Odděluje kresby mezi uloženými rozloženími: stejný symbol má v každém rozložení vlastní kresby.
3b34cd9b04	2026-12-02T23:05:27Z	Přidává u paralelního kanálu středovou čáru a nastavení jako v TradingView (úrovně, prodloužení, pozadí, Coordinates).
15c1a99a0c	2026-12-02T22:57:24Z	Opravuje chybné knoty týdenních svíček Yahoo (např. VWRL.L): týdny začínají v pondělí a chybné knoty se zastřihují filtrem.
```

## NiceGUI ui.run default host (zauberzeug/nicegui main, latest release tag v4.1.0 at fetch time)

URL: https://raw.githubusercontent.com/zauberzeug/nicegui/main/nicegui/ui_run.py (note: main branch, not the exact version pip would install under nicegui>=4,<5)

```
89: 
90:     :param root: root page function (*added in version 3.0.0*)
91:     :param host: start server with this host (defaults to ``'127.0.0.1'`` in native mode, otherwise ``'0.0.0.0'``)
92:     :param port: use this port (default: 8080 in normal mode, and an automatically determined open port in native mode)
236:     if native:
237:         show = False
238:         host = host or '127.0.0.1'
239:         port = port or native_module.find_open_port(host=host)
240:         width, height = window_size or (800, 600)
241:         native_host = helpers.loopback_host(host)
242:         if reload:
243:             shutdown_event = native_module.native.SPAWN_CONTEXT.Event()
244:         native_favicon = str(Path(favicon).resolve()) if favicon and helpers.is_file(favicon) else None
245:         native_module.activate(protocol, native_host, port, title, width, height, fullscreen, frameless,
246:                                shutdown_event, native_favicon)
247:     else:
248:         port = port or 8080
249:         host = host or '0.0.0.0'
250: 
```
