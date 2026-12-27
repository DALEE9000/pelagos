"""Pelagos local atlas. Python 3.10+ with standard SQLite RTree and FTS5."""
from __future__ import annotations
import argparse
import functools
import gzip
import json
import math
import random
import re
import sqlite3
import threading
import unicodedata
import webbrowser
from urllib.request import urlopen
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, quote
from data.guide import stories
from data import factbook,cards,expedition

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
PUBLIC = ROOT / 'public'
GEO = (DATA / 'geo.sqlite').exists()
VERSION='2' if all((DATA/f'{x}2.sqlite').exists() for x in ('names','links')) else ''
LINKS = GEO and (DATA / f'links{VERSION}.sqlite').exists()
CONTEXT = (DATA/'context.sqlite').exists()
SEAS = (DATA/'seas.sqlite').exists()
EDITORIAL_SHAPES={'south-georgia':273844,'antarctic':340914,'clipperton':376875,'victoria':273779}
EDITORIAL_IDS={v:k for k,v in EDITORIAL_SHAPES.items()}
BAD_COUNTS={2843443,1861911,2567551}
SOURCES = [
    ('USGS · Esri · UNEP-WCMC', 'https://doi.org/10.5066/P91ZCSGM', 'Global Islands v3. Shorelines from 30 m imagery, with estimated land area and coastline length. Very small rocks, new land and changes since the survey can be missing.'),
    ('GeoNames', 'https://www.geonames.org/', 'Island names and location records, including inland islands, groups and island sections. CC BY 4.0. A name can be a point without a mapped shoreline.'),
    ('Marine Regions · VLIZ', 'https://doi.org/10.14284/698','Land and exclusive economic zones, version 4 (2024). CC BY 4.0. Geographic labels indicate mapped zones and do not settle competing claims.'),
    ('World Bank · World Development Indicators', 'https://data.worldbank.org/indicator/NY.GDP.PCAP.CD', 'Population, income group and GDP per person in current US dollars, for the associated economy as a whole. CC BY 4.0.'),
    ('Natural Earth', 'https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-details/', 'Territory and administrative context. Public domain.'),
    ('NASA Earth Observatory', 'https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/', 'Blue Marble Next Generation, July 2004. Topography and GEBCO seafloor relief. Surface colours are a composite.'),
    ('Esri World Imagery and contributors', 'https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9', 'Optional online satellite close-ups. Imagery dates and resolution vary by location.'),
    ('Wikimedia Commons', 'https://commons.wikimedia.org/', 'Each field guide photograph links to its creator, original file and license.'),
    ('Wikidata · CC0', 'https://www.wikidata.org/', 'Supplementary island names, locations, dated populations and other structured statements. Follow the linked item for individual references.'),
    ('Bird · PB2002', 'https://github.com/fraxen/tectonicplates', 'Plate model by Peter Bird (2003), converted by Hugo Ahlenius, Nordpil. Sampled at representative island points under ODC-By 1.0. An island may straddle a boundary.'),
    ('GeoNames · cities500', 'https://download.geonames.org/export/dump/', 'Nearest town uses great-circle distance from a pin to a place in cities500, which covers cities over 500 people and selected administrative seats. Smaller communities may be closer. CC BY 4.0.'),
    ('OurAirports', 'https://ourairports.com/data/', 'Nearest airport listed with scheduled service. Great-circle distances do not describe routes or public access. Public domain.'),
    ('Marine Regions · IHO Sea Areas', 'https://doi.org/10.14284/323', 'Flanders Marine Institute (2018), version 3. Nearby waters are approximate regional context. CC BY 4.0.'),
]
def db():
    conn=sqlite3.connect((DATA/f'names{VERSION}.sqlite').as_uri()+'?mode=ro&immutable=1', uri=True)
    conn.row_factory=sqlite3.Row
    for enabled,filename,schema in [(GEO,'geo','geo'),(LINKS,'links'+VERSION,'xref'),(CONTEXT,'context','ctx'),(SEAS,'seas','waterdb')]:
        if enabled:
            conn.execute(f'ATTACH DATABASE ? AS {schema}', ((DATA/f'{filename}.sqlite').as_uri()+'?mode=ro&immutable=1',))
    factbook.attach(conn)
    return conn

def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if c.isalnum())

