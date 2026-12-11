"""Code extractors for the templated parts: index chart paragraphs, position pages (title ids + product table),
analyst targets and price levels in commentary, dated events, the author-position disclosure.
Output: candidate dicts (see `cand`); the gate verifies quotes and numbers, nothing here is trusted.
"""

from __future__ import annotations

import re

from ipos.research.extract.chunker import Chunk, norm

BROKERS = ["Jefferies", "Bernstein", "BTIG", "Citi", "Goldman Sachs", "Morgan Stanley", "UBS", "JPMorgan", "Deutsche Bank", "Barclays",
           "Berenberg", "Oppenheimer", "Melius Research", "Baird", "Mizuho", "BMO", "stock3", "4investors"]
INDEX_NAMES = {"NASDAQ 100": "Nasdaq 100", "RUSSELL 2000": "Russell 2000", "S&P 500": "S&P 500", "DOW JONES": "Dow Jones", "DAX": "DAX",
               "NASDAQ COMPOSITE": "Nasdaq Composite", "MDAX": "MDAX", "EURO STOXX 50": "Euro Stoxx 50"}
INDEX_IND = {"S&P 500": "SPX", "Nasdaq 100": "NDX", "Russell 2000": "RUT", "DAX": "DAX", "VIX": "VIXCLS", "Gold": "GOLD"}
NAME_CLUSTER = {"Nvidia": "TECHNOLOGY_AI", "Nebius": "TECHNOLOGY_AI", "AppLovin": "TECHNOLOGY_AI", "adesso": "TECHNOLOGY_AI",
                "Micron": "TECHNOLOGY_AI", "Broadcom": "TECHNOLOGY_AI", "Marvell": "TECHNOLOGY_AI", "CrowdStrike": "TECHNOLOGY_AI",
                "Palo Alto Networks": "TECHNOLOGY_AI", "Rheinmetall": "DEFENSE_INDUSTRIALS", "Siemens Energy": "DEFENSE_INDUSTRIALS",
                "Bitcoin": "CRYPTO_DIGITAL_ASSETS"}
CLUSTERS = ["TECHNOLOGY_AI", "CRYPTO_DIGITAL_ASSETS", "HEALTHCARE_BIOTECH", "ENERGY_COMMODITIES", "DEFENSE_INDUSTRIALS", "FINANCIALS_VALUE"]

_ABBREV = ("Mrd", "Mio", "ca", "bzw", "Nr", "z.B", "d.h", "u.a", "inkl", "ggf", "vs", "Dr", "St", "Tsd")
POINTS = re.compile(r"(?<![\d.,])\d{1,3}(?:\s?\.\s?\d{3})+(?:,\d+)?(?![\d])")
PRICE = re.compile(r"(?<![\d.,A-Za-z])(\d{1,3}(?:\.\d{3})*(?:,\d+)?|\d+)\s?(?=Dollar|USD|Euro|EUR|€|\$)", re.I)
PRICE_BEFORE = re.compile(r"[$€]\s?(\d{1,3}(?:\.\d{3})*(?:,\d+)?)")
DATE_WORDS = ("Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember")
DAY_MONTH = re.compile(r"\d{1,2}\.\s?(?:%s)" % DATE_WORDS)
WEEKDAY = re.compile(r"\b(?:Am |am )?(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag)\b")


def cand(chunk: str, ht: str, ptype: str | None, entity: str, direction: str, quote: str, why: str, **kw) -> dict:
    c = dict(chunk=chunk, ht=ht, ptype=ptype, entity=entity, dir=direction, q=quote, why=why, mag=None, hor=None, cond=None, conf=None,
             by="author", levels=[], inst=None, inst_ids={}, cluster=None, cls="macro", ind=[], basis=None, ev=None, fit=None,
             source="regex")
    c.update(kw)
    return c


def sentences(text: str) -> list[str]:
    parts, buf = [], ""
    toks = text.split(" ")
    for i, tok in enumerate(toks):
        buf = f"{buf} {tok}" if buf else tok
        if re.search(r"[.!?]$", tok) and i + 1 < len(toks):
            stem = tok.rstrip(".!?")
            nxt = toks[i + 1]
            if (re.fullmatch(r"\d{1,2}", stem) or stem in _ABBREV or (len(stem) == 1 and stem.isalpha())) and tok.endswith("."):
                continue
            if nxt[:1].isupper() or nxt[:1] in "„\"“":
                parts.append(buf)
                buf = ""
    if buf:
        parts.append(buf)
    return parts


