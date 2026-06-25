# Methodology

This document records the analytical methods and, critically, their assumptions
and limitations. Every quantitative output in the platform traces back to a
parameter documented here or in a therapeutic-area config.

## 1. Data foundation

Public CMS datasets are **provider-, drug-, and geography-aggregated**, released
annually, with **small-cell suppression** (counts < 11 masked). The platform does
*not* claim patient-level CMS data. Two consequences shape every method:

1. **Patient counts are apportioned**, not observed, via an epidemiological funnel.
2. **Suppressed cells are imputed** with the censored-range midpoint and flagged
   (`bene_imputed`), never silently zeroed.

## 2. Market sizing — epidemiological funnel

```
TAM = pop_at_risk x diagnosed_prevalence
SAM = TAM x treated_rate x eligible_for_class x access_coverage
SOM = SAM x obtainable_share
```

- `pop_at_risk`: Medicare 65+ denominators (ACS reference).
- Each funnel parameter carries **(low, base, high) + a `source`** in the
  therapeutic-area config.
- **Point estimates** use `base`; **uncertainty bands** come from a seeded
  **Monte Carlo** that samples each parameter from a triangular(low, base, high)
  distribution and propagates through the funnel. Reported bands are the
  configured credible interval (default 80%).
- **Method cards** accompany every metric (formula + inputs + provenance).
- **Triangulation** (patient-based vs. drug-utilization-based) is supported as a
  credibility check.

## 3. Patient segmentation

Public data is not patient-level, so the clustering deliverable uses a
**synthetic cohort** whose marginals (age, utilization, treatment-experienced
share, geography weighting) are calibrated to the aggregate feature table. It is
labeled synthetic everywhere.

- **K-Means** is primary; `k` is chosen by maximizing **silhouette** over
  candidate values (elbow/Davies-Bouldin available).
- **Hierarchical (Ward)** validates `k`; **DBSCAN** finds niche/outlier segments.
- Features are standardized; results are seeded and reproducible.
- Personas are named from segment centroids (utilization × experience × age).

## 4. Treatment patterns

From provider-aggregated utilization: class-level trends, an **adherence proxy**
(claims-per-beneficiary, an MPR-style intensity signal — *not* measured
continuity), provider prescribing **concentration (HHI)**, and a
**treatment-pathway flow** (Sankey) of diagnosed → class → persistence. Persistence
is an explicit proxy.

## 5. Forecasting

- Model zoo: **naive (baseline)**, **linear trend**, **Holt ETS**, **ARIMA**,
  **Prophet (optional)** — uniform `fit_predict(history, horizon)` interface.
- **Model selection by series length**: short annual panels default to
  trend/ETS; ARIMA/Prophet engage only when enough observations exist.
- **Rolling-origin (expanding-window) backtest** scores **MAE / RMSE / MAPE**;
  the champion is the best non-naive model that beats naive on MAPE.
- Forecasts carry **prediction intervals**; **base/optimistic/conservative**
  scenarios apply configured multipliers.

## 6. Geographic opportunity

Transparent, re-weightable composite of normalized drivers:

```
score = w_prev*prevalence + w_white*(1-penetration) + w_growth*growth
      + w_access*access_feasibility + w_cover*coverage_favorability
```

All drivers are min-max normalized to [0,1]; weights are config'd and exposed
live in the dashboard. Hotspots = high need (prevalence) + high white space.

## 7. Commercial analytics

Revenue opportunity = patients × configurable net annual therapy cost (clearly
illustrative). Forecasted captured revenue scales the adoption forecast by the
SOM/SAM capture ratio. States are tiered (Watch/Develop/Prioritize) by
opportunity score.

## 8. Limitations (carried into every report)

- Aggregation bias; Medicare 65+ skew (misses commercial/Medicaid bands).
- Suppression-induced censoring uncertainty.
- Persistence/adherence are proxies, not measured.
- Synthetic mode is illustrative; switch to real mode for live CMS data.
- Dollar figures are scenario economics, not financial guidance.
