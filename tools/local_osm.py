"""Summarize community-mapped evidence on island outlines. The derivative is licensed ODbL 1.0."""
from pathlib import Path
import sys,sqlite3,gzip,json,time
from collections import defaultdict,Counter
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'raw/local'
sys.path[:0]=[str(RAW/'lib'),str(ROOT/'raw/geo/lib')]
import osmium as o
import numpy as np
import shapely as sh

def water(file):
    # Assemble unfragmented islands in lakes from polygon interior rings.
    tags=o.filter.TagFilter(('natural','water'),('natural','coastline'),('place','island'),('place','islet'))
    t=time.time()
    factory=o.geom.WKBFactory()
    count=0
    db=sqlite3.connect(RAW/(file+'_water.db'))
    db.executescript('DROP TABLE IF EXISTS water;CREATE TABLE water(id INTEGER,name TEXT,wkb BLOB);')
    fp=o.FileProcessor(RAW/(file+'.osm.pbf')).with_locations('sparse_mem_array').with_areas(tags).with_filter(o.filter.EntityFilter(o.osm.AREA)).with_filter(tags)
    for obj in fp:
        try:g=sh.from_wkb(factory.create_multipolygon(obj))
        except (RuntimeError,ValueError,sh.errors.GEOSException):continue
        direct=obj.tags.get('place') in ('island','islet') or obj.tags.get('natural')=='coastline'
        for part in g.geoms:
            if direct:
                db.execute('INSERT INTO water VALUES(?,?,?)',(obj.id,obj.tags.get('name'),part.wkb))
                count+=1
            else:
                for ring in part.interiors:
                    db.execute('INSERT INTO water VALUES(?,?,?)',(obj.id,None,sh.Polygon(ring).wkb))
                    count+=1
    db.commit()
    print('Water polygons',count,time.time()-t)
    db.close()
if __name__=='__main__' and sys.argv[1]=='water':water(sys.argv[2])

def join(file,territories):
    src=sqlite3.connect(RAW/(file+'_water.db'))
    db=sqlite3.connect(RAW/(file+'_join.db'))
    db.executescript('DROP TABLE IF EXISTS outlines;CREATE TABLE outlines(place TEXT PRIMARY KEY,osm INTEGER,wkb BLOB)')
    rows=sqlite3.connect(ROOT/'data/names2.sqlite')
    rows.execute('ATTACH DATABASE ? AS x',(str(ROOT/'data/links2.sqlite'),))
    rows.execute('ATTACH DATABASE ? AS b',(str(RAW/'original.sqlite'),))
    names=[('n'+str(n),lon,lat) for n,cc,lon,lat in rows.execute("""SELECT n.id,n.cc,n.lon,n.lat FROM names n JOIN b.entries b ON b.key='n'||n.id LEFT JOIN x.links l ON l.gid=n.id
       WHERE n.code NOT IN ('ISLS','ISLX') AND l.gid IS NULL""") if cc in territories]
    points=sh.points([(x,y) for k,x,y in names])
    tree=sh.STRtree(points)
    chosen={}
    cur=src.execute('SELECT osm.id,osm.wkb FROM water osm')
    while batch:=cur.fetchmany(5000):
        shape=sh.from_wkb([w for oid,w in batch])
        # Reject fragments and very large rings to avoid mainland or country
        # sections. Keep only single-pin matches on a valid piece of land.
        good=(sh.area(shape)>.00000012)&(sh.area(shape)<.05)&sh.is_valid(shape)
        ii,jj=tree.query(shape,predicate='contains')
        totals=Counter(ii)
        for i,j in zip(ii,jj):
            if not good[i] or totals[i]>1:continue
            oid,blob=batch[i]
            key=names[j][0]
            if key not in chosen or shape[i].area<chosen[key][0]:
                chosen[key]=(shape[i].area,oid,blob)
    db.executemany('INSERT INTO outlines VALUES(?,?,?)',((k,o,w) for k,(_,o,w) in chosen.items()))
    db.commit()
    print(len(names),len(chosen),flush=True)
    db.close()
if __name__=='__main__' and sys.argv[1]=='join':join(sys.argv[2],sys.argv[3:])

