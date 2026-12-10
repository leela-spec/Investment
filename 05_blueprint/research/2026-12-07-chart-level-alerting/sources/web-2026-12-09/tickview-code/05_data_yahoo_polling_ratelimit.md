# TickView Yahoo provider, polling, rate limiter, stale/missing data handling

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (main HEAD, committed 2026-12-07T21:33:06Z)
- Fetched: 2026-12-09 via `gh api repos/svopex/TickView/contents/<path>?ref=<SHA>` (read only; nothing cloned or run)
- Content below is untrusted third-party code/text, quoted as data. Line numbers are the file's own line numbers.
- Comments in the source are Czech; they are reproduced unchanged.

## tickview/providers/yahoo.py lines 44-64

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/yahoo.py

```python
44: # Časová pásma burz podle přípony symbolu Yahoo (bez přípony = USA)
45: SUFFIX_TIMEZONES = {
46:     "=X": "Europe/London",
47:     "-USD": "UTC",
48:     "=F": "America/New_York",
49:     ".L": "Europe/London",
50:     ".DE": "Europe/Berlin",
51:     ".F": "Europe/Berlin",
52:     ".PR": "Europe/Prague",
53:     ".PA": "Europe/Paris",
54:     ".AS": "Europe/Amsterdam",
55:     ".SW": "Europe/Zurich",
56:     ".MI": "Europe/Rome",
57:     ".MC": "Europe/Madrid",
58:     ".VI": "Europe/Vienna",
59:     ".WA": "Europe/Warsaw",
60:     ".T": "Asia/Tokyo",
61:     ".HK": "Asia/Hong_Kong",
62:     ".TO": "America/Toronto",
63:     ".AX": "Australia/Sydney",
64: }
```

## tickview/providers/yahoo.py lines 85-135

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/yahoo.py

```python
85: # Jak hluboko do minulosti (dny od současnosti) Yahoo vrací intraday intervaly;
86: # dotaz, který hranici přesahuje byť jen začátkem, Yahoo odmítne celý
87: INTERVAL_HISTORY_DAYS = {"1m": 30, "2m": 60, "5m": 60, "15m": 60, "30m": 60}
88: 
89: # Jak často se smí obnovit cena watchlistu (throttle kvůli limitům Yahoo)
90: TICKER_TTL_S = 60.0
91: 
92: 
93: class YahooProvider(DataProvider):
94:     """Yahoo Finance – historie přes yfinance, živá data pollingem; data bývají zpožděná."""
95: 
96:     id = "yahoo"
97:     name = "Yahoo Finance"
98:     supports_stream = True
99:     # Zdroj posílá data pollingem a bývají zpožděná → štítek zůstává „zpožděno“
100:     is_live = False
101:     # Burzovní data Yahoo bývají zpožděná ~15 min (s rezervou)
102:     data_delay_ms = 30 * 60_000
103: 
104:     def __init__(self) -> None:
105:         # Yahoo nemá 3m, 10m, 45m, 2h, 3h, 4h, 6M ani 12M svíčky; dostupné se
106:         # skládají z kratších (viz self.aggregated), 4h se nenabízí. Týdny
107:         # a měsíce se skládají z 1D: nativní 1wk / 1mo začínají ode dne dotazu
108:         # a u londýnských ETF obsahují v týdnech se svátkem skrytý řádek v jiné
109:         # měně (VWRL.L open 61,6 místo 40,6), denní svíčky jsou čisté.
110:         # Nativní 1h svíčky akcií z USA začínají v :30 (od otevření burzy 9:30 ET),
111:         # proto se hodinové timeframy skládají z 15m na celé hodiny jako u ostatních
112:         # zdrojů – za cenu historie jen ~60 dní (limit 15m) místo 730 dní
113:         self.timeframes = {
114:             "1m": "1m",
115:             "2m": "2m",
116:             "3m": None,
117:             "5m": "5m",
118:             "10m": None,
119:             "15m": "15m",
120:             "30m": "30m",
121:             "45m": None,
122:             "1h": None,
123:             "2h": None,
124:             "3h": None,
125:             "1D": "1d",
126:             "1W": None,
127:             "1M": None,
128:             "3M": None,
129:             "6M": None,
130:             "12M": None,
131:         }
132:         self.aggregated = {
133:             "3m": "1m", "10m": "5m", "45m": "15m", "1h": "15m", "2h": "15m", "3h": "15m",
134:             "1W": "1D", "1M": "1D", "3M": "1D", "6M": "1D", "12M": "1D",
135:         }
```

