"""Create a separate index for geographically and locally documented island photographs."""
import argparse
import collections
import gzip
import json
import re
import sqlite3
from urllib.parse import urlsplit

if __package__:
    from .book_media_build import image_record, reference_tokens, words
    from .local_media_fetch import ASSETS, BANNED, DATA, INDEX, OUTPUT, RAW, article_rows, db_ro, existing, geo_rows
else:
    from book_media_build import image_record, reference_tokens, words
    from local_media_fetch import ASSETS, BANNED, DATA, INDEX, OUTPUT, RAW, article_rows, db_ro, existing, geo_rows


SCHEMA="""
CREATE TABLE media(
    key TEXT PRIMARY KEY,
    image TEXT NOT NULL, credit TEXT NOT NULL, creditUrl TEXT NOT NULL,
    license TEXT NOT NULL, licenseUrl TEXT NOT NULL, file TEXT NOT NULL,
    thumb TEXT NOT NULL, original TEXT NOT NULL, source TEXT NOT NULL,
    retrieved TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
    artist TEXT NOT NULL, commons_id INTEGER NOT NULL UNIQUE, shared INTEGER NOT NULL,
    caption TEXT, evidence TEXT NOT NULL, evidenceUrl TEXT NOT NULL,
    lang TEXT, shape INTEGER, geotag TEXT, tagLat REAL, tagLon REAL
);
"""

LANG={
    'sv':'Swedish','fi':'Finnish','da':'Danish','nn':'Norwegian Nynorsk','no':'Norwegian',
    'nb':'Norwegian Bokmål','is':'Icelandic','fo':'Faroese','de':'German','fr':'French',
    'es':'Spanish','pt':'Portuguese','it':'Italian','id':'Indonesian','nl':'Dutch',
    'ja':'Japanese','ko':'Korean','zh':'Chinese','el':'Greek','ru':'Russian',
    'vi':'Vietnamese','ms':'Malay','tl':'Tagalog','hr':'Croatian','et':'Estonian',
    'pl':'Polish','lt':'Lithuanian','lv':'Latvian','th':'Thai','ar':'Arabic',
    'uk':'Ukrainian','cy':'Welsh','ga':'Irish','tr':'Turkish','eu':'Basque',
    'ca':'Catalan','gl':'Galician','ceb':'Cebuano','fa':'Persian','eo':'Esperanto',
    'he':'Hebrew','zh-min-nan':'Southern Min','cs':'Czech','ro':'Romanian'
}

SKIP=re.compile(
    r'\b(?:gravestone|tombstone|inscription|graffiti|selfie|selfies|portraits?|signature|license plate|'
    r'passport|invoice|diploma|ticket|diagram|maps?|relief map|flags?|coat of arms|children|models|'
    r'clothing optional|genitalia|nudist|erotic|nudists|schoolgirls?|schoolboys?|graves? of|'
    r'cutaway|artwork|fresco|paintings?|documentation|copyright violations?|pornography|'
    r'iNaturalist|GBIF|DVIDS|US Army|ship identification|species of|zoological|'
    r'underwater|under water|dive sites|fish of|divers?|insects? in|specimens?|'
    r'persons?|nude|nudity|portraits?|land registry|letters of|military maps|interior|'
    r'anatomy|tattoos?|statues?|monument to|nudes|portraits of|tomb of|drawings?|'
    r'book covers?|schematic|historic maps?|oil on canvas|postcards?|illustrations?|'
    r'gps tracks?|postage stamps?|plaque|remains of|birthplace of|memorials? to|'
    r'galleries|garden flowers|photographs of people|text on|street signs|'
    r'bus stops?|plates of|billboards?|museum objects|list of|rail vehicles|buses in|'
    r'shuttle bus|bus stations?|primary schools?|high schools?|military exercise|'
    r'painted panels|dioramas?|tombs?|interiors? of|inside the|scale models?|city maps|'
    r'cars in|advertisements?|stained glass|text in|stamps of|toponyms|charts of|'
    r'lithographs?|archive files|watermarked|file awaiting review|photos of people)\b',re.I)