# OSM categories describe mapped functions only. No resident estimates are derived.
GROUPS={
 'Homes':dict(building='house residential apartments detached semidetached_house terrace bungalow dormitory'),
 'Cabins':dict(building='cabin summer_cottage cottage chalet'),
 'Farm buildings':dict(building='farm farm_auxiliary barn cowshed greenhouse stable sty livestock'),
 'Fishing':dict(industrial='fish_processing',craft='fishing fishery',seamark='fish_farm',harbour='fishing',building='fisherman'),
 'Aquaculture':dict(landuse='aquaculture',man_made='fish_farm',natural='fishpond'),
 'Farms':dict(landuse='farmland farmyard orchard vineyard plant_nursery greenhouse_horticulture',place='farm'),
 'Workshops':dict(craft='boatbuilder shipyard carpenter brewery sawmill pottery metal_construction',industrial='shipyard factory sawmill',man_made='works',building='industrial factory warehouse'),
 'Mining':dict(landuse='quarry',man_made='mineshaft adit'),
 'Lodging':dict(tourism='guest_house hostel hotel resort holiday_village motel apartment chalet camp_site caravan_site'),
 'Food & drink':dict(amenity='cafe restaurant pub bar fast_food'),
 'Shops':dict(shop='convenience supermarket general bakery fishmonger'),
 'Schools':dict(amenity='school kindergarten university college'),
 'Faith':dict(amenity='place_of_worship monastery',building='church mosque temple chapel shrine cathedral'),
 'Harbors':dict(leisure='marina',harbour='yes',amenity='ferry_terminal',industrial='port'),
 'Beacons':dict(man_made='lighthouse'),
 'Heritage':dict(historic='archaeological_site wreck ruins castle fort memorial monument manor tomb bunker beacon church'),
 'Museums':dict(tourism='museum'),
 'Saunas':dict(amenity='sauna',leisure='sauna',building='sauna'),
 'Buildings':dict(building='yes'),
}
TAG={(k,v):cat for cat,groups in GROUPS.items() for k,words in groups.items() for v in words.split()}
def landmarks(file,territories,typed=False):
    start=time.time()
    db=sqlite3.connect(RAW/(file+('_typed_sites.db' if typed else '_sites.db')))
    db.executescript('DROP TABLE IF EXISTS usage;CREATE TABLE usage(place TEXT,category TEXT,amount INTEGER,name TEXT,ref TEXT,outline TEXT,PRIMARY KEY(place,category));')
    c=sqlite3.connect(ROOT/'data/geo.sqlite')
    c.execute('ATTACH DATABASE ? AS l',(str(ROOT/'data/links2.sqlite'),))
    c.execute('ATTACH DATABASE ? AS b',(str(RAW/'original.sqlite'),))
    keys=[];geoms=[];outlines=[]
    for sid,lon,lat,iso,gid in c.execute('SELECT g.id,lon,lat,iso,l.gid FROM island_meta g LEFT JOIN links l on l.shape=g.id WHERE g.area BETWEEN .0009 AND 5000 AND (l.gid IS NOT NULL OR name IS NOT NULL)'):
        if iso not in territories:continue
        k='n'+str(gid) if gid else 'g'+str(sid)
        if not c.execute('SELECT 1 FROM entries WHERE key=?',(k,)).fetchone():continue
        w=gzip.decompress(c.execute('SELECT geometry FROM shapes WHERE id=?',(sid,)).fetchone()[0])
        keys.append(k);geoms.append(sh.from_geojson(w));outlines.append('USGS')
    inland=RAW/(file+'_join.db')
    if inland.exists():
        for k,oid,w in sqlite3.connect(inland).execute('SELECT * FROM outlines'):
            keys.append(k);geoms.append(sh.from_wkb(w));outlines.append(('relation/' if oid%2 else 'way/')+str(oid//2))
    shapes=np.array(geoms)
    print(file,len(shapes),'shapes loaded',time.time()-start,flush=True)
    sh.prepare(shapes)
    tree=sh.STRtree(shapes)
    samples=[]
    counts=Counter()
    best={}
    def flush():
        if not samples:return
        pts=sh.points([(r[0],r[1]) for r in samples])
        i,j=tree.query(pts)
        mask=sh.contains(shapes[j],pts[i])
        hits=Counter(i[mask])
        for a,b in zip(i[mask],j[mask]):
            if hits[a]!=1:continue
            _,_,cat,name,ref,coords=samples[a]
            if coords and not sh.contains(shapes[b],sh.LineString(coords)):continue
            pair=(b,cat)
            counts[pair]+=1
            if pair not in best or (name and not best[pair][0]):best[pair]=(name,ref)
        samples.clear()
    # In very dense urban extracts the typed pass omits unclassified buildings.
    selected=[pair for pair,cat in TAG.items() if not typed or cat!='Buildings']
    fp=o.FileProcessor(RAW/(file+'.osm.pbf')).with_locations('sparse_mem_array').with_filter(o.filter.TagFilter(*selected))
    total=0
    for obj in fp:
        if obj.is_relation():continue
        coords=None
        try:
            if obj.is_node():
                x,y=obj.location.lon,obj.location.lat
            elif obj.is_closed() and 4<=len(obj.nodes)<=700:
                coords=[(v.lon,v.lat) for v in obj.nodes]
                x,y=coords[0]
            else:continue
        except (RuntimeError,ValueError,o.InvalidLocationError):continue
        t=obj.tags
        if t.get('abandoned')=='yes' or t.get('disused')=='yes' or t.get('demolished')=='yes':continue
        cat=next((TAG[(a,t.get(a))] for a in ('historic','tourism','industrial','craft','landuse','man_made','place','amenity','harbour','shop','natural','leisure','building') if (a,t.get(a)) in TAG),None)
        if not cat:continue
        private=cat in ('Homes','Cabins','Buildings','Saunas','Farm buildings','Farms')
        name=(t.get('name') or t.get('name:en') or '') if not private else ''
        ref='' if private else ('node/' if obj.is_node() else 'way/')+str(obj.id)
        samples.append((x,y,cat,name[:120],ref,coords))
        total+=1
        if total%20000==0:flush()
        if total%1000000==0:print(total,len(counts),time.time()-start,flush=True)
    flush()
    db.executemany('INSERT INTO usage VALUES(?,?,?,?,?,?)',((keys[b],cat,count,*best[(b,cat)],outlines[b]) for (b,cat),count in counts.items()))
    db.commit()
    print(file,'input',total,'entries',db.execute('SELECT count(distinct place) FROM usage').fetchone(),list(db.execute('SELECT category,count(*) FROM usage GROUP BY category')),time.time()-start,flush=True)
    db.close()
if __name__=='__main__' and sys.argv[1]=='sites':landmarks(sys.argv[2],sys.argv[3:])
if __name__=='__main__' and sys.argv[1]=='typed':landmarks(sys.argv[2],sys.argv[3:],True)
