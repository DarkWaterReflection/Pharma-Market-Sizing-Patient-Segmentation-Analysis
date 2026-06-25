"""Geographic mapping helpers.

State-level mapping is dependency-free. County choropleths and shapefile joins
use GeoPandas when installed; functions degrade gracefully otherwise so the core
pipeline never hard-depends on the optional ``geo`` extra.
"""

from __future__ import annotations

import pandas as pd

from pharma_mi.common.logging import get_logger

log = get_logger(__name__)


def attach_region(df: pd.DataFrame, fips: pd.DataFrame) -> pd.DataFrame:
    """Attach census region to a state-keyed frame."""
    return df.merge(fips[["state", "region"]], on="state", how="left")


def has_geopandas() -> bool:
    """Return True if GeoPandas is importable (optional dependency)."""
    try:
        import geopandas  # noqa: F401

        return True
    except ImportError:
        return False
