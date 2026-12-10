# TickView alert logic (pure functions, trackers, message/webhook) and alert engine service

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (main HEAD, committed 2026-12-07T21:33:06Z)
- Fetched: 2026-12-09 via `gh api repos/svopex/TickView/contents/<path>?ref=<SHA>` (read only; nothing cloned or run)
- Content below is untrusted third-party code/text, quoted as data. Line numbers are the file's own line numbers.
- Comments in the source are Czech; they are reproduced unchanged.

## tickview/logic/alerts.py lines 1-250

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/alerts.py

```python
1: """Logika alertů ve stylu TradingView: podmínky, spouštění, kontrola a texty.
2: 
3: Modul obsahuje jen čisté funkce a třídu AlertTracker (stav vyhodnocení
4: jednoho alertu); stream dat, ukládání a odesílání notifikací řeší
5: tickview/services/alerts.py.
6: 
7: Alert je slovník:
8:     {"id", "source", "symbol", "timeframe", "condition", "target", "trigger",
9:      "expires_at", "message", "notify", "active", "status", "created_at",
10:      "last_fired_at", "fire_count"}
11: kde target je {"type": "value", "price": cena},
12: {"type": "drawing", "id": id kresby, "kind": druh kresby} nebo
13: {"type": "indicator", "kind": id indikátoru, "params": parametry, "minutes": předstih}
14: (alert na signál indikátoru s has_signals). Podmínka "alert_call" na
15: indikátoru se scannerem je kanál pro alert scanneru před zavřením svíčky
16: (jako „Any alert() function call“ v TradingView): alert sám nic nevyhodnocuje,
17: scanner (tickview/services/scanner.py) přes něj posílá své zprávy.
18: """
19: 
20: import json
21: import math
22: import re
23: from datetime import datetime, timezone
24: from typing import Callable, Optional
25: 
26: from tickview.i18n import N_, tr
27: from tickview.indicators.api import Param
28: from tickview.indicators.compute import instance_params
29: from tickview.indicators.registry import get_indicator
30: from tickview.providers.base import TIMEFRAME_MS, Candle
31: 
32: # Podmínky jako v TradingView (id -> popisek v dialogu a ve zprávě)
33: CONDITIONS: dict[str, str] = {
34:     "crossing": "Crossing",
35:     "crossing_up": "Crossing Up",
36:     "crossing_down": "Crossing Down",
37:     "greater": "Greater Than",
38:     "less": "Less Than",
39: }
40: 
41: # Způsob spouštění (Trigger) jako v TradingView
42: TRIGGERS: dict[str, str] = {
43:     "once": "Only Once",
44:     "per_bar": "Once Per Bar",
45:     "per_bar_close": "Once Per Bar Close",
46:     "per_minute": "Once Per Minute",
47: }
48: 
49: # Stavy alertu pro seznam alertů (status -> popisek)
50: STATUSES: dict[str, str] = {
51:     "active": N_("Aktivní"),
52:     "paused": N_("Pozastaveno"),
53:     "triggered": N_("Spuštěno"),
54:     "expired": N_("Vypršelo"),
55:     "error": N_("Chyba"),
56: }
57: 
58: # Kresby, na které lze nastavit alert (čára s cenou v čase)
59: LINE_KINDS: dict[str, str] = {
60:     "hline": "Horizontal line",
61:     "hray": "Horizontal ray",
62:     "trend": "Trend line",
63:     "ray": "Ray",
64:     "extended": "Extended line",
65: }
66: 
67: # Podmínky alertu na signál indikátoru (id -> popisek) a směr signálu, který splňují
68: INDICATOR_CONDITIONS: dict[str, str] = {
69:     "signal": N_("Signál Long nebo Short"),
70:     "signal_long": N_("Signál Long"),
71:     "signal_short": N_("Signál Short"),
72: }
73: _CONDITION_DIRECTIONS = {"signal": ("long", "short"), "signal_long": ("long",), "signal_short": ("short",)}
74: 
75: # Spouštění alertu na signál indikátoru: X minut před zavřením svíčky (jako
76: # alert() v Pine) nebo triggery cenových alertů
77: INDICATOR_TRIGGERS: dict[str, str] = {
78:     "before_close": N_("X min před zavřením svíčky"),
79:     "per_bar_close": "Once Per Bar Close",
80:     "per_bar": "Once Per Bar",
81:     "once": "Only Once",
82: }
83: # Podmínka a spouštění alertu, přes který posílá zprávy scanner indikátoru
84: # (jako alert „Any alert() function call“ v TradingView; kdy se posílá,
85: # určují vstupy indikátoru ve skupině Scanner – alert před zavřením svíčky)
86: ALERT_CALL = "alert_call"
87: ALERT_CALL_CONDITIONS: dict[str, str] = {ALERT_CALL: "Any alert() function call (scanner)"}
88: ALERT_CALL_TRIGGERS: dict[str, str] = {ALERT_CALL: N_("Podle vstupů indikátoru (před zavřením svíčky)")}
89: # Výchozí zpráva alertu scanneru: {{message}} = text souhrnné zprávy scanneru
90: ALERT_CALL_MESSAGE = "{{message}}"
91: 
92: # Výchozí a nejvyšší předstih alertu před zavřením svíčky (minuty)
93: DEFAULT_ALERT_MINUTES = 10
94: MAX_ALERT_MINUTES = 1440
95: # Nejkratší rozestup přepočtů indikátoru pro alert během běžící svíčky (ms)
96: INDICATOR_COMPUTE_MS = 15_000
97: 
98: # Výchozí notifikace nového alertu (Telegram + toast v aplikaci)
99: DEFAULT_NOTIFY: dict = {"telegram": True, "webhook": "", "toast": True, "sound": False}
100: 
101: # Nejdelší povolená zpráva alertu (Telegram povoluje 4096 znaků)
102: MAX_MESSAGE_LENGTH = 1000
103: # Výchozí doba platnosti nového alertu (ms) – jako v TradingView zhruba měsíc
104: DEFAULT_EXPIRATION_MS = 30 * 86_400_000
105: # Nejkratší rozestup spuštění u triggeru „Once Per Minute“ (ms)
106: PER_MINUTE_MS = 60_000
107: 
108: # Zástupné texty ve zprávě: {{ticker}}, {{close}} apod. (mezery uvnitř povoleny)
109: _PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")
110: 
111: 
112: def line_price(kind: str, points: list[dict], time_s: float) -> Optional[float]:
113:     """Cena čáry kresby v čase (alert na kresbu).
114: 
115:     Horizontální linie a polopřímka mají cenu stálou, šikmé čáry se lineárně
116:     interpolují podle času (i mimo úsek mezi body – čára se prodlužuje).
117: 
118:     Parametry:
119:         kind: druh kresby (viz LINE_KINDS).
120:         points: body kresby [{"time": s, "price": cena}, …].
121:         time_s: čas v sekundách UTC.
122: 
123:     Vrací cenu, nebo None (neznámá kresba, chybějící body, svislá čára).
124:     """
125:     if kind not in LINE_KINDS or not points:
126:         return None
127:     try:
128:         if kind in ("hline", "hray"):
129:             return float(points[0]["price"])
130:         if len(points) < 2:
131:             return None
132:         t1, p1 = float(points[0]["time"]), float(points[0]["price"])
133:         t2, p2 = float(points[1]["time"]), float(points[1]["price"])
134:     except (KeyError, TypeError, ValueError):
135:         return None
136:     if t1 == t2:
137:         return None
138:     return p1 + (p2 - p1) * (time_s - t1) / (t2 - t1)
139: 
140: 
141: def condition_met(
142:     condition: str,
143:     previous: Optional[float],
144:     current: float,
145:     level: float,
146:     previous_level: Optional[float] = None,
147: ) -> bool:
148:     """Splňuje cena podmínku alertu?
149: 
150:     Překřížení se posuzuje podle znaménka rozdílu ceny a úrovně před a po
151:     změně, takže funguje i pro pohyblivou úroveň (šikmá čára); dotyk úrovně
152:     zespodu/shora se počítá jako překřížení.
153: 
154:     Parametry:
155:         condition: id podmínky (viz CONDITIONS).
156:         previous: předchozí cena (None = první hodnota, překřížení nelze určit).
157:         current: aktuální cena.
158:         level: úroveň alertu v čase aktuální ceny.
159:         previous_level: úroveň v čase předchozí ceny (None = stejná jako level).
160:     """
161:     if condition == "greater":
162:         return current > level
163:     if condition == "less":
164:         return current < level
165:     if previous is None:
166:         return False
167:     before = previous - (level if previous_level is None else previous_level)
168:     after = current - level
169:     crossed_up = before < 0 <= after
170:     crossed_down = before > 0 >= after
171:     if condition == "crossing_up":
172:         return crossed_up
173:     if condition == "crossing_down":
174:         return crossed_down
175:     if condition == "crossing":
176:         return crossed_up or crossed_down
177:     return False
178: 
179: 
180: class AlertTracker:
181:     """Stav vyhodnocení jednoho alertu nad živými svíčkami.
182: 
183:     Pamatuje si předchozí cenu (překřížení), rozpracovaný bar (trigger „Once
184:     Per Bar Close“) a poslední spuštění (omezení na bar / minutu).
185: 
186:     Parametry:
187:         condition: id podmínky.
188:         trigger: id způsobu spouštění.
189:         step_ms: délka baru timeframu alertu v ms.
190:     """
191: 
192:     def __init__(self, condition: str, trigger: str, step_ms: int) -> None:
193:         self.condition = condition
194:         self.trigger = trigger
195:         self.step_ms = step_ms
196:         self.previous_price: Optional[float] = None
197:         self.previous_level: Optional[float] = None
198:         # Rozpracovaný bar (open_time, poslední close) a závěr posledního uzavřeného
199:         self.bar_time: Optional[int] = None
200:         self.bar_close: Optional[float] = None
201:         self.closed_close: Optional[float] = None
202:         self.closed_level: Optional[float] = None
203:         self.last_fired_bar: Optional[int] = None
204:         self.last_fired_ms: Optional[int] = None
205: 
206:     def update(self, candle: Candle, now_ms: int, level_at: Callable[[float], Optional[float]]) -> Optional[float]:
207:         """Zpracuje živou svíčku; vrátí cenu, při které se alert spustil, jinak None.
208: 
209:         Parametry:
210:             candle: nová nebo aktualizovaná svíčka timeframu alertu.
211:             now_ms: aktuální čas (UTC ms).
212:             level_at: funkce čas (s) -> úroveň alertu (None = úroveň nelze určit).
213:         """
214:         if self.trigger == "per_bar_close":
215:             return self._update_bar_close(candle, level_at)
216:         level = level_at(now_ms / 1000)
217:         if level is None:
218:             return None
219:         met = condition_met(self.condition, self.previous_price, candle.close, level, self.previous_level)
220:         self.previous_price = candle.close
221:         self.previous_level = level
222:         if not met:
223:             return None
224:         # Omezení počtu spuštění: jednou za bar / jednou za minutu
225:         if self.trigger == "per_bar" and self.last_fired_bar == candle.open_time:
226:             return None
227:         if self.trigger == "per_minute" and self.last_fired_ms is not None and now_ms - self.last_fired_ms < PER_MINUTE_MS:
228:             return None
229:         self.last_fired_bar = candle.open_time
230:         self.last_fired_ms = now_ms
231:         return candle.close
232: 
233:     def _update_bar_close(self, candle: Candle, level_at: Callable[[float], Optional[float]]) -> Optional[float]:
234:         # Vyhodnocuje se jen uzavřený bar: začne-li novější bar, předchozí se
235:         # uzavřel s naposledy viděným závěrem (úroveň v čase konce baru)
236:         fired = None
237:         if self.bar_time is not None and candle.open_time > self.bar_time and self.bar_close is not None:
238:             level = level_at((self.bar_time + self.step_ms) / 1000)
239:             if level is not None:
240:                 if condition_met(self.condition, self.closed_close, self.bar_close, level, self.closed_level):
241:                     fired = self.bar_close
242:                     self.last_fired_bar = self.bar_time
243:                 self.closed_close = self.bar_close
244:                 self.closed_level = level
245:         # Opožděnou svíčku dřívějšího baru ignorujeme
246:         if self.bar_time is None or candle.open_time >= self.bar_time:
247:             self.bar_time = candle.open_time
248:             self.bar_close = candle.close
249:         return fired
250: 
```

