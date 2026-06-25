"""Feature engineering -> analysis-ready feature table.

Builds the state x year feature store that the market-sizing, geographic, and
forecasting modules consume. Joins prescriber utilization to prevalence and
population denominators, and derives the epidemiological funnel building blocks:
diagnosed / treated / class-treated patient counts, penetration, and growth.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pharma_mi.common.config import AppConfig, TherapeuticAreaConfig
from pharma_mi.common.logging import get_logger
from pharma_mi.common.schemas import FEATURE_COLUMNS, validate_columns

log = get_logger(__name__)


def build_feature_table(
    prescriber: pd.DataFrame,
    prevalence: pd.DataFrame,
    acs: pd.DataFrame,
    cfg: AppConfig,
    ta: TherapeuticAreaConfig,
) -> pd.DataFrame:
    """Construct the state x year analysis-ready feature table."""
    target = ta.target_class

    # Total treated beneficiaries (all classes) and target-class beneficiaries
    # per state-year, from prescriber utilization.
    grp = (
        prescriber.groupby(["state", "year", "drug_class"], as_index=False)["beneficiary_count"]
        .sum()
    )
    treated = (
        grp.groupby(["state", "year"], as_index=False)["beneficiary_count"]
        .sum()
        .rename(columns={"beneficiary_count": "treated_benes_raw"})
    )
    target_treated = (
        grp[grp.drug_class == target]
        .groupby(["state", "year"], as_index=False)["beneficiary_count"]
        .sum()
        .rename(columns={"beneficiary_count": "class_benes_raw"})
    )

    # Prevalence + population denominators.
    prev = prevalence.rename(columns={"prevalence": "diagnosed_prevalence"})
    base = prev.merge(treated, on=["state", "year"], how="left").merge(
        target_treated, on=["state", "year"], how="left"
    )
    base = base.merge(acs[["state", "region"]], on="state", how="left")
    base[["treated_benes_raw", "class_benes_raw"]] = base[
        ["treated_benes_raw", "class_benes_raw"]
    ].fillna(0.0)

    # Epidemiological building blocks (patient apportionment).
    treated_rate = ta.funnel["treated_rate"].base
    base["diagnosed_patients"] = base["pop_at_risk"] * base["diagnosed_prevalence"]
    base["treated_patients"] = base["diagnosed_patients"] * treated_rate
    # Class-treated patients: scale the (sampled) prescriber class share onto the
    # apportioned treated population, so geographic variation is preserved.
    base["class_share"] = np.where(
        base["treated_benes_raw"] > 0,
        base["class_benes_raw"] / base["treated_benes_raw"],
        0.0,
    )
    base["class_patients"] = base["treated_patients"] * base["class_share"]
    base["penetration"] = np.where(
        base["treated_patients"] > 0,
        base["class_patients"] / base["treated_patients"],
        0.0,
    )

    # Year-over-year growth of class patients.
    base = base.sort_values(["state", "year"])
    base["yoy_growth"] = (
        base.groupby("state")["class_patients"].pct_change().replace([np.inf, -np.inf], np.nan)
    )
    base["yoy_growth"] = base["yoy_growth"].fillna(0.0)

    # county_fips placeholder at state grain (county detail handled in geo module).
    base["county_fips"] = base["state"]

    cols = FEATURE_COLUMNS + ["region", "diagnosed_prevalence", "class_share"]
    out = base[[c for c in cols if c in base.columns]].copy()
    validate_columns(out, FEATURE_COLUMNS, "build_feature_table")
    log.info("features.built", rows=len(out), states=out.state.nunique())
    return out
