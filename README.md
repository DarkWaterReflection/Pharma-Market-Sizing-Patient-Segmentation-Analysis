# Pharma Market Sizing & Patient Segmentation Analytics Platform

A modular, production-grade commercial-intelligence platform that turns **public
CMS data** into the artifacts a pharma brand / market-access / commercial-analytics
team actually consumes: a sized market (TAM/SAM/SOM), patient segments, treatment
pathways, geographic opportunity maps, multi-model forecasts, and an executive
report — surfaced through a Streamlit dashboard and orchestrated by a 12-agent
Ruflo swarm.

> **Data honesty.** Public CMS data is **provider/geography aggregated, not
> patient-level.** Patient counts here are *epidemiologically apportioned*, and
> the patient-level clustering runs on a clearly-labeled **synthetic cohort
> calibrated to real aggregate marginals.** This framing is intentional and is
> documented in every output.

Default exemplar therapeutic area: **Type 2 Diabetes (GLP-1 class lens)** — fully
config-driven and therapeutic-area-agnostic.

## Quickstart

```bash
# 1. Install (core deps; extras: forecast, geo, dashboard, dev)
python -m pip install -e ".[dev,dashboard]"

# 2. Run the full pipeline (synthetic data, zero setup, fully reproducible)
pharma-mi run

# 3. Launch the dashboard
streamlit run dashboard/app.py

# 4. Run the tests
pytest
```

Outputs land in `reports/` (executive report + figures) and `data/processed/`
(analysis-ready parquet tables).

## What it does

| Capability | Module | Output |
|---|---|---|
| Market sizing (TAM/SAM/SOM + Monte Carlo bands) | `market_sizing/` | `market_national.parquet`, method cards |
| Patient segmentation (K-Means/Hierarchical/DBSCAN) | `segmentation/` | `personas.parquet` |
| Treatment patterns + Sankey pathway | `treatment/` | `utilization_trend.parquet` |
| Geographic opportunity scoring + choropleth | `geographic/` | `opportunity.parquet` |
| Forecasting (Linear/ETS/ARIMA/Prophet + backtest) | `forecasting/` | `forecast.parquet`, leaderboard |
| Commercial analytics + prioritization | `analytics/` | `prioritization.parquet` |
| Executive report (11 sections) | `reporting/` | `executive_report.{md,html}` |
| Interactive dashboard | `dashboard/` | Streamlit app |

## Real CMS data

Set `data_mode: real` in `config/settings.yaml` and fill in the CMS dataset
release UUIDs in `config/data_sources.yaml`. Loaders use the public
[CMS Provider Data API](https://data.cms.gov). The synthetic backend remains the
zero-setup default for development, testing, and demos.

## Architecture

See [`docs/architecture.md`](docs/architecture.md) and the Ruflo swarm manifest
[`.ruflo/swarm.yaml`](.ruflo/swarm.yaml). Methodology and assumptions are in
[`docs/methodology.md`](docs/methodology.md); the data dictionary is in
[`docs/data_dictionary.md`](docs/data_dictionary.md).

## Configuration

All tunables are YAML under `config/`:
- `settings.yaml` — paths, seed, data mode, per-module parameters.
- `data_sources.yaml` — CMS source registry + commercial-adapter interface.
- `therapeutic_areas/*.yaml` — epi funnel parameters (low/base/high + source) per indication.

## Tech

Python 3.11+ · pandas/numpy/scipy · scikit-learn/statsmodels/Prophet ·
Plotly/Matplotlib/Seaborn/GeoPandas · Streamlit · pytest · Pydantic · structlog.

## License

MIT.
