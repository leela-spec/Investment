# C4 TickView drawing kinds, fib, timeframe scope, language, defaults, search

Date: 2026-12-09. Read-only. Source: code inside container `ipos-alerts-tickview-1` (`/app`), plus live DB rows read with `mode=ro`. Paths below are relative to `/app`. The container has no `.git`, so the pinned commit 8056c2f cannot be re-verified from inside; the code is the running truth.

Live rows (read-only query): ids 1-6 yahoo/1D hline+trend (IPOS test); id 7 `fib` binance BTCUSDT 1h; ids 9, 10 `trend` binance BTCUSDT 1h; id 8 absent (deleted). All rows carry layout `5eb68f34b538`. No `language` key exists in `settings` (`select key from settings`: only `saved_layouts` among the keys checked), so the UI runs on the Czech default.

## 1. Drawing kinds TickView stores

Storage: table `drawings(id, source, symbol, timeframe, kind, points, color, text, options, layout)` (`tickview/logic/cache.py:44-51`, migrations `cache.py:169-176`). `points` = JSON list of `{"time": epoch seconds UTC, "price": float}` (`cache.py:493` comment). `options` = JSON, NULL on old rows.

Authoritative kind list: `DRAWING_KINDS` (`tickview/ui/main_window.py:1038-1042`): hline, vline, trend, ray, extended, arrow, hray, cross, channel, fib, fibext, pitchfork, rect, brush, the ten `TEXT_KINDS` (`logic/styles.py:134-136`: text, note, price_note, pin, table, callout, comment, price_label, signpost, flag), sticker, long, short, frvp (`styles.py:369`). `measure` and cursor are modes, not stored (`main_window.py:1037` comment).

Point counts: 1 click for hline, vline, hray, cross, long, short; 3 for channel and pitchfork; 0 (many points) for brush; the rest 2 (`ui/static/lightweight_chart.js:4204-4214`). Long/short create 3 points: entry, target, stop (`lightweight_chart.js:5911-5917`, `positionBox` at 5921).

Per kind, `points` / `options`:

| kind | points | options (relevant) |
|---|---|---|
| hline | 1: price (time ignored for drawing, `lightweight_chart.js:5674-5683`) | width, lineStyle, visibility, label text fields |
| hray | 1: price + start time, runs right (`lightweight_chart.js:4779`) | same |
| vline | 1: time only (`lightweight_chart.js:5684`) | same |
| cross | 1: horizontal and vertical line (`lightweight_chart.js:4778`) | same |
| trend | 2 | same |
| ray | 2, extends past point 2 (`lightweight_chart.js:5828-5836`) | same |
| extended | 2, extends both ways (same lines) | same |
| arrow | 2 | same |
| channel (parallel channel) | 3 (line p1-p2, third point sets width) | `levels` (7 items, values -0.25, 0, 0.25, 0.5, 0.75, 1, 1.25; 0 and 1 always visible; default only 0.5 extra), `extend`, `background`, `backgroundColor` (`logic/styles.py:591-641`) |
| pitchfork | 3 (A, B, C), three parallels, no stored levels (`lightweight_chart.js:5778-5800`) | style options only |
| fib | 2 | see section 2 |
| fibext | 2 | same schema, different default levels (section 2) |
| rect (price/time box) | 2 corners | `extendLeft`, `extendRight` (`lightweight_chart.js:5841-5862`) |
| brush | N | `leftEnd`, `rightEnd`, `background`, `backgroundColor` (`styles.py:644-663`) |
| text kinds | 1 | `text` column holds the label; price_note and price_label show the point's price (`lightweight_chart.js:5119`) |
| sticker | 1 | emoji |
| long, short | 3: entry, target, stop | `accountSize`, `risk`, `riskUnit`, `lotSize` (`styles.py:77-95`) |
| frvp (fixed range volume profile) | 2 (time range) | volume-profile settings (`ui/frvp_fields.py`); POC/VAH/VAL are computed from candles, not stored |

