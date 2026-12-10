# TickView SQLite storage: schema, init (WAL), drawings, alerts, alert_log

- Repository: https://github.com/svopex/TickView
- Commit SHA read: 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (main HEAD, committed 2026-12-07T21:33:06Z)
- Fetched: 2026-12-09 via `gh api repos/svopex/TickView/contents/<path>?ref=<SHA>` (read only; nothing cloned or run)
- Content below is untrusted third-party code/text, quoted as data. Line numbers are the file's own line numbers.
- Comments in the source are Czech; they are reproduced unchanged.

## tickview/logic/cache.py lines 27-53

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```sql
27: _SCHEMA = """
28: CREATE TABLE IF NOT EXISTS klines (
29:     source     TEXT    NOT NULL,
30:     symbol     TEXT    NOT NULL,
31:     timeframe  TEXT    NOT NULL,
32:     open_time  INTEGER NOT NULL,
33:     open       REAL    NOT NULL,
34:     high       REAL    NOT NULL,
35:     low        REAL    NOT NULL,
36:     close      REAL    NOT NULL,
37:     volume     REAL    NOT NULL,
38:     PRIMARY KEY (source, symbol, timeframe, open_time)
39: );
40: CREATE TABLE IF NOT EXISTS settings (
41:     key   TEXT PRIMARY KEY,
42:     value TEXT NOT NULL
43: );
44: CREATE TABLE IF NOT EXISTS drawings (
45:     id         INTEGER PRIMARY KEY AUTOINCREMENT,
46:     source     TEXT    NOT NULL,
47:     symbol     TEXT    NOT NULL,
48:     timeframe  TEXT    NOT NULL,
49:     kind       TEXT    NOT NULL,
50:     points     TEXT    NOT NULL
51: );
52: CREATE INDEX IF NOT EXISTS idx_drawings
53:     ON drawings (source, symbol, timeframe);
```

## tickview/logic/cache.py lines 100-127

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```sql
100:     ON fetched_ranges (source, symbol, timeframe);
101: -- Alerty (jako v TradingView): stav ve sloupcích, definice (podmínka, cíl,
102: -- trigger, expirace, zpráva, notifikace) jako JSON ve sloupci spec
103: CREATE TABLE IF NOT EXISTS alerts (
104:     id            INTEGER PRIMARY KEY AUTOINCREMENT,
105:     source        TEXT    NOT NULL,
106:     symbol        TEXT    NOT NULL,
107:     timeframe     TEXT    NOT NULL,
108:     spec          TEXT    NOT NULL,
109:     active        INTEGER NOT NULL DEFAULT 1,
110:     status        TEXT    NOT NULL DEFAULT 'active',
111:     created_at    INTEGER NOT NULL,
112:     last_fired_at INTEGER,
113:     fire_count    INTEGER NOT NULL DEFAULT 0
114: );
115: -- Historie spuštěných alertů (log) včetně výsledku odeslání notifikací
116: CREATE TABLE IF NOT EXISTS alert_log (
117:     id         INTEGER PRIMARY KEY AUTOINCREMENT,
118:     alert_id   INTEGER NOT NULL,
119:     fired_at   INTEGER NOT NULL,
120:     source     TEXT    NOT NULL,
121:     symbol     TEXT    NOT NULL,
122:     timeframe  TEXT    NOT NULL,
123:     price      REAL    NOT NULL,
124:     message    TEXT    NOT NULL,
125:     delivery   TEXT,
126:     seen       INTEGER NOT NULL DEFAULT 0
127: );
```

