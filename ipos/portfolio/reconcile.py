"""Holdings reconciliation: broker exports vs. portfolio_mapping.yaml vs. action matrix.

DISPLAY AND CHECK ONLY. Nothing here feeds a weight, a target or an order.

Three lists that must agree, and what a disagreement means:

* In an export, not in the matrix   -> a holding was dropped by code: always a defect (MISMATCH).
* In an export, no module / sector  -> a mapping gap: the row exists but is classed Unmapped /
                                       OTHER_UNCLASSIFIED (MISMATCH).
* In the mapping, not in any export -> a mapping line with no position behind it. Either the
                                       position was closed since the mapping line was written, or
                                       the export is incomplete or stale. The matrix correctly has
                                       no row (nothing to trade); the owner must see the list so a
                                       "held" claim made from the mapping alone cannot pass unnoticed
                                       (STALE_MAPPING).

``reconcile_holdings`` is pure; ``load_reconciliation_config`` reads the mapping file once.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import pandas as pd
import yaml

from ipos.config.load import REPO_ROOT

MAPPING_PATH = REPO_ROOT / "configs" / "portfolio_mapping.yaml"

OK = "OK"
MISMATCH = "MISMATCH"
STALE_MAPPING = "STALE_MAPPING"


def load_reconciliation_config(path: Path | None = None) -> dict[str, dict[str, str]]:
    """Mapping-file sections the reconciliation needs: modules, sectors, names, brokers."""
    p = path or MAPPING_PATH
    raw: dict[str, Any] = {}
    if p.exists():
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {
        "modules": {str(k): str(v) for k, v in (raw.get("mappings") or {}).items()},
        "sectors": {str(k): str(v) for k, v in (raw.get("sectors") or {}).items()},
        "names": {str(k): str(v) for k, v in (raw.get("instrument_names") or {}).items()},
        "brokers": {str(k): str(v) for k, v in (raw.get("broker_accounts") or {}).items()},
    }


def reconcile_holdings(
    positions: pd.DataFrame | None,
    matrix_items: Iterable[dict[str, Any]],
    config: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Compare exported positions, mapping lines and action-matrix rows.

    ``positions``: the consolidated export frame (column ``instrument``), or None.
    ``matrix_items``: ``action_matrix["items"]``.
    """
    cfg = config if config is not None else load_reconciliation_config()
    modules, sectors, names, brokers = cfg["modules"], cfg["sectors"], cfg["names"], cfg["brokers"]

    exported = sorted({str(i) for i in positions["instrument"]}) if positions is not None and not positions.empty else []
    in_matrix = {str(it["instrument"]) for it in matrix_items}

    not_in_matrix = [i for i in exported if i not in in_matrix]
    no_module = [i for i in exported if i not in modules]
    no_sector = [i for i in exported if i not in sectors]

    def _row(isin: str) -> dict[str, str | None]:
        return {"instrument": isin, "name": names.get(isin, isin), "module": modules.get(isin),
                "sector": sectors.get(isin), "broker": brokers.get(isin)}

    exported_set = set(exported)
    mapped_not_exported = [_row(i) for i in sorted(modules) if i not in exported_set]

    if not_in_matrix or no_module or no_sector:
        status = MISMATCH
    elif mapped_not_exported:
        status = STALE_MAPPING
    else:
        status = OK

    return {
        "status": status,
        "n_in_export": len(exported),
        "n_in_matrix": len(in_matrix),
        "in_export_not_in_matrix": not_in_matrix,
        "in_export_no_module": no_module,
        "in_export_no_sector": no_sector,
        "n_mapped_not_in_export": len(mapped_not_exported),
        "mapped_not_in_export": mapped_not_exported,
        "note": (
            "Holdings come from the newest broker exports. A mapping line with no position in any export "
            "has no matrix row: it is either closed or missing from an export. Check the broker, then remove "
            "the mapping line or re-export."
        ),
    }