DISTANT=re.compile(
    r'\b(?:ISS\d+|ISS Expedition|ISS photographs|Earth observations|STS\d+|'
    r'view of earth|NASA|satellite|Landsat|MODIS|GOES|NOAA|Sentinel-2)\b',re.I)

GENERIC_NAMES=set('''eilean holm skerry skerries eiland holmen eilanden eilandje
    stora liten lilla sletta stor holmar store lille archipel skar fyr saar oya
    skaret islote saaristo penisola ilot annos pulo kapuloan land inseln
    geograph panoramio flickr unsplash geotagged photo camera pictures'''.split())

SCENERY=re.compile(
    r'\b(?:islands?|atolls?|islets?|harbou?rs?|aerial|coast|beach|port|'
    r'panorama|piers?|boats?|villages?|lighthouses?|harbou?rs?|marinas?|'
    r'shore|sea|river|lake|landscapes?|cliffs?|trees?|bays?|coves?|seascape|sunrise|sunset|'
    r'twilight|dusk|sand|castles?|beachfront|dunes?|ch[aâ]teau|lagoo?ns?|coastal|'
    r'puerto|riva|parque|pointe|c[aâ]p|kyst|lagune|torre|vista|playas?|ocaso|'
    r'flight|view|ocean|bridge|coastline|jetty|rocky|mountain|nature|houses|'
    r'îles?|islas?|isola|insel|saar[ei]|archipel|skärgård|strand|fyren?|fjord|satama|'
    r'ranta|plage|playa|pulau|båtar|majakka|höfn|paysage|leuchtturm|kust|öar|'
    r'küste|meer|kyrka|ö|insel|港|島|海岸|海水浴場)\b',re.I)


def tag_confirmed(row,page):
    for coord in page.get('coordinates',[]):
        if (coord.get('type')==row['type']
                and abs(coord['lat']-row['lat'])<.000001
                and abs(coord['lon']-row['lon'])<.000001):
            return True
    return False


def readable_title(file):
    """Use a descriptive file title when available, without platform boilerplate."""
    s=re.sub(r'\.(jpg|jpeg)$','',file,flags=re.I)
    s=re.sub(r'\s*-?\s*(?:panoramio|geograph.org.uk|flickr)(?:\s*[-(].*)?$','',s,flags=re.I)
    s=re.sub(r'\s*\(\d{5,}\)$','',s).strip()
    if re.search(r'\d{6}|\b(?:img|dsc|dscn|pic|pxl|sam|PXL|iphone|canon|photo|thumb)\s*[-_]?\d',s,re.I):
        return None
    if len(s)>100 or len(s)<8 or len(words(s))<2 or '<' in s or '>' in s:
        return None
    return s


