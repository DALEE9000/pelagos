"""Read public file metadata in small batches, caching responses for offline processing."""
import argparse
import datetime
import gzip
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import time
import urllib.error
import urllib.parse as url
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'raw' / 'book_media'
RAW.mkdir(parents=True, exist_ok=True)
NAMES = ROOT / 'data' / 'names2.sqlite'
BOOK = ROOT / 'data' / 'book_media.sqlite'
THUMBS = ROOT / 'public' / 'book-media'
USER_AGENT = ('Pelagos/1.0 (local educational island catalog; via OpenAI Codex; '
              + os.environ.get('PELAGOS_CONTACT','https://openai.com/codex/') + ')')
BAD = re.compile(
    r'\b(?:maps?|locator|flag|satmap|location|carte|karte|posizione|plan|blason|coat of arms|'
    r'chart|coat of arms|heraldry|insignia|relief|seal of|emblem|diagram|outline|topographic|'
    r'mapa|cartina|locatie|bathymetry|logo|banner|antique|gravure|painting|illustration|'
    r'icon|stamp|coatofarms|localisation|mapa|ubicacion|localizzazione|cartography|transit|'
    r'karta|kartta|mapy|planimetria|карта|kaart|cartina|ortskarte|位置図|地図|txu|oclc|'
    r'historic map|drawing|planisphere|topography|overlay|sketch|atlas|scan|karte|coat-of-arms|'
    r'blankmap|position|locationmap|woodcut|portrait|naked|nude|nudist|nudes|naturist|topless)\b',
    re.I)


def photo(name):
    return bool(name and name.lower().endswith(('.jpg','.jpeg')) and not BAD.search(name.replace('_',' ')))


def photo_png(name):
    return bool(name and name.lower().endswith('.png') and not BAD.search(name.replace('_',' ')))


def title(link):
    if not link:
        return None
    return url.unquote(url.urlsplit(link).path.split('/wiki/',1)[-1]).replace('_',' ')


def names():
    with sqlite3.connect(NAMES.as_uri()+'?mode=ro',uri=True) as db:
        return [(gid,title(commons),title(wiki)) for gid,commons,wiki in db.execute(
            'SELECT id,commons,wiki FROM names WHERE commons IS NOT NULL OR wiki IS NOT NULL ORDER BY id')]


def request(address, accept='application/json'):
    """One request at a time. Respect server cooldown and retry limits."""
    req = urllib.request.Request(address,headers={'User-Agent':USER_AGENT, 'Accept-Encoding':'gzip',
                                                   'Accept':accept})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req,timeout=38) as f:
                data=f.read()
                if f.headers.get('Content-Encoding')=='gzip':
                    data=gzip.decompress(data)
                if not accept.endswith('json'):
                    return data
                response=json.loads(data)
                if 'error' not in response:
                    return response
                if response['error']['code'] not in ('maxlag','ratelimited','readonly'):
                    raise ValueError(response['error'])
                pause=max(10.0,float(f.headers.get('Retry-After','0')))
        except urllib.error.HTTPError as exc:
            if exc.code not in (429,500,502,503,504):
                raise
            pause=max(10.0,float(exc.headers.get('Retry-After','0')))
            print(exc.code,'cooldown',pause,flush=True)
        except (TimeoutError,ConnectionError,urllib.error.URLError) as exc:
            pause=10
            print('Connection issue',exc,flush=True)
        time.sleep(max(pause,2 ** (attempt+3)))
    raise RuntimeError('Server unavailable after cooldowns. Run again to resume.')


def query(items,kind):
    args=dict(action='query',format='json',formatversion=2,redirects=1,maxlag=5,
              titles='|'.join(items))
    if kind.startswith('wiki'):
        site='en.wikipedia.org'
        args.update(prop='pageimages',piprop='name',pilimit=50,pilicense='free')
    else:
        site='commons.wikimedia.org'
        args.update(prop='imageinfo',iiprop='url|size|mime|extmetadata',iiurlwidth=960,
                    iiextmetadatalanguage='en',iiextmetadatafilter=
                    'LicenseShortName|LicenseUrl|Artist|Attribution|Copyrighted|Restrictions|ImageDescription|Categories')
    return 'https://'+site+'/w/api.php?'+url.urlencode(args)


def batches(items,kind):
    items=sorted(set(items))
    random.Random(913).shuffle(items)
    while items:
        n=min(50,len(items))
        while n>1 and len(query(items[:n],kind))>6400:
            n-=1
        yield items[:n]
        items=items[n:]


def fetch(items,kind,limit=None):
    tasks=list(batches(items,kind))
    folder=RAW/kind
    folder.mkdir(exist_ok=True)
    print(kind,len(items),'titles in',len(tasks),'batches',flush=True)
    for i,block in enumerate(tasks[:limit]):
        path=folder/f'{i:04d}.json.gz'
        if path.exists():
            prior=json.loads(gzip.decompress(path.read_bytes()))
            if prior['requested']==block:
                continue
        try:
            src=request(query(block,kind))
        except (ValueError,urllib.error.HTTPError) as exc:
            print('skipped',i,exc,flush=True)
            if getattr(exc,'code',0) not in (400,414):
                raise
            continue
        now=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        payload=dict(requested=block,query=src['query'],date=now)
        partial=path.with_suffix('.tmp')
        partial.write_bytes(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),compresslevel=1))
        partial.replace(path)
        count=sum(bool(p.get('pageimage' if kind.startswith('wiki') else 'imageinfo')) for p in src['query']['pages'])
        print(now,kind,i+1,'/',len(tasks),'hits',count,'/',len(block),flush=True)
        time.sleep(.75)


def entries(kind):
    for path in sorted((RAW/kind).glob('*.json.gz')):
        src=json.loads(gzip.decompress(path.read_bytes()))
        query=src['query']
        redirects={r['from']:r['to'] for key in ('normalized','redirects') for r in query.get(key,[])}
        pages={p.get('title'):p for p in query['pages']}
        for name in src['requested']:
            actual=name
            for _ in range(4):
                if actual not in redirects:
                    break
                actual=redirects[actual]
            if actual in pages:
                yield name,pages[actual],src['date']


def page_images(group='wiki'):
    return {name:'File:'+p['pageimage'].replace('_',' ') for name,p,_ in entries(group)
            if photo(p.get('pageimage'))}


def additional_sources():
    if __package__:
        from .book_media_depicts import selections
    else:
        from book_media_depicts import selections
    return selections()


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('groups',nargs='+',choices=('direct','wiki','extra','wiki_retry','retry','depicted','png'))
    arg.add_argument('--limit',type=int)
    args=arg.parse_args()
    catalog=names()
    files={file for _,file,_ in catalog if photo(file)}
    for group in args.groups:
        if group=='direct':
            batch=files
        elif group=='png':
            batch={file for _,file,_ in catalog if photo_png(file)}
        elif group=='wiki':
            batch={wiki for _,file,wiki in catalog if wiki and file not in files}
        elif group=='extra':
            batch=set(page_images().values())-files
        elif group=='wiki_retry':
            from book_media_build import image_record
            usable={name for name,p,date in entries('direct') if isinstance(image_record(p,date),dict)}
            batch={wiki for _,file,wiki in catalog if wiki and photo(file) and file not in usable}
        elif group=='retry':
            batch=set(page_images('wiki_retry').values())-files-set(page_images().values())
        else:
            batch=(set(additional_sources().values())-files-set(page_images().values())
                   -set(page_images('wiki_retry').values()))
        fetch(batch,group,args.limit)