## tickview/providers/yahoo.py lines 211-216

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/yahoo.py

```python
211:     def exchange_timezone(self, symbol: str) -> str:
212:         """Pásmo burzy podle přípony symbolu (AAPL → New York, SAP.DE → Berlín)."""
213:         for suffix, tz_name in SUFFIX_TIMEZONES.items():
214:             if symbol.upper().endswith(suffix.upper()):
215:                 return tz_name
216:         return "America/New_York"
```

## tickview/providers/yahoo.py lines 269-379

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/yahoo.py

```python
269:     @staticmethod
270:     def _dataframe_to_candles(df: pd.DataFrame) -> list[Candle]:
271:         """Převede výstup yfinance na seznam svíček s časem UTC v ms."""
272:         if df is None or df.empty:
273:             return []
274:         # yfinance vrací MultiIndex sloupce i pro jeden symbol → srovnáme
275:         if isinstance(df.columns, pd.MultiIndex):
276:             df.columns = df.columns.get_level_values(0)
277:         # Ceny přicházejí ve float32 – bez šumu převodu (23.11 místo 23.11000061)
278:         price_columns = ["Open", "High", "Low", "Close"]
279:         df[price_columns] = df[price_columns].map(clean_float32_price)
280:         candles: list[Candle] = []
281:         for timestamp, row in df.iterrows():
282:             if pd.isna(row.get("Open")) or pd.isna(row.get("Close")):
283:                 continue
284:             # Index je pro intraday aware (čas burzy), pro denní data naive;
285:             # sjednotíme na UTC a uložíme v ms
286:             if getattr(timestamp, "tzinfo", None) is None:
287:                 timestamp = timestamp.tz_localize("UTC")
288:             else:
289:                 timestamp = timestamp.tz_convert("UTC")
290:             candles.append(
291:                 Candle(
292:                     open_time=int(timestamp.timestamp() * 1000),
293:                     open=float(row["Open"]),
294:                     high=float(row["High"]),
295:                     low=float(row["Low"]),
296:                     close=float(row["Close"]),
297:                     volume=float(row.get("Volume") or 0),
298:                 )
299:             )
300:         return candles
301: 
302:     async def _download(
303:         self,
304:         symbol: str,
305:         timeframe: str,
306:         start_ms: Optional[int],
307:         end_ms: Optional[int],
308:         period: Optional[str] = None,
309:     ) -> list[Candle]:
310:         """Zabalí blokující yf.download do vlákna, aby nezdrželo UI smyčku."""
311:         interval = self.timeframes[timeframe]
312:         kwargs = {
313:             "interval": interval,
314:             "auto_adjust": False,
315:             "progress": False,
316:         }
317:         if period is not None:
318:             # Polling stahuje jen poslední den/týden, ne celou historii
319:             kwargs["period"] = period
320:         if start_ms is not None:
321:             history_days = INTERVAL_HISTORY_DAYS.get(interval)
322:             if history_days is not None:
323:                 # Začátek starší než historie intervalu zkrátíme na její hranici
324:                 # (o den kratší jako rezerva); úsek celý mimo historii vrací
325:                 # prázdný výsledek bez dotazu
326:                 earliest_ms = utc_now_ms() - (history_days - 1) * TIMEFRAME_MS["1D"]
327:                 if end_ms is not None and end_ms < earliest_ms:
328:                     return []
329:                 start_ms = max(start_ms, earliest_ms)
330:             kwargs["start"] = datetime.fromtimestamp(start_ms / 1000, tz=timezone.utc)
331:         if end_ms is not None:
332:             kwargs["end"] = datetime.fromtimestamp(end_ms / 1000, tz=timezone.utc)
333:         df = await asyncio.to_thread(yf.download, symbol, **kwargs)
334:         return self._dataframe_to_candles(df)
335: 
336:     def has_price_spikes(self, symbol: str) -> bool:
337:         """Data Yahoo občas obsahují chybné obchody (knot daleko od ceny, např.
338:         u ETF z Londýna) – fetch_history a polling je zastřihnou (clip_spikes)."""
339:         return True
340: 
341:     async def history(
342:         self, symbol: str, timeframe: str, start_ms: int, end_ms: int
343:     ) -> list[Candle]:
344:         """Vrátí svíčky z Yahoo Finance v daném intervalu (UTC ms)."""
345:         if timeframe in self.aggregated:
346:             return await self._aggregated_history(symbol, timeframe, start_ms, end_ms)
347:         return await self._download(symbol, timeframe, start_ms, end_ms)
348: 
349:     def stream(self, symbol: str, timeframe: str) -> AsyncIterator[StreamItem]:
350:         """Živá aktualizace dotazováním: v pravidelných intervalech posílá
351:         poslední svíčku, ale jen když je nová nebo se změnila.
352:         """
353:         # Polling stahuje jen poslední den (intraday), týden (denní), měsíc (týdenní
354:         # z denních svíček celého týdne) resp. dva roky (měsíční – rok 12M se
355:         # skládá ze všech dnů roku)
356:         if timeframe in MONTH_TIMEFRAMES:
357:             period = "2y"
358:         elif timeframe == "1W":
359:             period = "1mo"
360:         elif TIMEFRAME_MS[timeframe] >= DAY_MS:
361:             period = "5d"
362:         else:
363:             period = "1d"
364:         # Složený timeframe (10m, 1h, 6M…) se slučuje ze základních svíček celého období
365:         # z téhož dotazu – rozpracovaná svíčka má správný open i objem bez
366:         # dalšího dotazu na historii (na rozdíl od obecného _aggregated_stream)
367:         base_timeframe = self.aggregated.get(timeframe, timeframe)
368: 
369:         async def fetch_latest() -> list[Candle]:
370:             candles = await self._download(symbol, base_timeframe, None, None, period=period)
371:             if base_timeframe != timeframe:
372:                 candles = aggregate_candles(candles, timeframe)
373:             # Chybné knoty jako v historii – stačí konec dat s okolím (polling posílá
374:             # jen poslední svíčky; u krátkých výsledků filtr svíčky nechá beze změny)
375:             if self.has_price_spikes(symbol):
376:                 clip_spikes(candles[-(SPIKE_NEIGHBORS + 2):])
377:             return candles
378: 
379:         return poll_latest_candles(fetch_latest, poll_seconds_for(timeframe))
```

