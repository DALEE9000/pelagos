"""Adjudicate the remaining Feature class quarantine using the frozen source snapshots.
Reads the local catalog and geometry, writes only raw/qa/confidence_class*.
"""
from collections import Counter
import csv,gzip,json,math,re,sys,sqlite3
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'raw/qa'
sys.path[:0]=[str(ROOT/'raw/qa/lib'),str(ROOT/'raw/geo/lib')]
import shapely as sh
import numpy as np
from scipy.spatial import cKDTree
def csv_rows(filename):
    with open(ROOT/filename,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

@lru_cache(None)
def db(database):
    conn=sqlite3.connect((ROOT/f'data/{database}.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
    conn.row_factory=sqlite3.Row
    return conn

def record(database,table,column,value):
    return dict(db(database).execute(f'SELECT * FROM {table} WHERE {column}=?',(value,)).fetchone() or {})

def xyz(x,y):
    u,v=np.radians(x),np.radians(y)
    return np.column_stack([np.cos(u)*np.cos(v),np.sin(u)*np.cos(v),np.sin(v)])

def profile():
    reviewed={r['key']:r for r in csv_rows('raw/qa/review-v1.csv')}
    targets={r['key']:r for r in csv_rows('audit/review.csv') if r['flags'].split(' | ')[0]=='Feature class' and reviewed[r['key']]['action']=='quarantine'}
    classes=json.loads((R/'reclassified.json').read_bytes())
    settings=json.loads((R/'settings.json').read_bytes())
    pins=json.load(gzip.open(R/'pins.json.gz'))
    active=[p for p in pins if reviewed.get(p[0],{}).get('action') not in ('quarantine','redirect')]
    coords=xyz(*np.array([[r[3],r[2]] for r in active]).T)
    tree=cKDTree(coords)
    w=np.load(R/'complete.npy')
    marine=dict(np.load(R/'marine.npz'))
    shore=dict(np.load(R/'shore.npz'))
    data={}
    for k,r in targets.items():
        i=int(r['map_serial'])-1
        assert pins[i][0]==k
        n=record('names2','names','id',int(k[1:]))
        x,y=n['lon'],n['lat']
        rank=record('factbook','entries','key',k)
        a=(record('book_text','articles','gid',n['id']) or record('local_text','local_articles','key',k)
           or record('deep_text','deep_articles','key',k) or record('local_text','local_stubs','key',k))
        reg=record('local_registers','registers','place',k) or record('local_indonesia','islands','place',k) or record('deep_usgs','charts','key',k)
        near=[]
        ds,js=tree.query(xyz(x,y)[0],k=12)
        for d,j in zip(ds,js):
            p=active[j]
            near.append([p[0],p[1],round(d*6371.,3),p[6],p[5]])
        hit=[]
        for sid, in db('geo').execute('SELECT id FROM idx WHERE west<=? AND east>=? AND south<=? AND north>=?',(x,x,y,y)):
            g=sh.from_geojson(gzip.decompress(record('geo','shapes','id',sid)['geometry']))
            if sh.contains_xy(g,x,y):
                m=record('geo','island_meta','id',sid)
                linked=record('links2','links','shape',sid)
                hit.append([sid,m['name'],m['area'],m['alias'],'n'+str(linked['gid']) if linked else 'g'+str(sid)])
        data[k]=dict(n=n,gn=classes[k[1:]],r=r,setting=settings[k],rich=rank['rich'],rank=rank['rank'],article=a,reg=reg,
                     coast=round(float(marine['km'][i]),4),marine=float(marine['area'][i]),lake=float(shore['area2'][i]),
                     land=float(shore['area1'][i]),window=w[i].tolist(),near=near,hit=hit)
    data=dict(sorted(data.items(),key=lambda e:e[1]['rank']))
    (R/'confidence_class_profiles.json').write_text(json.dumps(data,ensure_ascii=False,default=str),encoding='utf-8')
    return data


USGS="https://doi.org/10.5066/P91ZCSGM"
INDONESIA="https://github.com/cahyadsn/wilayah/blob/master/db/wilayah_pulau.sql"
TYPES={
    "PEN":"a peninsula","CAPE":"a cape","PT":"a coastal point","HDLD":"a headland",
    "HLL":"a hill","HLLS":"hills","FRST":"a forest","PPL":"a settlement",
    "ADM3":"an administrative division","LCTY":"a locality","RK":"a rock","RKS":"rocks",
    "RF":"a reef","BAR":"a bar","SHOL":"a shoal","MT":"a mountain","BCH":"a beach",
    "HMCK":"a hammock","SPIT":"a spit","AREA":"an area","LK":"a lake","SD":"a sound",
    "BAY":"a bay","STM":"a stream","STMI":"an intermittent stream","FJD":"a fjord",
    "STNB":"a station","PLN":"a plain","MNDU":"a submarine mound","FLD":"a field",
    "SAND":"a sand area","BOG":"a bog","CLF":"a cliff","UPLD":"an upland",
    "SWMP":"a swamp","SMU":"a seamount","RES":"a reserve","RSV":"a reservoir",
    "LDGU":"a tidal ledge","SHLU":"a submarine shoal","PK":"a peak",
}


def result(code,reason,a,b=None,target=None):
    d=dict(confidence={"v":"verified","p":"probable","u":"unresolved"}[code[0]],
           category={"o":"ocean","a":"ocean","f":"freshwater","h":"historical",
                     "i":"ice","x":"other","q":"quarantine"}[code[1]],
           source=a,reason=reason)
    if b and b!=a:
        d["source2"]=b
    if target:
        assert code.startswith("v")
        d["target"]=target
    if code[1]=="a":
        d["kind"]="archipelago"
    elif code[1] in "of":
        d["kind"]="island"
    return d


def interpret(key,row,notes):
    n=row["n"]
    gn,label,y,x,cls,cc=row["gn"]
    geo=f"https://www.geonames.org/{gn}/"
    wd=f"https://www.wikidata.org/wiki/{n['wikidata']}"
    a=row["article"]
    reg=row["reg"]
    text=a.get("url") or n["wiki"]
    national=None
    if reg:
        if reg.get("code"):
            return result("vo",f"Indonesia’s island register lists {reg['title']} under {reg['code']}. Its position is within {math.ceil(reg['km']*1000)} m of this point.",INDONESIA,text or geo)
        r=json.loads(reg["record"])
        if r["kind"]=="US":
            national="https://edits.nationalmap.gov/apps/gaz-domestic/public/summary/"+r["identifier"]
        else:
            national=r["link"]
    if key in notes:
        code,desc=notes[key]
        target=None
        if re.match(r"^[ng]-?\d+ ",desc):
            target,desc=desc.split(" ",1)
        url=OFFICIAL.get(key) or national or text or (USGS if row["hit"] else geo)
        if target and target.startswith("n") and not target.startswith("n-"):
            secondary=f"https://www.geonames.org/{target[1:]}/"
        elif target or row["hit"] and ("outline" in desc or "survey" in desc):
            secondary=USGS
        else:
            secondary=text if (text and url!=text) else geo
        if secondary==url:secondary=wd
        return result(code,desc,url,secondary,target)
    if national:
        dist=reg["km"]*1000
        where="at this position" if dist<1 else f"within {math.ceil(dist)} m of this point"
        if cls=="SHLU":
            return result("uq","USGS lists an island here, but GeoNames records a submarine shoal. No independent shoreline confirms exposed land.",national,geo)
        if row["setting"]=="freshwater": kind="vf"
        else: kind="vo" if dist<25 else "po"
        agency="Canada’s geographic names register" if r["kind"]=="CA" else "The US geographic names register"
        return result(kind,f"{agency} classifies {r['title']} as an island {where}. GeoNames instead identifies {TYPES.get(cls,cls)}.",national,geo)
    # A geo-ID reused on another continent is not evidence about a feature.
    # Nor are translated bot stubs independently sourced geography.
    near=math.hypot((y-n["lat"])*111,(x-n["lon"])*111*math.cos(math.radians(y)))
    if near>3:
        return result("uq",f"The linked GeoNames point for {label} lies {near:,.1f} km away. It cannot confirm this island’s location.",geo,wd)
    if not cls:
        return result("uq",f"The linked gazetteer entry for {label} lacks a confirmed island classification. No separate shoreline was established.",geo,wd)
    feature=TYPES.get(cls,f"feature class {cls}")
    if cls in {"BAR","RF","SHOL","RK","RKS","SMU","MNDU"} and near<=0.25:
        if re.search(r"\b(bank|shoal|reef|reefs|ledge|rocks?|flats|seamount|grundet|cayes)\b",n["name"],re.I):
            return result("px",f"The name and GeoNames classification identify {feature}. They do not demonstrate a separate island above water.",geo,wd)
    if row["hit"]:
        sid,place,area,alias,t=row["hit"][0]
        if area>=1 and t!=key and cls in {"PEN","CAPE","PT","HDLD","HLL","HLLS","FRST","FLD","FJD","BAY"} and near<0.3:
            reason=f"GeoNames identifies {feature} here. The point lies within a larger surveyed landmass of {area:,.1f} km²."
            # A survey polygon can obscure tidal gaps. If there is direct
            # counter-evidence for an island, keep the uncertainty explicit.
            if a and a.get("lang") not in {"ceb"} or n["feature_name"] or re.search(r"\bisland\b|\bislet\b",n["name"],re.I):
                return result("uq",reason+" A separate shoreline remains uncertain.",geo,USGS)
            return result("px",reason,geo,USGS)
        if t==key and area<2 and cls in {"RK","RKS","RF","PT","HDLD"}:
            return result("po",f"An isolated survey outline of {area*100:.2f} hectares contains the point. GeoNames classifies the feature as {feature}.",USGS,geo)
        return result("uq",f"GeoNames records {feature} at {label}. The survey outline alone cannot confirm an independent island with that name.",geo,USGS)
    if cls in {"PEN","CAPE","PT","HDLD","FRST","HLL","HLLS"} and near<.15 and row["marine"]>3e6 and row["coast"]>3 and row["window"][2]<0:
        return result("px",f"GeoNames identifies {feature} at {label}. The inland position has no detected surface water in the surrounding map sample.",geo,"https://global-surface-water.appspot.com/download")
    return result("uq",f"GeoNames classifies {label} as {feature}. An independent island position and shoreline could not be confirmed.",geo,wd)

# Manually reviewed geography notes. The first letter encodes confidence
# (verified/probable/unresolved), the second class (ocean, archipelago,
# freshwater, historical, ice, other, quarantine). A third field containing
# a marker ID means the same geographic entity has an active entry.
NOTES="""
n-398 vx Bahrain is a country spanning an archipelago. The island and the Bahrain Islands group have separate geographic records.
n-271674 va n4030911 UNESCO identifies the Phoenix Islands as a coral archipelago. The group has a separate GeoNames entry.
n-1457296 uq The Tombos archaeological complex extends across an island and the Nile bank. The settlement point does not isolate the island.
n-3393647 vo g284678 The Sangomar island account matches the Pointe de Sangomar survey polygon containing the pin.
n-745924 va n2110338 The Pacific regional environmental report identifies Nukufetau as an atoll. The atoll already has a separate entry.
n-196042 va n934817 Mauritius describes Agaléga as a pair of islands. The separate group entry covers both.
n-377802 vo n172879 The town and island share their name. The point lies within the surveyed outline of Jazīrat Arwād.
n-526277 pf The Japanese account identifies Suriqui as an island in the Bolivian part of Lake Titicaca. GeoNames identifies the settlement.
n-2307571 vf The Spanish account and international boundary records both identify Lété as an island in the Niger River.
n-1438240 uq The Maya site covers several islands. Its pin is about seven kilometres from the separate Topoxté islet record.
n-1572113 vo n3600482 The district pin lies inside the survey outline of Isla de Utila, the Bay Island described in the account.
n-180209 va The Isles of Scilly council recognises the whole group. This point lies on St Mary’s and represents the archipelago.
n-15907257 vo The German account calls Koronisia an inhabited island. The point falls inside its own small surveyed outline.
n-7417406 vo g286367 The Newfoundland account gives Flat Island as an alternative name for Sandy Point. The pin is within that outline.
n-2067687 po The Irish place name and the account of Lettermullen identify both a locality and an island. The wider Irish coastline does not separate it here.
n-32192913 vo n1565114 The district shares its name with Đảo Phú Quý. Its point falls inside the named island outline.
n-25231 va The Norwegian Polar Institute identifies Svalbard as an archipelago. The representative point is on Spitsbergen.
n-3593555 vx Chuuk Lagoon is the water enclosed by the reef. The Chuuk Islands have a separate group entry.
n-174618 va n2110344 The Tuvalu environment report identifies Nanumea as an atoll. Its island and atoll entries are distinct.
n-743970 vo Malta’s Qrendi council identifies Filfla as an offshore islet. Nearby Filfoletta is a different feature.
n-18481961 vf n2708179 The Swedish account gives Hammarö and Hammarön as names of the same island in Lake Vänern.
n-3038 va Heligoland denotes a small North Sea archipelago. This group point lies on the principal island, Helgoland.
n-2275951 vf The Danube island account matches the large enclosed survey polygon at the pin. The wetland label covers a different aspect of the site.
n-2916553 vx The French account identifies a coastal fortification. A fort on a tidal rock is not itself an island.
n-3775903 pf The Italian account describes an island bounded by the Piave. The linked register records a locality.
n-2987177 po The Clare account describes Aughinish as both an island and a townland. The broader survey outline joins it to Ireland.
n-4937822 vo North Carolina coastal records identify Bogue Banks as the barrier island supporting Indian Beach.
n-942395 pf The town shares its name with an island in the Niagara River. The town point is only a representative position.
n-740149 pf The Finnish account distinguishes Södermalm’s island from the Stockholm district with the same name.
n-3776775 vo Ireland’s wildlife service identifies Inchydoney Island between two estuarine areas. The coarser coastline includes its land links.
n-846967 va n7667757 The archaeological complex consists of artificial stone islets. GeoNames has a separate entry for those islets.
n-626095 va n2110268 The local-government profile and the Japanese account identify Aranuka as an atoll. The atoll record is distinct from its island.
n-666729 pf The Stockholm account identifies Kungsholmen as an island in Lake Mälaren as well as an urban district.
n-5184880 vx The Brisbane account identifies a former suburb now occupied in part by the airport. An independent island outline is unconfirmed.
n-7857335 uq The account describes Tuần Châu Island, but the containing polygon carries another name. The commune point cannot resolve that conflict.
n-5643612 pa The French account describes Halten as a group of islands and a former fishing village. Its pin falls on a small surveyed island.
n-529977 pf The Chinese account describes an artificial island in the Pearl River. The settlement name also covers the island.
n-909742 va n2110187 The Gilbert Islands account identifies Maiana as an atoll. GeoNames lists Maiana Atoll as an alias for this destination.
n-909758 va n2110181 Kiribati’s island profiles and the separate GeoNames atoll entry identify the same Marakei group.
n-11895773 pf The Finnish account describes Säynätsalo as an island in Lake Päijänne. The settlement point is representative.
n-1228829 vo Portsmouth council locates the city on Portsea Island. The marine coastline distinguishes a separate landmass at the pin.
n-640267 vh n12041454 Nagasaki prefectural records document reclamation around Dejima. Its historical island entry lies about 20 metres away.
n-694057 va n2080931 The account identifies Arno as a coral atoll. The atoll register distinguishes it from the individual island of Arno.
n-700051 va n2080153 The Swedish account and the separate GeoNames atoll record both identify Mili in the Ratak chain.
n-32238455 uq The point lies within a small survey outline, but the linked register identifies a reserve. The island name needs independent confirmation.
n-3536037 po The Dutch account describes Toyosu as a Tokyo district and an island. Reclaimed shorelines complicate its boundary.
n-640228 va Western Australia identifies the Houtman Abrolhos as an island group. The representative point lies on Rat Island.
n-2072445 vo n3740566 The village and island share a name. The point falls inside the surveyed outline for Isla Bastimentos.
n-2055418 pf The Finnish account identifies Pasieka as an island in the Oder at Opole. The linked entry records the locality.
n-1353668 va The Bahamas census report identifies Great and Little Inagua. The group point lies on Great Inagua.
n-7107283 pf The Oxford account identifies Osney as a river island. The urban district and the island need not share boundaries.
n-1108704 vo n2017450 The point lies in the surveyed outline of Ostrov Reyneke, the same island named in the Eugénie Archipelago account.
n-23887162 po The Estonian account describes a small island also called Tohvri neem. A small surveyed polygon contains the point.
n-2339256 po The German account identifies Kudahuvadhoo as a Maldivian island. The linked administrative centre alone does not define its shoreline.
n-88428 vx Fort Jefferson occupies Garden Key. The fort and the island are separate geographic features.
n-656709 va n4031090 Tokelau’s geography page identifies Nukunonu as an atoll. The existing atoll record also gives its historical name.
n-22405580 pf The French account describes a chain of joined islands in the St Lawrence. The beach classification does not cover the entire landform.
n-754795 vo n3187701 The French account describes Vir in Dalmatia. The settlement point lies within the surveyed outline for Otok Vir.
n-2689646 vx The Chinese account identifies Cô Tô District. A separate Đảo Cô Tô record covers the island containing this pin.
n-405165 va n2081089 The Marshall Islands account and the separate atoll record identify Ailinglaplap. The individual island has a different identifier.
n-1636779 va The US geographic names register identifies Rose Atoll and its constituent islands. The point represents the atoll.
n-31999054 ph The German account describes the former Aral Sea island Tokmak-Ata at Muynak. The register now calls the feature a peninsula.
n-664609 vx The Caribbean covers a sea and its surrounding region. This point does not identify a particular island group.
n-7561974 pf The German account identifies both a hamlet and a Thames island named Sonning Eye.
n-26759723 po The Indonesian account describes Pulau Talimago as a small island. The register classifies the feature as rock.
n-35942 vx Polynesia spans many distinct archipelagos and is recorded as a region.
n-3134340 po The island account describes Tarout and the causeways to Qatif. The mainland connection affects the mapped outline.
n-539355 pa The reef account describes an atoll with several islets. The representative point lies on Isla Pérez.
n-10871651 pa The Chinese account identifies a reef group including a separately mapped island. The point represents the group.
n-650847 va n4031111 Tokelau identifies Fakaofo as an atoll. Its existing atoll entry also gives the former Bowditch name.
n-1637713 uq The feature is a volcanic pinnacle, but the linked account and the pin differ by over five kilometres.
n-1059275 va n2110156 The Nonouti district covers an atoll in the Gilbert Islands. The existing atoll entry represents the geographic feature.
n-20754 vo n2917197 The administrative point lies within the surveyed outline for Hallig Gröde-Appelland.
n-3526214 px The Japanese account describes Mount Hakodate as a mountain on a tied island. The point is on the connected Hokkaido landmass.
n-1761551 vf UNESCO identifies Taquile as an island in the Peruvian part of Lake Titicaca.
n-56768094 vf n2722017 The Lake Mälaren account and the nearby Björkö island entry both identify the Ekerö island.
n-2375065 vo n2157188 The reserve pin lies within the Montague Island outline. The register lists Barunguba as a variant name.
n-12308910 px The Danish account identifies a fort built on artificial land. Its name refers to the fortification.
n-3555977 uq The account identifies South Walls beside Hoy, but the survey polygon is labelled Switha. The two places must be distinguished.
n-2657474 ph The Wrocław account describes a former Oder island now part of the city.
n-2390425 uq The available account describes the Maldivian administrative centre. Its pin has no independent island outline.
n-5121900 ph The account identifies Mazagaon as one of the original islands of Mumbai. The survey now includes it in the larger urban landmass.
n-1381608 vo The Arthur Kill account describes an uninhabited island. The pin falls within a discrete survey polygon of the same scale.
n-220601 va n936201 The French territorial administration and GeoNames both identify Bassas da India. Its atoll is separately registered.
n-7538193 pa The French account describes Skålvær as an island group. The point falls on one surveyed member.
n-955207 px The Meloria account describes a rocky skerry in a shoal. The linked register marks a tower there.
n-966534 pf The Swedish account identifies Elleholm as both an islet in the Mörrumsån and a village.
n-6491822 vx The Antarctic gazetteer records Larsen Bank as a submerged shoal in Newcomb Bay.
n-997407 vo n2374581 The settlement pin falls within the surveyed outline of Ilha de Bubaque, one of the Bijagós Islands.
n-1240906 px The reef classification and marine account identify offshore shoals. A single exposed island is unconfirmed.
n-1740273 vx The local account explicitly identifies Princes’ Island as a peninsula in the Großer Plöner See.
n-1006453 pf The Spanish account identifies Vranjina as an island in Lake Skadar. The nearby mountain designation alone does not describe its shore.
n-5584127 uq The Westport account describes Gooseberry Island, but the survey label at the point is Great Flat. The names need reconciliation.
n-7878620 po The Guna Yala account identifies Ukupseni as an inhabited island. A small surveyed polygon contains its settlement pin.
n-2646239 uq The account describes a former Swedish island, but the position falls offshore. A present peninsula cannot be verified at this pin.
n-105883130 pf The account describes the Atlas Tract as an island in California’s inland delta. The administrative record does not define the shoreline.
n-5530205 ph The Icelandic location account identifies Geirfuglasker as a former islet off Reykjanes. The linked register describes rock.
n-774215 po Dorset identifies Portland as an island. The wider coastline joins this tied island to Great Britain.
n-6314334 pf The account identifies Junshan as an island in Dongting Lake. Its mountain entry describes relief.
n-669547 ph The account records Wieringen’s former island status. The mapped coast now includes it in the mainland.
n-249870 vx The county includes several islands. Kinmen Island and the Kinmen Islands group already have separate records.
n-11431451 po The Tokyo account describes an island built by reclamation. The linked populated place does not establish its current shoreline.
n-697802 va n2079889 The Marshall Islands account and the separate GeoNames atoll entry both identify Ujae.
n-3506558 uq The article describes a town and the polygon identifies Sweetings Cay. The record does not reliably distinguish the two.
n-1385577 va The Bahamas tourism authority describes the Exumas as a chain of islands. The group is distinct from Great and Little Exuma.
n-1132109 vx The Oga account describes a peninsula on Honshu. The survey places the pin within Honshu.
n-541130 vx The French coastal name refers to a fort. The fortification alone does not identify its supporting rock as a distinct island.
n-20677 px The Hallig account and peninsula classification describe a connected coastal feature.
n-3270954 vf n1970253 Ersha and the nearby Ersha Dao record both give Napier Island as the former name. Their positions agree within 20 metres.
n-7171054 vf g288478 The village account identifies an island in Vembanad Lake. The point is inside the surveyed Perumpalam outline.
n-24637792 vx The German account and GeoNames both identify Suther Ness as a peninsula in Shetland.
n-891401 pf The Spanish account identifies Bolko as a river island at Opole. The GeoNames link is to a locality.
n-7243391 pa The account describes a chain of islands. The representative point lies on a surveyed member of that chain.
n-1455063 pf The account identifies an island in Lake Ioannina sharing its name with the settlement.
n-844192 po The Montenegrin government account describes the village as occupying a rocky islet off the coast.
n-5001298 vx The record names the conservation park. A separate Busby Islet entry covers the survey outline containing its pin.
n-149581 uq The island account names Karsibór but the containing polygon is linked to Mielinek. The conflicting names need independent confirmation.
n-5522265 ph The Sydney account describes a former island now joined to the harbour shore. The current entry is an urban locality.
n-1138750 vx The account describes two submerged atolls. The reef designation provides no evidence for an exposed island.
n-4284313 po The Spanish account identifies Shams Pir as an island near Karachi. The point falls inside a small survey outline.
n-8417 pf The account describes Île Barbe as a river island in the Saône at Lyon. The populated place uses the same name.
n-1880637 px The account and register identify an offshore rock in the Kermadec chain. The evidence does not establish a broader island.
n-1435916 ph The account identifies a submerged volcano formerly known as Falcon Island. Its historical appearances do not establish current land.
n-201698 va n936338 The French territorial administration identifies the Crozet archipelago. GeoNames gives Crozet Islands as an alias for Îles Crozet.
n-1050154 vo n3572679 The Bahamas tourism authority identifies Cat Island. The district point lies inside its surveyed island outline.
n-21555409 vx The Greek account identifies a coastal settlement on Zakynthos. The survey confirms the location on the main island.
n-4581234 po The account describes Buøy as an island in Stavanger. The local coastline joins it to a larger surveyed feature.
n-179722 vx The account identifies Föglö municipality. Its representative point is on Degerö and cannot identify the whole municipality as one island.
n-5354196 ph The account identifies Eldøyane as a former island. The survey now places the point on Stord.
n-35672 pa The territory covers a group of islands. Its representative point is on Pitcairn Island, which has its own record.
n-1715041 ph The account describes Jólnir as a former volcanic island near Surtsey. The linked register now classifies a bank.
n-14206632 uq The account identifies Chub Cay, but its point falls inside the Little Whale Cay polygon. The names cannot be safely merged.
n-2304639 pf Srirangam is described as a river island near Tiruchirappalli. The linked GeoNames point refers to the railway station.
n-2581120 vx The record identifies Visovac Monastery. The religious complex and the island on which it stands are separate features.
n-2706209 pf The account identifies Färingsö as an island in Lake Mälaren. The administrative unit uses the same geographic name.
n-5478894 vf n12076939 The account identifies Dove Island as the former English name of Guanzhou. The two points lie within 20 metres.
n-1057861 px The register and the account identify a reef. The marker does not isolate the small cay from the entire reef.
n-4734014 pf The account describes an islet in the Tagus. The associated populated-place entry does not define its shoreline.
n-3355818 vx The account identifies Finnhamn as a harbour on Stora Jolpan, which has its own island record.
n-5273801 vx The Antarctic gazetteer identifies Dickson Pillar as a pillar rock south of Possession Island.
n-4921516 po The reserve account identifies a small island in Bass Strait. Its pin lies on an isolated surveyed polygon.
n-1271796 pa The account identifies the Mortlock or Nomoi group as several atolls. The position represents the group.
n-304108 vf n6693887 The nearby Isola Superiore entry identifies the same Lake Maggiore island as Isola dei Pescatori. The pins are about 22 metres apart.
n-1823657 po The account describes a man-made island in Newport Harbor. The district name is also used for the island.
n-1496690 po The account identifies the rocky islet off Biscay. The associated register point identifies the hermitage.
n-24640134 vx The German account and the register both describe Kirk Ness as a Shetland peninsula.
n-4874019 po The Virginia account describes Bay Island as an island in the Great Neck area. The matching register point identifies a neighbourhood.
n-23736670 po The Danish account describes an island in Gamborg Fjord. The larger shoreline model joins it to Funen.
n-897394 pf The account identifies a Danube island in western Hungary. The regional name alone does not define the shoreline.
n-7432749 px The local account describes a shallow sedimentary basin at the Scheldt mouth. The register calls it a shoal.
n-2547995 pf The account describes a delta island bounded by river branches in North Brabant. The regional entry uses a broader designation.
n-6649018 uq The barrier island account points to an outline associated with Pullen Island. The discrepancy needs local confirmation.
n-55584375 ph The account identifies a former island in San Francisco Bay. The register classifies the connected feature as a cape.
n-5567435 ph The Sydney account describes a former harbour island that became a port facility. The current classification is a peninsula.
n-4110549 po The Russian account describes a rocky island in Narva Bay. The linked GeoNames entry identifies the lighthouse.
n-4339831 vx The account and undersea bank designation both identify a submerged feature southwest of the Azores.
n-2219997 uq The account uses the island name for a Luleå district. Present separation from the mainland remains uncertain.
n-367027 vo n2110346 The Tuvalu account identifies a reef island and district. The separate Nanumanga Island record supplies the geographic position.
n-974158 pa The account describes the Cayemites as a pair of islands. The representative point lies on Grande Cayemite.
n-5050170 ph The Albany account records Castle Island as a former island. The current registry classification is plain.
n-12080873 po The Russian account describes a small island in the Laptev Sea. The point falls inside a detached survey polygon.
n-700138 va n2079921 The existing GeoNames atoll entry corresponds to the Bokak account and distinguishes the atoll from its individual islands.
n-1999082 va n4030994 The Japanese account identifies the western Society Islands. The GeoNames group entry explicitly lists Leeward Islands as a variant.
n-1770891 vo g290235 The account identifies Føynland as an island in Norway. The point lies within the Feynland survey outline.
n-1253034 uq The locality account describes Dowar Islet. The survey evidence and nearby Waua Islet label need reconciliation.
n-612237 po The account identifies a small island south of Ayamonte. The linked locality alone does not establish its boundaries.
n-3025720 uq The account identifies an administrative centre. The containing polygon carries a different island name.
n-2031843 vo Statistics Sweden counts Södertörn among Sweden’s largest islands. The geographic register uses a peninsula designation.
n-609433 po The Kenyan account describes a coastal island. A nearby Kiwaiyu entry may represent the same feature under another spelling.
n-5139900 vx The account identifies a lagoon within an incomplete reef system. The lagoon itself is water.
n-6445517 uq A spit and an islet appear under related names. The source does not securely distinguish their present shorelines.
n-6981549 vx The Antarctic gazetteer identifies an offshore rock near Robert Island.
n-6979634 vo The Antarctic gazetteer explicitly describes Telish Rock as an ice-free islet off Livingston Island.
n-1261285 po The German account describes a small Danish island south of Lolland. The register instead identifies a spit.
n-6755068 vx The Solomon Islands account identifies Marau Sound as a marine channel.
n-2461849 uq The account identifies Eydhafushi as a Maldivian island, but its location differs by over four kilometres from the administrative pin.
n-21693216 pa The Greek account describes a pair of rocky islets. The representative point lies on one of them.
n-21977443 ph The Swedish account identifies Ånholm as a former island now joined to Björkö.
n-7295143 vo The Antarctic gazetteer identifies Rasmussen Island in Waddington Bay at the registered coordinates.
n-56281496 vh USGS records that tides formerly separated Bound Brook Island from Cape Cod. The present survey includes it in Cape Cod.
n-3199505 pf The Serbian geographic account identifies Kožara as a river island. The locality entry uses the same name.
n-21975248 uq The Åland account names Hummersölandet but the survey links the point to Flisö. The extent of the island is uncertain.
n-56282529 uq USGS records Merrick Island at Duck Harbor, while the survey places it on Cape Cod. A separate present shoreline is unconfirmed.
n-21486362 vo The Antarctic gazetteer identifies Hope Island at this point near D’Urville Island. The station designation covers a separate feature.
n-2702334 vx The account identifies Mangrove Cay as a district on Andros. Its administrative point does not represent an independent island.
n-21475997 vx The Chilean Antarctic entry identifies Punta Haydée as a headland. The register also describes a cape.
n-27987167 pf The Oregon account identifies Cedar Island in the Willamette River. The register places a cape under the same name.
n-6868809 vx The record identifies a state park. The separate Minnie Island point lies about 12 metres away.
n-4877162 vx The record identifies a conservation park. A separate island record carries the Beatrice Islet alias.
n-16845761 uq The account names an island but the survey includes the pin in Nordaustlandet. Ice and coastline boundaries need independent confirmation.
n-22505297 po The account describes Francis Peninsula as Beaver Island at high tide. The marine coastline distinguishes a small landmass.
n-5589771 ph The account identifies Governors Island as a former Boston Harbor island. The current register identifies a cape.
n-21488066 va The Antarctic gazetteer describes an island group with two principal islands. The settlement record cannot describe the entire group.
n-5211494 vi The Antarctic gazetteer identifies Dallmann Nunatak as one of the Seal Nunataks. The record describes exposed rock in ice.
n-19915309 po The account describes Kura as an island in Azerbaijan. The marine coastline separates a substantial landmass at the pin.
n-27577757 vo n2080262 The German account and the GeoNames Legan entry share the Ambo-to name variant and positions within 90 metres.
n-4712429 uq The Queensland account describes Albino Rock, but the surveyed polygon is labelled Hayman Rock. An alias needs confirmation.
n-2367357 pf The St Petersburg account identifies an artificial island bounded by waterways. The district name also applies to the island.
n-7410203 uq The account describes a barrier island, but the pin lies on the Cape Cod survey polygon near Dead Neck. Its present extent is unclear.
n-2989562 pa The account identifies Les Houmets off Guernsey. The representative point is on one of several coastal features.
n-6851518 px The Chinese account describes submerged reefs. The bank designation provides no evidence of an exposed island.
n-1264309 ph The Dutch place account describes a former island and municipality. The present survey includes it in a larger landmass.
n-6976808 vx The Antarctic gazetteer describes three prominent rocks off Limitrophe Island.
n-6981057 vx The Antarctic gazetteer identifies Williams Rocks as a group of rocks north of Holme Bay.
n-6813173 vx The Antarctic gazetteer identifies Mellona Rocks at the entrance to Nelson Strait.
n-7053064 uq The neighbourhood name covers part of a mapped landmass also called Normandy Isle. The feature boundaries are unclear.
n-5320178 vo The French Antarctic entry describes the feature as a rocky islet named by the Dumont d’Urville expedition.
n-5874955 va The Antarctic gazetteer identifies Hobby Rocks as three small islands off the Vestfold Hills.
n-3802853 uq The Russian account describes an island spit, but the survey places it on a larger island. The feature extent needs confirmation.
n-3802935 po The Russian account describes a detached spit in the Severnaya Zemlya archipelago. The register classifies its landform as a spit.
n-6990717 vx The Antarctic gazetteer identifies a solitary, partly ice-covered rock north of Williams Rocks.
n-108395917 uq The Finnish account refers to both an island and a village. The containing survey outline identifies Replot.
n-7292858 pf The New Zealand account identifies an island between channels of the braided Rangitata River.
n-7813687 po The Gambier account identifies Tokorua as an island. The reef entry may encompass more than the exposed land.
n-517212 po The Florida account identifies a coastal island. The survey confirms land but uses the wider Anclote Keys group name.
n-830161 vh Berlin’s forestry service records that construction of Heerstraße joined Pichelswerder to the mainland between 1903 and 1911.
n-5047018 vx The Antarctic gazetteer identifies a submerged shoal north of East Budd Island.
n-16927390 vx The account describes a reef passage and anchorage. The nearby Pigeon Island has a separate record.
n-49653308 ph The delta account describes a mostly submerged island. The register maps water at this location.
n-5677594 vx The Antarctic gazetteer identifies three submerged shoals at this location.
n-49658529 ph The delta account describes a submerged former island. The current register identifies a lake.
n-15217493 vx The Antarctic gazetteer identifies Favreau Pillar as a pillar rock east of Foyn Island.
n-7849688 ph The Hong Kong account identifies Tsing Chau as a former island in Kwai Chung.
n-5651057 va The Antarctic gazetteer identifies Hansen Rocks as a group of five small islands north of Holme Bay.
n-4697425 pf The Myanmar account describes a village on a river island. The settlement coordinates remain representative.
n-4882070 vx The Antarctic gazetteer identifies Belchin Rock as a rock off Livingston Island.
n-5617705 pf The Labrador account identifies Gull Island in the Churchill River. The area classification alone does not define its boundary.
n-5746370 vx The account describes a glacial plain on South Georgia. The survey confirms that the pin is on the larger island.
n-10751809 vo g289806 The Cát Hải administrative pin falls inside the surveyed polygon labelled Dao Cat Hai, the island of the same name.
n-7683392 po The linked article identifies Pelumpong as an island. The registered point names its coastal extremity.
n-2757538 vx Jal Mahal refers to a palace in a lake. The building name does not establish a separate island.
n-10742295 px The Chinese account identifies an atoll reef and the linked register records rock. Exposed island status is uncertain.
n-11606879 vx The Japanese account and GeoNames both identify a peninsula. The survey places it within Hokkaido.
n-11627660 po The Japanese article identifies Nishinomiya-hama as an artificial island and a neighbourhood with the same name.
n-28361 vx The name refers to a barrier reef system. It does not identify a single island or a defined island group.
n-202990 px The linked entry identifies reefs. Separate islands at the marker are unconfirmed.
n-21976965 px The Swedish account identifies an Åland skerry. The shoreline evidence does not establish a larger island.
n-21975091 px The Swedish account describes a skerry in Åland and GeoNames records rock.
n-21974957 px The Swedish account describes Lilla Korpskär as a skerry in Åland. GeoNames records rock.
n-21975093 px The Swedish account and the register both describe rocky skerries in Åland.
n-21974667 px The Swedish account identifies an Åland skerry, consistent with the register’s rock classification.
n-21974945 px The Swedish account identifies Sparven as a skerry, consistent with the register’s rock classification.
n-21975089 px The Swedish account identifies an Åland skerry and GeoNames classifies the feature as rock.
n-21974995 px The Swedish account identifies Söderön as the southern part of Vårdö. A detached island is unconfirmed.
n-33693041 vo n2080167 The administrative name matches the Mejit Island entry in the Marshall Islands. Their positions agree within 125 metres.
n-39169863 vx The name and register identify a peninsula. Its pin lies inside the larger Great Lyakhovsky Island outline.
n-33155331 va n1558635 The separate GeoNames atoll record identifies Ulithi in the same lagoon area. The ocean classification alone misses the atoll.
n-21976958 ph The Swedish account describes Truten as a former island now forming a headland in Åland.
n-4408217 px The register identifies a peninsula under the older Sara Island name. Separate present island status is unconfirmed.
n-6307517 vx NSW National Parks identifies this entry as a nature reserve. The reserve name does not define a single island.
n-7969617 px The survey places Warming Land within Greenland. The register identifies a geographic area.
n-33681779 vo n2080382 The administrative pin lies inside Jemo Island’s survey outline, within 90 metres of the registered island point.
n-3780284 px The registered name and article identify a peninsula. The linked point does not establish a detached island.
n-4752734 vx The Antarctic gazetteer describes Anchorage Patch as an isolated submerged shoal.
n-5289936 vx The Antarctic gazetteer identifies Domashnyaya Bank as a submerged shoal near Molodezhnaya Station.
"""
OFFICIAL={
    "n-6491822":"https://placenames.aq/place-names/127813",
    "n-5273801":"https://placenames.aq/place-names/124351",
    "n-2031843":"https://www.scb.se/contentassets/7edbcfbb3a87470387d8c95868ecaf04/mi0812_2020a01_br_mi50sm2301.pdf#page=16",
    "n-6981549":"https://placenames.aq/place-names/109268",
    "n-6979634":"https://placenames.aq/place-names/136858",
    "n-7295143":"https://placenames.aq/place-names/130565",
    "n-21486362":"https://placenames.aq/place-names/126684",
    "n-21475997":"https://placenames.aq/place-names/134953",
    "n-21488066":"https://placenames.aq/place-names/106600",
    "n-5211494":"https://placenames.aq/place-names/108410",
    "n-6976808":"https://placenames.aq/place-names/132163",
    "n-6981057":"https://placenames.aq/place-names/133735",
    "n-6813173":"https://placenames.aq/place-names/110106",
    "n-5320178":"https://placenames.aq/place-names/107271",
    "n-5874955":"https://placenames.aq/place-names/126570",
    "n-6990717":"https://placenames.aq/place-names/129316",
    "n-830161":"https://www.berlin.de/forsten/walderlebnis/ausflugstipps/suedwesten/spaziergang-durch-pichelswerder-und-die-tiefwerder-wiesen-882647.php",
    "n-5047018":"https://placenames.aq/place-names/123338",
    "n-5677594":"https://placenames.aq/place-names/126263",
    "n-15217493":"https://placenames.aq/place-names/125016",
    "n-5651057":"https://placenames.aq/place-names/126179",
    "n-4882070":"https://placenames.aq/place-names/136828",
    "n-4752734":"https://placenames.aq/place-names/121783",
    "n-5289936":"https://placenames.aq/place-names/124431",
    "n-271674":"https://whc.unesco.org/en/list/1325/",
    "n-745924":"https://pacific-data.sprep.org/dataset/sprep-country-report-tuvalu",
    "n-196042":"https://www.govmu.org/EN/Pages/aboutagalega.aspx",
    "n-2307571":"https://api.icj-cij.org/sites/default/files/annual-reports/2004-2005-en.pdf#page=12",
    "n-180209":"https://www.scilly.gov.uk/environment-transport/isles-scilly-protected-landscape",
    "n-25231":"https://publicdata.npolar.no/cryoclim/GLIMS_Svalbard.pdf#page=2",
    "n-174618":"https://pacific-data.sprep.org/dataset/sprep-country-report-tuvalu",
    "n-743970":"https://qrendilc.gov.mt/en/historical-places/",
    "n-4937822":"https://www.deq.nc.gov/documents/pdf/coastal-resources-commission-meeting-agendas-minutes/agendas/march2010-crc-packet/download#page=196",
    "n-3776775":"https://www.npws.ie/sites/default/files/publications/pdf/Clonakilty%20Bay%20SPA%20%28004081%29%20Conservation%20objectives%20supporting%20document%20-%20%5BVersion%201%5D.pdf#page=39",
    "n-846967":"https://whc.unesco.org/uploads/nominations/1503.pdf#page=19",
    "n-626095":"https://mcia.gov.ki/island-profiles",
    "n-909742":"https://mcia.gov.ki/island-profiles",
    "n-909758":"https://mcia.gov.ki/island-profiles",
    "n-1228829":"https://www.portsmouth.gov.uk/wp-content/uploads/2023/05/CD-1-18-Heritage-Assessment-St-James-Hospital.pdf#page=14",
    "n-640267":"https://www.pref.nagasaki.jp/uploads/2013/07/1374130472.pdf#page=13",
    "n-640228":"https://www.dpird.wa.gov.au/individuals/recreational-fishing/marine-protected-areas/houtman-abrolhos-islands/",
    "n-1353668":"https://stats.gov.bs/wp-content/uploads/2020/08/INAGUA-2010-CENSUS-REPORT.pdf#page=10",
    "n-656709":"https://www.tokelau.org.nz/About%2BUs/Geography.html",
    "n-650847":"https://www.tokelau.org.nz/About%2BUs/Geography.html",
    "n-1059275":"https://mcia.gov.ki/island-profiles",
    "n-1761551":"https://ich.unesco.org/en/RL/taquile-and-its-textile-art-00166",
    "n-220601":"https://taaf.fr/collectivites/presentation-des-territoires/les-iles-eparses/",
    "n-774215":"https://www.visit-dorset.com/explore/areas-to-visit/portland/",
    "n-1385577":"https://www.bahamas.com/islands/the-exumas",
    "n-844192":"https://www.gov.me/en/article/106400--ft-com",
    "n-201698":"https://taaf.fr/collectivites/presentation-des-territoires/les-iles-australes/",
    "n-1050154":"https://www.bahamas.com/islands/cat-island",
    "n-2304639":"https://tiruchirappalli.nic.in/tourist-place/srirangam-temple/",
    "n-367027":"https://pacific-data.sprep.org/dataset/sprep-country-report-tuvalu",
    "n-6307517":"https://www.nationalparks.nsw.gov.au/visit-a-park/parks/nguthungulli-julian-rocks-nature-reserve",
}

def main():
    frozen={r["key"]:r for r in csv_rows("raw/qa/review-v1.csv")}
    targets={r["key"] for r in csv_rows("audit/review.csv") if r["flags"].split(" | ")[0]=="Feature class" and frozen[r["key"]]["action"]=="quarantine"}
    datafile=R/"confidence_class_profiles.json"
    if not datafile.exists() or "--rebuild" in sys.argv:
        data=profile()
    else:
        data=json.loads(datafile.read_bytes())
    notes={k:(code,desc) for k,code,desc in (line.split(" ",2) for line in NOTES.strip().splitlines())}
    assert targets==set(data) and len(data)==580
    assert set(notes)<=targets
    assert all(k in notes or row["reg"] for k,row in data.items() if row["rich"])
    assert all(k in notes for k in OFFICIAL)
    out={k:interpret(k,row,notes) for k,row in data.items()}
    for k,d in out.items():
        assert (d["category"]=="quarantine")==(d["confidence"]=="unresolved"),k
        assert all(url.startswith("https://") for name,url in d.items() if name in {"source","source2"}),(k,d)
        if "target" in d:
            t=d["target"]
            assert t!=k and frozen.get(t,{}).get("action") not in {"quarantine","redirect"},(k,t)
            if t.startswith("g"):
                assert any(h[4]==t for h in data[k]["hit"]),k
            else:
                assert record("names2","names","id",int(t[1:])),t
    for rich in (True,False):
        subset=[d for k,d in out.items() if not rich or data[k]["rich"]]
        print("rich" if rich else "all",len(subset),Counter(d["confidence"] for d in subset),Counter(d["category"] for d in subset),sum("target" in d for d in subset))
    (R/"confidence_class.json").write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

if __name__=="__main__":main()
