"""Match individual island points and shorelines, then build a multi-scale pin index."""
from pathlib import Path
import gzip, math, sys, unicodedata, re, sqlite3, time
import argparse
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'raw'/'geo'/'lib'))
import shapely as sh
import numpy as np

def normal(x):
    s=''.join(k for k in unicodedata.normalize('NFKD',x.casefold()) if not unicodedata.combining(k))
    return ''.join(t for t in re.findall(r'[^\W_]+',s) if t not in {'island','islet','isle','ile','isla','ilha','pulau','ostrov','de','la','the'})

def build(c):
    c.executescript("""
        PRAGMA journal_mode=off;
        PRAGMA synchronous=off;
        PRAGMA temp_store=memory;
        CREATE TABLE links (shape INTEGER PRIMARY KEY, gid INTEGER UNIQUE, method TEXT);
        CREATE VIRTUAL TABLE pins USING rtree(id,west,east,south,north,zmin,zmax,+gid,+shape,+priority);
    """)
    points=c.execute("""SELECT n.id,n.lon,n.lat,n.name,n.ascii,n.aliases,t.iso3
        FROM names n LEFT JOIN territories t ON t.cc=n.cc
        WHERE n.code NOT IN ('ISLS','ISLX','ATOL')""").fetchall()
    xy=np.array([r[1:3] for r in points])
    tree=sh.STRtree(sh.points(xy))
    candidates=[]
    start=time.monotonic()
    count=0
    scans=c.execute("""SELECT m.id,m.name,m.iso,m.lon,m.lat,m.area,r.west,r.south,r.east,r.north
        FROM geo.island_meta m CROSS JOIN geo.idx r ON m.id=r.id ORDER BY m.id""")
    while rows:=scans.fetchmany(5000):
        count+=len(rows)
        print(count,round(time.monotonic()-start,1),len(candidates),flush=True)
        b=np.array([row[6:] for row in rows])
        boxes=sh.box(b[:,0]-.008,b[:,1]-.006,b[:,2]+.008,b[:,3]+.006)
        pairs=tree.query(boxes)
        for i,indices in grouped(pairs):
            sid,name,iso,lon,lat,area,w,s,e,n=rows[i]
            if not area: continue
            title=normal(name) if name else ''
            poly=None
            for j in indices:
                gid,x,y,tag,asc,aliases,cc=points[j]
                if cc and iso and cc!=iso:continue
                same=title and (title==normal(tag) or title==normal(asc or '') or
                      any(normal(a)==title for a in aliases.split(',') if a))
                if name and not same:continue
                if not same and (not (w<=x<=e and s<=y<=n) or area>10000):continue
                if same and area>500 and w<x<e and s<y<n:
                    # Large shapes are stored separately. Only test name-compatible
                    # locations against a simplified outline.
                    if poly is None:
                        data=c.execute("SELECT coalesce(preview,geometry) FROM geo.shapes WHERE id=?",(sid,)).fetchone()[0]
                        poly=sh.from_geojson(gzip.decompress(data))
                if poly is None:
                    data=c.execute("SELECT geometry FROM geo.shapes WHERE id=?",(sid,)).fetchone()[0]
                    poly=sh.from_geojson(gzip.decompress(data))
                inside=sh.contains_xy(poly,x,y)
                # For recorded names that agree, allow small offsets from the survey
                # coastline (gazetteer coordinates are sometimes rounded to arc-minutes).
                if not inside and not (same and sh.distance(poly,tree.geometries[j])<.006): continue
                method='name & interior' if same and inside else 'name & proximity' if same else 'interior'
                offset=math.hypot((x-lon)*math.cos(math.radians(y)),y-lat)
                candidates.append((0 if same and inside else 1 if same else 2,offset,sid,gid,method))
    shapes=set()
    gids=set()
    counts=Counter(sid for _,_,sid,_,_ in candidates)
    for score,_,sid,gid,method in sorted(candidates):
        if gid in gids or sid in shapes or (score==2 and counts[sid]>1):continue
        c.execute('INSERT INTO links VALUES(?,?,?)',(sid,gid,method))
        shapes.add(sid)
        gids.add(gid)
    print('Links:',c.execute('select method,count(*) from links group by method').fetchall(),flush=True)
    ranked=[]
    for sid,gid,lon,lat,area,name in c.execute('''SELECT m.id,l.gid,m.lon,m.lat,m.area,m.name
            FROM geo.island_meta m LEFT JOIN links l ON l.shape=m.id'''):
        weight=(100 if name or gid else 0)+math.log10(max(area or 0,1e-7))*6+(2 if gid else 0)
        ranked.append((weight,sid,gid,lon,lat))
    for gid,lon,lat,kind,wiki in c.execute("SELECT id,lon,lat,code,wiki IS NOT NULL FROM names"):
        if gid not in gids: ranked.append((80+wiki*21+(10 if kind in ('ISLS','ATOL') else 0),None,gid,lon,lat))
    ranked.sort(reverse=True,key=lambda x:x[0])
    def rows():
        occupied=set()
        for pk,(weight,sid,gid,x,y) in enumerate(ranked,1):
            for z in range(3,14):
                step=100/(1<<z)
                cell=(z,math.floor((x+180)/step),math.floor((y+90)/step))
                if cell not in occupied:
                    occupied.add(cell)
                    break
            yield (pk,x,x,y,y,z,z,gid,sid,round(weight,2))
    c.executemany("INSERT INTO pins VALUES(?,?,?,?,?,?,?,?,?,?)",rows())
    c.commit()
    print('Worldwide pins:',len(ranked),flush=True)

def grouped(pairs):
    unique,offsets=np.unique(pairs[0],return_index=True)
    for i,lo,hi in zip(unique,offsets,np.r_[offsets[1:],len(pairs[0])]):
        yield i,pairs[1,lo:hi]

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--names',default='names')
    ap.add_argument('--output',default='links')
    a=ap.parse_args()
    db=ROOT/'data'
    output=db/(a.output+'.sqlite')
    tmp=output.with_suffix('.building')
    tmp.unlink(missing_ok=True)
    conn=sqlite3.connect(tmp,uri=True)
    for s,n in [('geo','geo'),('gaz',a.names)]:
        conn.execute(f'ATTACH DATABASE ? AS {s}',((db/(n+'.sqlite')).as_uri()+'?mode=ro&immutable=1',))
    build(conn)
    conn.close()
    tmp.replace(output)
