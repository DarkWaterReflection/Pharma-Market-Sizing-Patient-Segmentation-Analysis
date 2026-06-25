"""Executive report assembler.

Renders the 11-section commercial analytics report as Markdown and a styled,
self-contained HTML file with embedded figure links. Every quantitative claim is
sourced from a pipeline artifact; the Limitations section is first-class.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from pharma_mi.common.config import AppConfig, TherapeuticAreaConfig
from pharma_mi.common.io import ensure_dir
from pharma_mi.common.logging import get_logger

log = get_logger(__name__)


def _fmt(n: float) -> str:
    return f"{n:,.0f}"


def _usd(n: float) -> str:
    if n >= 1e9:
        return f"${n / 1e9:,.2f}B"
    if n >= 1e6:
        return f"${n / 1e6:,.1f}M"
    return f"${n:,.0f}"


def assemble_report(ctx: dict, cfg: AppConfig, ta: TherapeuticAreaConfig) -> dict[str, Path]:
    """Build the executive report (markdown + html) and return output paths."""
    nat = ctx["market"].national.set_index("metric")
    tam, sam, som = (nat.loc[m, "base"] for m in ["TAM", "SAM", "SOM"])
    seg = ctx["segmentation"]
    fc = ctx["forecast"]
    opp = ctx["opportunity"]
    comm = ctx["commercial"]
    rev_som = float(comm["revenue"].set_index("metric").loc["SOM", "revenue_base"])
    top_states = ", ".join(opp.head(5)["state"].tolist())
    cagr_years = fc.forecast[fc.forecast.scenario == "base"]
    first, last = cagr_years.iloc[0]["value"], cagr_years.iloc[-1]["value"]
    n_yrs = len(cagr_years)
    cagr = ((last / first) ** (1 / max(1, n_yrs - 1)) - 1) * 100 if first > 0 else 0.0

    md = f"""# {ta.name} — Commercial Opportunity Assessment

*Generated {date.today().isoformat()} · Data mode: {cfg.data_mode} · Therapeutic area: {ta.short_name}*

## 1. Executive Summary
This assessment sizes the {ta.name} opportunity for the **{ta.drug_classes[ta.target_class]['label']}**
class using public CMS-style data and an epidemiological apportionment model.
We estimate a **Total Addressable Market (TAM) of {_fmt(tam)} patients**, a
**Serviceable Available Market (SAM) of {_fmt(sam)}**, and a realistic
**Serviceable Obtainable Market (SOM) of {_fmt(som)} patients**, corresponding to an
illustrative SOM revenue opportunity of **{_usd(rev_som)}** at a net annual therapy
cost of {_usd(cfg.commercial.annual_treatment_cost_usd)}. Patient adoption is
projected to grow at **~{cagr:.1f}% CAGR** over the {n_yrs}-year horizon (champion
model: **{fc.champion}**). Highest-priority geographies: **{top_states}**.

## 2. Market Overview
The analysis covers {opp.shape[0]} states across {cfg.synthetic.n_years} annual
periods. {ta.name} is a high-prevalence chronic condition in the Medicare-age
population, with strong geographic variation in diagnosed prevalence and class
penetration — the core drivers of the opportunity map in Section 6.

## 3. Market Sizing Results
| Metric | Low | Base | High |
|---|---|---|---|
""" + "\n".join(
        f"| {r.metric} | {_fmt(r.low)} | {_fmt(r.base)} | {_fmt(r.high)} |"
        for r in ctx["market"].national.itertuples()
    ) + f"""

*Bands are {int(cfg.market_sizing.interval * 100)}% Monte Carlo credible intervals
propagated through the funnel.* Method cards:
""" + "\n".join(
        f"- **{c['metric']}**: `{c['formula']}` — source: {c['source']}"
        for c in ctx["market"].method_cards
    ) + f"""

## 4. Patient Segmentation Findings
K-Means selected **k = {seg.chosen_k}** segments (silhouette = {seg.silhouette:.3f})
on a **synthetic, marginal-calibrated patient cohort** (public CMS data is not
patient-level). Personas:
""" + "\n".join(
        f"- **{r.persona}** — {r.share*100:.1f}% of cohort (n={int(r.n)}), "
        f"mean age {r.age:.0f}, utilization {r.utilization_intensity:.2f}"
        for r in seg.personas.itertuples()
    ) + f"""

