"""Tests for segmentation and geographic opportunity scoring."""

from __future__ import annotations

from pharma_mi.geographic import score_opportunity
from pharma_mi.segmentation import segment_patients


def test_segmentation_labels_and_personas(features, cfg, ta):
    result = segment_patients(features, cfg, ta)
    assert result.chosen_k in cfg.segmentation.k_candidates
    # Every patient assigned a segment; personas cover all segments.
    assert result.patients["segment"].nunique() == result.chosen_k
    assert len(result.personas) == result.chosen_k
    assert (result.personas["share"].sum() - 1.0) < 1e-6


def test_segmentation_is_reproducible(features, cfg, ta):
    a = segment_patients(features, cfg, ta)
    b = segment_patients(features, cfg, ta)
    assert a.chosen_k == b.chosen_k
    assert abs(a.silhouette - b.silhouette) < 1e-9


def test_opportunity_scores_ranked_and_bounded(features, cfg):
    opp = score_opportunity(features, cfg)
    assert (opp["opportunity_score"].between(0, 1)).all()
    # Ranks are 1..N, strictly ordered by descending score.
    assert list(opp["rank"]) == list(range(1, len(opp) + 1))
    assert opp["opportunity_score"].is_monotonic_decreasing


def test_opportunity_weight_override_changes_ranking(features, cfg):
    base = score_opportunity(features, cfg)
    skewed = score_opportunity(
        features, cfg, weights={"prevalence": 1.0, "white_space": 0.0, "growth": 0.0,
                                "access_feasibility": 0.0, "coverage_favorability": 0.0}
    )
    # Pure-prevalence weighting should generally reorder vs the balanced default.
    assert list(base["state"]) != list(skewed["state"]) or len(base) <= 1
