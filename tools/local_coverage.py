"""Materialize a per-record audit of this expansion against the 13,128-entry edition."""
from pathlib import Path
import csv,sqlite3,collections
ROOT=Path(__file__).resolve().parents[1]
def write():
    c=sqlite3.connect((ROOT/'data/factbook.sqlite').as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    c.execute("ATTACH ? AS n",(str(ROOT/'data/names2.sqlite'),))
    c.execute("ATTACH ? AS g",(str(ROOT/'data/geo.sqlite'),))
    query="""SELECT e.key,e.name,e.country,coalesce(n.lat,m.lat) latitude,coalesce(n.lon,m.lon) longitude,
      CASE WHEN e.accounts THEN 'Written profile'
           WHEN e.fresh=0 THEN 'Regional context only'
           WHEN d.score=1 AND e.newphotos+e.census+e.landuse+e.naming+e.shore=0 THEN 'Administrative location only'
           ELSE 'Photo, register, geography or map' END AS addition,
      d.lang AS source_language,
      CASE WHEN d.score>=20 THEN 'Profile' WHEN d.score>1 THEN 'Geography' WHEN d.score=1 THEN 'Location' ELSE '' END AS language_material,
      e.history,e.people,e.economy,e.nature,e.census,e.status AS habitation_status,e.newphotos AS new_photo,
      e.archives AS local_archive,e.naming AS register_record,e.landuse AS mapped_use,e.shore AS provisional_outline,
      p.km AS nearest_listed_port_km,'http://127.0.0.1:8770/#read/'||e.key AS local_link
      FROM entries e LEFT JOIN names n ON e.key LIKE 'n%' AND n.id=CAST(substr(e.key,2) AS INTEGER)
      LEFT JOIN island_meta m ON e.key LIKE 'g%' AND m.id=CAST(substr(e.key,2) AS INTEGER)
      LEFT JOIN editions d ON e.key=d.key JOIN maritime p ON p.place=e.key
      WHERE e.rich=0 OR e.accounts=1 ORDER BY e.country,e.name,e.key"""
    cur=c.execute(query)
    totals=collections.Counter()
    with (ROOT/'data/coverage.csv').open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file)
        w.writerow([item[0] for item in cur.description])
        for r in cur:
            assert r['latitude'] is not None and r['longitude'] is not None
            totals[r['addition']]+=1
            w.writerow(["'"+s if isinstance(s,str) and s.lstrip().startswith(('=','+','-','@')) else s for s in r])
    print(totals)
    assert sum(totals.values())==221378
if __name__=='__main__':write()