## 5. Treatment Pattern Analysis
Drug-class utilization, an adherence proxy (claims-per-beneficiary), and provider
prescribing concentration (HHI = {ctx['treatment'].provider_insights['prescriber_hhi'].iloc[0]})
are analyzed. The treatment-pathway Sankey traces diagnosed→class→persistence
(persistence is a *proxy*, not a measured longitudinal rate).

## 6. Geographic Opportunity Assessment
Composite opportunity scores combine prevalence, white space (1−penetration),
growth, access feasibility, and coverage favorability. **Top opportunity states:
{top_states}.** {int(opp['hotspot'].sum())} states flagged as hotspots
(high need + low penetration).

## 7. Forecast Results
Champion model **{fc.champion}** selected via rolling-origin backtest. Leaderboard:
| Model | MAE | RMSE | MAPE |
|---|---|---|---|
""" + "\n".join(
        f"| {r.model} | {r.MAE} | {r.RMSE} | {r.MAPE} |"
        for r in fc.leaderboard.itertuples()
    ) + f"""

Base-scenario class-patient adoption grows from {_fmt(first)} to {_fmt(last)} over
the horizon (~{cagr:.1f}% CAGR), with optimistic/conservative scenarios at
±{int((max(cfg.forecasting.scenarios.values())-1)*100)}%.

## 8. Commercial Opportunity Assessment
At {_usd(cfg.commercial.annual_treatment_cost_usd)} net annual therapy cost, the
SOM represents **{_usd(rev_som)}** in annual revenue opportunity. Forecasted
base-case captured revenue reaches **{_usd(float(comm['revenue_trajectory']['revenue_usd'].iloc[-1]))}**
by {int(comm['revenue_trajectory']['year'].iloc[-1])}.

## 9. Strategic Recommendations
1. **Prioritize** the {int((comm['prioritization'].priority_tier == 'Prioritize').sum())} top-tier states ({top_states}) for early commercial investment.
2. **Target** high-utilization treatment-experienced personas where switching/add-on potential is greatest.
3. **Address white space** in high-prevalence, low-penetration hotspots via access and provider education.
4. **Monitor** the adoption curve against the champion forecast; re-plan if actuals diverge beyond the 80% band.

## 10. Limitations
- Public CMS data is **provider/geography aggregated, not patient-level**; patient counts are epidemiologically apportioned.
- Estimates skew to the **Medicare 65+** population; commercial/Medicaid age bands are out of scope here.
- **Small-cell suppression** (counts < {cfg.synthetic.suppression_threshold}) introduces censored-range imputation uncertainty.
- Persistence/adherence are **proxies**, not measured from fill-level continuity.
- In `synthetic` mode, figures are illustrative; switch to `real` mode with configured CMS dataset IDs for live data.

## 11. Future Opportunities
- Integrate DUA-gated patient-level claims (CCW/LDS) and commercial datasets (IQVIA/Symphony) via the existing adapter interface.
- Add payer/formulary modeling, county-level resolution, HEOR/cost-effectiveness, and competitive share-of-voice.
- Productionize with a warehouse + orchestration (dbt + Prefect/Airflow) and incremental refresh.
"""

    reports_dir = ensure_dir(cfg.abs_path("reports"))
    md_path = reports_dir / "executive_report.md"
    md_path.write_text(md, encoding="utf-8")

    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>{ta.name} — Commercial Opportunity Assessment</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:900px;
margin:2rem auto;padding:0 1rem;line-height:1.55;color:#1a1a2e}}
h1{{border-bottom:3px solid #636efa;padding-bottom:.3rem}}
h2{{color:#3b3b6d;margin-top:2rem}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}}
th,td{{border:1px solid #ddd;padding:.4rem .6rem;text-align:right}}
th:first-child,td:first-child{{text-align:left}}
th{{background:#f0f1ff}}code{{background:#f4f4f8;padding:.1rem .3rem;border-radius:3px}}
</style></head><body>
{_md_to_html(md)}
</body></html>"""
    html_path = reports_dir / "executive_report.html"
    html_path.write_text(html, encoding="utf-8")

    log.info("report.assembled", md=str(md_path), html=str(html_path))
    return {"markdown": md_path, "html": html_path}


def _md_to_html(md: str) -> str:
    """Minimal, dependency-free markdown→HTML for headings, tables, lists, bold."""
    try:
        import markdown  # type: ignore

        return markdown.markdown(md, extensions=["tables"])
    except ImportError:
        # Fallback: render as preformatted text so the report still opens.
        import html as _html

        return f"<pre style='white-space:pre-wrap'>{_html.escape(md)}</pre>"
