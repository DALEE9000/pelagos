"""Screen Overture Maps' global places for business and community records around the two target groups."""
import sys,sqlite3,csv,time,re,math,json,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
raw=root/'raw/deep'
sys.path.insert(0,str(root/'raw/book_text/lib'))
import numpy as np
from scipy.spatial import cKDTree
import pyarrow.parquet as pq
import pyarrow.compute as pc
import pyarrow as pa

def targets():
    with open(raw/'coverage.csv',encoding='utf-8-sig') as f:
        return {r['key']:r for r in csv.DictReader(f) if r['addition'] in ('Administrative location only','Regional context only')}
def xyz(lat,lon):
    x,y=np.radians(lat),np.radians(lon)
    return np.column_stack([np.cos(x)*np.cos(y),np.cos(x)*np.sin(y),np.sin(x)])
def scan():
    t=targets()
    coords=xyz([float(r['latitude']) for r in t.values()],[float(r['longitude']) for r in t.values()])
    tree=cKDTree(coords)
    out=sqlite3.connect(raw/'pois.sqlite')
    out.executescript('CREATE TABLE IF NOT EXISTS points(id TEXT PRIMARY KEY,lon REAL,lat REAL,name TEXT,category TEXT,hierarchy TEXT,confidence REAL,sources TEXT); CREATE TABLE IF NOT EXISTS done(part TEXT PRIMARY KEY)')
    start=time.time()
    for f in sorted(raw.glob('*.parquet')):
        if out.execute('SELECT 1 FROM done where part=?',(f.name,)).fetchone():continue
        p=pq.ParquetFile(f)
        for bt in p.iter_batches(batch_size=130000,columns=['id','geometry','confidence','names.primary','taxonomy.primary','taxonomy.hierarchy','operating_status','sources.list.element.dataset','sources.list.element.license']):
            bt=bt.filter(pc.greater_equal(bt.column('confidence'),.72))
            # Overture Places uses little endian OGC WKB points.
            g=bt.column('geometry')
            if not len(g):continue
            assert len(g.buffers()[2])>=21*len(g)
            origin=np.frombuffer(g.buffers()[1],dtype='<i4')[0]
            data=np.ndarray(buffer=g.buffers()[2],offset=origin+5,shape=(len(g),2),strides=(21,8),dtype='<f8')
            dist,ii=tree.query(xyz(data[:,1],data[:,0]),distance_upper_bound=2.5/6371,workers=3)
            indices=np.flatnonzero(np.isfinite(dist))
            def rows():
                for ix,r in zip(indices,bt.take(indices).to_pylist()):
                    if r['operating_status'] and r['operating_status'] not in ('open','temporarily_closed'):continue
                    if not r['taxonomy'] or not r['names']:continue
                    if any(x['license'] not in ('CDLA-Permissive-2.0','CC0-1.0','CC-BY-4.0') for x in r['sources']):continue
                    yield r['id'],float(data[ix,0]),float(data[ix,1]),r['names']['primary'],r['taxonomy']['primary'],'/'.join(r['taxonomy']['hierarchy'] or []),round(r['confidence'],3),','.join(sorted(set(x['dataset'] for x in r['sources'])))
            out.executemany('INSERT OR IGNORE INTO points VALUES(?,?,?,?,?,?,?,?)',rows())
        out.execute('insert into done values(?)',(f.name,));out.commit()
        print(f.name,out.execute('select count(*) from points').fetchone()[0],round(time.time()-start),flush=True)
    out.close()
if __name__=='__main__':scan()