def fit_quote(sentence: str, must_have: list[str], max_words: int = 30) -> str | None:
    """The sentence if short enough, else the smallest comma-clause window that holds every string in `must_have`."""
    if len(sentence.split()) <= max_words:
        return sentence
    clauses = re.split(r"(?<=,)\s+", sentence)
    best = None
    for i in range(len(clauses)):
        for j in range(i, len(clauses)):
            piece = " ".join(clauses[i:j + 1]).rstrip(",")
            if all(m in piece for m in must_have) and len(piece.split()) <= max_words:
                if best is None or len(piece) < len(best):
                    best = piece
    return best


def split_head(chunk: Chunk) -> tuple[str, str]:
    """(heading title, body without it)."""
    title = chunk.title.split(" / ")[-1]
    body = chunk.text
    i = body.find(title)
    return title, (body[i + len(title):].strip() if 0 <= i < 200 else body)


# ------------------------------------------------------------------ index chart paragraphs
_KIND_RULES = [("support", r"Unterst[üu]tzung"), ("resistance", r"Widerst|Hürde"), ("target", r"Ziel|in Richtung|Weg"),
               ("invalidation", r"Rückfall unter|eintrüben"), ("low", r"Tief|gefallen|eingebrochen|bis auf"),
               ("close", r"Schlusskurs|schloss"), ("ma200", r"200\s?-?\s?Tage|200er"), ("ma50", r"50\s?-?\s?Tage")]


def _level_kind(sentence: str, start: int) -> str:
    before = sentence[max(0, start - 70):start]
    best, best_end = None, -1
    for kind, pat in _KIND_RULES:
        for m in re.finditer(pat, before):
            if m.end() > best_end:
                best, best_end = kind, m.end()
    if best:
        return best
    for kind, pat in _KIND_RULES[:5]:
        if re.search(pat, sentence):
            return kind
    return "level"


def _trend_dir(s: str) -> str:
    if re.search(r"(leicht |noch |klar |weiter )?negativ", s) and not re.search(r"Positiv ist", s):
        return "down"
    if re.search(r"Positiv ist|nach oben (gedreht|zeigt)", s):
        return "up"
    return "neutral"


def index_analysis(chunk: Chunk) -> list[dict]:
    title, body = split_head(chunk)
    m = re.match(r"^ZUM (.+):$", title)
    raw = m.group(1).strip() if m else title
    entity = INDEX_NAMES.get(raw, raw.title())
    out = []
    for s in sentences(body):
        nums = [n for n in POINTS.findall(s)]
        has_trend = "Goersch-Trend" in s or "Goersch -Trend" in s
        key = re.search(r"Unterst[üu]tzung|Widerst|Hürde|Ziel|in Richtung|Rückfall unter|eintrüben|Tief |bis auf|Rekordhoch|Schlusskurs|schloss", s)
        if key and key.group(0) == "schloss" and "Linie" not in s:
            continue
        if has_trend:
            q = fit_quote(s, ["Trend"])
            if q:
                out.append(cand(chunk.id, "sector_call", "chart_levels", entity, _trend_dir(s), q,
                                f"The author's trend reading for {entity}; it is his own indicator, IPOS does not compute it.",
                                cls="index", ind=[INDEX_IND[entity]] if entity in INDEX_IND else [], fit="nearest",
                                inst=None, rule="trend"))
            continue
        if not nums or not key:
            continue
        groups = [nums] if fit_quote(s, nums) else [[n] for n in nums]
        for grp in groups:
            _index_level_record(out, chunk, entity, s, grp)
    return out


