"""Probability engine for Football Intelligence Pro."""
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


def analyze_match(home, away, home_scored=None, away_scored=None, home_conceded=None, away_conceded=None):
    hs = _rate(home_scored, "home goals scored average")
    aws = _rate(away_scored, "away goals scored average")
    hc = _rate(home_conceded, "home goals conceded average")
    ac = _rate(away_conceded, "away goals conceded average")
    lh = max(0.05, min(5.0, ((hs + ac) / 2.0) * 1.08))
    la = max(0.05, min(5.0, ((aws + hc) / 2.0) * 0.94))
    hp = [_poisson(i, lh) for i in range(MAX_GOALS + 1)]
    ap = [_poisson(i, la) for i in range(MAX_GOALS + 1)]
    htail, atail = max(0.0, 1.0 - sum(hp)), max(0.0, 1.0 - sum(ap))
    grid = [{"score": f"{h}-{a}", "home": h, "away": a, "probability": hp[h] * ap[a]}
            for h in range(MAX_GOALS + 1) for a in range(MAX_GOALS + 1)]
    grid.sort(key=lambda x: x["probability"], reverse=True)
    p_home = sum(x["probability"] for x in grid if x["home"] > x["away"])
    p_draw = sum(x["probability"] for x in grid if x["home"] == x["away"])
    p_away = sum(x["probability"] for x in grid if x["home"] < x["away"])
    for a in range(MAX_GOALS + 1):
        p_home += htail * ap[a] * (1.0 if MAX_GOALS > a else 0.5)
        p_draw += htail * ap[a] * (1.0 if MAX_GOALS == a else 0.0)
    for h in range(MAX_GOALS + 1):
        p_away += atail * hp[h] * (1.0 if MAX_GOALS > h else 0.5)
        p_draw += atail * hp[h] * (1.0 if MAX_GOALS == h else 0.0)
    p_home += htail * atail * 0.5
    p_away += htail * atail * 0.5

    def over(line):
        p = sum(x["probability"] for x in grid if x["home"] + x["away"] > line)
        p += htail * sum(ap) + atail * sum(hp) - htail * atail
        return min(1.0, max(0.0, p))

    goals = {f"over_{line:.1f}": round(over(line) * 100, 2) for line in (0.5, 1.5, 2.5, 3.5)}
    goals["under_2.5"] = round((1.0 - over(2.5)) * 100, 2)
    btts = sum(x["probability"] for x in grid if x["home"] > 0 and x["away"] > 0)
    btts += htail * sum(ap[1:]) + atail * sum(hp[1:]) - htail * atail
    goals["btts_yes"] = round(min(1.0, btts) * 100, 2)
    goals["btts_no"] = round((1.0 - min(1.0, btts)) * 100, 2)
    return {
        "home": home, "away": away,
        "expected_goals": {"home": round(lh, 2), "away": round(la, 2), "total": round(lh + la, 2)},
        "correct_scores": [{"score": x["score"], "probability": round(x["probability"] * 100, 3)} for x in grid[:4]],
        "result": {"home": round(p_home * 100, 2), "draw": round(p_draw * 100, 2), "away": round(p_away * 100, 2)},
        "goals": goals,
        "corners": {"available": False, "reason": "No reliable team-specific corner rates are connected."},
        "first_half": {"available": False, "reason": "Half-time goal timing data is not connected."},
        "htft_top": [],
        "highest_scoring_half": "Unavailable",
        "data_quality": {"inputs": "venue-specific team season averages", "missing_inputs": False, "score_grid_max": MAX_GOALS},
        "model_note": "Independent Poisson baseline using observed venue-specific scoring and conceding averages. Not calibrated. Corner and half-time markets are withheld because reliable team-specific data is unavailable."
    }
