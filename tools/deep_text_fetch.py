"""Batched Wikipedia reads for the two least documented coverage tiers."""
from collections import defaultdict
from datetime import datetime,timezone
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlencode
from urllib.request import Request,urlopen
import gzip

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/"raw"/"deep_text"
BASE=ROOT/"raw"/"deep"/"coverage.csv"
LINKS=ROOT/"raw"/"local"/"dump_links.sqlite"
ELIGIBLE=("Administrative location only","Regional context only")
UA="PelagosAtlas/1.0 (offline island research; public geographic place index)"
LANGS="en nl sw et it uk pl ca fi fr de es ru no nn da id ja zh ko pt hr el ar vi tr ms sl cs sk ga cy is ro az lv lt hu gl eu he dv sr fa sv".split()


def init():
    RAW.mkdir(exist_ok=True,parents=True)
    src=sqlite3.connect(LINKS.as_uri()+"?mode=ro&immutable=1",uri=True)
    src.execute("CREATE TEMP TABLE wanted(key TEXT PRIMARY KEY,country TEXT,name TEXT,x REAL,y REAL)")
    with BASE.open(encoding="utf-8-sig") as f:
        src.executemany("INSERT INTO wanted VALUES(?,?,?,?,?)",(
            (row["key"],row["country"],row["name"],row["longitude"],row["latitude"])
            for row in csv.DictReader(f) if row["addition"] in ELIGIBLE))
    assert src.execute("SELECT count(*) FROM wanted").fetchone()[0]==109436
    return src


def get_batch(lang,titles):
    assert lang in LANGS
    params={"action":"query","format":"json","formatversion":2,
            "prop":"extracts|pageprops|coordinates|revisions",
            "rvprop":"content|timestamp|ids","rvslots":"main","exintro":1,
            "explaintext":1,"exlimit":20,"maxlag":5,"redirects":1,
            "ppprop":"wikibase_item|disambiguation","titles":"|".join(titles)}
    url=f"https://{lang}.wikipedia.org/w/api.php?"+urlencode(params)
    filename=RAW/(lang+"."+hashlib.sha256(url.encode()).hexdigest()[:16]+".json.gz")
    if filename.exists():
        return json.loads(gzip.decompress(filename.read_bytes()))
    for attempt in range(3):
        try:
            time.sleep(5)
            with urlopen(Request(url,headers={"User-Agent":UA,"Accept-Encoding":"gzip"}),timeout=45) as stream:
                response=stream.read()
                if stream.getheader("Content-Encoding")=="gzip":
                    response=gzip.decompress(response)
            obj=json.loads(response)
            if "error" in obj:
                if obj["error"]["code"]=="maxlag":
                    time.sleep(10)
                    continue
                raise ValueError(obj["error"])
            if not obj.get("query",{}).get("pages"):
                raise ValueError(repr(obj)[:350])
            obj["fetched"]=datetime.now(timezone.utc).date().isoformat()
            filename.write_bytes(gzip.compress(json.dumps(obj,ensure_ascii=False).encode()))
            return obj
        except OSError as exc:
            print(lang,type(exc).__name__,str(exc)[:140],flush=True)
            if getattr(exc,"code",None)==429:
                time.sleep(max(60,int(exc.headers.get("Retry-After","60"))))
            elif getattr(exc,"code",None) in (401,403):
                raise
            else:
                time.sleep(10)
    return {}


def work(src):
    tasks=defaultdict(list)
    # Avoid pulling thousands of automated notes for a second time. The local
    # 2023 corpus already contains their text for a secondary topic check.
    old=sqlite3.connect((ROOT/"raw"/"local_text"/"matches.sqlite").as_uri()+"?mode=ro",uri=True)
    available=set(old.execute("SELECT key,lang FROM pages WHERE lang IN ('sv','de','no','nn','fr','da','ko','ru','pt','zh','es')"))
    old.close()
    cached=set()
    for cache in RAW.glob("*.json.gz"):
        lang=cache.name.partition(".")[0]
        query=json.loads(gzip.decompress(cache.read_bytes())).get("query",{})
        cached.update((lang,p["title"]) for p in query.get("pages",[]))
        cached.update((lang,p["from"]) for p in query.get("redirects",[]))
    for row in src.execute("""SELECT t.key,l.lang,l.title,l.qid,t.x,t.y,t.country,t.name
                      FROM links l JOIN wanted t ON t.key='n'||l.gid ORDER BY l.lang,l.title"""):
        key,lang,title,qid,*_=row
        if (lang,title) in cached or (key,lang) in available:
            continue
        if lang in LANGS:
            tasks[lang].append(row)
    for lang in LANGS:
        rows=tasks[lang]
        for i in range(0,len(rows),20):
            yield lang,rows[i:i+20]


if __name__=="__main__":
    src=init()
    batches=list(work(src))
    print("Batches",len(batches),flush=True)
    for i,(lang,rows) in enumerate(batches,1):
        if (RAW/"pause.txt").exists():
            break
        result=get_batch(lang,[r[2] for r in rows])
        pages=result.get("query",{}).get("pages",[])
        if i<=3 or i%10==0 or i==len(batches):
            print(i,lang,len(pages),sum(bool(p.get("revisions")) for p in pages),flush=True)
