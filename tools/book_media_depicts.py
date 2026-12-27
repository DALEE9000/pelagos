"""Find more island photos through explicit Commons depicts statements (P180)."""
import gzip
import json
import collections
import re
import sqlite3
import time
import urllib.parse
import urllib.request

if __package__:
    from .book_media_fetch import RAW, NAMES, USER_AGENT, photo
else:
    from book_media_fetch import RAW, NAMES, USER_AGENT, photo

ENDPOINT='https://qlever.dev/api/wikimedia-commons'
QUERY="""
PREFIX schema: <http://schema.org/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wd: <http://www.wikidata.org/entity/>
SELECT ?island ?url WHERE {
  VALUES ?island { VALUES_HERE }
  ?file wdt:P180 ?island ; schema:contentUrl ?url .
}
"""


def locate():
    with sqlite3.connect(NAMES.as_uri()+'?mode=ro',uri=True) as db:
        return {q:gid for gid,q in db.execute(
            'SELECT id,wikidata FROM names WHERE wikidata IS NOT NULL AND commons IS NULL ORDER BY id')
            if re.fullmatch(r'Q[1-9][0-9]*',q)}


def request(items):
    values=' '.join('wd:'+q for q in items)
    body=QUERY.replace('VALUES_HERE',values).encode()
    req=urllib.request.Request(ENDPOINT, data=body, headers={
        'Content-Type':'application/sparql-query', 'User-Agent':USER_AGENT,
        'Accept':'application/sparql-results+json','Accept-Encoding':'gzip'})
    with urllib.request.urlopen(req,timeout=60) as f:
        text=f.read()
        if f.headers.get('Content-Encoding')=='gzip':
            text=gzip.decompress(text)
    rows=json.loads(text)['results']['bindings']
    out={}
    for row in rows:
        q=row['island']['value'].rsplit('/',1)[-1]
        path=urllib.parse.urlsplit(row['url']['value']).path
        name=urllib.parse.unquote(path.rsplit('/',1)[-1]).replace('_',' ')
        if photo(name):
            out.setdefault(q,[]).append('File:'+name)
    return out


def fetch():
    folder=RAW/'depicts'
    folder.mkdir(exist_ok=True)
    ids=sorted(locate())
    for j in range(0,len(ids),6000):
        path=folder/f'{j:06d}.json.gz'
        if path.exists() and gzip.decompress(path.read_bytes())!=b'{}':
            continue
        output=request(ids[j:j+6000])
        print(j,'/',len(ids),'mentions',len(output),'images',sum(map(len,output.values())),flush=True)
        path.write_bytes(gzip.compress(json.dumps(output,ensure_ascii=False).encode()))
        time.sleep(4)


def selections():
    """Rank direct depicts statements by filename overlap with the island name."""
    with sqlite3.connect(NAMES.as_uri()+'?mode=ro',uri=True) as db:
        index={q:(gid,name) for gid,q,name in db.execute(
            'SELECT id,wikidata,name FROM names WHERE commons IS NULL AND wikidata IS NOT NULL')}
    catalog={}
    for path in sorted((RAW/'depicts').glob('*.json.gz')):
        catalog.update(json.loads(gzip.decompress(path.read_bytes())))
    uses=collections.Counter(f for items in catalog.values() for f in set(items))
    skip=re.compile(r'\b(?:specimen|herbarium|nasa earth observatory image of the day|screenshot|maps|painting|portrait|lithography|'
                    r'drawing|gravure|txu|oclc|nla|postcard|aerial map|survey|seal|logo|symbol|plaque|sign|station|'
                    r'archive|museum|bird|fish|geology|flora|fauna|map of|geological|chart|district|bus|train|boat|ferry)\b',re.I)
    bonus=re.compile(r'\b(?:aerial|beach|coast|cliffs|panoramio|islet|panorama|sea|view|atoll|volcano|drone)\b',re.I)
    result={}
    for q,images in catalog.items():
        if q not in index:
            continue
        gid,name=index[q]
        words={s for s in re.findall(r'\w+',name.casefold()) if len(s)>3 and s not in
               ('island','islands','islet','islets','insel','islas','isla','atoll','isola','rock','pulau')}
        ranked=[]
        for file in images:
            if uses[file]>2 or not photo(file) or skip.search(file):
                continue
            tokens=set(re.findall(r'\w+',file.casefold()))
            score=4*len(tokens & words)+bool(bonus.search(file))+2*(uses[file]==1)
            ranked.append((score,file))
        if ranked:
            result[gid]=max(ranked)[1]
    return result


if __name__=='__main__':
    fetch()
