"""Compute local spatial evidence for the frozen baseline gaps."""
from pathlib import Path
import sys,csv,gzip,json,io,sqlite3
from collections import defaultdict

base=Path(__file__).resolve().parents[1]
raw=base/'raw/deep_life'
sys.path[:0]=[str(base/'raw/local_life/lib'),str(base/'raw/geo/lib'),str(base/'raw/local/lib')]
import numpy as np
from scipy.spatial import cKDTree
import pyproj
import shapely as sh
from local_life_geo import norway,sweden,finland,ireland,members,tags,rings

GAPS={'Administrative location only','Regional context only'}
regions={'no':('Norway',25833),'fi':('Finland',3067),'se':('Sweden',3006),'ie':('Ireland',2157),'gb':('United Kingdom',27700)}
geod=pyproj.Geod(ellps='WGS84')

def candidates():
    with (raw.parent/'deep/coverage.csv').open(encoding='utf-8-sig') as f:
        rows=[row for row in csv.DictReader(f) if row['addition'] in GAPS]
    assert len(rows)==109436
    return rows

def source_files():
    import local_life_geo
    def extras():
        before=local_life_geo.raw
        try:
            local_life_geo.raw=raw
            yield from sweden()
        finally:
            local_life_geo.raw=before
    for key,source in [('no',norway),('se',sweden),('fi',finland),('ie',ireland),('extra',extras),('fimar',finland_wrecks),('nomar',norway_wrecks),('gb',scotland)]:
        path=raw/(key+'.jsonl.gz')
        if path.exists():continue
        with gzip.open(path.with_suffix('.part'),'wt',encoding='utf8',compresslevel=3) as f:
            for row in source(): f.write(json.dumps(row,ensure_ascii=False)+'\n')
        path.with_suffix('.part').replace(path)

def scotland():
    import pyogrio
    for name,layer in [('sm','Scheduled_Monuments'),('lb','Listed_Buildings')]:
        src='/vsizip/'+(raw/f'scot-{name}.zip').as_posix()
        meta,_,wkb,fields=pyogrio.raw.read(src,layer=layer)
        assert meta['crs']=='EPSG:27700'
        bounds=sh.bounds(sh.from_wkb(wkb))+np.array([-15,-15,15,15])
        for row,box in zip(zip(*fields),bounds):
            r=dict(zip(meta['fields'],row))
            if r['PRECISION']!='Within 10m' or str(r['DESIGNATED'])=='NaT':continue
            if not r['LINK'] or not r['LINK'].startswith('https://portal.historicenvironment.scot/designation/'):continue
            title=r['DES_TITLE'] if name=='sm' else r['ENT_TITLE']
            if not title or title[0].isdigit() or not np.isfinite(box).all():continue
            if title.isupper():title=title.title()
            yield box.tolist(),[str(r.get('ENT_REF',r['DES_REF'])),r['DES_REF'],title,str(r['DESIGNATED']),r['CATEGORY'],r['LOCAL_AUTH'],r['LINK']]

def finland_wrecks():
    c=sqlite3.connect((raw.parent/'local_life/arkeologiset_kohteet_piste_t.gpkg').as_uri()+'?mode=ro',uri=True)
    for x,y,quality,record,name,kind,sub,era,url in c.execute("""SELECT x,y,paikannustarkkuus,mjtunnus,kohdenimi,tyyppi,alatyyppi,ajoitus,url FROM arkeologiset_kohteet_piste_t
        WHERE Laji IN ('kiinteä muinaisjäännös','muu kulttuuriperintökohde') AND lower(vedenalainen)='k'
        AND tyyppi='alusten hylyt' AND url IS NOT NULL"""):
        tol={None:15,'Tarkka (< 10 m)':10,'Ohjeellinen (10 - 100 m)':100}.get(quality)
        if tol and x and y:yield (x-tol,y-tol,x+tol,y+tol),(record,name,kind,sub,era,url)
    c.close()

def norway_wrecks():
    import html
    for data in members('kultur.zip'):
        if b'<app:Enkeltminne ' not in data or b'<app:enkeltminnekategori>E-MAR' not in data:continue
        values={k.decode():html.unescape(v.decode()) for k,v in tags.findall(data)}
        if values.get('enkeltminneart') not in ('2042','2056','2039') or 'linkKulturminnesøk' not in values:continue
        tol=max(float(values.get('nøyaktighet',1500))/100,10.)
        if tol>100:continue
        coords=np.fromstring(b' '.join(rings.findall(data)).decode(),sep=' ').reshape(-1,2)
        if len(coords)==0:continue
        x,y=coords.min(axis=0)-tol
        x1,y1=coords.max(axis=0)+tol
        yield (x,y,x1,y1),[values.get(k) for k in ('kulturminneId','navn','enkeltminneart','opprinneligFunksjon','datering','dateringKvalitet','linkKulturminnesøk','vernetype','enkeltminnekategori')]

