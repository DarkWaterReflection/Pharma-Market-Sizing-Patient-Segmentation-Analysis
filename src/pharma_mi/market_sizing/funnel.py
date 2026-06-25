"""TAM / SAM / SOM via an epidemiological funnel with Monte Carlo sensitivity.

Funnel
------
    TAM = pop_at_risk x diagnosed_prevalence
    SAM = TAM x treated_rate x eligible_for_class x access_coverage
    SOM = SAM x obtainable_share

Each parameter carries (low, base, high) in the therapeutic-area config. Point
estimates use ``base``; uncertainty bands are produced by sampling each parameter
from a triangular distribution and propagating through the funnel (seeded Monte
Carlo). Every emitted number is therefore traceable to a documented assumption.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pharma_mi.common.config import AppConfig, FunnelParam, TherapeuticAreaConfig
from pharma_mi.common.logging import get_logger
from pharma_mi.common.schemas import MARKET_SIZE_COLUMNS, validate_columns

log = get_logger(__name__)


@dataclass
class MarketSizeResult:
    """Container for sized-market outputs."""

    national: pd.DataFrame          # metric x (low/base/high) national estimates
    by_state: pd.DataFrame          # state x metric estimates (base)
    method_cards: list[dict] = field(default_factory=list)


def _sample(param: FunnelParam, rng: np.random.Generator, n: int) -> np.ndarray:
    """Sample a parameter from a triangular(low, base, high) distribution."""
    lo, mode, hi = param.low, param.base, param.high
    if lo == hi:
        return np.full(n, mode)
    return rng.triangular(lo, mode, hi, n)


def size_market(
    features: pd.DataFrame,
    cfg: AppConfig,
    ta: TherapeuticAreaConfig,
    latest_year: int | None = None,
) -> MarketSizeResult:
    """Compute national and state TAM/SAM/SOM for the most recent year."""
    rng = np.random.default_rng(cfg.random_seed)
    n_iter = cfg.market_sizing.monte_carlo_iterations
    alpha = (1.0 - cfg.market_sizing.interval) / 2.0

    yr = latest_year if latest_year is not None else int(features["year"].max())
    snap = features[features["year"] == yr].copy()
    pop_total = float(snap["pop_at_risk"].sum())

    f = ta.funnel
    # --- National Monte Carlo ----------------------------------------------
    diag = _sample(f["diagnosed_prevalence"], rng, n_iter)
    treat = _sample(f["treated_rate"], rng, n_iter)
    elig = _sample(f["eligible_for_class"], rng, n_iter)
    access = _sample(f["access_coverage"], rng, n_iter)
    obtain = _sample(ta.obtainable_share, rng, n_iter)

    tam = pop_total * diag
    sam = tam * treat * elig * access
    som = sam * obtain

    def band(arr: np.ndarray) -> tuple[float, float, float]:
        return (
            float(np.quantile(arr, alpha)),
            float(np.median(arr)),
            float(np.quantile(arr, 1 - alpha)),
        )

    national_rows = []
    for metric, arr in [("TAM", tam), ("SAM", sam), ("SOM", som)]:
        lo, base, hi = band(arr)
        national_rows.append(
            {
                "geography_level": "national",
                "geography": "US",
                "metric": metric,
                "low": round(lo),
                "base": round(base),
                "high": round(hi),
            }
        )
    national = pd.DataFrame(national_rows)

    # --- State base estimates (use observed prevalence/penetration) --------
    state_rows = []
    for _, r in snap.iterrows():
        s_tam = r["pop_at_risk"] * r["diagnosed_prevalence"]
        s_sam = s_tam * f["treated_rate"].base * f["eligible_for_class"].base * f["access_coverage"].base
        s_som = s_sam * ta.obtainable_share.base
        for metric, val in [("TAM", s_tam), ("SAM", s_sam), ("SOM", s_som)]:
            state_rows.append(
                {
                    "geography_level": "state",
                    "geography": r["state"],
                    "metric": metric,
                    "low": np.nan,
                    "base": round(val),
                    "high": np.nan,
                }
            )
    by_state = pd.DataFrame(state_rows)

    validate_columns(national, MARKET_SIZE_COLUMNS, "size_market.national")
    validate_columns(by_state, MARKET_SIZE_COLUMNS, "size_market.by_state")

    # --- Method cards (explainability) -------------------------------------
    cards = [
        {
            "metric": "TAM",
            "formula": "pop_at_risk x diagnosed_prevalence",
            "inputs": {"pop_at_risk": round(pop_total), "diagnosed_prevalence": f["diagnosed_prevalence"].base},
            "source": f["diagnosed_prevalence"].source,
        },
        {
            "metric": "SAM",
            "formula": "TAM x treated_rate x eligible_for_class x access_coverage",
            "inputs": {
                "treated_rate": f["treated_rate"].base,
                "eligible_for_class": f["eligible_for_class"].base,
                "access_coverage": f["access_coverage"].base,
            },
            "source": "; ".join(
                f[k].source for k in ["treated_rate", "eligible_for_class", "access_coverage"]
            ),
        },
        {
            "metric": "SOM",
            "formula": "SAM x obtainable_share",
            "inputs": {"obtainable_share": ta.obtainable_share.base},
            "source": ta.obtainable_share.source,
        },
    ]

    log.info(
        "market_sizing.done",
        year=yr,
        tam_base=int(national.loc[national.metric == "TAM", "base"].iloc[0]),
        sam_base=int(national.loc[national.metric == "SAM", "base"].iloc[0]),
        som_base=int(national.loc[national.metric == "SOM", "base"].iloc[0]),
    )
    return MarketSizeResult(national=national, by_state=by_state, method_cards=cards)
