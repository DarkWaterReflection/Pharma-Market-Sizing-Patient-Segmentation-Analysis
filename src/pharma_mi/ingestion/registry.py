"""Source registry and top-level ingestion entry point.

Selects the synthetic or real backend based on ``cfg.data_mode`` and writes
standardized tables to ``data/raw``.
"""

from __future__ import annotations

import pandas as pd

from pharma_mi.common.config import AppConfig, TherapeuticAreaConfig
from pharma_mi.common.io import write_table
from pharma_mi.common.logging import get_logger
from pharma_mi.ingestion import cms_loaders, synthetic

log = get_logger(__name__)


class SourceRegistry:
    """Holds standardized source tables and persists them to the raw layer."""

    def __init__(self, tables: dict[str, pd.DataFrame]) -> None:
        self.tables = tables

    def get(self, name: str) -> pd.DataFrame:
        if name not in self.tables:
            raise KeyError(f"Unknown source table '{name}'. Available: {list(self.tables)}")
        return self.tables[name]

    def persist(self, cfg: AppConfig) -> None:
        raw_dir = cfg.abs_path("data_raw")
        for name, df in self.tables.items():
            write_table(df, raw_dir / f"{name}.parquet")


def ingest_all(cfg: AppConfig, ta: TherapeuticAreaConfig) -> SourceRegistry:
    """Run ingestion for the configured data mode and persist raw tables."""
    if cfg.data_mode == "synthetic":
        log.info("ingest.mode", mode="synthetic")
        tables = synthetic.generate(cfg, ta)
    elif cfg.data_mode == "real":
        log.info("ingest.mode", mode="real")
        tables = cms_loaders.load_real(cfg.abs_path("data_raw"))
    else:
        raise ValueError(f"Unknown data_mode: {cfg.data_mode!r} (use 'synthetic' or 'real').")

    registry = SourceRegistry(tables)
    registry.persist(cfg)
    return registry
