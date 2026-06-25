"""Integration test: the full pipeline runs and produces all expected artifacts."""

from __future__ import annotations

from pharma_mi.pipeline import run_pipeline


def test_end_to_end_pipeline_produces_artifacts():
    ctx = run_pipeline(build_charts=False)

    # Market sizing present and well-formed.
    nat = ctx["market"].national.set_index("metric")["base"]
    assert nat["TAM"] >= nat["SAM"] >= nat["SOM"] > 0

    # Each major stage produced output.
    assert ctx["segmentation"].chosen_k >= 2
    assert not ctx["forecast"].forecast.empty
    assert not ctx["opportunity"].empty
    assert "prioritization" in ctx["commercial"]

    # Report files written to disk.
    assert ctx["report"]["markdown"].exists()
    assert ctx["report"]["html"].exists()


def test_report_contains_required_sections():
    ctx = run_pipeline(build_charts=False)
    text = ctx["report"]["markdown"].read_text(encoding="utf-8")
    for heading in [
        "Executive Summary", "Market Overview", "Market Sizing Results",
        "Patient Segmentation Findings", "Treatment Pattern Analysis",
        "Geographic Opportunity Assessment", "Forecast Results",
        "Commercial Opportunity Assessment", "Strategic Recommendations",
        "Limitations", "Future Opportunities",
    ]:
        assert heading in text, f"missing report section: {heading}"