def source_label(g,field='name'):
    value=g[field]
    if value and g['iso'] in ('KOR','PRK'):
        return value.translate(str.maketrans('÷þ','ŏŭ'))
    if value and g['iso']=='TUR':
        return value.translate(str.maketrans('©«¶','ığş')).removeprefix('(( ').removesuffix(' ))')
    return value

def distance(lat,lon,p):
    a,b,d=map(math.radians,(lat,p['lat'],p['lon']-lon))
    h=math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(d/2)**2
    return 12742.018*math.asin(min(1,math.sqrt(max(h,0))))

def windows(w,e,s,n):
    return [(w,e,s,n)] if w<=e else [(w,180,s,n),(-180,e,s,n)]

def around(lat,lon,d):
    span=min(180,d/max(.001,math.cos(math.radians(lat))))
    if abs(lat)+d>=90 or span==180:
        return [(-180,180,lat-d,lat+d)]
    return windows((lon-span+180)%360-180,(lon+span+180)%360-180,lat-d,lat+d)

def in_box(p,b):
    w,e,s,n=b
    return s<=p['lat']<=n and w<=p['lon']<=e

def lead(p):
    return {k:v for k,v in p.items() if k in ('id','name','lat','lon','area','region','country','kind','tag','image','shapeId')}

def source(name,url):
    return dict(name=name,url=url)

def fact(label,value):
    return dict(label=label,value=str(value))

def section(title,text):
    return dict(title=title,text=text)

def init():
    with db() as c:
        global territories,iso3,types,stats,matched,featured,enriched
        enriched='source' in [r[1] for r in c.execute('PRAGMA table_info(names)')]
        territories={r['cc']:dict(r) for r in c.execute('SELECT * FROM territories')}
        iso3={r['iso3']:r['cc'] for r in territories.values()}
        types=dict(c.execute('SELECT code,label FROM types'))
        stats=dict(islands=c.execute('SELECT count(*) FROM geo.island_meta').fetchone()[0] if GEO else 0,
                   names=c.execute('SELECT count(*) FROM names').fetchone()[0],features=len(stories),
                   matches=c.execute('SELECT count(*) FROM links').fetchone()[0] if LINKS else 0)
        stats['book']=factbook.counts(c)
        matched={}
        featured={}
        for key,p in stories.items():
            if p['kind']=='ocean': continue
            candidates=[]
            labels={fold(s) for s in [p['name']]+p['aliases']}
            for limits in around(p['lat'],p['lon'],1):
                for n in c.execute('SELECT n.* FROM names_rtree r JOIN names n ON r.id=n.id WHERE r.maxlon>=? AND r.minlon<=? AND r.maxlat>=? AND r.minlat<=?',limits):
                    ns=[fold(n['name']),fold(n['ascii'] or '')]+[fold(a) for a in n['aliases'].split(',')]
                    if any(x in labels or x.removesuffix('island') in labels for x in ns):
                        candidates.append((distance(p['lat'],p['lon'],n),n['id']))
            if candidates:
                gid=min(candidates)[1]
                matched[gid]=key
                featured[key]=gid
        if LINKS:
            for key,gid in featured.items():
                r=c.execute('SELECT m.area,m.id FROM links l JOIN geo.island_meta m ON l.shape=m.id WHERE l.gid=?',(gid,)).fetchone()
                if key in EDITORIAL_SHAPES:
                    r=c.execute('SELECT area,id FROM geo.island_meta WHERE id=?',(EDITORIAL_SHAPES[key],)).fetchone()
                if r:
                    stories[key]['shapeId']=r['id']
                    if not stories[key]['area']:stories[key]['area']=r['area']

init()

