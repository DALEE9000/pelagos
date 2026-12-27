"""Check Pelagos photo provenance, island linkage and offline JPEGs."""
import collections
import sqlite3
from urllib.parse import urlsplit

from PIL import Image

if __package__:
    from .book_media_fetch import BOOK, NAMES, THUMBS, ROOT
    from .book_media_dispatch import references, SUPPLEMENTAL
else:
    from book_media_fetch import BOOK, NAMES, THUMBS, ROOT
    from book_media_dispatch import references, SUPPLEMENTAL


def verify():
    db=sqlite3.connect(BOOK.as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    for alias,source in [('n',NAMES),('l',ROOT/'data'/'links2.sqlite'),('g',ROOT/'data'/'geo.sqlite')]:
        db.execute(f'ATTACH DATABASE ? AS {alias}',(source.as_uri()+'?mode=ro',))
    total=db.execute('SELECT count(*) FROM media').fetchone()[0]
    rows=list(db.execute('''
        SELECT m.*, n.cc,n.wiki,n.wikidata,n.commons, coalesce(g.area,n.area_km2) AS area
        FROM media m JOIN n.names n ON n.id=m.gid LEFT JOIN l.links l ON l.gid=m.gid
        LEFT JOIN g.island_meta g ON l.shape=g.id
    '''))
    assert len(rows)==total
    counts=collections.Counter(r['commons_id'] for r in rows)
    local=set()
    local_rows=[]
    for r in rows:
        assert r['artist'] and r['credit']==r['artist']+' · '+r['license']
        assert r['creditUrl'].startswith('https://commons.wikimedia.org/wiki/File:')
        assert r['file'] and r['file'].lower().endswith(('.jpg','.jpeg','.png'))
        assert r['original'].startswith('https://upload.wikimedia.org/wikipedia/commons/')
        assert urlsplit(r['thumb']).netloc in ('upload.wikimedia.org','thumb.wikimedia.org')
        assert r['licenseUrl'].startswith('https://creativecommons.org/') or (
            r['license']=='Public domain' and r['licenseUrl']==r['creditUrl'])
        if r['source']=='Wikidata P18':
            assert r['commons']
        elif r['source']=='English Wikipedia PageImages':
            assert r['wiki']
        elif r['source']=='Field note selection':
            assert SUPPLEMENTAL[r['gid']]=='File:'+r['file']
        else:
            assert r['source']=='Commons depicts P180' and r['wikidata']
        assert counts[r['commons_id']]==r['shared'] and r['shared']<=5
        if r['image'].startswith('/book-media/'):
            png=r['file'].lower().endswith('.png')
            asset=THUMBS/(str(r['commons_id'])+('.png' if png else '.jpg'))
            assert r['image']=='/book-media/'+asset.name
            if asset not in local:
                with Image.open(asset) as pic:
                    assert pic.format==('PNG' if png else 'JPEG') and pic.width>=400
                    pic.load()
                local.add(asset)
            local_rows.append(r)
        else:
            assert r['image']==r['thumb']
    files=set(THUMBS.glob('*.jpg')) | set(THUMBS.glob('*.png'))
    assert local==files,files-local
    assert set(references().values()) <= {r['gid'] for r in local_rows}
    print('All links, authors, license references and local JPEGs and PNGs passed consistency checks.')
    print('Records',total,'unique files',len(counts),'local files',len(local),'local bytes',sum(p.stat().st_size for p in local))
    for flag,dataset in [('total',rows),('cached',local_rows)]:
        print(flag,collections.Counter(r['source'] for r in dataset))
        print('Territories',len({r['cc'] for r in dataset if r['cc']}),
              'English article links',sum(bool(r['wiki']) for r in dataset),
              'Under 500 km2',sum((r['area'] or 9999)<500 for r in dataset))


if __name__=='__main__':
    verify()
