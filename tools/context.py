"""Build the hand-browsable index and great-circle distance tables for every pin."""
import csv
from pathlib import Path
import math, sqlite3, zipfile
import numpy as np
from scipy.spatial import cKDTree

base=Path(__file__).resolve().parents[1]
raw=base/'raw'/'atlas'
path=base/'data'
tmp=path/'context.building'
tmp.unlink(missing_ok=True)
c=sqlite3.connect(tmp)
for prefix,name in [('geo','geo'),('xref','links2'),('gaz','names2')]:
    c.execute(f'ATTACH DATABASE ? AS {prefix}',(str(path/(name+'.sqlite')),))
c.executescript("""
    pragma journal_mode=off;
    pragma synchronous=off;
    pragma temp_store=memory;
    create table airports(id text primary key,name text,code text,cc text,lat real,lon real);
    create table towns(id integer primary key,name text,cc text,lat real,lon real);
    create table ranges(pin integer primary key,town integer,km real,airport text,airkm real);
    create table catalog(shape integer primary key, zone text, area real, name text collate nocase, km real);
""")
with zipfile.ZipFile(raw/'cities500.zip') as z,z.open('cities500.txt') as data:
    towns=[(int(r[0]),r[1],r[8],float(r[4]),float(r[5])) for r in (line.decode().split('\t') for line in data)]
with open(raw/'airports.csv',encoding='utf-8-sig') as f:
    ports=[(r['ident'],r['name'],r['iata_code'],r['iso_country'],float(r['latitude_deg']),float(r['longitude_deg']))
        for r in csv.DictReader(f) if r['scheduled_service']=='yes' and r['type'].endswith('_airport')]
print(len(towns),'cities,',len(ports),'airports',flush=True)
c.executemany('insert into towns values(?,?,?,?,?)',towns)
c.executemany('insert into airports values(?,?,?,?,?,?)',ports)

def sphere(rows):
    a,b=np.radians(np.array([r[-2:] for r in rows])).T
    return np.stack([np.cos(a)*np.cos(b),np.cos(a)*np.sin(b),np.sin(a)],axis=1)

tree=cKDTree(sphere(towns))
atree=cKDTree(sphere(ports))
def arc(d):return np.round(12742.018*np.arcsin(np.minimum(1,d/2)),3)
def generate():
    cur=c.execute("""
        SELECT CASE WHEN p.shape IS NULL THEN n.id+1000000000 ELSE p.shape END,
        coalesce(n.lat,g.lat),coalesce(n.lon,g.lon)
        FROM xref.pins p LEFT JOIN names n ON p.gid=n.id
        LEFT JOIN island_meta g ON p.shape=g.id""")
    while rows:=cur.fetchmany(50000):
        points=sphere(rows)
        tdist,tix=tree.query(points)
        adist,aix=atree.query(points)
        for row,ti,tk,ai,ak in zip(rows,tix,arc(tdist),aix,arc(adist)):
            yield row[0],towns[ti][0],float(tk),ports[ai][0],float(ak)
c.executemany('INSERT INTO ranges VALUES(?,?,?,?,?)',generate())
c.executescript("""
    INSERT INTO catalog
    SELECT g.id,coalesce(g.iso,case when g.country IS NOT NULL then 'MULTI'
            when g.lat < -60 then 'ATA' else 'OTHER' end),
        g.area,coalesce(n.name,g.name),r.km
    FROM island_meta g JOIN ranges r ON g.id=r.pin
    LEFT JOIN links l ON l.shape=g.id LEFT JOIN names n ON n.id=l.gid;
    UPDATE catalog SET name=trim(replace(replace(replace(name,'©','ı'),'«','ğ'),'¶','ş'),' ()')
        WHERE zone='TUR' AND name GLOB '*[©«¶]*';
    CREATE INDEX by_size ON catalog(area);
    CREATE INDEX by_zone_size ON catalog(zone, area);
    CREATE INDEX by_name ON catalog(name,shape);
    CREATE INDEX by_zone_name ON catalog(zone,name,shape);
    CREATE INDEX by_km ON catalog(km);
    CREATE INDEX by_zone_km ON catalog(zone,km);
    ANALYZE;
""")
for table in ('ranges','catalog'):
    print(table,c.execute(f'SELECT count(*) FROM {table}').fetchone(),flush=True)
assert c.execute('pragma main.quick_check').fetchone()[0]=='ok'
c.close()
tmp.replace(path/'context.sqlite')