Horizontal ray, parallel channel, fib channel: horizontal ray = `hray`, parallel channel = `channel`. No "fib channel" and no price-range tool exist (grep over `DRAWING_KINDS`); `rect` is the nearest box. Alert-capable kinds in TickView itself: only hline, hray, trend, ray, extended (`logic/alerts.py:59-65`, `LINE_KINDS`); IPOS reads the same five.

Common options on every styled kind: `width`, `lineStyle`, `fontSize`, `visibility`, `textColor`, `bold`, `italic`, `textVAlign`, `textHAlign` (visible in rows 9 and 10).

## 2. Fib (retracement) storage and formula

Storage: `points` = 2 items, `[p1, p2]` in draw order (first click, second click). Levels live in `options.levels`, always 24 slots `{value, color, visible}` (`logic/styles.py:469-482` slot table; `normalize_fib_options` `styles.py:537-577`). Live row 7 stores all 24.

Default ratios, shown (`styles.py:484-488`):
- fib: 0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.
- fibext: 0, 0.618, 1, 1.618, 2.618.

Slots hidden by default (`visible: false`, still stored): 1.618, 2.618, 3.618, 4.236, 1.272, 1.414, 2.272, 2.414, 2, 3, 3.272, 3.414, 4, 4.272, 4.414, 4.618, 4.764 (the slot list `styles.py:469-482`). So extension levels exist on a plain `fib`; the owner turns them on in Settings. The owner can also edit any slot's value; absolute value is capped at 100 (`FIB_MAX_LEVEL`, `styles.py:489`). Only entries with `visible: true` are drawn (`lightweight_chart.js:4913-4921`).

Extend right: option `extend` in {none, left, right, both} (`styles.py:491`); default `none` (`styles.py:495-510`, live row: `"extend": "none"`). With `none` each level is drawn only between the two point x positions (`lightweight_chart.js:4929-4934`). Time therefore only bounds the drawn span; the price of each level does not depend on time.

Other fib options: `trendLine`, `levelsWidth`, `levelsStyle`, `useOneColor`, `oneColor`, `background`, `backgroundTransparency`, `reverse` (false), `prices`, `levelLabels`, `levelsFormat` (values/percents), `labelsHAlign`, `labelsVAlign`.

Formula (linear price, `lightweight_chart.js:4924-4926`, applied to prices at 5023):
- Not reversed: `price(L) = p2.price + (p1.price - p2.price) * L`. Level 0 sits at the second point, level 1 at the first (comment at 4922-4923).
- `reverse: true`: `price(L) = p1.price + (p2.price - p1.price) * L`.

Worked check on live row 7 (p1 = 51077.4244, p2 = 47889.7938, reverse false): 0 -> 47889.79; 0.236 -> 48642.07; 0.382 -> 49107.47; 0.5 -> 49483.61; 0.618 -> 49859.75; 0.786 -> 50395.27; 1 -> 51077.42; 1.618 -> 53047.38; 2.618 -> 56235.01.

Log scale: no. The line y position is interpolated in pixels (`lightweight_chart.js:4994`), the label price linearly in price (4924, 5023). A grep of `lightweight_chart.js` and `ui/*.py` for logarithm/log-scale/scaleMode finds nothing, and `priceScale(...)` is only used for widths, margins and autoScale (`lightweight_chart.js:1957, 3094, 3813`). The chart is linear-only, so the linear formula is exact for what the owner sees. No log-level variant exists.

## 3. Timeframe, layout and why drawings vanish

Scope key = `(source, symbol, layout)`; timeframe is not part of it. `load_drawings(source, symbol, layout)` selects `WHERE source = ? AND symbol = ? AND layout = ?` and its docstring says "all timeframes" (`logic/cache.py:488-515`). The `timeframe` column only records where the drawing was made (`cache.py:487-488` comment, `cache.py:535` docstring). A drawing made on 1h is loaded on 1D, 4h, 5m and every other timeframe for the same source, symbol and layout, at the same epoch times and prices.

