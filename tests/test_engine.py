import pytest
from fip.engine import analyze_match


def test_returns_four_ranked_scores_from_observed_stats():
    result = analyze_match("Home FC", "Away FC", 1.6, 1.1, 0.8, 1.4)
    assert len(result["correct_scores"]) == 4
    probs = [x["probability"] for x in result["correct_scores"]]
    assert probs == sorted(probs, reverse=True)
    assert all(0 <= p <= 100 for p in probs)


def test_missing_team_data_is_rejected_not_fabricated():
    with pytest.raises(ValueError, match="Missing observed statistic"):
        analyze_match("Home FC", "Away FC")


def test_goal_market_probabilities_are_bounded():
    result = analyze_match("A", "B", 1.5, 1.2, 1.0, 1.1)
    assert 0 <= result["goals"]["over_2.5"] <= 100
    assert abs(result["goals"]["over_2.5"] + result["goals"]["under_2.5"] - 100) < 0.1
    assert abs(result["goals"]["btts_yes"] + result["goals"]["btts_no"] - 100) < 0.1


def test_unsupported_corner_and_half_time_markets_are_withheld():
    result = analyze_match("A", "B", 1.5, 1.2, 1.0, 1.1)
    assert result["corners"]["available"] is False
    assert result["first_half"]["available"] is False
    assert result["htft_top"] == []
