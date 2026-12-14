from fip.engine import analyze_match

def test_returns_four_ranked_scores():
    result=analyze_match("Home FC","Away FC")
    assert len(result["correct_scores"]) == 4
    probs=[x["probability"] for x in result["correct_scores"]]
    assert probs == sorted(probs,reverse=True)

def test_has_market_sections():
    result=analyze_match("Alpha","Beta")
    assert "result" in result and "goals" in result and "corners" in result
