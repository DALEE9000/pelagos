"""Check additional island identifiers for explicit image or depicts statements."""
import gzip
import json
import time
from urllib.error import HTTPError
from urllib.parse import unquote,urlsplit

if __package__:
    from .book_media_depicts import request
    from .book_media_fetch import photo
    from .deep_media_geo import DATA, RAW, db_ro, inputs
    from .local_media_extra import fresh
    from .local_qids import query
else:
    from book_media_depicts import request
    from book_media_fetch import photo
    from deep_media_geo import DATA, RAW, db_ro, inputs
    from local_media_extra import fresh
    from local_qids import query


def image_statements(group):
    names=' '.join('wd:'+q for q in group)
    results=query('SELECT ?q ?image WHERE { VALUES ?q { '+names+' } ?q wdt:P18 ?image }')
    out={}
    for r in results:
        q=r['q'].rsplit('/',1)[-1]
        name=unquote(urlsplit(r['image']).path.rsplit('/',1)[-1]).replace('_',' ')
        if photo(name):
            out.setdefault(q,[]).append('File:'+name)
    return out


def collect():
    active={r['key']:r for r in inputs()[0]}
    extra={q:r['key'] for q,r in fresh().items() if r['key'] in active}
    db=db_ro(DATA/'names2.sqlite')
    names={q:'n'+str(gid) for q,gid in db.execute(
        'SELECT wikidata,id FROM names WHERE wikidata IS NOT NULL') if 'n'+str(gid) in active}
    db.close()
    print('Island entities',len(names),'additional',len(extra),flush=True)
    groups=[]
    for path in (RAW.parent/'book_media'/'depicts').glob('*.json.gz'):
        data=json.loads(gzip.decompress(path.read_bytes()))
        groups.extend((names[q],q,'P180',f) for q,files in data.items() if q in names for f in files)
    keys=sorted(extra)
    print('Previous candidates',len(groups),flush=True)
    for prop,run in [('P18',image_statements),('P180',request)]:
        for j in range(0,len(keys),8500):
            target=RAW/(prop+'-'+str(j)+'.json')
            if target.exists():
                items=json.loads(target.read_bytes())
            else:
                try:
                    items=run(keys[j:j+8500])
                except HTTPError as err:
                    if err.code==429:
                        print('Rate-limited. Resume after',err.headers.get('Retry-After'),flush=True)
                        break
                    raise
                print(prop,j,len(items),flush=True)
                target.write_text(json.dumps(items,ensure_ascii=False),'utf8')
                time.sleep(11)
            groups.extend((extra[q],q,prop,f) for q,files in items.items() if q in extra for f in files)
    print('Total candidate files',len(groups),flush=True)
    (RAW/'items.json').write_text(json.dumps(groups,ensure_ascii=False),'utf8')


if __name__=='__main__':
    collect()