def item(n=None,g=None,story=None):
    if not story and g:story=EDITORIAL_IDS.get(g['id'])
    if story is None and n:
        story=matched.get(n['id'])
    if story:
        p=lead(stories[story])
    else:
        cc=(n and n['cc']) or (g and iso3.get(g['iso']))
        territory=territories.get(cc,{})
        country=territory.get('name') or ''
        if g and g['country'] and (not country or not g['iso']):
            country=g['country']
        if not country and g and g['lat']<-60:country='Antarctic region'
        base=n or g
        group=n and n['code']=='ISLS'
        p=dict(id='n'+str(n['id']) if n else 'g'+str(g['id']),
               name=(n['name'] if n else source_label(g)) or f"Unnamed island {base['id']}",lat=base['lat'],lon=base['lon'],
               area=None,country=country,region=(n and enriched and n['water']) or (n and n['admin']) or (territory.get('region') if not (n and n['id']<0) else '') or '',
               kind='archipelago' if group else 'island',tag=(n and enriched and n['feature_name']) or (types.get(n['code'],'Island') if n else 'Mapped island'))
    if g:
        p['area']=p['area'] or g['area']
        p['shapeId']=g['id']
    elif n and enriched and n['area_km2'] and not p['area']:
        p['area']=n['area_km2']
    return p

def records(c,key):
    n=g=None
    group=key if key in stories else None
    gid=featured.get(key)
    shape=None
    if re.fullmatch(r'(?:n-?|g)\d{1,12}',key):
        if key[0]=='n':gid=int(key[1:])
        elif GEO:shape=int(key[1:])
    if LINKS:
        if gid:
            r=c.execute('SELECT shape FROM links WHERE gid=?',(gid,)).fetchone()
            if r: shape=r[0]
        elif shape is not None:
            r=c.execute('SELECT gid FROM links WHERE shape=?',(shape,)).fetchone()
            if r: gid=r[0]
    if gid and not group:group=matched.get(gid)
    if group in EDITORIAL_SHAPES and GEO:
        shape=EDITORIAL_SHAPES[group]
    if shape in EDITORIAL_IDS:
        group=EDITORIAL_IDS[shape]
        gid=featured.get(group)
    if gid:n=c.execute('SELECT * FROM names WHERE id=?',(gid,)).fetchone()
    if shape is not None:g=c.execute('SELECT * FROM geo.island_meta WHERE id=?',(shape,)).fetchone()
    if not group and n:group=matched.get(gid)
    if not (group or n or g):raise KeyError(key)
    return n,g,group

def outline(c,shape,full=False):
    if not GEO:return None
    expr='geometry' if full else 'coalesce(preview,geometry)'
    row=c.execute(f'SELECT {expr} FROM geo.shapes WHERE id=?',(shape,)).fetchone()
    if row:return json.loads(gzip.decompress(row[0]))

