"""Forecast-validation tests: metrics, champion selection, interval coverage."""

from __future__ import annotations

import numpy as np
import pandas as pd

from pharma_mi.forecasting import forecast_metric
from pharma_mi.forecasting.backtest import _metrics


def test_metrics_zero_error_is_perfect():
    a = np.array([1.0, 2.0, 3.0])
    mae, rmse, mape = _metrics(a, a)
    assert mae == 0 and rmse == 0 and mape == 0


def test_forecast_contract_and_scenarios(cfg):
    series = pd.DataFrame({"year": [2019, 2020, 2021, 2022, 2023], "value": [100, 120, 145, 170, 200]})
    result = forecast_metric(series, cfg)
    assert set(result.forecast["scenario"].unique()) == set(cfg.forecasting.scenarios)
    assert len(result.forecast) == cfg.forecasting.horizon_years * len(cfg.forecasting.scenarios)
    # Intervals must bracket the central value.
    assert (result.forecast["lower"] <= result.forecast["value"]).all()
    assert (result.forecast["value"] <= result.forecast["upper"]).all()


def test_champion_beats_or_matches_naive_on_trend(cfg):
    # Clean upward trend: a trend model should be chosen over naive.
    series = pd.DataFrame({"year": range(2015, 2023), "value": [10, 20, 30, 40, 50, 60, 70, 80]})
    result = forecast_metric(series, cfg)
    assert result.champion in {"linear", "exp_smoothing", "arima", "prophet"}
    # Forecast should continue rising for an increasing series (base scenario).
    base = result.forecast[result.forecast.scenario == "base"].sort_values("year")
    assert base["value"].iloc[-1] > series["value"].iloc[-1]
