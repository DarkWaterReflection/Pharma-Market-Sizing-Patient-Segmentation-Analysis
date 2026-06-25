"""Streamlit dashboard for the Pharma Market Intelligence platform.

Run with:
    streamlit run dashboard/app.py

Reads the same processed parquet artifacts the pipeline writes (no analytic logic
is duplicated here). If artifacts are missing, it runs the pipeline once.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pharma_mi.common.config import load_config, load_therapeutic_area  # noqa: E402
from pharma_mi.common.io import read_table  # noqa: E402
from pharma_mi.geographic import score_opportunity  # noqa: E402
from pharma_mi.visualization import ChartFactory  # noqa: E402

st.set_page_config(page_title="Pharma Market Intelligence", layout="wide", page_icon="💊")


@st.cache_data(show_spinner="Loading analytics…")
def load_artifacts() -> dict[str, pd.DataFrame]:
    cfg = load_config()
    proc = cfg.abs_path("data_processed")
    needed = ["features", "market_national", "opportunity", "forecast", "personas",
              "utilization_trend", "prioritization"]
    if not all((proc / f"{n}.parquet").exists() or (proc / f"{n}.csv").exists() for n in needed):
        from pharma_mi.pipeline import run_pipeline

        run_pipeline(build_charts=False)
    return {n: read_table(proc / f"{n}.parquet") for n in needed}


cfg = load_config()
ta = load_therapeutic_area(cfg.active_therapeutic_area)
data = load_artifacts()

# --- Sidebar controls --------------------------------------------------------
st.sidebar.title("💊 Market Intelligence")
st.sidebar.caption(f"Therapeutic area: **{ta.name}**  ·  data mode: `{cfg.data_mode}`")
page = st.sidebar.radio(
    "View",
    ["Overview", "Market Sizing", "Segmentation", "Treatment Patterns", "Geographic", "Forecasting"],
)
features = data["features"]
years = sorted(features["year"].unique())
year_sel = st.sidebar.select_slider("Snapshot year", options=years, value=years[-1])
regions = ["All"] + sorted(features["region"].dropna().unique().tolist())
region_sel = st.sidebar.selectbox("Region filter", regions)


def _filtered_features() -> pd.DataFrame:
    df = features[features.year == year_sel]
    if region_sel != "All":
        df = df[df.region == region_sel]
    return df


# --- Pages -------------------------------------------------------------------
if page == "Overview":
    st.title("Commercial Opportunity Overview")
    nat = data["market_national"].set_index("metric")["base"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("TAM (patients)", f"{nat['TAM']:,.0f}")
    c2.metric("SAM (patients)", f"{nat['SAM']:,.0f}")
    c3.metric("SOM (patients)", f"{nat['SOM']:,.0f}")
    c4.metric("SOM revenue (illus.)", f"${nat['SOM'] * cfg.commercial.annual_treatment_cost_usd / 1e9:,.2f}B")
    st.divider()
    factory = ChartFactory(cfg.abs_path("figures"))

    class _M:  # lightweight adapter so the chart factory can read national df
        national = data["market_national"]

    st.plotly_chart(factory.funnel(data["market_national"]), use_container_width=True)
    st.subheader("Top opportunity states")
    st.dataframe(data["prioritization"].head(10), use_container_width=True)

elif page == "Market Sizing":
    st.title("Market Sizing")
    st.dataframe(data["market_national"], use_container_width=True)
    st.caption(f"{int(cfg.market_sizing.interval*100)}% Monte Carlo credible intervals.")
    snap = _filtered_features()
    st.subheader(f"State TAM components — {year_sel}")
    snap = snap.assign(tam=snap["pop_at_risk"] * snap["diagnosed_prevalence"])
    st.bar_chart(snap.set_index("state")["tam"])

elif page == "Segmentation":
    st.title("Patient Segmentation")
    st.info("Segments are derived from a **synthetic, marginal-calibrated** cohort "
            "(public CMS data is not patient-level).")
    st.dataframe(data["personas"], use_container_width=True)

elif page == "Treatment Patterns":
    st.title("Treatment Patterns")
    st.subheader("Drug-class utilization trend")
    trend = data["utilization_trend"]
    pivot = trend.pivot(index="year", columns="drug_class", values="beneficiary_count")
    st.line_chart(pivot)
    st.dataframe(trend, use_container_width=True)

elif page == "Geographic":
    st.title("Geographic Opportunity")
    st.caption("Adjust the opportunity weights to re-rank live.")
    w = {}
    cols = st.columns(5)
    defaults = cfg.geographic.opportunity_weights
    for col, (k, v) in zip(cols, defaults.items(), strict=False):
        w[k] = col.slider(k, 0.0, 1.0, float(v), 0.05)
    opp = score_opportunity(features, cfg, weights=w)
    factory = ChartFactory(cfg.abs_path("figures"))
    st.plotly_chart(factory.choropleth(opp), use_container_width=True)
    st.dataframe(opp, use_container_width=True)

elif page == "Forecasting":
    st.title("Forecasting")
    fc = data["forecast"]
    horizon = st.slider("Forecast horizon (years shown)", 1, int(fc["year"].nunique()),
                        int(fc["year"].nunique()))
    shown = fc[fc.year <= fc.year.min() + horizon - 1]
    pivot = shown.pivot_table(index="year", columns="scenario", values="value")
    st.line_chart(pivot)
    st.dataframe(shown, use_container_width=True)

st.sidebar.divider()
st.sidebar.download_button(
    "⬇ Download executive report (MD)",
    data=(cfg.abs_path("reports") / "executive_report.md").read_text(encoding="utf-8")
    if (cfg.abs_path("reports") / "executive_report.md").exists() else "Run the pipeline first.",
    file_name="executive_report.md",
)
