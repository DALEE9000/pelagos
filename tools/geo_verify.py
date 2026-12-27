"""Offline checks for completeness of the USGS import and geometry integrity."""
import argparse
import gzip
import sqlite3
import sys
from pathlib import Path

GEO = Path(__file__).resolve().parents[1] / 'data' / 'geo.sqlite'
sys.path.insert(0, str(GEO.parents[1]/'raw'/'geo'/'lib'))
try:
    from orjson import loads
except ImportError:
    from json import loads


def verify(every=False):
    db = sqlite3.connect(f'{GEO.as_uri()}?mode=ro', uri=True)
    assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
    for table in ('idx', 'shapes', 'island_meta', 'islands'):
        assert db.execute(f'SELECT count(*) FROM {table}').fetchone()[0] == 369396
    assert not db.execute('''
        SELECT id FROM island_meta LEFT JOIN shapes USING(id) LEFT JOIN idx USING(id)
        WHERE geometry IS NULL OR west IS NULL OR lon IS NULL OR lat IS NULL
            OR lon NOT BETWEEN west AND east OR lat NOT BETWEEN south AND north
            OR ABS(lon)>180 OR ABS(lat)>90 OR NOT(area>0 AND coast>0) LIMIT 1
    ''').fetchone()
    assert db.execute('SELECT count(*) FROM island_meta WHERE area>1').fetchone()[0] == 22471
    # Two of the 77,534 records in the source's VerySmallIslands class lack
    # geodetic area, and their projected fallback areas exceed that class cutoff.
    assert db.execute('SELECT count(*) FROM island_meta WHERE area<0.0036').fetchone()[0] == 77532
    assert db.execute('SELECT country FROM island_meta WHERE id=273737').fetchone()[0] == 'Brunei / Indonesia / Malaysia'
    assert db.execute('SELECT name FROM island_meta ORDER BY area DESC LIMIT 1').fetchone()[0] == 'Greenland'
    assert db.execute('SELECT count(*) FROM idx WHERE east-west>180').fetchone()[0] == 1
    print('Metadata, numerical ranges, island classes, index containment and shared islands verified.')
    print('Counts by feature, source name, marine region, tectonic plate, area below 1 hectare')
    print(db.execute('SELECT count(*),count(name),count(country),count(plate),sum(area<0.01) FROM island_meta').fetchone())
    checked = 0
    query = 'SELECT id,geometry,preview FROM shapes'
    if not every:
        query += ' WHERE id%1009=0 OR id IN (273737,292365,376875)'
    for uid, geom, preview in db.execute(query):
        for raw in (geom, preview):
            if raw is None:
                continue
            item = loads(gzip.decompress(raw))
            assert item['type'] in ('Polygon','MultiPolygon'), uid
            pieces = [item['coordinates']] if item['type']=='Polygon' else item['coordinates']
            assert pieces and all(pieces), uid
            for rings in pieces:
                for ring in rings:
                    assert len(ring) >= 4 and ring[0] == ring[-1], uid
                    assert all(-180<=x<=180 and -90<=y<=90 for x, y in ring), uid
            checked += 1
            del item, pieces, rings, ring
    print(f'{checked} full and preview geometries decoded. All rings closed and within WGS84 bounds.')
    db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--every', action='store_true', help='Decode every geometry and preview. Slower than the standard sample.')
    verify(parser.parse_args().every)