## tickview/providers/base.py lines 17-68

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/base.py

```python
17: DAY_MS = 86_400_000
18: 
19: # Měsíční timeframy a počet měsíců jejich období (svíčky se zarovnávají na
20: # kalendářní měsíce, ne na pevnou délku od epochy – viz period_start)
21: MONTH_TIMEFRAMES = {"1M": 1, "3M": 3, "6M": 6, "12M": 12}
22: 
23: # Délka timeframeu v milisekundách (UTC), klíč = kanonický timeframe.
24: # Měsíce mají horní odhad 31 dní na měsíc: svíčka se tak nikdy nepovažuje
25: # za uzavřenou dřív, než období skutečně skončí (is_closed, cache)
26: TIMEFRAME_MS = {
27:     "1s": 1_000,
28:     "5s": 5_000,
29:     "10s": 10_000,
30:     "15s": 15_000,
31:     "30s": 30_000,
32:     "45s": 45_000,
33:     "1m": 60_000,
34:     "2m": 120_000,
35:     "3m": 180_000,
36:     "5m": 300_000,
37:     "10m": 600_000,
38:     "15m": 900_000,
39:     "30m": 1_800_000,
40:     "45m": 2_700_000,
41:     "1h": 3_600_000,
42:     "2h": 7_200_000,
43:     "3h": 10_800_000,
44:     "4h": 14_400_000,
45:     "1D": DAY_MS,
46:     "1W": 7 * DAY_MS,
47:     **{timeframe: months * 31 * DAY_MS for timeframe, months in MONTH_TIMEFRAMES.items()},
48: }
49: 
50: # Kanonické timeframy aplikace (od nejkratšího); každý zdroj si je mapuje na vlastní API hodnoty
51: CANONICAL_TIMEFRAMES = tuple(TIMEFRAME_MS)
52: 
53: # Měsíční bary zdrojů začínají až o několik hodin dřív (půlnoc v pásmu burzy
54: # nebo brokera východně od UTC, nejvýš +14 h) nebo o pár dní později (první
55: # obchodní den); při zařazení do kalendářního měsíce se proto čas posune o tuto
56: # rezervu – kratší než den, aby denní svíčky (Yahoo v 00:00 UTC) zůstaly ve svém dni
57: MONTH_BAR_TOLERANCE_MS = 20 * 3_600_000
58: 
59: # Týdny začínají v pondělí (jako u burz a Binance); 1. 1. 1970 (epocha) byl
60: # čtvrtek, pondělí je tedy o 4 dny posunuté od epochy
61: WEEK_ORIGIN_MS = 4 * DAY_MS
62: 
63: # Hlavní obchodní seance amerických akcií (RTH): pásmo, otevření, zavření
64: US_EQUITY_SESSION = ("America/New_York", "09:30", "16:00")
65: 
66: # Interval dotazování (polling) živých dat v sekundách: intraday vs. denní/týdenní
67: POLL_SECONDS_INTRADAY = 15.0
68: POLL_SECONDS_DAILY = 60.0
```

