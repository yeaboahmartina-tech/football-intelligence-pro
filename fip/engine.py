import math

def _num(value, default):
    try:
        x = float(value)
        return x if math.isfinite(x) and x >= 0 else default
    except (TypeError, ValueError):
        return default

def _poisson(k, lam):
    return math.exp(-lam) * (lam ** k) / math.factorial(k)

def analyze_match(home, away, home_scored=None, away_scored=None, home_conceded=None, away_conceded=None):
    hs, aws = _num(home_scored, 1.45), _num(away_scored, 1.20)
    hc, ac = _num(home_conceded, 1.05), _num(away_conceded, 1.25)
    lh = max(.15, min(4.5, (hs + ac) / 2 * 1.10))
    la = max(.15, min(4.5, (aws + hc) / 2 * .92))
    grid = []
    for h in range(7):
        for a in range(7):
            grid.append({"score":f"{h}-{a}","home":h,"away":a,"probability":_poisson(h,lh)*_poisson(a,la)})
    grid.sort(key=lambda x:x["probability"], reverse=True)
    top = grid[:4]
    p_home=sum(x["probability"] for x in grid if x["home"]>x["away"])
    p_draw=sum(x["probability"] for x in grid if x["home"]==x["away"])
    p_away=sum(x["probability"] for x in grid if x["home"]<x["away"])
    total=lh+la
    def over(line):
        return sum(x["probability"] for x in grid if x["home"]+x["away"]>line)
    corners_home=max(1.5, 5.0 + (lh-la)*.65)
    corners_away=max(1.5, 4.4 + (la-lh)*.65)
    corners_total=corners_home+corners_away
    first_home=lh*.44; first_away=la*.44
    htft=[]
    for ht, hp in [("1",.39),("X",.35),("2",.26)]:
        for ft, fp in [("1",p_home),("X",p_draw),("2",p_away)]:
            htft.append({"combination":ht+"/"+ft,"probability":hp*fp})
    htft.sort(key=lambda x:x["probability"],reverse=True)
    return {
      "home":home,"away":away,"expected_goals":{"home":round(lh,2),"away":round(la,2),"total":round(total,2)},
      "correct_scores":[{"score":x["score"],"probability":round(x["probability"]*100,2)} for x in top],
      "result":{"home":round(p_home*100,1),"draw":round(p_draw*100,1),"away":round(p_away*100,1)},
      "goals":{f"over_{line/10:.1f}":round(over(line/10)*100,1) for line in [15,25,35,45]},
      "corners":{"home":round(corners_home,1),"away":round(corners_away,1),"total":round(corners_total,1),
        "over_7_5":round(min(.98,max(.02,(corners_total-6)/5))*100,1),
        "over_8_5":round(min(.97,max(.03,(corners_total-7)/5))*100,1),
        "over_9_5":round(min(.96,max(.04,(corners_total-8)/5))*100,1),
        "over_10_5":round(min(.95,max(.05,(corners_total-9)/5))*100,1),
        "over_11_5":round(min(.94,max(.06,(corners_total-10)/5))*100,1)},
      "first_half":{"expected_goals":round(first_home+first_away,2),"home_corners_estimate":round(corners_home*.44,1),"away_corners_estimate":round(corners_away*.44,1)},
      "highest_scoring_half":"Second half" if total*.56>total*.44 else "First half",
      "htft_top":htft[:4],
      "model_note":"Model estimates only. Corner and HT/FT figures are heuristic approximations, not verified team-specific rates."
    }
