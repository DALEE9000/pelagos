"""GeoNames evidence for Pelagos: strict island interiors and separate nearby context."""
from __future__ import annotations

import gzip
import json
import math
from pathlib import Path
import sqlite3
import struct
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
RAW = ROOT / 'raw' / 'book_sites'
SOURCE = ROOT / 'raw' / 'names'
sys.path.insert(0, str(ROOT / 'raw' / 'geo' / 'lib'))
import numpy as np
import orjson
import shapely as sh
from scipy.spatial import cKDTree

START = time.monotonic()
def log(*values):
    print(f'{time.monotonic()-START:.1f}s', *values, flush=True)


# Higher tiers give preference to distinctive records when choosing examples.
# The category comes exclusively from a feature code, never from the name.
CLASSES = {
    'Settlement': [
        'PPLC PPLCD PPLG PPLA', 'PPLA2 PPLA3 PPLA4 PPLA5', 'PPL PPLF PPLR PPLL PPLS'
    ],
    'Heritage': [
        'ANS HSTS PPLCH BTL PYR PYRS WALLA', 'CSTL FT RUIN PPLH PPLW PPLQ MUS MNMT PAL',
        'ARCHV GRVE TMB BUR AMTH BDGQ CARN CMTY RDA RRQ RSTNQ AIRQ'
    ],
    'Faith': [
        'MSTY CVNT SHRN TMPL PGDA RLG', 'MSQE CH SYG CTRR MSSN HERM MSSNQ'
    ],
    'Learning': [
        'UNIV SCHC SCHN SCHT SCHA', 'LIBR SCHL SCH'
    ],
    'Health': ['HSP CTRM', 'HSPC HSPD'],
    'Industry': [
        'MFGC MFGCU MFGPH MFGSG MFGB MLSG MLWTR MLWND MLO MLSW DARY FNDY',
        'MNAU MNC MNCR MNCU MNFE MNN MNQR MN MNA MFG ML MLM PS PSH',
        'COLF INDS OILF OILR GASF MKT ZNF MLSGQ MFGQ MNQ'
    ],
    'Farming': [
        'ESTO ESTR ESTSG ESTT AQC PNDSF GRVC GRVO VINS VIN',
        'OCH EST AGRC AGRF RESA GRAZ RNCH GRVP CULT',
        'FRM FRMS FRMT FRMQ'
    ],
    'Maritime': [
        'LTHSE WRCK PRT STNW', 'HBR FYT MAR DCKY BTYD DCKD FISH',
        'AIRS ANCH RDST QUAY WHRF PIER JTY DCK DCKB MOLE BCN BRKW LDNG FY'
    ],
    'Transport': [
        'AIRP AIRF', 'AIRH RSTN CSWY TNLRR TNLRD BDG'
    ],
    'Science': [
        'STNB ASTR OBS OBSR CTRS', 'ITTR STNE STNM STNS STNF'
    ],
    'Nature': [
        'VLC CLDA CRTR LAVA BLHL GYSR CAVE SPNT RKRY FRSTF TNLN',
        'RESN RESW GLCR FLLS MGV SPNS RESF LKC LKSC CONE',
        'RES CAPG PRK BCH BCHS CLF DUNE MT MTS PK PKS HLL FRST'
    ],
    'Water': [
        'RFC RF RFSU RFU LGN LGNS SHOL WHRL', 'FJD FJDS COVE BAY BNK SHLU SMU',
        'LK LKS LKN LKSN MRSH MRSHN WTLD'
    ],
}

# Short labels preserve the distinction between a populated place and a former one.
SHORT = {
    'PPLC':'capital', 'PPLCD':'territorial capital', 'PPLG':'government seat',
    'PPLA':'first-order administrative seat', 'PPLA2':'second-order administrative seat',
    'PPLA3':'third-order administrative seat', 'PPLA4':'fourth-order administrative seat',
    'PPLA5':'fifth-order administrative seat', 'PPLCH':'historical capital',
    'ANS':'archaeological site', 'CTRS':'space center', 'STNB':'scientific research base',
    'RNCH':'ranch', 'MRSH':'marsh', 'WHRF':'wharf',
    'PPLL':'populated locality', 'PNDSF':'fishponds', 'DCK':'dock', 'TNLN':'natural tunnel'
}

