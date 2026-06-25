"""Chart factory.

Produces the standard visualization set as Plotly figures and persists them as
standalone HTML (embeddable in the report and dashboard). Each method returns the
figure object so the dashboard can render it directly without re-reading disk.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from pharma_mi.common.io import ensure_dir
from pharma_mi.common.logging import get_logger

log = get_logger(__name__)

_TEMPLATE = "plotly_white"


class ChartFactory:
    """Builds and saves the platform's standard visualizations."""

    def __init__(self, figures_dir: Path) -> None:
        self.dir = ensure_dir(figures_dir)
        self.saved: dict[str, Path] = {}

    def _save(self, fig: go.Figure, name: str) -> go.Figure:
        path = self.dir / f"{name}.html"
        fig.write_html(path, include_plotlyjs="cdn", full_html=True)
        self.saved[name] = path
        log.info("chart.saved", name=name, path=str(path))
        return fig

    def funnel(self, national: pd.DataFrame) -> go.Figure:
        order = {"TAM": 0, "SAM": 1, "SOM": 2}
        d = national.sort_values("metric", key=lambda s: s.map(order))
        fig = go.Figure(
            go.Funnel(y=d["metric"], x=d["base"], textinfo="value+percent initial")
        )
        fig.update_layout(title="Market Sizing Funnel (patients)", template=_TEMPLATE)
        return self._save(fig, "market_funnel")

    def choropleth(self, opportunity: pd.DataFrame) -> go.Figure:
        fig = px.choropleth(
            opportunity,
            locations="state",
            locationmode="USA-states",
            color="opportunity_score",
            scope="usa",
            color_continuous_scale="Viridis",
            title="Geographic Opportunity Score by State",
        )
        fig.update_layout(template=_TEMPLATE)
        return self._save(fig, "opportunity_choropleth")

    def opportunity_ranking(self, opportunity: pd.DataFrame, top: int = 15) -> go.Figure:
        d = opportunity.head(top).sort_values("opportunity_score")
        fig = px.bar(
            d, x="opportunity_score", y="state", orientation="h",
            title=f"Top {top} Opportunity States", color="opportunity_score",
            color_continuous_scale="Viridis",
        )
        fig.update_layout(template=_TEMPLATE)
        return self._save(fig, "opportunity_ranking")

    def adoption_curve(self, history: pd.DataFrame, forecast: pd.DataFrame) -> go.Figure:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=history["year"], y=history["value"], name="History", mode="lines+markers"))
        for scen in forecast["scenario"].unique():
            d = forecast[forecast.scenario == scen]
            fig.add_trace(go.Scatter(x=d["year"], y=d["value"], name=f"Forecast: {scen}", mode="lines+markers"))
        base = forecast[forecast.scenario == "base"]
        fig.add_trace(go.Scatter(
            x=list(base["year"]) + list(base["year"][::-1]),
            y=list(base["upper"]) + list(base["lower"][::-1]),
            fill="toself", fillcolor="rgba(99,110,250,0.15)", line={"color": "rgba(0,0,0,0)"},
            name="80% interval", showlegend=True,
        ))
        fig.update_layout(title="Treatment Adoption: Patient Growth Forecast", template=_TEMPLATE)
        return self._save(fig, "adoption_curve")

    def segment_scatter(self, patients: pd.DataFrame) -> go.Figure:
        fig = px.scatter(
            patients, x="age", y="utilization_intensity", color=patients["segment"].astype(str),
            title="Patient Segments (synthetic cohort)", labels={"color": "segment"}, opacity=0.6,
        )
        fig.update_layout(template=_TEMPLATE)
        return self._save(fig, "segment_scatter")

    def segment_sizes(self, personas: pd.DataFrame) -> go.Figure:
        fig = px.bar(
            personas.sort_values("share"), x="share", y="persona", orientation="h",
            title="Segment Sizes & Personas", color="utilization_intensity",
            color_continuous_scale="Plasma",
        )
        fig.update_layout(template=_TEMPLATE)
        return self._save(fig, "segment_sizes")

    def utilization_trend(self, trend: pd.DataFrame) -> go.Figure:
        fig = px.line(
            trend, x="year", y="beneficiary_count", color="drug_class", markers=True,
            title="Drug-Class Utilization Trend",
        )
        fig.update_layout(template=_TEMPLATE)
        return self._save(fig, "utilization_trend")

    def treatment_sankey(self, pathway: pd.DataFrame) -> go.Figure:
        labels = pd.unique(pathway[["source", "target"]].values.ravel()).tolist()
        idx = {lab: i for i, lab in enumerate(labels)}
        fig = go.Figure(go.Sankey(
            node={"label": labels, "pad": 18, "thickness": 16},
            link={
                "source": pathway["source"].map(idx),
                "target": pathway["target"].map(idx),
                "value": pathway["value"],
            },
        ))
        fig.update_layout(title="Treatment Pathway Flow", template=_TEMPLATE)
        return self._save(fig, "treatment_sankey")

    def build_all(self, ctx: dict) -> dict[str, Path]:
        """Render the full standard set from a pipeline context dict."""
        self.funnel(ctx["market"].national)
        self.choropleth(ctx["opportunity"])
        self.opportunity_ranking(ctx["opportunity"])
        self.adoption_curve(ctx["forecast"].history, ctx["forecast"].forecast)
        self.segment_scatter(ctx["segmentation"].patients)
        self.segment_sizes(ctx["segmentation"].personas)
        self.utilization_trend(ctx["treatment"].utilization_trend)
        self.treatment_sankey(ctx["treatment"].pathway)
        return self.saved
