"""Typed loader for configs/sectors.yaml and the owner cluster mapping."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ipos.config.load import CONFIG_DIR

SECTORS_YAML = CONFIG_DIR / "sectors.yaml"
MAPPING_YAML = CONFIG_DIR / "portfolio_mapping.yaml"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    history_start: str = "2014-01-01"
    ma_weeks: int = 40
    slope_weeks: int = 10
    mom_short_weeks: int = 13
    mom_long_weeks: int = 26
    te_weeks: int = 52
    pctl_weeks: int = 156
    min_weeks: int = 52
    z_long: float = 0.5
    z_short: float = 0.5
    pctl_hi: float = 70
    pctl_lo: float = 30
    state_score_min: int = 2
    state_exit_score: int = 1
    direction_weeks: int = 8
    z_direction: float = 0.5
    z_direction_exit: float = 0.25
    cluster_state_min: float = 1.0


class Benchmark(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    region: str
    ticker: str


class Sector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    group: str
    region: str
    ticker: str
    benchmark: str
    clusters: list[str] = Field(default_factory=list)
    note: str | None = None
    kind: str = "sector"   # "market" = a price line (index, commodity) that is not a sector and never joins a cluster

    @model_validator(mode="after")
    def _market_has_no_cluster(self) -> "Sector":
        if self.kind not in ("sector", "market"):
            raise ValueError(f"{self.id}: kind must be 'sector' or 'market'")
        if self.kind == "market" and self.clusters:
            raise ValueError(f"{self.id}: a market line must not carry clusters (it would count in cluster rollups)")
        return self


class SectorsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_chain: list[str] = ["yahoo"]
    source_tests: dict[str, str] = Field(default_factory=dict)
    rule: Rule = Field(default_factory=Rule)
    benchmarks: dict[str, Benchmark]
    universe: list[Sector]

    def validate_refs(self) -> None:
        ids = [s.id for s in self.universe]
        dup = {i for i in ids if ids.count(i) > 1}
        if dup or set(ids) & set(self.benchmarks):
            raise ValueError(f"sectors.yaml: duplicate ids {dup or set(ids) & set(self.benchmarks)}")
        for s in self.universe:
            if s.benchmark not in self.benchmarks:
                raise ValueError(f"sectors.yaml: {s.id} benchmark {s.benchmark!r} not defined")


def load_config(path: Path | str | None = None) -> SectorsConfig:
    cfg = SectorsConfig.model_validate(yaml.safe_load(Path(path or SECTORS_YAML).read_text(encoding="utf-8")))
    cfg.validate_refs()
    return cfg


def load_holdings(path: Path | str | None = None) -> dict[str, dict]:
    """cluster_id -> {"display_name": str, "names": [held instrument names]}."""
    m = yaml.safe_load(Path(path or MAPPING_YAML).read_text(encoding="utf-8"))
    names = m.get("instrument_names") or {}
    out: dict[str, dict] = {
        cid: {"display_name": d.get("display_name", cid), "names": []}
        for cid, d in (m.get("sector_definitions") or {}).items()
    }
    for isin, cid in (m.get("sectors") or {}).items():
        out.setdefault(cid, {"display_name": cid, "names": []})["names"].append(names.get(isin, isin))
    return out
