"""Compile Natural Earth 1:10m Admin 0 Land Boundaries to three levels of detail."""
from pathlib import Path
import sys,json
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'raw/geo/lib'),str(root/'raw/local/lib')]
import pyogrio,shapely as sh
meta,_,blobs,fields=pyogrio.raw.read(str(root/'raw/deep/border.zip'))
for level,tol in enumerate([.18,.028,.001]):
    out=[[],[]]
    for kind,wkb in zip(fields[0],blobs):
        if kind in ('Overlay limit','Lease limit'):continue
        for part in sh.get_parts(sh.from_wkb(wkb)):
            points=list(part.simplify(tol).coords)
            for i in range(0,len(points)-1,64):
                group=points[i:i+65]
                if len(group)<2:continue
                x=y=0
                pts=[]
                for lng,lat in group:
                    a,b=round(lng*100000),round(lat*100000)
                    pts.extend((a-x,b-y))
                    x,y=a,b
                out[int(not kind.startswith('International'))].append(pts)
    p=root/f'public/assets/borders{level}.json'
    p.write_text(json.dumps(out,separators=(',',':')),encoding='ascii')
    print(level,sum(len(q)//2 for t in out for q in t),p.stat().st_size)
