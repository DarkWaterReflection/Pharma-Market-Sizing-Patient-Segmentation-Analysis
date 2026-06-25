"""Geographic opportunity scoring.

Builds a transparent, re-weightable composite opportunity score per state from
normalized drivers:

    score = w_prev * prevalence
          + w_white * (1 - penetration)        # white space
          + w_growth * growth
          + w_access * access_feasibility
          + w_cover  * coverage_favorability

All drivers are min-max normalized to [0, 1] so weights are interpretable. The
weights live in config and are exposed live in the dashboard.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pharma_mi.common.config import AppConfig
from pharma_mi.common.logging import get_logger
from pharma_mi.common.schemas import OPPORTUNITY_COLUMNS, validate_columns

log = get_logger(__name__)


def _norm(s: pd.Series) -> pd.Series:
    lo, hi = s.min(), s.max()
    if hi == lo:
        return pd.Series(np.full(len(s), 0.5), index=s.index)
    return (s - lo) / (hi - lo)


def score_opportunity(
    features: pd.DataFrame, cfg: AppConfig, weights: dict[str, float] | None = None
) -> pd.DataFrame:
    """Compute and rank per-state opportunity scores for the latest year."""
    w = weights or cfg.geographic.opportunity_weights
    latest = features[features.year == features.year.max()].copy()

    # Access feasibility proxy: class-treated patient mass (provider activity).
    latest["access_feasibility"] = _norm(latest["class_patients"])
    # Coverage favorability proxy: inverse of penetration variance is not
    # available; use treated_rate consistency proxy -> use prevalence-adjusted.
    latest["coverage_favorability"] = _norm(latest["treated_patients"])

    drivers = pd.DataFrame(
        {
            "prevalence": _norm(latest["diagnosed_prevalence"]),
            "white_space": _norm(1 - latest["penetration"]),
            "growth": _norm(latest["yoy_growth"]),
            "access_feasibility": latest["access_feasibility"].to_numpy(),
            "coverage_favorability": latest["coverage_favorability"].to_numpy(),
        },
        index=latest.index,
    )

    score = sum(w[k] * drivers[k] for k in w)
    latest["opportunity_score"] = (score / sum(w.values())).round(4)
    latest = latest.sort_values("opportunity_score", ascending=False)
    latest["rank"] = np.arange(1, len(latest) + 1)

    # Hotspot flag: high need (prevalence) + high white space (low penetration).
    latest["hotspot"] = (
        (drivers["prevalence"] > 0.6).reindex(latest.index)
        & (drivers["white_space"] > 0.6).reindex(latest.index)
    )

    cols = ["state", "opportunity_score", "rank", "hotspot", "penetration", "diagnosed_prevalence", "class_patients"]
    out = latest[[c for c in cols if c in latest.columns]].reset_index(drop=True)
    validate_columns(out, OPPORTUNITY_COLUMNS, "score_opportunity")
    log.info("geographic.scored", states=len(out), hotspots=int(out["hotspot"].sum()))
    return out
