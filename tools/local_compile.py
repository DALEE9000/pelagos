"""Combine regional sources by stable atlas key for the offline reader."""
import json,sqlite3,zlib,gzip,sys,os
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'raw/local'
DATA=ROOT/'data'
TOPICS=('fresh','accounts','languages','census','landuse','naming','gazette','shore','newphotos','archives','status')
def db(path):
    c=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    return c

def osm(countries=('finland','norway','indonesia')):
    # Keep ODbL material independently extractable, including the original
    # unsimplified polygons. The reader uses the same data as compressed GeoJSON.
    sys.path[:0]=[str(RAW/'lib'),str(ROOT/'raw/geo/lib')]
    import shapely as sh
    dest=DATA/'local_osm.sqlite'
    out=sqlite3.connect(dest.with_suffix('.building'))
    out.executescript("""DROP TABLE IF EXISTS outlines; DROP TABLE IF EXISTS usage;
      CREATE TABLE outlines(place TEXT PRIMARY KEY,reference TEXT,geometry BLOB) WITHOUT ROWID;
      CREATE TABLE usage(place TEXT,category TEXT,amount INTEGER,name TEXT,ref TEXT,outline TEXT,PRIMARY KEY(place,category)) WITHOUT ROWID;""")
    for name in countries:
        usage=db(RAW/(name+('_typed_sites.db' if name=='indonesia' else '_sites.db')))
        assert usage.execute('SELECT 1 FROM usage LIMIT 1').fetchone(),name
        out.executemany('INSERT INTO usage VALUES(?,?,?,?,?,?)',usage.execute('SELECT * FROM usage'))
        usage.close()
        src=RAW/(name+'_join.db')
        if not src.exists():continue
        c=db(src)
        def shapes():
            for key,oid,wkb in c.execute('SELECT * FROM outlines'):
                ref=('relation/' if oid%2 else 'way/')+str(oid//2)
                yield key,ref,gzip.compress(sh.to_geojson(sh.from_wkb(wkb)).encode(),3,mtime=0)
        out.executemany('INSERT INTO outlines VALUES(?,?,?)',shapes())
        c.close()
    out.commit()
    print('Outlines, places with usage, features',tuple(out.execute('SELECT (SELECT count(*) FROM outlines),count(distinct place),sum(amount) FROM usage').fetchone()))
    out.close()
    dest.with_suffix('.building').replace(dest)

def load():
    local=defaultdict(dict)
    geometry={}
    def source(file):
        return db(DATA/('local_'+file+'.sqlite'))
    c=source('life')
    for row in c.execute('SELECT * FROM life'):
        d=dict(row)
        d['sources']=json.loads(d['sources'])
        local[d.pop('place')]['life']=d
    c.close()
    c=source('registers')
    for key,kind,record,km in c.execute('SELECT * FROM registers ORDER BY place,kind'):
        local[key].setdefault('registers',[]).append(dict(json.loads(record),km=km))
    c.close()
    c=source('indonesia')
    for key,title,code,status,region,km in c.execute('SELECT * FROM islands'):
        wording={'BP':'inhabited (berpenduduk)','TBP':'uninhabited (tidak berpenduduk)'}
        text=(f'Indonesia’s 2025 register lists {title} in {region} as {wording[status]}. This classification gives no population count.' if status else
              f'Indonesia’s 2025 island register places {title} in {region}. The register gives no habitation status for this entry.')
        local[key].setdefault('registers',[]).append(dict(title=title,identifier=code,km=km,text=text,kind='ID',
            history=False,status=status,source='Kementerian Dalam Negeri · 2025',
            link='https://peraturan.bpk.go.id/Download/384720/Kepmendagri%20Nomor%20300.2.2-2430%20Tahun%202025.pdf'))
    c.close()
    c=source('osm')
    for key,category,n,name,ref,outline in c.execute('SELECT * FROM usage'):
        local[key].setdefault('uses',[]).append(dict(category=category,count=n,name=name,ref=ref))
    for key,ref,blob in c.execute('SELECT * FROM outlines'):
        local[key]['outline']=ref
        geometry[key]=blob
    c.close()
    c=source('media')
    for row in c.execute('SELECT * FROM media'):
        data=dict(row)
        local[data.pop('key')]['media']=data
    c.close()
    c=source('text')
    for table,k in (('local_articles','article'),('local_stubs','stub')):
        for row in c.execute('SELECT * FROM '+table):
            data=dict(row)
            local[data.pop('key')][k]=data
    c.close()
    c=db(RAW/'dump_links.sqlite')
    for gid,lang,title in c.execute("SELECT gid,lang,title FROM links WHERE lang NOT IN ('en','ceb','simple') ORDER BY gid,lang"):
        k='n'+str(gid)
        v=local[k]
        if (v.get('article') or v.get('stub') or {}).get('lang')==lang:continue
        v.setdefault('links',[]).append([lang,title])
    c.close()
    return local,geometry

def store(out,local,geometry):
    out.execute('ATTACH ? AS portdb',(str(DATA/'local_ports.sqlite'),))
    out.executescript('DROP TABLE IF EXISTS main.ports; DROP TABLE IF EXISTS main.maritime; CREATE TABLE main.ports AS SELECT * FROM portdb.ports; CREATE UNIQUE INDEX port_number ON ports(id); CREATE TABLE main.maritime AS SELECT * FROM portdb.maritime; CREATE UNIQUE INDEX by_marker ON maritime(place);')
    out.executescript('DROP TABLE IF EXISTS regional; CREATE TABLE regional(key TEXT PRIMARY KEY, payload BLOB,geometry BLOB) WITHOUT ROWID;')
    out.executescript('DROP TABLE IF EXISTS editions; CREATE TABLE editions(key TEXT PRIMARY KEY,lang TEXT,score INT) WITHOUT ROWID;')
    out.executemany('INSERT INTO editions VALUES(?,?,?)',
        ((k,a['lang'],a['score']) for k,v in local.items() if (a:=v.get('article') or v.get('stub'))))
    out.execute('CREATE INDEX edition_lang ON editions(lang,score)')
    def rows():
        # Some heritage sites lie inside unnamed but individually selectable
        # USGS polygons. Keep their profiles outside the named-entry totals.
        for key in sorted(local):
            buf=json.dumps(local[key],ensure_ascii=False,separators=(',',':')).encode()
            yield key,zlib.compress(buf,2),geometry.get(key)
    out.executemany('INSERT INTO regional VALUES (?,?,?)',rows())

def index(d,previous,image):
    life=d.get('life',{})
    a=d.get('article',{})
    stub=d.get('stub',{})
    media=d.get('media',{})
    registers=d.get('registers',[])
    uses=d.get('uses',[])
    archive=any(x['history'] for x in registers)
    newphoto=bool(media and not image)
    account=bool(life or a or archive)
    fresh=not previous and bool(account or newphoto or registers or uses or stub or 'outline' in d)
    flags=(fresh,account and not previous,bool(a),life.get('population') is not None,
           bool(uses),bool(registers),bool(stub),'outline' in d,newphoto,bool(life),any(r.get('status') for r in registers))
    terms=['history','people','economy','nature']
    topics=[t for t in terms if life.get(t) or a.get(t) or (t=='history' and archive)]
    prose=' '.join(filter(None,[life.get('title'),life.get('text'),a.get('english')]+[r['text'] for r in registers if r['history']]))
    more=[a.get('title'),a.get('lead'),*(a.get(t) for t in terms),stub.get('title'),stub.get('english'),stub.get('lead'),media.get('caption')]
    more.extend(r['text'] for r in registers if not r['history'])
    more.extend(x['category']+' '+x['name'] for x in uses)
    more.extend(title for lang,title in d.get('links',[]))
    return tuple(map(int,flags)),topics,prose,' '.join(filter(None,more)),media.get('image')

if __name__=='__main__':osm()
