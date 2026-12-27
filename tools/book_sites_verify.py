"""Check Pelagos site evidence, including distances independently by haversine."""
import argparse
import itertools

from book_sites import DATA, EARTH_KM, MAX_KM, connect, log, np, polygon, sh


def validate(db):
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert db.execute('PRAGMA foreign_key_check').fetchone() is None
    assert not db.execute('''SELECT * FROM sites JOIN site_types USING(code)
        WHERE abs(lat)>90 OR abs(lon)>180 OR length(name)=0 OR
              (pop IS NOT NULL AND (category<>'Settlement' OR pop<=0)) LIMIT 1''').fetchone()
    assert not db.execute('''SELECT x.* FROM site_top x JOIN sites s USING(gid)
        JOIN site_types t USING(code)
        WHERE s.shape IS NULL OR s.shape<>x.shape OR x.category<>t.category OR
              x.position NOT BETWEEN 1 AND 4 LIMIT 1''').fetchone()
    assert not db.execute('''SELECT shape,category,count(*) FROM sites JOIN site_types USING(code)
        WHERE shape IS NOT NULL GROUP BY shape,category
        EXCEPT SELECT shape,category,total FROM site_counts''').fetchone()
    assert not db.execute('''SELECT shape,category FROM site_counts
        EXCEPT SELECT shape,category FROM site_top WHERE position=1''').fetchone()
    assert db.execute('SELECT sum(total) FROM site_counts').fetchone() == db.execute(
        'SELECT count(*) FROM sites WHERE shape IS NOT NULL').fetchone()
    log('SQLite, sample and category checks passed')

def nearby(db):
    geo = connect('geo')
    coords = {i:(x,y) for i,x,y in geo.execute('SELECT id,lon,lat FROM island_meta')}
    geo.close()
    names = connect('names2')
    names.execute('ATTACH DATABASE ? AS xref',((DATA/'links2.sqlite').as_uri()+'?mode=ro&immutable=1',))
    coords.update((i,(x,y)) for i,x,y in names.execute('''SELECT 1000000000+n.id,n.lon,n.lat FROM names n
        LEFT JOIN xref.links l ON l.gid=n.id WHERE l.shape IS NULL'''))
    names.close()
    ordered = db.execute('''SELECT pin,position,km,shape,category,lon,lat FROM near_sites
        JOIN sites USING(gid) JOIN site_types USING(code) ORDER BY pin,position''')
    max_diff = 0
    total = 0
    prev = None
    while records:=ordered.fetchmany(100000):
        values=[]
        for pin,pos,km,site_shape,category,x,y in records:
            assert pin!=site_shape and 0<=km<=MAX_KM
            if prev!=pin:
                prev=pin
                categories=set()
                last=0
            assert category not in categories and pos==len(categories)+1 and pos<=4 and last<=km
            categories.add(category)
            last=km
            values.append((*coords[pin],x,y,km))
        m=np.array(values)
        lon1,lat1,lon2,lat2=np.deg2rad(m[:,:4]).T
        d=np.sin((lat2-lat1)/2)**2+np.cos(lat1)*np.cos(lat2)*np.sin((lon2-lon1)/2)**2
        measured=2*EARTH_KM*np.arcsin(np.sqrt(d))
        diff=np.abs(m[:,4]-measured)
        max_diff=max(max_diff,float(diff.max()))
        total+=len(records)
    assert max_diff<.000501
    log('Recomputed',total,'distances. Largest rounding difference in metres:',round(1000*max_diff,4))


def interiors(db):
    geo = connect('geo')
    rows=db.execute('SELECT shape,lon,lat FROM sites WHERE shape IS NOT NULL ORDER BY shape')
    count=shapes=0
    for i,items in itertools.groupby(rows,key=lambda r:r[0]):
        poly=polygon(geo.execute('SELECT geometry FROM shapes WHERE id=?',(i,)).fetchone()[0])
        pts=sh.points([item[1:] for item in items])
        sh.prepare(poly)
        assert sh.contains(poly,pts).all(),i
        count+=len(pts)
        shapes+=1
        if shapes%2500==0:
            log('Rechecked',shapes,'islands and',count,'point memberships')
    geo.close()
    log('All',count,'sites verified inside',shapes,'full-resolution polygons')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--all-shapes',action='store_true')
    options=parser.parse_args()
    book=connect('book_sites')
    validate(book)
    nearby(book)
    if options.all_shapes:
        interiors(book)
    book.close()
