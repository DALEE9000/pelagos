"""Cache a small, geographically varied sample of unmodified Commons thumbnails."""
import argparse
import collections
from io import BytesIO
import math
import re
import time
from urllib.error import HTTPError

from PIL import Image

if __package__:
    from .book_media_cache import SCENE
    from .local_media_build import DISTANT, GENERIC_NAMES, SCENERY, words
    from .local_media_fetch import ASSETS, DATA, OUTPUT, RAW, db_ro, request
else:
    from book_media_cache import SCENE
    from local_media_build import DISTANT, GENERIC_NAMES, SCENERY, words
    from local_media_fetch import ASSETS, DATA, OUTPUT, RAW, db_ro, request


def candidates(path):
    db=db_ro(path)
    db.execute('ATTACH DATABASE ? AS fb', ((DATA/'factbook.sqlite').as_uri()+'?mode=ro',))
    rows=list(db.execute("""
      SELECT m.*,e.country,e.name,e.rich FROM media m JOIN fb.entries e ON m.key=e.key
      WHERE m.width>=900 AND m.width>m.height*1.12 AND m.width<m.height*2.45
        AND length(m.credit)<106 AND m.file NOT LIKE '%.png' AND e.country IS NOT NULL
      ORDER BY m.commons_id
    """))
    db.close()
    ranked=collections.defaultdict(list)
    for row in rows:
        title=row['file']
        if DISTANT.search(title) or re.search(r'\b(?:army|memorial|war|cemetery|museum|parade|shipwreck|film)\b',title,re.I):
            continue
        identity=bool((words(row['name'])-GENERIC_NAMES) & words(title))
        if row['geotag'] and not identity:
            continue
        score=(3*identity + 3*bool(SCENE.search(title)) + 1.5*bool(SCENERY.search(title))
               + (row['width']>=1400) + .75*bool(row['caption']) - abs(row['width']/row['height']-1.6)
               + .8*(row['geotag']!='camera') - .75*row['rich'] - .004*len(row['credit']))
        ranked[row['country']].append((score,row))
    priority=[]
    for choices in ranked.values():
        for ordinal,(score,row) in enumerate(sorted(choices,key=lambda r:-r[0])):
            priority.append((score+4*(ordinal==0)-3*math.log1p(ordinal),row))
    return [r for _,r in sorted(priority,key=lambda pair:-pair[0])]


def download(path,limit):
    ASSETS.mkdir(parents=True,exist_ok=True)
    count=len(list(ASSETS.glob('*.jpg')))
    errors=0
    for row in candidates(path):
        if count>=limit:
            break
        target=ASSETS/(str(row['commons_id'])+'.jpg')
        if target.is_file():
            continue
        try:
            content=request(row['thumb'],'image/jpeg')
            with Image.open(BytesIO(content)) as image:
                if image.format!='JPEG' or not (760<=image.width<=1100) or len(content)>1000000:
                    continue
                image.load()
            tmp=RAW/(target.name+'.part')
            tmp.write_bytes(content)
            tmp.replace(target)
            count+=1
            errors=0
            if count<=3 or count%10==0:
                print('Cached',count,flush=True)
        except HTTPError as exc:
            errors+=1
            print(row['commons_id'],exc.code,flush=True)
            if exc.code in (401,403,429) or errors>4:
                raise
        finally:
            time.sleep(1.1)
    print('Total cached',count)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    parser.add_argument('--limit',type=int,default=100)
    args=parser.parse_args()
    download(RAW/'test.sqlite' if args.stage else OUTPUT,args.limit)
