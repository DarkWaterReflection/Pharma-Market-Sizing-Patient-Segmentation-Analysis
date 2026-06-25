"""Inter-stage data contracts.

Each pipeline stage emits a DataFrame that must satisfy one of these column
contracts. ``validate_columns`` provides a lightweight, dependency-free check
used by the QA suite and at stage boundaries. (If ``pandera`` is installed, the
``*_SCHEMA`` constants can be upgraded to full statistical schemas.)
"""

from __future__ import annotations

import pandas as pd


class SchemaError(ValueError):
    """Raised when a DataFrame violates a stage contract."""


# Required columns per artifact (the contract between agents/stages).
PRESCRIBER_COLUMNS = [
    "npi", "state", "county_fips", "provider_type",
    "drug_class", "year", "beneficiary_count", "claim_count",
]

PREVALENCE_COLUMNS = ["state", "condition", "year", "prevalence", "pop_at_risk"]

FEATURE_COLUMNS = [
    "state", "county_fips", "year", "pop_at_risk", "diagnosed_patients",
    "treated_patients", "class_patients", "penetration", "yoy_growth",
]

MARKET_SIZE_COLUMNS = [
    "geography_level", "geography", "metric", "low", "base", "high",
]

SEGMENT_COLUMNS = ["patient_id", "segment", "age", "utilization_intensity"]

FORECAST_COLUMNS = ["year", "metric", "scenario", "value", "lower", "upper"]

OPPORTUNITY_COLUMNS = ["state", "opportunity_score", "rank"]


def validate_columns(df: pd.DataFrame, required: list[str], name: str) -> pd.DataFrame:
    """Assert that ``df`` contains all ``required`` columns; return df unchanged.

    Raises:
        SchemaError: if any required column is missing or the frame is empty.
    """
    if df is None or len(df) == 0:
        raise SchemaError(f"[{name}] DataFrame is empty.")
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SchemaError(f"[{name}] missing required columns: {missing}")
    return df


def assert_non_negative(df: pd.DataFrame, columns: list[str], name: str) -> pd.DataFrame:
    """Assert that the given numeric columns contain no negative values."""
    for col in columns:
        if col in df.columns and (df[col].dropna() < 0).any():
            raise SchemaError(f"[{name}] column '{col}' contains negative values.")
    return df
