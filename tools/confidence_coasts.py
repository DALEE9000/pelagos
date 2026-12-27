"""Review the 753 coastal, dry and polar exceptions against the frozen v1 ledger.

Advisory JSON only. Input databases are immutable. JRC maximum water extent
is a screening layer, not proof of a present-day shoreline. The OpenStreetMap
snapshot comes from classify_coasts.py and only models marine boundaries.
"""
import csv
import gzip
import io
import json
import math
import sqlite3
import sys
import zipfile
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT/'raw/qa'
sys.path.insert(0,str(ROOT/'raw/geo/lib'))
import numpy as np
import shapely as sh

USGS = 'https://doi.org/10.5066/P91ZCSGM'
WATER = 'https://global-surface-water.appspot.com/download'
GNIS = 'https://edits.nationalmap.gov/apps/gaz-domestic/public/summary/'
IDREG = 'https://github.com/cahyadsn/wilayah/blob/master/db/wilayah_pulau.sql'
CAREG = 'https://toponymes.rncan.gc.ca/search-place-names/unique?id='
SCAR = 'https://placenames.aq/place-names/'
WD = 'https://www.wikidata.org/wiki/'
CHINA = 'https://www.fmprc.gov.cn/diaoyudao/chn/xwdt/201209/t20120915_8523866.htm'
CHAD = 'https://science.nasa.gov/earth/earth-observatory/lake-chads-water-wetlands-and-dunes-154407/'

def csvrows(filename):
    with filename.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

@lru_cache(None)
def conn(name):
    path = ROOT/f'data/{name}.sqlite'
    return sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)

def load():
    global ledger, rows, library, rich, marine, survey, scar, comparison
    ledger={r['key']:r for r in csvrows(QA/'review-v1.csv')}
    rows={r['key']:r for r in csvrows(ROOT/'audit/review.csv')
          if ledger[r['key']]['action']=='quarantine' and
          r['flags'].startswith(('Dry mainland','Dry on larger island','Open water','Ice','Polar'))}
    assert len(rows)==753
    lib=json.load(gzip.open(ROOT/'catalog/library.bin'))
    bit=1<<lib['fields'].index('rich')
    library={a[0]:a[1] for a in lib['rows']}
    rich={a[0] for a in lib['rows'] if a[7]&bit and a[0] in rows}
    marine=dict(np.load(QA/'marine.npz'))
    survey={s['name_id']:s for s in csvrows(QA/'scar.csv')}
    scar={s['key']:s for s in csvrows(ROOT/'audit/antarctica.csv')}
    comparison=json.loads((QA/'wd_compare.json').read_text(encoding='utf8'))
    for k,r in rows.items():
        assert abs(float(ledger[k]['original_lat'])-float(r['latitude']))<.00001
        assert abs(float(ledger[k]['original_lon'])-float(r['longitude']))<.00001

def position(k):
    return tuple(float(rows[k][c]) for c in ('latitude','longitude'))

def site(k):
    return 'https://www.geonames.org/'+k[1:]+'/' if k.startswith('n') and k[1]!='-' else WD+'Q'+k[2:]

def osm(k):
    y,x=position(k)
    return f'https://www.openstreetmap.org/?mlat={y}&mlon={x}#map=18/{y}/{x}'

def surface(k):
    i=int(rows[k]['map_serial'])-1
    return float(marine['area'][i]),float(marine['km'][i])

def distance(a,b):
    return 111.195*math.hypot(a[0]-b[0],(a[1]-b[1])*math.cos(math.radians(a[0])))

def article(k):
    for name,tab,field,v in (
        ('book_text','articles','gid',int(k[1:])),
        ('local_text','local_articles','key',k),
        ('deep_text','deep_articles','key',k)):
        hit=conn(name).execute(f'SELECT url FROM {tab} WHERE {field}=?',(v,)).fetchone()
        if hit:return hit[0]
    raise KeyError(k)

