# Football Intelligence Pro

A responsive football statistics and prediction dashboard. Predictions are probability estimates, not guarantees.

## Features
- Fixture discovery through API-Football (API-Sports)
- Poisson-based full-time score probability matrix
- Exactly four ranked correct-score suggestions per analyzed match
- Match outcome, goals, corners, first-half and approximate HT/FT markets
- Daily shortlist of four strongest analyzed correct-score picks
- Local SQLite history and progressive web app shell

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```
Open http://127.0.0.1:5000

## Football data
Create an API-Football account at https://dashboard.api-football.com/ and set `API_FOOTBALL_KEY` in your environment. Never commit the key. Without a key, the dashboard runs in demo mode.

## Deploy on Render
This repository includes a Render Blueprint and Dockerfile. Set `API_FOOTBALL_KEY` as a secret environment variable in Render. The free web service may sleep when idle; local SQLite storage on ephemeral hosting is not durable.

## Important
The model is statistical and informational. It does not guarantee results, and betting involves risk. The daily four-pick shortlist only considers matches analyzed and saved that day; it does not claim to analyze every fixture automatically.
