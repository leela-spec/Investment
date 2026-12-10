"""DIGEST tests (T-DIGEST-01..08). Event rows go through the real EVENTS code into a real Postgres schema (conftest `pg`);
their texts follow the real LINEEVAL and OPS formats. The Telegram HTTP layer is stubbed at `requests.post`, so the real
`send_telegram_message` runs. The token is a placeholder, never a real secret. Time is a fixed `now` argument."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
import requests

from ipos.alerts import digest as dg
from ipos.alerts import events as ev

UTC = timezone.utc
NOW = datetime(2026, 12, 9, 17, 30, tzinfo=UTC)  # 18:30 Berlin
RUN = uuid4()
TOKEN = "123456:PLACEHOLDER-token-not-a-secret"
ENV = {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "4242"}
NO_SLEEP = lambda s: None  # noqa: E731


def row(family, symbol, text, at=NOW - timedelta(minutes=40), eid=None):
    """A row as `events.list_unsent` returns it (only the fields DIGEST reads)."""
    return {"event_id": eid or uuid4().hex.ljust(64, "0"), "family": family, "symbol": symbol, "text": text,
            "observed_at": at, "digest_id": None}


def mk(family, symbol, subject, state, text, at=NOW - timedelta(minutes=40)):
    return ev.Event(family, symbol, subject, None, state, at, None, None, text, f"test:{subject}", RUN,
                    at.astimezone(UTC).date(), {} if family == "SYSTEM" else {"close": 1.0})


SAMPLE = [  # real formats: LINEEVAL text, OPS heartbeat text
    row("CHART_LINE", "SAP.DE", "SAP.DE line 7 (hline) touched from above: close 170.50, level 170.00",
        datetime(2026, 12, 9, 15, 5, tzinfo=UTC), "a" * 64),
    row("SYMBOL_RULE", "NVDA", "NVDA closed below MA200", datetime(2026, 12, 9, 17, 0, tzinfo=UTC), "b" * 64),
    row("SYSTEM", None, "heartbeat: 3 symbols, 2 active lines, 0 stale, last run SENT",
        datetime(2026, 12, 9, 17, 0, tzinfo=UTC), "c" * 64),
    row("CHART_LINE", "NVDA", "NVDA line 9 (trend) approaching from below: close 180.10, level 181.00",
        datetime(2026, 12, 8, 20, 5, tzinfo=UTC), "d" * 64),
]

EXPECTED = """IPOS alerts 2026-12-09 18:30 Berlin | 4 events

SYSTEM (1)
- heartbeat: 3 symbols, 2 active lines, 0 stale, last run SENT (18:00)

CHART LINES (2)
NVDA
- NVDA line 9 (trend) approaching from below: close 180.10, level 181.00 (12-08 21:05)
SAP.DE
- SAP.DE line 7 (hline) touched from above: close 170.50, level 170.00 (16:05)

SYMBOL RULES (1)
NVDA
- NVDA closed below MA200 (18:00)

