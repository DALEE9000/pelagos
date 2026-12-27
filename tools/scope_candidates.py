"""Classify physical setting independently of editorial review status."""
from pathlib import Path
from collections import Counter
import csv,sqlite3,json,sys,gzip,re
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'raw/qa'
sys.path[:0]=[str(ROOT/'raw/geo/lib')]
import numpy as np
def load(n):return dict(np.load(R/f'{n}.npz'))
def make():
    p=json.load(gzip.open(R/'pins.json.gz'))
    sea=load('marine')
    g=load('shore')
    n=load('natural')
    w=np.load(R/'complete.npy')
    polar=load('polar')
    hyd=load('hydro')
    osm=np.load(R/'osm.npy')
    tags={int(k):v for k,v in json.load(open(R/'polar_names.json')).items()}
    # Conventional island-type records in former channels or embanked towns.
    old={'n-175164','n1261477'}
    ice={'n6620704','n6620707','g340823'}
    masks={}
    examples=Counter()
    for i,row in enumerate(p):
        key,label,lat,lon,country,group,sid,number,z,area=row
        coast=min(g['km1'][i],n['coast'][i])
        marine=sea['area'][i]
        inland=marine>0
        water=0<=w[i,2]<=.3
        lake=abs(g['area2'][i])>0 or n['lake'][i] or g['area3'][i]>0
        gdist=min(g['km2'][i],n['dl'][i])
        if key in old or re.search(r'\((historical|former|abandoned|submerged)\)',label or '',re.I):
            k='historical'
        elif lat<-60:
            rec=tags.get(i)
            flags=rec[6] if rec and rec[0]<=10 else ()
            setting=polar['matched'][np.searchsorted(polar['sub'],i)]
            a=polar['area'][np.searchsorted(polar['sub'],i)]
            # Inland ice rises, nunataks and features embedded in shelves.
            # A maritime island with an ice cap remains maritime.
            if key in ice or setting in ('ice shelf','ice tongue','rumple') or a>3e6 or 'ice rise' in flags or 'island-like' in flags or 'nunatak' in flags:
                k='ice'
            elif setting=='Detached land' or setting=='land' or sid or rec and rec[0]<10:
                k='ocean'
            else:k='other'
        elif sid and area and marine>0 and marine<area*4 and (area>abs(g['area2'][i]) or not lake) and marine<3e6:
            k='ocean'
        elif key=='n3395453':
            k='ocean' # Marajó is bounded by the Atlantic and the Amazon estuary.
        elif lake and (not sid or not area or area<max(abs(g['area2'][i]),1)) and (marine>0 or coast>1):
            k='freshwater'
        elif not inland:
            # Marine points should not fall deep inside a continent in both
            # independent land masks, except for inland lakes labelled as seas.
            if min(g['area1'][i],n['land'][i])>3e6 and coast>10:
                k='freshwater' if water or gdist<1 else 'other'
            else:k='ocean'
        elif sid and area and marine<max(area*4,.00001):
            k='ocean'
        elif not sid and marine<3e6 and (marine<100 or group or (not water and g['area1'][i]>0 and abs(g['area1'][i]/marine-1)<.25)) and (gdist>1 or coast<1):
            k='ocean'
        elif sea['km'][i]<=.25 and not lake:
            k='ocean'
        elif sea['km'][i]<=1.2 and (coast<=.55 or sid and area and area>.04) and not lake:
            k='ocean'
        elif (water or np.isfinite(osm[i]) or gdist<.4 or hyd['km'][i]<.5) and (not sid or not area or marine>area*4):
            k='freshwater'
        elif not sid and marine<3e6 and coast<1.5 and sea['km'][i]<1.5:
            k='ocean'
        else:
            k='other'
        if not re.match(r'^[gn]-?\d+$',key):k='ocean'
        masks[key]=k
        examples[k,bool(sid)]+=1
    print(examples,flush=True)
    json.dump(masks,open(R/'settings.json','w'),separators=(',',':'))
    for cat in ('ocean','freshwater','other','ice','historical'):
        print(cat,[(r[1],r[4],r[-1] and round(r[-1])) for r in p if r[1] and masks[r[0]]==cat][:9],flush=True)
if __name__=='__main__':make()
