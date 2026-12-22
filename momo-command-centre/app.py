import os
from datetime import datetime, date
from typing import Optional
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import HTMLResponse
from sqlmodel import SQLModel, Field, Session, create_engine, select
from sqlalchemy import func
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./momo.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)

class Branch(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    location: str = ""
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Transaction(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    branch_id: int = Field(index=True, foreign_key="branch.id")
    kind: str
    amount: float
    commission: float = 0
    cash_change: float = 0
    float_change: float = 0
    reference: str = ""
    note: str = ""
    staff: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)

class Staff(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    branch_id: int = Field(foreign_key="branch.id")
    name: str
    phone: str = ""
    role: str = "attendant"
    active: bool = True

app = FastAPI(title="MoMo Command Centre", version="1.0.0")

@app.on_event("startup")
def startup():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        if not s.exec(select(Branch)).first():
            s.add(Branch(name="Main Shop", location="Branch 1"))
            s.add(Branch(name="Second Shop", location="Branch 2"))
            s.commit()

@app.get("/healthz")
def health():
    return {"status":"ok","service":"MoMo Command Centre"}

@app.get("/api/branches")
def branches():
    with Session(engine) as s:
        return s.exec(select(Branch).order_by(Branch.id)).all()

@app.post("/api/branches")
def add_branch(payload: dict):
    name = str(payload.get("name","")).strip()
    if not name: raise HTTPException(400,"Branch name is required")
    with Session(engine) as s:
        b=Branch(name=name,location=str(payload.get("location","")))
        s.add(b); s.commit(); s.refresh(b); return b

@app.get("/api/transactions")
def transactions(limit: int=100, branch_id: Optional[int]=None):
    with Session(engine) as s:
        q=select(Transaction).order_by(Transaction.created_at.desc()).limit(min(max(limit,1),500))
        if branch_id: q=q.where(Transaction.branch_id==branch_id)
        return s.exec(q).all()

@app.post("/api/transactions")
def add_transaction(payload: dict):
    try:
        branch_id=int(payload["branch_id"]); amount=float(payload["amount"])
    except Exception: raise HTTPException(400,"Branch and valid amount are required")
    kind=str(payload.get("kind","cash-in")).lower()
    if kind not in {"cash-in","cash-out","transfer","bill-payment","adjustment"}: raise HTTPException(400,"Unsupported transaction type")
    if amount <= 0: raise HTTPException(400,"Amount must be greater than zero")
    with Session(engine) as s:
        if not s.get(Branch,branch_id): raise HTTPException(404,"Branch not found")
        t=Transaction(branch_id=branch_id,kind=kind,amount=amount,commission=float(payload.get("commission",0) or 0),cash_change=float(payload.get("cash_change",0) or 0),float_change=float(payload.get("float_change",0) or 0),reference=str(payload.get("reference",""))[:100],note=str(payload.get("note",""))[:500],staff=str(payload.get("staff",""))[:100])
        s.add(t); s.commit(); s.refresh(t); return t

@app.get("/api/summary")
def summary():
    with Session(engine) as s:
        bs=s.exec(select(Branch).where(Branch.active==True)).all()
        today=date.today()
        rows=s.exec(select(Transaction).where(func.date(Transaction.created_at)==today)).all()
        return {"branch_count":len(bs),"transaction_count":len(rows),"volume":round(sum(x.amount for x in rows),2),"commission":round(sum(x.commission for x in rows),2),"branches":[{"id":b.id,"name":b.name,"location":b.location,"transactions":sum(1 for x in rows if x.branch_id==b.id),"volume":round(sum(x.amount for x in rows if x.branch_id==b.id),2)} for b in bs]}

@app.get("/", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")