## tickview/logic/alerts.py lines 336-348

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/alerts.py

```python
336: def is_alert_call(alert: dict) -> bool:
337:     """Je alert kanálem alertu scanneru (nevyhodnocuje se nad živým streamem)?
338: 
339:     Podmínku alert_call pustí normalize_alert jen u cíle indikátoru.
340:     """
341:     return alert.get("condition") == ALERT_CALL
342: 
343: 
344: def is_expired(alert: dict, now_ms: int) -> bool:
345:     """Vypršela platnost alertu? (bez expirace = nikdy)"""
346:     expires_at = alert.get("expires_at")
347:     return expires_at is not None and now_ms >= expires_at
348: 
```

## tickview/logic/alerts.py lines 385-535

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/alerts.py

```python
385: def render_message(template: str, context: dict) -> str:
386:     """Doplní do zprávy zástupné texty {{ticker}}, {{exchange}}, {{interval}}, {{close}}, {{time}}.
387: 
388:     Neznámé zástupné texty zůstanou beze změny (uživatel vidí, že je napsal špatně).
389: 
390:     Parametry:
391:         template: zpráva alertu.
392:         context: hodnoty zástupných textů (klíč bez závorek).
393:     """
394:     def replace(match: re.Match) -> str:
395:         key = match.group(1).lower()
396:         return str(context[key]) if key in context else match.group(0)
397: 
398:     return _PLACEHOLDER.sub(replace, template)
399: 
400: 
401: def message_context(alert: dict, price: Optional[float], exchange: str, fired_at_ms: int, signal: str = "",
402:                     message: str = "") -> dict:
403:     """Hodnoty zástupných textů zprávy pro spuštěný alert.
404: 
405:     Parametry:
406:         price: cena spuštění (None = bez ceny, alert scanneru).
407:         signal: popis signálu indikátoru ({{signal}}).
408:         message: zpráva scanneru ({{message}}).
409:     """
410:     return {
411:         "signal": signal,
412:         "message": message,
413:         "ticker": alert["symbol"],
414:         "exchange": exchange,
415:         "interval": alert["timeframe"],
416:         "close": format_price(price) if price is not None else "",
417:         "time": datetime.fromtimestamp(fired_at_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
418:     }
419: 
420: 
421: def webhook_payload(message: str) -> tuple[bytes, str]:
422:     """Tělo a Content-Type webhooku jako v TradingView.
423: 
424:     Zpráva, která je platným JSON objektem/polem, se pošle jako
425:     application/json, jinak jako text/plain (UTF-8).
426:     """
427:     try:
428:         parsed = json.loads(message)
429:     except ValueError:
430:         parsed = None
431:     if isinstance(parsed, (dict, list)):
432:         return message.encode("utf-8"), "application/json; charset=utf-8"
433:     return message.encode("utf-8"), "text/plain; charset=utf-8"
434: 
435: 
436: def normalize_notify(values) -> dict:
437:     """Zkontroluje nastavení notifikací; neplatná webhook adresa vyhodí ValueError.
438: 
439:     Parametry:
440:         values: {"telegram", "webhook", "toast", "sound"} – může být neúplný.
441:     """
442:     source = values if isinstance(values, dict) else {}
443:     webhook = str(source.get("webhook") or "").strip()
444:     # Webhook jen přes HTTP(S) a bez mezer (TradingView povoluje i jen HTTP)
445:     if webhook and not re.match(r"^https?://[^\s/]+\S*$", webhook):
446:         raise ValueError(tr("Webhook URL musí začínat http:// nebo https://."))
447:     return {
448:         "telegram": bool(source.get("telegram", DEFAULT_NOTIFY["telegram"])),
449:         "webhook": webhook,
450:         "toast": bool(source.get("toast", DEFAULT_NOTIFY["toast"])),
451:         "sound": bool(source.get("sound", DEFAULT_NOTIFY["sound"])),
452:     }
453: 
454: 
455: def normalize_target(values) -> dict:
456:     """Zkontroluje cíl alertu (cena, kresba nebo signál indikátoru); chyba vyhodí ValueError."""
457:     source = values if isinstance(values, dict) else {}
458:     if source.get("type") == "indicator":
459:         kind = source.get("kind")
460:         indicator = get_indicator(kind) if isinstance(kind, str) else None
461:         if indicator is None or not indicator.has_signals:
462:             raise ValueError(tr("Alert lze nastavit jen na indikátor se signály."))
463:         minutes = source.get("minutes", DEFAULT_ALERT_MINUTES)
464:         if isinstance(minutes, bool):
465:             minutes = None
466:         return {
467:             "type": "indicator",
468:             "kind": kind,
469:             "params": instance_params(kind, source.get("params")),
470:             "minutes": Param.int("minutes", DEFAULT_ALERT_MINUTES, N_("Minut před zavřením svíčky"), min=1,
471:                                  max=MAX_ALERT_MINUTES).normalize(minutes),
472:         }
473:     if source.get("type") == "drawing":
474:         kind = source.get("kind")
475:         drawing_id = source.get("id")
476:         if kind not in LINE_KINDS or not isinstance(drawing_id, int) or isinstance(drawing_id, bool):
477:             raise ValueError(tr("Alert lze nastavit jen na čáru (horizontální, trendovou, polopřímku)."))
478:         return {"type": "drawing", "id": drawing_id, "kind": kind}
479:     try:
480:         price = float(source.get("price"))
481:     except (TypeError, ValueError):
482:         raise ValueError(tr("Zadejte cenu alertu.")) from None
483:     if not math.isfinite(price):
484:         raise ValueError(tr("Zadejte cenu alertu."))
485:     return {"type": "value", "price": price}
486: 
487: 
488: def normalize_alert(data: dict) -> dict:
489:     """Zkontroluje a doplní definici alertu z dialogu; chyba vyhodí ValueError s popisem.
490: 
491:     Vrací slovník jen s definicí (source, symbol, timeframe, condition,
492:     target, trigger, expires_at, message, notify) – stav (active, status,
493:     počty spuštění) řeší úložiště.
494:     """
495:     if not isinstance(data, dict):
496:         raise ValueError(tr("Neplatný alert."))
497:     source = str(data.get("source") or "").strip()
498:     symbol = str(data.get("symbol") or "").strip()
499:     timeframe = data.get("timeframe")
500:     if not source or not symbol:
501:         raise ValueError(tr("Alert musí mít symbol."))
502:     if timeframe not in TIMEFRAME_MS:
503:         raise ValueError(tr("Neplatný timeframe alertu."))
504:     target = normalize_target(data.get("target"))
505:     # Alert na indikátor má vlastní podmínky a spouštění (alert() scanneru
506:     # jen u indikátoru se scannerem)
507:     on_indicator = target["type"] == "indicator"
508:     condition = data.get("condition")
509:     if condition not in (indicator_conditions(target["kind"]) if on_indicator else CONDITIONS):
510:         raise ValueError(tr("Neplatná podmínka alertu."))
511:     trigger = data.get("trigger")
512:     if trigger not in (indicator_triggers(condition) if on_indicator else TRIGGERS):
513:         raise ValueError(tr("Neplatný způsob spouštění alertu."))
514:     expires_at = data.get("expires_at")
515:     if expires_at is not None:
516:         if not isinstance(expires_at, (int, float)) or isinstance(expires_at, bool):
517:             raise ValueError(tr("Neplatná expirace alertu."))
518:         expires_at = int(expires_at)
519:     # Prázdná zpráva = výchozí text podle podmínky a cíle
520:     message = str(data.get("message") or "").strip()
521:     if not message:
522:         message = default_message(symbol, timeframe, condition, target)
523:     if len(message) > MAX_MESSAGE_LENGTH:
524:         raise ValueError(tr("Zpráva alertu může mít nejvýš {limit} znaků.").format(limit=MAX_MESSAGE_LENGTH))
525:     return {
526:         "source": source,
527:         "symbol": symbol,
528:         "timeframe": timeframe,
529:         "condition": condition,
530:         "target": target,
531:         "trigger": trigger,
532:         "expires_at": expires_at,
533:         "message": message,
534:         "notify": normalize_notify(data.get("notify")),
535:     }
```

