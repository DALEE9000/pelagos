"""Read-only atlas enrichment, full-text search and discovery sampling."""
from pathlib import Path
import math
import os
import json
import random
import re
import gzip
import zlib

BASE=Path(__file__).resolve().parent
FILES=['book_research','book_text','book_media','book_sites','book_territory']
if not os.getenv('PELAGOS_BUILD'):FILES.append('factbook')
AVAILABLE={f:(BASE/(f+'.sqlite')).as_uri()+'?mode=ro&immutable=1' for f in FILES if (BASE/(f+'.sqlite')).exists()}
TOPICS={}
EXTRA={'all':'sights=0','deep':'history=1 AND people=1 AND economy=1 AND nature=1',
       'gaps':'rich=0 AND fresh=0','location':'gazette=1 AND key IN (SELECT key FROM editions WHERE score=1)',
       'detail':'gazette=1 AND key IN (SELECT key FROM editions WHERE score BETWEEN 2 AND 19)'}
MEDIA_LINKS={'g120013':241364}
DISPATCHES=json.loads((BASE/'dispatches.json').read_text(encoding='utf-8-sig')) if (BASE/'dispatches.json').exists() else {}
SOURCES=[
 ('Natural Earth · national borders','https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-boundary-lines/','Generalized land boundaries, including disputed lines. Public domain. No maritime claims are depicted.'),
 ('Overture Maps · Places','https://docs.overturemaps.org/attribution/','Directory of work and services, December 2026. Providers listed per place. A nearby entry may be on another island.'),
 ('Overture Maps · CDLA Permissive 2.0','https://cdla.dev/permissive-2-0/','Also includes CC BY 4.0 and CC0 records. See the linked attribution guide for underlying sources.'),
 ('USGS · Historical Topographic Map Collection','https://ngmdb.usgs.gov/topoview/','Selected historical quadrangle sheets associated with the GNIS record. The publication year dates the chart.'),
 ('Wikipedia · supplemental editions','https://creativecommons.org/licenses/by-sa/4.0/','Selected recent revisions with article, date and contributor history linked alongside each passage. Adapted under CC BY-SA 4.0.'),
 ('Wikipedia · other languages','https://huggingface.co/datasets/wikimedia/wikipedia','Selected, adapted and partly translated passages from 1 November 2023. CC BY-SA 4.0. Includes automated geography stubs. Additional article links from Wikidata (CC0).'),
 ('Natural Resources Canada','https://open.canada.ca/data/dataset/e27c6eba-3c5d-4051-9db2-082dc6411c2c','Canadian Geographical Names Database and Indigenous names register. Contains information licensed under the Open Government Licence – Canada.'),
 ('Commission de toponymie du Québec','https://www.donneesquebec.ca/recherche/fr/dataset/toponymes-officiels','Toponymes officiels, adapted into English. CC BY 4.0.'),
 ('US Geological Survey · GNIS','https://www.usgs.gov/us-board-on-geographic-names/download-gnis-data','Historical and descriptive records, map sheets and naming decisions. Public domain. Historic language is preserved.'),
 ('© OpenStreetMap contributors','https://www.openstreetmap.org/copyright','Land use, buildings, heritage features and provisional outlines derived from Geofabrik extracts. Database distributed in data/local_osm.sqlite under ODbL 1.0.'),
 ('NGA · World Port Index','https://msi.nga.mil/Publications/WPI','Nearest listed port by straight-line distance, with reported facilities. October 2026 snapshot. Maritime context only.'),
 ('Kementerian Dalam Negeri · Indonesia','https://github.com/cahyadsn/wilayah/blob/master/db/wilayah_pulau.sql','2025 island register with administrative region and habitation classification. Cahya DSN transcription, MIT.'),
 ('English Wikipedia contributors','https://huggingface.co/datasets/wikimedia/wikipedia','Article passages selected and grouped by topic from the 1 November 2023 snapshot. Each entry links to the article and contributor history. Adapted passages are available under CC BY-SA 4.0.'),
 ('English Wikivoyage contributors','https://en.wikivoyage.org/wiki/Wikivoyage:Copyleft','Selected passages from the December 2026 dump. The source revision and CC BY-SA 4.0 license are linked with each extract.'),
 ('GeoNames · local features','https://download.geonames.org/export/dump/','Coordinates and feature types matched to shorelines or to a 25 km search around a reference point. Records may be historic, misplaced or incomplete. CC BY 4.0.'),
 ('Weigelt, Jetz & Kreft · 2013','https://zenodo.org/records/4971536','Bioclimatic and physical characterization of the world’s islands. Land connections during the last glacial maximum are modeled. Shorelines matched by centroid and area. CC0.'),
 ('Ramundo et al. · 2026','https://zenodo.org/records/20427506','Global Islands Energy Transition Dataset. Matched to survey outlines by ID and area. LandScan population, built-up land and electricity use are model estimates. CC BY 4.0.'),
 ('CIA · The World Factbook archive','https://github.com/factbook/factbook.json/tree/783ed27f7a1116663c10e7b39d162d0c4500505d','Territory-level languages, industries and agricultural products from the 22 January 2026 archive. Individual statistics may be older.'),
]
def attach(c):
    for name,path in AVAILABLE.items():c.execute('ATTACH DATABASE ? AS '+name,(path,))