def markers(rows):
    return np.array([r['key'] for r in rows]),np.array([[float(r['longitude']),float(r['latitude'])] for r in rows])

def tx(crs):
    return pyproj.Transformer.from_crs(4326,crs,always_xy=True)

def shorelines(pins,project):
    c=sqlite3.connect((base/'data/geo.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
    c.execute('ATTACH DATABASE ? AS x',((base/'data/links2.sqlite').as_uri()+'?mode=ro&immutable=1',))
    out={}
    for key in pins:
        if key.startswith('g'):gid=int(key[1:])
        elif key.startswith('n'):
            gid=c.execute('SELECT shape FROM links WHERE gid=?',(int(key[1:]),)).fetchone()
            if gid is None:continue
            gid=gid[0]
        else:continue
        z=c.execute('SELECT geometry FROM shapes JOIN island_meta USING(id) WHERE id=? AND area>=.0009',(gid,)).fetchone()
        if not z:continue
        g=sh.transform(sh.from_geojson(gzip.decompress(z[0])),project.transform,interleaved=False)
        if sh.is_valid(g):out[key]=g
    c.close()
    return out

def heritage(allrows,region):
    country,crs=regions[region]
    keys,coords=markers([r for r in allrows if r['country']==country])
    project=tx(crs)
    xy=np.array(project.transform(*coords.T)).T
    index=cKDTree(xy)
    bounds=[]; records=[]; seen=set()
    for key in {'se':['se','extra'],'fi':['fi','fimar'],'no':['no','nomar']}.get(region,[region]):
        with gzip.open(raw/(key+'.jsonl.gz'),'rt',encoding='utf8') as fp:
            for line in fp:
                box,attr=json.loads(line)
                if attr[0] in seen:continue
                if region=='no' and attr[7] in ('FJE','OPP','OPPV'):continue
                if region=='ie' and (not attr[1] or not attr[-1].startswith('https://')):continue
                seen.add(attr[0])
                bounds.append(box)
                records.append(attr)
    bounds=np.array(bounds)
    points=(bounds[:,:2]+bounds[:,2:])/2
    # Buffer envelopes are used for containment, their midpoints for context.
    # Cap very broad sites to avoid assigning a misleading central position.
    small=(bounds[:,2:]-bounds[:,:2]).max(axis=1)<=400
    pairs=index.sparse_distance_matrix(cKDTree(points),max_distance=1600,output_type='ndarray')
    pairs=pairs[small[pairs['j']]]
    i,j=pairs['i'],pairs['j']
    rx,ry=project.transform(*points[j].T,direction='INVERSE')
    az,_,distance=geod.inv(*coords[i].T,rx,ry)
    near=distance<=1500
    i,j,distance,az=i[near],j[near],distance[near],az[near]
    shore=shorelines(np.unique(keys[i]),project)
    poly=np.array([shore.get(k) for k in keys[i]],dtype=object)
    sh.prepare(poly)
    within=sh.contains_properly(poly,sh.box(*bounds[j].T)) & sh.contains_xy(poly,*xy[i].T)
    # Scottish names can refer to small parts of larger islands. Even where
    # shoreline containment appears sound, keep these as context only.
    if region in ('gb','ie'):within[:]=False
    status=within.astype(np.int64)
    if region in ('se','no'):
        database=raw.parent/'deep'/('sweden_join.db' if region=='se' else 'norway_join.db')
        c=sqlite3.connect(database.as_uri()+'?mode=ro&immutable=1',uri=True)
        osm={}
        ids={}
        for pin,wkb,obj in c.execute('SELECT place,wkb,osm FROM outlines'):
            if pin in shore:continue
            g=sh.transform(sh.from_wkb(wkb),project.transform,interleaved=False)
            if sh.is_valid(g):osm[pin]=g;ids[pin]=obj
        c.close()
        alt=np.array([osm.get(k) for k in keys[i]],dtype=object)
        sh.prepare(alt)
        inside=sh.contains_properly(alt,sh.box(*bounds[j].T)) & sh.contains_xy(alt,*xy[i].T)
        status[inside]=[ids[k] for k in keys[i[inside]]]
    with gzip.open(raw/(region+'_joined.jsonl.gz'),'wt',encoding='utf8',compresslevel=2) as fp:
        for a,b,d,heading,on in zip(i,j,distance,az,status):
            if on and ((region=='no' and records[b][-1]=='E-MAR') or
                       (region=='fi' and records[b][2]=='alusten hylyt') or
                       (region=='se' and records[b][1] in ('Fartygs-/båtlämning','Område med fartygslämningar'))):on=0
            fp.write(json.dumps([str(keys[a]),round(d,2),round(heading,1),int(on),records[b]],ensure_ascii=False)+'\n')
    print(region,len(i),'sites',len(set(keys[i])),'markers',len(set(keys[i[within]])),'within',flush=True)

def fishing(allrows):
    project=tx(25833)
    keys,coords=markers([r for r in allrows if r['country']=='Norway'])
    p=sh.points(*project.transform(*coords.T))
    output=defaultdict(list)
    for n in (3,4,'aqua'):
        path='aqua_rows.json' if n=='aqua' else f'sea{n}_0.geojson'
        fs=json.loads((raw/path).read_text('utf8'))['features']
        if n=='aqua':
            shapes=sh.points([[f['geometry']['x'],f['geometry']['y']] for f in fs])
            props=[{k:r['attributes'][k] for k in ('navn','loknr','status_lokalitet','klareringsdato','til_arter','til_formaal','lokalitet_url_ekstern')} for r in fs]
        else:
            assert len(fs)==json.loads((raw/f'sea{n}_count.json').read_text('utf8'))['count']
            shapes=sh.from_geojson([json.dumps(f['geometry']) for f in fs])
            props=[r['properties'] for r in fs]
        shapes=sh.transform(shapes,project.transform,interleaved=False)
        shapes[~sh.is_valid(shapes)]=None
        i,j=sh.STRtree(shapes).query(p,predicate='dwithin',distance=1600)
        # Use the nearest position on the mapped area, not its centroid.
        nearest=sh.get_point(sh.shortest_line(p[i],shapes[j]),1)
        x,y=project.transform(*sh.get_coordinates(nearest).T,direction='INVERSE')
        az,_,dist=geod.inv(*coords[i].T,x,y)
        for a,b,d,h in zip(i,j,dist,az):
            if d<=1500:output[str(keys[a])].append([n,round(d,2),round(h,1),props[b]])
        print(n,len(set(keys[i[dist<=1500]])),flush=True)
    with gzip.open(raw/'fish_joined.json.gz','wt',encoding='utf8') as f:json.dump(output,f,ensure_ascii=False)
    print('fishing',len(output),flush=True)

def american_register(allrows):
    """Public, unrestricted National Register listing points and small extents."""
    import pyogrio,zipfile
    with zipfile.ZipFile(raw/'us.zip') as z:
        for member in z.namelist():
            assert member.startswith('NRIS_CR_Standards_Public.gdb/') and '..' not in member
            z.extract(member,raw)
    path=(raw/'NRIS_CR_Standards_Public.gdb').as_posix()
    def fields(layer, columns):
        info,_,wkb,attrs=pyogrio.raw.read(path,layer=layer,columns=columns)
        return dict(zip(info['fields'],attrs)),wkb
    main,_=fields('NR_Main',['PropertyID','Resource_Name','State','County','Restricted','Status','Listed_Date','Resource_Type','NARA_URL'])
    listed={r['PropertyID']:r for r in (dict(zip(main,column)) for column in zip(*main.values()))
            if r['Status']=='Listed' and r['Restricted']=='FALSE' and r['Resource_Name'] and
            r['NARA_URL'] and r['NARA_URL'].startswith('https://catalog.archives.gov/id/') and str(r['Listed_Date'])!='NaT'}
    keys,coords=markers([r for r in allrows if r['country']=='United States'])
    def vectors(pts):
        lon,lat=np.radians(pts.T)
        return np.column_stack([np.cos(lon)*np.cos(lat),np.sin(lon)*np.cos(lat),np.sin(lat)])
    index=cKDTree(vectors(coords))
    seen=set()
    shape_keys=set()
    with gzip.open(raw/'us_public.jsonl.gz','wt',encoding='utf8') as f:
        for layer,_ in pyogrio.list_layers(path):
            if layer=='NR_Main':continue
            info,wkb=fields(layer,['RESTRICT_','NRIS_Refnum'])
            b=sh.bounds(sh.from_wkb(wkb))
            xy=(b[:,:2]+b[:,2:])/2
            widths=geod.inv(*b.T)[2]
            a=np.where((info['RESTRICT_']=='Unrestricted')&(widths<500)&np.isfinite(xy[:,0]))[0]
            pairs=index.sparse_distance_matrix(cKDTree(vectors(xy[a])),max_distance=1600/6370000,output_type='ndarray')
            i,j=pairs['i'],a[pairs['j']]
            az,_,dist=geod.inv(*coords[i].T,*xy[j].T)
            for x,y,dm,h in zip(i,j,dist,az):
                if dm>1500:continue
                pid=info['NRIS_Refnum'][y]
                tag=(keys[x],pid)
                if pid not in listed or tag in seen:continue
                seen.add(tag)
                shape_keys.add(keys[x])
                data=listed[pid]
                attr=[pid,data['Resource_Name'],str(data['Listed_Date'])[:10],data['Resource_Type'],data['State'],data['NARA_URL']]
                f.write(json.dumps([str(keys[x]),round(dm,2),round(h,1),0,attr],ensure_ascii=False)+'\n')
    print(len(shape_keys),'US places near a public National Register record')

if __name__=='__main__':
    allrows=candidates()
    if 'extract' in sys.argv:source_files()
    if 'fish' in sys.argv:fishing(allrows)
    if 'us' in sys.argv:american_register(allrows)
    for region in regions:
        if region in sys.argv:heritage(allrows,region)
