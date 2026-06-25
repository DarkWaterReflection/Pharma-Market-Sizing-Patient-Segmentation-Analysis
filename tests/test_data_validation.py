"""Data-validation tests: schema contracts, suppression handling, no bad values."""

from __future__ import annotations

import pandas as pd
import pytest

from pharma_mi.common.schemas import (
    FEATURE_COLUMNS,
    PRESCRIBER_COLUMNS,
    SchemaError,
    assert_non_negative,
    validate_columns,
)
from pharma_mi.preprocessing import clean_prescriber


def test_validate_columns_raises_on_missing():
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(SchemaError):
        validate_columns(df, ["a", "b"], "test")


def test_validate_columns_raises_on_empty():
    with pytest.raises(SchemaError):
        validate_columns(pd.DataFrame({"a": []}), ["a"], "test")


def test_prescriber_contract_after_clean(registry, cfg):
    clean = clean_prescriber(registry.get("prescriber"), cfg)
    validate_columns(clean, PRESCRIBER_COLUMNS, "prescriber")
    assert_non_negative(clean, ["beneficiary_count", "claim_count"], "prescriber")


def test_suppression_is_imputed_not_zeroed(registry, cfg):
    clean = clean_prescriber(registry.get("prescriber"), cfg)
    imputed = clean[clean["bene_imputed"]]
    # Suppressed rows must be filled with the censored-range midpoint, never 0.
    assert (imputed["beneficiary_count"] > 0).all()
    assert imputed["beneficiary_count"].max() < cfg.synthetic.suppression_threshold


def test_feature_table_contract(features):
    validate_columns(features, FEATURE_COLUMNS, "features")
    assert (features["penetration"].between(0, 1)).all()
    assert (features["diagnosed_patients"] >= features["treated_patients"]).all()
