"""Forecasting model zoo.

Every model implements a uniform ``fit_predict(history, horizon) -> np.ndarray``
interface so the backtester can treat them interchangeably. Models are chosen to
degrade gracefully on the short annual series that public CMS data yields:

  * naive            -> last-value carry-forward (baseline to beat)
  * linear           -> OLS trend on time index
  * exp_smoothing    -> Holt's linear trend (statsmodels)
  * arima            -> ARIMA, only when enough observations exist
  * prophet          -> optional; used when installed and series is long enough
"""

from __future__ import annotations

from typing import Callable

import numpy as np

from pharma_mi.common.logging import get_logger

log = get_logger(__name__)

Forecaster = Callable[[np.ndarray, int], np.ndarray]


def naive(history: np.ndarray, horizon: int) -> np.ndarray:
    return np.repeat(history[-1], horizon)


def linear(history: np.ndarray, horizon: int) -> np.ndarray:
    t = np.arange(len(history))
    coef = np.polyfit(t, history, 1)
    future_t = np.arange(len(history), len(history) + horizon)
    return np.polyval(coef, future_t)


def exp_smoothing(history: np.ndarray, horizon: int) -> np.ndarray:
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing

        model = ExponentialSmoothing(history, trend="add", initialization_method="estimated")
        fit = model.fit()
        return np.asarray(fit.forecast(horizon))
    except Exception as exc:  # pragma: no cover - fallback path
        log.warning("forecast.ets_failed", error=str(exc))
        return linear(history, horizon)


def arima(history: np.ndarray, horizon: int) -> np.ndarray:
    try:
        from statsmodels.tsa.arima.model import ARIMA

        order = (1, 1, 0) if len(history) >= 4 else (0, 1, 0)
        fit = ARIMA(history, order=order).fit()
        return np.asarray(fit.forecast(horizon))
    except Exception as exc:  # pragma: no cover - fallback path
        log.warning("forecast.arima_failed", error=str(exc))
        return linear(history, horizon)


def prophet(history: np.ndarray, horizon: int) -> np.ndarray:  # pragma: no cover - optional dep
    try:
        import pandas as pd
        from prophet import Prophet

        df = pd.DataFrame(
            {"ds": pd.date_range("2000-01-01", periods=len(history), freq="YS"), "y": history}
        )
        m = Prophet(yearly_seasonality=False, weekly_seasonality=False, daily_seasonality=False)
        m.fit(df)
        future = m.make_future_dataframe(periods=horizon, freq="YS")
        fc = m.predict(future)
        return fc["yhat"].to_numpy()[-horizon:]
    except Exception as exc:
        log.warning("forecast.prophet_unavailable", error=str(exc))
        return linear(history, horizon)


# Registry consumed by the backtester. ``min_obs`` gates models that need length.
MODEL_ZOO: dict[str, dict] = {
    "naive": {"fn": naive, "min_obs": 1},
    "linear": {"fn": linear, "min_obs": 2},
    "exp_smoothing": {"fn": exp_smoothing, "min_obs": 3},
    "arima": {"fn": arima, "min_obs": 4},
    "prophet": {"fn": prophet, "min_obs": 5},
}
