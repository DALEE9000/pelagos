"""Adjudicate the four location screens in audit/review.csv, leaving the atlas untouched.

The location audit tests JRC maximum water extent, not a current coastline.
For unlinked sites we look for positive identification in a second source.
We never infer a new feature identity from proximity to unrelated land.
"""
import csv
import gzip
import json
import math
import re
import sqlite3
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'raw/qa'
sys.path[:0] = [str(ROOT / 'raw/geo/lib')]
import shapely as sh
from shapely.affinity import affine_transform
from shapely.ops import nearest_points
from link import normal

FLAGS = ('Outside outline', 'Open water', 'Dry mainland', 'Dry on larger island')
USGS = 'https://doi.org/10.5066/P91ZCSGM'
WATER = 'https://global-surface-water.appspot.com/download'
GNIS = 'https://edits.nationalmap.gov/apps/gaz-domestic/public/summary/'
INDO = 'https://github.com/cahyadsn/wilayah/blob/master/db/wilayah_pulau.sql'
CHAD = 'https://science.nasa.gov/earth/earth-observatory/lake-chads-water-wetlands-and-dunes-154407/'
GROUP = re.compile(r'\b(?:islands|islets|isles|keys|group|archipelago|atolls?|atholhu|lagoon|caldera|îles|îlots|ilhas|islas|isletas|islotes|pulau[- ]pulau|ostrova|skerries|öarna|øyene|luodot)\b',re.I)
STORIES = {
    'antarctic': 'The editorial Deception Island pin marks the flooded volcanic caldera.',
    'clipperton': 'The editorial Clipperton pin represents the lagoon and surrounding atoll.',
    'stromboli': 'The Stromboli story uses an editorial location on the volcanic island’s coast.',
}
# Alternate spellings and label errors on the much larger USGS polygons.
# Only accept the existing marker after a strict original-geometry test.
WHOLE = {
    'n2070349':273881, 'n5905892':273869, 'n5947793':273785,
    'n2196625':273790, 'n8605444':273783, 'n6983690':273880,
    'n6619357':273773, 'n1642777':273882, 'n2125177':273855,
}
# Text identifies rocks or reefs whose area is easily missed by Landsat,
# or whose upper surface can be covered at high water. Check article positions.
SMALL = {'Middle Brother','Pandora Reef','Pedra Branca','Sidmouth Rock',
         'South Black Rock','Nisída Chína','Fastnet Rock','Middle Rocks',
         'Qixingyan','Cannon Rock','Eddystone Rocks','Wolf Rock','Begg Rock',
         'Looe Key','Sombrero Key','Vanderbilt Reef','Eddystone'}
# A matching national coordinate can repeat a transcription error. Read the
# location narrative and the history in the underlying GNIS record as well.
CONFLICT = {
    'n5880029':'GNIS describes the Gulf of Alaska near Shuyak Island, far south of this inland Brooks Range pin.',
    'n5873576':'GNIS places Seal Island near Knight Island in Prince William Sound, far south of this inland pin.',
    'n4045504':'GNIS says the historic Attu rock report could not be positively identified.',
    'n5857876':'GNIS reports that the historical identification of Botinski Island is uncertain.',
    'n5846484':'GNIS identifies the group near Sitka but this pin lies about 61 km east of its main island.',
    'n4941422':'GNIS describes Salem Harbor at Marblehead, inconsistent with this pin south of New Bedford.',
    'n5557000':'GNIS describes a channel by El Capitan Island more than 100 km north of this pin.',
    'n5873526':'The Coast Pilot survey cited by GNIS could not locate Scotland Rock.',
}

