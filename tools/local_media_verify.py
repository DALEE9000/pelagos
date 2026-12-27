"""Verify island, file and credit associations plus every local JPEG."""
import argparse
import collections
import gzip
import json
import re
from urllib.parse import urlsplit

from PIL import Image

if __package__:
    from .local_media_build import image_record, tag_confirmed
    from .local_media_fetch import ASSETS, DATA, INDEX, OUTPUT, PAGES, RAW, article_rows, db_ro, existing
    from .local_media_geo import sh
else:
    from local_media_build import image_record, tag_confirmed
    from local_media_fetch import ASSETS, DATA, INDEX, OUTPUT, PAGES, RAW, article_rows, db_ro, existing
    from local_media_geo import sh


def verify(path):
    db=db_ro(path)
    assert db.execute("PRAGMA quick_check").fetchone()[0]=='ok'
    known,covered=existing()
    indexed=db_ro(INDEX) if INDEX.exists() else None
    static=set()
    seen=set()
    sources=collections.Counter()
    licenses=collections.Counter()
    countries=set()
    with_text=0
    pages={(r['key'],r['url'],r['ref']) for r in article_rows()} if indexed and PAGES.exists() else None
    for schema,filename in [('geo','geo'),('fb','factbook'),('links','links2'),('txt','book_text')]:
        db.execute('ATTACH DATABASE ? AS '+schema, ((DATA/(filename+'.sqlite')).as_uri()+'?mode=ro',))
    stories={'n'+str(i) for i, in db.execute('SELECT gid FROM txt.articles')}
    stories.update('g'+str(i) for i, in db.execute('SELECT shape FROM txt.shape_articles'))
    if indexed:
        index={}
        for ref,date,raw in indexed.execute('SELECT ref,date,page FROM responses'):
            p=json.loads(gzip.decompress(raw))
            if 'pageid' in p:
                index.setdefault(p['pageid'],[]).append((ref,date,raw))
        indexed.close()
    for row in db.execute('SELECT * FROM media ORDER BY shape'):
        key=row['key']
        page=row['commons_id']
        assert re.fullmatch(r'(?:n-?|g)\d+',key) and key not in covered,key
        assert page not in seen and page not in known and row['file'] not in known,page
        seen.add(page)
        info=db.execute('SELECT country FROM fb.entries WHERE key=?',(key,)).fetchone()
        assert info,key
        countries.add(info['country'])
        with_text+=key in stories
        assert row['shared']==1 and row['credit']==row['artist']+' · '+row['license'],key
        assert row['artist'] and row['license'] and row['file'] and row['evidence'],key
        hosts={
            'creditUrl':('commons.wikimedia.org',),
            'thumb':('thumb.wikimedia.org','upload.wikimedia.org'),
            'original':('upload.wikimedia.org',),
            'licenseUrl':('commons.wikimedia.org',) if row['license']=='Public domain' else ('creativecommons.org',)
        }
        for attr,allowed in hosts.items():
            url=urlsplit(row[attr])
            assert url.scheme=='https' and url.netloc in allowed,(key,attr)
        if row['geotag']:
            assert row['geotag'] in ('camera','object') and not row['lang'],key
            assert row['evidenceUrl']==row['creditUrl'],key
            tag=dict(type=row['geotag'],lat=row['tagLat'],lon=row['tagLon'])
            shape=row['shape']
            point=db.execute("SELECT geometry FROM geo.shapes WHERE id=?",(shape,)).fetchone()
            assert point,key
            geom=sh.from_geojson(gzip.decompress(point[0]))
            assert sh.contains_xy(geom,row['tagLon'],row['tagLat']),key
            link=db.execute("SELECT gid FROM links.links WHERE shape=?",(shape,)).fetchone()
            assert key==('n'+str(link[0]) if link else 'g'+str(shape)),key
        else:
            assert not row['shape'] and row['tagLat'] is None and row['tagLon'] is None,key
            url=urlsplit(row['evidenceUrl'])
            assert row['lang'] and url.scheme=='https' and url.netloc==row['lang']+'.wikipedia.org',key
        if indexed:
            valid=False
            for ref,date,raw in index[page]:
                p=json.loads(gzip.decompress(raw))
                if row['geotag'] and (ref!=str(page) or not tag_confirmed(tag,p)):
                    continue
                if row['lang'] and not ref.startswith('File:'):
                    continue
                if row['lang'] and pages is not None and (key,row['evidenceUrl'],ref) not in pages:
                    continue
                data=image_record(p,date)
                if isinstance(data,dict) and all(row[k]==v for k,v in data.items()):
                    valid=True
                    break
            assert valid,key
        if row['image']!=row['thumb']:
            name=str(page)+'.jpg'
            assert row['image']=='/local-media/'+name,key
            static.add(name)
            with Image.open(ASSETS/name) as image:
                assert image.format=='JPEG' and 760<=image.width<=1100
                image.load()
        sources[row['source']]+=1
        licenses[row['license']]+=1
    assert seen and static=={p.name for p in ASSETS.glob('*.jpg')}
    print('Media',len(seen),'cached',len(static),'countries',len(countries-{None,''}),
          'without English article',len(seen)-with_text)
    print('Sources',sources)
    print('Licenses',licenses)
    db.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',action='store_true')
    args=parser.parse_args()
    verify(RAW/'test.sqlite' if args.stage else OUTPUT)
