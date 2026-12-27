"""Save unmodified Commons thumbnails for the offline island guide."""
import argparse
import collections
from io import BytesIO
import math
import time
from urllib.error import HTTPError

from PIL import Image

if __package__:
    from .book_media_fetch import request
    from .deep_media_build import SCENERY, VIEW
    from .deep_media_geo import ASSETS, BASELINE, BOOK, RAW, db_ro
else:
    from book_media_fetch import request
    from deep_media_build import SCENERY, VIEW
    from deep_media_geo import ASSETS, BASELINE, BOOK, RAW, db_ro


def ranking(path):
    db=db_ro(path)
    db.execute('ATTACH DATABASE ? AS fb',((BASELINE/'original.sqlite').as_uri()+'?mode=ro',))
    ranked=collections.defaultdict(list)
    for row in db.execute("""
        SELECT m.*,e.country,e.name FROM media m JOIN fb.entries e ON e.key=m.key
        WHERE m.source<>'Commons · nearby scene' AND m.width>=840
          AND m.width>1.05*m.height AND m.width<2.45*m.height AND m.file NOT LIKE '%.png'
          AND length(m.credit)<110
        ORDER BY m.commons_id
    """):
        scene=bool(SCENERY.search(row['file']) or VIEW.search(row['file']))
        score=(8*(row['relation']=='wildlife')+2*(row['relation']=='subject')+1.3*scene+
               (row['width']>=1600)+.65*bool(row['caption'])-abs(row['width']/row['height']-1.55)
               -(row['distance_m'] or 0)/600-.005*len(row['credit']))
        ranked[row['country']].append((score,row))
    db.close()
    result=[]
    for group in ranked.values():
        for i,(score,row) in enumerate(sorted(group,key=lambda r:-r[0])):
            result.append((score-1.5*math.log1p(i)+2*(i==0),row))
    return [r for _,r in sorted(result,key=lambda v:-v[0])]


def cache(path,limit):
    ASSETS.mkdir(exist_ok=True,parents=True)
    count=len(list(ASSETS.glob('*.jpg')))
    for row in ranking(path):
        if count>=limit:
            break
        target=ASSETS/(str(row['commons_id'])+'.jpg')
        if target.exists():
            continue
        try:
            data=request(row['thumb'],'image/jpeg')
            with Image.open(BytesIO(data)) as im:
                if im.format!='JPEG' or not 760<=im.width<=1100 or len(data)>1000000:
                    continue
                im.load()
            tmp=RAW/(target.name+'.tmp')
            tmp.write_bytes(data)
            tmp.replace(target)
            count+=1
            if count==1 or count%10==0:
                print('Saved',count,flush=True)
        except HTTPError as exc:
            if exc.code!=404:
                raise
        finally:
            time.sleep(1.2)
    print('Cached',count,'photos')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    parser.add_argument('--limit',type=int,default=50)
    args=parser.parse_args()
    cache(RAW/'test.sqlite' if args.stage else BOOK,args.limit)
