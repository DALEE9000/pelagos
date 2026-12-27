"""Build the offline island index and shoreline archive from Global Islands v3."""
from __future__ import annotations

import collections
import sqlite3
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'raw' / 'geo'
sys.path.insert(0, str(RAW / 'lib'))
import numpy as np
import orjson
import pyogrio
import shapely as sh
from pyproj import Transformer

SCHEMA = """
PRAGMA synchronous=OFF;
PRAGMA journal_mode=OFF;
PRAGMA temp_store=MEMORY;
CREATE TABLE island_meta (
    id INTEGER PRIMARY KEY, name TEXT, country TEXT, lon REAL, lat REAL,
    area REAL, coast REAL, plate TEXT, alias TEXT, iso TEXT
);
CREATE TABLE shapes (id INTEGER PRIMARY KEY, geometry BLOB NOT NULL, preview BLOB);
CREATE VIEW islands AS
    SELECT island_meta.*, shapes.geometry, shapes.preview
    FROM island_meta LEFT JOIN shapes USING(id);
CREATE VIRTUAL TABLE idx USING rtree(id,west,east,south,north);
"""

INDEXES = """
CREATE INDEX by_area ON island_meta(area DESC);
CREATE INDEX by_name ON island_meta(name COLLATE NOCASE);
CREATE INDEX by_country ON island_meta(country COLLATE NOCASE);
CREATE INDEX by_iso ON island_meta(iso);
ANALYZE;
"""


def zone_label(row):
    """Use geographic regions. Keep joint and overlapping labels conspicuous."""
    kind = row['pol_type']
    if kind in ('Overlapping claim', 'Joint regime (EEZ)'):
        multiple = ' / '.join(dict.fromkeys(
            i for i in (row['sovereign1'], row['sovereign2'], row['sovereign3']) if i
        ))
        if row['union'] == 'Overlapping claim South China Sea':
            return 'South China Sea (overlapping claims)', None
        location = '' if row['union'].startswith(('Overlapping claim', 'Joint regime')) else row['union'] + ' · '
        return f'{location}{multiple} ({kind.lower()})', None
    region, country = row['territory1'], row['sovereign1']
    label = f'{region} · {country}' if region and country and region != country else region or country
    return label, row['iso_ter1'] or row['iso_sov1']


class Regions:
    def __init__(self):
        info, _, wkb, columns = pyogrio.raw.read(RAW / 'eez_land.zip')
        assert info['crs'] == 'EPSG:4326'
        self.names = [zone_label(dict(zip(info['fields'], v))) for v in zip(*columns)]
        self.polygons = sh.from_wkb(wkb)
        sh.prepare(self.polygons)
        self.tree = sh.STRtree(self.polygons)

    def identify(self, polygons):
        """Find significant overlaps on shared islands, respecting Marine Regions boundaries."""
        result = [(None, None)] * len(polygons)
        i, j = self.tree.query(polygons)
        keep = sh.intersects(self.polygons[j], polygons[i])
        hits = collections.defaultdict(list)
        for a, b in zip(i[keep], j[keep]):
            hits[a].append(b)
        for pos, candidates in hits.items():
            if len(candidates) == 1:
                result[pos] = self.names[candidates[0]]
                continue
            poly = polygons[pos]
            if not poly.is_valid:
                poly = sh.make_valid(poly)
            pairs = []
            for key in candidates:
                area = sh.intersection(poly, self.polygons[key]).area
                if area > min(poly.area * 0.01, 0.001):
                    pairs.append(self.names[key])
            if len(pairs) == 1:
                result[pos] = pairs[0]
            elif pairs:
                result[pos] = (' / '.join(sorted({p[0] for p in pairs})), None)
        return result