def classifications():
    labels = {}
    for line in (SOURCE / 'featureCodes_en.txt').read_text(encoding='utf8').splitlines():
        key,label,*_ = line.split('\t')
        if '.' in key:
            code = key.split('.')[1]
            labels[code] = SHORT.get(code,label.replace('(s)','').replace('(-ies)',''))
    result = {}
    for category, tiers in CLASSES.items():
        for tier, codes in enumerate(tiers):
            for code in codes.split():
                assert code in labels and code not in result,code
                result[code] = (category,labels[code],3-tier)
    return result


DT = np.dtype([('gid','<u4'),('x','<f8'),('y','<f8'),('kind','<u2'),('pop','<u4'),
               ('offset','<u8'),('length','<u2')])
RECORD = struct.Struct('<IddHIQH')
assert RECORD.size == DT.itemsize


def extract(types):
    RAW.mkdir(exist_ok=True)
    source = SOURCE / 'allCountries.zip'
    keys = sorted(types)
    lut = {s.encode():i for i,s in enumerate(keys)}
    stamp = RAW/'extraction.json'
    with zipfile.ZipFile(source) as archive:
        info = archive.getinfo('allCountries.txt')
        signature = [info.CRC, keys, RECORD.format]
        if stamp.exists():
            prior = json.loads(stamp.read_text())
            if prior['signature'] == signature:
                log('Reusing extracted points:',prior['selected'])
                return keys
        nulls = {b'unknown',b'unnamed',b'none',b'n/a',b'null',b'no name',b'-',b''}
        offset = selected = 0
        with archive.open(info) as inp, (RAW/'records.bin').open('wb') as records, (RAW/'names.bin').open('wb') as names:
            for num,row in enumerate(inp,1):
                fields = row.split(b'\t')
                kind = lut.get(fields[7])
                if kind is None:
                    continue
                name = fields[1].strip()
                if name.lower() in nulls:
                    continue
                pop = int(fields[14] or 0) if fields[6] == b'P' else 0
                x,y = float(fields[5]),float(fields[4])
                if not (-180 <= x <= 180 and -90 <= y <= 90):
                    continue
                records.write(RECORD.pack(int(fields[0]),x,y,kind,pop,offset,len(name)))
                names.write(name)
                offset += len(name)
                selected += 1
                if selected % 1000000 == 0:
                    log('Extracted',selected,'sites from',num,'source records')
        stamp.write_text(json.dumps(dict(signature=signature,total=num,selected=selected)))
        log('Selected',selected,'of',num)
    return keys

def connect(db):
    return sqlite3.connect((DATA / (db+'.sqlite')).as_uri()+'?mode=ro&immutable=1',uri=True)

def polygon(raw):
    """GeoJSON polygon parser. Avoid a large GEOS JSON tree for millions of vertices."""
    text = gzip.decompress(raw)
    if len(text) < 10000:
        return sh.from_geojson(text)
    feature = orjson.loads(text)
    def make(rings):
        return sh.Polygon(np.asarray(rings[0]), [np.asarray(hole) for hole in rings[1:]])
    if feature['type']=='MultiPolygon':
        return sh.MultiPolygon([make(rings) for rings in feature['coordinates']])
    return make(feature['coordinates'])


def assign(rows):
    """Ask the tree for bbox candidates, then check the full shoreline including holes."""
    cache = RAW/'assignments.npy'
    stamp = RAW/'assignment.json'
    meta = (DATA/'geo.sqlite').stat()
    signature = [(RAW/'extraction.json').read_text(),meta.st_size,meta.st_mtime_ns]
    if cache.exists() and stamp.exists() and json.loads(stamp.read_text()) == signature:
        log('Reusing membership test')
        return np.load(cache)
    placements = np.full(len(rows),-1,dtype=np.int32)
    geo = connect('geo')
    # A broad box mask limits the number of allocated GEOS points.
    bounds = np.array(geo.execute('SELECT id,west,south,east,north FROM idx ORDER BY id').fetchall())
    bbox = sh.box(*bounds[:,1:].T)
    log('Envelope screening:',len(bounds),'island shapes')
    region_tree = sh.STRtree(bbox)
    relevant = []
    for offset in range(0,len(rows),250000):
        chunk = rows[offset:offset+250000]
        hits = region_tree.query(sh.points(chunk['x'],chunk['y']))
        relevant.append(offset+np.unique(hits[0]))
    del region_tree
    ids = np.concatenate(relevant)
    log('Sites crossing bounding boxes:',len(ids))
    xs,ys = rows['x'][ids],rows['y'][ids]
    tree = sh.STRtree(sh.points(xs,ys))
    log('Geometry tests starting')
    tested = covered = ambiguous = 0
    for offset in range(0,len(bounds),5000):
        local,sites = tree.query(bbox[offset:offset+5000])
        positions,lo = np.unique(local,return_index=True)
        for i,start,end in zip(positions,lo,np.r_[lo[1:],len(local)]):
            shape = int(bounds[offset+i,0])
            selected = sites[start:end]
            raw = geo.execute('SELECT geometry FROM shapes WHERE id=?',(shape,)).fetchone()[0]
            poly = polygon(raw)
            if len(selected)>2:
                sh.prepare(poly)
            mask = sh.contains_xy(poly,xs[selected],ys[selected])
            tested += len(selected)
            if not mask.any():
                continue
            included = ids[selected[mask]]
            # A point in overlapping polygons is not evidence for a unique island.
            conflict = placements[included] != -1
            placements[included] = np.where(conflict,-2,shape)
            ambiguous += int(conflict.sum())
            covered += len(included)
        if offset%25000==0 or offset+5000>=len(bounds):
            log(min(offset+5000,len(bounds)),'shapes,',tested,'tested,',covered,'interior,',ambiguous,'ambiguous')
    geo.close()
    np.save(cache,placements)
    stamp.write_text(json.dumps(signature))
    return placements

