"""Commercial analytics.

Converts the sized market and forecast into revenue opportunity, penetration,
and a geographic prioritization framework (opportunity x attractiveness). All
dollar figures are illustrative (driven by a configurable net annual therapy
cost) and clearly framed as scenario economics, not guidance.
"""

from __future__ import annotations

import pandas as pd

from pharma_mi.common.config import AppConfig
from pharma_mi.common.logging import get_logger

log = get_logger(__name__)


def commercial_assessment(
    market_national: pd.DataFrame,
    opportunity: pd.DataFrame,
    forecast: pd.DataFrame,
    cfg: AppConfig,
) -> dict[str, pd.DataFrame]:
    """Compute revenue opportunity and a state prioritization framework."""
    price = cfg.commercial.annual_treatment_cost_usd

    # --- Revenue opportunity by funnel stage --------------------------------
    rev = market_national.copy()
    for col in ("low", "base", "high"):
        rev[f"revenue_{col}"] = rev[col] * price
    revenue = rev[["metric", "base", "revenue_low", "revenue_base", "revenue_high"]].rename(
        columns={"base": "patients_base"}
    )

    # --- Forecasted revenue trajectory (base scenario, SOM-proportional) ----
    som_base = float(market_national.loc[market_national.metric == "SOM", "base"].iloc[0])
    sam_base = float(market_national.loc[market_national.metric == "SAM", "base"].iloc[0])
    capture = som_base / sam_base if sam_base else 0.0
    fc_base = forecast[forecast.scenario == "base"].copy()
    fc_base["captured_patients"] = fc_base["value"] * capture
    fc_base["revenue_usd"] = fc_base["captured_patients"] * price
    revenue_trajectory = fc_base[["year", "captured_patients", "revenue_usd"]].reset_index(drop=True)

    # --- Prioritization framework (state) -----------------------------------
    prio = opportunity.copy()
    prio["est_revenue_usd"] = prio["class_patients"] * price
    prio["priority_tier"] = pd.cut(
        prio["opportunity_score"],
        bins=[-0.01, 0.4, 0.6, 1.01],
        labels=["Watch", "Develop", "Prioritize"],
    )
    prioritization = prio[
        ["state", "rank", "opportunity_score", "priority_tier", "est_revenue_usd", "hotspot"]
    ]

    log.info(
        "commercial.done",
        som_revenue_base=round(float(revenue.loc[revenue.metric == "SOM", "revenue_base"].iloc[0])),
        prioritize_states=int((prioritization.priority_tier == "Prioritize").sum()),
    )
    return {
        "revenue": revenue,
        "revenue_trajectory": revenue_trajectory,
        "prioritization": prioritization,
    }
