import json, os, sqlite3
from datetime import datetime, timezone
DB=os.getenv("DATABASE_PATH","instance/fip.sqlite3")
def connect():
    os.makedirs(os.path.dirname(DB) or ".",exist_ok=True)
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init_db():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS analyses(id INTEGER PRIMARY KEY, home TEXT, away TEXT, payload TEXT, created_at TEXT)""")
def save_analysis(home,away,result):
    with connect() as c:
        cur=c.execute("INSERT INTO analyses(home,away,payload,created_at) VALUES(?,?,?,?)",
          (home,away,json.dumps(result),datetime.now(timezone.utc).isoformat()))
        return cur.lastrowid
def history(limit=30):
    with connect() as c:
        rows=c.execute("SELECT * FROM analyses ORDER BY id DESC LIMIT ?",(limit,)).fetchall()
    return [{"id":r["id"],"home":r["home"],"away":r["away"],"created_at":r["created_at"]} for r in rows]
def daily_picks():
    today=datetime.now(timezone.utc).date().isoformat()
    with connect() as c:
        rows=c.execute("SELECT * FROM analyses WHERE substr(created_at,1,10)=? ORDER BY id DESC",(today,)).fetchall()
    picks=[]
    for r in rows:
        data=json.loads(r["payload"])
        if data.get("correct_scores"):
            best=data["correct_scores"][0]
            picks.append({"home":r["home"],"away":r["away"],**best,"created_at":r["created_at"]})
    picks.sort(key=lambda x:x["probability"],reverse=True)
    return picks[:4]
