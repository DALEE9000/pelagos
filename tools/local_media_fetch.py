"""Batch and cache public image metadata for geotagged and local-language island scenes."""
import argparse
import collections
import datetime
import gzip
import json
from pathlib import Path
import re
import sqlite3
import time
import urllib.parse

if __package__:
    from .book_media_fetch import photo, request
else:
    from book_media_fetch import photo, request

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'raw'/'local_media'
RAW.mkdir(parents=True,exist_ok=True)
DATA=ROOT/'data'
OUTPUT=DATA/'local_media.sqlite'
ASSETS=ROOT/'public'/'local-media'
PAGES=ROOT/'raw'/'local_text'/'matches.sqlite'
INDEX=RAW/'cache.sqlite'
BANNED=re.compile(
    r'\b(?:mapy|karta|karten|kartta|cartina|location|plan|relief|logo|stamp|subdivision|blank|'
    r'coat of arms|posizione|coatofarms|flag|locator|environs|woodcut|planimetria|isole del|'
    r'flagge|kart|penning|afbeelding|escudo|blankmap|annotated|diagram|outline|bathymetry|atlas|'
    r'flagg|kartor|ortskarte|карта|térkép|marker|screenshot|blemish|postkarte|kaart|ocean floor)\b',re.I)


def db_ro(path):
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=40)
    db.row_factory=sqlite3.Row
    return db


def existing():
    db=db_ro(DATA/'book_media.sqlite')
    known={id for id, in db.execute('SELECT commons_id FROM media')}
    places={'n'+str(id) for id, in db.execute('SELECT gid FROM media')}
    earlier={img for img, in db.execute('SELECT image FROM media')}
    db.close()
    db=db_ro(DATA/'factbook.sqlite')
    # A previous build of the factbook may already contain local_media rows.
    for key,image in db.execute('SELECT key,image FROM entries WHERE photos=1'):
        if image and (image in earlier or image.startswith(('/book-media/','/assets/'))):
            places.add(key)
    db.close()
    for item in json.loads((DATA/'photos.json').read_text('utf8')).values():
        if item.get('file'):
            known.add(item['file'].replace('_',' '))
    return known,places


def article_rows():
    if not PAGES.exists():
        return []
    _,places=existing()
    db=db_ro(PAGES)
    db.execute("ATTACH DATABASE ? AS fb", ((DATA/'factbook.sqlite').as_uri()+'?mode=ro',))
    rows=[]
    sql="""SELECT p.key,p.lang,p.title,p.url,p.image,p.method,p.page,p.qid,e.name
           FROM pages p JOIN fb.entries e ON p.key=e.key
           WHERE p.image IS NOT NULL AND p.lang<>'en'
             AND (p.key GLOB 'n[0-9]*' OR p.key GLOB 'n-[0-9]*' OR p.key GLOB 'g[0-9]*')"""
    for r in db.execute(sql):
        file=r['image'].replace('_',' ')
        if r['key'] in places or not photo(file) or BANNED.search(file):
            continue
        rows.append(dict(r,ref='File:'+file))
    eligible={r[0] for r in db.execute('SELECT key FROM fb.entries')}
    db.close()
    for filename in ('additional_pictures.json','linked_pictures.json'):
        source=RAW/filename
        if not source.exists():
            continue
        for r in json.loads(source.read_bytes()):
            file=r['image'].replace('_',' ')
            if r['key'] not in eligible or r['key'] in places or not photo(file) or BANNED.search(file):
                continue
            rows.append(dict(r,ref='File:'+file))
    usage=collections.defaultdict(set)
    entities=collections.defaultdict(set)
    direct=collections.defaultdict(set)
    for row in rows:
        usage[row['ref']].add(row['key'])
        entities[row['ref']].add(row['qid'])
        if row['key'].startswith('n') and row['method'] in (
                'page image + Wikidata','Wikidata','Wikidata + coordinates'):
            direct[row['ref']].add(row['key'])
    unique={}
    for row in rows:
        ref=row['ref']
        # A separately named coastline and a gazetteer atoll can refer to
        # one item. Prefer a unique direct item link for that same entity.
        resolved=(len(entities[ref])==1 and row['qid'] and direct[ref]=={row['key']})
        if len(usage[ref])==1 or resolved:
            unique.setdefault((row['key'],row['lang'],row['ref']),row)
    return list(unique.values())


