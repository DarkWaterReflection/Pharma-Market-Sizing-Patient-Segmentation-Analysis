"""Data ingestion: source-specific loaders behind a common registry.

Two backends share one interface:
  * synthetic  -> CMS-shaped fixtures generated offline (default, reproducible)
  * real       -> public CMS Provider Data API loaders (network-dependent)

Both emit standardized tables conforming to ``common.schemas``.
"""

from pharma_mi.ingestion.registry import SourceRegistry, ingest_all

__all__ = ["SourceRegistry", "ingest_all"]