def _index_level_record(out: list, chunk: Chunk, entity: str, s: str, nums: list[str]) -> None:
    if True:
        q = fit_quote(s, nums)
        if not q:
            out.append(cand(chunk.id, "sector_call", "chart_levels", entity, "neutral", s, "", cls="index", reject="quote over 30 words"))
            return
        levels = []
        for n in nums:
            pos = s.find(n)
            levels.append({"kind": _level_kind(s, pos), "value_text": n, "unit": "points", "basis": "underlying", "source_chunk": None})
        kinds = {lv["kind"] for lv in levels}
        direction = "down" if "invalidation" in kinds else ("up" if "target" in kinds else "neutral")
        cond = None
        mc = re.match(r"^((?:Gelingt|Sollte|Wenn|Ein Rückfall)[^,]*),", q)
        if mc:
            cond = mc.group(1) if not q.startswith("Ein Rückfall") else None
        out.append(cand(chunk.id, "sector_call", "chart_levels", entity, direction, q,
                        f"{entity}: " + ", ".join(sorted(kinds - {'level'}) or ["level"]) + " from the source's chart analysis; compare with the IPOS reading.",
                        levels=levels, cond=cond, cls="index", ind=[INDEX_IND[entity]] if entity in INDEX_IND else [], fit="nearest",
                        rule="levels"))


# ------------------------------------------------------------------ position pages
_TABLE_LABELS = ["Gekauft am", "Aktueller Kurs", "Aktuelle Performance", "Performance", "Aktueller Stopp", "Stopp Loss", "Gewinnziel",
                 "Max Auszahlung", "Basispreis", "Abstand Cap", "Cap", "Bewertungstag", "Kauf Market @", "Emittent", "Basiswert",
                 "Long/Short", "ISIN", "WKN"]
_LABEL_RE = re.compile(r"(?<![A-Za-zäöü])(" + "|".join(re.escape(x) for x in sorted(_TABLE_LABELS, key=len, reverse=True)) + r")(?![A-Za-zäöü])")
_NUM = r"[$€]?\s?-?\d{1,3}(?:\.\d{3})*(?:,\d+)?\s?[€$%]?|\d{2}\.\d{2}\.\d{4}"


def parse_title(title: str, body: str) -> dict:
    m = re.match(r"^(.+?)\s*\((LONG|SHORT)\)\s*\|\s*(.*)$", title)
    if not m:
        return {}
    name_raw, side, rest = m.group(1).strip(), m.group(2).upper(), m.group(3)
    toks = name_raw.split()
    if len(toks) > 1 and len(toks[-1]) == 1:
        toks[-2:] = [toks[-2] + toks[-1]]
    name_clean = " ".join(toks)
    pat = r"\s*".join(re.escape(t) for t in name_clean.split())
    spelled = next((m for m in re.finditer(pat, body, re.I) if not m.group(0).isupper()), None)
    name = spelled.group(0) if spelled else name_clean.title()
    ids: dict = {}
    mb = re.search(r"BASISWERT:\s*([A-Z0-9/]+)", rest)
    if mb:
        ids["basiswert"] = mb.group(1)
    ma = re.search(r"WKN\s?-?AKTIE:\s*([A-Z0-9]{6})", rest)
    if ma:
        ids["wkn_aktie"] = ma.group(1)
    ms = re.search(r"WKN\s?-?SCHEIN:\s*([A-Z0-9]{6}(?:\s*&\s*[A-Z0-9]{6})*)", rest)
    if ms:
        ids["wkn_schein"] = [x.strip() for x in ms.group(1).split("&")]
    return {"name": name, "side": side, "ids": ids}


def parse_table(text: str) -> list[dict]:
    """[{label, start, end, value}] in text order; value is the text up to the next label."""
    marks = [(m.start(), m.end(), m.group(1)) for m in _LABEL_RE.finditer(text)]
    out = []
    for i, (s, e, lab) in enumerate(marks):
        nxt = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out.append({"label": lab, "start": s, "end": e, "stop": nxt, "value": text[e:nxt].strip()})
    return out


def _numbers(value: str) -> list[str]:
    return re.findall(r"-?\d{1,3}(?:\s?\.\s?\d{3})+(?:,\d+)?|-?\d+,\d+|-?\d{2,}", re.sub(r"\d{2}\.\d{2}\.\d{4}", " ", value))


def _setup_quote(table_text: str, fields: list[dict]) -> str | None:
    start_field = next((f for f in fields if f["label"] == "Gekauft am"), None) or next((f for f in fields if f["label"] == "Cap"), None)
    if not start_field:
        return None
    s = start_field["start"]
    end = None
    for f in fields:
        if f["start"] < s or f["label"] in ("Emittent", "Basiswert", "Long/Short", "ISIN", "WKN"):
            continue
        piece = table_text[s:f["stop"]].strip()
        if f["label"] == "Kauf Market @":
            piece = table_text[s:f["stop"]].strip()
        if len(piece.split()) <= 30:
            end = f["stop"]
        else:
            break
    return table_text[s:end].strip() if end else None


