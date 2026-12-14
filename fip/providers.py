import requests

class FootballProvider:
    BASE = "https://v3.football.api-sports.io"

    def __init__(self, key):
        self.key = key.strip()
        self.configured = bool(self.key)

    def _get(self, path, params=None):
        if not self.configured:
            raise RuntimeError("API_FOOTBALL_KEY is not configured.")
        response = requests.get(
            self.BASE + path,
            headers={"x-apisports-key": self.key},
            params=params or {},
            timeout=25,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("errors"):
            raise RuntimeError(str(data["errors"]))
        return data.get("response", [])

    def fixtures(self, date=None, league=None, season=None, timezone="Africa/Accra"):
        params = {"timezone": timezone}
        if date:
            params["date"] = date
        if league:
            params["league"] = league
        if season:
            params["season"] = season
        return self._get("/fixtures", params)

    def team_statistics(self, team_id, league_id, season, date=None):
        params = {"team": team_id, "league": league_id, "season": season}
        if date:
            params["date"] = date
        response = self._get("/teams/statistics", params)
        # API-Football returns team statistics as one object, unlike fixtures lists.
        if isinstance(response, dict):
            return response
        return response[0] if response else None

    def predictions(self, fixture_id):
        rows = self._get("/predictions", {"fixture": fixture_id})
        return rows[0] if rows else None

    def leagues(self):
        return self._get("/leagues", {"current": "true"})

    def search_teams(self, name):
        return self._get("/teams", {"search": name})
