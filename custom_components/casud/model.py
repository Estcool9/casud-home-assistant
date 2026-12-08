from datetime import date, timedelta
from urllib.parse import urlparse
KINDS = {"OM":"Ordures ménagères","CS":"Tri","DV":"Déchets verts","EN":"Encombrants"}
def parse(data, sector, today):
    year = data["annee"]
    if type(year) is not int or year not in (today.year, today.year + 1):
        raise ValueError("Invalid calendar year")
    rows = [r for r in data["calendriers"] if r["code"] == sector]
    if len(rows) != 1:
        raise ValueError("Unknown or ambiguous sector")
    row = rows[0]
    url = urlparse(row["pdf"])
    if url.scheme != "https" or url.hostname != "www.casud.re" or str(year) not in url.path:
        raise ValueError("Invalid source")
    maximum = (date(year+1,1,1)-date(year,1,1)).days
    result = {}
    for kind in KINDS:
        values = row[kind]
        if not isinstance(values,list) or not values or any(type(n) is not int or not 1 <= n <= maximum for n in values) or len(set(values)) != len(values):
            raise ValueError("Invalid collection dates")
        if len(values) < {"OM":50,"CS":20,"DV":10,"EN":5}[kind]:
            raise ValueError("Incomplete calendar")
        result[kind] = sorted((date(year,1,1)+timedelta(days=n-1)).isoformat() for n in values)
    return {"year":year,"sector":sector,"pdf":row["pdf"],"dates":result,"source_updated":data["mis_a_jour"]}
def upcoming(data, today):
    return sorted((d,k) for k, dates in data["dates"].items() for d in dates if d >= today.isoformat())