## tickview/logic/cache.py lines 160-178

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
160: DEFAULT_WATCHLIST_NAME = "Watchlist"
161: 
162: # Migrace pro starší databáze: sloupce color, text a options (JSON se šířkou
163: # a stylem čáry) v tabulce drawings, indicators v replay_sessions a sekce
164: # s vlastním pořadím (section_id, position ve watchlist_items, free_position
165: # = pořadí skupiny symbolů bez sekce ve watchlists), layout v drawings
166: # (id uloženého rozložení, ke kterému kresba patří) – přidané
167: # dodatečně, CREATE TABLE IF NOT EXISTS je do existující tabulky nepřidá
168: _MIGRATIONS = """
169: ALTER TABLE drawings ADD COLUMN color TEXT;
170: ALTER TABLE drawings ADD COLUMN text TEXT;
171: ALTER TABLE drawings ADD COLUMN options TEXT;
172: ALTER TABLE replay_sessions ADD COLUMN indicators TEXT NOT NULL DEFAULT '{}';
173: ALTER TABLE watchlist_items ADD COLUMN section_id INTEGER;
174: ALTER TABLE watchlist_items ADD COLUMN position INTEGER;
175: ALTER TABLE watchlists ADD COLUMN free_position INTEGER NOT NULL DEFAULT 0;
176: ALTER TABLE drawings ADD COLUMN layout TEXT NOT NULL DEFAULT '';
177: CREATE INDEX IF NOT EXISTS idx_drawings_layout ON drawings (layout);
178: """
```

## tickview/logic/cache.py lines 190-217

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
190: class KlineCache:
191:     """Ukládá svíčky a nastavení do SQLite; operace jsou serializované zámkem."""
192: 
193:     def __init__(self, db_path):
194:         self._db_path = str(db_path)
195:         self._conn: Optional[sqlite3.Connection] = None
196:         self._lock = asyncio.Lock()
197:         # True = init() databázi teprve založil (první spuštění po instalaci)
198:         self.created = False
199: 
200:     async def init(self) -> None:
201:         """Otevře databázi a vytvoří schéma (volá se při startu aplikace)."""
202:         async with self._lock:
203:             # check_same_thread=False: operace posíláme do to_thread, vždy pod zámkem
204:             self._conn = await asyncio.to_thread(
205:                 sqlite3.connect, self._db_path, check_same_thread=False
206:             )
207:             # Databáze bez tabulky settings je nová = první spuštění po instalaci
208:             # (aktualizace aplikace složku data/ zachová)
209:             self.created = not await asyncio.to_thread(self._table_exists_sync, "settings")
210:             # WAL a synchronous=NORMAL: commit bez čekání na fsync celé databáze
211:             # (zápisy cache při načítání grafu, scanneru a alertů jsou rychlejší);
212:             # při pádu systému se ztratí nanejvýš poslední transakce, ne integrita
213:             await asyncio.to_thread(self._conn.execute, "PRAGMA journal_mode=WAL")
214:             await asyncio.to_thread(self._conn.execute, "PRAGMA synchronous=NORMAL")
215:             await asyncio.to_thread(self._conn.executescript, _SCHEMA)
216:             await asyncio.to_thread(self._migrate_sync)
217: 
```

