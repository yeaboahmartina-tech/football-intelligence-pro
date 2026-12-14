import os
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, jsonify, render_template, request
from dotenv import load_dotenv
from fip.db import init_db, save_analysis, daily_picks, history, performance, pending_dates, settle_fixture
from fip.engine import analyze_match
from fip.providers import FootballProvider

load_dotenv()
app = Flask(__name__, template_folder="fip/templates", static_folder="fip/static")
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")
provider = FootballProvider(os.getenv("API_FOOTBALL_KEY", ""))

@app.before_request
def setup():
    init_db()

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/sw.js")
def service_worker():
    response = app.send_static_file("sw.js")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "provider_configured": provider.configured, "timezone": "Africa/Accra"})

@app.get("/api/fixtures")
def fixtures():
    date = request.args.get("date") or datetime.now(ZoneInfo("Africa/Accra")).date().isoformat()
    if not provider.configured:
        return jsonify({"fixtures": [], "demo": True, "message": "API-Football key is not configured."})
    try:
        rows = provider.fixtures(date=date)
        return jsonify({"fixtures": rows, "demo": False, "date": date, "count": len(rows)})
    except Exception as exc:
        return jsonify({"error": str(exc), "fixtures": []}), 502

def _average(stats, group, venue):
    try:
        value = stats["goals"][group]["average"][venue]
        return float(value)
    except (KeyError, TypeError, ValueError):
        return None

@app.post("/api/generate-today")
def generate_today():
    if not provider.configured:
        return jsonify({"error": "Live data is not connected. Add API_FOOTBALL_KEY in Render Environment."}), 503

    today = request.get_json(silent=True) or {}
    date = today.get("date") or datetime.now(ZoneInfo("Africa/Accra")).date().isoformat()
    try:
        fixtures = provider.fixtures(date=date, timezone="Africa/Accra")
        upcoming = [
            f for f in fixtures
            if f.get("fixture", {}).get("status", {}).get("short") in ("NS", "TBD")
        ]
        if not upcoming:
            return jsonify({
                "date": date, "fixtures_found": len(fixtures), "analyzed": 0,
                "predictions": [], "message": "No upcoming fixtures were returned for this date."
            })

        stats_cache = {}
        ranked = []
        errors = []
        stats_diagnostics = []
        stats_requests = 0
        stats_empty = 0
        stats_missing_fields = 0
        historical_fallback_count = 0

        def get_free_plan_statistics(team_id, league_id, requested_season):
            """Use current-season stats when allowed; otherwise use clearly labelled historical data."""
            nonlocal stats_requests
            cache_key = (team_id, league_id, requested_season)
            if cache_key in stats_cache:
                return stats_cache[cache_key]
            try:
                stats_requests += 1
                stats = provider.team_statistics(team_id, league_id, requested_season)
                entry = (stats, requested_season)
            except Exception as exc:
                message = str(exc)
                if "Free plans do not have access to this season" not in message:
                    raise
                entry = (None, None)
                for fallback_season in (2024, 2023, 2022):
                    try:
                        stats_requests += 1
                        historical = provider.team_statistics(team_id, league_id, fallback_season)
                        if historical:
                            entry = (historical, fallback_season)
                            break
                    except Exception as fallback_exc:
                        if "Free plans do not have access to this season" not in str(fallback_exc):
                            raise
            stats_cache[cache_key] = entry
            return entry

        # Bound daily calls to protect the free API quota. The full fixture list is still shown.
        for fixture in upcoming[:30]:
            teams = fixture.get("teams", {})
            league = fixture.get("league", {})
            home, away = teams.get("home", {}), teams.get("away", {})
            league_id, season = league.get("id"), league.get("season")
            home_id, away_id = home.get("id"), away.get("id")
            if not all((home_id, away_id, league_id, season)):
                continue
            try:
                home_entry = get_free_plan_statistics(home_id, league_id, season)
                away_entry = get_free_plan_statistics(away_id, league_id, season)
                hs, home_stats_season = home_entry
                aws, away_stats_season = away_entry
                if home_stats_season is None or away_stats_season is None:
                    if len(stats_diagnostics) < 8:
                        stats_diagnostics.append({
                            "fixture": str(home.get("name","?")) + " vs " + str(away.get("name","?")),
                            "reason": "No statistics were available in the free-plan seasons 2024, 2023 or 2022.",
                            "allowed_fallback_seasons": [2024, 2023, 2022]
                        })
                    continue
                stats_season_used = home_stats_season if home_stats_season == away_stats_season else None
                if home_stats_season != season or away_stats_season != season:
                    historical_fallback_count += 1
                if not hs or not aws:
                    stats_empty += 1
                    if len(stats_diagnostics) < 8:
                        stats_diagnostics.append({
                            "fixture": str(home.get("name","?")) + " vs " + str(away.get("name","?")),
                            "reason": "The team-statistics endpoint returned an empty response for at least one team.",
                            "home_stats_received": bool(hs), "away_stats_received": bool(aws),
                            "league_id": league_id, "season": season
                        })
                    continue
                home_scored = _average(hs, "for", "home")
                home_conceded = _average(hs, "against", "home")
                away_scored = _average(aws, "for", "away")
                away_conceded = _average(aws, "against", "away")
                if None in (home_scored, home_conceded, away_scored, away_conceded):
                    stats_missing_fields += 1
                    if len(stats_diagnostics) < 8:
                        stats_diagnostics.append({
                            "fixture": str(home.get("name","?")) + " vs " + str(away.get("name","?")),
                            "reason": "Statistics were returned, but one or more venue-specific goal averages were missing.",
                            "home_average_for": home_scored, "home_average_against": home_conceded,
                            "away_average_for": away_scored, "away_average_against": away_conceded,
                            "home_stats_keys": list(hs.keys())[:20] if isinstance(hs, dict) else str(type(hs)),
                            "away_stats_keys": list(aws.keys())[:20] if isinstance(aws, dict) else str(type(aws))
                        })
                    continue
                result = analyze_match(
                    home.get("name", "Home"), away.get("name", "Away"),
                    home_scored, away_scored, home_conceded, away_conceded
                )
                result["fixture_id"] = fixture.get("fixture", {}).get("id")
                result["kickoff"] = fixture.get("fixture", {}).get("date")
                result["league"] = league.get("name")
                result["country"] = league.get("country")
                result["team_stats_based"] = True
                result["statistics_seasons"] = {"home": home_stats_season, "away": away_stats_season}
                result["statistics_label"] = (
                    "Historical baseline — home " + str(home_stats_season) + ", away " + str(away_stats_season) + "; not current form"
                    if home_stats_season != season or away_stats_season != season else "Current-season team statistics"
                )
                result["correct_score"] = result["correct_scores"][0]
                result["confidence_score"] = round(
                    result["correct_score"]["probability"] * 0.65
                    + result["result"]["home" if result["result"]["home"] >= result["result"]["away"] and result["result"]["home"] >= result["result"]["draw"] else "away" if result["result"]["away"] >= result["result"]["draw"] else "draw"] * 0.35,
                    2
                )
                result["analysis_id"] = save_analysis(result["home"], result["away"], result, result["fixture_id"], date)
                ranked.append(result)
            except Exception as exc:
                errors.append({"fixture": f'{home.get("name","?")} vs {away.get("name","?")}', "error": str(exc)[:180]})

        ranked.sort(key=lambda item: item["confidence_score"], reverse=True)
        return jsonify({
            "date": date,
            "fixtures_found": len(fixtures),
            "upcoming_fixtures": len(upcoming),
            "analyzed": len(ranked),
            "predictions": ranked[:4],
            "matches": ranked,
            "limited_to": 30,
            "statistics_requests": stats_requests,
            "empty_statistics_pairs": stats_empty,
            "missing_average_pairs": stats_missing_fields,
            "historical_fallback_matches": historical_fallback_count,
            "statistics_source_notice": "Where the free API plan blocks the current season, older season data (2024, then 2023 or 2022) is used only as a historical baseline and is explicitly labelled. These are not current-form predictions.",
            "statistics_diagnostics": stats_diagnostics,
            "errors": errors[:5],
            "message": (
                "Ranked using current-season home/away scoring and conceding averages."
                if ranked else
                "Fixtures were found, but usable team statistics were unavailable. No predictions were fabricated."
            )
        })
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502

