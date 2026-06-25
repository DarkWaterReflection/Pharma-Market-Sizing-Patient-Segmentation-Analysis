"""Cleaning and missing-value handling.

Key domain rule: CMS suppresses small cells (counts < 11). We never silently
fill suppressed values with zero. Instead we impute the midpoint of the censored
range (1..threshold-1) and carry a ``bene_imputed`` flag so the uncertainty is
explicit and auditable downstream.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pharma_mi.common.config import AppConfig
from pharma_mi.common.logging import get_logger
from pharma_mi.common.schemas import PRESCRIBER_COLUMNS, validate_columns

log = get_logger(__name__)


def clean_prescriber(df: pd.DataFrame, cfg: AppConfig) -> pd.DataFrame:
    """Clean the standardized prescriber table.

    Steps: type coercion, de-duplication, suppression-aware imputation, and
    contract validation.
    """
    out = df.copy()
    thr = cfg.synthetic.suppression_threshold

    # Type coercion.
    for col in ("beneficiary_count", "claim_count", "year"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    # De-duplicate on the natural key.
    key = [c for c in ["npi", "drug_class", "year"] if c in out.columns]
    before = len(out)
    out = out.drop_duplicates(subset=key)
    if len(out) < before:
        log.info("clean.deduped", removed=before - len(out))

    # Suppression-aware imputation: masked rows get the censored-range midpoint.
    if "suppressed" not in out.columns:
        out["suppressed"] = out["beneficiary_count"].isna()
    midpoint = (thr - 1) / 2.0
    mask = out["suppressed"].fillna(False)
    out["bene_imputed"] = mask
    out.loc[mask, "beneficiary_count"] = out.loc[mask, "beneficiary_count"].fillna(midpoint)
    # Impute claim_count from the typical claims-per-bene ratio of observed rows.
    ratio = (out.loc[~mask, "claim_count"] / out.loc[~mask, "beneficiary_count"]).replace(
        [np.inf, -np.inf], np.nan
    ).median()
    ratio = float(ratio) if pd.notna(ratio) else 5.0
    out.loc[mask, "claim_count"] = out.loc[mask, "claim_count"].fillna(midpoint * ratio)

    # Any residual gaps: drop rows with no usable geography/key.
    out = out.dropna(subset=["state", "drug_class", "year"])
    out["beneficiary_count"] = out["beneficiary_count"].clip(lower=0)
    out["claim_count"] = out["claim_count"].clip(lower=0)

    validate_columns(out, PRESCRIBER_COLUMNS, "clean_prescriber")
    log.info("clean.done", rows=len(out), imputed=int(mask.sum()))
    return out