result={}
def put(k,confidence,category,reason,source,source2=None,coords=None,target=None):
    assert k in rows and k not in result,k
    assert confidence in {'verified','probable','unresolved'}
    assert (category=='quarantine')==(confidence=='unresolved')
    assert category in {'ocean','freshwater','historical','other','ice','quarantine'}
    d=dict(confidence=confidence,category=category,reason=reason,source=source)
    if source2 and source2!=source:d['source2']=source2
    assert all(v.startswith('https://') for n,v in d.items() if n.startswith('source'))
    if coords:
        assert -90<=coords[0]<=90 and -180<=coords[1]<=180 and not target
        d.update(lat=round(coords[0],7),lon=round(coords[1],7))
    if target:
        assert confidence=='verified' and target in library and ledger.get(target,{}).get('action') not in ('quarantine','redirect')
        d['target']=target
    result[k]=d

def unresolved(k,reason,source=None,source2=None):
    put(k,'unresolved','quarantine',reason,source or site(k),source2)

def curated():
    # A historical marker indicates an approximate site, not a current island.
    entries=[
      ('n-28041251','probable','freshwater','The local account places Île Foin in the Charente at Civray, where narrow channels can evade the water screen.',None),
      ('n-902341','verified','historical','A Wuppertal project report documents the filling of the southern branch of the Wupper at Brausenwerth.','https://neue-ufer-wuppertal.de/fileadmin/user_upload/PDFs/2019_05_29_neue_ufer_wuppertal_Flutgraben.pdf#page=3'),
      ('n-60695991','probable','freshwater','The Russian account puts Kamain in the Chulyshman delta at Lake Teletskoye and describes a changing shoreline.',None),
      ('n-814010','verified','historical','A flood changed the channel of the Arikaree at the Beecher Island battlefield in 1935.','https://npgallery.nps.gov/GetAsset/6509e8d0-9203-4374-9990-c00e99b5b713#page=2'),
      ('n3675323','probable','historical','The Colombian account describes Maravilla as a former island in the San Bernardo archipelago.',None),
      ('n-328757','probable','historical','The German account describes a sandbank remaining where the East Frisian island of Bant once stood.',None),
      ('n3213018','probable','historical','Medemsand was an island in the Elbe estuary opposite Otterndorf. This pin marks its approximate former location.',None),
      ('n-1044668','verified','historical','Rose Island was an offshore platform near Rimini that no longer stands.','https://www.lex.unict.it/sites/default/files/crio/papers/CRIO_Papers_74-2024_Calabrese.pdf'),
      ('n-578122','verified','historical','The REM broadcasting platform was moved from the North Sea to Amsterdam. This pin marks the former offshore site.','https://www.rem.amsterdam/history'),
      ('n-7701184','probable','historical','Solomon Islands oral traditions describe a lost island. Its exact location remains uncertain.','https://www.abc.net.au/news/2024-05-08/the-long-lost-island-still-visible-from-space/103740538'),
      ('n-1807875','probable','historical','The Dutch historical account places the lost settlement and island between Wulpen and Koezand. The position is approximate.',None),
      ('n-1851725','probable','historical','The French account describes a vanished sandbank in northern Felidhu Atoll. The water screen found no exposed land.',WATER),
      ('n-14251161','probable','other','A local description identifies Raggadu as a sandbank in Felidhu Atoll. Its exposure above water is uncertain.',WATER),
      ('n-11151285','verified','ocean','The operator identifies the Tokyo Bay parking area as Kisarazu artificial island, and the pin falls on mapped land.','https://www.umihotaru.com/en/umihotaru/'),
      ('n-7059774','verified','ocean','Federal records describe Northstar as a gravel production island in the Beaufort Sea. Its mapped coast encloses the pin.','https://www.boem.gov/sites/default/files/uploadedFiles/BOEM/About_BOEM/BOEM_Regions/Alaska_Region/Environment/Environmental_Analysis/2009_0901_BO4NS_LB.pdf#page=6'),
      ('n-12730526','verified','ocean','A USGS outline encloses this pin on the young island in Musura Bay, at the Danube mouth.',USGS),
      ('n-29025952','verified','ocean','The USGS outline for Char Piya encloses this pin. Char Piya is another name for Bhasan Char.',USGS),
      ('n-4322113','probable','ocean','The Svalbard account describes an island found in 2004. The modern coastline shows a detached skerry at the pin.',osm('n-4322113')),
      ('n1864280','probable','ocean','Eboshijima Lighthouse is within 70 m of this pin in Karatsu Bay. A mapped coast passes within 5 m.','https://en.wikipedia.org/wiki/Eboshijima_Lighthouse'),
      ('n2760296','probable','ocean','The Greenland account places Hovgaard between Dijmphna Sound and the Greenland Sea, beside a glacier terminus.',WD+'Q17518525'),
    ]
    for k,status,cat,reason,url in entries:
        if k in {'n-29025952','n-12730526'}:
            sid=89794 if k=='n-29025952' else 322536
            y,x=position(k)
            assert sh.contains_xy(shape(sid),x,y)
        if k in {'n-11151285','n-7059774','n-4322113'}:
            assert 0<surface(k)[0]<1
        put(k,status,cat,reason,url or article(k),osm(k) if k in {'n-11151285','n-7059774'} else article(k) if url else site(k))
    put('n5530052','verified','historical','Two nineteenth-century courses of the Rio Grande enclosed San Elizario and nearby towns on La Isla.','https://www.tshaonline.org/handbook/entries/la-isla',GNIS+'1367494')
    put('n50349','verified','other','NASA imagery shows a sandy isthmus joining the rocky Hafun Peninsula to mainland Somalia.','https://esrs.jsc.nasa.gov/Collections/EarthFromSpace/photoinfo.pl?PHOTO=STS049-87-35',site('n50349'))
    put('n13286090','probable','freshwater','A local history identifies the island in a bend of the River Esk at Egton Bridge, once used for the gooseberry show.','https://www.cooksinfo.com/egton-bridge-gooseberry-show',site('n13286090'))
    put('n3313405','probable','other','The Irish townland index records Clera Island as a subdivision of Ardkeenan. Water around it remains unconfirmed.','https://townlands.ie/roscommon/athlone/drum/thomastown/ardkeenan/clera-island/',site('n3313405'))
    put('n1733712','verified','ocean','The mapped shore encloses the pin on Ligitan, a small island in the Celebes Sea off Sabah.','https://api.icj-cij.org/sites/default/files/case-related/102/102-20021217-JUD-01-00-EN.pdf#page=14',osm('n1733712'))
    put('n5568823','verified','ocean','The US Lighthouse Society locates St. George Reef Lighthouse on Northwest Seal Rock, where the mapped coast encloses the pin.','https://archives.uslhs.org/places/st-george-reef',osm('n5568823'))
    assert all(0<surface(k)[0]<1 for k in ('n1733712','n5568823','n-12608322'))
    put('n-12608322','verified','other','Korea’s heritage register identifies a seabird breeding site on Sindo. This point marks the protected site.','https://www.heritage.go.kr/heri/cul/culSelectRegionList.do?ccbaLcto=31&pageNo=1_1_3_1&s_ctcd=23',article('n-12608322'))
    unresolved('n-2162526','An older account describes a vanished sandbank, while a recent local map lists a resort with a similar name. The site is uncertain.',article('n-2162526'),'https://map.siyamex.com/island/v-kunaaveshi/')
    unresolved('n-2461405','The French account describes an almost vanished islet. The pin falls about 63 m outside the mapped coastline.',article('n-2461405'),osm('n-2461405'))
    unresolved('n6066508','The Canadian register places a Marker Island five degrees farther south. The name alone cannot confirm a match.',CAREG+'OAKKA',site('n6066508'))
    put('n-7195844','probable','historical','The 1989 US Antarctic gazetteer records Pingvin at this point near the West Ice Shelf. Its current shoreline is uncertain.','https://pubs.usgs.gov/msb/7000091/report.pdf#page=116','https://www.tandfonline.com/doi/full/10.1080/03014223.2000.9518219')
    put('n1623842','verified','other','Timor Barat is the western region of Timor. The pin is on the main island.',WD+'Q862471',USGS)
    # Positions in the 2012 geographical names table, without any assertion
    # about jurisdiction. Two source records lost a degree of longitude.
    for k,no,latmin,lond,lonmin in [('n-15914850',39,55.5,124,33.7),('n-15915516',42,55.3,124,33.3),('n-15923957',68,46.8,123,32.5)]:
        put(k,'verified','ocean',f'Entry {no} in the 2012 Chinese geographical names table gives {lond}°{lonmin}′ E, 25°{latmin}′ N.',CHINA,article(k),coords=(25+latmin/60,lond+lonmin/60))
    # The guide coordinate can fall within a bay. Prefer the actual USGS
    # interior representative of this particular named polygon.
    sid=289141
    label,y,x=conn('geo').execute('SELECT name,lat,lon FROM island_meta WHERE id=?',(sid,)).fetchone()
    assert label=='Ko Phi Phi Lee' and sh.contains_xy(shape(sid),x,y)
    assert distance((7.67889,98.765),(y,x))<1
    put('n1116227','verified','ocean','The island account and the USGS outline for Ko Phi Phi Lee agree north of the original offshore pin.',USGS,article('n1116227'),coords=(y,x))

    # Level 3 represents land inside a lake or river. A mainland screen alone
    # misses these nested polygons because they are inside a continental shell.
    shore=np.load(QA/'shore.npz')
    lake,land=shore['area2'],shore['area3']
    for k,where in [('n149298','Lake Victoria'),('n2311314','the Congo River'),('n216620','the Congo River')]:
        j=int(rows[k]['map_serial'])-1
        assert lake[j] and land[j]>0
        evidence=article(k) if k!='n216620' else site(k)
        put(k,'verified' if k!='n216620' else 'probable','freshwater',f'The pin falls on an island of about {land[j]:.0f} km² mapped within {where} in the full-resolution GSHHG shoreline data.','https://www.soest.hawaii.edu/wessel/gshhg/',evidence)