def profile(c,key):
    n,g,story=records(c,key)
    p=item(n,g,story)
    facts,sections,refs,aliases=[],[],[],[]
    if story:
        p.update(stories[story])
        facts=list(p['facts'])
        sections=list(p['sections'])
        refs=list(p['sources'])
        aliases=list(p['aliases'])
        if g and not p['area']:p['area']=g['area']
    if n:
        aliases.extend(a for a in [n['name']]+n['aliases'].split(',') if a and fold(a)!=fold(p['name']))
        if n['id']>0:refs.append(source('GeoNames · '+str(n['id']),f"https://www.geonames.org/{n['id']}/"))
        if enriched and n['commons']:refs.append(source('Photograph · Wikimedia Commons',n['commons']))
        if n['wiki'] and n['wiki'] not in [s['url'] for s in refs]:
            refs.append(source('Wikipedia · Linked article',n['wiki']))
        if n['wikidata']:refs.append(source('Wikidata · '+n['wikidata'],'https://www.wikidata.org/wiki/'+n['wikidata']))
        dated=enriched and n['pop_year'] is not None
        valid_count=n['id'] not in BAD_COUNTS and n['population'] is not None
        if dated and valid_count:facts.append(fact(f"People · {n['pop_year']}",f"{n['population']:,}"))
        if not story:
            if valid_count and not dated:facts.append(fact('Population¹',f"{n['population']:,}"))
            if n['elevation'] is not None and n['elevation']>=0:facts.append(fact('Elevation',f"{n['elevation']:,} m"))
            if n['admin'] and n['admin']!=p['country']:facts.append(fact('Region',n['admin']))
            if n['timezone']:facts.append(fact('Time zone',n['timezone'].replace('_',' ')))
            if valid_count and not dated:sections.append(section('Population note','¹ GeoNames reports this figure without a census year.'))
            if n['cc2']:sections.append(section('Additional affiliations',', '.join(territories.get(x,{}).get('name',x) for x in n['cc2'].split(','))))
    if g:
        p['geometry']=outline(c,g['id'])
        if g['coast']:facts.append(fact('Coastline',km_label(g['coast']) if g['coast']<1 else f"{g['coast']:,.2f} km"))
        if g['plate']:facts.append(fact('Plate at marker',g['plate']))
        if source_label(g) and fold(source_label(g))!=fold(p['name']):aliases.append(source_label(g))
        if g['alias']:aliases.extend(source_label(g,'alias').split(','))
        refs.extend(source(*s[:2]) for s in [SOURCES[0],SOURCES[2]])
        refs.append(source('Download shoreline · GeoJSON','/api/geometry?id='+quote(p['id'])))
        if story=='bora-bora':
            facts.append(fact('Outlined island',area_label(g['area'])))
        if g['area']<.0009:
            sections.append(section('Mapping uncertainty','This feature is smaller than one 30 m × 30 m survey pixel. It could be a fragment produced during mapping. Verify the outline against newer imagery before treating it as a distinct island.'))
        if n and not story:
            method=c.execute('SELECT method FROM links WHERE shape=?',(g['id'],)).fetchone()[0]
            basis={'interior':'The location falls inside this unnamed polygon. The link is provisional.',
                   'name & proximity':'A matching name and a location near the shore suggest this outline. The link is provisional.',
                   'name & interior':'The location falls inside a landmass with a matching name.'}[method]
            sections.append(section('Shoreline match',basis+' Coastline length refers to the outlined land only.'))
    if not story:
        if g and g['area']:
            area=g['area']
            size=area_label(area)
            p['summary']=f"The mapped shoreline encloses {size} of land."
            if g['area']<.0009:p['summary']+=' This very small shape may be a survey artifact.'
            elif g['coast'] and area>0:
                relative=g['coast']/math.sqrt(4*math.pi*area)
                if relative>=1.4:p['summary']+=f" Its coast is {relative:.1f} times as long as the shore of a circular island of the same area."
                else:p['summary']+=f" A circle of equal area would measure {diameter_label(area)} across."
        else:
            part=p['tag']
            place=', '.join(dict.fromkeys(x for x in [p['region'],p['country']] if x))
            p['summary']=part+(f' in {place}.' if place else '.')+' The pin shows the gazetteer location. No individual coastline has been linked here.'
    if SEAS and (n or g):
        body=c.execute('SELECT water FROM shape_seas WHERE shape=?',(g['id'],)).fetchone() if g else None
        if not body and n:body=c.execute('SELECT water FROM seas WHERE gid=?',(n['id'],)).fetchone()
        if body:
            facts.append(fact('Nearby waters',body[0]))
            if not story and not p['region']:p['region']=body[0]
    cc=(n and n['cc']) or (g and iso3.get(g['iso']))
    t=territories.get(cc)
    if t and not (g and g['country'] and not g['iso']):
        details=[t['status']] if t['status'] else []
        if t['sovereign'] and t['sovereign']!=t['name'] and t['sovereign'] not in (t['status'] or ''):
            details.append(t['sovereign'])
        if t['capital']:details.append('Capital · '+t['capital'])
        if t['currency']:details.append('Currency · '+t['currency'])
        if details:sections.append(section('Territory · '+t['name'],'  /  '.join(details)))
        econ=[]
        if t['population']:econ.append(f"Population {t['population']:,} ({t['pop_year']})")
        if t['gdp_per_capita']:econ.append(f"GDP per person US${t['gdp_per_capita']:,.0f} ({t['gdp_year']})")
        if t['income']:econ.append('World Bank group · '+t['income'].lower())
        if econ:
            sections.append(section(t['name']+' · Economy-wide figures','. '.join(econ)+'.'))
            refs.append(source('World Bank · '+t['name'],'https://data.worldbank.org/country/'+t['iso3']))
    elif g and g['country']:
        sections.append(section('Mapped zones',g['country']+'. The Marine Regions boundary layer supplies this geographic context.'))
    r=None
    if CONTEXT and (g or n):
        pin=g['id'] if g else n['id']+1000000000
        r=c.execute('''SELECT t.name town,t.cc tcc,t.id tid,a.name airport,a.code,a.id aid,d.km,d.airkm
            FROM ranges d JOIN towns t ON t.id=d.town JOIN airports a ON a.id=d.airport WHERE d.pin=?''',(pin,)).fetchone()
        if r:
            town=r['town']+', '+territories.get(r['tcc'],{}).get('name',r['tcc'])
            airport=r['airport']+(' ('+r['code']+')' if r['code'] else '')
            sections.append(section('Distance to services',f"The nearest town in GeoNames cities500 is {town}, {km_label(r['km'])} from the reference pin. The closest airport listed with scheduled flights is {airport}, {km_label(r['airkm'])} away. These are straight-line distances. Smaller settlements may be closer."))
            refs.extend([source('GeoNames · '+r['town'],f"https://www.geonames.org/{r['tid']}/"),
                         source('OurAirports · '+(r['code'] or r['aid']),f"https://ourairports.com/airports/{r['aid']}/")])
    near=nearby(c,p)
    if near and not story:
        closest=near[0]
        km=closest['distance']
        units=f'{km*1000:,.0f} m' if km<1 else f'{km:,.1f} km'
        bearing=heading(p,closest)
        sections.insert(0,section('Take a bearing',f"{closest['name']} lies {units} away on a bearing of {bearing:03d}° true. Distances are measured between map pins."))
    p.update(facts=facts,sections=sections,sources=refs,aliases=list(dict.fromkeys(aliases))[:16],nearby=near)
    factbook.enrich(c,p,n,g,story,cc if t and not (g and g['country'] and not g['iso']) else None)
    if 'factbook' in factbook.AVAILABLE:cards.card(c,p,n,g,story,r)
    if 'fieldwork' in factbook.TOPICS:expedition.attach(c,p)
    return p

