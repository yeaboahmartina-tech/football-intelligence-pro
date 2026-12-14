"""API-Football client with bounded retries and short in-process caching."""
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

class FootballProvider:
    BASE = "https://v3.football.api-sports.io"

    def __init__(self, key):
        self.key = (key or "").strip()
        self.configured = bool(self.key)
        self.session = requests.Session()
        retry = Retry(total=2, connect=2, read=1, backoff_factor=0.6,
                      status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=frozenset(["GET"]))
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self._cache = {}

    def _get(self, path, params=None, ttl=60):
        if not self.configured:
            raise RuntimeError("API_FOOTBALL_KEY is not configured.")
        params = params or {}
        key = (path, tuple(sorted((str(k), str(v)) for k, v in params.items())))
        now = time.monotonic()
        cached = self._cache.get(key)
        if cached and now - cached[0] < ttl:
            return cached[1]
        response = self.session.get(self.BASE + path,
            headers={"x-apisports-key": self.key}, params=params, timeout=(5, 18))
        response.raise_for_status()
        data = response.json()
        if data.get("errors"):
            raise RuntimeError("API-Football returned provider errors: " + str(data["errors"]))
        result = data.get("response", [])
        self._cache[key] = (now, result)
        return result

    def fixtures(self, date=None, league=None, season=None, timezone="Africa/Accra"):
        params = {"timezone": timezone}
        if date: params["date"] = date
        if league: params["league"] = league
        if season: params["season"] = season
        return self._get("/fixtures", params, ttl=45)

    def team_statistics(self, team_id, league_id, season, date=None):
        params = {"team": team_id, "league": league_id, "season": season}
        if date: params["date"] = date
        response = self._get("/teams/statistics", params, ttl=900)
        return response if isinstance(response, dict) else (response[0] if response else None)

    def predictions(self, fixture_id):
        rows = self._get("/predictions", {"fixture": fixture_id}, ttl=300)
        return rows[0] if rows else None

    def leagues(self):
        return self._get("/leagues", {"current": "true"}, ttl=3600)

    def search_teams(self, name):
        return self._get("/teams", {"search": name}, ttl=300)

    def provider_status(self):
        if not self.configured:
            return {"configured": False, "reachable": False, "message": "API key is missing."}
        rows = self._get("/status", ttl=30)
        return {"configured": True, "reachable": True, "status": rows if isinstance(rows, dict) else (rows[0] if rows else {}),
                "message": "API-Football accepted the credential."}
