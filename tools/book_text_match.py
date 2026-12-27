"""Find secondary island matches by explicit alias and geographic agreement."""
from collections import defaultdict
import gzip
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata

from book_text import SUBJECT, APPOSITIVE, OTHER, BAD_INTRO, distance, extract
from book_text_scan import catalog, simple_name
from book_text_fetch import CACHE, ROOT

sys.path.insert(0,str(ROOT / "raw" / "geo" / "lib"))
import shapely


def norm(v):
    return " ".join(re.findall(r"[^\W_]+","".join(c for c in unicodedata.normalize("NFKD",v.casefold()) if not unicodedata.combining(c))))


def scan():
    src = sqlite3.connect(CACHE / "candidates.sqlite")
    src.execute("ATTACH DATABASE ? AS extra", (str(CACHE / "extra.sqlite"),))
    geo = catalog()
    data = ROOT / "data"
    for prefix, stem in (("xref","links2"),("geo","geo")):
        path = data / (stem+".sqlite")
        if not path.exists():
            path = data / (stem.removesuffix("2")+".sqlite")
        geo.execute(f"ATTACH DATABASE ? AS {prefix}",(path.as_uri()+"?mode=ro&immutable=1",))
    by_shape = defaultdict(list)
    for r in geo.execute("""
        SELECT g.id,g.name,g.lon,g.lat,g.area,g.alias FROM geo.island_meta g
        LEFT JOIN xref.links l ON l.shape=g.id WHERE l.gid IS NULL AND g.name IS NOT NULL
    """):
        for tag in {r["name"],*(r["alias"] or "").split(",")}:
            if tag and len(simple_name(tag))>=3:
                by_shape[simple_name(tag)].append(r)
    print("Shape names and aliases", len(by_shape),flush=True)
    res = sqlite3.connect(CACHE/"matches.sqlite")
    res.execute("CREATE TABLE IF NOT EXISTS candidates(kind TEXT,id INTEGER,page INTEGER,km REAL,method TEXT,title TEXT,PRIMARY KEY(kind,id,page))")
    res.execute("DELETE FROM candidates")
    count = defaultdict(int)
    for table in ("pages","extra.supplement"):
        for page,title,lat,lon,intro in src.execute(f"""
            SELECT p.page,title,l.lat,l.lon,substr(p.content,1,400)
            FROM {table} p JOIN locations l USING(page)
        """):
            first = intro.partition("\n")[0]
            noun = SUBJECT.search(first[:280]) or APPOSITIVE.search(first[:220])
            if not noun or BAD_INTRO.search(first) or OTHER.search(first[:220]):
                continue
            if title.startswith(("List of ", "Battle of ", "History of ")) or "disambiguation" in title:
                continue
            core = title.partition(" (")[0].partition(", ")[0]
            key = simple_name(core)
            grouped = re.search(r"\b(?:islands|islets|rocks|archipelago|atolls|island group)\b",noun.group(),re.I)
            if not grouped:
                for r in by_shape.get(key,()):
                    km = distance(lat,lon,r["lat"],r["lon"])
                    if km>max(2, min(500, (r["area"] or 0)**.5*1.5)):
                        continue
                    wkb = geo.execute("SELECT geometry FROM geo.shapes WHERE id=?",(r["id"],)).fetchone()[0]
                    shape = shapely.from_geojson(gzip.decompress(wkb))
                    inside = shapely.contains_xy(shape,lon,lat)
                    if not inside and not (km < .9 and shapely.distance(shape,shapely.Point(lon,lat))<.003):
                        continue
                    method = "shape name + interior" if inside else "shape name + shore"
                    res.execute("INSERT OR IGNORE INTO candidates VALUES(?,?,?,?,?,?)",
                                ("shape",r["id"],page,km,method,title))
                    count["shape"] += 1
            # Titles may include a disambiguating bay, country or island type.
            # Also check an alias written in the opening subject before the verb.
            subject = norm(first[:noun.start()])[:160]
            title_key = norm(core)
            for r in geo.execute("""
                SELECT n.id,n.name,n.aliases,n.ascii,n.code,n.lat,n.lon FROM names_rtree r
                JOIN names n ON n.id=r.id WHERE r.maxlat>=? AND r.minlat<=?
                AND r.maxlon>=? AND r.minlon<=?""",(lat-.02,lat+.02,lon-.04,lon+.04)):
                if r["code"]=="ISLX" or (grouped and r["code"] not in ("ISLS","ATOL")):
                    continue
                km = distance(lat,lon,r["lat"],r["lon"])
                if km > 1.5:
                    continue
                aliases = [norm(s) for s in (r["name"],r["ascii"],*r["aliases"].split(",")) if s]
                exact = any(len(a)>=3 and a==title_key for a in aliases)
                in_subject = any(len(a)>=6 and (" "+a+" ") in (" "+subject+" ") for a in aliases)
                if exact or (km<.65 and in_subject):
                    res.execute("INSERT OR IGNORE INTO candidates VALUES(?,?,?,?,?,?)",
                                ("name",r["id"],page,km,"alias + coordinates",title))
                    count["name"] += 1
        res.commit()
        print(table,dict(count),flush=True)
    res.close()


if __name__=="__main__":
    scan()