def description(row,page,record):
    file=record['file']
    cats=page['imageinfo'][0]['extmetadata'].get('Categories',{}).get('value','')
    if SKIP.search(file+'|'+cats) or BANNED.search(file):
        return 'unsuitable category'
    info=reference_tokens(page)
    match=words(row['name'])
    local_title=''
    if row.get('title'):
        local_title=re.split(r'[(,（]',row['title'])[0].strip()
        match.update(words(local_title))
    identity=bool((match-GENERIC_NAMES) & info)
    # Chinese and Japanese file titles often join the island name directly
    # with a word such as port. Exact character sequences avoid word breaks.
    if len(local_title)>=2 and re.search('[一-鿿ぁ-んァ-ン가-힣]',local_title):
        identity|=local_title in file or local_title in cats
    scenery=bool(SCENERY.search(file+' '+cats))
    caption=readable_title(file)
    score=2*identity+scenery+(record['width']>=900)+(.95<record['width']/record['height']<2.45)
    out=dict(record,key=row['key'],lang=None,caption=caption,shape=None,
             geotag=None,tagLat=None,tagLon=None,shared=1)
    if row.get('type'):
        if not tag_confirmed(row,page):
            return 'coordinate changed'
        if DISTANT.search(file+' '+cats) or 'capella c' in file.casefold():
            return 'regional satellite view'
        if not identity and not scenery:
            return 'weak scene signal'
        subject=row['type']=='object'
        if not subject and not identity and not SCENERY.search(file):
            return 'camera lacks scene clue'
        if not identity and re.search(r'\b(?:island|isle|islet|islands|insel|isla|ile)\b',file,re.I):
            return 'different island name possible'
        if not subject and not scenery and not (words(file) & (match-GENERIC_NAMES)):
            return 'camera lacks specific title'
        if not subject and re.search(r'\b(?:aircraft|aerial|flight|helicopter|airplane|bird.s.eye|drone|aeroplane|luftbild|flygfoto)\b',file+'|'+cats,re.I):
            return 'aerial camera'
        label='Subject' if subject else 'Camera'
        evidence=('The subject coordinates fall within the mapped island shoreline.' if subject else
                  'The camera was geotagged within the mapped shoreline. The view may face offshore.')
        out.update(source=f'Commons · {label.lower()} location',evidence=evidence,
                   evidenceUrl=record['creditUrl'],shape=row['shape'],geotag=row['type'],
                   tagLat=row['lat'],tagLon=row['lon'])
        score+=4 if subject else 1
    else:
        if not identity:
            return 'article lacks name clue'
        lang=row['lang']
        if urlsplit(row['url']).netloc!=lang+'.wikipedia.org':
            return 'unknown article source'
        label=LANG.get(lang,lang.upper())
        out.update(source=f'{label} Wikipedia',lang=lang,evidenceUrl=row['url'],
                   evidence=f'Image linked to the {label} article “{row["title"]}”.')
        if row['method']=='linked P18':
            out.update(source='Wikidata · article link',
                       evidence=f'Wikidata lists this image for {row["qid"]}, linked from the {label} article “{row["title"]}”.')
        elif row['method']=='page image + Wikidata':
            out.update(evidence=f'The {label} Wikipedia article linked to {row["qid"]} uses this image.')
        score+=3
    path=ASSETS/(str(record['commons_id'])+'.jpg')
    out['image']='/local-media/'+path.name if path.is_file() else record['thumb']
    if path.is_file():
        score+=10
    return score,out


def compile_records(tier=1):
    known,places=existing()
    db=db_ro(INDEX)
    pool=[]
    rejects=collections.Counter()
    candidates=article_rows()+geo_rows(tier)
    for row in candidates:
        if row['key'] in places:
            continue
        result=db.execute('SELECT date,page FROM responses WHERE ref=?',(row['ref'],)).fetchone()
        if not result:
            continue
        page=json.loads(gzip.decompress(result[1]))
        if page.get('ns')!=6 or not page.get('imageinfo'):
            rejects['not a Commons photograph']+=1
            continue
        record=image_record(page,result[0])
        if isinstance(record,str):
            rejects[record]+=1
            continue
        if record['commons_id'] in known or record['file'] in known:
            rejects['already in atlas']+=1
            continue
        item=description(row,page,record)
        if isinstance(item,str):
            rejects[item]+=1
            continue
        pool.append(item)
    db.close()
    taken=set()
    rows={}
    for score,row in sorted(pool,key=lambda pair:(-pair[0],pair[1]['commons_id'])):
        if row['commons_id'] in taken or row['key'] in rows:
            continue
        rows[row['key']]=row
        taken.add(row['commons_id'])
    print('Rejected candidates',rejects,flush=True)
    print('New photographs',len(rows),collections.Counter(r['source'] for r in rows.values()),flush=True)
    return rows


def build(tier,path):
    rows=compile_records(tier)
    if not rows:
        raise ValueError('No records')
    temp=path.with_suffix('.building')
    db=sqlite3.connect(temp)
    db.execute('DROP TABLE IF EXISTS media')
    db.executescript(SCHEMA)
    fields=list(next(iter(rows.values())))
    db.executemany('INSERT INTO media ('+','.join(fields)+') VALUES ('+
                   ','.join(':'+f for f in fields)+')',rows.values())
    db.commit()
    assert db.execute('PRAGMA quick_check').fetchone()==('ok',)
    db.close()
    temp.replace(path)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    parser.add_argument('--tier',type=int,default=3)
    args=parser.parse_args()
    build(args.tier,RAW/'test.sqlite' if args.stage else OUTPUT)
