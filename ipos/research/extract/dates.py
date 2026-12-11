"""Resolve a horizon phrase copied from the text to an ISO date by code (the LLM never writes dates)."""

from __future__ import annotations

import datetime as dt
import re

MONTHS = {"januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7, "august": 8,
          "september": 9, "oktober": 10, "november": 11, "dezember": 12}
WEEKDAYS = {"montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4, "samstag": 5, "sonntag": 6}
_DAY_MONTH = re.compile(r"(\d{1,2})\.\s*(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?", re.I)
_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)")
_WEEKDAY = re.compile(r"\b(" + "|".join(WEEKDAYS) + r")\b", re.I)


def resolve_horizon(phrase: str | None, issue: str | dt.date | None) -> tuple[str | None, str]:
    """(ISO date or None, note). Day+month and weekday phrases only; a month alone, a quarter or a season gives None.
    Year rule: the first such date on or after the issue date (a January date in a November issue is next year)."""
    if not phrase:
        return None, "No horizon stated in the source."
    issue_d = dt.date.fromisoformat(issue) if isinstance(issue, str) else issue
    m = _NUMERIC.search(phrase)
    dates: list[dt.date] = []
    if m:
        try:
            dates.append(dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))))
        except ValueError:
            pass
    for m in _DAY_MONTH.finditer(phrase):
        day, mon, year = int(m.group(1)), MONTHS[m.group(2).lower()], m.group(3)
        if issue_d is None and not year:
            continue
        y = int(year) if year else issue_d.year
        try:
            d = dt.date(y, mon, day)
        except ValueError:
            continue
        if not year and issue_d and d < issue_d - dt.timedelta(days=14):
            d = d.replace(year=d.year + 1)
        dates.append(d)
    if dates:
        d = max(dates)
        return d.isoformat(), "Day and month stated in the source; year resolved by code from the issue date."
    wd = _WEEKDAY.findall(phrase)
    if wd and issue_d:
        target = max(WEEKDAYS[w.lower()] for w in wd)
        delta = (target - issue_d.weekday()) % 7 or 7
        d = issue_d + dt.timedelta(days=delta)
        return d.isoformat(), f"Weekday stated; resolved by code to the first such day after the issue date ({issue_d.isoformat()})."
    return None, "Horizon given without a day; code sets no date."
