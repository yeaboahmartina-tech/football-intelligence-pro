import os, sqlite3
from datetime import datetime, date
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

DB=os.getenv("DB_PATH","/tmp/momo-command-centre.db")
app=FastAPI(title="MoMo Command Centre",version="1.0.0")

def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
    c=conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS branches(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,location TEXT DEFAULT '',active INTEGER DEFAULT 1,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY AUTOINCREMENT,branch_id INTEGER NOT NULL,kind TEXT NOT NULL,amount REAL NOT NULL,commission REAL DEFAULT 0,cash_change REAL DEFAULT 0,float_change REAL DEFAULT 0,reference TEXT DEFAULT '',note TEXT DEFAULT '',staff TEXT DEFAULT '',created_at TEXT NOT NULL,FOREIGN KEY(branch_id) REFERENCES branches(id));
    """)
    if c.execute("SELECT COUNT(*) FROM branches").fetchone()[0]==0:
        now=datetime.utcnow().isoformat()
        c.executemany("INSERT INTO branches(name,location,created_at) VALUES(?,?,?)",[("Main Shop","Branch 1",now),("Second Shop","Branch 2",now)])
    c.commit(); c.close()
@app.on_event("startup")
def startup(): init()
@app.get("/healthz")
def health(): return {"status":"ok","service":"MoMo Command Centre"}
@app.get("/",response_class=HTMLResponse)
def home(): return Path(__file__).with_name("index.html").read_text(encoding="utf-8")
@app.get("/api/branches")
def branches():
    c=conn(); rows=c.execute("SELECT * FROM branches WHERE active=1 ORDER BY id").fetchall(); c.close(); return [dict(x) for x in rows]
@app.post("/api/branches")
def add_branch(p:dict):
    name=str(p.get("name","")).strip()
    if not name: raise HTTPException(400,"Branch name is required")
    c=conn(); cur=c.execute("INSERT INTO branches(name,location,created_at) VALUES(?,?,?)",(name,str(p.get("location","")),datetime.utcnow().isoformat())); c.commit(); row=c.execute("SELECT * FROM branches WHERE id=?",(cur.lastrowid,)).fetchone(); c.close(); return dict(row)
@app.get("/api/transactions")
def transactions(limit:int=100,branch_id:Optional[int]=None):
    c=conn(); sql="SELECT * FROM transactions"; args=[]
    if branch_id: sql+=" WHERE branch_id=?"; args.append(branch_id)
    sql+=" ORDER BY id DESC LIMIT ?"; args.append(min(max(limit,1),500))
    rows=c.execute(sql,args).fetchall(); c.close(); return [dict(x) for x in rows]
@app.post("/api/transactions")
def add_transaction(p:dict):
    try: bid=int(p["branch_id"]); amount=float(p["amount"])
    except Exception: raise HTTPException(400,"Branch and valid amount are required")
    kind=str(p.get("kind","cash-in")).lower()
    if kind not in {"cash-in","cash-out","transfer","bill-payment","adjustment"}: raise HTTPException(400,"Unsupported transaction type")
    if amount<=0: raise HTTPException(400,"Amount must be greater than zero")
    c=conn()
    if not c.execute("SELECT id FROM branches WHERE id=? AND active=1",(bid,)).fetchone(): c.close(); raise HTTPException(404,"Branch not found")
    cur=c.execute("""INSERT INTO transactions(branch_id,kind,amount,commission,cash_change,float_change,reference,note,staff,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",(bid,kind,amount,float(p.get("commission",0) or 0),float(p.get("cash_change",0) or 0),float(p.get("float_change",0) or 0),str(p.get("reference",""))[:100],str(p.get("note",""))[:500],str(p.get("staff",""))[:100],datetime.utcnow().isoformat()))
    c.commit(); row=c.execute("SELECT * FROM transactions WHERE id=?",(cur.lastrowid,)).fetchone(); c.close(); return dict(row)
@app.get("/api/summary")
def summary():
    c=conn(); today=date.today().isoformat()
    tx=[dict(x) for x in c.execute("SELECT * FROM transactions WHERE substr(created_at,1,10)=?",(today,)).fetchall()]
    bs=[dict(x) for x in c.execute("SELECT * FROM branches WHERE active=1 ORDER BY id").fetchall()]; c.close()
    return {"branch_count":len(bs),"transaction_count":len(tx),"volume":round(sum(x["amount"] for x in tx),2),"commission":round(sum(x["commission"] for x in tx),2),"branches":[{"id":b["id"],"name":b["name"],"location":b["location"],"transactions":sum(x["branch_id"]==b["id"] for x in tx),"volume":round(sum(x["amount"] for x in tx if x["branch_id"]==b["id"]),2)} for b in bs]}
