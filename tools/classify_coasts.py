"""Measure coastline membership using the unsplit OpenStreetMap land polygons."""
from pathlib import Path
import gzip,json,sys,time,zipfile
ROOT=Path(__file__).resolve().parents[1]; R=ROOT/'raw/qa'
sys.path[:0]=[str(ROOT/'raw/geo/lib'),str(R/'lib')]
import shapely as sh,numpy as np,pyogrio
from scipy.spatial import cKDTree
def xyz(x,y):
    u,v=np.radians(x),np.radians(y)
    return np.column_stack([np.cos(u)*np.cos(v),np.sin(u)*np.cos(v),np.sin(v)])
def run():
    rows=json.load(gzip.open(R/'pins.json.gz'))
    x,y=np.array([(r[3],r[2]) for r in rows]).T
    pts=sh.points(x,y); tree=sh.STRtree(pts)
    path=R/'osm-coast.zip'
    fn=next(k for k in zipfile.ZipFile(path).namelist() if k.endswith('.shp'))
    uri='/vsizip/'+path.as_posix()+'/'+fn
    print('file',fn,pyogrio.read_info(uri)['features'],flush=True)
    # Cache local vector files before batch reads to avoid zip backward seeking.
    with zipfile.ZipFile(path) as z:
        for member in z.namelist():
            if member.rsplit('.',1)[-1] not in ('dbf','shp','shx','prj','cpg'):continue
            target=(R/'osm').resolve()
            if target not in (target/member).resolve().parents:raise ValueError(member)
            z.extract(member,target)
    uri=str(R/'osm'/fn)
    n=pyogrio.read_info(uri)['features']
    size=np.zeros(len(x))
    dist=np.full(len(x),np.inf)
    cloud=xyz(x,y)
    for start in range(0,n,120000):
        data=pyogrio.raw.read(uri,columns=[],skip_features=start,max_features=120000)[2]
        gs=sh.from_wkb(data)
        del data
        # Test in groups of up to 2M vertices, releasing indexes for giant continents.
        splits=np.cumsum(sh.get_num_coordinates(gs))//2000000
        for block in np.split(gs,np.flatnonzero(np.diff(splits))+1):
            if not len(block):continue
            sh.prepare(block)
            a,b=tree.query(block,predicate='covers')
            area=sh.area(block)
            np.maximum.at(size,b,area[a]*12364*np.cos(np.radians(y[b])))
            sh.destroy_prepared(block)
            # Estimate distance to marine shore using nearest vertices. Nearby
            # candidates also have independent Natural Earth and GSHHG evidence.
            coords=sh.get_coordinates(block)
            for i in range(0,len(coords),2000000):
                k=cKDTree(xyz(*coords[i:i+2000000].T))
                dst=k.query(cloud,workers=3,distance_upper_bound=0.00095)[0]
                np.minimum(dist,dst*6371.009,out=dist)
                del k
            del coords
        del gs
        print(start,n,int((size>0).sum()),flush=True)
    np.savez(R/'marine.npz',area=size,km=dist)
if __name__=='__main__':run()
