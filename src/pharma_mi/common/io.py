"""IO helpers. Parquet is the inter-stage interchange format; CSV is used for
small human-readable reference and output tables.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from pharma_mi.common.logging import get_logger

log = get_logger(__name__)


def ensure_dir(path: Path) -> Path:
    """Create ``path`` (and parents) if needed; return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_table(df: pd.DataFrame, path: Path) -> Path:
    """Write a DataFrame to parquet (preferred) or csv based on suffix."""
    ensure_dir(path.parent)
    if path.suffix in (".parquet", ".pq"):
        try:
            df.to_parquet(path, index=False)
        except (ImportError, ValueError):
            # Fall back to CSV if no parquet engine is available.
            path = path.with_suffix(".csv")
            df.to_csv(path, index=False)
    else:
        df.to_csv(path, index=False)
    log.info("table.written", path=str(path), rows=len(df), cols=len(df.columns))
    return path


def read_table(path: Path) -> pd.DataFrame:
    """Read a parquet or csv table, tolerating a parquet->csv fallback."""
    if not path.exists() and path.suffix in (".parquet", ".pq"):
        alt = path.with_suffix(".csv")
        if alt.exists():
            path = alt
    if path.suffix in (".parquet", ".pq"):
        return pd.read_parquet(path)
    return pd.read_csv(path)
