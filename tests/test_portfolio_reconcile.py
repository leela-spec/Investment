"""Holdings reconciliation: broker exports vs portfolio_mapping.yaml vs action matrix.

Regression for the Nebius / Lumentum finding (2026-12-12): both had mapping lines and the research
resolver called them HELD, but neither is in any broker export, so the action matrix correctly had no
row. The gap was silent. These tests pin that every such gap is listed, and that a holding that is
in an export can never vanish without a MISMATCH.
"""

from __future__ import annotations

import datetime as dt
import os
import zlib

import pandas as pd
import pytest

from ipos.config.load import load_registry
from ipos.etl import portfolio_csv
from ipos.export.research_block import refresh_reconciliation
from ipos.export.snapshot import build_snapshot, validate
from ipos.portfolio.reconcile import (
    MISMATCH, OK, STALE_MAPPING, load_reconciliation_config, reconcile_holdings,
)
from ipos.warehouse.db import connect


def _cfg(**extra):
    cfg = {
        "modules": {"AAA": "EquityRisk", "BBB": "Commodities", "NBIS": "EquityRisk"},
        "sectors": {"AAA": "TECHNOLOGY_AI", "BBB": "ENERGY_COMMODITIES", "NBIS": "TECHNOLOGY_AI"},
        "names": {"AAA": "Alpha", "BBB": "Beta", "NBIS": "Nebius Group"},
        "brokers": {"AAA": "ZERO", "BBB": "SMARTBROKER", "NBIS": "SMARTBROKER"},
    }
    cfg.update(extra)
    return cfg


def _pos(*ids):
    return pd.DataFrame([{"instrument": i, "quantity": 1.0, "value_eur": 10.0, "currency": "EUR"} for i in ids])


def test_mapped_but_not_exported_is_listed_not_hidden():
    rec = reconcile_holdings(_pos("AAA", "BBB"), [{"instrument": "AAA"}, {"instrument": "BBB"}], _cfg())
    assert rec["status"] == STALE_MAPPING
    assert [r["instrument"] for r in rec["mapped_not_in_export"]] == ["NBIS"]
    row = rec["mapped_not_in_export"][0]
    assert (row["name"], row["module"], row["sector"], row["broker"]) == (
        "Nebius Group", "EquityRisk", "TECHNOLOGY_AI", "SMARTBROKER")
    assert rec["in_export_not_in_matrix"] == []


def test_export_holding_without_matrix_row_is_a_mismatch():
    rec = reconcile_holdings(_pos("AAA", "BBB", "NBIS"), [{"instrument": "AAA"}, {"instrument": "BBB"}], _cfg())
    assert rec["status"] == MISMATCH
    assert rec["in_export_not_in_matrix"] == ["NBIS"]


def test_export_holding_without_module_or_sector_is_a_mismatch():
    cfg = _cfg()
    del cfg["modules"]["AAA"]
    del cfg["sectors"]["BBB"]
    rec = reconcile_holdings(_pos("AAA", "BBB", "NBIS"), [{"instrument": i} for i in ("AAA", "BBB", "NBIS")], cfg)
    assert rec["status"] == MISMATCH
    assert rec["in_export_no_module"] == ["AAA"] and rec["in_export_no_sector"] == ["BBB"]


def test_all_agree_is_ok_and_no_positions_is_empty_not_a_crash():
    rec = reconcile_holdings(_pos("AAA", "BBB", "NBIS"), [{"instrument": i} for i in ("AAA", "BBB", "NBIS")], _cfg())
    assert rec["status"] == OK and rec["mapped_not_in_export"] == []
    empty = reconcile_holdings(None, [], _cfg())
    assert empty["n_in_export"] == 0 and empty["n_mapped_not_in_export"] == 3


def test_real_mapping_nebius_and_lumentum_are_mapped_with_module_sector_broker():
    cfg = load_reconciliation_config()
    for isin in ("NL0009805522", "US55024U1097"):                # Nebius Group, Lumentum Holdings
        assert cfg["modules"].get(isin) == "EquityRisk"
        assert cfg["sectors"].get(isin) == "TECHNOLOGY_AI"
        assert cfg["brokers"].get(isin) == "SMARTBROKER"
    rec = reconcile_holdings(_pos("US67066G1040"), [{"instrument": "US67066G1040"}], cfg)
    listed = {r["instrument"] for r in rec["mapped_not_in_export"]}
    assert {"NL0009805522", "US55024U1097"} <= listed