def geo_rows(tier=1):
    local=RAW/'candidates.sqlite'
    if not local.exists():
        return []
    known,places=existing()
    db=db_ro(local)
    hits=collections.defaultdict(list)
    for r in db.execute("""SELECT * FROM candidates
                            ORDER BY key, type DESC, min(buffer_m,200) DESC, page DESC"""):
        key=r['key']
        if key in places or r['page'] in known:
            continue
        bucket=hits[key]
        if len(bucket)<tier and not any(v['page']==r['page'] for v in bucket):
            bucket.append(dict(r,ref=str(r['page'])))
    db.close()
    return [r for choices in hits.values() for r in choices]


def api_query(block,mode):
    args=dict(action='query',format='json',formatversion=2,maxlag=5,
              prop='imageinfo|coordinates',iiprop='url|size|mime|extmetadata',
              colimit=500,coprimary='all',coprop='type|name|dim',iiurlwidth=960,
              iiextmetadatalanguage='en',iiextmetadatafilter=
              'LicenseShortName|LicenseUrl|Artist|Attribution|Copyrighted|Restrictions|ImageDescription|Categories')
    args['pageids' if mode=='geo' else 'titles']='|'.join(block)
    if mode!='geo':
        args['redirects']=1
    return 'https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(args)


def fetch(mode,tier=1,limit=None):
    store=sqlite3.connect(INDEX,timeout=45)
    store.execute('CREATE TABLE IF NOT EXISTS responses(ref TEXT PRIMARY KEY,date TEXT,page BLOB)')
    done={ref for ref, in store.execute('SELECT ref FROM responses')}
    if tier>1 and mode=='geo':
        if __package__:
            from .local_media_build import compile_records
        else:
            from local_media_build import compile_records
        occupied=set(compile_records(tier-1))
    else:
        occupied=set()
    candidates=geo_rows(tier) if mode=='geo' else article_rows()
    listing=list(dict.fromkeys(a['ref'] for a in candidates if a['key'] not in occupied and a['ref'] not in done))
    if limit is not None:
        listing=listing[:limit]
    print(mode,'to query',len(listing),'titles.',flush=True)
    count=0
    maximum=50
    while listing:
        n=min(maximum,len(listing))
        while n>1 and len(api_query(listing[:n],mode))>6400:
            n-=1
        block,listing=listing[:n],listing[n:]
        try:
            reply=request(api_query(block,mode))['query']
        except ValueError as exc:
            # Certain large TIFFs are not resizable. Isolate a rejected file
            # without dropping the unaffected photographs in this batch.
            if 'urlparamnormal' not in str(exc):
                raise
            if n>1:
                listing=block+listing
                maximum=n//2
                time.sleep(.8)
                continue
            reply={'pages':[]}
        maximum=min(50,n*2)
        redirects={r['from']:r['to'] for field in ('normalized','redirects') for r in reply.get(field,[])}
        pages={str(p.get('pageid') if mode=='geo' else p.get('title')):p for p in reply['pages']}
        day=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        for ref in block:
            key=ref
            for _ in range(3):
                if key in redirects:
                    key=redirects[key]
            p=pages.get(key,{})
            data=gzip.compress(json.dumps(p,ensure_ascii=False).encode(),compresslevel=2)
            store.execute('INSERT OR IGNORE INTO responses VALUES(?,?,?)',(ref,day,data))
        store.commit()
        count+=n
        print(mode,'processed',count,'remaining',len(listing),flush=True)
        time.sleep(.75)
    store.close()


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('modes',nargs='+',choices=('geo','articles'))
    arg.add_argument('--tier',type=int,default=1)
    arg.add_argument('--through',type=int,help='Include geographic fallbacks up to this tier.')
    arg.add_argument('--limit',type=int)
    args=arg.parse_args()
    for tier in range(args.tier,(args.through or args.tier)+1):
        for mode in args.modes:
            fetch(mode,tier,args.limit)