def pack(geom):
    """Gzip-compressed GeoJSON. Keep every source vertex at ~1 cm angular precision."""
    if geom.geom_type == 'MultiPolygon' and len(geom.geoms) == 1:
        geom = geom.geoms[0]
    if geom.geom_type == 'Polygon' and not len(geom.interiors):
        xy = np.round(sh.get_coordinates(geom), 7)
        encoded = orjson.dumps(dict(type='Polygon', coordinates=[xy]), option=orjson.OPT_SERIALIZE_NUMPY)
    else:
        encoded = sh.to_geojson(sh.transform(geom, lambda p: np.round(p, 7))).encode()
    compressor = zlib.compressobj(2, zlib.DEFLATED, 31)
    return compressor.compress(encoded) + compressor.flush()


def preview(geom, n, extent):
    """Keep large islands light enough for interactive highlighting."""
    if n < 200:
        return None
    tolerance = extent / 400
    # The full polygon is stored separately. This generalized outline is for previews.
    simple = sh.simplify(geom, tolerance, preserve_topology=False)
    while sh.get_num_coordinates(simple) > 1500:
        tolerance *= 2
        simple = sh.simplify(simple, tolerance, preserve_topology=False)
    return None if simple.is_empty else pack(simple)


def clean(text):
    if not text:
        return None
    text = text.strip()
    if text.lower() in ('', 'unknown', 'unnamed', 'none', 'n/a', 'null', 'no name') or not any(c.isalpha() for c in text):
        return None
    if 'Ã' in text or 'Â' in text:
        for source in ('latin1', 'cp1252'):
            try:
                return text.encode(source).decode('utf8')
            except UnicodeError:
                continue
    return text


def sample_plates(db):
    """Recompute plate names at island pins, not from unreliable source attributes.

    Bird (2003) PB2002, via Hugo Ahlenius, Nordpil. ODC-By 1.0.
    https://github.com/fraxen/tectonicplates
    """
    features = orjson.loads((RAW / 'plates.json').read_bytes())['features']
    plates = sh.from_geojson([orjson.dumps(f['geometry']) for f in features])
    invalid = ~sh.is_valid(plates)
    plates[invalid] = sh.make_valid(plates[invalid])
    sh.prepare(plates)
    rows = db.execute("SELECT id,lon,lat,plate FROM island_meta").fetchall()
    pins = sh.points([(lon,lat) for _, lon, lat, _ in rows])
    i, j = sh.STRtree(pins).query(plates, predicate='covers')
    if not np.all(np.bincount(j, minlength=len(rows)) == 1):
        raise ValueError('PB2002 did not return one plate per pin. Check plate inputs.')
    changes = []
    for polygon, pin in zip(i, j):
        uid, _, _, prior = rows[pin]
        plate = features[polygon]['properties']['PlateName']
        if prior != plate:
            changes.append((plate, uid))
    db.executemany('UPDATE island_meta SET plate=? WHERE id=?', changes)
    print('Updated plate labels:', len(changes))