## tickview/services/alerts.py lines 1-517

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/services/alerts.py

```python
1: """Vyhodnocování alertů na pozadí serveru (nezávisle na otevřené stránce).
2: 
3: AlertEngine drží aktivní alerty z databáze, pro každou trojici (zdroj,
4: symbol, timeframe) odebírá jeden živý stream zdroje a každou svíčku předá
5: trackerům alertů (tickview.logic.alerts.AlertTracker). Spuštěný alert
6: zapíše do databáze a logu, pošle notifikace (Telegram, webhook) a ohlásí
7: se otevřeným stránkám (toast, zvuk). Alerty scanneru (podmínka alert_call)
8: stream nemají – spouští je scanner přes fire_message.
9: """
10: 
11: import asyncio
12: import json
13: import logging
14: from typing import Callable, Optional
15: 
16: import httpx
17: 
18: from tickview.i18n import tr
19: from tickview.indicators.compute import history_bars, run_indicator
20: from tickview.indicators.registry import get_indicator
21: from tickview.logic.alerts import (
22:     AlertTracker,
23:     SignalAlertTracker,
24:     is_alert_call,
25:     is_expired,
26:     line_price,
27:     message_context,
28:     render_message,
29: )
30: from tickview.logic.cache import KlineCache, fetch_recent
31: from tickview.providers import get_provider
32: from tickview.providers.base import (
33:     TIMEFRAME_MS,
34:     Candle,
35:     StreamStatus,
36:     background_requests,
37:     merge_candle,
38:     utc_now_ms,
39: )
40: from tickview.services import datafeeds
41: from tickview.services.listeners import Listeners
42: from tickview.services.notify import send_telegram, send_webhook, telegram_settings
43: 
44: logger = logging.getLogger(__name__)
45: 
46: # Pauza před znovupřipojením streamu po chybě (s): začíná na první hodnotě, zdvojnásobuje se
47: RECONNECT_DELAY_S = 5.0
48: MAX_RECONNECT_DELAY_S = 300.0
49: # Jak často se kontroluje vypršení alertů, i když stream nic neposílá (s)
50: EXPIRY_CHECK_S = 30.0
51: 
52: # Klíč streamu: (zdroj, symbol, timeframe)
53: StreamKey = tuple[str, str, str]
54: 
55: 
56: class AlertEngine(Listeners):
57:     """Vyhodnocuje aktivní alerty nad živými streamy zdrojů.
58: 
59:     Parametry:
60:         cache: úložiště alertů, logu a kreseb.
61:         provider_lookup: funkce id zdroje -> zdroj (testy dosadí vlastní).
62:         client: HTTP klient pro notifikace (výchozí vlastní httpx.AsyncClient).
63:     """
64: 
65:     def __init__(
66:         self,
67:         cache: KlineCache,
68:         provider_lookup: Callable = get_provider,
69:         client: Optional[httpx.AsyncClient] = None,
70:     ) -> None:
71:         super().__init__()
72:         self._cache = cache
73:         self._provider_lookup = provider_lookup
74:         self._client = client
75:         # Aktivní alerty vyhodnocované nad streamem a alerty scanneru (alert_call,
76:         # bez streamu – spouští je scanner přes fire_message)
77:         self._alerts: dict[int, dict] = {}
78:         self._call_alerts: dict[int, dict] = {}
79:         # Stav vyhodnocení alertů: id -> (otisk definice, tracker); změněný
80:         # alert (jiný otisk) dostane nový tracker
81:         self._trackers: dict[int, tuple[str, AlertTracker | SignalAlertTracker]] = {}
82:         # Svíčky streamů s alerty na signál indikátoru (historie + živé svíčky,
83:         # zkracované na délku první historie) a jejich délka
84:         self._candles: dict[StreamKey, list[Candle]] = {}
85:         self._candle_limits: dict[StreamKey, int] = {}
86:         self._watchers: dict[StreamKey, asyncio.Task] = {}
87:         # Kresby alertů: id kresby -> kresba / None (smazaná); změnu kresby
88:         # hlásí UI přes drawing_changed
89:         self._drawings: dict[int, Optional[dict]] = {}
90:         # Silné reference na úlohy odesílání notifikací (jinak je GC může zrušit)
91:         self._tasks: set[asyncio.Task] = set()
92:         self._expiry_task: Optional[asyncio.Task] = None
93:         self._lock = asyncio.Lock()
94: 
95:     # ---------- životní cyklus ----------
96: 
97:     async def start(self) -> None:
98:         """Načte aktivní alerty, spustí jejich streamy a kontrolu vypršení."""
99:         if self._client is None:
100:             self._client = httpx.AsyncClient()
101:         await self.reload()
102:         self._expiry_task = asyncio.create_task(self._expiry_loop())
103: 
104:     async def stop(self) -> None:
105:         """Ukončí streamy, kontrolu vypršení a HTTP klienta (při ukončení aplikace)."""
106:         tasks = list(self._watchers.values()) + list(self._tasks)
107:         if self._expiry_task:
108:             tasks.append(self._expiry_task)
109:         for task in tasks:
110:             task.cancel()
111:         await asyncio.gather(*tasks, return_exceptions=True)
112:         self._watchers.clear()
113:         if self._client is not None:
114:             await self._client.aclose()
115: 
116:     async def reload(self) -> None:
117:         """Znovu načte aktivní alerty z databáze (po vytvoření, úpravě, smazání).
118: 
119:         Nezměněné alerty si ponechají stav vyhodnocení (předchozí cenu),
120:         streamy se spustí jen pro nové trojice zdroj/symbol/timeframe a
121:         nepotřebné se ukončí.
122:         """
123:         async with self._lock:
124:             alerts = await self._cache.alerts(active_only=True)
125:             self._alerts = {alert["id"]: alert for alert in alerts if not is_alert_call(alert)}
126:             self._call_alerts = {alert["id"]: alert for alert in alerts if is_alert_call(alert)}
127:             for alert_id, alert in self._alerts.items():
128:                 fingerprint = json.dumps(
129:                     [alert["source"], alert["symbol"], alert["timeframe"], alert["condition"], alert["trigger"], alert["target"]],
130:                     sort_keys=True,
131:                 )
132:                 if alert_id not in self._trackers or self._trackers[alert_id][0] != fingerprint:
133:                     self._trackers[alert_id] = (fingerprint, self._new_tracker(alert))
134:             # Stav smazaných / neaktivních alertů zahodíme
135:             for alert_id in set(self._trackers) - set(self._alerts):
136:                 del self._trackers[alert_id]
137:             self._drawings.clear()
138:             # Svíčky jen pro streamy, které mají alert na signál indikátoru
139:             needed = {self._key(a) for a in self._alerts.values() if a["target"]["type"] == "indicator"}
140:             self._candles = {key: candles for key, candles in self._candles.items() if key in needed}
141:             self._candle_limits = {key: limit for key, limit in self._candle_limits.items() if key in needed}
142:             self._sync_watchers()
143:         self._emit({"type": "alerts_changed"})
144: 
145:     def alert_call_alerts(self, kind: str) -> list[dict]:
146:         """Aktivní alerty scanneru (podmínka alert_call) na indikátor; přes ně scanner posílá zprávy.
147: 
148:         Parametry:
149:             kind: id indikátoru úlohy scanneru.
150:         """
151:         return [alert for alert in self._call_alerts.values() if alert["target"]["kind"] == kind]
152: 
153:     def _sync_watchers(self) -> None:
154:         # Jeden stream na trojici (zdroj, symbol, timeframe) aktivních alertů
155:         needed = {self._key(alert) for alert in self._alerts.values()}
156:         for key in set(self._watchers) - needed:
157:             self._watchers.pop(key).cancel()
158:         for key in needed - set(self._watchers):
159:             self._watchers[key] = asyncio.create_task(self._watch(key))
160: 
161:     @staticmethod
162:     def _new_tracker(alert: dict) -> AlertTracker | SignalAlertTracker:
163:         """Stav vyhodnocení podle cíle: signál indikátoru, nebo cena / čára."""
164:         step_ms = TIMEFRAME_MS[alert["timeframe"]]
165:         if alert["target"]["type"] == "indicator":
166:             return SignalAlertTracker(alert["condition"], alert["trigger"], step_ms, alert["target"]["minutes"])
167:         return AlertTracker(alert["condition"], alert["trigger"], step_ms)
168: 
169:     @staticmethod
170:     def _key(alert: dict) -> StreamKey:
171:         return (alert["source"], alert["symbol"], alert["timeframe"])
172: 
173:     def drawing_changed(self, drawing_id: int) -> None:
174:         """Kresba se posunula nebo smazala (volá UI) – alert si ji příště načte znovu."""
175:         self._drawings.pop(drawing_id, None)
176: 
177:     # ---------- streamy a vyhodnocení ----------
178: 
179:     async def _watch(self, key: StreamKey) -> None:
180:         """Odebírá živý stream trojice a předává svíčky alertům; po chybě se připojí znovu."""
181:         provider_id, symbol, timeframe = key
182:         delay = RECONNECT_DELAY_S
183:         while True:
184:             try:
185:                 provider = self._provider_lookup(provider_id)
186:                 if not provider.supports_stream:
187:                     await self._fail_key(key, tr("Zdroj {source} nepodporuje živá data.").format(source=provider.name))
188:                     return
189:                 async for item in provider.stream(symbol, timeframe):
190:                     if isinstance(item, StreamStatus):
191:                         # Výpadek / obnovení spojení řeší zdroj sám – alerty jen čekají
192:                         continue
193:                     delay = RECONNECT_DELAY_S
194:                     await self._on_candle(key, item)
195:                     # Poslední alert trojice se vypnul (spuštění, vypršení) – stream končí
196:                     if self._watchers.get(key) is not asyncio.current_task():
197:                         return
198:             except asyncio.CancelledError:
199:                 raise
200:             except KeyError:
201:                 # Zdroj už neexistuje (např. Alpaca bez klíčů po restartu)
202:                 await self._fail_key(key, tr("Neznámý zdroj {source}.").format(source=provider_id))
203:                 return
204:             except Exception:
205:                 logger.exception("Stream alertů %s selhal", key)
206:             await asyncio.sleep(delay)
207:             delay = min(delay * 2, MAX_RECONNECT_DELAY_S)
208: 
209:     async def _on_candle(self, key: StreamKey, candle: Candle) -> None:
210:         """Vyhodnotí svíčku pro všechny aktivní alerty dané trojice."""
211:         now_ms = utc_now_ms()
212:         if key in self._candles:
213:             candles = self._candles[key]
214:             merge_candle(candles, candle)
215:             # Buffer se nezvětšuje donekonečna – indikátor dostává stále stejně dlouhou historii
216:             del candles[:-self._candle_limits[key]]
217:         # Výsledky výpočtu indikátoru v rámci této svíčky (stejný indikátor a
218:         # parametry u více alertů streamu se počítají jen jednou)
219:         computed: dict[str, list] = {}
220:         for alert in [a for a in self._alerts.values() if self._key(a) == key]:
221:             entry = self._trackers.get(alert["id"])
222:             if entry is None:
223:                 continue
224:             tracker = entry[1]
225:             if is_expired(alert, now_ms):
226:                 await self._deactivate(alert, "expired")
227:                 continue
228:             if isinstance(tracker, SignalAlertTracker):
229:                 await self._check_signal(alert, tracker, key, candle, now_ms, computed)
230:                 continue
231:             level_at = await self._level_function(alert)
232:             if level_at is None:
233:                 await self._deactivate(alert, "error")
234:                 continue
235:             price = tracker.update(candle, now_ms, level_at)
236:             if price is not None:
237:                 await self._fire(alert, price, now_ms)
238: 
239:     async def _check_signal(
240:         self, alert: dict, tracker: SignalAlertTracker, key: StreamKey, candle: Candle, now_ms: int,
241:         computed: dict[str, list],
242:     ) -> None:
243:         """Alert na signál indikátoru: přepočet indikátoru (jen když může spustit) a vyhodnocení.
244: 
245:         Parametry:
246:             computed: signály už spočítané pro tuto svíčku (klíč = indikátor + parametry).
247:         """
248:         if not tracker.wants_compute(candle, now_ms):
249:             return
250:         target = alert["target"]
251:         indicator = get_indicator(target["kind"])
252:         if indicator is None:
253:             # Indikátor se nenačetl (chyba v jeho souboru) – alert nelze vyhodnotit
254:             await self._deactivate(alert, "error")
255:             return
256:         provider_id, symbol, timeframe = key
257:         cache_key = json.dumps([target["kind"], target["params"]], sort_keys=True)
258:         if cache_key not in computed:
259:             try:
260:                 provider = self._provider_lookup(provider_id)
261:                 if key not in self._candles:
262:                     # Historie pro indikátor jednou na stream, dál se doplňuje živými
263:                     # svíčkami; stahování na pozadí ustoupí dotazům grafu
264:                     needed = history_bars(indicator, target["params"])
265:                     with background_requests():
266:                         history = await fetch_recent(provider, self._cache, symbol, timeframe, now_ms,
267:                                                      min_count=needed, window_bars=needed)
268:                     merge_candle(history, candle)
269:                     self._candles[key] = history
270:                     self._candle_limits[key] = max(len(history), needed)
271:                 candles = list(self._candles[key])
272:                 # Kontext s externími daty indikátoru (COT report)
273:                 ctx = await datafeeds.context_with_data(provider, symbol, timeframe, candles,
274:                                                         [(indicator, target["params"])], live=True, signal_bars=2)
275:                 result = await asyncio.to_thread(run_indicator, indicator, target["params"], candles, ctx)
276:             except Exception:
277:                 logger.exception("Alert %s: výpočet indikátoru selhal", alert["id"])
278:                 return
279:             computed[cache_key] = result.signals
280:         signal = tracker.update(computed[cache_key], candle)
281:         if signal:
282:             await self._fire(alert, candle.close, now_ms, signal)
283: 
284:     async def _level_function(self, alert: dict) -> Optional[Callable[[float], Optional[float]]]:
285:         """Funkce čas (s) -> úroveň alertu; None, když kresba alertu už neexistuje."""
286:         target = alert["target"]
287:         if target["type"] == "value":
288:             price = float(target["price"])
289:             return lambda _time_s: price
290:         drawing = await self._drawing(target["id"])
291:         if drawing is None:
292:             return None
293:         kind, points = drawing["kind"], drawing["points"]
294:         return lambda time_s: line_price(kind, points, time_s)
295: 
296:     async def _drawing(self, drawing_id: int) -> Optional[dict]:
297:         # Kresba z databáze jen poprvé a po změně (drawing_changed)
298:         if drawing_id not in self._drawings:
299:             self._drawings[drawing_id] = await self._cache.get_drawing(drawing_id)
300:         return self._drawings[drawing_id]
301: 
302:     async def _expiry_loop(self) -> None:
303:         # Vypršení se kontroluje i u alertů, jejichž stream nic neposílá (zavřený trh)
304:         while True:
305:             await asyncio.sleep(EXPIRY_CHECK_S)
306:             now_ms = utc_now_ms()
307:             for alert in [*self._alerts.values(), *self._call_alerts.values()]:
308:                 if is_expired(alert, now_ms):
309:                     await self._deactivate(alert, "expired")
310: 
311:     async def _fail_key(self, key: StreamKey, reason: str) -> None:
312:         # Alerty trojice bez použitelného streamu označíme chybou
313:         logger.warning("Alerty %s nelze vyhodnocovat: %s", key, reason)
314:         for alert in [a for a in self._alerts.values() if self._key(a) == key]:
315:             await self._deactivate(alert, "error")
316: 
317:     async def _deactivate(self, alert: dict, status: str, fired_at: Optional[int] = None) -> None:
318:         """Vypne alert se stavem (expired / error / triggered) a ohlásí změnu stránkám.
319: 
320:         Parametry:
321:             alert: alert k vypnutí.
322:             status: nový stav alertu.
323:             fired_at: čas spuštění (jednorázový alert se vypíná spuštěním).
324:         """
325:         self._alerts.pop(alert["id"], None)
326:         self._call_alerts.pop(alert["id"], None)
327:         self._trackers.pop(alert["id"], None)
328:         await self._cache.set_alert_state(alert["id"], False, status, fired_at=fired_at)
329:         # Stream bez dalších alertů ukončíme (nevoláme z vlastní úlohy streamu)
330:         key = self._key(alert)
331:         if not any(self._key(a) == key for a in self._alerts.values()):
332:             task = self._watchers.pop(key, None)
333:             if task and task is not asyncio.current_task():
334:                 task.cancel()
335:         self._emit({"type": "alerts_changed"})
336: 
337:     async def _fire(self, alert: dict, price: float, now_ms: int, signal: str = "") -> None:
338:         """Spuštění alertu: stav v databázi, ohlášení stránkám a odeslání notifikací.
339: 
340:         Parametry:
341:             alert, price, now_ms: spuštěný alert, cena a čas spuštění.
342:             signal: popis signálu indikátoru („LONG <štítek>“) pro zástupný text {{signal}}.
343:         """
344:         context = message_context(alert, price, self._exchange_name(alert), now_ms, signal)
345:         message = render_message(alert["message"], context)
346:         await self._fire_rendered(alert, message, now_ms, price)
347: 
348:     async def fire_message(self, alert: dict, message: str, *, symbol: str, timeframe: str) -> None:
349:         """Spustí alert scanneru se zprávou scanneru (zástupný text {{message}}).
350: 
351:         Alert zůstává aktivní (jako alert() s alert.freq_all v TradingView),
352:         dokud nevyprší nebo ho uživatel nevypne.
353: 
354:         Parametry:
355:             alert: aktivní alert s podmínkou alert_call.
356:             message: souhrnná zpráva scanneru.
357:             symbol, timeframe: popis do logu a Telegramu („Scanner <název indikátoru>“, timeframe scanu).
358:         """
359:         now_ms = utc_now_ms()
360:         if is_expired(alert, now_ms):
361:             await self._deactivate(alert, "expired")
362:             return
363:         context = message_context(alert, None, self._exchange_name(alert), now_ms, message=message)
364:         await self._fire_rendered(alert, render_message(alert["message"], context), now_ms, None,
365:                                   symbol=symbol, timeframe=timeframe)
366: 
367:     def _exchange_name(self, alert: dict) -> str:
368:         """Název zdroje alertu pro zástupný text {{exchange}} (neznámý zdroj = jeho id)."""
369:         try:
370:             return self._provider_lookup(alert["source"]).name
371:         except KeyError:
372:             return alert["source"]
373: 
374:     async def _fire_rendered(self, alert: dict, message: str, now_ms: int, price: Optional[float],
375:                              symbol: Optional[str] = None, timeframe: Optional[str] = None) -> None:
376:         """Společná část spuštění: stav v databázi, událost pro stránky a notifikace na pozadí.
377: 
378:         Parametry:
379:             alert: spuštěný alert.
380:             message: hotová zpráva (zástupné texty doplněné).
381:             now_ms: čas spuštění.
382:             price: cena spuštění (None = bez ceny, alert scanneru).
383:             symbol, timeframe: popis události místo symbolu a timeframu alertu (alert scanneru).
384:         """
385:         once = alert["trigger"] == "once"
386:         if once:
387:             # Jednorázový alert se po spuštění vypne
388:             await self._deactivate(alert, "triggered", fired_at=now_ms)
389:         else:
390:             await self._cache.set_alert_state(alert["id"], True, "active", fired_at=now_ms)
391:         event = {
392:             "type": "fired",
393:             "alert_id": alert["id"],
394:             "source": alert["source"],
395:             "symbol": symbol or alert["symbol"],
396:             "timeframe": timeframe or alert["timeframe"],
397:             "price": price,
398:             "message": message,
399:             "fired_at": now_ms,
400:             "toast": alert["notify"].get("toast", True),
401:             "sound": alert["notify"].get("sound", False),
402:         }
403:         self._emit(event)
404:         # Telegram a webhook na pozadí – pomalá služba nesmí zdržet další svíčky
405:         task = asyncio.create_task(self._deliver(alert, event))
406:         self._tasks.add(task)
407:         task.add_done_callback(self._tasks.discard)
408: 
409:     async def _deliver(self, alert: dict, event: dict) -> None:
410:         """Odešle notifikace spuštěného alertu a zapíše spuštění do logu s výsledkem."""
411:         delivery = await self.send_notifications(alert["notify"], event)
412:         # Notifikace bez ceny (alert scanneru, připomínka) má v logu cenu 0 (sloupec je povinný)
413:         price = event["price"] if event.get("price") is not None else 0.0
414:         await self._cache.add_alert_log({**event, "price": price, "delivery": delivery})
415:         self._emit({"type": "log_changed"})
416: 
417:     async def mark_log_seen(self, entry_id: int) -> None:
418:         """Označí záznam logu jako přečtený a dá vědět všem otevřeným stránkám.
419: 
420:         Parametry:
421:             entry_id: id záznamu z cache.alert_log().
422:         """
423:         await self._cache.mark_alert_log_seen(entry_id)
424:         # Překreslí log a odznak nepřečtených ve všech otevřených záložkách
425:         self._emit({"type": "log_changed"})
426: 
427:     async def clear_log(self) -> None:
428:         """Vymaže log spuštěných alertů a dá vědět všem otevřeným stránkám."""
429:         await self._cache.clear_alert_log()
430:         # Vynuluje log i odznaky nepřečtených ve všech otevřených záložkách
431:         self._emit({"type": "log_changed"})
432: 
433:     async def notify_external(self, notify: dict, *, source: str, symbol: str, timeframe: str, message: str) -> None:
434:         """Notifikace mimo uložené alerty (časová připomínka).
435: 
436:         Stránkám se ohlásí událostí "notification" (toast, zvuk – seznam alertů
437:         se nemění), Telegram a webhook se pošlou podle notify a záznam přibude
438:         do logu alertů (alert_id 0, bez ceny).
439: 
440:         Parametry:
441:             notify: nastavení notifikací ({"telegram", "webhook", "toast", "sound"}).
442:             source: původ do logu ("reminder").
443:             symbol, timeframe: popis do logu a zprávy Telegramu.
444:             message: text notifikace.
445:         """
446:         event = {
447:             "type": "notification",
448:             "alert_id": 0,
449:             "source": source,
450:             "symbol": symbol,
451:             "timeframe": timeframe,
452:             "price": None,
453:             "message": message,
454:             "fired_at": utc_now_ms(),
455:             "toast": notify.get("toast", True),
456:             "sound": notify.get("sound", False),
457:         }
458:         self._emit(event)
459:         await self._deliver({"notify": notify}, event)
460: 
461:     def render_test_message(self, alert: dict, price: Optional[float] = None) -> str:
462:         """Zpráva alertu pro test z nabídky (zástupné texty doplněné).
463: 
464:         Parametry:
465:             alert: testovaný alert.
466:             price: cena pro {{close}} (None = prázdné, např. symbol není v žádném grafu).
467:         """
468:         # Zástupné texty signálu a zprávy scanneru dostanou zkušební hodnoty,
469:         # aby zpráva typu {{message}} nebyla prázdná
470:         context = message_context(alert, price, self._exchange_name(alert), utc_now_ms(),
471:                                   signal="TEST", message=tr("Test alertu"))
472:         return render_message(alert["message"], context)
473: 
474:     async def send_test(self, alert: dict, message: str, price: Optional[float] = None) -> list[dict]:
475:         """Zkušební odeslání Telegramu a webhooku alertu; vrátí výsledky [{"channel", "ok", "error"}].
476: 
477:         Stav alertu, log ani ostatní stránky se nemění (toast a zvuk řeší
478:         stránka, která test vyvolala). Webhook dostane zprávu přesně jako při
479:         skutečném spuštění, Telegram ji označí jako test.
480: 
481:         Parametry:
482:             alert: testovaný alert (aktivní i pozastavený).
483:             message: zpráva z render_test_message.
484:             price: cena do zprávy Telegramu (None = bez ceny).
485:         """
486:         event = {"symbol": alert["symbol"], "timeframe": alert["timeframe"], "price": price, "message": message}
487:         return await self.send_notifications(alert["notify"], event, telegram_prefix="🧪 TEST: ")
488: 
489:     async def send_notifications(self, notify: dict, event: dict, telegram_prefix: str = "⏰ ") -> list[dict]:
490:         """Pošle Telegram a webhook podle nastavení alertu; vrátí výsledky [{"channel", "ok", "error"}].
491: 
492:         Parametry:
493:             notify: nastavení notifikací alertu ({"telegram", "webhook", …}).
494:             event: událost spuštění ({"message", "symbol", "timeframe", "price", …}).
495:             telegram_prefix: začátek zprávy Telegramu (test ji označí jako zkušební).
496:         """
497:         jobs: list[tuple[str, object]] = []
498:         delivery: list[dict] = []
499:         if notify.get("telegram"):
500:             token, chat_id = telegram_settings()
501:             if token and chat_id:
502:                 text = f"{telegram_prefix}{event['message']}\n{event['symbol']} · {event['timeframe']}"
503:                 if event.get("price") is not None:
504:                     text += f" · {event['price']:g}"
505:                 jobs.append(("telegram", send_telegram(self._client, token, chat_id, text)))
506:             else:
507:                 # Kanál bez nastavení se v logu ukáže jako neodeslaný
508:                 delivery.append({"channel": "telegram", "ok": False, "error": tr("Telegram není nastavený (Settings → Telegram).")})
509:         if notify.get("webhook"):
510:             jobs.append(("webhook", send_webhook(self._client, notify["webhook"], event["message"])))
511:         results = await asyncio.gather(*(job for _, job in jobs), return_exceptions=True)
512:         for (channel, _), result in zip(jobs, results):
513:             if isinstance(result, BaseException):
514:                 delivery.append({"channel": channel, "ok": False, "error": str(result) or type(result).__name__})
515:             else:
516:                 delivery.append({"channel": channel, "ok": True, "error": ""})
517:         return delivery
```