## tickview/providers/base.py lines 81-139

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/base.py

```python
81: class FailureLatch:
82:     """Hlídá stav spojení streamu: výpadek i obnovení ohlásí vždy jen jednou.
83: 
84:     Metody vrací StreamStatus k odeslání, nebo None, když se stav nezměnil.
85:     """
86: 
87:     def __init__(self) -> None:
88:         self.failing = False
89: 
90:     def fail(self, message: str) -> Optional["StreamStatus"]:
91:         """Výpadek: zpráva jen při přechodu z funkčního stavu."""
92:         if self.failing:
93:             return None
94:         self.failing = True
95:         return StreamStatus(False, message)
96: 
97:     def ok(self, message: str) -> Optional["StreamStatus"]:
98:         """Spojení funguje: zpráva jen při obnovení po výpadku."""
99:         if not self.failing:
100:             return None
101:         self.failing = False
102:         return StreamStatus(True, message)
103: 
104:     def reset(self) -> None:
105:         """Spojení funguje a obnovení ohlásí volající sám (bez zprávy z latche)."""
106:         self.failing = False
107: 
108: 
109: class FreshCandles:
110:     """Vybírá svíčky k odeslání ve živém streamu z posledních známých svíček.
111: 
112:     Poprvé vybere jen poslední svíčku, dál všechny od té naposledy vybrané
113:     (tedy i konečnou podobu předchozí svíčky, když mezitím začala nová), a to
114:     jen pokud jsou nové nebo se změnily.
115:     """
116: 
117:     def __init__(self) -> None:
118:         # Kopie naposledy vybrané svíčky (konzument může původní objekt měnit)
119:         self.last: Optional["Candle"] = None
120: 
121:     def take(self, candles: list["Candle"]) -> list["Candle"]:
122:         """Vrátí nové/změněné svíčky; candles musí být vzestupně podle času."""
123:         if self.last is None:
124:             candidates = candles[-1:]
125:         else:
126:             candidates = [c for c in candles if c.open_time >= self.last.open_time]
127:         fresh = [c for c in candidates if c != self.last]
128:         if fresh:
129:             self.last = replace(fresh[-1])
130:         return fresh
131: 
132: 
133: def merge_candle(candles: list["Candle"], candle: "Candle") -> None:
134:     """Promítne živou svíčku do seznamu (vzestupně): stejná se nahradí, novější připojí, starší ignoruje."""
135:     if candles and candle.open_time == candles[-1].open_time:
136:         candles[-1] = candle
137:     elif not candles or candle.open_time > candles[-1].open_time:
138:         candles.append(candle)
139: 
```

## tickview/providers/base.py lines 280-282

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/base.py

```python
280: def poll_seconds_for(timeframe: str) -> float:
281:     """Vrátí interval pollingu pro timeframe (denní/týdenní data stačí obnovovat řidčeji)."""
282:     return POLL_SECONDS_DAILY if TIMEFRAME_MS[timeframe] >= DAY_MS else POLL_SECONDS_INTRADAY
```

## tickview/providers/base.py lines 303-409

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/base.py