Information only. IPOS places no orders."""


def test_layout_and_grouping_follow_the_literal_template():  # T-DIGEST-02
    parts, trunc = dg.render_parts(SAMPLE, NOW)
    assert trunc == [] and len(parts) == 1
    assert parts[0].text == EXPECTED
    assert parts[0].text.endswith(dg.FOOTER)
    assert len(parts[0].event_ids) == 4


def test_no_system_event_omits_the_section_and_counts_two():  # negative control of T-DIGEST-02
    text = dg.render_parts([r for r in SAMPLE if r["family"] != "SYSTEM"], NOW)[0][0].text
    assert "SYSTEM" not in text and "| 3 events" in text and "SYMBOL RULES (1)" in text


def test_symbols_sort_a_to_z_and_lines_by_time_within_a_symbol():
    rows = [row("CHART_LINE", "SAP.DE", "second", datetime(2026, 12, 9, 16, 0, tzinfo=UTC)),
            row("CHART_LINE", "NVDA", "only", datetime(2026, 12, 9, 15, 0, tzinfo=UTC)),
            row("CHART_LINE", "SAP.DE", "first", datetime(2026, 12, 9, 15, 0, tzinfo=UTC))]
    text = dg.render_parts(rows, NOW)[0][0].text.splitlines()
    assert text[text.index("NVDA") + 1].startswith("- only")
    i = text.index("SAP.DE")
    assert text[i + 1].startswith("- first") and text[i + 2].startswith("- second")
    assert text.index("NVDA") < i


def test_markdown_control_characters_become_spaces_and_clean_text_is_unchanged():  # T-DIGEST-06
    dirty = row("SYSTEM", None, "snake_case *bold* `code` [link] ok")
    text = dg.render_parts([dirty], NOW)[0][0].text
    assert "snake case  bold   code   link] ok" in text  # only _ * ` [ are replaced
    assert not any(c in text for c in "_*`[")
    assert dg.sanitize("clean text 1.5%") == "clean text 1.5%"
    assert dirty["text"] == "snake_case *bold* `code` [link] ok"  # the stored text stays


def test_message_holds_no_holdings_or_order_words():  # T-DIGEST-07
    text = dg.render_parts(SAMPLE, NOW)[0][0].text.lower()
    for word in ("in_holdings", "holding", "position", "cash", "broker", "order ticket", "quantity", "shares"):
        assert word not in text
    assert "places no orders" in text  # only the footer mentions orders


def _sized(total: int):
    """Events over 12 symbols whose single-message render is exactly `total` characters."""
    rows = [row("SYMBOL_RULE", f"SYM{i:02d}", "x" * 300, eid=f"{i:064x}") for i in range(12)]
    base = len(dg.render(dg.group(rows, NOW), len(rows), NOW))
    rows[-1] = dict(rows[-1], text="x" * (300 + total - base))
    assert len(dg.render(dg.group(rows, NOW), len(rows), NOW)) == total
    return rows


def test_text_of_exactly_max_chars_is_not_split():  # negative control of T-DIGEST-03
    parts, _ = dg.render_parts(_sized(3900), NOW)
    assert len(parts) == 1 and len(parts[0].text) == 3900 and "part " not in parts[0].text


def test_text_of_3901_characters_splits_at_symbol_boundaries():  # T-DIGEST-03
    rows = _sized(3901)
    parts, trunc = dg.render_parts(rows, NOW)
    assert trunc == [] and len(parts) == 2
    assert all(len(p.text) <= dg.MAX_CHARS for p in parts)
    assert [p.text.splitlines()[1] for p in parts] == ["part 1/2", "part 2/2"]
    assert all(p.text.startswith("IPOS alerts 2026-12-09 18:30 Berlin | 12 events") for p in parts)
    assert all(p.text.endswith(dg.FOOTER) for p in parts)
    ids = [i for p in parts for i in p.event_ids]
    assert sorted(ids) == sorted(r["event_id"] for r in rows)  # each event in exactly one part
    for sym in (f"SYM{i:02d}" for i in range(12)):  # one heading per symbol: no symbol straddles two parts
        assert sum(sym in p.text.splitlines() for p in parts) == 1


def test_a_line_longer_than_a_part_is_cut_and_ends_with_dots():  # F-DIGEST-06
    giant = row("SYSTEM", None, "y" * 5000, eid="e" * 64)
    parts, trunc = dg.render_parts([giant, row("SYSTEM", None, "short", eid="f" * 64)], NOW)
    assert trunc == ["e" * 64]
    assert all(len(p.text) <= dg.MAX_CHARS for p in parts)
    assert "y..." in "".join(p.text for p in parts)


# --- send, then mark (Postgres) ---------------------------------------------------------------------------------------
class Http:
    """Stub of `requests.post` with a scripted list of status codes (or exceptions)."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, url, json=None, timeout=None):
        self.calls.append((url, json))
        step = self.script.pop(0) if self.script else 200
        if isinstance(step, Exception):
            raise step

        class Resp:
            ok = step < 400
            status_code = step
            text = '{"ok":false,"description":"stub"}' if step >= 400 else '{"ok":true}'

            def json(self_):
                return {"ok": step < 400, "result": {"message_id": 1}}

        return Resp()


@pytest.fixture
def http(monkeypatch):
    def install(script):
        h = Http(script)
        monkeypatch.setattr("ipos.alerts.sender.requests.post", h)
        return h

    return install


def store(pg, rows):
    evs = [mk(r["family"], r["symbol"], r["event_id"][:8], "NEW", r["text"], r["observed_at"]) for r in rows]
    assert ev.insert_events(pg, evs) == (len(evs), 0)


def unsent(pg):
    return pg.execute("SELECT count(*) FROM events WHERE digest_id IS NULL").fetchone()[0]