def shape(sid):
    raw=conn('geo').execute('SELECT geometry FROM shapes WHERE id=?',(sid,)).fetchone()[0]
    return sh.from_geojson(gzip.decompress(raw))

def polar():
    # Compare feature types to SCAR identifiers, including national aliases.
    for k,num,kind,cat,reason in [
      ('n-7603998','132110','Heights','ice','SCAR identifies an ice-covered upland in the Convoy Range at this position.'),
      ('n6628357','114913','Peninsula','other','The Norwegian Antarctic gazetteer identifies a peninsula on the coast of Dronning Maud Land.'),
      ('n6630568','106834','Cliff','other','SCAR identifies a cliff at the meeting of three glaciers in Victoria Land.'),
      ('n6637469','106987','Cliff','other','The German Antarctic record identifies cliffs facing Rennick Glacier.'),
      ('n6625710','131894','Peak','other','The Antarctic gazetteer identifies a prominent rock spire on Elkhorn Ridge.'),
    ]:
        s=survey[num]
        assert s['feature_type_name']==kind and distance(position(k),(float(s['latitude']),float(s['longitude'])))<.03
        put(k,'verified',cat,reason,SCAR+num,site(k))
    assert survey['105307']['place_id']==survey['131852']['place_id']
    put('n6625636','probable','other','SCAR groups the Chilean name Isla Chandler with Sobral Peninsula on the Graham Land coast.',SCAR+'105307',SCAR+'131852')
    unresolved('n6626107','The Chilean account describes an offshore islet but the shared SCAR record also identifies a coastal point.',SCAR+'106236',SCAR+'134041')
    unresolved('n6620712','The historical US gazetteer places Guest Island at 148° W in Marie Byrd Land, far from this ice-shelf pin at 67° W.','https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=157','https://data.bas.ac.uk/items/13c4d2f1-8903-4d7f-8977-592121975554/')
    for k,r in rows.items():
        if k in result or not r['flags'].startswith(('Ice','Polar')):continue
        s=scar[k]
        if s['SCAR_distance_km']:
            km=float(s['SCAR_distance_km'])
            unresolved(k,f'The nearest matching Antarctic name is {km:,.0f} km away. The local feature remains unidentified.',s['SCAR_link'],site(k) if k.startswith('n') else USGS)
        else:
            unresolved(k,'The Antarctic Digital Database places this pin on an ice shelf. A separate island has not been confirmed.','https://data.bas.ac.uk/items/13c4d2f1-8903-4d7f-8977-592121975554/',site(k))

