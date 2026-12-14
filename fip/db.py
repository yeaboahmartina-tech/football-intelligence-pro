"""SQLite persistence. Render's ephemeral filesystem is not durable; use a
persistent disk or PostgreSQL for production historical tracking.
"""
import json
import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

DB = os.getenv("DATABASE_PATH", "instance/fip.sqlite3")
TZ = ZoneInfo("Africa/Accra")


def connect():
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)
    c = sqlite3.connect(DB, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS analyses (
            id INTEGER PRIMARY KEY, home TEXT NOT NULL, away TEXT NOT NULL,
            payload TEXT NOT NULL, created_at TEXT NOT NULL,
            fixture_id INTEGER, match_date TEXT, status TEXT NOT NULL DEFAULT 'pending',
            actual_home INTEGER, actual_away INTEGER,
            UNIQUE(fixture_id, match_date)
        )""")
        existing = {r["name"] for r in c.execute("PRAGMA table_info(analyses)")}
        for name, ddl in (
            ("fixture_id", "INTEGER"), ("match_date", "TEXT"),
            ("status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("actual_home", "INTEGER"), ("actual_away", "INTEGER")
        ):
            if name not in existing:
                c.execute(f"ALTER TABLE analyses ADD COLUMN {name} {ddl}")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_analyses_fixture_date ON analyses(fixture_id, match_date)")


def save_analysis(home, away, result, fixture_id=None, match_date=None):
    now = datetime.now(TZ).isoformat()
    payload = json.dumps(result)
    with connect() as c:
        if fixture_id is not None and match_date:
            c.execute("""INSERT INTO analyses(home,away,payload,created_at,fixture_id,match_date)
                VALUES(?,?,?,?,?,?) ON CONFLICT(fixture_id,match_date) DO UPDATE SET
                home=excluded.home,away=excluded.away,payload=excluded.payload""",
                (home, away, payload, now, int(fixture_id), match_date))
            row = c.execute("SELECT id FROM analyses WHERE fixture_id=? AND match_date=?",
                            (int(fixture_id), match_date)).fetchone()
            return row["id"]
        cur = c.execute("INSERT INTO analyses(home,away,payload,created_at,match_date) VALUES(?,?,?,?,?)",
                        (home, away, payload, now, match_date))
        return cur.lastrowid


def settle_fixture(fixture_id, match_date, home_goals, away_goals):
    with connect() as c:
        cur = c.execute("""UPDATE analyses SET actual_home=?,actual_away=?,status='settled'
            WHERE fixture_id=? AND match_date=?""",
            (int(home_goals), int(away_goals), int(fixture_id), match_date))
        return cur.rowcount


def history(limit=100):
    with connect() as c:
        rows = c.execute("SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
    out = []
    for r in rows:
        payload = json.loads(r["payload"])
        out.append({"id": r["id"], "fixture_id": r["fixture_id"], "home": r["home"],
                    "away": r["away"], "match_date": r["match_date"],
                    "created_at": r["created_at"], "status": r["status"],
                    "actual_score": None if r["actual_home"] is None else
                        f'{r["actual_home"]}-{r["actual_away"]}',
                    "prediction": payload})
    return out


def daily_picks(match_date=None):
    day = match_date or datetime.now(TZ).date().isoformat()
    with connect() as c:
        rows = c.execute("""SELECT * FROM analyses WHERE match_date=? ORDER BY id DESC""", (day,)).fetchall()
    picks = []
    seen = set()
    for r in rows:
        if r["fixture_id"] in seen:
            continue
        seen.add(r["fixture_id"])
        data = json.loads(r["payload"])
        scores = data.get("correct_scores") or []
        if scores:
            best = scores[0]
            picks.append({"fixture_id": r["fixture_id"], "home": r["home"], "away": r["away"],
                          "score": best["score"], "probability": best["probability"],
                          "created_at": r["created_at"], "prediction": data})
    picks.sort(key=lambda x: x["probability"], reverse=True)
    return picks[:4]


def performance():
    with connect() as c:
        rows = c.execute("SELECT * FROM analyses WHERE status='settled'").fetchall()
    totals = {"settled_matches": len(rows), "correct_score": 0, "match_result": 0,
              "over_2_5": 0, "btts": 0}
    for r in rows:
        p = json.loads(r["payload"])
        hg, ag = r["actual_home"], r["actual_away"]
        actual = f"{hg}-{ag}"
        score = (p.get("correct_scores") or [{}])[0].get("score")
        totals["correct_score"] += int(score == actual)
        probs = p.get("result") or {}
        predicted = max(("home", "draw", "away"), key=lambda k: probs.get(k, 0))
        actual_result = "home" if hg > ag else "away" if ag > hg else "draw"
        totals["match_result"] += int(predicted == actual_result)
        goals = p.get("goals") or {}
        totals["over_2_5"] += int((hg + ag > 2) == (goals.get("over_2.5", 0) >= 50))
        btts_pred = goals.get("btts_yes", 0) >= 50
        totals["btts"] += int(btts_pred == (hg > 0 and ag > 0))
    n = totals["settled_matches"]
    return {"settled_matches": n, "metrics": {
        k: {"correct": v, "sample_size": n, "accuracy": round(v / n * 100, 2) if n else None}
        for k, v in totals.items() if k != "settled_matches"
    }, "note": "Only settled matches are counted. Empty history is reported as unavailable, not 0% accuracy."}

 
def pending_dates(limit=14):
    with connect() as c:
        rows = c.execute("""SELECT DISTINCT match_date FROM analyses
            WHERE status='pending' AND fixture_id IS NOT NULL AND match_date IS NOT NULL
            ORDER BY match_date DESC LIMIT ?""", (int(limit),)).fetchall()
    return [r["match_date"] for r in rows]
