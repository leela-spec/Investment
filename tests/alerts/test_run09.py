"""RUN-09 operator fixes: F1 outbox log, F2 SENT_DRY_RUN, F3 purge-unsent, F4 mounted universe. Postgres tests use the
throwaway schema of the `pg` fixture; the files are real files under tmp_path. No token value is ever used."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from ipos.alerts import cli, ops
from ipos.alerts import digest as dg
from ipos.alerts import events as ev
from ipos.alerts.config import MOUNTED_UNIVERSE_PATH, DEFAULT_UNIVERSE_PATH, universe_path
from tests.alerts.test_digest import EXPECTED, NO_SLEEP, NOW, RUN, SAMPLE, mk, store, unsent
from tests.alerts.test_ops import ENTRIES, make_ctx, runs

UTC = timezone.utc


# --- F1 --------------------------------------------------------------------------------------------------------
def test_dry_run_appends_one_json_line_per_part_without_secrets(pg, tmp_path):
    d, box = tmp_path / "alert-digests", tmp_path / "telegram-outbox.jsonl"
    store(pg, SAMPLE)
    env = {"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "4242", "TELEGRAM_OUTBOX_PATH": str(box)}
    res = dg.send_digest(pg, RUN, NOW, env, sleep=NO_SLEEP, dryrun_dir=d)
    assert res.status == "DRY_RUN" and res.dry_run_written
    lines = box.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    e = json.loads(lines[0])
    assert list(e) == ["ts_utc", "method", "chat_id", "parse_mode", "text", "event_ids", "part", "parts"]
    assert (e["ts_utc"], e["method"], e["chat_id"], e["parse_mode"]) == ("2026-12-09T17:30:00Z", "sendMessage",
                                                                         "<unset>", "Markdown")
    assert e["text"] == EXPECTED
    assert (e["part"], e["parts"]) == (1, 1) and len(e["event_ids"]) == 4
    assert "4242" not in lines[0] and list(d.glob("*.md"))  # the readable .md stays
    assert dg.read_outbox(box, 5) == [e] and dg.read_outbox(tmp_path / "none.jsonl") == []
    # unchanged events: no new file and no new outbox line
    dg.send_digest(pg, RUN, NOW + timedelta(hours=1), env, sleep=NO_SLEEP, dryrun_dir=d)
    assert len(box.read_text(encoding="utf-8").splitlines()) == 1


def test_outbox_tail_prints_the_last_entries(tmp_path, monkeypatch, capsys):
    box = tmp_path / "telegram-outbox.jsonl"
    parts = [dg.Part(f"text {i}", (f"{i:064x}",), ("SYSTEM",)) for i in range(3)]
    dg.write_outbox(parts, NOW, box)
    monkeypatch.setenv("TELEGRAM_OUTBOX_PATH", str(box))
    assert cli.main(["outbox-tail", "-n", "2"]) == 0
    out = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert [o["text"] for o in out] == ["text 1", "text 2"] and [o["part"] for o in out] == [2, 3]


# --- F2 --------------------------------------------------------------------------------------------------------
def test_run_label_is_sent_dry_run_with_new_events_and_suppressed_without(pg, locks, tmp_path):
    ctx, _ = make_ctx(tmp_path)
    t = ops.heartbeat_at(datetime(2026, 12, 12, tzinfo=UTC).date())
    ops.run_heartbeat(ctx, pg, locks, t, t)
    assert [s for _, s, *_ in runs(pg)] == ["SENT_DRY_RUN"]
    ops.run_heartbeat(ctx, pg, locks, t + timedelta(minutes=1), t)  # same heartbeat event, new slot key: duplicate ignored
    assert sorted(s for _, s, *_ in runs(pg)) == ["SENT_DRY_RUN", "SUPPRESSED"]  # equal started_at: order is arbitrary
    assert "SENT_DRY_RUN" in ops.TERMINAL


# --- F3 --------------------------------------------------------------------------------------------------------
def test_purge_unsent_marks_old_events_and_digests_skip_them(pg, tmp_path):
    store(pg, SAMPLE)  # observed 12-08 20:05, 12-09 15:05 and 17:00 (twice)
    cut = datetime(2026, 12, 9, 16, 0, tzinfo=UTC)
    assert ev.purge_unsent(pg, cut) == 2 and ev.purge_unsent(pg, cut) == 0  # idempotent
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 4  # deletes nothing
    assert pg.execute("SELECT count(*) FROM events WHERE purged_at IS NOT NULL AND digest_id IS NULL").fetchone()[0] == 2
    assert {r["symbol"] for r in ev.list_unsent(pg)} == {None, "NVDA"} and unsent(pg) == 4
    res = dg.send_digest(pg, RUN, NOW, {"TELEGRAM_BOT_TOKEN": ""}, sleep=NO_SLEEP, dryrun_dir=tmp_path / "d")
    assert res.events_total == 2
    assert "SAP.DE" not in open(res.dry_run_path, encoding="utf-8").read()


# --- F4 --------------------------------------------------------------------------------------------------------
def test_universe_path_prefers_the_mounted_file_and_falls_back_to_the_baked_copy(tmp_path):
    mounted = tmp_path / "u.yaml"
    assert universe_path({"ALERT_UNIVERSE_PATH": str(mounted)}) == DEFAULT_UNIVERSE_PATH  # absent: baked copy
    mounted.write_text("universe: []\n")
    assert universe_path({"ALERT_UNIVERSE_PATH": str(mounted)}) == mounted
    assert MOUNTED_UNIVERSE_PATH == "/config/alert_universe.yaml"
    assert universe_path({}) in (Path_(MOUNTED_UNIVERSE_PATH), DEFAULT_UNIVERSE_PATH)


def Path_(p):
    from pathlib import Path
    return Path(p)


def test_ops_rereads_the_universe_file_at_the_start_of_every_run(pg, locks, tmp_path):
    f = tmp_path / "u.yaml"
    f.write_text("universe:\n  - {symbol: A, calendar: XETR, name: A, in_holdings: false}\n")
    ctx = ops.build_ctx({"TELEGRAM_BOT_TOKEN": "", "ALERT_UNIVERSE_PATH": str(f)})
    assert [e.symbol for e in ctx.entries] == ["A"]
    f.write_text("universe:\n  - {symbol: A, calendar: XETR, name: A, in_holdings: false}\n"
                 "  - {symbol: B, calendar: XNAS, name: B, in_holdings: false}\n")
    assert ops.reload_universe(ctx) is True and [e.symbol for e in ctx.entries] == ["A", "B"]
    f.write_text("broken: [\n")  # invalid: the previous list stays, F-PRICE-05 is recorded
    rec = ops.Rec(RUN)
    assert ops.reload_universe(ctx, rec) is False and [e.symbol for e in ctx.entries] == ["A", "B"]
    assert rec.failure_ids == ["F-PRICE-05"]
