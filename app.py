import os
from flask import Flask, jsonify, render_template, request
from dotenv import load_dotenv
from fip.db import init_db, save_analysis, daily_picks, history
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

@app.get("/api/health")
def health():
    return jsonify({"status":"ok","provider_configured":provider.configured})

@app.get("/api/fixtures")
def fixtures():
    date = request.args.get("date")
    league = request.args.get("league", type=int)
    season = request.args.get("season", type=int)
    if not provider.configured:
        return jsonify({"fixtures":[],"demo":True,"message":"Add API_FOOTBALL_KEY in the environment to load live fixtures."})
    try:
        return jsonify({"fixtures":provider.fixtures(date=date, league=league, season=season),"demo":False})
    except Exception as exc:
        return jsonify({"error":str(exc),"fixtures":[]}), 502

@app.get("/api/leagues")
def leagues():
    if not provider.configured:
        return jsonify({"leagues":[]})
    try:
        return jsonify({"leagues":provider.leagues()})
    except Exception as exc:
        return jsonify({"error":str(exc)}), 502

@app.post("/api/analyze")
def analyze():
    body = request.get_json(silent=True) or {}
    home = str(body.get("home","")).strip()
    away = str(body.get("away","")).strip()
    if not home or not away:
        return jsonify({"error":"Enter both team names."}), 400
    try:
        result = analyze_match(home, away, body.get("home_goals"), body.get("away_goals"),
                               body.get("home_conceded"), body.get("away_conceded"))
        match_id = save_analysis(home, away, result)
        result["analysis_id"] = match_id
        return jsonify(result)
    except (TypeError, ValueError) as exc:
        return jsonify({"error":str(exc)}), 400

@app.get("/api/daily-picks")
def picks():
    return jsonify({"picks":daily_picks()})

@app.get("/api/history")
def get_history():
    return jsonify({"history":history()})

@app.get("/api/team-search")
def team_search():
    name = request.args.get("q","").strip()
    if len(name) < 2:
        return jsonify({"teams":[]})
    if not provider.configured:
        return jsonify({"teams":[],"message":"Configure API_FOOTBALL_KEY."})
    try:
        return jsonify({"teams":provider.search_teams(name)})
    except Exception as exc:
        return jsonify({"error":str(exc)}), 502

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT",5000)), debug=False)
