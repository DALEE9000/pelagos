"""Validate file permissions, source evidence and coverage against the frozen baseline."""
import argparse
import collections
import gzip
import json
from urllib.parse import urlsplit

from PIL import Image

if __package__:
    from .deep_media_geo import ASSETS, BOOK, DATA, RAW, db_ro, distance, inputs, sh
    from .deep_media_fetch import CACHE
    from .deep_media_build import aliases, direct_match, image_record, tag_confirmed, WILDLIFE
else:
    from deep_media_geo import ASSETS, BOOK, DATA, RAW, db_ro, distance, inputs, sh
    from deep_media_fetch import CACHE
    from deep_media_build import aliases, direct_match, image_record, tag_confirmed, WILDLIFE


def verify(path):
    db=db_ro(path)
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    atlas,known=inputs()
    places={p['key']:p for p in atlas}
    records=list(db.execute('SELECT * FROM media'))
    db.close()
    keys={r['key'] for r in records}
    assert records and len(keys)==len(records) and keys<=set(places)
    titles=aliases([places[key] for key in keys])
    cached=set()
    seen=set()
    countries=set()
    sources=collections.Counter()
    licenses=collections.Counter()
    kinds=collections.Counter()
    local=db_ro(CACHE)
    full=db_ro(DATA/'geo.sqlite')
    depicts_path=RAW/'depicts.json'
    depicts=json.loads(depicts_path.read_bytes()) if depicts_path.exists() else {}
    explicit={(key,pid):qid for key,qid,pid in depicts.values()}
    for row in records:
        key=row['key']
        page=row['commons_id']
        assert page not in known and page not in seen and row['file'] not in known,key
        assert row['shared']==1 and row['license'] and row['artist'],key
        assert row['evidence'] and row['evidenceUrl']==row['creditUrl'],key
        assert row['license'] in ('Public domain','CC0') or row['license'].startswith(('CC BY ','CC BY-SA ')),key
        assert urlsplit(row['creditUrl']).netloc=='commons.wikimedia.org',key
        assert urlsplit(row['licenseUrl']).netloc in ('creativecommons.org','commons.wikimedia.org'),key
        src=local.execute('SELECT day,page FROM responses WHERE pageid=?',(page,)).fetchone()
        assert src is not None,page
        item=json.loads(gzip.decompress(src['page']))
        original=image_record(item,src['day'])
        assert isinstance(original,dict) and all(row[k]==v for k,v in original.items()),key
        pin=places[key]
        if row['geotag']:
            tag=dict(type=row['geotag'],lat=row['tagLat'],lon=row['tagLon'])
            assert tag['type'] in ('camera','object') and tag_confirmed(tag,item),key
            gap=distance(pin['lat'],pin['lon'],tag['lat'],tag['lon'])
            assert row['distance_m']==round(gap),key
            if row['relation']=='wildlife':
                assert WILDLIFE[page]==(key,row['caption']) and tag['type']=='object',key
                binary=full.execute('SELECT geometry FROM shapes WHERE id=?',(row['shape'],)).fetchone()
                geometry=sh.from_geojson(gzip.decompress(binary[0]))
                assert sh.contains_xy(geometry,tag['lon'],tag['lat']),key
            else:
                assert gap<=(850 if tag['type']=='object' else 500),key
                if row['source']=='Commons · nearby scene':
                    assert gap<=(380 if tag['type']=='object' else 255),key
                if row['relation']=='subject':
                    assert tag['type']=='object' and direct_match(titles[key],row['file']),key
                else:
                    assert row['relation']=='vicinity',key
        else:
            assert row['relation']=='subject' and row['distance_m'] is None,key
            assert explicit[key,page] in row['evidence'] and direct_match(titles[key],row['file']),key
        if row['image']!=row['thumb']:
            filename=str(page)+'.jpg'
            assert row['image']=='/deep-media/'+filename,key
            with Image.open(ASSETS/filename) as im:
                assert im.format=='JPEG' and 760<=im.width<=1100
                im.load()
            cached.add(filename)
        seen.add(page)
        countries.add(pin['country'])
        licenses[row['license']]+=1
        sources[row['source']]+=1
        kinds[row['relation']]+=1
    assert cached=={p.name for p in ASSETS.glob('*.jpg')},cached^{p.name for p in ASSETS.glob('*.jpg')}
    print('Verified photos',len(seen),'territory labels',len(countries-{''}),'cached',len(cached))
    print('Associations',kinds)
    print('Sources',sources)
    print('License terms',licenses)
    full.close()
    local.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    args=parser.parse_args()
    verify(RAW/'test.sqlite' if args.stage else BOOK)
