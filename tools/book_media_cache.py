"""Cache a geographically distributed selection of small-island Commons thumbnails unmodified."""
import argparse
import collections
from io import BytesIO
import math
import re
import sqlite3
import time
from urllib.error import HTTPError

from PIL import Image

if __package__:
    from .book_media_fetch import BOOK, RAW, ROOT, THUMBS, request
else:
    from book_media_fetch import BOOK, RAW, ROOT, THUMBS, request

SCENE = re.compile(r'aerial|air view|sunset|rugged|volcan|atoll|lighthouse|plage|beach|sunrise|cliff|lagoon|tropical|coast|view from|panoram|vue a[eé]rienne|luchtfoto|a[eé]rea|islet|sea stack|bird.?s eye',re.I)
DISTANT = re.compile(r'satellite|NASA|[0-9]m.jpg|landsat|ISS[0-9]|STS[0-9]|Sentinel|MODIS|ASTER|WorldView|\bt[xX]u\b|Landsat|aerial survey',re.I)


def candidates(path):
    db=sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)
    db.row_factory=sqlite3.Row
    for key,filename in [('n','names2'),('l','links2'),('g','geo')]:
        db.execute('ATTACH DATABASE ? AS '+key,((ROOT/'data'/(filename+'.sqlite')).as_uri()+'?mode=ro',))
    rows=list(db.execute("""
        SELECT m.*, n.cc, n.lat, n.lon, n.name, n.code, n.wiki, coalesce(g.area,n.area_km2) area
        FROM media m JOIN n.names n ON n.id=m.gid
        LEFT JOIN l.links l ON l.gid=m.gid LEFT JOIN g.island_meta g ON g.id=l.shape
        WHERE m.shared=1 AND m.width>=850 AND 1.15*m.height<m.width AND m.width<2.55*m.height
            AND length(m.credit)<108 AND n.cc IS NOT NULL AND m.file NOT LIKE '%.png'
    """))
    db.close()
    def quality(row):
        area=row['area']
        return (4*bool(row['wiki']) + 3*(area is not None and 0<area<500)
                + 2*(row['code'] in ('ATOL','ISLET')) - 3*(row['code']=='ISLF')
                + 1.5*bool(SCENE.search(row['file'])) - 3*bool(DISTANT.search(row['file']))
                + (row['width']>=1600) - abs(row['width']/row['height']-1.6)
                + .7*bool(row['source']=='Wikidata P18') - len(row['credit'])*.004)
    # The first pass covers a variety of countries. Subsequent selections prefer
    # small islands in new 5° cells and regions with many eligible images.
    grouped=collections.defaultdict(list)
    for row in sorted(rows,key=quality,reverse=True):
        grouped[row['cc']].append(row)
    ranked=[]
    for country,items in grouped.items():
        cells=collections.Counter()
        for pos,row in enumerate(items):
            cell=(int(row['lon']//5),int(row['lat']//5))
            priority=quality(row)+4*(pos==0)-2*math.log(1+pos)-cells[cell]*1.25
            cells[cell]+=1
            ranked.append((priority,row))
    return [row for _,row in sorted(ranked,key=lambda pair:pair[0],reverse=True)]


def download(path,limit):
    THUMBS.mkdir(exist_ok=True,parents=True)
    current=len(list(THUMBS.glob('*.jpg')))
    print('Existing photos',current,'target',limit,flush=True)
    errors=0
    for row in candidates(path):
        if current>=limit:
            break
        target=THUMBS/f"{row['commons_id']}.jpg"
        if target.is_file():
            continue
        try:
            content=request(row['thumb'],'image/jpeg')
            with Image.open(BytesIO(content)) as image:
                if image.format!='JPEG' or not (760<=image.width<=1100) or len(content)>1100000:
                    continue
                image.verify()
            part=RAW/(target.name+'.tmp')
            part.write_bytes(content)
            part.replace(target)
            current+=1
            errors=0
            if current<=3 or current%20==0:
                print('Downloaded',current,flush=True)
        except HTTPError as exc:
            print(row['commons_id'],exc.code,flush=True)
            errors+=1
            if exc.code in (401,403,429) or errors>5:
                raise
        finally:
            time.sleep(1.1)
    print('Finished with',current,'cached thumbnails')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    parser.add_argument('--limit',default=350,type=int)
    args=parser.parse_args()
    download(RAW/'preview.sqlite' if args.stage else BOOK,args.limit)
