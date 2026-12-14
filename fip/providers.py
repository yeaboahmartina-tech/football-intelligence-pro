import requests
class FootballProvider:
    BASE="https://v3.football.api-sports.io"
    def __init__(self,key):
        self.key=key.strip()
        self.configured=bool(self.key)
    def _get(self,path,params=None):
        if not self.configured: return []
        r=requests.get(self.BASE+path,headers={"x-apisports-key":self.key},params=params or {},timeout=20)
        r.raise_for_status()
        data=r.json()
        if data.get("errors"): raise RuntimeError(str(data["errors"]))
        return data.get("response",[])
    def fixtures(self,date=None,league=None,season=None):
        p={}
        if date:p["date"]=date
        if league:p["league"]=league
        if season:p["season"]=season
        return self._get("/fixtures",p)
    def leagues(self):
        return self._get("/leagues",{"current":"true"})
    def search_teams(self,name):
        return self._get("/teams",{"search":name})
