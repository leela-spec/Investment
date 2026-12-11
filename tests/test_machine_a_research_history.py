"""MA-07: research-over-time data layer on a synthetic temp repo (no real data)."""

from __future__ import annotations

import hashlib
import json
import re

import pandas as pd
import pytest

from ipos.history.research import (
    ALLOWED_COLUMNS,
    assert_no_text,
    build_deny_list,
    friday_week,
    main,
    neutral_id,
    research_items,
    research_weekly,
    watch_items,
)

NOTE = '''---
event_id: "srcprefix_{eid}"
source: "x"
sender: "Fake Person <fake@example.invalid>"
subject: "SECRET SUBJECT"
received_at: "{recv}"
ingested_at: "2026-01-05T10:00:00+00:00"
urls:
  - "https://example.invalid/secret"
---
SECRET BODY
'''


@pytest.fixture()
def repo(tmp_path):
    inbox = tmp_path / "data" / "inbox" / "research"
    (inbox / ".ingested").mkdir(parents=True)
    (inbox / "a_secret_name.md").write_text(NOTE.format(eid="aaaaaaaa11111111", recv="2025-03-03T09:00:00+01:00"), encoding="utf-8")
    (inbox / "b_secret_name.md").write_text(NOTE.format(eid="bbbbbbbb22222222", recv="2025-03-09T23:30:00+01:00"), encoding="utf-8")  # Sunday
    (inbox / "card.json").write_text(json.dumps({
        "source_id": "src-doc-1", "title": "SECRET TITLE", "url": "https://example.invalid/d",
        "created_at": "2025-03-12T08:00:00.000Z", "retrieved_at": "2025-03-12T08:00:01+00:00", "claims": [],
    }), encoding="utf-8")
    (inbox / ".ingested" / "card_1.receipt.json").write_text(json.dumps({
        "source_id": "src-doc-1", "claims_processed": ["CLM-DOC"], "ingested_at": "2025-03-20T00:00:00+00:00"}), encoding="utf-8")
    (inbox / ".ingested" / "card_0.receipt.json").write_text(json.dumps({
        "source_id": "src-doc-1", "claims_processed": ["CLM-DOC"], "ingested_at": "2025-03-13T00:00:00+00:00"}), encoding="utf-8")
    (inbox / ".ingested" / "x.register.receipt.json").write_text(json.dumps({"item_id": "IGNORED"}), encoding="utf-8")
    (inbox / ".ingested" / "email_receipts.json").write_text("{}", encoding="utf-8")

    cfg = tmp_path / "configs"
    cfg.mkdir()
    (cfg / "research_sources.yaml").write_text(
        "schema_version: 1\nsources:\n  - id: src_x\n    name: Srcname Research & Signals\n", encoding="utf-8")
    (cfg / "portfolio_mapping.yaml").write_text(
        "sectors:\n  XX1: SECTOR_X\n\nsector_definitions:\n  SECTOR_X:\n    display_name: \"T\"\n"
        "  ENERGY_COMMODITIES:\n    display_name: \"E\"\n", encoding="utf-8")

    items = [
        {"item_id": "ACTION-A-aaaaaaaa", "item_class": "ACTION", "instrument_or_topic": "SECTOR_X",
         "linked_claim_ids": ["CLM-aaaaaaaa"], "evidence_refs": ["r#t=1"], "status": "OPEN",
         "created_at": "2025-03-03T09:00:00+01:00"},
        {"item_id": "WATCH-B-bbbbbbbb", "item_class": "WATCH", "instrument_or_topic": "free text",
         "linked_claim_ids": ["CLM-bbbbbbbb"], "evidence_refs": [], "status": "OPEN",
         "created_at": "2025-03-09T23:30:00+01:00"},
        {"item_id": "ACTION-DOC", "item_class": "ACTION", "instrument_or_topic": "Some Holding (WKN: 123)",
         "linked_claim_ids": ["CLM-DOC"], "evidence_refs": ["r", "s"], "status": "RESOLVED",
         "created_at": "2025-03-12T08:00:00Z"},
    ]
    (tmp_path / "data" / "action_watch_register.json").write_text(
        json.dumps({"schema_version": "1.0", "items": items}), encoding="utf-8")
    return tmp_path


