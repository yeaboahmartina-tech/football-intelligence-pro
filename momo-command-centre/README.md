# MoMo Command Centre

A mobile-friendly multi-branch transaction recording dashboard.

## Run locally
```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```
Open http://localhost:8000

## Render
Runtime: Python. Build: `pip install -r requirements.txt`. Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`. Health check: `/healthz`.

Set DATABASE_URL to a managed PostgreSQL connection string for persistent database storage. Without it, SQLite is used and data may not persist across ephemeral instances.

## Important limitations
This first deployed version provides manual transaction entry, branch management, daily summaries and a recent transaction list. It does not yet read SMS, connect to MTN/Telecel/AT provider APIs, authenticate staff, or automatically reconcile cash and float. Add authentication and provider-approved integration before using for sensitive live operations.
