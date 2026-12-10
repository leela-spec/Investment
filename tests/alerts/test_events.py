"""EVENTS tests (T-EVENTS-01..08). Pure checks run anywhere; the table, trigger and rollback tests run on a
real Postgres in a throwaway schema (conftest `pg`). Event rows are SYNTHETIC test data."""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import psycopg
import pytest

from ipos.alerts import events as ev

T0 = datetime(2026, 12, 9, 17, 0, tzinfo=timezone.utc)
RUN = uuid4()


def mk(**kw) -> ev.Event:
    base = dict(family="CHART_LINE", symbol="SAP.DE", subject_id="7", state_from="CLEAR_ABOVE", state_to="TOUCHED",
                observed_at=T0, price=170.5, level=170.0, text="SAP.DE line 7 touched", source_ref="lines:7",
                run_id=RUN, session_date=date(2026, 12, 9), context={"close": 170.5, "ATR14": 3.2})
    base.update(kw)
    return ev.Event(**base)


def test_event_id_is_sha256_of_compact_json_key():
    want = hashlib.sha256(b'["CHART_LINE","SAP.DE","7","TOUCHED","2026-12-09"]').hexdigest()
    assert ev.make_event_id("CHART_LINE", "SAP.DE", "7", "TOUCHED", date(2026, 12, 9)) == want
    sys_id = ev.make_event_id("SYSTEM", None, "OPS-STALE", "STALE", date(2026, 12, 9))
    assert hashlib.sha256(b'["SYSTEM",null,"OPS-STALE","STALE","2026-12-09"]').hexdigest() == sys_id


def test_event_id_differs_only_where_the_key_differs():  # T-EVENTS-02
    a = ev.make_event_id("CHART_LINE", "SAP.DE", "7", "TOUCHED", date(2026, 12, 9))
    assert a == ev.make_event_id("CHART_LINE", "SAP.DE", "7", "TOUCHED", date(2026, 12, 9))
    assert a != ev.make_event_id("CHART_LINE", "SAP.DE", "7", "CROSSED_DOWN", date(2026, 12, 9))
    assert a != ev.make_event_id("CHART_LINE", "SAP.DE", "7", "TOUCHED", date(2026, 12, 10))


@pytest.mark.parametrize("bad", [
    dict(family="OTHER"),
    dict(family="SYSTEM"),  # SYSTEM with a symbol
    dict(symbol=None),  # CHART_LINE without a symbol
    dict(text="two\nlines"),
    dict(subject_id=""),
    dict(context={"position_size": 3}),
    dict(context={"close": float("nan")}),
    dict(observed_at=datetime(2026, 12, 9, 17, 0)),
    dict(price=float("inf")),
])
def test_invalid_events_are_rejected(bad):  # T-EVENTS-03
    with pytest.raises(ev.EventError):
        ev.validate(mk(**bad))


def test_system_event_context_rejects_order_and_holdings_names():
    ev.validate(mk(family="SYSTEM", symbol=None, context={"log": "x", "line_id": 3}))
    for k in ("position_size", "cash", "broker", "order_id", "holdings"):
        with pytest.raises(ev.EventError):
            ev.validate(mk(family="SYSTEM", symbol=None, context={k: 1}))


def test_insert_twice_counts_and_one_row(pg):  # T-EVENTS-01
    assert ev.insert_events(pg, [mk()]) == (1, 0)
    assert ev.insert_events(pg, [mk()]) == (0, 1)
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 1
    assert ev.insert_events(pg, [mk(session_date=date(2026, 12, 10))]) == (1, 0)  # negative control
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 2
    row = pg.execute("SELECT digest_id, context, event_id FROM events ORDER BY created_at LIMIT 1").fetchone()
    assert row[0] is None and row[1] == {"close": 170.5, "ATR14": 3.2} and len(row[2]) == 64


def test_batch_with_one_invalid_event_writes_nothing(pg):
    with pytest.raises(ev.EventError):
        ev.insert_events(pg, [mk(), mk(state_to="X", text="a\nb")])
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 0
    assert ev.insert_events(pg, [mk(family="SYSTEM", symbol=None, subject_id="OPS-STALE:X", state_to="STALE",
                                    state_from=None, price=None, level=None, source_ref="ops:OPS-STALE",
                                    context={})]) == (1, 0)