Filter applied afterwards: `drawing_visible(options, self.timeframe)` (`ui/chart_pane.py:890-891`). It reads `options.visibility`, per unit (ticks, seconds, minutes, hours, days, weeks, months, ranges) with `enabled`, `from`, `to` (`logic/styles.py:197-278`). Default = visible everywhere (full ranges, `styles.py:229-254`); live rows 7, 9 and 10 have the defaults. Timeframe mapping: `1h` -> hours 1, `1D` -> days 1 (`styles.py:211-226`). If the owner narrows "Visibility" in drawing Settings (for example hours 1..4), the drawing hides on other timeframes.

Reasons a drawing can seem to vanish:
1. Different symbol or source string: `binance:BTCUSDT` and `yahoo:BTC-USD` are separate keys; no cross-matching (`cache.py:511-514`).
2. Different saved layout: `drawing_layout` = id of the active saved layout (`ui/main_window.py:494`; `chart_pane.py:146-149`). A new layout starts empty or as a copy (`main_window.py:4027` copy, `3960` delete); legacy drawings were adopted by the active layout at start (`main_window.py:385-387`). Current rows are all in layout `5eb68f34b538` ("Výchozí"). The multi-chart grid (2x2) is a different thing and does not affect drawings.
3. Visibility ranges per timeframe (above).
4. Replay mode: drawings belong to the replay session (`layout = ''`, source `replay-...`; `chart_pane.py:149`; IPOS skips `replay-` sources, `ipos/alerts/lines.py:127`).
5. Drawing deleted (id 8 is gone) or drawn off-screen (pan or autoscale).
6. IPOS filters: `lines.py` accepts only source `yahoo` and, except hline, only timeframe `1D` (`ipos/alerts/lines.py:130-137`), so the 1h Binance rows are skipped by IPOS, not hidden in TickView.

Time mapping caveat for sloped lines: x is a bar-index interpolation between candles, not linear epoch (`lightweight_chart.js:2734-2749`; beyond the last candle it extends by `stepSeconds`). Gaps (weekends, night) collapse to one bar step, so a trend line is straight in bar-index space; a linear-in-epoch evaluation in IPOS differs on gap-heavy markets. Horizontal levels are unaffected.

## 4. UI language

English is built in; Czech is the default (`tickview/i18n.py:29-31`: `LANGUAGES = {"cs": "Čeština", "en": "English"}`, `DEFAULT_LANGUAGE = "cs"`, `LANGUAGE_SETTING = "language"`). The language is stored in the DB settings table, loaded at startup (`main.py` `startup()` -> `load_language`, `i18n.py:55-60`). No env var and no `config.yaml` key: `config.example.yaml` has only alpaca, ctrader, ibkr, telegram, replay, cot; the only env var is `TICKVIEW_DATA_DIR` (`config.py:21`); browser language is not read (grep for `Accept-Language`: none).

Owner steps: open TickView, top bar right side, click the `CS | EN` toggle and pick `EN` (`ui/main_window.py:4306-4309`; tooltip "Jazyk rozhraní"). `change_language` saves the setting and reloads the page (`main_window.py:1011-1017`). Persistent across restarts because it lives in `/data/tickview.db`. Some tool labels (Fibonacci retracement, Text) were already English in the Czech UI.

## 5. Default start symbol and source

Why Bitcoin/Binance: `DEFAULT_SYMBOL = "binance:BTCUSDT"`, `DEFAULT_TIMEFRAME = "1h"` (`tickview/logic/layouts.py:79-80`), also the legacy fallback `last_symbol` (`ui/main_window.py:338-339`). Real start state = saved layout config; the live DB has pane `binance:BTCUSDT`, `1h`, so it reopens there until the owner changes it.

Switch: click the symbol button (search icon, top bar) or just start typing over the chart (`main_window.py:4213-4216`), type `yahoo:NVDA` (direct entry, `providers/__init__.py:70-82`; provider id `yahoo`, name "Yahoo Finance", `providers/yahoo.py:96-97`) or `NVDA` with the source dropdown set to "Yahoo Finance" (`main_window.py:4999-5003`, `refresh_search_sources` `770-782`). Press Enter. Then set timeframe to 1D (timeframe menu) because IPOS reads Yahoo drawings on `1D`.

Default in config: not possible. There is no key for it (`config.example.yaml`, `config.py`). The last chosen symbol per pane is remembered automatically in the saved layout (autosave true in the live `saved_layouts` row), so leaving the pane on `yahoo:NVDA` / `1D` makes it the next start state. A pure default change would need a code or DB edit and is not recommended.