def _nid(item_id: str, cls: str) -> str:
    return f"{cls}#{hashlib.sha256(item_id.encode()).hexdigest()[:8]}"


def test_friday_week():
    import datetime as dt
    assert friday_week(dt.date(2025, 3, 3)) == "2025-03-07"  # Monday
    assert friday_week(dt.date(2025, 3, 7)) == "2025-03-07"  # Friday
    assert friday_week(dt.date(2025, 3, 8)) == "2025-03-14"  # Saturday -> next Friday
    assert friday_week(dt.date(2025, 3, 9)) == "2025-03-14"  # Sunday -> next Friday (m8)
    assert friday_week(dt.date(2025, 12, 7)) == "2025-12-12"  # Sunday 2025-12-07 -> Friday 2025-12-12
    assert friday_week(None) == ""


def test_neutral_id_is_stable_and_hides_source_and_instrument():
    nid = neutral_id("ACTION-SRCNAME-12345678-XXXUSD", "ACTION")
    assert re.fullmatch(r"ACTION#[0-9a-f]{8}", nid)
    assert nid == _nid("ACTION-SRCNAME-12345678-XXXUSD", "ACTION") == neutral_id("ACTION-SRCNAME-12345678-XXXUSD", "ACTION")
    assert "srcname" not in nid.lower() and "btcusd" not in nid.lower()
    assert nid != neutral_id("WATCH-SRCNAME-12345678-XXXUSD", "WATCH")


def test_research_items(repo):
    df = research_items(repo)
    assert len(df) == 3
    assert df["item_kind"].tolist() == ["email", "document", "email"]
    # the Sunday note (2025-03-09) belongs to the week ending Friday 2025-03-14 (m8)
    assert df["received_week"].tolist() == ["2025-03-07", "2025-03-14", "2025-03-14"]
    assert df["linked_item_ids"].tolist() == [_nid("ACTION-A-aaaaaaaa", "ACTION"),
                                              _nid("ACTION-DOC", "ACTION"), _nid("WATCH-B-bbbbbbbb", "WATCH")]
    assert not any("ACTION-" in v or "WATCH-" in v for v in df["linked_item_ids"])
    doc = df.iloc[1]
    assert doc["source_id"] == neutral_id("src-doc-1", "document")
    assert re.fullmatch(r"(EMAIL|DOCUMENT)#[0-9a-f]{8}", doc["source_id"])
    assert all(re.fullmatch(r"(EMAIL|DOCUMENT)#[0-9a-f]{8}", v) for v in df["source_id"])
    assert not any("src-doc" in v or "srcprefix" in v or "karakeep" in v for v in df["source_id"])
    assert doc["ingested_at"] == "2025-03-13T00:00:00+00:00"  # earliest receipt
    assert_no_text(df)


def test_watch_items(repo):
    df = watch_items(repo)
    assert len(df) == 3
    assert df["item_class"].value_counts().to_dict() == {"ACTION": 2, "WATCH": 1}
    by = df.set_index("item_id")
    a, b, d = _nid("ACTION-A-aaaaaaaa", "ACTION"), _nid("WATCH-B-bbbbbbbb", "WATCH"), _nid("ACTION-DOC", "ACTION")
    assert set(by.index) == {a, b, d}
    assert by.loc[a, "sector"] == "SECTOR_X"
    assert by.loc[d, "sector"] == ""  # free text (holding name) never leaks
    assert by.loc[b, "sector"] == ""
    assert (df["module_id"] == "").all()  # no stored sector->module map
    assert by.loc[d, "n_evidence_refs"] == 2
    assert by.loc[d, "n_linked_claims"] == 1
    assert by.loc[b, "created_week"] == "2025-03-14"  # created Sunday 2025-03-09
    assert_no_text(df)


