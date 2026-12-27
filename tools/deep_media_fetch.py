"""Use timed Commons API batches and a persistent cache for credited local imagery."""
import argparse
import collections
import datetime
import gzip
import json
import sqlite3
import time
import urllib.parse

if __package__:
    from .deep_media_geo import RAW, db_ro
    from .local_media_fetch import INDEX, api_query, request, photo
else:
    from deep_media_geo import RAW, db_ro
    from local_media_fetch import INDEX, api_query, request, photo


CACHE=RAW/'responses.sqlite'
PICKS=RAW/'candidates.sqlite'


def responses():
    db=sqlite3.connect(CACHE,timeout=40)
    db.execute('CREATE TABLE IF NOT EXISTS responses(pageid INTEGER PRIMARY KEY, day TEXT, page BLOB)')
    if INDEX.exists() and db.execute('SELECT count(*) FROM responses').fetchone()[0]==0:
        source=db_ro(INDEX)
        def prior():
            for row in source.execute('SELECT date,page FROM responses'):
                p=json.loads(gzip.decompress(row['page']))
                if p.get('pageid') and 'coordinates' in p:
                    yield p['pageid'],row['date'],row['page']
        db.executemany('INSERT OR IGNORE INTO responses VALUES(?,?,?)',prior())
        db.commit()
        source.close()
    return db


def ordering():
    db=db_ro(PICKS)
    # Prefer the nearest subject tags. Camera tags locate the photographer,
    # and hence need tighter limits than the subject coordinates.
    hits=collections.defaultdict(dict)
    for key,pid,kind,gap in db.execute('SELECT key,page,type,distance FROM candidates'):
        score=gap if kind=='object' else 1.5*gap+30
        hits[key][pid]=min(score,hits[key].get(pid,1e6))
    db.close()
    return {key:sorted(row.items(),key=lambda p:(p[1],p[0])) for key,row in hits.items()}


def batch(ids):
    fields=[str(i) for i in ids]
    try:
        items=request(api_query(fields,'geo'))['query']['pages']
    except ValueError as exc:
        if 'urlparamnormal' not in str(exc):
            raise
        # Some non-photographic formats prevent thumbnail generation.
        # Ask for titles alone before retrying normal photographic files.
        time.sleep(.75)
        args=dict(action='query',format='json',formatversion=2,maxlag=5,
                  pageids='|'.join(fields))
        info=request('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(args))['query']
        titles=[str(p['pageid']) for p in info['pages'] if photo(p.get('title'))]
        if not titles:
            return {}
        time.sleep(.75)
        try:
            items=request(api_query(titles,'geo'))['query']['pages']
        except ValueError as err:
            if 'urlparamnormal' not in str(err):
                raise
            if len(titles)==1:
                return {}
            time.sleep(.75)
            first=batch(titles[:len(titles)//2])
            time.sleep(.75)
            return first|batch(titles[len(titles)//2:])
    return {p['pageid']:p for p in items if p.get('pageid')}


def fetch(rounds,limit,cutoff):
    store=responses()
    done={r[0] for r in store.execute('SELECT pageid FROM responses')}
    choices=ordering()
    if rounds>1:
        if __package__:
            from .deep_media_build import compile_media
        else:
            from deep_media_build import compile_media
        covered=set(compile_media())
    else:
        covered=set()
    wants={}
    for key,hits in choices.items():
        if key in covered:
            continue
        for pid,score in hits[:rounds]:
            if pid not in done and score<=cutoff:
                wants[pid]=min(wants.get(pid,1e6),score)
    listing=sorted(wants,key=lambda pid:(wants[pid],pid))[:limit]
    print('Round',rounds,'unique requests',len(listing),'cached',len(done),flush=True)
    t=time.monotonic()
    for i in range(0,len(listing),50):
        chunk=listing[i:i+50]
        items=batch(chunk)
        now=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        for pid in chunk:
            value=gzip.compress(json.dumps(items.get(pid,{}),ensure_ascii=False).encode(),compresslevel=2)
            store.execute('INSERT OR IGNORE INTO responses VALUES(?,?,?)',(pid,now,value))
        store.commit()
        if i%250==0 or i+50>=len(listing):
            print(round(time.monotonic()-t,1),'s, remaining',max(0,len(listing)-i-50),
                  'max weighted distance',round(wants[chunk[-1]]),flush=True)
        time.sleep(.7)
    store.close()


def fetch_items():
    if __package__:
        from .deep_media_build import aliases, direct_match, inputs, SCENERY, SKIP, BANNED, words
    else:
        from deep_media_build import aliases, direct_match, inputs, SCENERY, SKIP, BANNED, words
    items=json.loads((RAW/'items.json').read_bytes())
    keys={k for k,q,p,f in items}
    targets=[r for r in inputs()[0] if r['key'] in keys]
    labels=aliases(targets)
    grouped=collections.defaultdict(list)
    uses=collections.defaultdict(set)
    for key,qid,prop,file in items:
        if (prop!='P180' or key not in labels or not photo(file) or SKIP.search(file)
                or BANNED.search(file) or qid in ('Q928','Q38646')):
            continue
        uses[file].add(key)
        score=(6*bool(direct_match(labels[key],file))+2*bool(SCENERY.search(file))+
               bool(words(file) & words(' '.join(labels[key]))))
        grouped[key].append((score,file,qid))
    chosen={}
    for key,files in grouped.items():
        selected=[f for f in sorted(files,reverse=True) if len(uses[f[1]])==1]
        for score,file,qid in selected[:3]:
            chosen[file]=(key,qid)
    path=RAW/'depicts.json'
    stored=json.loads(path.read_bytes()) if path.exists() else {}
    pending=sorted(file for file in chosen if file not in stored)
    print('Depiction metadata to verify',len(pending),flush=True)
    store=responses()
    while pending:
        count=min(50,len(pending))
        while count>1 and len(api_query(pending[:count],'articles'))>6200:
            count-=1
        titles,pending=pending[:count],pending[count:]
        data=request(api_query(titles,'articles'))['query']
        redirects={e['from']:e['to'] for step in ('normalized','redirects') for e in data.get(step,[])}
        available={p.get('title'):p for p in data.get('pages',[])}
        day=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        for file in titles:
            key,qid=chosen[file]
            title=file
            for _ in range(3):
                title=redirects.get(title,title)
            p=available.get(title,{})
            if not p.get('pageid') or p.get('ns')!=6:
                continue
            raw=gzip.compress(json.dumps(p,ensure_ascii=False).encode(),compresslevel=2)
            store.execute('INSERT OR IGNORE INTO responses VALUES(?,?,?)',(p['pageid'],day,raw))
            stored[file]=(key,qid,p['pageid'])
        store.commit()
        path.write_text(json.dumps(stored,ensure_ascii=False),'utf8')
        time.sleep(.75)
    store.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--round',type=int,default=1)
    parser.add_argument('--limit',type=int)
    parser.add_argument('--cutoff',type=float,default=850)
    parser.add_argument('--items',action='store_true')
    args=parser.parse_args()
    if args.items:
        fetch_items()
    else:
        fetch(args.round,args.limit,args.cutoff)