def area_label(km2):
    if km2<.000001:return 'less than 1 m²'
    return f'{km2*1000000:,.0f} m²' if km2<.01 else f'{km2:,.2f} km²'

def km_label(km):
    if 0 < km < .001:return 'Under 1 m'
    return f'{km*1000:,.0f} m' if km<1 else f'{km:,.1f} km'

def diameter_label(area):
    return km_label(math.sqrt(4*area/math.pi))

def heading(p,q):
    a,b,l=map(math.radians,(p['lat'],q['lat'],q['lon']-p['lon']))
    return round(math.degrees(math.atan2(math.sin(l)*math.cos(b),math.cos(a)*math.sin(b)-math.sin(a)*math.cos(b)*math.cos(l))))%360

def search(c,q):
    if re.fullmatch(r'[Pp]\d{6}',q) and 'factbook' in factbook.AVAILABLE:
        number=int(q[1:])
        key=next((s for s,i in cards.SPECIAL.items() if i==number),None)
        if key:return [lead(stories[key])]
        record=c.execute('SELECT gid,shape FROM pins WHERE id=?',(number,)).fetchone()
        if not record:return []
        gid,sid=record
        return [item(*records(c,'n'+str(gid) if gid else 'g'+str(sid)))]
    coords=re.fullmatch(r'([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)',q)
    if coords:
        lat,lon=map(float,coords.groups())
        if abs(lat)<=90 and abs(lon)<=180:
            return nearby(c,dict(lat=lat,lon=lon,id=None),exact=True)
    if re.fullmatch(r'(?:(?:unnamed )?island |#|g)?(\d+)',q.lower()) and GEO:
        sid=re.search(r'\d+',q).group()
        if len(sid)<12:
            r=c.execute('SELECT * FROM geo.island_meta WHERE id=?',(int(sid),)).fetchone()
            if r:return [item(g=r)]
    selected_country=None
    if ' ' in q:
        words=q.split()
        for start in range(1,len(words)):
            suffix=fold(' '.join(words[start:]))
            selected_country=next((t['name'] for t in territories.values() if suffix==fold(t['name'])),None)
            if selected_country:
                q=' '.join(words[:start]).strip(' ,')
                break
    tokens=re.findall(r'[^\W_]+',q,flags=re.U)[:8]
    if not tokens:return []
    norm=fold(q)
    results={}
    for p in stories.values():
        if any(norm in fold(a) for a in [p['name'],*p['aliases'],p['country'],p['region'],p['tag']]):
            results[p['id']]=lead(p)
    match=' '.join('"'+s+'"*' for s in tokens)
    rows=c.execute("""SELECT n.* FROM names n WHERE name=? COLLATE NOCASE OR ascii=? COLLATE NOCASE LIMIT 20""",(q,q)).fetchall()
    rows+=c.execute('SELECT n.* FROM names_fts f JOIN names n ON n.id=f.rowid WHERE names_fts MATCH ? LIMIT 200',(match,)).fetchall()
    for r in rows:
        g=None
        if LINKS:
            g=c.execute('SELECT m.* FROM links l JOIN geo.island_meta m ON l.shape=m.id WHERE l.gid=?',(r['id'],)).fetchone()
        p=item(r,g)
        results[p['id']]=p
    if GEO:
        for r in c.execute('SELECT * FROM geo.island_meta WHERE name LIKE ? ESCAPE char(92) LIMIT 25',(q.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%',)):
            p=item(*records(c,'g'+str(r['id']))) if LINKS else item(g=r)
            results[p['id']]=p
    if len(results)<12:
        codes=[cc for cc,t in territories.items() if fold(t['name']).startswith(norm)]
        for cc in codes[:3]:
            for r in c.execute('SELECT * FROM names WHERE cc=? AND wiki IS NOT NULL LIMIT 12',(cc,)):
                p=item(r)
                results.setdefault(p['id'],p)
    rich={x[0] for x in c.execute('SELECT key FROM entries WHERE key IN ('+','.join('?' for _ in results)+') AND rich=1',list(results))} if results and 'factbook' in factbook.AVAILABLE else set()
    def rank(p):
        label=fold(p['name'])
        alias=p['id'] in stories and norm in [fold(a) for a in stories[p['id']]['aliases']]
        exact=label in (norm,norm+'island',norm+'islands') or alias
        return (bool(selected_country and selected_country not in p['country']),
                0 if exact else 1 if label.startswith(norm) else 2 if norm in label else 3,
                p['id'] not in stories,p['id'] not in rich, -(p['area'] or 0) if exact else 0,len(label))
    unique=[]
    for p in sorted(results.values(),key=rank):
        if any(fold(p['name'])==fold(x['name']) and distance(p['lat'],p['lon'],x)<2 for x in unique):continue
        unique.append(p)
        if len(unique)==22:break
    return unique

def candidates(c,boxes,limit,z=20):
    for bounds in boxes:
        if LINKS:
            sql='''SELECT gid,shape FROM pins
                WHERE east>=? AND west<=? AND north>=? AND south<=? AND zmin<=?
                ORDER BY priority DESC LIMIT ?'''
            for gid,sid in c.execute(sql,(*bounds,z,limit)):
                n=c.execute("SELECT * FROM names WHERE id=?",(gid,)).fetchone() if gid else None
                g=c.execute("SELECT * FROM geo.island_meta WHERE id=?",(sid,)).fetchone() if sid is not None else None
                yield item(n,g)
            continue
        for n in c.execute('SELECT n.* FROM names_rtree r JOIN names n ON r.id=n.id WHERE r.maxlon>=? AND r.minlon<=? AND r.maxlat>=? AND r.minlat<=? LIMIT ?',(*bounds,limit)):
            yield item(n)
        if GEO:
            sql='SELECT g.* FROM geo.idx r JOIN geo.island_meta g ON g.id=r.id WHERE r.east>=? AND r.west<=? AND r.north>=? AND r.south<=? LIMIT ?'
            for g in c.execute(sql,(*bounds,limit)):
                yield item(g=g)

def nearby(c,p,exact=False):
    found={q['id']:dict(lead(q),distance=round(distance(p['lat'],p['lon'],q),3)) for q in stories.values()
           if q['id']!=p['id'] and distance(p['lat'],p['lon'],q)<50}
    for d in [.03,.2,1.2,5,18,40]:
        for q in candidates(c,around(p['lat'],p['lon'],d),450):
            if q['id']==p['id'] or q['id'] in found:continue
            if q.get('shapeId') is not None and q.get('shapeId')==p.get('shapeId'):continue
            km=distance(p['lat'],p['lon'],q)
            if (km<.01 and not exact) or km>d*111:continue
            q['distance']=round(km,3)
            found[q['id']]=q
        if len(found)>=6:break
    return sorted(found.values(),key=lambda x:x['distance'])[:6]

def view(c,w,e,s,n,z):
    boxes=windows(w,e,s,n)
    result={p['id']:lead(p) for p in stories.values() if any(in_box(p,b) for b in boxes)}
    if z<4 and not LINKS:return list(result.values())
    z=max(3,int(z))
    # At reef scale include every small shoreline. The UI independently culls
    # overlapping labels, but preserves the clickable geometry underneath them.
    more=list(candidates(c,boxes,500,13 if z>=10 else z))
    more.sort(key=lambda x:(x['name'].startswith('Unnamed'),-(x['area'] or 0)))
    cells=set()
    for p in more:
        if len(result)>= (105 if z<4 else 260):break
        if z<10:
            step=(160 if z<4 else 66)/(2**z)
            cell=(int(p['lon']//step),int(p['lat']//step))
            if cell in cells:continue
            cells.add(cell)
        if z>=7 and 'shapeId' in p:
            p['geometry']=outline(c,p['shapeId'])
        result[p['id']]=p
    return list(result.values())

@functools.lru_cache(maxsize=1)
def zones():
    with db() as c:
        labels={'MULTI':'Shared and overlapping zones','OTHER':'Unassigned zone'}
        entries=[dict(code=code,name=labels.get(code) or territories.get(iso3.get(code),{}).get('name',code),count=num)
                 for code,num in c.execute("SELECT zone,count(*) FROM catalog GROUP BY zone")]
    return sorted(entries,key=lambda z:z['name'])

@functools.lru_cache(maxsize=1024)
def index_count(where,zone):
    with db() as c:
        return c.execute("SELECT count(*) FROM catalog"+where,(zone,) if zone else ()).fetchone()[0]

def browse(c,args):
    zone=args.get('zone','')[:8]
    size={'tiny':'area<0.01','small':'area>=0.01 AND area<1','medium':'area>=1 AND area<100','large':'area>=100'}.get(args.get('size'))
    named={'yes':'name IS NOT NULL','no':'name IS NULL'}.get(args.get('named'))
    order={'largest':'area DESC,shape DESC','smallest':'area,shape','remote':'km DESC,shape DESC','town':'km,shape'}.get(args.get('sort'),'name ASC NULLS LAST,shape')
    filters=[x for x in ['zone=?' if zone else None,size,named] if x]
    where=' WHERE '+' AND '.join(filters) if filters else ''
    total=index_count(where,zone)
    pages=(total+29)//30
    page=max(1,min(pages,int(args.get('page','1'))))
    records_sql="SELECT shape,area,km FROM catalog"+where+" ORDER BY "+order+" LIMIT 30 OFFSET ?"
    rows=[]
    for sid,land,km in c.execute(records_sql,([zone] if zone else [])+[30*(page-1)]):
        p=item(*records(c,'g'+str(sid)))
        p.update(townKm=km,area=land)
        rows.append(p)
    return dict(total=total,page=page,pages=pages,results=rows)

def api(c,path,args):
    if path=='/api/status':return dict(app='Pelagos',**stats)
    if path=='/api/zones':return zones()
    if path=='/api/index':return browse(c,args)
    if path=='/api/book':return factbook.browse(c,args)
    if path=='/api/sites':return factbook.sites(c,args)
    if path=='/api/atlas':
        return dict(stats=stats,features=list(stories.values()),sources=[dict(name=n,url=u,description=d) for n,u,d in SOURCES+factbook.SOURCES])
    if path=='/api/search':
        return search(c,args.get('q','')[:100].strip())
    if path=='/api/place':return profile(c,args.get('id',''))
    if path=='/api/random':
        if random.random()<.92:
            choice=factbook.sample(c)
            if choice:return profile(c,choice)
        if random.random()<.35:return profile(c,random.choice(list(stories)))
        if LINKS:
            ceiling=stats['names']+stats['islands']-stats['matches']
            pk=random.randint(1,ceiling if random.random()<.25 else 45000)
            gid,sid=c.execute('SELECT gid,shape FROM pins WHERE id=?',(pk,)).fetchone()
            return profile(c,'n'+str(gid) if gid else 'g'+str(sid))
        gid=c.execute('SELECT id FROM names WHERE code NOT IN ("ISLX","ISLS") ORDER BY random() LIMIT 1').fetchone()
        return profile(c,'n'+str(gid[0]) if gid else random.choice(list(stories)))
    if path=='/api/view':
        try:w,e,s,n,z=[float(args.get(k,'')) for k in ('west','east','south','north','zoom')]
        except ValueError:raise ValueError('Invalid bounds')
        if not(-180<=w<=180 and -180<=e<=180 and -90<=s<=n<=90 and -2<=z<=32):raise ValueError('Invalid bounds')
        return view(c,w,e,s,n,z)
    raise KeyError(path)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(PUBLIC),**kwargs)
    def log_message(self,fmt,*args):
        if getattr(self.server,'verbose',False):super().log_message(fmt,*args)
    def list_directory(self,path):self.send_error(404)
    def do_GET(self):
        url=urlsplit(self.path)
        if url.path.startswith('/catalog/'):
            # Only expose compiled reader blocks, never private source archives.
            if not re.fullmatch(r'/catalog/(?:[a-z]+/)?[a-zA-Z0-9_-]+\.bin',url.path):
                return self.send_error(404)
            target=PUBLIC.parent/url.path[1:]
            if not target.is_file():return self.send_error(404)
            blob=target.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type','application/octet-stream')
            self.send_header('Content-Length',str(len(blob)))
            self.end_headers()
            self.wfile.write(blob)
            return
        if url.path in ('/','/index.html'):
            page=(PUBLIC.parent/'index.html').read_bytes().replace(b' data-pages',b'').replace(b'"public/',b'"/')
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
        tile=re.fullmatch(r'/tiles/(\d{1,2})/(\d{1,7})/(\d{1,7})\.jpg',url.path)
        if tile:
            z,x,y=map(int,tile.groups())
            if z>19 or max(x,y)>=2**z:return self.send_error(404)
            self.send_response(302)
            self.send_header('Location',f'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}')
            self.send_header('Cache-Control','max-age=86400')
            self.end_headers()
            return
        if not url.path.startswith('/api/'):return super().do_GET()
        args={k:v[0] for k,v in parse_qs(url.query).items()}
        c=db()
        try:
            if url.path=='/api/geometry':
                key=args.get('id','')
                _,g,_=records(c,key)
                if g:
                    data=c.execute('SELECT geometry FROM geo.shapes WHERE id=?',(g['id'],)).fetchone()[0]
                    name=str(g['id'])
                else:
                    row=c.execute('SELECT geometry FROM regional WHERE key=?',(key,)).fetchone() if 'shore' in factbook.TOPICS else None
                    if row and row[0]:data=row[0]
                    elif 'fieldwork' in factbook.TOPICS:
                        marker=profile(c,key)
                        if not marker.get('book',{}).get('local',{}).get('outline'):raise KeyError()
                        data=gzip.compress(json.dumps(marker['geometry'],separators=(',',':')).encode())
                    else:raise KeyError()
                    name=key+'-provisional-OSM-ODbL'
                self.send_response(200)
                self.send_header('Content-Type','application/geo+json')
                self.send_header('Content-Disposition',f'attachment; filename="island-{name}.geojson"')
                self.send_header('Content-Encoding','gzip')
            else:
                payload=api(c,url.path,args)
                data=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
                self.send_response(200)
                self.send_header('Content-Type','application/json; charset=utf-8')
                if len(data)>3000 and 'gzip' in self.headers.get('Accept-Encoding',''):
                    data=gzip.compress(data,2)
                    self.send_header('Content-Encoding','gzip')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (ConnectionError,TimeoutError):pass
        except KeyError:self.send_error(404,'No such place')
        except ValueError:self.send_error(400,'Invalid parameters')
        finally:c.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8770)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--verbose',action='store_true')
    args=parser.parse_args()
    url=f'http://127.0.0.1:{args.port}/'
    ThreadingHTTPServer.request_queue_size=128
    try:http=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        if args.open:
            with urlopen(url+'api/status',timeout=2) as response:
                if json.load(response).get('app')=='Pelagos':
                    webbrowser.open(url)
                    raise SystemExit()
        raise
    http.verbose=args.verbose
    print('Pelagos',url,stats,flush=True)
    if args.open:threading.Timer(.4,webbrowser.open,args=[url]).start()
    try:http.serve_forever()
    except KeyboardInterrupt:pass
    finally:http.server_close()