def test_research_weekly(repo):
    ri, wi = research_items(repo), watch_items(repo)
    w = research_weekly(ri, wi)
    assert w["week_end"].tolist() == ["2025-03-07", "2025-03-14"]
    assert w["n_research_arrived"].tolist() == [1, 2]
    assert w["n_items_opened"].tolist() == [1, 2]
    # the Sunday item is not open in the week before it was created; RESOLVED never counted
    assert w["n_items_open_at_week_end"].tolist() == [1, 2]
    assert_no_text(w)


def test_assert_no_text_rejects(repo):
    df = research_items(repo)
    with pytest.raises(ValueError, match="disallowed columns"):
        assert_no_text(df.assign(subject="x"))
    with pytest.raises(ValueError, match="disallowed columns"):
        assert_no_text(df.assign(sender="x"))
    with pytest.raises(ValueError, match="text-like"):
        assert_no_text(df.assign(source_id="a@b.c"))
    with pytest.raises(ValueError, match="text-like"):
        assert_no_text(df.assign(source_id="https://x"))
    assert {"subject", "sender", "title", "url", "body"}.isdisjoint(ALLOWED_COLUMNS)


def test_deny_list_catches_leaks(tmp_path, repo):
    deny = build_deny_list(repo)
    assert "srcname" in deny and "holding" in deny and "technology_ai" not in deny  # canonical sector key is allowed
    df = research_items(repo)
    assert_no_text(df, deny=deny)  # neutral ids and sector cells pass
    # a stored id that embeds a source name / instrument token is caught
    with pytest.raises(ValueError, match="deny-listed"):
        assert_no_text(df.assign(linked_item_ids="ACTION-SRCNAME-12345678-XXXUSD"), deny=deny)
    with pytest.raises(ValueError, match="deny-listed"):
        assert_no_text(df.assign(source_id="x Some Holding y"), deny=deny)
    with pytest.raises(ValueError, match="deny-listed"):
        assert_no_text(df.assign(source_id="SRCNAME"), deny=deny)  # equals, case-insensitive
    # the deny list is built from the register: an instrument token from a free-text topic
    (repo / "data" / "action_watch_register.json").write_text(json.dumps({"items": [
        {"item_id": "ACTION-SRCNAME-12345678-XXXUSD", "item_class": "ACTION",
         "instrument_or_topic": "Some Coin (USD) (WKN: ZZ9999)", "created_at": "2025-03-03T09:00:00+01:00",
         "status": "OPEN"}]}), encoding="utf-8")
    deny2 = build_deny_list(repo)
    assert {"coin", "zz9999"} <= set(deny2)
    wi = watch_items(repo)
    assert re.fullmatch(r"ACTION#[0-9a-f]{8}", wi["item_id"].iloc[0])
    assert_no_text(wi, deny=deny2)
    with pytest.raises(ValueError, match="deny-listed"):
        assert_no_text(wi.assign(item_id="ACTION-SRCNAME-12345678-XXXUSD"), deny=deny2)


def test_cli_writes_no_text_and_is_deterministic(repo, tmp_path):
    out1, out2 = tmp_path / "o1", tmp_path / "o2"
    assert main(["--repo-root", str(repo), "--out", str(out1)]) == 0
    assert main(["--repo-root", str(repo), "--out", str(out2)]) == 0
    for name in ("research_items", "watch_items", "research_weekly"):
        a, b = (out1 / f"{name}.csv").read_bytes(), (out2 / f"{name}.csv").read_bytes()
        assert a == b
        low = a.decode().lower()
        for banned in ("secret", "fake", "example.invalid", "@", "wkn", "subject", "sender",
                       "action-", "watch-", "srcname", "holding"):
            assert banned not in low
    assert len(pd.read_csv(out1 / "research_weekly.csv")) == 2


def test_empty_repo(tmp_path):
    ri, wi = research_items(tmp_path), watch_items(tmp_path)
    assert ri.empty and wi.empty
    assert research_weekly(ri, wi).empty
