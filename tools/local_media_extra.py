"""Find image statements on additional Wikidata items matched by local pages."""
import collections
import json
import re
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit

if __package__:
    from .local_qids import query
    from .local_media_fetch import DATA, PAGES, RAW, db_ro, existing, photo
else:
    from local_qids import query
    from local_media_fetch import DATA, PAGES, RAW, db_ro, existing, photo


def fresh():
    _,covered=existing()
    db=db_ro(DATA/'names2.sqlite')
    known={q for q, in db.execute('SELECT wikidata FROM names WHERE wikidata IS NOT NULL')}
    db.close()
    db=db_ro(PAGES)
    db.execute("ATTACH DATABASE ? AS fb", ((DATA/'factbook.sqlite').as_uri()+'?mode=ro',))
    records={}
    bykey=collections.defaultdict(set)
    byqid=collections.defaultdict(set)
    for r in db.execute("""
           SELECT p.key,p.lang,p.title,p.url,p.qid,p.method,p.page,e.name
           FROM pages p JOIN fb.entries e ON p.key=e.key
           WHERE p.qid IS NOT NULL AND p.lang<>'en' AND p.method='name + coordinates'
             AND p.offset_km<=1.25
           ORDER BY p.lang='ceb',p.lang,p.page
    """):
        key,qid=r['key'],r['qid']
        if qid in known or key in covered or not re.fullmatch('Q[0-9]+',qid):
            continue
        records.setdefault(qid,dict(r))
        bykey[key].add(qid)
        byqid[qid].add(key)
    db.close()
    return {q:row for q,row in records.items()
            if len(byqid[q])==len(bykey[row['key']])==1}


def load():
    files=RAW/'linked_items.json'
    results={}
    if files.is_file():
        results=json.loads(files.read_bytes())
    pages=fresh()
    ids=sorted(q for q in pages if q not in results)
    print('Additional Wikidata associations',len(pages),'new',len(ids),flush=True)
    for j in range(0,len(ids),9000):
        chunk=ids[j:j+9000]
        names=' '.join('wd:'+q for q in chunk)
        try:
            rows=query('SELECT ?q ?img WHERE { VALUES ?q { '+names+' } ?q wdt:P18 ?img }')
        except HTTPError as exc:
            if exc.code!=429:
                raise
            print('QLever rate-limited. Resume later. Retry-after header:',exc.headers.get('Retry-After'))
            break
        for q in chunk:
            results[q]=[]
        for row in rows:
            qid=row['q'].rsplit('/',1)[-1]
            file=unquote(urlsplit(row['img']).path.rsplit('/',1)[-1]).replace('_',' ')
            if photo(file):
                results[qid].append(file)
        print('Offset',j,'image statements',len(rows),flush=True)
        temp=files.with_suffix('.tmp')
        temp.write_text(json.dumps(results,ensure_ascii=False),'utf8')
        temp.replace(files)
        if j+9000<len(ids):
            time.sleep(8)
    selected=[dict(pages[q],image=file,method='linked P18')
              for q in pages for file in results.get(q,[])]
    print('Eligible files',len(selected))
    tmp=RAW/'linked_pictures.tmp'
    tmp.write_text(json.dumps(selected,ensure_ascii=False),'utf8')
    tmp.replace(RAW/'linked_pictures.json')


if __name__=='__main__':
    load()
