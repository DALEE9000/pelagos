"""Find Commons subject and camera coordinates close to unillustrated island pins."""
import collections
import csv
import math
from pathlib import Path
import sqlite3

if __package__:
    from .local_media_geo import announce, coordinate_batches, np, sh
    from .local_media_fetch import DATA, db_ro, existing
else:
    from local_media_geo import announce, coordinate_batches, np, sh
    from local_media_fetch import DATA, db_ro, existing

RAW=DATA.parent/'raw'/'deep_media'
RAW.mkdir(parents=True,exist_ok=True)
BASELINE=RAW.parent/'deep'
BOOK=DATA/'deep_media.sqlite'
ASSETS=DATA.parent/'public'/'deep-media'
COMPLETE={'Administrative location only','Regional context only'}


def inputs():
    known,places=existing()
    local=db_ro(DATA/'local_media.sqlite')
    for key,page in local.execute('SELECT key,commons_id FROM media'):
        known.add(page)
        places.add(key)
    local.close()
    previous=BASELINE/'original.sqlite'
    prior=db_ro(previous if previous.exists() else DATA/'factbook.sqlite')
    places.update(key for key, in prior.execute("SELECT key FROM entries WHERE photos=1 OR image IS NOT NULL"))
    prior.close()
    coverage=BASELINE/'coverage.csv'
    atlas=[]
    with (coverage if coverage.exists() else DATA/'coverage.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['addition'] in COMPLETE:
                atlas.append(dict(key=r['key'],name=r['name'],country=r['country'],
                                  lat=float(r['latitude']),lon=float(r['longitude'])))
    assert len(atlas)==109436,len(atlas)
    return [r for r in atlas if r['key'] not in places],known


def distance(lat,lon,y,x):
    dy=math.radians(lat-y)
    dx=math.radians(lon-x)
    h=math.sin(dy/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(y))*math.sin(dx/2)**2
    return 12742018*math.asin(min(1.0,math.sqrt(h)))


def collect():
    atlas,known=inputs()
    boxes=[]
    ids=[]
    for i,r in enumerate(atlas):
        lat,lon=r['lat'],r['lon']
        dy=850/110000
        dx=dy/max(.001,math.cos(math.radians(min(89.99,abs(lat)+dy))))
        for x in (lon,lon+360,lon-360):
            if x-dx>180 or x+dx< -180:
                continue
            boxes.append((x-dx,lat-dy,x+dx,lat+dy))
            ids.append(i)
    tree=sh.STRtree(sh.box(*np.array(boxes).T))
    announce('Unillustrated island positions',len(atlas))
    pools=collections.defaultdict(list)
    total=0
    for j,(pages,lat,lon,tags) in enumerate(coordinate_batches(RAW.parent/'local_media'/'geotags.sql.gz')):
        slots,hits=tree.query(sh.points(lon,lat))
        for slot,idx in zip(slots,hits):
            page=int(pages[slot])
            if page in known:
                continue
            i=ids[idx]
            p=atlas[i]
            tag=tags[slot].decode()
            y=float(lat[slot])
            x=float(lon[slot])
            gap=distance(y,x,p['lat'],p['lon'])
            if gap>(850 if tag=='object' else 500):
                continue
            bucket=pools[i,tag]
            bucket.append((gap,page,y,x))
            if len(bucket)>=50:
                bucket.sort()
                del bucket[25:]
        total+=len(pages)
        if j%35==0:
            announce('Checked',total,'tags for',len(pools),'candidate sets')
    out=sqlite3.connect(RAW/'candidates.sqlite')
    out.executescript("""
      DROP TABLE IF EXISTS candidates;
      CREATE TABLE candidates(key TEXT, name TEXT, country TEXT, page INTEGER, type TEXT, lat REAL, lon REAL,
          distance REAL, PRIMARY KEY(key,page,type));
      CREATE INDEX by_page ON candidates(page);
    """)
    for (i,tag),hits in pools.items():
        p=atlas[i]
        for gap,page,y,x in sorted(hits)[:25]:
            out.execute('INSERT OR IGNORE INTO candidates VALUES(?,?,?,?,?,?,?,?)',
                        (p['key'],p['name'],p['country'],page,tag,y,x,gap))
    out.commit()
    announce('Unique nearby places',out.execute('SELECT count(DISTINCT key) FROM candidates').fetchone()[0])
    announce('Candidate sets',list(out.execute('SELECT type,count(*),count(DISTINCT key) FROM candidates GROUP BY type')))
    out.close()


if __name__=='__main__':
    collect()