def n_digests(pg):
    return pg.execute("SELECT count(*) FROM digests").fetchone()[0]


def test_nothing_unsent_is_suppressed_and_calls_nothing(pg, http):  # T-DIGEST-01
    h = http([])
    res = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert res.status == "SUPPRESSED" and h.calls == []
    store(pg, SAMPLE[:1])
    assert dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP).status == "SENT" and len(h.calls) == 1


def test_a_non_2xx_keeps_events_unsent_and_a_2xx_marks_them(pg, http):  # T-DIGEST-04
    store(pg, SAMPLE)
    h = http([500, 500, 500])
    bad = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert bad.status == "FAILED" and bad.failure_ids == ["F-DIGEST-01"] and bad.attempts == dg.SEND_ATTEMPTS
    assert len(h.calls) == 3 and unsent(pg) == 4 and n_digests(pg) == 0
    assert TOKEN not in (bad.error or "")
    h2 = http([200])
    good = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert good.status == "SENT" and good.parts_sent == 1 and good.events_sent == 4
    assert unsent(pg) == 0 and n_digests(pg) == 1 and len(h2.calls) == 1
    sent = h2.calls[0][1]
    assert sent["parse_mode"] == "Markdown" and sent["chat_id"] == "4242" and sent["text"] == EXPECTED
    row_ = pg.execute("SELECT part_no, part_count, event_count, char_count FROM digests").fetchone()
    assert row_ == (1, 1, 4, len(EXPECTED))
    ids = {r[0] for r in pg.execute("SELECT DISTINCT digest_id FROM events").fetchall()}
    assert ids == {pg.execute("SELECT digest_id FROM digests").fetchone()[0]}
    h3 = http([])
    assert dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP).status == "SUPPRESSED" and h3.calls == []


def test_http_400_is_f_digest_03_and_a_retry_recovers_from_one_500(pg, http):
    store(pg, SAMPLE[:2])
    h = http([500, 200])
    ok = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert ok.status == "SENT" and ok.attempts == 2 and unsent(pg) == 0
    store(pg, SAMPLE[2:])
    http([400, 400, 400])
    rej = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert rej.failure_ids == ["F-DIGEST-03"] and unsent(pg) == 2 and len(h.calls) == 2


def test_a_failed_second_part_keeps_part_one_marked_and_stops(pg, http):  # T-DIGEST-05, F-DIGEST-05
    rows = _sized(3901)
    store(pg, rows)
    h = http([200, 500, 500, 500])
    res = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert res.status == "FAILED" and res.parts_total == 2 and res.parts_sent == 1
    assert res.failure_ids == ["F-DIGEST-01", "F-DIGEST-05"]
    assert len(h.calls) == 4 and n_digests(pg) == 1
    part1 = dg.render_parts(rows, NOW)[0][0].text.splitlines()
    marked = {r[0] for r in pg.execute("SELECT symbol FROM events WHERE digest_id IS NOT NULL").fetchall()}
    assert marked == {x for x in part1 if x.startswith("SYM") and " " not in x} and 0 < unsent(pg) < 12  # part 1 marked, part 2 NULL
    http([200])  # next trigger carries the rest
    nxt = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert nxt.status == "SENT" and unsent(pg) == 0


def test_dry_run_without_token_writes_a_file_and_leaves_events_unsent(pg, http, tmp_path):  # R-DIGEST-12, DF14
    store(pg, SAMPLE)
    h = http([])
    res = dg.send_digest(pg, RUN, NOW, {"TELEGRAM_BOT_TOKEN": ""}, sleep=NO_SLEEP, dryrun_dir=tmp_path / "alert-digests")
    assert res.status == "DRY_RUN" and res.failure_ids == [] and h.calls == []
    files = sorted((tmp_path / "alert-digests").glob("*.md"))
    assert [f.name for f in files] == ["2026-12-09T17-30-00Z.md"] and res.dry_run_path == str(files[0])
    body = files[0].read_text(encoding="utf-8")
    assert body.startswith("DRY_RUN") and EXPECTED in body
    assert unsent(pg) == 4 and n_digests(pg) == 0
    http([200])  # they go out with the first real send
    assert dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP).events_sent == 4 and unsent(pg) == 0