def counts(c):
    if 'factbook' in AVAILABLE:
        TOPICS.update(c.execute('SELECT * FROM totals'))
        for topic,where in EXTRA.items():
            if topic=='all' or (topic!='deep' and 'fresh' not in TOPICS):continue
            TOPICS[topic]=c.execute('SELECT count(*) FROM entries WHERE '+where).fetchone()[0]
        if 'fieldwork' in TOPICS:
            EXTRA['gaps']='rich=0 AND fresh=0 AND islanddata=0'
            for t in ('gaps','location','detail'):TOPICS[t]=c.execute('SELECT count(*) FROM entries WHERE '+EXTRA[t]).fetchone()[0]
    return TOPICS
def browse(c,args):
    topic=args.get('topic','rich')
    if topic not in TOPICS:raise ValueError('Unknown subject')
    page=max(1,int(args.get('page','1')))
    tokens=re.findall(r'[^\W_]+',args.get('q','')[:95],flags=re.U)[:8]
    match=' '.join('"'+x+'"*' for x in tokens)
    where=EXTRA.get(topic,topic+'=1')
    query=' FROM entries WHERE '+where
    params=[]
    lang=args.get('lang','')
    if lang:
        if not re.fullmatch('[a-z]{2,3}',lang):raise ValueError('Invalid language')
        query+=' AND key IN (SELECT key FROM editions WHERE lang=?)'
        params.append(lang)
    if match:
        query+=' AND rank IN (SELECT rowid FROM library WHERE library MATCH ?)'
        params.append(match)
    total=c.execute('SELECT count(*)'+query,params).fetchone()[0] if params else TOPICS[topic]
    order=' ORDER BY rank'
    if match:
        order=' ORDER BY name=? COLLATE NOCASE DESC, rank IN (SELECT rowid FROM library WHERE library MATCH ?) DESC, rank'
        params.extend([args['q'][:95].strip(),'name: ('+match+')'])
    size=18
    pages=(total+size-1)//size
    page=max(1,min(page,pages))
    records=[]
    for row in c.execute('SELECT *'+query+order+' LIMIT ? OFFSET ?',(*params,size,(page-1)*size)):
        records.append(dict(id=row['key'],name=row['name'],kind=row['kind'],country=row['country'],region=row['region'],
            tags=row['tags'].split('|') if row['tags'] else [],
            headline=DISPATCHES.get(row['key'],{}).get('title'),
            image=row['image'].replace('/960px-','/250px-') if row['image'] and (row['image'].startswith('/') or '/960px-' in row['image']) else None,
            topics=[name for name in ('census','documents','trades','reports','charts','vicinity','services','history','people','economy','nature','status','languages','landuse','naming','gazette','photos','places','research','voyage','shore') if name in row.keys() and row[name]]))
    return dict(total=total,pages=pages,page=page,results=records)

def sites(c,args):
    sid=int(args.get('shape','0'))
    category=args.get('category','')[:32]
    page=max(1,int(args.get('page','1')))
    q=args.get('q','')[:80].strip()
    size=24
    if not 0<sid<100000000:raise ValueError('Invalid shape')
    sql=' FROM sites s JOIN site_types t USING(code) WHERE s.shape=? AND t.category=?'
    params=[sid,category]
    if q:
        sql+=' AND instr(lower(s.name),lower(?))>0'
        params.append(q)
    count=c.execute('SELECT count(*)'+sql,params).fetchone()[0]
    pages=(count+size-1)//size
    page=min(page,max(1,pages))
    results=[dict(r) for r in c.execute('SELECT gid id,s.name,t.label type,s.pop,s.lat,s.lon'+sql+
      ' ORDER BY s.rank DESC,s.pop DESC,s.gid LIMIT ? OFFSET ?',(*params,size,(page-1)*size))]
    return dict(total=count,pages=pages,page=page,results=results)

def sample(c):
    # The index places every prose-backed record ahead of the gazetteer.
    if not TOPICS.get('rich'):return None
    limit=TOPICS['rich']
    if random.random()<.56:limit=min(limit,3000)
    return c.execute('SELECT key FROM entries WHERE rich=1 ORDER BY rank LIMIT 1 OFFSET ?',(random.randrange(limit),)).fetchone()[0]

def daylight(lat):
    def minutes(sun):
        x=-math.tan(math.radians(lat))*math.tan(math.radians(sun))
        return round(1440*math.acos(min(1,max(-1,x)))/math.pi)
    return [minutes(23.44),minutes(-23.44)]

