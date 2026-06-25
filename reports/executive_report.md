# Type 2 Diabetes Mellitus — Commercial Opportunity Assessment

*Generated 2026-06-25 · Data mode: synthetic · Therapeutic area: T2DM*

## 1. Executive Summary
This assessment sizes the Type 2 Diabetes Mellitus opportunity for the **GLP-1 receptor agonists**
class using public CMS-style data and an epidemiological apportionment model.
We estimate a **Total Addressable Market (TAM) of 18,773,666 patients**, a
**Serviceable Available Market (SAM) of 4,925,526**, and a realistic
**Serviceable Obtainable Market (SOM) of 912,564 patients**, corresponding to an
illustrative SOM revenue opportunity of **$5.48B** at a net annual therapy
cost of $6,000. Patient adoption is
projected to grow at **~4.5% CAGR** over the 5-year horizon (champion
model: **linear**). Highest-priority geographies: **WV, OK, MS, LA, IN**.

## 2. Market Overview
The analysis covers 51 states across 5 annual
periods. Type 2 Diabetes Mellitus is a high-prevalence chronic condition in the Medicare-age
population, with strong geographic variation in diagnosed prevalence and class
penetration — the core drivers of the opportunity map in Section 6.

## 3. Market Sizing Results
| Metric | Low | Base | High |
|---|---|---|---|
| TAM | 17,847,589 | 18,773,666 | 19,758,214 |
| SAM | 4,215,855 | 4,925,526 | 5,786,123 |
| SOM | 668,188 | 912,564 | 1,209,064 |

*Bands are 80% Monte Carlo credible intervals
propagated through the funnel.* Method cards:
- **TAM**: `pop_at_risk x diagnosed_prevalence` — source: CMS Chronic Conditions 65+ diabetes prevalence range
- **SAM**: `TAM x treated_rate x eligible_for_class x access_coverage` — source: NHANES/claims treated-diabetes literature; Guideline-eligible (ASCVD/CKD/obesity) approximation; Medicare Part D coverage / utilization-management proxy
- **SOM**: `SAM x obtainable_share` — source: Analog GLP-1 launch capture curves

## 4. Patient Segmentation Findings
K-Means selected **k = 3** segments (silhouette = 0.233)
on a **synthetic, marginal-calibrated patient cohort** (public CMS data is not
patient-level). Personas:
- **Low-utilization treatment-naive younger-senior T2DM patients** — 49.4% of cohort (n=2967), mean age 73, utilization 0.12
- **Moderate-utilization treatment-naive younger-senior T2DM patients** — 16.4% of cohort (n=985), mean age 73, utilization 0.37
- **Low-utilization treatment-experienced younger-senior T2DM patients** — 34.1% of cohort (n=2048), mean age 72, utilization 0.13

## 5. Treatment Pattern Analysis
Drug-class utilization, an adherence proxy (claims-per-beneficiary), and provider
prescribing concentration (HHI = 0.0009)
are analyzed. The treatment-pathway Sankey traces diagnosed→class→persistence
(persistence is a *proxy*, not a measured longitudinal rate).

## 6. Geographic Opportunity Assessment
Composite opportunity scores combine prevalence, white space (1−penetration),
growth, access feasibility, and coverage favorability. **Top opportunity states:
WV, OK, MS, LA, IN.** 9 states flagged as hotspots
(high need + low penetration).

## 7. Forecast Results
Champion model **linear** selected via rolling-origin backtest. Leaderboard:
| Model | MAE | RMSE | MAPE |
|---|---|---|---|
| linear | 73314.8 | 75380.3 | 1.05 |
| exp_smoothing | 155879.8 | 165451.2 | 2.2 |
| arima | 347158.9 | 354778.4 | 4.95 |
| naive | 358833.8 | 364236.4 | 5.1 |

Base-scenario class-patient adoption grows from 7,795,350 to 9,298,766 over
the horizon (~4.5% CAGR), with optimistic/conservative scenarios at
±14%.

## 8. Commercial Opportunity Assessment
At $6,000 net annual therapy cost, the
SOM represents **$5.48B** in annual revenue opportunity. Forecasted
base-case captured revenue reaches **$10.34B**
by 2028.

## 9. Strategic Recommendations
1. **Prioritize** the 6 top-tier states (WV, OK, MS, LA, IN) for early commercial investment.
2. **Target** high-utilization treatment-experienced personas where switching/add-on potential is greatest.
3. **Address white space** in high-prevalence, low-penetration hotspots via access and provider education.
4. **Monitor** the adoption curve against the champion forecast; re-plan if actuals diverge beyond the 80% band.

## 10. Limitations
- Public CMS data is **provider/geography aggregated, not patient-level**; patient counts are epidemiologically apportioned.
- Estimates skew to the **Medicare 65+** population; commercial/Medicaid age bands are out of scope here.
- **Small-cell suppression** (counts < 11) introduces censored-range imputation uncertainty.
- Persistence/adherence are **proxies**, not measured from fill-level continuity.
- In `synthetic` mode, figures are illustrative; switch to `real` mode with configured CMS dataset IDs for live data.

## 11. Future Opportunities
- Integrate DUA-gated patient-level claims (CCW/LDS) and commercial datasets (IQVIA/Symphony) via the existing adapter interface.
- Add payer/formulary modeling, county-level resolution, HEOR/cost-effectiveness, and competitive share-of-voice.
- Productionize with a warehouse + orchestration (dbt + Prefect/Airflow) and incremental refresh.