def _age(path, seconds=3600):
    import os
    import time

    t = time.time() - seconds
    os.utime(path, (t, t))


def test_dry_run_writes_a_new_file_only_when_events_arrived_since_the_last_one(pg, tmp_path):  # RL-12
    d = tmp_path / "alert-digests"
    env = {"TELEGRAM_BOT_TOKEN": ""}
    store(pg, SAMPLE[:2])
    first = dg.send_digest(pg, RUN, NOW, env, sleep=NO_SLEEP, dryrun_dir=d)
    assert first.dry_run_written and len(list(d.glob("*.md"))) == 1
    for hours in (1, 2, 3):  # hourly runs with the same unsent events: no new file, the newest file is reported
        again = dg.send_digest(pg, RUN, NOW + timedelta(hours=hours), env, sleep=NO_SLEEP, dryrun_dir=d)
        assert again.status == "DRY_RUN" and not again.dry_run_written and again.dry_run_path == first.dry_run_path
    assert [f.name for f in d.glob("*.md")] == ["2026-12-09T17-30-00Z.md"]
    _age(first.dry_run_path)  # the file was written an hour ago, then one more event arrives
    store(pg, SAMPLE[2:3])
    later = dg.send_digest(pg, RUN, NOW + timedelta(hours=4), env, sleep=NO_SLEEP, dryrun_dir=d)
    assert later.dry_run_written and sorted(f.name for f in d.glob("*.md")) == [
        "2026-12-09T17-30-00Z.md", "2026-12-09T21-30-00Z.md"]
    assert "heartbeat" in open(later.dry_run_path, encoding="utf-8").read()  # the new file holds all unsent events


def test_dry_run_keeps_the_newest_48_files_and_deletes_older_ones(pg, tmp_path):  # RL-12
    d = tmp_path / "alert-digests"
    d.mkdir()
    for i in range(50):  # 50 older files, names are UTC timestamps
        f = d / f"2026-11-{i // 24 + 1:02d}T{i % 24:02d}-00-00Z.md"
        f.write_text("old\n")
        _age(f, 86400 * 30)
    other = d / "notes.txt"  # not a dry-run file: never deleted
    other.write_text("keep")
    store(pg, SAMPLE[:1])
    res = dg.send_digest(pg, RUN, NOW, {"TELEGRAM_BOT_TOKEN": ""}, sleep=NO_SLEEP, dryrun_dir=d)
    names = sorted(f.name for f in d.glob("*.md"))
    assert res.dry_run_written and len(names) == 48 and names[-1] == "2026-12-09T17-30-00Z.md"
    assert names[0] == "2026-11-01T03-00-00Z.md"  # the 3 oldest of the 51 went
    assert other.exists()
    assert dg.prune_dry_runs(d, 48) == 0


def test_missing_chat_id_is_f_digest_02_without_retry(pg, http):
    store(pg, SAMPLE[:1])
    h = http([])
    res = dg.send_digest(pg, RUN, NOW, {"TELEGRAM_BOT_TOKEN": TOKEN}, sleep=NO_SLEEP)
    assert res.status == "FAILED" and res.failure_ids == ["F-DIGEST-02"] and res.attempts == 1
    assert h.calls == [] and unsent(pg) == 1 and TOKEN not in res.error


def test_token_never_reaches_stdout_or_the_error_text(pg, http, capsys):  # T-DIGEST-08
    store(pg, SAMPLE[:1])
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    http([requests.exceptions.ConnectionError(f"Connection aborted: {url}")] * 3)
    res = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    out = capsys.readouterr()
    assert res.failure_ids == ["F-DIGEST-01"]
    for text in (res.error, out.out, out.err):
        assert TOKEN not in text and "PLACEHOLDER" not in text
    assert "bot***" in res.error or "***" in res.error


def test_a_mark_failure_after_a_2xx_keeps_events_unsent(pg, http, monkeypatch):  # F-DIGEST-04
    store(pg, SAMPLE)
    http([200])

    def boom(*a, **k):
        raise RuntimeError("db down")

    monkeypatch.setattr(ev, "mark_sent", boom)
    res = dg.send_digest(pg, RUN, NOW, ENV, sleep=NO_SLEEP)
    assert res.failure_ids == ["F-DIGEST-04"] and res.parts_sent == 0
    assert unsent(pg) == 4 and n_digests(pg) == 0  # the Digest row rolled back with the failed mark
