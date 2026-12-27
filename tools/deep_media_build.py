"""Separate island-name evidence from nearby coastal scenes at georeferenced pins."""
import argparse
import collections
import csv
import gzip
import json
import math
import re
import sqlite3
import unicodedata

if __package__:
    from .book_media_build import image_record, plain, words
    from .local_media_build import (BANNED, DISTANT, GENERIC_NAMES, SCHEMA as PREVIOUS,
                                     SCENERY, SKIP, readable_title, tag_confirmed)
    from .deep_media_fetch import CACHE, PICKS
    from .deep_media_geo import ASSETS, BASELINE, BOOK, DATA, RAW, db_ro, distance, inputs
else:
    from book_media_build import image_record, plain, words
    from local_media_build import (BANNED, DISTANT, GENERIC_NAMES, SCHEMA as PREVIOUS,
                                    SCENERY, SKIP, readable_title, tag_confirmed)
    from deep_media_fetch import CACHE, PICKS
    from deep_media_geo import ASSETS, BASELINE, BOOK, DATA, RAW, db_ro, distance, inputs


SCHEMA=PREVIOUS.replace('tagLon REAL','tagLon REAL, distance_m INTEGER, relation TEXT NOT NULL')
EXCLUDE=re.compile(
    r'\b(?:capella c\d+|satellite view|drone|aircraft|airplanes?|flight|airports?|aerial|'
    r'helicopter|aeroplane|luftbild|flygfoto|screenshot|reproductions?|ship models?|'
    r'documents?|coins?|sports?|games?|graffiti|memorial|politicians?|posters?|'
    r'ships by|wrecks?|motor vehicles|trains|locomotives|rolling stock|motorsports?|'
    r'trams?|ships? of the|cruise ships?|oil tankers?|naval ships?|patrol boats?|'
    r'jellyfish|butterfly|butterflies|photomontage|horseback|trophies?|museum collections?|'
    r'weddings?|musicians?|rock concerts?|swimmers?|bikinis?|naked|naturis[mt]|'
    r'people in|people of|fireworks|election|anatomy|artificial intelligence|AI-generated|'
    r'buildings by address|sculptures?|graveyard|cemetery|graves?|burials?|'
    r'festivals?|religious art|private collections?|unidentified people|teams?|'
    r'livery|airports?|screenshots?|sealife|identification|conferences?|family photos?|'
    r'police officers?|school activities|war memorials?|memorial plaques?|rallies|'
    r'macrophotography|shipwrecks?|beer|meals?|birds of|fungi|flowering plants)\b',re.I)
VIEW=re.compile(
    r'\b(?:waterfront|estuary|marsh|landscape|lighthouses?|seascape|strait|shoreline|'
    r'headland|coastal|delta|promontory|sandbank|seaside|beaches?|bays?|bluffs?|sea stacks?|'
    r'skerry|sea loch|loch|lochan|firth|channel|sundet|rocky coast|tidal flats|strandline|'
    r'skellig|the sea|viewed from|tide pools?|jetties|cliffs?|coast|sea cave|waterway|'
    r'banks?|ocean|reef|rock formations?|sandbar|harbou?r|foreshore|islets?|littoral|'
    r'breakwater|inlet|sound|sand dunes?|archipelago|coastal path|tidal|headlands?|skerries|'
    r'mangroves?|coastline|salt marsh|lagoon|intertidal|cape|outcrop|tideline|isthmus|'
    r'peninsula|sea|strand|mountains?|lakes?|rivers?|fiord|shore|sund|skär|holmen|viken|'
    r'vuono|meer|uimaranta|hav|kysten|islas?|plages?|laguna|río|rías?|ponta|faro|'
    r'playas?|praias?|praia|costa|portos?|mar|paysage|küste|meer|seeufer|fjords?|'
    r'anse|côte|mouillage|baie|littoral|îlot|kust|pointe|pantai|mer|havnen|vik|bukten)\b'
    r'|(?:海岸|海峡|海浜|海水浴場|灯台|岬|港湾|바다|해안|остров|побережье|пролив)',re.I)
