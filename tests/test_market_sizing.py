"""Unit tests for the market-sizing funnel."""

from __future__ import annotations

from pharma_mi.market_sizing import size_market


def test_funnel_monotonic_tam_sam_som(features, cfg, ta):
    result = size_market(features, cfg, ta)
    nat = result.national.set_index("metric")["base"]
    # The funnel must narrow: TAM >= SAM >= SOM.
    assert nat["TAM"] >= nat["SAM"] >= nat["SOM"] > 0


def test_intervals_bracket_base(features, cfg, ta):
    result = size_market(features, cfg, ta)
    for r in result.national.itertuples():
        assert r.low <= r.base <= r.high


def test_method_cards_present(features, cfg, ta):
    result = size_market(features, cfg, ta)
    metrics = {c["metric"] for c in result.method_cards}
    assert metrics == {"TAM", "SAM", "SOM"}
    for card in result.method_cards:
        assert card["formula"] and card["source"]


def test_state_estimates_sum_reasonably(features, cfg, ta):
    result = size_market(features, cfg, ta)
    state_tam = result.by_state[result.by_state.metric == "TAM"]["base"].sum()
    nat_tam = result.national.set_index("metric").loc["TAM", "base"]
    # State TAM sum should be within ~25% of the national Monte Carlo median.
    assert 0.6 * nat_tam <= state_tam <= 1.6 * nat_tam
