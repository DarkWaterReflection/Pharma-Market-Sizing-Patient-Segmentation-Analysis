"""Backtesting, model selection, and scenario forecasting.

Uses rolling-origin (expanding-window) backtesting to score each model on
MAE / RMSE / MAPE, selects the champion (lowest MAPE that still beats naive),
then refits on the full history to produce base/optimistic/conservative
scenario projections with simple prediction intervals.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pharma_mi.common.config import AppConfig
from pharma_mi.common.logging import get_logger
from pharma_mi.common.schemas import FORECAST_COLUMNS, validate_columns
from pharma_mi.forecasting.models import MODEL_ZOO

log = get_logger(__name__)


@dataclass
class ForecastResult:
    forecast: pd.DataFrame              # FORECAST_COLUMNS contract
    leaderboard: pd.DataFrame           # model -> MAE/RMSE/MAPE
    champion: str
    history: pd.DataFrame = field(default_factory=pd.DataFrame)


def _metrics(actual: np.ndarray, pred: np.ndarray) -> tuple[float, float, float]:
    err = actual - pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    denom = np.where(actual == 0, np.nan, actual)
    mape = float(np.nanmean(np.abs(err / denom)) * 100)
    return mae, rmse, mape


def _backtest_model(history: np.ndarray, fn, min_train: int = 2) -> tuple[float, float, float]:
    """Expanding-window one-step-ahead backtest."""
    actuals, preds = [], []
    for cut in range(min_train, len(history)):
        train = history[:cut]
        pred = fn(train, 1)[0]
        actuals.append(history[cut])
        preds.append(pred)
    if not actuals:
        return np.inf, np.inf, np.inf
    return _metrics(np.array(actuals), np.array(preds))


def forecast_metric(
    series: pd.DataFrame,
    cfg: AppConfig,
    value_col: str = "value",
    metric_name: str = "class_patients",
) -> ForecastResult:
    """Backtest the model zoo on a year-indexed series and project the champion.

    Args:
        series: DataFrame with columns ['year', value_col], one row per year.
    """
    series = series.sort_values("year")
    history = series[value_col].to_numpy(dtype=float)
    years = series["year"].to_numpy()
    horizon = cfg.forecasting.horizon_years

    # --- Backtest leaderboard ----------------------------------------------
    rows = []
    for name, spec in MODEL_ZOO.items():
        if len(history) < spec["min_obs"] + 1:
            continue
        mae, rmse, mape = _backtest_model(history, spec["fn"])
        rows.append({"model": name, "MAE": round(mae, 1), "RMSE": round(rmse, 1), "MAPE": round(mape, 2)})
    leaderboard = pd.DataFrame(rows).sort_values("MAPE").reset_index(drop=True)

    naive_mape = float(leaderboard.loc[leaderboard.model == "naive", "MAPE"].min()) if "naive" in leaderboard.model.values else np.inf
    non_naive = leaderboard[leaderboard.model != "naive"]
    # Champion: best non-naive model that beats naive; else fall back to linear.
    if len(non_naive) and non_naive.iloc[0]["MAPE"] <= naive_mape:
        champion = str(non_naive.iloc[0]["model"])
    else:
        champion = "linear"
    fn = MODEL_ZOO[champion]["fn"]

    # --- Refit on full history and project base scenario --------------------
    base = fn(history, horizon)
    # Prediction interval width from backtest RMSE of the champion (fallback 8%).
    champ_rmse = float(leaderboard.loc[leaderboard.model == champion, "RMSE"].min()) if champion in leaderboard.model.values else history[-1] * 0.08
    future_years = list(range(int(years[-1]) + 1, int(years[-1]) + 1 + horizon))

    out_rows = []
    for scen, mult in cfg.forecasting.scenarios.items():
        for i, yr in enumerate(future_years):
            val = float(base[i] * mult)
            spread = champ_rmse * np.sqrt(i + 1)
            out_rows.append(
                {
                    "year": yr,
                    "metric": metric_name,
                    "scenario": scen,
                    "value": round(val),
                    "lower": round(max(0.0, val - 1.28 * spread)),
                    "upper": round(val + 1.28 * spread),
                }
            )
    forecast = pd.DataFrame(out_rows)
    validate_columns(forecast, FORECAST_COLUMNS, "forecast_metric")

    hist_df = pd.DataFrame({"year": years, "metric": metric_name, "value": history})
    log.info("forecast.done", champion=champion, horizon=horizon, metric=metric_name)
    return ForecastResult(forecast=forecast, leaderboard=leaderboard, champion=champion, history=hist_df)
