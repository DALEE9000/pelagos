"""Prepare provenance-labelled addenda to the 109,436 target profiles."""
import sqlite3,sys,json,csv,gzip,re,zlib
from collections import defaultdict,Counter
from pathlib import Path
root=Path(__file__).resolve().parents[1]
raw=root/'raw/deep'
data=root/'data'
TOPICS=('fieldwork','islanddata','vicinity','photos2','documents','trades','reports','charts','nordic','services')
def conn(p):
    c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    return c
def combine():
    with (raw/'coverage.csv').open(encoding='utf-8-sig') as f:
        target={x['key']:x for x in csv.DictReader(f) if x['addition'] in ('Administrative location only','Regional context only')}
    assert len(target)==109436
    result=defaultdict(dict)
    def table(name,tab,field):
        c=conn(data/('deep_'+name+'.sqlite'))
        for row in c.execute('select * from '+tab):
            obj=dict(row)
            key=obj.pop('key') if 'key' in obj else obj.pop('place')
            if key not in target:continue
            if field=='life':obj['sources']=json.loads(obj['sources'])
            if field=='maps':obj['maps']=json.loads(obj['maps'])
            if field=='poi':
                # Exclude pseudo-places imported as historic sites without
                # supporting evidence and names that look like addresses.
                obj['items']=[v for v in json.loads(obj['items']) if v['category'] not in ('historic site','tourist attraction') and not re.search(r'\(.+ (?:sa|i) .+\)|^\d+ [A-Za-z]',v['name'])]
                if not obj['items']:continue
            if field=='article':
                obj['revision']=c.execute('select revision_time from revisions where key=?',(key,)).fetchone()[0][:10]
            result[key][field]=obj
        c.close()
    for args in [('life','life','life'),('media','media','media'),('usgs','charts','maps'),('places','evidence','poi'),('text','deep_articles','article'),('text','deep_records','archive')]:
        table(*args)
    sys.path.insert(0,str(root/'raw/geo/lib'))
    import shapely as sh
    for place in ('norway','sweden'):
        for k,osm,wkb in conn(raw/(place+'_join.db')).execute('select * from outlines'):
            if k in target:
                result[k]['outline']=('relation/' if osm%2 else 'way/')+str(osm//2)
                result[k]['geometry']=json.loads(sh.to_geojson(sh.from_wkb(wkb)))
        usage=conn(raw/(place+'_typed_sites.db'))
        assert usage.execute('select count(*) from usage').fetchone()[0]>0
        for k,cat,num,name,ref,outline in usage.execute('select * from usage'):
            if k in target:result[k].setdefault('uses',[]).append(dict(category=cat,count=num,name=name,ref=ref))
    dest=data/'expedition.sqlite'
    out=sqlite3.connect(dest.with_suffix('.building'))
    out.executescript('DROP TABLE IF EXISTS discoveries;CREATE TABLE discoveries(key TEXT PRIMARY KEY,record BLOB) WITHOUT ROWID;')
    with gzip.GzipFile(data/'field_osm.jsonl.gz',mode='wb',mtime=0) as osm:
        for k,d in sorted(result.items()):
            if 'outline' in d or 'uses' in d:
                item={'key':k,**{t:d[t] for t in ('outline','geometry','uses') if t in d}}
                osm.write((json.dumps(item,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    summary=Counter()
    with (data/'expedition.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(['key','island','territory','baseline','addition','text','archive','photo','life','places','usgs_map','outline','land_use','card'])
        for k,r in target.items():
            d=result.get(k,{})
            flags,subjects,terms,extra=describe(d)
            a=d.get('article',{})
            m=d.get('media',{})
            life=d.get('life',{})
            poi=d.get('poi',{})
            group='Regional context only' if r['addition'].startswith('Regional') else 'Administrative location only'
            status='Island record' if flags[1] else 'Nearby only' if flags[2] else 'No additional match'
            summary[group,status]+=1
            if d:
                out.execute('INSERT INTO discoveries VALUES(?,?)',(k,zlib.compress(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),3)))
            w.writerow([k,r['name'],r['country'],group,status,a.get('lang'),d.get('archive',{}).get('year'),m.get('relation'),life.get('scope'),poi.get('scope'),int('maps' in d),int('outline' in d),len(d.get('uses',[])),r['local_link']])
    out.commit()
    out.close()
    dest.with_suffix('.building').replace(dest)
    print(summary,Counter(key for d in result.values() for key in d),flush=True)
def describe(d):
    life=d.get('life',{})
    a=d.get('article',{})
    m=d.get('media',{})
    rec=d.get('archive',{})
    mapref=d.get('maps',{})
    poi=d.get('poi',{})
    direct=bool(a or rec or mapref or 'outline' in d or 'uses' in d or m.get('relation') in ('subject','wildlife') or life.get('scope') in ('on-island','provisional') or poi.get('scope') in ('inside','provisional'))
    story=bool(a or life.get('scope')=='on-island')
    subjects=[topic for topic in ('history','people','economy','nature') if a.get(topic) or (life.get('scope')=='on-island' and life.get(topic))]
    maritime='fish' in life.get('dataset','') or 'aqua' in life.get('dataset','')
    flags=(bool(d),direct,bool(d and not direct),bool(m),bool(rec),maritime,story,bool(mapref),bool(d.get('outline')),bool(poi or d.get('uses')))
    prose=' '.join(filter(None,[a.get('english'),life.get('text') if life.get('scope')=='on-island' else None]))
    other=' '.join(filter(None,[rec.get('history'),mapref.get('quad'),life.get('text'),m.get('caption'),*(a.get(k) for k in ('title','lead','history','people','economy','nature')),*(p['name']+' '+p['category'] for p in poi.get('items',[])),*(x['category']+' '+x['name'] for x in d.get('uses',[]))]))
    return tuple(map(int,flags)),subjects,prose,other
def load():
    c=conn(data/'expedition.sqlite')
    return {k:json.loads(zlib.decompress(buf)) for k,buf in c.execute('select * from discoveries')}
if __name__=='__main__':combine()