```python
303: async def poll_latest_candles(
304:     fetch: Callable[[], Awaitable[list["Candle"]]], poll_seconds: float
305: ) -> AsyncIterator["StreamItem"]:
306:     """Společná smyčka pollingu: v intervalu volá fetch a posílá nové svíčky.
307: 
308:     Při prvním dotazu pošle jen poslední svíčku, dál všechny svíčky od té
309:     naposledy poslané (tedy i konečnou podobu předchozí svíčky, když mezitím
310:     začala nová), a to jen pokud jsou nové nebo změněné (FreshCandles).
311:     Výpadek zdroje ohlásí jednou jako StreamStatus(connected=False) a zkusí to
312:     znovu v dalším kole; po obnovení pošle StreamStatus(connected=True).
313:     Generátor běží, dokud ho konzument nezruší (CancelledError).
314: 
315:     Parametry:
316:         fetch: async funkce vracející posledních pár svíček vzestupně podle času.
317:         poll_seconds: pauza mezi dotazy v sekundách.
318:     """
319:     fresh_candles = FreshCandles()
320:     latch = FailureLatch()
321:     while True:
322:         try:
323:             candles = await fetch()
324:         except asyncio.CancelledError:
325:             raise
326:         except Exception as exc:
327:             # Výpadek zdroje hlásíme jen jednou, dokud se neobnoví
328:             if status := latch.fail(tr("zdroj neodpovídá: {error}").format(error=exc)):
329:                 yield status
330:         else:
331:             if status := latch.ok(tr("zdroj opět odpovídá")):
332:                 yield status
333:             for candle in fresh_candles.take(candles):
334:                 yield candle
335:         await asyncio.sleep(poll_seconds)
336: 
337: 
338: # Příznak dotazů na pozadí (scanner, alerty): v omezovači dotazů dostanou
339: # přednost dotazy grafu; asyncio úlohy vytvořené uvnitř příznak zdědí
340: _background_requests: ContextVar[bool] = ContextVar("tickview_background_requests", default=False)
341: 
342: 
343: @contextmanager
344: def background_requests():
345:     """Dotazy na zdroje uvnitř bloku jsou dotazy na pozadí (ustoupí dotazům grafu v RateLimiter)."""
346:     token = _background_requests.set(True)
347:     try:
348:         yield
349:     finally:
350:         _background_requests.reset(token)
351: 
352: 
353: class RateLimiter:
354:     """Omezovač dotazů: minimální mezera mezi požadavky + exponenciální čekání po 429.
355: 
356:     Dotazy grafu si slot rezervují hned při volání (souběžné dostanou sloty
357:     po sobě). Dotazy na pozadí (background_requests) si slot dopředu
358:     nerezervují – čekají, až je slot volný právě teď, takže je každý dotaz
359:     grafu předběhne a čeká nejvýš jeden min_interval.
360: 
361:     Parametry:
362:         min_interval: minimální mezera mezi požadavky v sekundách.
363:         max_backoff: horní mez exponenciálního čekání v sekundách.
364:     """
365: 
366:     def __init__(self, min_interval: float = 0.15, max_backoff: float = 60.0):
367:         self._min_interval = min_interval
368:         self._max_backoff = max_backoff
369:         self._next_slot = 0.0
370:         self._backoff = 0.0
371: 
372:     async def acquire(self) -> None:
373:         """Zablokuje, dokud není povolen další požadavek."""
374:         if _background_requests.get():
375:             await self._acquire_background()
376:             return
377:         now = time_module.monotonic()
378:         # Čekáme max(minimální slot, aktuální backoff po 429)
379:         wait_until = max(self._next_slot, now + self._backoff)
380:         # Slot rezervujeme ještě před čekáním, aby souběžná volání nevyrazila
381:         # ve stejný okamžik (každé další dostane slot o min_interval později)
382:         self._next_slot = wait_until + self._min_interval
383:         delay = wait_until - now
384:         if delay > 0:
385:             await asyncio.sleep(delay)
386: 
387:     async def _acquire_background(self) -> None:
388:         """Slot pro dotaz na pozadí: čeká, dokud není volný slot hned (po všech rezervacích grafu)."""
389:         started = time_module.monotonic()
390:         while True:
391:             now = time_module.monotonic()
392:             # Backoff po 429 se počítá od zavolání jako u dotazů grafu
393:             wait_until = max(self._next_slot, started + self._backoff)
394:             if wait_until <= now:
395:                 # Mezi kontrolou a rezervací není await – souběžný čekatel
396:                 # po probuzení uvidí posunutý slot a čeká dál
397:                 self._next_slot = now + self._min_interval
398:                 return
399:             await asyncio.sleep(wait_until - now)
400: 
401:     def penalize(self, retry_after: Optional[float] = None) -> None:
402:         """Zvyšuje čekání po chybě 429/5xx; hlavička Retry-After má přednost."""
403:         self._backoff = min(max(self._backoff * 2, 1.0), self._max_backoff)
404:         if retry_after:
405:             self._backoff = max(self._backoff, min(retry_after, self._max_backoff))
406: 
407:     def clear_backoff(self) -> None:
408:         """Po úspěšném dotazu vrátí backoff na nulu."""
409:         self._backoff = 0.0
```

## tickview/providers/__init__.py lines 62-67

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/providers/__init__.py

```python
62: def get_provider(provider_id: str) -> DataProvider:
63:     """Vrátí zdroj podle identifikátoru; neznámý id vyhodí chybu."""
64:     for provider in PROVIDERS:
65:         if provider.id == provider_id:
66:             return provider
67:     raise KeyError(tr("Neznámý zdroj dat: {provider}").format(provider=provider_id))
```