@app.get("/api/leagues")
def leagues():
    if not provider.configured:
        return jsonify({"leagues": []})
    try:
        return jsonify({"leagues": provider.leagues()})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502

@app.post("/api/analyze")
def analyze():
    body = request.get_json(silent=True) or {}
    home = str(body.get("home", "")).strip()
    away = str(body.get("away", "")).strip()
    if not home or not away:
        return jsonify({"error": "Enter both team names."}), 400
    try:
        result = analyze_match(home, away, body.get("home_goals"), body.get("away_goals"),
                               body.get("home_conceded"), body.get("away_conceded"))
        result["analysis_id"] = save_analysis(home, away, result)
        return jsonify(result)
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

@app.get("/api/daily-picks")
def picks():
    return jsonify({"picks": daily_picks(request.args.get("date"))})

@app.get("/api/history")
def get_history():
    return jsonify({"history": history()})

@app.get("/api/team-search")
def team_search():
    name = request.args.get("q", "").strip()
    if len(name) < 2:
        return jsonify({"teams": []})
    if not provider.configured:
        return jsonify({"teams": [], "message": "Configure API_FOOTBALL_KEY."})
    try:
        return jsonify({"teams": provider.search_teams(name)})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)

 
@app.get("/api/provider-status")
def provider_status():
    if not provider.configured:
        return jsonify({"configured": False, "reachable": False, "message": "API_FOOTBALL_KEY is missing."}), 503
    try:
        return jsonify(provider.provider_status())
    except Exception as exc:
        return jsonify({"configured": True, "reachable": False, "message": str(exc)[:240]}), 502

@app.get("/api/performance")
def get_performance():
    return jsonify(performance())

@app.get("/api/analyze/<int:fixture_id>")
def analyze_fixture(fixture_id):
    match_date = request.args.get("date") or datetime.now(ZoneInfo("Africa/Accra")).date().isoformat()
    row = next((x for x in history(500) if x.get("fixture_id") == fixture_id and x.get("match_date") == match_date), None)
    if not row:
        return jsonify({"error": "No saved analysis exists for this fixture and date."}), 404
    return jsonify(row)

@app.post("/api/settle-results")
def settle_results():
    if not provider.configured:
        return jsonify({"error": "API-Football is not configured."}), 503
    settled = 0
    checked_dates = pending_dates()
    try:
        for match_date in checked_dates:
            for fixture in provider.fixtures(date=match_date, timezone="Africa/Accra"):
                fx = fixture.get("fixture", {})
                status = (fx.get("status") or {}).get("short")
                goals = fixture.get("goals") or {}
                if status not in ("FT", "AET", "PEN") or goals.get("home") is None or goals.get("away") is None:
                    continue
                settled += settle_fixture(fx.get("id"), match_date, goals["home"], goals["away"])
        return jsonify({"checked_dates": checked_dates, "newly_settled": settled,
                        "performance": performance()})
    except Exception as exc:
        return jsonify({"error": str(exc)[:240], "newly_settled": settled}), 502
