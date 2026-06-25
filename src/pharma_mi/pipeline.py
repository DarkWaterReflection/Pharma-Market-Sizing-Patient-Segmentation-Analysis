"""End-to-end pipeline orchestrator.

Wires the stages into a single reproducible run, persisting analysis-ready tables
to ``data/processed`` and outputs to ``reports``. Mirrors the Ruflo agent DAG:
ingest -> clean -> features -> (market | segment | treatment | geo | forecast)
-> commercial -> visualize -> report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from pharma_mi.analytics import commercial_assessment
from pharma_mi.common.config import (
    AppConfig,
    TherapeuticAreaConfig,
    load_config,
    load_therapeutic_area,
)
from pharma_mi.common.io import write_table
from pharma_mi.common.logging import configure_logging, get_logger
from pharma_mi.forecasting import forecast_metric
from pharma_mi.geographic import score_opportunity
from pharma_mi.ingestion import ingest_all
from pharma_mi.market_sizing import size_market
from pharma_mi.preprocessing import build_feature_table, clean_prescriber
from pharma_mi.reporting import assemble_report
from pharma_mi.segmentation import segment_patients
from pharma_mi.treatment import analyze_treatment
from pharma_mi.visualization import ChartFactory

log = get_logger(__name__)


@dataclass
class PipelineContext:
    """Carries artifacts between stages and to the report/dashboard."""

    cfg: AppConfig
    ta: TherapeuticAreaConfig
    artifacts: dict[str, Any] = field(default_factory=dict)

    def __setitem__(self, k: str, v: Any) -> None:
        self.artifacts[k] = v

    def __getitem__(self, k: str) -> Any:
        return self.artifacts[k]


def run_pipeline(settings_path: str | None = None, build_charts: bool = True) -> PipelineContext:
    """Execute the full pipeline and return the populated context."""
    cfg = load_config(settings_path)
    configure_logging(cfg.logging.level, cfg.logging.json_logs)
    ta = load_therapeutic_area(cfg.active_therapeutic_area)
    ctx = PipelineContext(cfg=cfg, ta=ta)
    proc = cfg.abs_path("data_processed")

    log.info("pipeline.start", ta=ta.short_name, mode=cfg.data_mode)

    # 1-2. Ingest + clean.
    registry = ingest_all(cfg, ta)
    prescriber = clean_prescriber(registry.get("prescriber"), cfg)
    write_table(prescriber, proc / "prescriber_clean.parquet")

    # 3. Features.
    features = build_feature_table(
        prescriber, registry.get("prevalence"), registry.get("acs_population"), cfg, ta
    )
    write_table(features, proc / "features.parquet")
    ctx["features"] = features

    # 4. Market sizing.
    market = size_market(features, cfg, ta)
    write_table(market.national, proc / "market_national.parquet")
    write_table(market.by_state, proc / "market_by_state.parquet")
    ctx["market"] = market

    # 5. Segmentation.
    segmentation = segment_patients(features, cfg, ta)
    write_table(segmentation.personas, proc / "personas.parquet")
    ctx["segmentation"] = segmentation

    # 6. Treatment patterns.
    treatment = analyze_treatment(prescriber, ta)
    write_table(treatment.utilization_trend, proc / "utilization_trend.parquet")
    ctx["treatment"] = treatment

    # 7. Geographic opportunity.
    opportunity = score_opportunity(features, cfg)
    write_table(opportunity, proc / "opportunity.parquet")
    ctx["opportunity"] = opportunity

    # 8. Forecasting (national class-patient series).
    nat_series = (
        features.groupby("year", as_index=False)["class_patients"]
        .sum()
        .rename(columns={"class_patients": "value"})
    )
    forecast = forecast_metric(nat_series, cfg)
    write_table(forecast.forecast, proc / "forecast.parquet")
    write_table(forecast.leaderboard, proc / "forecast_leaderboard.parquet")
    ctx["forecast"] = forecast

    # 9. Commercial analytics.
    commercial = commercial_assessment(market.national, opportunity, forecast.forecast, cfg)
    write_table(commercial["prioritization"], proc / "prioritization.parquet")
    ctx["commercial"] = commercial

    # 10. Visualization.
    if build_charts:
        factory = ChartFactory(cfg.abs_path("figures"))
        ctx["figures"] = factory.build_all(ctx.artifacts)

    # 11. Report.
    ctx["report"] = assemble_report(ctx.artifacts, cfg, ta)

    log.info("pipeline.done")
    return ctx