EARTH_KM = 6371.0088
MAX_KM = 25.0
DEPTH = 4

def vectors(x,y):
    lon,lat = np.deg2rad(x),np.deg2rad(y)
    clat = np.cos(lat)
    return np.column_stack((np.cos(lon)*clat,np.sin(lon)*clat,np.sin(lat)))


def nearby(rows,membership,keys,types):
    """Nearest separate feature classes by sphere chord distance, excluding same-island sites."""
    geo = connect('geo')
    data = geo.execute('SELECT id,lon,lat FROM island_meta ORDER BY id').fetchall()
    geo.close()
    names = connect('names2')
    names.execute('ATTACH DATABASE ? AS xref',((DATA/'links2.sqlite').as_uri()+'?mode=ro&immutable=1',))
    data += names.execute('''SELECT 1000000000+n.id,n.lon,n.lat FROM names n
        LEFT JOIN xref.links l ON l.gid=n.id WHERE l.shape IS NULL ORDER BY n.id''').fetchall()
    names.close()
    pins = np.array(data)
    del data
    ids = pins[:,0].astype(np.int64)
    assert len(np.unique(ids)) == len(ids)
    pin_vector = vectors(pins[:,1],pins[:,2])
    best = np.full((len(ids),len(CLASSES)), np.inf)
    targets = np.full((len(ids),len(CLASSES)),-1,dtype=np.int32)
    cutoff = 2 * math.sin(MAX_KM / (2*EARTH_KM))
    classes = np.array([list(CLASSES).index(types[k][0]) for k in keys],dtype=np.uint8)
    site_class = classes[rows['kind']]
    for i,category in enumerate(CLASSES):
        selected = np.flatnonzero((site_class == i) & (membership != -2))
        tree = cKDTree(vectors(rows['x'][selected],rows['y'][selected]))
        for start in range(0,len(ids),100000):
            slice_ = slice(start,start+100000)
            distances,neighbors = tree.query(pin_vector[slice_],k=3,distance_upper_bound=cutoff,workers=4)
            for j in range(3):
                valid = np.flatnonzero(np.isfinite(distances[:,j]) & ~np.isfinite(best[slice_,i]))
                records = selected[neighbors[valid,j]]
                other = membership[records] != ids[start+valid]
                points = start+valid[other]
                best[points,i] = distances[valid[other],j]
                targets[points,i] = records[other]
        log('Nearby',category,'records near',int(np.isfinite(best[:,i]).sum()),'pins')
        del tree
    order = np.argsort(best,axis=1)[:,:DEPTH]
    nearest = np.take_along_axis(targets,order,axis=1)
    chords = np.take_along_axis(best,order,axis=1)
    chosen,positions = np.nonzero(nearest >= 0)
    records = nearest[chosen,positions]
    km = (2*EARTH_KM)*np.arcsin(chords[chosen,positions]/2)
    log('Prepared',len(records),'context links for',len(np.unique(chosen)),'of',len(ids),'pins')
    return ids[chosen], positions+1, records, np.round(km,3)