def test_mark_sent_updates_only_unsent_rows(pg):  # T-EVENTS-04
    ev.insert_events(pg, [mk(state_to=s) for s in ("APPROACHING", "TOUCHED", "CROSSED_DOWN")])
    ids = [r["event_id"] for r in ev.list_unsent(pg)]
    assert len(ids) == 3
    assert ev.mark_sent(pg, ids[:2], "digest-1") == 2
    assert ev.mark_sent(pg, ids[:2], "digest-2") == 0  # second call: nothing updated, digest_id unchanged
    assert pg.execute("SELECT digest_id FROM events WHERE event_id = %s", (ids[0],)).fetchone()[0] == "digest-1"
    assert [r["event_id"] for r in ev.list_unsent(pg)] == ids[2:]  # rows outside event_ids stay NULL


def test_trigger_blocks_every_change_except_digest_id_null_to_value(pg):  # T-EVENTS-05
    ev.insert_events(pg, [mk(state_to="APPROACHING"), mk(state_to="TOUCHED")])
    a, b = [r["event_id"] for r in ev.list_unsent(pg)]
    ev.mark_sent(pg, [a], "digest-1")
    for sql in ("UPDATE events SET price = 1 WHERE event_id = %s", "UPDATE events SET digest_id = NULL WHERE event_id = %s",
                "UPDATE events SET digest_id = 'other' WHERE event_id = %s"):
        with pytest.raises(psycopg.errors.RaiseException, match="F-EVENTS-05"):
            pg.execute(sql, (a,))
    with pytest.raises(psycopg.errors.RaiseException):  # unsent row: digest_id plus another column
        pg.execute("UPDATE events SET digest_id = 'x', text = 'changed' WHERE event_id = %s", (b,))
    assert pg.execute("UPDATE events SET digest_id = 'x' WHERE event_id = %s", (b,)).rowcount == 1  # control


def test_list_unsent_is_ordered_and_excludes_sent(pg):  # T-EVENTS-06
    for i, s in enumerate(("TOUCHED", "APPROACHING", "CROSSED_UP", "CROSSED_DOWN")):
        ev.insert_events(pg, [mk(state_to=s, observed_at=T0 - timedelta(minutes=i))])
    first = ev.list_unsent(pg)
    assert [r["state_to"] for r in first] == ["CROSSED_DOWN", "CROSSED_UP", "APPROACHING", "TOUCHED"]
    ev.mark_sent(pg, [first[0]["event_id"], first[1]["event_id"]], "d")
    assert [r["state_to"] for r in ev.list_unsent(pg)] == ["APPROACHING", "TOUCHED"]
    assert set(first[0]) == set(ev.UNSENT_COLUMNS)


def test_purge_sent_keeps_unsent_and_needs_a_limit(pg):  # T-EVENTS-07
    ev.insert_events(pg, [mk(state_to="APPROACHING"), mk(state_to="TOUCHED")])
    a, b = [r["event_id"] for r in ev.list_unsent(pg)]
    ev.mark_sent(pg, [a], "d")
    pg.execute("ALTER TABLE events DISABLE TRIGGER events_guard_update")  # age both rows (test setup only)
    pg.execute("UPDATE events SET created_at = now() - interval '40 days'")
    pg.execute("ALTER TABLE events ENABLE TRIGGER events_guard_update")
    assert ev.purge_sent(pg, None) == 0  # unset limit deletes nothing
    assert ev.purge_sent(pg, 30) == 1
    assert [r["event_id"] for r in ev.list_unsent(pg)] == [b]
    assert ev.oldest_unsent_age(pg) > timedelta(days=39)


def test_rollback_removes_the_event(pg):  # T-EVENTS-08
    with pytest.raises(RuntimeError):
        with pg.transaction():
            ev.insert_events(pg, [mk()])
            raise RuntimeError("caller fails")
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 0
    with pg.transaction():
        ev.insert_events(pg, [mk()])
    assert pg.execute("SELECT count(*) FROM events").fetchone()[0] == 1
    assert ev.oldest_unsent_age(pg) is not None


def test_no_order_size_or_cash_column_exists(pg):
    cols = {r[0] for r in pg.execute("SELECT column_name FROM information_schema.columns "
                                     "WHERE table_schema = current_schema()").fetchall()}
    assert cols and not [c for c in cols if any(w in c for w in ("position", "cash", "order", "size", "broker"))]
