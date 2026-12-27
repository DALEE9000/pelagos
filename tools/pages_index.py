"""Spatial tiles, searchable name/field indexes and site pages for a static CDN."""
from pages_export import ROOT,RAW,OUT,BLOCK,COUNT,save,encode
from collections import defaultdict
import sys,sqlite3,math,time,gzip,json
import server
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

def baseline():
    server.factbook.AVAILABLE['factbook']=(RAW/'original.sqlite').as_uri()+'?mode=ro&immutable=1'
    c=server.db()
    for db in ['main','geo','factbook','book_sites']:
        c.execute('PRAGMA '+db+'.mmap_size=3000000000')
    return c

def make(c):
    # Persistent serial numbers are the lookup key in the web reader.
    labels={row['id']:row for row in c.execute('select * from island_meta')}
    names={row['id']:row for row in c.execute('select * from names')}
    routes=defaultdict(dict)
    groups=defaultdict(list)
    points=[None]*(COUNT+1)
    index=[]
    for number,gid,sid,z in c.execute('select id,gid,shape,zmin from pins order by id'):
        if sid is not None:routes[sid%256]['g'+str(sid)]=number
        if gid:routes[gid%256]['n'+str(gid)]=number
        p=server.item(names.get(gid),labels.get(sid),server.matched.get(gid) or server.EDITORIAL_IDS.get(sid))
        a,b=round(p['lat'],6),round(p['lon'],6)
        row=[p['id'],p['name'] if not p['name'].startswith('Unnamed island ') else '',a,b,p['country'],p['kind']=='archipelago',sid,number,int(z),p['area']]
        points[number]=row
        for tier,step in [(0,360),(1,15),(2,3)]:
            if tier==0 and z>5 or tier==1 and z>9:continue
            x=math.floor((b+180)/step)
            y=math.floor((a+90)/step)
            groups[tier,x if tier else 0,y if tier else 0].append(row)
    print('points complete',len(groups),flush=True)
    for k,d in routes.items():save(OUT/f'lookup/{k}.bin',d)
    for sid,zone,area,name,km in c.execute('select * from catalog order by shape'):
        number=routes[sid%256]['g'+str(sid)]
        p=points[number]
        index.append([sid,zone,area,round(km,3),p[0],p[1],bool(name),p[4]])
    save(OUT/'survey.bin',index,3)
    save(OUT/'zones.bin',server.zones())
    del index,labels,names
    coords=np.radians([(q[2],q[3]) for q in points[1:]])
    lat,lon=coords.T
    coords=np.column_stack([np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)])
    tree=cKDTree(coords)
    for i in range(0,COUNT,3072):
        dist,idx=tree.query(coords[i:i+3072],k=9,workers=2)
        km=12742.018*np.arcsin(dist/2)
        grouped=[]
        for j in range(len(idx)):
            nearby=[]
            for n,d in zip(idx[j],km[j]):
                if d<.01 or points[n+1][0]==points[i+j+1][0]:continue
                p=points[n+1]
                nearby.append([p[0],p[1],p[4],round(float(d),3)])
                if len(nearby)==6:break
            grouped.append(nearby)
        for off in range(0,len(grouped),BLOCK):save(OUT/f'near/{(i+off)//BLOCK}.bin',grouped[off:off+BLOCK],3)
    print('neighbors complete',flush=True)
    shapes={}
    manifest=[]
    for (tier,x,y),pack in sorted(groups.items()):
        code=f'{tier}-{x}-{y}'
        manifest.append(code)
        pack.sort(key=lambda q:(q[8],not q[1],-(q[9] or 0)))
        save(OUT/f'map/{code}.bin',pack)
    save(OUT/'tiles.bin',manifest)
    # Separate outline tiles. No shoreline traffic until someone zooms to a coast.
    for (tier,x,y),pack in groups.items():
        if tier!=2:continue
        sh={}
        for p in pack:
            if p[6] is None:continue
            g=server.outline(c,p[6])
            if g:
                # The accurate preview remains on each card. The overview
                # polygon only needs enough vertices to draw and hit-test it.
                polygons=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
                rings=[]
                for poly in polygons:
                    ring=poly[0]
                    stride=max(1,len(ring)//100)
                    rings.append([ring[::stride]+([ring[-1]] if (len(ring)-1)%stride else [])])
                sh[p[6]]=encode(dict(type='MultiPolygon',coordinates=rings))
        if sh:save(OUT/f'coast/{x}-{y}.bin',sh)
    print('tiles complete',flush=True)
def sites(c):
    by=defaultdict(dict)
    for sid,name,gid,lat,lon,pop,category,label in c.execute('select shape,name,gid,lat,lon,pop,category,label from sites join site_types using(code) where shape is not null order by rank desc,gid'):
        by[sid%512].setdefault(sid,[]).append([name,gid,lat,lon,pop,category,label])
    for shard,items in by.items():save(OUT/f'sites/{shard}.bin',items)
    print('site directories complete',flush=True)
if __name__=='__main__':
    c=baseline()
    make(c)
    sites(c)
    c.close()