def test_every_real_mapping_line_has_a_sector_and_a_broker():
    cfg = load_reconciliation_config()
    assert [i for i in cfg["modules"] if i not in cfg["sectors"]] == []
    assert [i for i in cfg["modules"] if i not in cfg["brokers"]] == []


# --- the snapshot carries the block, and a stored snapshot can be refreshed by code --------------

def test_snapshot_portfolio_block_has_reconciliation(populated_db, as_of, monkeypatch, tmp_path):
    import ipos.aggregate.portfolio as portfolio_agg
    import ipos.portfolio.reconcile as reconcile_mod

    inbox = tmp_path / "inbox"
    inbox.mkdir()
    csv_path = inbox / "portfolio.csv"
    csv_path.write_text("instrument,quantity,value_eur\nEQ_ETF,100,6200.00\nGOLD_ETC,50,930.00\n", encoding="utf-8")
    now = dt.datetime.combine(as_of, dt.time()).timestamp()
    os.utime(csv_path, (now, now))
    mapping_path = tmp_path / "portfolio_mapping.yaml"
    mapping_path.write_text(
        "mappings:\n  EQ_ETF: EquityRisk\n  GOLD_ETC: Commodities\n  GHOST: EquityRisk\n"
        "sectors:\n  EQ_ETF: TECHNOLOGY_AI\n  GOLD_ETC: ENERGY_COMMODITIES\n  GHOST: TECHNOLOGY_AI\n"
        "unmapped_policy: warn\n", encoding="utf-8")
    monkeypatch.setattr(portfolio_csv, "INBOX", inbox)
    monkeypatch.setattr(portfolio_agg, "MAPPING_PATH", mapping_path)
    monkeypatch.setattr(reconcile_mod, "MAPPING_PATH", mapping_path)

    db, reg = populated_db
    with connect(db, read_only=True) as con:
        snap = build_snapshot(con, reg, as_of)
    validate(snap)
    rec = snap["portfolio"]["reconciliation"]
    assert rec["status"] == STALE_MAPPING
    assert rec["n_in_export"] == rec["n_in_matrix"] == 2
    assert [r["instrument"] for r in rec["mapped_not_in_export"]] == ["GHOST"]

    # snapshot-only refresh recomputes the same block from the stored matrix rows and the inbox
    stored = {k: snap[k] for k in ("portfolio", "action_matrix")}
    stored["portfolio"].pop("reconciliation")
    refresh_reconciliation(stored)
    again = stored["portfolio"]["reconciliation"]
    assert again["status"] == STALE_MAPPING and again["inbox_changed_since_snapshot"] is False
    # an export that changed after the snapshot is reported, never merged silently
    csv_path.write_text("instrument,quantity,value_eur\nEQ_ETF,100,6200.00\n", encoding="utf-8")
    refresh_reconciliation(stored)
    assert stored["portfolio"]["reconciliation"]["inbox_changed_since_snapshot"] is True
    assert stored["portfolio"]["reconciliation"]["in_export_not_in_matrix"] == []


# --- a Smartbroker PDF row that cannot be read must stop the load, not drop the holding ----------

def _pdf(path, ops: str):
    stream = zlib.compress(ops.encode("latin1"))
    path.write_bytes(b"%PDF-1.4\nstream\n" + stream + b"\nendstream\n")
    return path


GOOD_ROW = "(DE000PS7JX34) Tj (35) Tj (205,93) Tj (7.207,46) Tj (214,66) Tj (7.513,10) Tj (+305,64) Tj "


def test_pdf_with_readable_rows_parses(tmp_path):
    df = portfolio_csv._parse_smartbroker_pdf(_pdf(tmp_path / "s.pdf", GOOD_ROW))
    assert df.to_dict("records") == [
        {"instrument": "DE000PS7JX34", "quantity": 35.0, "value_eur": 7513.10, "currency": "EUR"}]


def test_pdf_row_with_missing_value_columns_refuses_partial_holdings(tmp_path):
    bad = "(US55024U1097) Tj (12) Tj "                      # quantity only: old code stored value 0.0
    with pytest.raises(RuntimeError, match="refusing partial holdings"):
        portfolio_csv._parse_smartbroker_pdf(_pdf(tmp_path / "s.pdf", GOOD_ROW + bad))


def test_pdf_row_with_unreadable_number_refuses_partial_holdings(tmp_path):
    bad = "(NL0009805522) Tj (n/a) Tj (1) Tj (2) Tj (3) Tj (4) Tj "   # old code skipped the row silently
    with pytest.raises(RuntimeError, match="NL0009805522"):
        portfolio_csv._parse_smartbroker_pdf(_pdf(tmp_path / "s.pdf", GOOD_ROW + bad))
