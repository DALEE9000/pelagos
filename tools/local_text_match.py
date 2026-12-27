"""Match Wikipedia language records to named islands, keeping reproducible evidence."""
from collections import defaultdict
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import math
import re
import sqlite3
import sys
import time
import unicodedata
from urllib.parse import quote

from local_text_fetch import PRIMARY, RAW, ROOT, sha

sys.path.insert(0, str(RAW/"lib"))
sys.path.insert(0, str(ROOT/"raw"/"book_text"/"lib"))


def source_db():
    catalog = sqlite3.connect((ROOT/"data"/"names2.sqlite").as_uri()+"?immutable=1&mode=ro",uri=True)
    for prefix,name in (("x","links2"),("g","geo"),("book","factbook")):
        catalog.execute(f"ATTACH DATABASE ? AS {prefix}",((ROOT/"data"/f"{name}.sqlite").as_uri()+"?immutable=1&mode=ro",))
    return catalog


def cache_db():
    RAW.mkdir(exist_ok=True,parents=True)
    db = sqlite3.connect(RAW/"matches.sqlite",timeout=60)
    db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;
        CREATE TABLE IF NOT EXISTS pages(
            key TEXT, lang TEXT, page INTEGER, title TEXT, qid TEXT,
            url TEXT, history_url TEXT, lat REAL,lon REAL,image TEXT,
            method TEXT,offset_km REAL, content TEXT, PRIMARY KEY(lang,page)
        );
        CREATE INDEX IF NOT EXISTS pages_entity ON pages(key);
        CREATE TABLE IF NOT EXISTS complete(lang TEXT PRIMARY KEY, count INTEGER, geo_digest TEXT, props_digest TEXT);
        CREATE TABLE IF NOT EXISTS eligible(key TEXT PRIMARY KEY);
    """)
    return db


def norm(name):
    if name.isascii():
        return "".join(c for c in name.lower() if c.isalnum())
    return "".join(c for c in unicodedata.normalize("NFKD",name.casefold()) if c.isalnum())


def distance(a,b,c,d):
    a,c=math.radians(a),math.radians(c)
    h=math.sin((a-c)*.5)**2+math.cos(a)*math.cos(c)*math.sin(math.radians(b-d)*.5)**2
    return 12742.018*math.asin(math.sqrt(min(1,h)))


class Atlas:
    def __init__(self,db):
        src = source_db()
        self.by_name = defaultdict(set)
        self.by_qid = {}
        self.rows = {}
        if not db.execute("SELECT 1 FROM eligible LIMIT 1").fetchone():
            keys=src.execute("""SELECT key FROM book.entries WHERE rich=0 AND sights=0 AND
                    (key GLOB 'n[0-9]*' OR key GLOB 'n-[0-9]*' OR key GLOB 'g[0-9]*')""")
            db.executemany("INSERT INTO eligible VALUES(?)",keys)
            db.commit()
        eligible={k for k, in db.execute("SELECT key FROM eligible")}
        for key,name,ascii_name,aliases,qid,lat,lon,code,area in src.execute("""
            SELECT 'n'||n.id,n.name,n.ascii,n.aliases,n.wikidata,n.lat,n.lon,n.code,g.area
            FROM names n LEFT JOIN links x ON x.gid=n.id LEFT JOIN island_meta g ON g.id=x.shape
            UNION ALL
            SELECT 'g'||g.id,g.name,NULL,g.alias,NULL,g.lat,g.lon,'ISL',g.area
            FROM island_meta g LEFT JOIN links x ON x.shape=g.id WHERE x.gid IS NULL AND g.name IS NOT NULL
        """):
            if key not in eligible or code=="ISLX":
                continue
            self.rows[key]=(lat,lon,area or 0,code,qid)
            if qid:
                self.by_qid[qid.encode()] = key
            for label in [name,ascii_name,*(aliases or "").split(",")]:
                if label:
                    token=norm(label)
                    if len(token)>=3 or (len(token)>=2 and not token.isascii()):
                        self.by_name[token].add(key)
        src.close()
        print("Eligible records:",len(self.rows),"Wikidata:",len(self.by_qid),flush=True)

    def match(self, title, qid, position):
        key = self.by_qid.get(qid)
        name = norm(re.split(r"[（(,，]",title)[0])
        if key:
            a,b,area,code,_ = self.rows[key]
            if not position:
                return (key,"Wikidata",None)
            km=distance(a,b,*position)
            if km<=max(45 if code in ("ISLS","ATOL") else 5,min(200,1.25*math.sqrt(area))):
                return (key,"Wikidata + coordinates",km)
            return None
        if not position:
            return None
        candidates=[]
        for k in self.by_name.get(name,()):
            a,b,area,code,other=self.rows[k]
            if qid and other and qid.decode()!=other:
                continue
            if abs(a-position[0])>.2:
                continue
            km=distance(a,b,*position)
            if km<=max(1.25 if k.startswith("n") else .45,min(12,.6*math.sqrt(area))):
                candidates.append((km,k))
        candidates.sort()
        if not candidates or (len(candidates)>1 and candidates[1][0]<candidates[0][0]+.3):
            return None
        km,key=candidates[0]
        return (key,"name + coordinates",km)


GEO = re.compile(rb"\(\d+,(\d+),'earth',1,([-\d.]+),([-\d.]+),")
PROP = re.compile(rb"\((\d+),'wikibase_item','(Q\d+)',")
IMAGE = re.compile(rb"\((\d+),'page_image_free','((?:[^'\\]|\\.)*)',")
AMBIG = re.compile(rb"\((\d+),'disambiguation',")


def metadata(lang,atlas):
    positions={}
    with gzip.open(RAW/f"{lang}.geo_tags.sql.gz") as stream:
        for line in stream:
            for pid,x,y in GEO.findall(line):
                positions[int(pid)] = (float(x),float(y))
    qids,images,ambiguous={},{},set()
    with gzip.open(RAW/f"{lang}.page_props.sql.gz") as stream:
        for line in stream:
            if b"'wikibase_item'" in line:
                for pid,qid in PROP.findall(line):
                    n = int(pid)
                    if qid in atlas.by_qid or n in positions:
                        qids[n]=qid
            if b"'page_image_free'" in line:
                for pid,item in IMAGE.findall(line):
                    images[int(pid)] = item.decode("utf8","replace").replace("\\'","'").replace('\\"','"')
            if b"'disambiguation'" in line:
                ambiguous.update(int(k) for k in AMBIG.findall(line))
    print(lang,"coords",len(positions),"candidate qids",len(qids),flush=True)
    return positions,qids,images,ambiguous


def scan(lang,db,atlas,paths):
    import pyarrow.parquet as pq
    coords,qids,images,ambig=metadata(lang,atlas)
    cnt=0
    for path in paths:
        rows=[]
        archive=pq.ParquetFile(path)
        for batch in archive.iter_batches(batch_size=5000,columns=["id","title","text"]):
            ids,titles,body=batch.columns
            for i,num in enumerate(ids.to_pylist()):
                pid=int(num)
                if pid in ambig or (pid not in coords and pid not in qids):
                    continue
                qid=qids.get(pid)
                pos=coords.get(pid)
                title=titles[i].as_py()
                match=atlas.match(title,qid,pos)
                if not match:
                    continue
                key,method,km=match
                url=f"https://{lang}.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="(),-'")
                hist=f"https://{lang}.wikipedia.org/w/index.php?curid={pid}&action=history"
                rows.append((key,lang,pid,title,qid.decode() if qid else None,url,hist,
                             *(pos or (None,None)),images.get(pid),method,km,body[i].as_py()[:36000]))
        db.executemany("INSERT OR REPLACE INTO pages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",rows)
        db.commit()
        cnt+=len(rows)
        print(path.name,len(rows),"pages",flush=True)
    db.execute("INSERT OR REPLACE INTO complete VALUES(?,?,?,?)",(
        lang,cnt,sha(RAW/f"{lang}.geo_tags.sql.gz"),sha(RAW/f"{lang}.page_props.sql.gz")))
    db.commit()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lang",nargs="*",default=PRIMARY)
    parser.add_argument("--wait",action="store_true")
    args=parser.parse_args()
    db=cache_db()
    atlas=Atlas(db)
    for lang in args.lang:
        if db.execute("SELECT 1 FROM complete WHERE lang=?",(lang,)).fetchone():
            continue
        manifest=RAW/f"{lang}.json"
        for _ in range(180 if args.wait else 1):
            if manifest.exists():
                parts=json.loads(manifest.read_bytes())
                paths=[RAW/f"{lang}.{Path(s['path']).name}" for s in parts]
                if all(p.exists() and p.stat().st_size==s['size'] for p,s in zip(paths,parts)):
                    scan(lang,db,atlas,paths)
                    break
            if args.wait:
                time.sleep(2)
        else:
            print("Not ready:",lang,flush=True)
    db.close()


if __name__=="__main__":
    main()
