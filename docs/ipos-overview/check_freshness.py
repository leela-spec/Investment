"""Read-only freshness check for IPOS. Changes nothing.

Run from the repo root:
    .venv\\Scripts\\python.exe -I docs\\ipos-overview\\check_freshness.py

Prints, for each of the 22 series, the newest observation date in the warehouse and
flags any older than 14 days. Then prints the age of the portfolio files, the research
register and the email poller status.
"""
import datetime as dt
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
today = dt.date.today()

con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
rows = con.execute(
    "select series_id, max(obs_date) from fact_observation "
    "where vintage_id not like 'synthetic@%' group by 1 order by 2, 1"
).fetchall()
print(f"Today {today}. Series by newest real observation (older than 14 days = STALE):")
stale = 0
for sid, last in rows:
    age = (today - last).days
    flag = "STALE" if age > 14 else "ok"
    stale += flag == "STALE"
    print(f"  {sid:12s} {last}  {age:4d} days  {flag}")
print(f"{stale} of {len(rows)} series stale.\n")

print("Portfolio input files (data/inbox):")
for p in sorted((ROOT / "data" / "inbox").glob("*")):
    if p.is_file():
        age = (today - dt.date.fromtimestamp(p.stat().st_mtime)).days
        print(f"  {p.name}  modified {age} days ago")

reg = ROOT / "data" / "action_watch_register.json"
if reg.exists():
    d = json.loads(reg.read_text(encoding="utf-8-sig"))
    print(f"\nResearch register: {len(d.get('items', []))} items, updated_at {d.get('updated_at')}")

st = ROOT / "data" / "exports" / "email_fetch_status.json"
if st.exists():
    s = json.loads(st.read_text(encoding="utf-8-sig"))
    print(f"Email poller last run: {s.get('timestamp')} success={s.get('success')} new={s.get('new_ingested')}")

au = ROOT / "data" / "exports" / "automation_status.json"
if au.exists():
    a = json.loads(au.read_text(encoding="utf-8-sig"))
    print(f"Weekly run last: {a.get('last_run_timestamp')} status={a.get('execution_status')}")