def position_page(chunk: Chunk) -> list[dict]:
    title, body = split_head(chunk)
    info = parse_title(title, chunk.text)
    if not info:
        return []
    k = body.find("PRODUKTINFORMATIONEN")
    commentary = body[:k].strip() if k >= 0 else body
    table = body[k + len("PRODUKTINFORMATIONEN"):] if k >= 0 else ""
    h = table.find("Hinweis:")
    table = table[:h].strip() if h >= 0 else table.strip()
    name, ids = info["name"], info["ids"]
    base = dict(inst=name, inst_ids=ids, cluster=NAME_CLUSTER.get(name), cls="stock", fit="nearest")
    out = []
    fields = parse_table(table)
    q = _setup_quote(table, fields)
    if q:
        levels = []
        for f in fields:
            lab, vals = f["label"], _numbers(f["value"])
            if lab == "Gekauft am":
                v = re.search(r"bei\s+(.+)$", f["value"])
                vals = _numbers(v.group(1)) if v else []
                kind, basis = "entry", "certificate"
            elif lab == "Kauf Market @":
                kind, basis = "entry", "certificate"
            elif lab == "Aktueller Kurs":
                kind, basis = "last", "certificate"
            elif lab in ("Aktueller Stopp", "Stopp Loss"):
                kind, basis = "stop", "certificate"
            elif lab == "Gewinnziel":
                kind, basis = "target", "certificate"
            elif lab == "Basispreis":
                kind, basis = "base_price", "underlying"
            elif lab == "Cap":
                kind, basis = "cap", "underlying"
            else:
                continue
            for j, v in enumerate(vals):
                if lab == "Aktueller Kurs" and chunk.sub_kind == "new_order":
                    continue
                unit = "USD" if f["value"].lstrip().startswith("$") or "USD" in f["value"] else "EUR"
                levels.append({"kind": kind + (f"_{j + 1}" if len(vals) > 1 else ""), "value_text": v, "unit": unit, "basis": basis,
                               "source_chunk": None})
        ent_dir = "up" if info["side"] == "LONG" else "down"
        is_new = chunk.sub_kind == "new_order"
        out.append(cand(chunk.id, "single_name_idea", "position_setup", name, ent_dir, q,
                        f"The author's {'new order' if is_new else 'open position'} in {name}: product table with entry, stop, target or cap "
                        f"(certificate prices, not stock prices).",
                        levels=levels, basis="certificate_price_EUR", expnote="Position table of the source; no horizon. Stop and target are "
                        "prices of the certificate, not of the underlying.", rule="table", **base))
    for s in sentences(commentary):
        out += _commentary_sentence(chunk, s, base)
    return out


def _price_numbers(s: str) -> list[str]:
    s2 = re.sub(DAY_MONTH, " ", s)
    s2 = re.sub(r"\d+(?:,\d+)?\s?%", " ", s2)
    found = [m.group(1) for m in PRICE.finditer(s2)] + PRICE_BEFORE.findall(s2)
    for pm in re.finditer(r"\((\d[\d.,]*) und (\d[\d.,]*)\s?(?:Euro|Dollar|USD|EUR)", s2):
        found += [pm.group(1), pm.group(2)]
    bare = re.search(r"Marken?\s+([\d,.]+)\s+und\s+([\d,.]+)", s2)
    if bare:
        found += [bare.group(1), bare.group(2)]
    out, seen = [], set()
    for f in found:
        if f not in seen and f not in ("0",):
            seen.add(f)
            out.append(f)
    return out


