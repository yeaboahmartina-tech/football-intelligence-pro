"""Probability engine for Football Intelligence Pro.

Inputs must be observed, venue-specific scoring/conceding averages. No silent
fallbacks are used: missing or invalid data is rejected by the caller.
"""
import math

MAX_GOALS = 12


def _rate(value, label):
    if value is None:
        raise ValueError(f"Missing observed statistic: {label}")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid statistic: {label}")
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"Invalid statistic: {label}")
    return result


def _poisson(k, lam):
    return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1)) if lam > 0 else (1.0 if k == 0 else 0.0)


def analyze_match(home, away, home_scored=None, away_scored=None,
                  home_conceded=None, away_conceded=None):
    hs = _rate(home_scored, "home goals scored average")
    aws = _rate(away_scored, "away goals scored average")
    hc = _rate(home_conceded, "home goals conceded average")
    ac = _rate(away_conceded, "away goals conceded average")

    # Venue-specific attack vs opponent venue-specific defensive concession.
    lam_home = max(0.05, min(5.0, ((hs + ac) / 2.0) * 1.08))
    lam_away = max(0.05, min(5.0, ((aws + hc) / 2.0) * 0.94))
    hp = [_poisson(i, lam_home) for i in range(MAX_GOALS + 1)]
    ap = [_poisson(i, lam_away) for i in range(MAX_GOALS + 1)]
    # Include the residual tail as a final bucket for market probability sums.
    htail = max(0.0, 1.0 - sum(hp))
    atail = max(0.0, 1.0 - sum(ap))

    grid = []
    for h in range(MAX_GOALS + 1):
        for a in range(MAX_GOALS + 1):
            p = hp[h] * ap[a]
            grid.append({"score": f"{h}-{a}", "home": h, "away": a, "probability": p})
    grid.sort(key=lambda x: x["probability"], reverse=True)
    top = grid[:4]

    # The 12+ tail is included in outcome and goal-market totals without
    # pretending it is an exact scoreline.
    p_home = sum(x["probability"] for x in grid if x["home"] > x["away"])
    p_draw = sum(x["probability"] for x in grid if x["home"] == x["away"])
    p_away = sum(x["probability"] for x in grid if x["home"] < x["away"])
    # Approximate tail outcomes conservatively by adding the tail to the
    # corresponding side only when the other side's score is in the grid.
    for a in range(MAX_GOALS + 1):
        p_home += htail * ap[a] * (1.0 if MAX_GOALS > a else 0.5)
        p_draw += htail * ap[a] * (1.0 if MAX_GOALS == a else 0.0)
    for h in range(MAX_GOALS + 1):
        p_away += atail * hp[h] * (1.0 if MAX_GOALS > h else 0.5)
        p_draw += atail * hp[h] * (1.0 if MAX_GOALS == h else 0.0)
    p_home += htail * atail * 0.5
    p_away += htail * atail * 0.5

    def total_over(line):
        p = sum(x["probability"] for x in grid if x["home"] + x["away"] > line)
        p += htail * sum(ap) + atail * sum(hp) - htail * atail
        return min(1.0, max(0.0, p))

    # Goal market values are generated from the score distribution.
    goals = {}
    for line in (0.5, 1.5, 2.5, 3.5):
        goals[f"over_{line:.1f}"] = round(total_over(line) * 100, 2)
    goals["under_2.5"] = round((1.0 - total_over(2.5)) * 100, 2)
    btts = sum(x["probability"] for x in grid if x["home"] > 0 and x["away"] > 0)
    btts += htail * sum(ap[1:]) + atail * sum(hp[1:]) - htail * atail
    goals["btts_yes"] = round(min(1.0, btts) * 100, 2)
    goals["btts_no"] = round((1.0 - min(1.0, btts)) * 100, 2)

    return {
        "home": home, "away": away,
        "expected_goals": {"home": round(lam_home, 2), "away": round(lam_away, 2),
                           "total": round(lam_home + lam_away, 2)},
        "correct_scores": [{"score": x["score"], "probability": round(x["probability"] * 100, 3)}
                           for x in top],
        "result": {"home": round(p_home * 100, 2), "draw": round(p_draw * 100, 2),
                   "away": round(p_away * 100, 2)},
        "goals": goals,
        "data_quality": {"inputs": "venue-specific team season averages",
                         "missing_inputs": False, "score_grid_max": MAX_GOALS},
        "model_note": "Independent Poisson baseline using observed venue-specific scoring and conceding averages. Not calibrated; probabilities are estimates, not guarantees. Corner and HT/FT markets are withheld until reliable event data is available."
    }
