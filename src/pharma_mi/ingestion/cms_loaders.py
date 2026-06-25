"""Real public CMS data loaders.

These call the CMS Provider Data API (data.cms.gov). They are network-dependent
and require valid ``dataset_id`` values in ``config/data_sources.yaml`` (CMS
versions releases by year). Each loader follows the same fetch -> validate ->
standardize contract as the synthetic backend, so the rest of the pipeline is
agnostic to data origin.

This module is intentionally import-safe without network access; ``requests`` is
only used inside the loader functions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from pharma_mi.common.config import project_root
from pharma_mi.common.logging import get_logger

log = get_logger(__name__)


def _load_source_registry() -> dict[str, Any]:
    path = project_root() / "config" / "data_sources.yaml"
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def fetch_cms_dataset(dataset_id: str, api: str, limit: int = 50_000) -> pd.DataFrame:
    """Fetch a CMS dataset page-by-page from the Provider Data API.

    Args:
        dataset_id: CMS dataset release UUID.
        api: Base API URL.
        limit: Max rows to retrieve (paged in 5k chunks).

    Returns:
        Raw DataFrame as returned by CMS (un-standardized).
    """
    import requests  # local import keeps the module import-safe offline

    rows: list[dict[str, Any]] = []
    size = 5_000
    offset = 0
    url = f"{api}/{dataset_id}/data"
    while offset < limit:
        resp = requests.get(url, params={"size": size, "offset": offset}, timeout=60)
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        rows.extend(batch)
        offset += size
        if len(batch) < size:
            break
    log.info("cms.fetched", dataset_id=dataset_id, rows=len(rows))
    return pd.DataFrame(rows)


def standardize_prescriber(raw: pd.DataFrame, key_columns: dict[str, str]) -> pd.DataFrame:
    """Map raw Part D prescriber columns to the standardized prescriber contract.

    Note: NDC->class mapping and ZIP->county_fips enrichment are applied in the
    preprocessing stage; here we only rename and coerce types.
    """
    inv = {v: k for k, v in key_columns.items()}
    df = raw.rename(columns=inv)
    keep = [c for c in ["npi", "drug_name", "generic_name", "beneficiary_count", "claim_count"] if c in df.columns]
    df = df[keep].copy()
    for col in ("beneficiary_count", "claim_count"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def load_real(cache_dir: Path) -> dict[str, pd.DataFrame]:
    """Load configured real CMS sources, caching raw pulls to ``cache_dir``.

    Returns standardized tables keyed by logical source name. Raises a clear
    error if dataset IDs are still placeholders, guiding the user to configure
    them (the synthetic backend remains the zero-setup default).
    """
    registry = _load_source_registry()
    sources = registry["sources"]
    out: dict[str, pd.DataFrame] = {}
    cache_dir.mkdir(parents=True, exist_ok=True)

    for name, spec in sources.items():
        ds = spec.get("dataset_id", "")
        if not ds or ds.startswith("REPLACE_WITH"):
            raise RuntimeError(
                f"Source '{name}' has a placeholder dataset_id. Set a real CMS "
                f"release UUID in config/data_sources.yaml, or use data_mode: synthetic."
            )
        raw = fetch_cms_dataset(ds, spec["api"])
        raw.to_parquet(cache_dir / f"{name}_raw.parquet", index=False)
        if name == "part_d_prescriber":
            out["prescriber"] = standardize_prescriber(raw, spec["key_columns"])
        else:
            out[name] = raw
    return out
