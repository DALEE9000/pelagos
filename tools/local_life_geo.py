"""Spatial joins for the Nordic heritage registers. See data/local_life.md."""
from __future__ import annotations
from pathlib import Path
import gzip
import csv
import html
import json
import re
import sqlite3
import struct
import sys
import zipfile
from itertools import islice

base=Path(__file__).resolve().parents[1]
raw=base/'raw/local_life'
sys.path[:0]=[str(raw/'lib'),str(base/'raw/geo/lib')]
import numpy as np
import shapely as shp
import pyproj

def shapes(isos,crs):
    """Project complete shorelines once. Omit sub-pixel features and invalid polygons."""
    db=sqlite3.connect((base/'data/geo.sqlite').as_uri()+'?mode=ro',uri=True)
    itr=db.execute('SELECT id,geometry FROM island_meta JOIN shapes USING(id) WHERE iso IN ('+','.join('?'*len(isos))+') AND area>=0.0009',isos)
    tx=pyproj.Transformer.from_crs(4326,crs,always_xy=True)
    ids=[]; shapes=[]
    while rows:=list(islice(itr,1000)):
        polygons=shp.from_geojson([gzip.decompress(b) for _,b in rows])
        polygons=shp.transform(polygons,tx.transform,interleaved=False)
        valid=shp.is_valid(polygons)
        ids.extend(np.array([i for i,_ in rows])[valid])
        shapes.extend(polygons[valid])
    db.close()
    polys=np.array(shapes)
    shp.prepare(polys)
    return np.array(ids),polys,shp.STRtree(polys)

def inland():
    """Provisional OSM matches for markers outside the global shoreline index."""
    db=sqlite3.connect((base/'raw/local/finland_join.db').as_uri()+'?mode=ro',uri=True)
    db.execute('ATTACH DATABASE ? AS x',((base/'data/links2.sqlite').as_uri()+'?mode=ro',))
    db.execute('ATTACH DATABASE ? AS g',((base/'data/geo.sqlite').as_uri()+'?mode=ro',))
    db.execute('ATTACH DATABASE ? AS n',((base/'data/names2.sqlite').as_uri()+'?mode=ro',))
    tx=pyproj.Transformer.from_crs(4326,3067,always_xy=True)
    data=db.execute("""SELECT n.id,o.wkb,n.lon,n.lat FROM outlines o JOIN names n ON n.id=cast(substr(o.place,2) as integer)
                        LEFT JOIN links x ON x.gid=n.id WHERE x.gid IS NULL AND n.cc='FI'""").fetchall()
    ids,wkbs,x,y=zip(*data)
    polys=shp.from_wkb(wkbs)
    ok=shp.is_valid(polys)&shp.contains_xy(polys,x,y)
    polys=shp.transform(polys[ok],tx.transform,interleaved=False)
    ids=np.array(ids)[ok]
    # Avoid duplicate or overlapping coastal candidates by excluding *any*
    # overlap with a mapped Finnish USGS island, even one without a name link.
    _,_,coast=shapes(('FIN',),3067)
    ok=shp.is_valid(polys)
    ok[coast.query(polys,predicate='intersects')[0]]=False
    polys=polys[ok]
    shp.prepare(polys)
    return ids[ok],polys,shp.STRtree(polys)

def match(shore, source, dest):
    """Accept only when the whole source extent + tolerance lies within a single ring."""
    gids,polys,index=shore
    it=iter(source)
    raw_count=matches=0
    with (raw/dest).open('w',encoding='utf8') as f:
        while batch:=list(islice(it,25000)):
            raw_count+=len(batch)
            boxes,props=zip(*batch)
            boxes=shp.box(*np.asarray(boxes).T)
            pos,idx=index.query(boxes)
            mask=shp.contains_properly(polys[idx],boxes[pos])
            pos,idx=pos[mask],idx[mask]
            unique=np.bincount(pos)[pos]==1
            for i,j in zip(pos[unique],idx[unique]):
                f.write(json.dumps([int(gids[j]),*props[i]],ensure_ascii=False)+'\n')
            matches+=np.count_nonzero(unique)
    print(dest, matches, 'of', raw_count,flush=True)

def finland():
    name='arkeologiset_kohteet_piste_t'
    with zipfile.ZipFile(raw/'tutkija.zip') as z:
        path=z.extract(name+'.gpkg',raw)
    c=sqlite3.connect(path)
    for x,y,precision,record,name,kind,sub,era,url in c.execute(f'''SELECT x,y,paikannustarkkuus,mjtunnus,kohdenimi,tyyppi,alatyyppi,ajoitus,url FROM {name}
         WHERE Laji IN ('kiinteä muinaisjäännös','muu kulttuuriperintökohde') AND lower(vedenalainen)='e' AND tyyppi IS NOT NULL AND url IS NOT NULL'''):
        tol={None:15,'Tarkka (< 10 m)':10,'Ohjeellinen (10 - 100 m)':100}.get(precision)
        if not tol or not (x and y): continue
        yield (x-tol,y-tol,x+tol,y+tol),(record,name,kind,sub,era,url)
    c.close()

