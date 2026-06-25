# Architecture

## Module map

```
src/pharma_mi/
├── common/          config (pydantic), structured logging, schemas, io
├── ingestion/       synthetic generator + real CMS loaders behind a registry
├── preprocessing/   cleaning (suppression-aware), feature engineering, geo
├── market_sizing/   epi funnel + Monte Carlo TAM/SAM/SOM
├── segmentation/    synthetic cohort + clustering + personas
├── treatment/       utilization, adherence proxy, provider HHI, pathway
├── forecasting/     model zoo + rolling-origin backtest + scenarios
├── geographic/      composite opportunity scoring + hotspots
├── analytics/       revenue, penetration, prioritization
├── visualization/   Plotly chart factory (funnel/choropleth/Sankey/curves)
├── reporting/       11-section executive report assembler
├── pipeline.py      end-to-end orchestrator (mirrors the Ruflo DAG)
└── cli.py           `pharma-mi` entry point
```

## Design principles

- **Config is code.** No magic numbers in source; all tunables are validated
  YAML → Pydantic models in `common/config.py`.
- **Contracts between stages.** `common/schemas.py` defines required-column
  contracts validated at every boundary; the QA agent asserts them.
- **Parquet interchange.** Stages communicate via `data/processed/*.parquet`, so
  any agent can run in isolation and the dashboard reuses pipeline outputs
  without duplicating logic.
- **Graceful optionality.** Prophet, GeoPandas, and Streamlit are optional
  extras; the core pipeline degrades gracefully when they are absent.
- **Reproducibility.** A single seed flows from config into every stochastic
  step (synthetic generation, Monte Carlo, clustering, backtests).

## Data flow

```
raw CMS ─▶ clean ─▶ features ─┬─ market_sizing ─┐
                              ├─ segmentation   ┤
                              ├─ treatment      ┼─ commercial ─ viz ─ report ─ dashboard
                              ├─ geographic     ┤
                              └─ forecasting   ─┘
                                   ▲ QA gate before report
```

## Agent swarm

The pipeline DAG corresponds 1:1 to the Ruflo agents in
[`.ruflo/swarm.yaml`](../.ruflo/swarm.yaml). Sequential gates (ingest → clean →
features) precede a 5-way parallel fan-out; convergence runs commercial →
visualization → report, with the QA agent gating report assembly.

## Extending to real / commercial data

Implement a loader with the same `fetch → validate → standardize` contract used
by `ingestion/cms_loaders.py` and register it in `config/data_sources.yaml`. The
`commercial_adapters` block is the seam for IQVIA/Symphony-shaped sources.