## tickview/logic/cache.py lines 486-517

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
486:     # Kresby patří k symbolu v rámci uloženého rozložení (jako v TradingView)
487:     # a jsou vidět na všech timeframech podle své viditelnosti; sloupec
488:     # timeframe drží jen timeframe, na kterém kresba vznikla, sloupec layout
489:     # id rozložení ('' = kresby replaye, které patří k session)
490: 
491:     async def load_drawings(self, source: str, symbol: str, layout: str = "") -> list[dict]:
492:         """Vrátí kresby uložené k symbolu v rozložení layout (všechny timeframy), seřazené podle id."""
493:         rows = await self._run(self._load_drawings_sync, source, symbol, layout)
494:         # body kresby jsou uložené jako JSON (čas v sekundách UTC + cena)
495:         return [
496:             {
497:                 "id": row[0],
498:                 "kind": row[1],
499:                 "points": json.loads(row[2]),
500:                 "color": row[3],
501:                 "text": row[4],
502:                 # Vzhled kresby (šířka, styl čáry); starší kresby ho nemají
503:                 "options": json.loads(row[5]) if row[5] else {},
504:             }
505:             for row in rows
506:         ]
507: 
508:     def _load_drawings_sync(self, source: str, symbol: str, layout: str):
509:         cur = self._conn.execute(
510:             """
511:             SELECT id, kind, points, color, text, options FROM drawings
512:             WHERE source = ? AND symbol = ? AND layout = ?
513:             ORDER BY id
514:             """,
515:             (source, symbol, layout),
516:         )
517:         return cur.fetchall()
```

## tickview/logic/cache.py lines 519-564

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
519:     async def add_drawing(
520:         self,
521:         source: str,
522:         symbol: str,
523:         timeframe: str,
524:         kind: str,
525:         points: list[dict],
526:         color: Optional[str] = None,
527:         text: Optional[str] = None,
528:         options: Optional[dict] = None,
529:         layout: str = "",
530:     ) -> int:
531:         """Uloží jednu kresbu (typ + body + barva + volitelný text a volby); vrátí její id.
532: 
533:         Parametry:
534:             timeframe: timeframe, na kterém kresba vznikla (zobrazení řídí viditelnost v options).
535:             layout: id uloženého rozložení kresby ('' = kresba replaye).
536:         """
537:         async with self._lock:
538:             return await asyncio.to_thread(
539:                 self._add_drawing_sync, source, symbol, timeframe, kind, points, color, text, options, layout
540:             )
541: 
542:     def _add_drawing_sync(
543:         self,
544:         source: str,
545:         symbol: str,
546:         timeframe: str,
547:         kind: str,
548:         points: list[dict],
549:         color: Optional[str],
550:         text: Optional[str],
551:         options: Optional[dict],
552:         layout: str,
553:     ) -> int:
554:         # Volby (šířka, styl čáry, písmo, viditelnost) jako JSON; bez voleb NULL jako u starších kreseb
555:         cur = self._conn.execute(
556:             """
557:             INSERT INTO drawings (source, symbol, timeframe, kind, points, color, text, options, layout)
558:             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
559:             """,
560:             (source, symbol, timeframe, kind, json.dumps(points), color, text,
561:              json.dumps(options) if options else None, layout),
562:         )
563:         self._conn.commit()
564:         return int(cur.lastrowid)
```

## tickview/logic/cache.py lines 672-688

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
672:     async def get_drawing(self, drawing_id: int) -> Optional[dict]:
673:         """Vrátí kresbu podle id {"id", "source", "symbol", "timeframe", "kind", "points"}, nebo None."""
674:         row = await self._run(
675:             lambda: self._conn.execute(
676:                 "SELECT id, source, symbol, timeframe, kind, points FROM drawings WHERE id = ?", (drawing_id,)
677:             ).fetchone()
678:         )
679:         if not row:
680:             return None
681:         return {
682:             "id": row[0],
683:             "source": row[1],
684:             "symbol": row[2],
685:             "timeframe": row[3],
686:             "kind": row[4],
687:             "points": json.loads(row[5]),
688:         }
```

## tickview/logic/cache.py lines 722-725

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
722:     async def _run(self, func, *args):
723:         # Synchronní operace nad databází ve vlákně, pod zámkem
724:         async with self._lock:
725:             return await asyncio.to_thread(func, *args)
```