## tickview/ui/main_window.py lines 3236-3250

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/ui/main_window.py

```python
3236:         if alert is None:
3237:             last_price = candles[-1].close if candles and source == pane.provider_id else None
3238:             spec = {
3239:                 "condition": "crossing",
3240:                 "target": {"type": "drawing", "id": drawing_id} if drawing_id else {"type": "value", "price": price if price is not None else last_price},
3241:                 "trigger": "once",
3242:                 "expires_at": utc_now_ms() + DEFAULT_EXPIRATION_MS,
3243:                 "message": "",
3244:                 "notify": dict(DEFAULT_NOTIFY, telegram=has_telegram),
3245:             }
3246:         else:
3247:             spec = dict(alert)
3248:             # Klon prošlého alertu dostane novou výchozí expiraci
3249:             if clone and spec.get("expires_at") and spec["expires_at"] <= utc_now_ms():
3250:                 spec["expires_at"] = utc_now_ms() + DEFAULT_EXPIRATION_MS
```

## tickview/ui/main_window.py lines 5030-5034

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/ui/main_window.py

```python
5030:             ui.label("Expiration").classes("alert-label")
5031:             with ui.column().classes("alert-field"):
5032:                 alert_expiration = ui.input().props("outlined dense type=datetime-local").classes("w-full")
5033:                 alert_open_ended = ui.checkbox(tr("Bez expirace (open-ended)"))
5034:             ui.label("Message").classes("alert-label")
```
