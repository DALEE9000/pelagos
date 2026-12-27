"""Batch public Wikidata queries via QLever for matched atlas records."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import unquote
import sqlite3,json,gzip,time,sys,re,collections
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'
RAW=ROOT/'raw/local'
RAW.mkdir(exist_ok=True)
BASE="""
PREFIX schema: <http://schema.org/>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
def query(sparql):
    body=(BASE+sparql).encode('utf8')
    req=Request('https://qlever.dev/api/wikidata', data=body,headers={'Content-Type':'application/sparql-query','Accept':'application/sparql-results+json','Accept-Encoding':'gzip','User-Agent':'Pelagos/1.1 (educational island gazetteer)'})
    try:
        with urlopen(req,timeout=130) as u:
            raw=u.read()
            if u.headers.get('Content-Encoding')=='gzip':raw=gzip.decompress(raw)
            doc=json.loads(raw)
            return [{k:v['value'] for k,v in row.items()} for row in doc['results']['bindings']]
    except HTTPError as e:
        print(e,e.read()[:480])
        raise

def ids():
    c=sqlite3.connect((DATA/'names2.sqlite').as_uri()+'?mode=ro',uri=True)
    return {q:gid for gid,q in c.execute('SELECT id,wikidata FROM names WHERE wikidata IS NOT NULL ORDER BY cc,id') if re.fullmatch(r'Q\d+',q)}
def grouped(name,pattern,step=9000):
    items=list(ids())
    for j in range(0,len(items),step):
        dest=RAW/(name+str(j)+'.json.gz')
        if dest.exists():
            rows=json.loads(gzip.decompress(dest.read_bytes()))
        else:
            values=' '.join('wd:'+q for q in items[j:j+step])
            for attempt in range(4):
                try:
                    rows=query(pattern.replace('VALUES_HERE',values))
                    break
                except HTTPError as e:
                    if e.code!=429 or attempt==3:raise
                    time.sleep(max(70,int(e.headers.get('Retry-After') or 0)))
            print(name,j,len(rows),rows[:1],flush=True)
            dest.write_bytes(gzip.compress(json.dumps(rows,ensure_ascii=False).encode('utf8'),2))
            time.sleep(9)
        yield from rows
def links():
    users=ids()
    db=sqlite3.connect(RAW/'sitelinks.sqlite')
    db.executescript('DROP TABLE IF EXISTS links; CREATE TABLE links(gid INTEGER,qid TEXT,lang TEXT,title TEXT,PRIMARY KEY(gid,lang)) WITHOUT ROWID')
    def data():
        for row in grouped('sites','SELECT ?x ?page WHERE { VALUES ?x { VALUES_HERE } ?page schema:about ?x }'):
            m=re.match(r'https?://([a-z-]+)\.wikipedia\.org/wiki/(.+)$',row['page'])
            if m:
                q=row['x'].rsplit('/',1)[-1]
                yield users[q],q,m.group(1),unquote(m.group(2)).replace('_',' ')
    db.executemany('INSERT OR IGNORE INTO links VALUES(?,?,?,?)',data())
    db.execute('CREATE INDEX bylang ON links(lang,title)')
    db.commit()
    print(db.execute('SELECT count(distinct gid),count(*) from links').fetchone())
    print(list(db.execute('SELECT lang,count(*) n FROM links GROUP BY lang ORDER BY n DESC LIMIT 25')))
    db.close()
if __name__=='__main__':links()