def process(db, regions, source, layer, start, size):
    columns = ['Name_USGSO','Plate','ALL_Uniq','NAME_wcmcI','NAME_LOCAL','Area_Geode','Coast_Geod','IslandArea','IslandCoas','ID_GID']
    info, _, wkb, values = pyogrio.raw.read(
        source, layer=layer, columns=columns, skip_features=start, max_features=size)
    fields = dict(zip(info['fields'], values))
    ids = fields['ALL_Uniq'].tolist()
    convert = Transformer.from_crs(info['crs'], 4326, always_xy=True)
    polys = sh.transform(sh.from_wkb(wkb), convert.transform, interleaved=False)
    boxes = sh.bounds(polys)
    if not np.isfinite(boxes).all():
        raise ValueError([ids[i] for i, row in enumerate(boxes) if not np.isfinite(row).all()])
    points = sh.get_coordinates(sh.point_on_surface(polys))
    n = sh.get_num_coordinates(polys)
    zones = regions.identify(polys)
    meta = []
    shapes = []
    for i, uid in enumerate(ids):
        west, south, east, north = boxes[i]
        lon, lat = points[i]
        name = clean(fields['Name_USGSO'][i])
        alt = clean(fields['NAME_wcmcI'][i])
        altlocal = clean(fields['NAME_LOCAL'][i])
        label, code = zones[i]
        # Merge name sources only after checking for ambiguous WCMC associations.
        meta.append((uid, name, label, lon, lat,
                     fields['Area_Geode'][i] or fields['IslandArea'][i],
                     fields['Coast_Geod'][i] or fields['IslandCoas'][i],
                     clean(fields['Plate'][i]), None, code))
        if alt or altlocal:
            db.execute('INSERT INTO matched VALUES (?,?,?,?)', (uid, fields['ID_GID'][i], alt, altlocal))
        poly = polys[i]
        if n[i] > 4 and poly.geom_type == 'MultiPolygon' and len(poly.geoms) == 1:
            poly = poly.geoms[0]
        shapes.append((uid, pack(poly), preview(poly, n[i], max(min(east-west,360-(east-west)), north-south))))
    db.executemany('INSERT INTO island_meta VALUES(?,?,?,?,?,?,?,?,?,?)', meta)
    db.executemany('INSERT INTO idx VALUES(?,?,?,?,?)', (
        (uid, w, e, s, n) for uid, (w, s, e, n) in zip(ids, boxes)))
    db.executemany('INSERT INTO shapes VALUES(?,?,?)', shapes)
    db.commit()


def build():
    target = ROOT / 'data' / 'geo.sqlite'
    out = RAW / 'staging.sqlite'
    db = sqlite3.connect(out)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='island_meta'").fetchone():
        db.executescript(SCHEMA)
        db.execute('CREATE TABLE matched(id INTEGER PRIMARY KEY, gid REAL, other TEXT, local TEXT)')
        db.execute('CREATE TABLE resume(layer TEXT PRIMARY KEY, offset INTEGER)')
    db.executescript('PRAGMA synchronous=OFF; PRAGMA journal_mode=OFF; PRAGMA temp_store=MEMORY; PRAGMA cache_size=-200000;')
    source = RAW/'usgs'/'v10'/'globalislandsfix.gdb'
    regions = Regions()
    since = time.monotonic()
    for layer, kind in pyogrio.list_layers(source):
        if not layer.endswith('Islands'):
            continue
        rows = pyogrio.read_info(source, layer=layer)['features']
        start = dict(db.execute('SELECT layer,offset FROM resume')).get(layer, 0)
        print(layer, rows, 'starting at', start, flush=True)
        while start < rows:
            batch = min(rows-start, 512 if layer.endswith('BigIslands') else 12000)
            db.execute('INSERT OR REPLACE INTO resume VALUES (?,?)', (layer, start+batch))
            process(db, regions, source, layer, start, batch)
            start += batch
            print(start, '/', rows, round(time.monotonic()-since,1), 's', flush=True)
    db.executescript("""
        CREATE INDEX matched_by_gid ON matched(gid);
        -- A parent polygon can match thousands of offshore features. Do not name
        -- them all after that island. Restrict each shared reference to its largest match.
        WITH primary_match AS (
            SELECT matched.id, other, local, row_number() OVER (
                PARTITION BY gid ORDER BY area DESC, matched.id
            ) rn FROM matched JOIN island_meta USING(id) WHERE gid>0
        )
        UPDATE island_meta SET name=coalesce(name,other,local),
            alias=CASE WHEN coalesce(name,other) = other AND local <> other THEN local
                       WHEN name<>other THEN other END
        FROM primary_match m WHERE island_meta.id=m.id AND m.rn=1;
        DROP TABLE matched;
        DROP TABLE resume;
    """)
    sample_plates(db)
    db.executescript(INDEXES)
    print(db.execute("SELECT count(*), count(name),count(country),min(area),max(area) FROM island_meta").fetchone())
    db.close()
    out.replace(target)


if __name__ == '__main__':
    build()