## tickview/logic/cache.py lines 800-803

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
800:     def _execute_sync(self, sql: str, params: tuple) -> None:
801:         # Jeden zápisový příkaz s potvrzením
802:         self._conn.execute(sql, params)
803:         self._conn.commit()
```

## tickview/logic/cache.py lines 924-1114

URL: https://raw.githubusercontent.com/svopex/TickView/8056c2f193ebdfdf64c2223ac44e1ebc7756013a/tickview/logic/cache.py

```python
924:     # ---------- alerty ----------
925: 
926:     # Sloupce tabulky alerts v pořadí, v jakém je čte _alert_from_row
927:     _ALERT_COLUMNS = "id, source, symbol, timeframe, spec, active, status, created_at, last_fired_at, fire_count"
928: 
929:     @staticmethod
930:     def _alert_from_row(row) -> dict:
931:         # Řádek tabulky alerts → slovník alertu (definice ze sloupce spec + stav)
932:         alert = json.loads(row[4])
933:         alert.update(
934:             {
935:                 "id": row[0],
936:                 "source": row[1],
937:                 "symbol": row[2],
938:                 "timeframe": row[3],
939:                 "active": bool(row[5]),
940:                 "status": row[6],
941:                 "created_at": row[7],
942:                 "last_fired_at": row[8],
943:                 "fire_count": row[9],
944:             }
945:         )
946:         return alert
947: 
948:     async def alerts(self, active_only: bool = False) -> list[dict]:
949:         """Vrátí alerty (nejnovější první); active_only = jen aktivní (pro vyhodnocení)."""
950:         where = "WHERE active = 1" if active_only else ""
951:         rows = await self._run(
952:             lambda: self._conn.execute(f"SELECT {self._ALERT_COLUMNS} FROM alerts {where} ORDER BY id DESC").fetchall()
953:         )
954:         return [self._alert_from_row(row) for row in rows]
955: 
956:     async def get_alert(self, alert_id: int) -> Optional[dict]:
957:         """Vrátí alert podle id, nebo None."""
958:         row = await self._run(
959:             lambda: self._conn.execute(f"SELECT {self._ALERT_COLUMNS} FROM alerts WHERE id = ?", (alert_id,)).fetchone()
960:         )
961:         return self._alert_from_row(row) if row else None
962: 
963:     async def save_alert(self, spec: dict, alert_id: Optional[int] = None, now_ms: Optional[int] = None) -> int:
964:         """Uloží definici alertu (normalize_alert); nový alert i upravený se (znovu) aktivuje.
965: 
966:         Parametry:
967:             spec: definice alertu včetně source, symbol a timeframe.
968:             alert_id: id upravovaného alertu (None = nový).
969:             now_ms: čas vytvoření (výchozí aktuální čas).
970:         """
971:         definition = {key: value for key, value in spec.items() if key not in ("source", "symbol", "timeframe")}
972:         payload = json.dumps(definition)
973:         created_at = now_ms if now_ms is not None else utc_now_ms()
974: 
975:         def save_sync() -> int:
976:             if alert_id is None:
977:                 cur = self._conn.execute(
978:                     "INSERT INTO alerts (source, symbol, timeframe, spec, created_at) VALUES (?, ?, ?, ?, ?)",
979:                     (spec["source"], spec["symbol"], spec["timeframe"], payload, created_at),
980:                 )
981:                 new_id = int(cur.lastrowid)
982:             else:
983:                 # Úprava alert znovu zapne (jako v TradingView po uložení změn)
984:                 self._conn.execute(
985:                     "UPDATE alerts SET source = ?, symbol = ?, timeframe = ?, spec = ?, active = 1, status = 'active' "
986:                     "WHERE id = ?",
987:                     (spec["source"], spec["symbol"], spec["timeframe"], payload, alert_id),
988:                 )
989:                 new_id = alert_id
990:             self._conn.commit()
991:             return new_id
992: 
993:         return await self._run(save_sync)
994: 
995:     async def set_alert_state(
996:         self,
997:         alert_id: int,
998:         active: bool,
999:         status: str,
1000:         fired_at: Optional[int] = None,
1001:     ) -> None:
1002:         """Změní stav alertu; s fired_at zaznamená i spuštění (čas a počet)."""
1003:         if fired_at is None:
1004:             sql = "UPDATE alerts SET active = ?, status = ? WHERE id = ?"
1005:             params: tuple = (int(active), status, alert_id)
1006:         else:
1007:             sql = "UPDATE alerts SET active = ?, status = ?, last_fired_at = ?, fire_count = fire_count + 1 WHERE id = ?"
1008:             params = (int(active), status, fired_at, alert_id)
1009:         await self._run(self._execute_sync, sql, params)
1010: 
1011:     async def delete_alert(self, alert_id: int) -> None:
1012:         """Smaže alert (záznamy v logu zůstanou)."""
1013:         await self._run(self._execute_sync, "DELETE FROM alerts WHERE id = ?", (alert_id,))
1014: 
1015:     async def bulk_alerts(self, action: str) -> int:
1016:         """Hromadná akce nad alerty jedním příkazem; vrátí počet dotčených alertů.
1017: 
1018:         Parametry:
1019:             action: restart_inactive (spustí neaktivní), stop_all (pozastaví
1020:                 aktivní), remove_inactive (smaže neaktivní) nebo remove_all.
1021:         """
1022:         statements = {
1023:             "restart_inactive": "UPDATE alerts SET active = 1, status = 'active' WHERE active = 0",
1024:             "stop_all": "UPDATE alerts SET active = 0, status = 'paused' WHERE active = 1",
1025:             "remove_inactive": "DELETE FROM alerts WHERE active = 0",
1026:             "remove_all": "DELETE FROM alerts",
1027:         }
1028:         if action not in statements:
1029:             raise ValueError(tr("Neznámá hromadná akce alertů: {action}").format(action=action))
1030: 
1031:         def bulk_sync() -> int:
1032:             count = self._conn.execute(statements[action]).rowcount
1033:             self._conn.commit()
1034:             return count
1035: 
1036:         return await self._run(bulk_sync)
1037: 
1038:     async def add_alert_log(self, entry: dict) -> None:
1039:         """Zapíše spuštění alertu do logu.
1040: 
1041:         Parametry:
1042:             entry: {"alert_id", "fired_at", "source", "symbol", "timeframe",
1043:                 "price", "message", "delivery"} – delivery je seznam výsledků
1044:                 odeslání notifikací (uloží se jako JSON).
1045:         """
1046:         await self._run(
1047:             self._execute_sync,
1048:             "INSERT INTO alert_log (alert_id, fired_at, source, symbol, timeframe, price, message, delivery) "
1049:             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
1050:             (
1051:                 entry["alert_id"],
1052:                 entry["fired_at"],
1053:                 entry["source"],
1054:                 entry["symbol"],
1055:                 entry["timeframe"],
1056:                 entry["price"],
1057:                 entry["message"],
1058:                 json.dumps(entry.get("delivery") or []),
1059:             ),
1060:         )
1061: 
1062:     async def alert_log(self, limit: int = 200) -> list[dict]:
1063:         """Vrátí posledních limit spuštění alertů (nejnovější první).
1064: 
1065:         Záznam nese id (pro označení přečtení) a seen (uživatel ho v logu
1066:         rozklikl).
1067:         """
1068:         rows = await self._run(
1069:             lambda: self._conn.execute(
1070:                 "SELECT alert_id, fired_at, source, symbol, timeframe, price, message, delivery, id, seen "
1071:                 "FROM alert_log ORDER BY id DESC LIMIT ?",
1072:                 (limit,),
1073:             ).fetchall()
1074:         )
1075:         return [
1076:             {
1077:                 "alert_id": row[0],
1078:                 "fired_at": row[1],
1079:                 "source": row[2],
1080:                 "symbol": row[3],
1081:                 "timeframe": row[4],
1082:                 "price": row[5],
1083:                 "message": row[6],
1084:                 "delivery": json.loads(row[7] or "[]"),
1085:                 "id": row[8],
1086:                 "seen": bool(row[9]),
1087:             }
1088:             for row in rows
1089:         ]
1090: 
1091:     async def unseen_alert_log_count(self, limit: int = 200) -> int:
1092:         """Počet nepřečtených záznamů mezi posledními limit spuštěními
1093:         (stejné okno jako alert_log(), aby počet odpovídal zobrazenému logu).
1094:         """
1095:         # Vnitřní dotaz vybere posledních limit záznamů, vnější spočítá nepřečtené
1096:         row = await self._run(
1097:             lambda: self._conn.execute(
1098:                 "SELECT COUNT(*) FROM (SELECT seen FROM alert_log ORDER BY id DESC LIMIT ?) WHERE seen = 0",
1099:                 (limit,),
1100:             ).fetchone()
1101:         )
1102:         return row[0]
1103: 
1104:     async def mark_alert_log_seen(self, entry_id: int) -> None:
1105:         """Označí záznam logu jako přečtený (klik na řádek v logu).
1106: 
1107:         Parametry:
1108:             entry_id: id záznamu z alert_log().
1109:         """
1110:         await self._run(self._execute_sync, "UPDATE alert_log SET seen = 1 WHERE id = ?", (entry_id,))
1111: 
1112:     async def clear_alert_log(self) -> None:
1113:         """Vymaže log spuštěných alertů."""
1114:         await self._run(self._execute_sync, "DELETE FROM alert_log", ())
```