def members(filename):
    """Read one feature at a time without materializing several gigabytes of XML."""
    with zipfile.ZipFile(raw/filename) as z:
        with z.open(next(n for n in z.namelist() if n.endswith('.gml'))) as f:
            tail=b''
            while buf:=f.read(1024*1024):
                parts=(tail+buf).split(b'</gml:featureMember>')
                tail=parts.pop()
                yield from parts

tags=re.compile(rb'<app:([^<> ]+)>([^<\r\n]{1,280})</app:\1>')
rings=re.compile(rb'<gml:pos(?:List)?(?: [^>]+)?>([^<]+)<')
def norway():
    for data in members('kultur.zip'):
        if b'<app:Enkeltminne ' not in data:continue
        if b'<gml:PolygonPatch>' not in data and b'<gml:Point ' not in data:continue
        values={k.decode():html.unescape(v.decode()) for k,v in tags.findall(data)}
        if values.get('enkeltminnekategori')=='E-MAR':continue
        if 'linkKulturminnesøk' not in values:continue
        tol=max(float(values.get('nøyaktighet',1500))/100,10.)
        if tol>100:continue
        coords=np.fromstring(b' '.join(rings.findall(data)).decode(),sep=' ').reshape(-1,2)
        if len(coords)==0: continue
        x,y=coords.min(axis=0)-tol
        x1,y1=coords.max(axis=0)+tol
        yield (x,y,x1,y1),[values.get(k) for k in ('kulturminneId','navn','enkeltminneart','opprinneligFunksjon','datering','dateringKvalitet','linkKulturminnesøk','vernetype','enkeltminnekategori')]

def sweden():
    seen=set()
    for f in sorted(raw.glob('swe-*.gpkg')):
        with f.open('rb') as h:
            hdr=h.read(100)
            assert int.from_bytes(hdr[16:18],'big')*int.from_bytes(hdr[28:32],'big')==f.stat().st_size
        db=sqlite3.connect(f.as_uri()+'?mode=ro&immutable=1',uri=True)
        prefix=db.execute("SELECT table_name FROM gpkg_geometry_columns WHERE table_name LIKE '%_lägesosäkerhet' AND srs_id=3006").fetchone()[0].removesuffix('lägesosäkerhet')
        info={}
        for g in ('polygon','linestring','point'):
            for k,s,kind,name,url,town in db.execute(f"""SELECT uuid,lamningsnummer,lamningstyp,lamningsnamn,url,kommun FROM "{prefix+g}"
                WHERE aktualitetstatus='Bekräftad i fält' AND antikvariskbedomning IN ('Fornlämning','Övrig kulturhistorisk lämning')"""):
                info[k]=(s,kind,name,url,town)
        for k,geom in db.execute(f'SELECT lamning_uuid,geometri FROM "{prefix}lägesosäkerhet" WHERE lagesosakerhet_i_meter BETWEEN 1 AND 100'):
            if k not in info or k in seen or not geom:continue
            assert geom[:2]==b'GP' and geom[3]==3
            x1,x2,y1,y2=struct.unpack_from('<4d',geom,8)
            seen.add(k)
            yield (x1-5,y1-5,x2+5,y2+5),info[k]
        db.close()

def ireland():
    csv.field_size_limit(10_000_000)
    with (raw/'smr.csv').open('r',encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if not r['ITM_E'] or not r['ITM_N'] or not r['WEBSITE_LINK']:continue
            x,y=float(r['ITM_E']),float(r['ITM_N'])
            yield (x-20,y-20,x+20,y+20),[r[k] for k in ('SMRS','MONUMENT_CLASS','TOWNLAND','COUNTY','WEBSITE_LINK')]

if __name__=='__main__':
    if 'no' in sys.argv:
        match(shapes(('NOR','SJM'),25833),norway(),'no.jsonl')
    if 'fi' in sys.argv:
        match(shapes(('FIN',),3067),finland(),'fi.jsonl')
    if 'se' in sys.argv:
        match(shapes(('SWE',),3006),sweden(),'se.jsonl')
    if 'inland' in sys.argv:
        match(inland(),finland(),'inland.jsonl')
    if 'ie' in sys.argv:
        match(shapes(('IRL',),2157),ireland(),'ie.jsonl')
