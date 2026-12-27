"""Match Commons camera and subject coordinates against full island polygons."""
import collections
import gzip
import math
from pathlib import Path
import re
import sqlite3
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'raw'/'local_media'
RAW.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'raw'/'geo'/'lib'))
import numpy as np
import shapely as sh

GEOTAGS='https://dumps.wikimedia.org/commonswiki/latest/commonswiki-latest-geo_tags.sql.gz'
TAG=re.compile(rb"\([0-9]+,([0-9]+),'earth',[01],(-?[0-9.]+),(-?[0-9.]+),(?:[0-9]+|NULL),'(camera|object)',")
START=time.monotonic()


def announce(*args):
    print(round(time.monotonic()-START,1),'s',*args,flush=True)


def db_read(*databases):
    db=sqlite3.connect(':memory:',uri=True)
    for schema in databases:
        db.execute('ATTACH DATABASE ? AS '+schema,((ROOT/'data'/(schema+'.sqlite')).as_uri()+'?mode=ro',))
    return db


def inventory():
    db=db_read('factbook','links2','geo','book_media')
    if __package__:
        from .local_media_fetch import existing
    else:
        from local_media_fetch import existing
    _,covered=existing()
    records=list(db.execute("""
        SELECT g.id,e.key,e.name,g.area,r.west,r.south,r.east,r.north,e.rich
        FROM island_meta g JOIN idx r ON g.id=r.id
        LEFT JOIN links l ON l.shape=g.id
        JOIN entries e ON e.key=coalesce('n'||l.gid,'g'||g.id)
        WHERE g.area BETWEEN 0.002 AND 500
          AND e.kind IN ('island','islet')
          AND NOT EXISTS (SELECT 1 FROM media m WHERE m.gid=l.gid)
    """))
    db.close()
    records=[r for r in records if r[1] not in covered]
    announce('Usable unillustrated island boundaries',len(records))
    return records


def coordinate_batches(path):
    with gzip.open(path,'rb') as src:
        while True:
            block=src.read(16*1024**2)
            if not block:
                break
            block+=src.readline()
            rows=TAG.findall(block)
            if not rows:
                continue
            pages,lats,lons,types=zip(*rows)
            del rows
            yield pages,np.array(lats,dtype=np.float64),np.array(lons,dtype=np.float64),types


def shortlist(rows):
    rectangles=np.array([row[4:8] for row in rows],dtype=float)
    tree=sh.STRtree(sh.box(*rectangles.T))
    matches=collections.defaultdict(list)
    total=0
    for j,(pages,lat,lon,tag) in enumerate(coordinate_batches(RAW/'geotags.sql.gz')):
        i,k=tree.query(sh.points(lon,lat))
        for slot,index in zip(i,k):
            page=int(pages[slot])
            # Deterministic low-memory sampling. Keep subject and camera tags separate.
            mode=tag[slot].decode('ascii')
            records=matches[(int(index),mode)]
            records.append(((page*2654435761)%4294967296,page,float(lat[slot]),float(lon[slot])))
            if len(records)>=80:
                records.sort()
                del records[40:]
        total+=len(pages)
        if j%40==0:
            announce('Scanned',total,'coordinate tags, hit',len(matches),'island and tag combinations')
    announce('Finished scanning',total,'tags')
    return matches


def interior(rows,matches):
    src=db_read('geo')
    out=sqlite3.connect(RAW/'candidates.sqlite')
    out.executescript("""
      DROP TABLE IF EXISTS candidates;
      CREATE TABLE candidates (key TEXT, shape INTEGER, name TEXT, area REAL,
          page INTEGER, type TEXT, lat REAL, lon REAL, buffer_m REAL, rich INTEGER,
          PRIMARY KEY (key,page,type));
      CREATE INDEX image_page ON candidates(page);
    """)
    checked=0
    for idx in sorted({k[0] for k in matches},key=lambda idx:rows[idx][0]):
        sid,key,name,area,_,_,_,_,rich=rows[idx]
        raw=src.execute('SELECT geometry FROM shapes WHERE id=?',(sid,)).fetchone()[0]
        polygon=sh.from_geojson(gzip.decompress(raw))
        sh.prepare(polygon)
        for mode in ('object','camera'):
            candidates=matches.get((idx,mode))
            if not candidates:
                continue
            pts=sh.points([(lon,lat) for _,page,lat,lon in candidates])
            inside=np.flatnonzero(sh.contains_properly(polygon,pts))
            if not len(inside):
                continue
            distances=sh.distance(sh.boundary(polygon),pts[inside])*111000
            for pos,dist in zip(inside,distances):
                _,page,lat,lon=candidates[pos]
                # A conservative margin for point accuracy and coastline generalization.
                clearance=dist*math.cos(math.radians(lat))
                if clearance < (4 if mode=='object' else 12):
                    continue
                out.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?,?,?,?,?,?,?)',
                            (key,sid,name,area,page,mode,lat,lon,clearance,rich))
        checked+=1
        if checked%1000==0:
            out.commit()
            announce('Polygons checked',checked)
    out.commit()
    announce('Confirmed interiors',list(out.execute(
        'SELECT type,count(*),count(distinct key) FROM candidates GROUP BY type')))
    announce('New place candidates',out.execute('SELECT count(distinct key) FROM candidates').fetchone()[0])
    src.close()
    out.close()


if __name__=='__main__':
    path=RAW/'geotags.sql.gz'
    if not path.exists():
        from urllib.request import Request,urlopen
        import shutil
        req=Request(GEOTAGS,headers={'User-Agent':'Pelagos/1.0 (local island reference; via https://openai.com/codex/)'})
        part=path.with_suffix('.partial')
        with urlopen(req,timeout=120) as source,part.open('wb') as sink:
            shutil.copyfileobj(source,sink,1024*1024)
        part.replace(path)
    records=inventory()
    hits=shortlist(records)
    interior(records,hits)