SCHEMA = '''
PRAGMA journal_mode=OFF;
PRAGMA synchronous=OFF;
PRAGMA temp_store=MEMORY;
CREATE TABLE site_types(code TEXT PRIMARY KEY, category TEXT NOT NULL, label TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE sites(gid INTEGER PRIMARY KEY, shape INTEGER, name TEXT NOT NULL, code TEXT NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL, pop INTEGER, rank INTEGER NOT NULL,
    FOREIGN KEY(code) REFERENCES site_types(code));
CREATE TABLE site_counts(shape INTEGER, category TEXT, total INTEGER NOT NULL,
    PRIMARY KEY(shape, category)) WITHOUT ROWID;
CREATE TABLE site_top(shape INTEGER, category TEXT, position INTEGER, gid INTEGER NOT NULL,
    PRIMARY KEY(shape, category, position), FOREIGN KEY(gid) REFERENCES sites(gid)) WITHOUT ROWID;
CREATE TABLE near_sites(pin INTEGER, position INTEGER, gid INTEGER NOT NULL, km REAL NOT NULL,
    PRIMARY KEY(pin,position), FOREIGN KEY(gid) REFERENCES sites(gid)) WITHOUT ROWID;
'''
SUMMARIZE = '''
CREATE INDEX sites_by_shape ON sites(shape,code,rank DESC) WHERE shape IS NOT NULL;
INSERT INTO site_counts
SELECT shape,category,count(1) FROM sites JOIN site_types USING(code)
WHERE shape IS NOT NULL GROUP BY shape,category;
INSERT INTO site_top
WITH distinct_names AS (
  SELECT shape,category,code,gid,name,rank,
         row_number() OVER(PARTITION BY shape,category,name COLLATE NOCASE ORDER BY rank DESC,gid) same_name
  FROM sites JOIN site_types USING(code) WHERE shape IS NOT NULL
), by_code AS (
  SELECT *,row_number() OVER(PARTITION BY shape,category,code ORDER BY rank DESC,gid) same_code
  FROM distinct_names WHERE same_name=1
), ordered AS (
  SELECT shape,category,gid,row_number() OVER(
    PARTITION BY shape,category
    ORDER BY CASE WHEN category='Settlement' THEN 0 ELSE same_code END,rank DESC,gid
  ) position FROM by_code
)
SELECT shape,category,position,gid FROM ordered WHERE position<=4;
ANALYZE;
'''

def build(rows,membership,keys,types):
    pins,pos,indices,kms = nearby(rows,membership,keys,types)
    wanted = membership >= 0
    wanted[indices] = True
    keep = np.flatnonzero(wanted)
    keep = keep[np.argsort(rows['gid'][keep])]
    log('Copying',len(keep),'unique site records')
    names = (RAW/'names.bin').read_bytes()
    source = rows[keep]
    def site_rows():
        for row,shape in zip(source,membership[keep]):
            gid,x,y,kind,pop,offset,size = row.tolist()
            code = keys[kind]
            name = names[offset:offset+size].decode('utf8')
            category,_,tier = types[code]
            if category != 'Settlement':
                pop = 0
            priority = (pop*4 if pop else 0)+tier
            yield gid,int(shape) if shape>=0 else None,name,code,y,x,pop or None,priority
    def links():
        gids = rows['gid'][indices]
        for pin,position,gid,km in zip(pins,pos,gids,kms):
            yield int(pin),int(position),int(gid),float(km)
    out = RAW/'new.sqlite'
    if out.exists():
        out.unlink()
    db = sqlite3.connect(out)
    db.executescript(SCHEMA)
    db.executemany('INSERT INTO site_types VALUES(?,?,?)',((k,types[k][0],types[k][1]) for k in keys))
    db.executemany('INSERT INTO sites VALUES(?,?,?,?,?,?,?,?)',site_rows())
    log('Inserting nearby site references')
    db.executemany('INSERT INTO near_sites VALUES(?,?,?,?)',links())
    log('Computing presentation samples')
    db.executescript(SUMMARIZE)
    db.commit()
    log('Coverage by type',db.execute('SELECT category,sum(total),count(*) FROM site_counts GROUP BY category').fetchall())
    log('Interior coverage',db.execute('SELECT count(distinct shape),sum(total) FROM site_counts').fetchone())
    log('Nearby coverage',db.execute('SELECT count(distinct pin),count(*) FROM near_sites').fetchone())
    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    assert not db.execute('PRAGMA foreign_key_check').fetchone()
    db.close()
    out.replace(DATA/'book_sites.sqlite')
    log('Finished')


if __name__ == '__main__':
    types = classifications()
    keys = extract(types)
    rows = np.memmap(RAW/'records.bin',dtype=DT,mode='r')
    membership = assign(rows)
    build(rows,membership,keys,types)