@lru_cache(None)
def database(name):
    conn = sqlite3.connect((ROOT / f'data/{name}.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
    conn.row_factory = sqlite3.Row
    return conn

def record(db, table, field, value):
    row = database(db).execute(f'SELECT * FROM {table} WHERE {field}=?',(value,)).fetchone()
    return dict(row) if row else {}

def geometry(sid):
    raw = database('geo').execute('SELECT geometry FROM shapes WHERE id=?',(sid,)).fetchone()[0]
    return sh.from_geojson(gzip.decompress(raw))

def decision(action, reason, source, **coords):
    assert source.startswith('https://') and reason
    return dict(action=action,reason=reason,source=source,**coords)

def interior(g, x, y, m):
    # At <700 m offsets a local equirectangular metric keeps longitude
    # displacement proportional to distance. The buffer is strictly inward.
    sx, sy = 111195*math.cos(math.radians(y)),111195
    plane = affine_transform(g,[sx,0,0,sy,-sx*x,-sy*y])
    origin = sh.Point(0,0)
    for inset in (10,3,1,0):
        if inset:
            land = plane.buffer(-inset,quad_segs=4)
            if land.is_empty:
                continue
            p = nearest_points(land,origin)[0]
            u,v = x+p.x/sx,y+p.y/sy
        else:
            u,v = m['lon'],m['lat']
        u,v = round(u,6),round(v,6)
        if all(sh.contains_xy(g,round(u,d),round(v,d)) for d in (5,6)):
            metres = round(math.hypot((u-x)*sx,(v-y)*sy))
            return u,v,metres,inset

def outside(r, n, x, y, classification):
    key = r['key']
    sid = int(r['survey_id'])
    if key in STORIES:
        return decision('retain',STORIES[key],r['reader'])
    link = record('links2','links','shape',sid)
    m = record('geo','island_meta','id',sid)
    labels = [n['name'],n['ascii'],*(n['aliases'] or '').split(',')]
    matched = normal(m['name'] or '')
    if not (matched and link.get('gid')==n['id'] and link.get('method')=='name & proximity'
            and any(normal(a)==matched for a in labels if a)):
        return decision('quarantine',f'The name link to USGS outline {sid} could not be reproduced.',USGS)
    if classification in {'PEN','CAPE'}:
        return decision('quarantine',f'GeoNames classifies this location as a peninsula or cape despite the nearby USGS island {sid}.',USGS)
    if n['feature_name'] in ('Archipelago','Atoll') or any(GROUP.search(t) for t in (r['name'],m['name'] or '')) or key in {'n7603131','n4973899','n5863836','n5811258'}:
        return decision('retain',f'The name covers a group or atoll, so the pin need not fall on the one linked USGS outline {sid}.',USGS)
    g = geometry(sid)
    assert not sh.intersects_xy(g,x,y),key
    if sh.contains_xy(g.convex_hull,x,y):
        return decision('retain',f'The pin lies within the span of USGS outline {sid}, consistent with a bay or lagoon center.',USGS)
    candidate = interior(g,x,y,m)
    if candidate:
        u,v,metres,inset = candidate
        if metres < 750 and metres <= 1000*float(r['outside_usgs_km'])+55:
            assert sh.contains_xy(g,u,v)
            return decision('correct',f'The pin moved {metres} m to a verified interior point of the matching USGS outline {sid}.',USGS,lon=u,lat=v)
    return decision('quarantine',f'No close, stable interior point was verified in USGS outline {sid}.',USGS)

def national(key):
    reg = record('local_registers','registers','place',key)
    if reg:
        a = json.loads(reg['record'])
        if reg['kind']=='US':
            return 'USGS GNIS',a['identifier'],round(reg['km']*1000),GNIS+a['identifier']
        return a['source'],a['identifier'],round(reg['km']*1000),a['link']
    reg = record('local_indonesia','islands','place',key)
    if reg:
        return 'Indonesia’s 2025 island register',reg['code'],round(reg['km']*1000),INDO
    reg = record('deep_usgs','charts','key',key)
    if reg:
        return 'USGS GNIS',reg['gnis'],reg['metres'],GNIS+reg['gnis']

def article(key,n):
    return (record('book_text','articles','gid',n['id']) or
            record('local_text','local_articles','key',key) or
            record('deep_text','deep_articles','key',key))

def unlinked(r,n,x,y,classification):
    key = r['key']
    coast = float(r['nearest_approx_coast_km'])
    flags = r['flags']
    water = 'Open water' in flags
    point = f'https://www.geonames.org/{n["id"]}/' if n['id']>0 else f'https://www.wikidata.org/wiki/Q{-n["id"]}'
    if key=='n-21884709':
        return decision('quarantine','The old GeoNames link now resolves to Queensland’s Quoin Island, already indexed as n2206189.','https://www.geonames.org/2206189/quoin-island.html')
    if key in WHOLE:
        sid = WHOLE[key]
        if sh.contains_xy(geometry(sid),x,y):
            return decision('retain',f'The pin is inside the matching large island’s USGS outline {sid}, where a dry center is expected.',USGS)
    if key=='n5981964':
        return decision('retain','The Queen Elizabeth Islands marker represents the Canadian Arctic archipelago as a whole.',point)
    if key in {'n8180217','n5874117'}:
        return decision('retain',f'The marker represents the {r["name"]} as a group, so it may fall between islands.',point)
    if 'Registry redirect' in flags:
        return decision('quarantine','The registry redirects the identifier and the 6 km water screen offers no independent land fix.',point)
    if water:
        t = article(key,n)
        if n['code']=='ATOL' or key=='n-24997913' or (t and re.search(r'\b(?:is an? atoll|oval-shaped atoll)\b',t['lead'] or '',re.I)):
            return decision('retain','The source identifies an atoll or island group whose representative center may fall in open water.',t.get('url') or point)
        if r['name'] in SMALL and t and (t['offset_km'] if t['offset_km'] is not None else 99)<.6:
            return decision('retain',f'The linked account places this small feature within {math.ceil(1000*t["offset_km"])} m of the pin despite the all-water screen.',t['url'])
    if 'Source disagreement' in flags or classification:
        detail = 'a conflicting registry position' if 'Source disagreement' in flags else f'GeoNames class {classification}'
        return decision('quarantine',f'The {"all-water" if water else "dry"} 6 km screen and {detail} leave the island identification uncertain.',point)
    reg = national(key)
    if key in CONFLICT:
        return decision('quarantine',CONFLICT[key],reg[3])
    if reg and not water:
        # Dry wetland hammocks can be gazetted islands. Require a nearby swamp
        # name or the Okefenokee region in addition to an official GNIS match.
        wet = '(SWMP)' in r['evidence'] or (-82.72<=x<=-82.1 and 30.55<=y<=31.09)
        if not wet:
            return decision('quarantine',f'GNIS record {reg[1]} matches the name but no water was detected within the 6 km square.',reg[3])
    if reg and reg[2]<=250:
        ref,identifier,metres,url = reg
        condition = 'the all-water screen' if water else 'a dry screen in wetland country'
        return decision('retain',f'{ref} record {identifier} confirms the registered point within {metres+1} m despite {condition}.',url)
    if reg:
        ref,identifier,metres,url = reg
        return decision('quarantine',f'{ref} record {identifier} differs by about {metres} m and no local land was resolved.',url)
    if not water and r['territory']=='Chad' and 13.5<=y<=14.4 and 13.6<=x<=14.3:
        return decision('quarantine',f'The Lake Chad region has changing shorelines and no water was detected in the 6 km square at {r["name"]}.',CHAD)
    if water:
        return decision('quarantine',f'Both coast maps put the pin about {coast:.1f} km or more offshore and the 6 km water screen found no land.',WATER)
    if 'Dry on larger island' in flags:
        return decision('quarantine',f'The pin lies about {coast:.1f} km inland on larger land with no surrounding water resolved in the 6 km screen.',WATER)
    return decision('quarantine',f'The pin lies at least about {coast:.1f} km inland on both maps with no detected water in the 6 km square.',WATER)

def main():
    with (ROOT/'audit/review.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = [r for r in csv.DictReader(f) if any(a in r['flags'] for a in FLAGS)]
    types = json.loads((QA/'reclassified.json').read_text(encoding='utf8'))
    result = {}
    counts = Counter()
    for r in rows:
        key = r['key']
        flag, = [f for f in FLAGS if f in r['flags']]
        x,y = float(r['longitude']),float(r['latitude'])
        name = record('names2','names','id',int(key[1:])) if key.startswith('n') else {}
        code = types.get(key[1:],[None]*5)[4]
        fn = outside if flag=='Outside outline' else unlinked
        d = fn(r,name,x,y,code)
        assert key not in result and ('lat' in d)==('lon' in d)==(d['action']=='correct')
        result[key] = d
        counts[flag,d['action']]+=1
    assert len(result)==3519
    print(counts,flush=True)
    (QA/'shore_decisions.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')

if __name__=='__main__':
    main()
