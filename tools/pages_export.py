"""Export the local reader's immutable profiles into paged gzip data for GitHub Pages."""
import os,sys,json,gzip,sqlite3,time,math,multiprocessing as mp
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
RAW=ROOT/'raw/deep'
OUT=RAW/'web'
CARDS=OUT/'profiles'
COUNT=525430
BLOCK=192
def save(f,data,level=6):
    f.parent.mkdir(exist_ok=True,parents=True)
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    tmp=f.with_suffix('.writing')
    tmp.write_bytes(gzip.compress(raw,level,mtime=0))
    tmp.replace(f)
def encode(geo):
    def ring(points):
        x=y=0
        line=[]
        for a,b in points:
            m,n=round(a*1e6),round(b*1e6)
            line.extend([m-x,n-y])
            x,y=m,n
        return line
    def poly(rings):return [ring(q) for q in rings]
    return [poly(geo['coordinates'])] if geo['type']=='Polygon' else [poly(pol) for pol in geo['coordinates']]
def setup():
    global c,api,rows
    import server as api
    api.factbook.AVAILABLE['factbook']=(RAW/'original.sqlite').as_uri()+'?mode=ro&immutable=1'
    api.factbook.TOPICS.clear()
    api.factbook.EXTRA['gaps']='rich=0 AND fresh=0'
    api.init()
    api.nearby=lambda *a,**kw:[]
    c=api.db()
    c.execute('PRAGMA cache_size=-60000')
    for schema in ['geo','links','context','factbook','book_sites','book_text']:
        try:c.execute(f'PRAGMA {schema}.mmap_size=8589934592')
        except sqlite3.Error:pass
    rows=list(c.execute("select id,gid,shape,zmin from pins order by id"))
def page(block):
    f=CARDS/(str(block)+'.bin')
    if f.exists():return f.stat().st_size
    records=[]
    for serial,gid,sid,level in rows[block*BLOCK:(block+1)*BLOCK]:
        key='n'+str(gid) if gid else 'g'+str(sid)
        p=api.profile(c,key)
        if p.get('geometry'):p['boundary']=encode(p.pop('geometry'))
        p['sources']=[s for s in p.get('sources',[]) if not s['url'].startswith('/api/geometry')]
        p.pop('nearby',None)
        records.append(p)
    save(f,records)
    return f.stat().st_size
def build():
    t=time.time()
    CARDS.mkdir(exist_ok=True,parents=True)
    n=math.ceil(COUNT/BLOCK)
    total=0
    with mp.get_context('spawn').Pool(5,setup) as pool:
        for i,size in enumerate(pool.imap_unordered(page,range(n)),1):
            total+=size
            if i%100==0:print(i,n,'elapsed',round(time.time()-t),'MB',round(total/1e6),flush=True)
    print('profiles',total,flush=True)
if __name__=='__main__':build()