def _commentary_sentence(chunk: Chunk, s: str, base: dict) -> list[dict]:
    out = []
    name = base["inst"]
    nums = _price_numbers(s)
    if re.search(r"Kursziel|Outperform|\bBuy\b|\bHold\b|Kaufempfehlung|Overweight|auf Kaufen hoch|Ziel \d", s):
        ns = re.sub(r"\s+", "", s)
        by = next((b for b in BROKERS if re.sub(r"\s+", "", b) in ns), None)
        if by is None and re.search(r"durchschnittliche Kursziel", s):
            by = "Analyst consensus (as cited)"
        if by:
            q = fit_quote(s, nums[:1])
            lv = [{"kind": "analyst_target", "value_text": n, "unit": "USD" if "Dollar" in s or "USD" in s else "EUR", "basis": "underlying",
                   "source_chunk": None} for n in nums[:1]] if re.search(r"Kursziel|Ziel \d", s) else []
            d = "neutral" if re.search(r"\bHold\b", s) else "up"
            if q:
                out.append(cand(chunk.id, "single_name_idea", "analyst_rating", name, d, q,
                                f"{by}: rating or price target for {name} (third-party view, not the author's).", by=by, levels=lv,
                                rule="analyst", **base | {"cls": "stock"}))
            return out
    if nums and re.search(r"Unterst[üu]tzung|Widerst|Ausbruch|Marke|Hürde|überschritten|zurückerobern|\b200er\b|Tief von|Doppelboden|Zone", s):
        q = fit_quote(s, nums)
        if q:
            lv = []
            for n in nums:
                kind = _level_kind(s, s.find(n))
                lv.append({"kind": kind, "value_text": n, "unit": "USD" if re.search(r"Dollar|USD|\$", s) else "EUR", "basis": "underlying",
                           "source_chunk": None})
            d = "up" if re.search(r"Ausbruch|zurückerobern|überschritten|fortsetzen|verbessern", s) else "neutral"
            out.append(cand(chunk.id, "single_name_idea", "chart_levels", name, d, q,
                            f"{name}: price levels from the source's chart comment.", levels=lv, rule="levels", expnote=None,
                            **base | {"cls": "stock"}))
    return out


# ------------------------------------------------------------------ disclosure, events
def disclosure(chunk: Chunk) -> list[dict]:
    out = []
    for m in re.finditer(r"([A-ZÄÖÜ][a-zäöüß]+ [A-ZÄÖÜ][a-zäöüß]+) selbst hält momentan (Long|Short)[- ]Positionen in ([A-ZÄÖÜ][\w&\-]+)", chunk.text):
        out.append(cand(chunk.id, "single_name_idea", "position_setup", m.group(3), "up" if m.group(2) == "Long" else "down",
                        m.group(0), f"The only mention of {m.group(3)}: the author discloses a {m.group(2).lower()} position, with no level or target.",
                        inst=m.group(3), cluster=NAME_CLUSTER.get(m.group(3)), cls="stock", fit="nearest", rule="disclosure"))
    return out


_EVENT_KEYS = ("Anhörung", "Hauptversammlung", "Sitzung", "Konferenz", "endet", "ausläuft", "läuft aus", "Treffen", "Quartalszahlen",
               "Arbeitsmarktbericht", "ISM", "Verbraucherpreise", "Schweigeperiode", "Übergangsfinanzierung", "Messe", "erwartet werden")


def calendar_events(chunk: Chunk, issue: str) -> list[dict]:
    from ipos.research.extract.dates import resolve_horizon
    out = []
    for s in sentences(chunk.text):
        dm = list(DAY_MONTH.finditer(s))
        mdate = dm[-1] if dm else WEEKDAY.search(s)
        key = next((k for k in _EVENT_KEYS if k in s), None)
        if not mdate or not key:
            continue
        iso, _ = resolve_horizon(mdate.group(0), issue)
        if not iso:
            continue
        q = fit_quote(s, [mdate.group(0)])
        if not q:
            continue
        ment = re.search(re.escape(key) + r"(?: (?:von|der|des|im|für) [A-ZÄÖÜ][\w&.\-]+)?", s)
        entity = (ment.group(0) if ment else key).strip()
        out.append(cand(chunk.id, "dated_risk_event", None, entity, "neutral", q,
                        f"Dated event named in the week-ahead text: {entity} ({mdate.group(0).strip()}).",
                        hor=mdate.group(0).strip(), cls="event", fit="native", rule="event"))
    return out


def run_regex(chunk: Chunk, issue: str) -> list[dict]:
    if "regex" not in chunk.extractors:
        return []
    if chunk.sub_kind == "chart_analysis":
        return index_analysis(chunk)
    if chunk.sub_kind in ("open_position", "new_order"):
        return position_page(chunk)
    if chunk.sub_kind == "disclosure":
        return disclosure(chunk)
    if chunk.sub_kind == "calendar":
        return calendar_events(chunk, issue)
    return []