def enrich(c,p,n,g,story,cc):
    if not (n or g):return
    gid=n['id'] if n else None
    sid=g['id'] if g else None
    pin=sid if sid is not None else 1000000000+gid
    book={'daylight':daylight(p['lat'])}
    if 'factbook' in AVAILABLE:
        tags=c.execute('SELECT tags FROM entries WHERE key=?',(p['id'],)).fetchone()
        if tags and tags[0]:book['tags']=tags[0].split('|')
        row=c.execute('SELECT payload,geometry FROM regional WHERE key=?',(p['id'],)).fetchone() if 'fresh' in TOPICS else None
        if 'fresh' in TOPICS:
            port=c.execute('SELECT payload,km FROM maritime m JOIN ports p ON m.port=p.id WHERE m.place=?',(p['id'],)).fetchone()
            if port:book['port']=dict(json.loads(port[0]),km=port[1])
        if row:
            d=book['local']=json.loads(zlib.decompress(row[0]))
            if row[1] and not p.get('geometry'):
                p['geometry']=json.loads(gzip.decompress(row[1]))
                p['summary']=p['summary'].split(' No individual coastline')[0]+' The outline is a provisional match to land around the pin in OpenStreetMap.'
                p['sources'].append(dict(name='Provisional outline · © OpenStreetMap contributors',url='https://www.openstreetmap.org/'+d['outline']))
                p['sources'].append(dict(name='Outline license · ODbL 1.0',url='https://www.openstreetmap.org/copyright'))
                p['sources'].append(dict(name='Download provisional outline · GeoJSON',url='/api/geometry?id='+p['id']))
            life=d.get('life',{})
            if life.get('population') is not None:
                p['facts'][:]=[f for f in p['facts'] if not f['label'].startswith(('Population','People ·'))]
                p['facts'].insert(0,dict(label='Census · '+str(life['year']),value=f"{life['population']:,}"))
                p['sections'][:]=[s for s in p['sections'] if s['title']!='Population note']
    if p['id'] in DISPATCHES:book['dispatch']=DISPATCHES[p['id']]
    def query(sql,*values):
        r=c.execute(sql,values).fetchone()
        return dict(r) if r else None
    media_gid=MEDIA_LINKS.get(p['id'],gid)
    if not media_gid and sid and 'book_text' in AVAILABLE:
        same=c.execute('SELECT a.gid FROM shape_articles s JOIN articles a ON a.page=s.page WHERE s.shape=?',(sid,)).fetchone()
        if same:media_gid=same[0]
    if media_gid and 'book_media' in AVAILABLE:
        photo=query('SELECT image,credit,creditUrl,licenseUrl,file,source,shared,thumb FROM media WHERE gid=?',media_gid)
        if photo:
            if p.get('image'):
                if p.get('creditUrl','').split('/wiki/')[-1]!=photo['creditUrl'].split('/wiki/')[-1]:book['alternate']=photo
            elif not story or photo['image'].startswith('/'):
                p.update(photo)
            else:book['alternate']=photo
    m=book.get('local',{}).get('media')
    if m:
        photo={k:m[k] for k in ('image','credit','creditUrl','license','licenseUrl','file','source','shared','thumb','caption','evidence','evidenceUrl','artist')}
        if not p.get('image'):p.update(photo)
        elif 'alternate' not in book:book['alternate']=photo
    if gid and 'book_text' in AVAILABLE:
        a=query('SELECT title,url,history_url,lead,history,people,economy,nature FROM articles WHERE gid=?',gid)
        if a:book['article']=a
    elif sid is not None and 'book_text' in AVAILABLE:
        a=query('SELECT title,url,history_url,lead,history,people,economy,nature FROM shape_articles WHERE shape=?',sid)
        if a:book['article']=a
    if 'book_research' in AVAILABLE:
        if gid:
            v=query('SELECT title,url,kind,excerpt FROM voyage WHERE gid=?',gid)
            if v:book['voyage']=v
        if sid is not None:
            ice=query('SELECT mainland,connected FROM glacial WHERE shape=?',sid)
            if ice:book['ice']=ice
            power=query('SELECT pop,urban,kwh FROM energy WHERE shape=?',sid)
            if power:book['power']=power
    if cc and 'book_territory' in AVAILABLE:
        archive=query('SELECT name,languages,industries,agriculture,url FROM book_territory.factbook WHERE cc=?',cc)
        if archive:book['territory']=archive
    if 'book_sites' in AVAILABLE:
        if sid is not None:
            groups={}
            for category,position,total,id,name,label,pop in c.execute('''SELECT x.category,x.position,c.total,s.gid,s.name,t.label,s.pop
              FROM site_top x JOIN sites s USING(gid) JOIN site_types t ON s.code=t.code
              JOIN site_counts c ON c.shape=x.shape AND c.category=x.category
              WHERE x.shape=? AND x.position<=4 ORDER BY x.category,x.position''',(sid,)):
                groups.setdefault(category,dict(count=total,items=[]))['items'].append(dict(id=id,name=name,type=label,pop=pop))
            if groups:book['sites']=groups
        near=[dict(r) for r in c.execute('''SELECT x.km,s.gid id,s.name,t.category,t.label type FROM near_sites x
             JOIN sites s USING(gid) JOIN site_types t USING(code) WHERE x.pin=? ORDER BY x.position''',(pin,))]
        if near:book['near']=near
    p['book']=book
