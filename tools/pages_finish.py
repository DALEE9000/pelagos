"""Build edition-specific, independently addressable Pages assets."""
from pages_export import ROOT, RAW, OUT, BLOCK, COUNT, save, encode
import json, gzip, zlib, sys, copy, re, unicodedata, sqlite3, itertools
from collections import defaultdict
from data import expedition
import server

SITE=ROOT/'catalog'
def load(path):return json.loads(gzip.decompress(path.read_bytes()))
def publish(name,obj):save(SITE/(name+'.bin'),obj)
def update(c):
    route=[load(OUT/f'lookup/{k}.bin') for k in range(256)]
    groups=defaultdict(list)
    for key,record in c.execute('SELECT key,record FROM discoveries'):
        block=route[int(key[1:])%256]
        serial=block[key]
        i,j=divmod(serial-1,BLOCK)
        groups[i].append((key,j,record))
        block['+'+key]=1
    for k,d in enumerate(route):publish(f'lookup/{k}',d)
    for part,batch in groups.items():
        rows=load(OUT/f'profiles/{part}.bin')
        changes={}
        for key,i,record in batch:
            original=rows[i]
            assert original['id']==key,(original['id'],key)
            p=copy.deepcopy(original)
            expedition.apply(p,json.loads(zlib.decompress(record)))
            if p.get('geometry'):p['boundary']=encode(p.pop('geometry'))
            p['sources']=[s for s in p.get('sources',[]) if not s['url'].startswith('/api/geometry')]
            changes[i]={k:v for k,v in p.items() if original.get(k)!=v}
        publish(f'plus/{part}',changes)
    print('Reader updates',len(groups),flush=True)
def fold(s):
    return ' '.join(re.findall(r'[^\W_]+',''.join(x for x in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(x))))
def shard(word):return (ord(word[0])*31+ord(word[1]))%512
def library(c):
    fields=list(server.stats['book'])
    rows=[]
    quick=defaultdict(list)
    totals=dict.fromkeys(fields,0)
    for r in c.execute('SELECT e.*,d.lang,d.score FROM entries e LEFT JOIN editions d USING(key) ORDER BY rank'):
        assert r['rank']==len(rows)+1
        d=dict(r)
        d.update(all=not d['sights'],deep=all(d[k] for k in ('history','people','economy','nature')),
                 gaps=not(d['rich'] or d['fresh'] or d['islanddata']),location=d['gazette'] and d['score']==1,
                 detail=d['gazette'] and 2<=(d['score'] or 0)<20)
        mask=0
        for i,k in enumerate(fields):
            if d[k]:
                mask+=1<<i
                totals[k]+=1
        image=d['image'] or ''
        image=image.replace('/960px-','/250px-') if image.startswith('/') or '/960px-' in image else ''
        row=[d['key'],d['name'],d['country'] or '',d['region'] or '',d['kind'],image,d['tags'] or '',mask,d['lang'] or '',server.factbook.DISPATCHES.get(d['key'],{}).get('title','')]
        rows.append(row)
        for bucket in set(shard(word) for word in fold(d['name']).split() if len(word)>1):
            quick[bucket].append(row[:5])
    assert totals==server.stats['book'],[(k,v,server.stats['book'][k]) for k,v in totals.items() if v!=server.stats['book'][k]]
    publish('library',dict(fields=fields,rows=rows))
    for i in range(512):publish(f'titles/{i}',quick[i])
    print('Published',len(rows),'entries',totals,flush=True)
def search(c):
    # Prefix-sharded postings preserve the desktop full-text index. Each
    # number is the difference from the preceding row, starting at zero.
    terms=defaultdict(dict)
    c.execute("CREATE VIRTUAL TABLE temp.words USING fts5vocab(factbook,library,'instance')")
    for term,items in itertools.groupby(c.execute('select term,doc from temp.words'),key=lambda t:t[0]):
        word=fold(term)
        if len(word)<2:continue
        posting=terms[shard(word)].setdefault(word,[])
        last=0
        for _,doc in items:
            if doc!=last:
                posting.append(doc-last)
                last=doc
        posting.append(0)
    for i in range(512):publish(f'words/{i}',terms[i])
    print('Indexed',sum(len(d) for d in terms.values()),flush=True)
def ledger(c):
    import csv
    with (ROOT/'data/expedition.csv').open(encoding='utf-8-sig',newline='') as src, (ROOT/'data/fieldwork.csv').open('w',encoding='utf-8-sig',newline='') as out:
        reader=csv.reader(src)
        writer=csv.writer(out)
        writer.writerow(next(reader))
        for row in reader:
            key=row[0]
            for i in (1,2):
                if row[i].lstrip().startswith(('=', '+', '-', '@')):row[i]="'"+row[i]
            row[-1]='https://projects.thealphabetagency.com/pelagos/#read/'+key
            writer.writerow(row)
def overview(c):
    pins=load(SITE/'map/0-0-0.bin')
    for level in (3,4):
        publish(f'map/globe-{level}',[p for p in pins if p[8]<=level])
    decks=[[[],[]] for _ in range(128)]
    for n,(key,rich) in enumerate(c.execute('select key,rich from entries order by rank')):
        decks[n%128][0 if rich else 1].append(key)
    for i,deck in enumerate(decks):publish(f'draw/{i}',deck)
def start(c):
    publish('atlas',server.api(c,'/api/atlas',{}))
    special={}
    for key in server.stories:
        p=server.profile(c,key)
        p['sources']=[s for s in p.get('sources',[]) if not s['url'].startswith('/api/geometry')]
        special[key]=p
    publish('home',special['bora-bora'])
    publish('special',special)
    publish('front',{t:server.factbook.browse(c,{'topic':t}) for t in server.stats['book']})
    print('Start screens published',flush=True)
if __name__=='__main__':
    c=server.db()
    c.execute('PRAGMA factbook.mmap_size=800000000')
    assert 'fieldwork' in server.stats['book']
    for op in (start,overview,ledger,library,update,search):
        if len(sys.argv)==1 or op.__name__ in sys.argv[1:]:op(c)