ISLAND_NAME=re.compile(r'\b(?:islands?|isles?|islets?|sgeir|eilean|skerry|islas?|île|île?ts?|pulau|isola|insel)\b',re.I)


def fold(text):
    s=unicodedata.normalize('NFKD',text.casefold())
    basic=''.join(c for c in s if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[^\W_]+',basic.replace('ø','o').replace('æ','ae').replace('ð','d')))


def aliases(atlas):
    names=db_ro(DATA/'names2.sqlite')
    geo=db_ro(DATA/'geo.sqlite')
    by_key={}
    for row in atlas:
        key=row['key']
        if key.startswith('n'):
            info=names.execute('SELECT ascii,aliases FROM names WHERE id=?',(int(key[1:]),)).fetchone()
        else:
            info=geo.execute('SELECT name,alias FROM island_meta WHERE id=?',(int(key[1:]),)).fetchone()
        candidates=[row['name']]
        candidates.extend(re.findall(r'\[([^\]]+)\]',row['name']))
        candidates.append(row['name'].split('[')[0])
        if info:
            candidates.extend((info[0] or '',*(info[1] or '').split(',')))
        valid=[]
        for value in candidates:
            text=fold(value)
            if not text or len(text)>110 or text.isdecimal():
                continue
            native=len(text)>=2 and re.search('[一-鿿ぁ-んァ-ン가-힣]',text)
            if native or (len(text)>=4 and words(text)-GENERIC_NAMES):
                valid.append(text)
        by_key[key]=set(valid)
    names.close()
    geo.close()
    return by_key


def nearby_index():
    bins=collections.defaultdict(list)
    with (BASELINE/'coverage.csv').open(encoding='utf-8-sig') as src:
        for r in csv.DictReader(src):
            lat,lon=float(r['latitude']),float(r['longitude'])
            bins[math.floor(lat*50),math.floor(lon*50)].append((r['key'],lat,lon))
    return bins


def better_neighbor(row,bins):
    lat,lon=row['lat'],row['lon']
    if row['distance']<25:
        return False
    dy=row['distance']/110000
    dx=dy/max(.001,math.cos(math.radians(min(89.99,abs(lat)+dy))))
    for by in range(math.floor((lat-dy)*50),math.floor((lat+dy)*50)+1):
        for bx in range(math.floor((lon-dx)*50),math.floor((lon+dx)*50)+1):
            for key,y,x in bins.get((by,(bx+9000)%18000-9000),()):
                if key!=row['key'] and distance(lat,lon,y,x)+25<row['distance']:
                    return True
    return False


def direct_match(labels,text):
    data=' '+fold(text)+' '
    for name in sorted(labels,key=lambda v:(-len(v),v)):
        if ' '+name+' ' in data:
            return name
        if len(name)>=2 and re.search('[一-鿿ぁ-んァ-ン가-힣]',name) and name in data:
            return name
    return None


def describe(row,record,page,labels,bins):
    title=record['file']
    meta=page['imageinfo'][0]['extmetadata']
    cats=meta.get('Categories',{}).get('value','')
    details=title+'|'+cats
    if BANNED.search(title) or SKIP.search(details) or EXCLUDE.search(details) or DISTANT.search(details):
        return 'unsuitable subject'
    if not tag_confirmed(row,page):
        return 'coordinate changed'
    description=plain(meta.get('ImageDescription',{}).get('value',''))
    explicit=direct_match(labels,title)
    tagged=explicit or direct_match(labels,cats+' '+description[:1100])
    object_tag=row['type']=='object'
    gap=row['distance']
    subject=bool(object_tag and explicit)
    scene=bool(VIEW.search(title) or SCENERY.search(title))
    if not (scene or explicit or (tagged and VIEW.search(cats))):
        return 'weak link'
    if not tagged:
        if gap>(380 if object_tag else 255):
            return 'distant vicinity'
        if (ISLAND_NAME.search(title) and gap>115 or
                not (VIEW.search(title) or SCENERY.search(title) and VIEW.search(cats))):
            return 'ambiguous scenery'
        if better_neighbor(row,bins):
            return 'closer island'
    elif not explicit and gap>(610 if object_tag else 380):
        return 'broad metadata'
    where='subject' if object_tag else 'camera'
    proximity='within 10 m of the pin' if gap<10 else 'about '+str(round(gap/10)*10)+' m from the pin'
    if subject:
        source='Commons · named subject'
        evidence=f'The file title includes the place name. The subject was tagged {proximity}.'
    elif tagged:
        source='Commons · local reference'
        evidence=f'The file mentions the place. The {where} was tagged {proximity}. The view may face elsewhere.'
    else:
        source='Commons · nearby scene'
        evidence=f'The {where} was tagged {proximity}. The island may be outside the frame.'
    target=ASSETS/(str(record['commons_id'])+'.jpg')
    out=dict(record,key=row['key'],image='/deep-media/'+target.name if target.is_file() else record['thumb'],
             source=source,evidence=evidence,evidenceUrl=record['creditUrl'],lang=None,
             geotag=row['type'],tagLat=row['lat'],tagLon=row['lon'],shape=None,
             caption=readable_title(title),distance_m=round(gap),shared=1,
             relation='subject' if subject else 'vicinity')
    score=(12*subject+5*bool(explicit)+4*bool(tagged)+1.5*object_tag+1.5*scene
           +(.96<=record['width']/record['height']<=2.45)+(record['width']>=900)
           -gap/145+30*target.is_file())
    return score,out


WILDLIFE={
    200792283:("g87882","Veronica's anole"),
    202220118:("n4036384","Tuerkayana latens, a land crab"),
    202220147:("n4036384","Tuerkayana latens, a land crab"),
}


def wildlife(atlas,known):
    """Only individually reviewed terrestrial observations with a subject coordinate."""
    if __package__:
        from .deep_media_geo import sh
    else:
        from deep_media_geo import sh
    positions={p['key']:p for p in atlas}
    db=db_ro(CACHE)
    db.execute('ATTACH DATABASE ? AS full',((RAW.parent/'local_media'/'candidates.sqlite').as_uri()+'?mode=ro',))
    db.execute('ATTACH DATABASE ? AS geo',((DATA/'geo.sqlite').as_uri()+'?mode=ro',))
    for page,(key,caption) in WILDLIFE.items():
        if key not in positions or page in known:
            continue
        row=db.execute("""SELECT s.*,r.day,r.page AS raw,g.geometry
            FROM full.candidates s JOIN responses r ON s.page=r.pageid JOIN geo.shapes g ON g.id=s.shape
            WHERE s.page=? AND s.key=? AND s.type='object' AND s.buffer_m>75""",(page,key)).fetchone()
        if not row:
            continue
        p=json.loads(gzip.decompress(row['raw']))
        record=image_record(p,row['day'])
        if isinstance(record,str) or record['file'] in known or not tag_confirmed(row,p):
            continue
        geom=sh.from_geojson(gzip.decompress(row['geometry']))
        if not sh.contains_xy(geom,row['lon'],row['lat']):
            continue
        pin=positions[key]
        tag_gap=distance(pin['lat'],pin['lon'],row['lat'],row['lon'])
        target=ASSETS/(str(page)+'.jpg')
        data=dict(record,key=key,source='Commons · wildlife record',
                  evidence='The wildlife observation is geotagged inside the mapped shoreline. It shows the animal.',
                  evidenceUrl=record['creditUrl'],lang=None,geotag='object',tagLat=row['lat'],
                  tagLon=row['lon'],shape=row['shape'],caption=caption,distance_m=round(tag_gap),
                  relation='wildlife',shared=1,image='/deep-media/'+target.name if target.is_file() else record['thumb'])
        yield 7+30*target.is_file(),data
    db.close()


def depicts(atlas,known):
    path=RAW/'depicts.json'
    if not path.exists():
        return
    subjects=json.loads(path.read_bytes())
    keys={k for k,q,p in subjects.values()}
    labels=aliases([p for p in atlas if p['key'] in keys])
    pins={p['key']:p for p in atlas if p['key'] in keys}
    # Manually reviewed island groups, long islands and named shoreline
    # features on Lanai where the file lacks a close coordinate.
    exceptions={
        ('n2193727','Q326951'),('n2964512','Q26716188'),('n2182571','Q1509894'),
        ('n5851303','Q49659201'),('n5848167','Q49650061'),('n2018529','Q756774'),
    }
    db=db_ro(CACHE)
    for key,qid,pid in subjects.values():
        if key not in labels or pid in known:
            continue
        raw=db.execute('SELECT day,page FROM responses WHERE pageid=?',(pid,)).fetchone()
        if not raw:
            continue
        page=json.loads(gzip.decompress(raw['page']))
        pin=pins[key]
        gaps=[distance(c['lat'],c['lon'],pin['lat'],pin['lon']) for c in page.get('coordinates',[])]
        if (not gaps or min(gaps)>1500) and (key,qid) not in exceptions:
            continue
        record=image_record(page,raw['day'])
        if isinstance(record,str) or record['file'] in known:
            continue
        file=record['file']
        meta=page['imageinfo'][0]['extmetadata']
        categories=meta.get('Categories',{}).get('value','')
        if SKIP.search(file+'|'+categories) or BANNED.search(file) or file.startswith('Men on '):
            continue
        if not direct_match(labels[key],file):
            continue
        target=ASSETS/(str(pid)+'.jpg')
        out=dict(record,key=key,lang=None,shape=None,geotag=None,tagLat=None,tagLon=None,
                 relation='subject',distance_m=None,caption=readable_title(file),shared=1,
                 image='/deep-media/'+target.name if target.is_file() else record['thumb'],
                 source='Commons · depicted subject',evidenceUrl=record['creditUrl'],
                 evidence=f'The file title includes the place name. Commons lists Wikidata item {qid} as a subject.')
        yield 16+2*bool(SCENERY.search(file))+(record['width']>=900)+30*target.is_file(),out
    db.close()


def compile_media():
    atlas,known=inputs()
    eligible={row['key'] for row in atlas}
    db=db_ro(PICKS)
    db.execute('ATTACH DATABASE ? AS mediafile',(CACHE.as_uri()+'?mode=ro',))
    sql='SELECT c.*,r.day,r.page AS raw FROM candidates c JOIN mediafile.responses r ON c.page=r.pageid'
    # Read one consistent snapshot and release the metadata cache before
    # ranking so that a refresh can run alongside a staged build.
    candidates=list(db.execute(sql))
    db.close()
    keys={r['key'] for r in candidates}
    labels=aliases([r for r in atlas if r['key'] in keys])
    bins=nearby_index()
    pool=list(wildlife(atlas,known))+list(depicts(atlas,known))
    reasons=collections.Counter()
    for row in candidates:
        if row['key'] not in eligible:
            continue
        p=json.loads(gzip.decompress(row['raw']))
        if p.get('ns')!=6 or not p.get('imageinfo'):
            reasons['not a file']+=1
            continue
        item=image_record(p,row['day'])
        if isinstance(item,str):
            reasons[item]+=1
            continue
        if item['commons_id'] in known or item['file'] in known:
            continue
        candidate=describe(row,item,p,labels[row['key']],bins)
        if isinstance(candidate,str):
            reasons[candidate]+=1
        else:
            pool.append(candidate)
    used=set()
    rows={}
    for score,row in sorted(pool,key=lambda pair:(-pair[0],pair[1]['commons_id'],pair[1]['key'])):
        if row['commons_id'] in used or row['key'] in rows:
            continue
        used.add(row['commons_id'])
        rows[row['key']]=row
    print('Rejected',reasons,flush=True)
    print('Verified',len(rows),collections.Counter(row['source'] for row in rows.values()),flush=True)
    return rows


def build(path):
    rows=compile_media()
    if not rows:
        raise ValueError('No qualified photos')
    tmp=path.with_suffix('.building')
    db=sqlite3.connect(tmp)
    db.execute('DROP TABLE IF EXISTS media')
    db.executescript(SCHEMA)
    names=list(next(iter(rows.values())))
    db.executemany('INSERT INTO media ('+','.join(names)+') VALUES ('+
                   ','.join(':'+n for n in names)+')',rows.values())
    db.commit()
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    db.close()
    tmp.replace(path)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    args=parser.parse_args()
    build(RAW/'test.sqlite' if args.stage else BOOK)