def national():
    # The full Canadian register includes seven identical titles in the
    # correct provinces. Archipelago coordinates designate the whole group.
    ids={'AALWO':'n6049288','EFMVJ':'n6126000','EJFIW':'n5886696','EJFIR':'n5886712',
         'EJFIQ':'n5886715','AAGRH':'n5951364','EHHGO':'n6126135'}
    with zipfile.ZipFile(ROOT/'raw/local/ca.zip') as z:
        stream=io.TextIOWrapper(z.open(z.namelist()[0]),encoding='utf-8-sig')
        for r in csv.DictReader(stream):
            ident=r['CGNDB ID']
            if ident not in ids:continue
            k=ids[ident]
            assert r['Geographical Name']==rows[k]['name'] and r['Concise Code']=='ISL'
            coords=float(r['Latitude']),float(r['Longitude'])
            km=distance(position(k),coords)
            assert km<20
            kind='group center' if r['Geographical Name'].startswith('Archipel') else 'location'
            put(k,'verified','ocean',f'Canadian record {ident} gives the official {kind} for {r["Geographical Name"]}, {km:.1f} km from the original pin.',CAREG+ident,site(k),coords)
    assert all(k in result for k in ids.values())
    # Compare the Ministry of Home Affairs table to a separate QID coordinate.
    # Requiring agreement within 8 m allows 4-decimal rounding. A nearby name
    # alone is insufficient, especially where there are multiple namesakes.
    ids={'73.71.40006':'n1639218','11.06.40007':'n1215398','64.03.40026':'n1641491',
         '35.12.40001':'n1641223','21.04.40424':'n9007044','12.14.40038':'n7103923',
         '72.08.40003':'n1886472','82.04.40102':'n8044352','13.01.40026':'n8457685',
         '92.03.40207':'n1640892','72.01.40039':'n1886456','61.11.40080':'n1623527',
         '81.03.40233':'n1890742'}
    with (ROOT/'raw/local/pulau.sql').open(encoding='utf8') as f:
        for line in f:
            if line[2:13] not in ids:continue
            code,title,y,x=next(csv.reader([line.strip()[1:-2]],quotechar="'",escapechar='\\'))[:4]
            k=ids[code]
            xy=float(y),float(x)
            q=comparison[k[1:]]
            assert distance(xy,q[2:4])<.008 and distance(position(k),xy)<10
            level='verified' if distance(position(k),xy)<1.1 else 'probable'
            put(k,level,'ocean',f'Indonesia’s 2025 register lists {title} as {code}. Its position agrees with the linked Wikidata coordinates within 8 m.',IDREG,WD+q[4],xy)
    assert all(k in result for k in ids.values())
    # A separate survey or named coordinate must confirm both the narrative
    # attached to the stale point and the location of the existing target.
    for k,old,new,target,y,x,desc,tolerance in [
        ('n5880029','1893507','1398630','n5880037',58.9325,-152.1813889,'the group between Shuyak Island and the Kenai Peninsula',4),
        ('n5873576','1896543','1414558','n5873575',60.4288889,-147.4088889,'the island east of Knight Island in Prince William Sound',.35),
        ('n5557000','1896498','1847221','n5556999',55.9208333,-133.2855556,'the island between El Capitan and Prince of Wales islands',.01)
    ]:
        name,a,b=conn('names2').execute('SELECT name,lat,lon FROM names WHERE id=?',(int(target[1:]),)).fetchone()
        assert name==rows[k]['name'] and distance((y,x),(a,b))<tolerance
        put(k,'verified','ocean',f'The original GNIS description identifies {desc}. The matching coastal record is already in the atlas.',GNIS+old,GNIS+new,target=target)
    put('n5846484','verified','ocean','The Alaska place-name dictionary locates this group south of Sitka at 135°20′ W. The old longitude was a degree too far east.','https://rowalaska.net/archives/resources/odds_ends/Leftovers/Alaska_Place_Names.pdf#page=1035',GNIS+'1422083',(57+2/60,-135-20/60))
    put('n2067987','verified','ocean','The Kimberley island account agrees with the existing Lamarck Island survey near 14°47′ S, 125°01′ E.','https://en.wikipedia.org/wiki/Lamarck_Island%2C_Western_Australia',USGS,target='n13412650')
    put('n13285595','probable','freshwater','A geolocated photograph documents the Lud Stream Islands dividing the River Wharfe near Bolton Abbey.','https://www.geograph.org.uk/photo/6640423',site('n13285595'))