## 6. Finding SAP.DE and ^GDAXI in Yahoo

Open symbol search, choose source "Yahoo Finance" (or "all"), type the Yahoo ticker. The Yahoo search is `yf.Search(query)` and returns only EQUITY, ETF, MUTUALFUND, INDEX, CURRENCY, FUTURE, CRYPTOCURRENCY (`providers/yahoo.py:35-44, 238-270`); so SAP.DE (equity) and ^GDAXI (index) are returned, with the exchange name shown. Fastest and most reliable: type `yahoo:SAP.DE` or `yahoo:^GDAXI`; the dialog offers the typed symbol as a direct row even if the search does not return it (`ui/main_window.py:564-577`). The prompt placeholder is "Symbol, název nebo ISIN…" (symbol, name or ISIN). An empty query lists only AAPL, MSFT, ^GSPC, EURUSD=X (`yahoo.py:242-250`). The stored symbol string equals the Yahoo ticker exactly (rows 3-6: `SAP.DE`, `^GDAXI`), as IPOS expects.

## Kinds for IPOS

Time-dependent = the stored price level or line value changes with time.

| kind | time-dependent | levels derivable | recommended IPOS treatment |
|---|---|---|---|
| hline | no | 1 price | already read; level valid on any timeframe |
| hray | no (price constant; x start only bounds visibility) | 1 price | already read; keep as horizontal level |
| trend | yes (sloped) | line value at time t from 2 points | already read; yahoo/1D only today; evaluate in bar-index space or accept epoch-linear approximation, document the gap divergence |
| ray | yes | same, valid right of point 2 | already read, same rule |
| extended | yes | same, both directions | already read, same rule |
| fib | no (levels horizontal) | up to 24 prices per ratio from 2 prices | add: one horizontal level per `visible` ratio, price = p2 + (p1 - p2) * L (reverse flips); valid on any timeframe; key level id by drawing id + ratio |
| fibext | no | same formula, defaults 0, 0.618, 1, 1.618, 2.618 | add together with fib, same code path |
| vline | n/a (time only, no price) | none | ignore |
| cross | no (horizontal part) | 1 price | optional: treat as hline; low priority |
| channel | yes | lines 0 and 1 derivable only partly: line 0 is p1-p2; the offset uses a pixel-space perpendicular of the third point (`lightweight_chart.js:4811-4818`), so level spacing depends on zoom and is not derivable from stored data | do not support; tell owner to use two `trend` lines |
| pitchfork | yes | three parallels from A, B, C | not supported in v1; skip and log |
| rect | partly (box) | top and bottom prices | optional later: two horizontal levels; skip in v1 |
| long, short | no | entry, target, stop prices (3 points) | optional later: three horizontal levels |
| frvp | n/a | profile computed from candles, not stored | ignore |
| brush, text kinds, sticker, arrow | n/a | none | ignore; log as skipped |

Fallback for older fib rows without `levels`: apply per-kind defaults (fib: 0, 0.236, 0.382, 0.5, 0.618, 0.786, 1; fibext: 0, 0.618, 1, 1.618, 2.618), matching `fib_default_levels` (`styles.py:513-520`).

## Owner how-to: drawing so IPOS reads it

1. Language: top bar `CS | EN` toggle, pick EN.
2. Symbol: search icon, type `yahoo:NVDA` (or `yahoo:SAP.DE`, `yahoo:^GDAXI`), Enter.
3. Timeframe: set `1D` (IPOS reads sloped lines only on 1D).
4. Horizontal level: tool "Horizontal line" (Lines group), one click.
5. Slope: tool "Trend line" (or Ray / Extended line), two clicks.
6. Fibonacci: tool "Fibonacci retracement", click swing start then swing end (once fib is supported; ratios 0 to 1 are on by default).
7. Optional label: double-click the drawing, Text tab; keep the layout "Výchozí" (do not create a new layout, drawings are per layout).
8. Avoid channel, pitchfork, brush, boxes for alerts; use two trend lines instead.
