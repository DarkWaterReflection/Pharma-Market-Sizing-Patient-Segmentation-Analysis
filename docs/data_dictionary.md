# Data Dictionary

Stage-by-stage column contracts (enforced by `common/schemas.py`).

## Raw / standardized — `prescriber`
| Column | Type | Description |
|---|---|---|
| npi | int | Prescriber NPI |
| state | str | State abbreviation |
| county_fips | str | County FIPS (state-prefixed) |
| provider_type | str | Specialty bucket |
| drug_class | str | Therapeutic class key (e.g. `glp1`, `sglt2`) |
| year | int | Calendar year |
| beneficiary_count | float | Distinct beneficiaries (NaN if suppressed pre-clean) |
| claim_count | float | Total claims |
| suppressed | bool | CMS small-cell suppression flag |

## `prevalence`
| Column | Type | Description |
|---|---|---|
| state | str | State |
| condition | str | Condition short name |
| year | int | Year |
| prevalence | float | Diagnosed prevalence (share of pop_at_risk) |
| pop_at_risk | int | Population denominator (65+) |

## Processed — `features` (state × year)
| Column | Type | Description |
|---|---|---|
| state, county_fips, year | — | Keys |
| pop_at_risk | int | Denominator |
| diagnosed_prevalence | float | From prevalence source |
| diagnosed_patients | float | pop_at_risk × prevalence |
| treated_patients | float | diagnosed × treated_rate |
| class_patients | float | treated × class_share |
| penetration | float | class / treated (∈ [0,1]) |
| yoy_growth | float | YoY growth of class_patients |
| region | str | Census region |

## `market_national` / `market_by_state`
| Column | Type | Description |
|---|---|---|
| geography_level | str | `national` or `state` |
| geography | str | `US` or state |
| metric | str | `TAM` / `SAM` / `SOM` |
| low, base, high | float | Monte Carlo credible band (state: base only) |

## `forecast`
| Column | Type | Description |
|---|---|---|
| year | int | Forecast year |
| metric | str | Forecasted quantity |
| scenario | str | `base` / `optimistic` / `conservative` |
| value, lower, upper | float | Central + prediction interval |

## `opportunity`
| Column | Type | Description |
|---|---|---|
| state | str | State |
| opportunity_score | float | Composite ∈ [0,1] |
| rank | int | 1 = best |
| hotspot | bool | High need + high white space |

## `personas`
| Column | Type | Description |
|---|---|---|
| segment | int | Cluster id |
| persona | str | Human-readable persona name |
| n, share | int/float | Segment size and share |
| age, utilization_intensity, … | float | Centroid feature means |