def remaining():
    for k,r in rows.items():
        if k in result:continue
        v=ledger[k]
        area,km=surface(k)
        # A mapped, detached marine polygon at the exact position resolves
        # the broad marine setting only. It cannot independently prove a name.
        if r['flags']=='Open water' and 0<area<1:
            size=f'{area*1e6:,.0f} m²' if area<.01 else f'{area:.3f} km²'
            put(k,'probable','ocean',f'OpenStreetMap shows a separate island of about {size} at this pin. The name remains provisional.',osm(k),site(k))
        elif r['flags']=='Open water' and km<.1:
            unresolved(k,f'A mapped coast lies about {max(1,round(km*1000))} m away, but the pin is offshore and the feature lacks a confirmed outline.',osm(k),site(k))
        elif r['flags']=='Open water' and area>100000:
            unresolved(k,'The mapped coastline connects this position to the mainland. A separate island or former channel is unconfirmed.',osm(k),site(k))
        elif r['territory']=='Chad':
            unresolved(k,f'Lake Chad’s shore has shifted. No water appeared in the 6 km square around {r["name"]}, and a former island is unconfirmed.',CHAD,WATER)
        elif GNIS in v['source']:
            unresolved(k,v['evidence'],v['source'],site(k))
        elif k in rich:
            reason={
                'n-16849860':'The account places Buwaning near Pitas, but the mapped marine coast is almost 4 km from this pin.',
                'n-55625125':'The Reef Islands account gives a different position several kilometres away. Neither point has a confirmed shore.',
                'n-3802812':'The account describes a separate Severnaya Zemlya island. The mapped pin lies on a much larger island.',
                'n1886639':'The account describes an inhabited island in the Spermonde group but no local shore supports this position.',
                'n3626179':'The account describes an Atlantic coastal island. Both coast maps and the local water screen place this pin inland.',
            }.get(k)
            if reason:unresolved(k,reason,article(k),osm(k))
            else:unresolved(k,v['evidence'],v['source'],site(k))
        elif r['flags']=='Open water':
            coast=float(r['nearest_approx_coast_km'])
            unresolved(k,f'The nearest generalized coast is about {coast:.1f} km away. The 6 km water screen found no land at the registered location.',WATER,site(k))
        else:
            # The nearest hydrographic GeoNames point is a contextual clue,
            # never a measured riverbank or proof of encircling water.
            coast=float(r['nearest_approx_coast_km'])
            where='on a larger island' if r['flags']=='Dry on larger island' else 'inland'
            unresolved(k,f'The pin lies {where}, about {coast:.1f} km from the mapped coast. No surrounding water was detected in a 6 km square.',WATER,site(k))

def main():
    load()
    curated()
    polar()
    national()
    remaining()
    assert set(rows)==set(result)
    for k,v in result.items():
        if 'lat' in v:
            assert v['confidence']!='unresolved' and distance(position(k),(v['lat'],v['lon']))<115
        if 'target' in v:
            assert v['target'] not in result
        assert len(v['reason'])<220
    for keys in (rich,rows):
        print(len(keys),Counter((result[k]['confidence'],result[k]['category']) for k in keys))
    print('Positions',sum('lat' in v for v in result.values()),'redirects',sum('target' in v for v in result.values()))
    out={k:result[k] for k in rows}
    (QA/'confidence_coasts.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':
    main()
