"""Review-only candidate checks based on the frozen registry and shoreline extracts."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,gzip,io,sqlite3,json,math,unicodedata,re,sys,zipfile
sys.path[:0]=["raw/geo/lib","raw/local_life/lib"]
import shapely as sh
from local_indonesia import rows as indo
qa=Path("raw/qa")
out=qa/"confidence_identity.json"
evidence=qa/"confidence_identity_evidence.json"
def read(path):
 with open(path,encoding="utf-8-sig") as stream:return list(csv.DictReader(stream))
def db(name):
 c=sqlite3.connect('file:data/'+name+'.sqlite?mode=ro&immutable=1',uri=True)
 c.row_factory=sqlite3.Row
 return c
def clean(s):
 s=unicodedata.normalize('NFKD',s.lower().replace('ø','o').replace('æ','ae').replace('ß','ss'))
 s=''.join(x for x in s if not unicodedata.combining(x))
 s=re.sub(r'\b(isle|island|islet|isl|isla|isola|l|ilha|ile|de|da|the|pulau|pulo|ostrov|otok|kyun|nisi|nisida|o|ya)\b',' ',s)
 return ''.join(x for x in s if x.isalnum())
def km(y,x,a,b):
 return 12742*math.asin(min(1,math.sqrt(math.sin(math.radians((y-a)/2))**2+math.cos(math.radians(y))*math.cos(math.radians(a))*math.sin(math.radians((x-b)/2))**2)))
q={x['key']:x for x in read(qa/'review-v1.csv') if x['action']=='quarantine'}
flags=['Possible namesake','Source disagreement','Retired ID','Registry redirect']
r={x['key']:x for x in read('audit/review.csv') if x['key'] in q and x['flags'].split(' | ')[0] in flags}
wd={x['map_key']:x for x in read('audit/source-comparison.csv')}
b=json.load(gzip.open('catalog/library.bin'));idx=b['fields'].index('rich')
rich={x[0] for x in b['rows'] if x[0] in r and x[7]&(1<<idx)}
del b
geo=db("geo");n=db("names2");links=db("links2")
setting=json.loads((qa/"settings.json").read_text("utf8"))
standard='https://doi.org/10.5066/P91ZCSGM'
gnis='https://www.usgs.gov/us-board-on-geographic-names/download-gnis-data'
inurl='https://github.com/cahyadsn/wilayah/blob/master/db/wilayah_pulau.sql'
def shape(sid):
 raw=geo.execute("select geometry from shapes where id=?",(sid,)).fetchone()[0]
 return sh.from_geojson(gzip.decompress(raw))
def find(y,x):
 for sid, in geo.execute("select id from idx where west<=? and east>=? and south<=? and north>=?",(x,x,y,y)):
  row=geo.execute("select name,alias,area from island_meta where id=?",(sid,)).fetchone()
  if row[2]>16000:continue
  g=shape(sid)
  if sh.contains_xy(g,x,y):
   t=links.execute("select gid from links where shape=?",(sid,)).fetchone()
   return [sid,*row,'n'+str(t[0]) if t else 'g'+str(sid)]
def national():
 for row in indo("pulau"):
  if len(row) in (5,7):yield row[0],row[1],row[2],row[3],"ID"
 for row in open(qa/'confidence_identity_north.jsonl',encoding='utf8'):
  yield json.loads(row)
 for row in open(qa/'confidence_identity_no.jsonl',encoding='utf8'):
  num,labels,(y,x),kind=json.loads(row)
  if kind=='øyr':continue
  for label in labels:yield num,label,y,x,"NO"
def collect():
 data={}
 for k,z in r.items():
  y,x=float(z['latitude']),float(z['longitude'])
  tag=z['name'];labels=[tag]
  if k[0]=='n':
   nm=n.execute('SELECT aliases,ascii,code,cc from names where id=?',(int(k[1:]),)).fetchone()
   labels.extend((nm[0] or '').split(',')+[nm[1] or ''])
  else:
   nm=[None,None,'ISL',None]
   labels.extend((geo.execute('select alias from island_meta where id=?',(int(k[1:]),)).fetchone()[0] or '').split(','))
  g=find(y,x)
  h=find(float(wd[k]['wikidata_lat']),float(wd[k]['wikidata_lon'])) if k in wd else None
  data[k]=dict(label=tag,aliases=list(dict.fromkeys(clean(t) for t in labels if len(clean(t))>=3)),shape=g,second=h,class_code=nm[2],country=nm[3],matches=[],lat=y,lon=x,setting=setting[k])
 print('geography',len(data),flush=True)
 evidence.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
 targets=defaultdict(list)
 for k,z in data.items():
  code={'Norway':'NO','United States':'US','Canada':'CA','Indonesia':'ID'}.get(r[k]['territory'])
  if not code:continue
  for t in z['aliases']:targets[code,t].append(k)
 for num,name,y,x,code in national():
  kk=targets.get((code,clean(name)))
  if not kk:continue
  try:y,x=float(y),float(x)
  except ValueError:continue
  for k in kk:
   z=data[k];d=km(y,x,z['lat'],z['lon']);g=z['shape']
   if d>30:continue
   inside=bool(g and sh.contains_xy(shape(g[0]),x,y))
   if inside or d<1.2:z['matches'].append([code,num,name,y,x,round(d,4),inside])
 evidence.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
 print('agency records',sum(bool(z['matches']) for z in data.values()),flush=True)
if __name__=="__main__" and 'collect' in sys.argv:collect()

def url(k):
 return 'https://www.wikidata.org/wiki/Q'+k[2:] if k.startswith('n-') else 'https://www.geonames.org/'+k[1:]+'/'
def decisions():
 d=json.loads(evidence.read_text('utf8'))
 c=json.loads((qa/'name_collisions.json').read_text('utf8'))
 a={}
 def put(k,why,src,src2=None,category='ocean',conf='verified',**fields):
  row=dict(confidence=conf,category=category,reason=why,source=src,**fields)
  if src2 and src2!=src:row['source2']=src2
  a[k]=row
 def hold(k,reason,s1,s2):
  put(k,reason,s1,s2,'quarantine','unresolved')
 def alt(k,why,category='ocean'):
  w=wd[k]
  put(k,why,standard,w['wikidata'],category,'probable',lat=float(w['wikidata_lat']),lon=float(w['wikidata_lon']))
 for k,z in d.items():
  s=q[k]
  if k.startswith('g'):
   label,dist,t,inside=c[str(int(r[k]['map_serial'])-1)]
   names=', '.join(t[0] for t in inside[:2])
   why=f'The survey outline contains a marker for {names}. A similar name, {t[0]}, appears {dist:.1f} km away. Which name covers the whole outline is unclear.'
   if len(inside)>1:why=f'The outline includes markers for {names}. A similar name, {t[0]}, appears {dist:.1f} km away. The identity of the whole outline is uncertain.'
   hold(k,why,url(inside[0][3]),url(t[3]))
  elif k in wd:
   w=wd[k];g,h=z['shape'],z['second']
   dist=float(w['source_delta_km'])
   why=f'GeoNames and Wikidata place this feature {dist:.1f} km apart. The available outlines do not settle which position belongs to {z["label"]}.'
   if g and h and g!=h and g[1] and h[1]:
    if g[1]==h[1]:why=f'Two different outlines both bear the name {g[1]}. The points are {dist:.1f} km apart and may represent separate islands.'
    else:why=f'The GeoNames point falls inside the {g[1]} outline. The Wikidata point falls inside {h[1]}, {dist:.1f} km away. The two locations may refer to different islands.'
   elif w['other_label']!=z['label']:
    why=f'GeoNames lists {z["label"]}. Wikidata places {w["other_label"]} {dist:.1f} km away. Their shared identity is uncertain.'
   hold(k,why,url(k),w['wikidata'])
  else:hold(k,s['evidence'],s['source'],url(k))
 # National registers. Names and positions checked separately from profile text.
 no='https://stadnamn.kartverket.no/fakta/'
 ca='https://geonames.nrcan.gc.ca/search-place-names/unique?id='
 for k,t in [('n9062619','n3143102'),('n9063536','n3131944')]:
  g=d[k]['shape']
  assert g==d[k]['second'] and g[-1]==t
  num=d[k]['matches'][0][1]
  put(k,f'Kartverket records {d[k]["label"]} here. Both reported points fall on the same named island in survey outline {g[0]}. The atlas already lists it under this name.',no+num,url(t),target=t)
 put('n-12145851','The Severny marker lies on survey island 281822, recorded as Ostrov Severnyy. The existing GeoNames entry identifies the same island.',standard,url('n2051212'),target='n2051212')
 put('n-4582241','Kartverket lists Arøya as another name for Store Arøya. Its point lies in the larger island’s outline, distinct from nearby Lille Arøya.',no+'305326',standard,kind='island',name='Store Arøya')
 for k in ('g265877','g257227','g329683','g265305','g267234','g257701','g264527','g265862','g283879'):
  code,num,name,y,x,dist,inside=d[k]['matches'][0]
  assert inside and d[k]['shape'][0]==int(k[1:])
  src=no+num if code=='NO' else inurl
  reg='Kartverket' if code=='NO' else 'Indonesia’s island register'
  put(k,f'{reg} places {name} ({num}) inside this survey outline. Other local labels may refer to the same island or to smaller features within it.',src,standard,conf='probable')
 for k in ('n1968332','n8419707'):
  code,num,name,y,x,dist,inside=d[k]['matches'][0]
  put(k,f'Indonesia’s island register lists {name} as {num}, within 15 m of this marker. The distant Wikidata location carries a different name.',inurl,url(k))
 put('n5936073','Canada’s official record JAPDZ places Deadman Island in Vancouver within 25 m of this point. The alternative marker is on a different island.',ca+'JAPDZ',url('n5936073'))
 put('n6114687','Canada’s register places Qikiqtarjuaq Island within 130 m of the GeoNames marker. The survey outline merges this location with King William Island, so the boundary remains uncertain.',ca+'OATKZ',url('n6114687'),conf='probable')
 put('n4076677','The US geographic names register places Mon Louis Island here on the Alabama coast. Its record 149980 agrees with the marker to within a metre.',gnis,url('n4076677'))
 put('n5815711','US record 1509451 and both reported points lie on one long island. The survey lists Whidbey as an alternate name for outline 276141.',gnis,standard)
 hold('n5846142','US record 1894298 agrees with this point, but its description places The Eye Opener in Sumner Strait. The point lies inside the Wrangell Island outline.',gnis,standard)
 hold('n-34727379','US record 977552 confirms the location of Valiant Rock within 13 m. A matching rock name does not establish an island above high water.',gnis,url('n-34727379'))
 scar={row['name_id']:row for row in read(qa/'scar.csv')}
 for k,num,msg in [
 ('n6620716','127145','Joinville is the largest island of its group. The Antarctic gazetteer point lies on the named survey outline.'),
 ('n6620730','130972','The Antarctic gazetteer places Rothschild Island west of Alexander Island and describes its prominent peaks above the ice.'),
 ('n6628100','133699','The Antarctic gazetteer identifies a group that includes Booth and Hovgaard islands. The marker represents the archipelago.'),
 ('n6632149','124369','The Antarctic gazetteer locates rocky Dint Island in Lazarev Bay, off the west coast of Alexander Island.'),
 ('n6634909','126522','The Antarctic gazetteer describes Highjump as a group of rocky islands and ice rises. The marker represents the archipelago.'),
 ('n6638004','128812','The Antarctic gazetteer places Merger Island at the mouth of Haydn Inlet, off the west coast of Alexander Island.')]:
  row=scar[num]
  put(k,msg,'https://placenames.aq/place-names/'+num,url(k),lat=float(row['latitude']),lon=float(row['longitude']),kind='archipelago' if 'archipelago' in msg else 'island')
 hold('n6635928','The Antarctic gazetteer identifies one Kay Island near Cape Johnson. The marker for Kay Islets lies much farther east and may describe a different feature.','https://placenames.aq/place-names/127279',url('n6635928'))
 put('n10176570','The Maldives government lists Hen’badhoo in Noonu Atoll at 5°58′02″ N, 73°23′34″ E. That position agrees with the island marked here.',"https://www.atollsofmaldives.gov.mv/atolls/Miladhunmadulu-Dhekunuburi-%28Noonu-Atoll%29/Hen%27badhoo-%28I%29/360",url('n10176570'))
 put('n-5015279','New South Wales identifies Cabbage Tree Island off Port Stephens as John Gould Nature Reserve. The survey records both names on this outline.','https://www.environment.nsw.gov.au/publications/john-gould-nature-reserve-and-boondelbah-nature-reserve-plan-management',standard)
 put('n4035633','The Cook Islands marine survey maps Nassau south of Pukapuka. This marker sits within the named Nassau Island outline, close to the GeoNames position.','https://environment.gov.ck/wp-content/uploads/2022/06/23.-Cook-Islands-SUMA-report-2021.pdf#page=94',standard,lat=-11.560808,lon=-165.413745)
 put('n2172400','The Great Barrier Reef Marine Park Authority maps Capricorn and Bunker as separate groups. This point represents the Capricorn Group alone.','https://elibrary.gbrmpa.gov.au/server/api/core/bitstreams/d985a4c5-aa1d-44fd-a357-3bfab3f77c59/content#page=2',url('n2172400'),conf='probable',kind='archipelago')
 hold('n1819162','Hong Kong’s gazetteer lists Round Island as Pak Sha Chau in North District. Two survey islands carry the name, so the Sai Kung marker and the Round Island account may be unrelated.','https://www.landsd.gov.hk/doc/en/mapping/geographical-place-naming/Place_Name_Gazetteer.pdf#page=30',standard)
 put('n2081234','The atoll register includes the alias Piagailoe. The separate West Fayu Island record lies about 2.5 km from this atoll marker, supporting the western reef location.',url('n2081234'),url('n4042385'),conf='probable',kind='archipelago')
 put('n2126536','The two coordinates fall on one large island. Survey outline 273816 records both Great Lyakhovsky and Bolshoi Lyakhovski.',standard,url('n2126536'))
 put('n3887815','Both markers fall inside the survey’s combined Hoste and Stewart outline. The association with Hoste is plausible, but its individual shoreline is uncertain.',standard,wd['n3887815']['wikidata'],conf='probable')
 put('n3202521','Both markers fall within the survey outline labelled Cress and Lussin. The outline groups Cres and Lošinj together, so the shoreline alone cannot separate them.',standard,wd['n3202521']['wikidata'],conf='probable')
 put('n691726','Both positions lie on the same elongated survey feature, recorded as Tyendra. Their separation follows the length of Tendra Spit.',standard,wd['n691726']['wikidata'],conf='probable')
 # Keep the named outline as a redirect destination only where it carries
 # exactly this island name or its documented local equivalent.
 for k in ('n3421732','n3419537','n3421011','n1631445','n1629597'):
  h=d[k]['second']
  alt(k,f'The Wikidata position lies inside survey outline {h[0]}, labelled {h[1]}. The GeoNames point lies outside it. This marker follows the named outline.')
 put('n-21683460','The marker falls inside a survey island named Nisída Agía Kyriakí. The replacement GeoNames record points to a namesake over 65 km away.',standard,url('n-21683460'),conf='probable')
 hold('g209920','The outline contains an Agia Kyriaki marker, but its original geographic identifier now points to another island over 65 km away. The two records may overlap.',standard,url('n-21683460'))
 for k,t,why in [
 ('g288203','n3422501','The island called Karrat Ø lies inside this Karrat outline. The other Karrat marker is more than 180 km away.'),
 ('g90692','n12216946','The Islote Ester marker lies inside the Ester survey outline. The Spanish name specifies an islet.'),
 ('g376853','n12216948','The survey outline labelled Martinez contains the matching Islote Martinez marker.'),
 ('g283122','n936196','North Island lies inside the survey outline named Nord, the French equivalent of North.')]:
  if t not in q:put(k,why,standard,url(t),target=t)
 # Check the selected USGS islets against Norwegian spellings and feature
 # classes. A match to a homonym outside the polygon never qualifies.
 reg={row[0]:row for row in (json.loads(line) for line in open(qa/'confidence_identity_no.jsonl',encoding='utf8'))}
 for k in ('g265877','g257227','g329683','g265305','g267234','g264527','g265862'):
  num=d[k]['matches'][0][1]
  _,labels,(y,x),feat=reg[num]
  p=c[str(int(r[k]['map_serial'])-1)][3]
  assert len(p)==1 and feat=='holmeISjø'
  target=p[0][3];name=p[0][0]
  assert clean(name) in map(clean,labels) and target not in q
  assert sh.contains_xy(shape(int(k[1:])),float(x),float(y))
  put(k,f'Kartverket lists both {d[k]["label"]} and {name} for one islet. Its official position and the existing atlas marker fall inside this outline.',no+num,url(target),target=target)
 # A small outline can also carry an incorrect map label. Only accept a
 # correction with a single matching islet in both local registers, with no
 # competing Kartverket island and less than 15 m between register points.
 for sid,num in [('257034','317115'),('255783','317629'),('266971','717213'),('249387','920226'),('266637','867182'),('246186','287098'),('254968','620915'),('264484','137013'),('241682','611790'),('233592','2541'),('255344','863938'),('232543','54244'),('257855','15759'),('242186','125704'),('266419','260525'),('265570','138003'),('229502','272307'),('261804','136416'),('254579','923627'),('265892','260676'),('242228','672663'),('245399','551144'),('335412','566443'),('266024','17391'),('334436','260875'),('267243','870799'),('241309','187705'),('263639','77692'),('257078','75147'),('242532','349909'),('264566','562354')]:
  k='g'+sid
  _,labels,(y,x),feat=reg[num]
  label,dist,t,p=c[str(int(r[k]['map_serial'])-1)]
  name,py,px,target=p[0][:4]
  g=shape(int(sid))
  if len(p)!=1 or feat!='holmeISjø' or target in q or clean(name) not in map(clean,labels):continue
  if km(float(y),float(x),py,px)>.015 or not sh.contains_xy(g,float(x),float(y)) or not sh.contains_xy(g,px,py):continue
  if d[k]['shape'][3]>.15 or dist<5:continue
  if links.execute("select 1 from links where gid=?",(int(target[1:]),)).fetchone():continue
  put(k,f'Kartverket and GeoNames place {name} within 15 m of each other on this small outline. It contains only this one atlas islet marker. The competing {label} name occurs {dist:.1f} km away.',no+num,url(target),target=target)
 # Resolve distant links to Indonesian records only if the local spelling,
 # named shoreline and administrative island number all agree.
 for k,num,y,x in [('n1631445','21.05.40151',3.3828,106.4392),('n1629597','21.05.40162',2.6119,106.2778)]:
  h=d[k]['second']
  assert sh.contains_xy(shape(h[0]),x,y)
  put(k,f'Indonesia’s register places {d[k]["label"]} ({num}) inside survey outline {h[0]}, labelled {h[1]}. The Wikidata position agrees within 10 m.',inurl,standard,lat=y,lon=x)
 register=[]
 for row in indo('pulau'):
  try:register.append((row[0],row[1],float(row[2]),float(row[3])))
  except ValueError:pass
 for k,z in d.items():
  if z['country']!='ID' or k not in wd or a[k]['confidence']!='unresolved':continue
  w=wd[k]
  y,x=float(w['wikidata_lat']),float(w['wikidata_lon'])
  local=[v for v in register if abs(y-v[2])+abs(x-v[3])<.002 and km(y,x,v[2],v[3])<.015]
  if len(local)!=1:continue
  num,name,py,px=local[0]
  dist=float(w['source_delta_km'])
  hold(k,f'Indonesia’s island register places {name} ({num}) within 15 m of the Wikidata point. The GeoNames location for {z["label"]} lies {dist:.1f} km away and may describe another island.',inurl,url(k))
 put('n234609','A Makerere University archive study places Bugala between 0°13′ and 0°32′ south in Lake Victoria. The Wikidata point fits that range. The GeoNames point lies farther south.','https://makir.mak.ac.ug/server/api/core/bitstreams/94ca4e05-3391-45ff-ac42-f5226aea2032/content#page=3',wd['n234609']['wikidata'],'freshwater','probable',lat=-.320278,lon=32.243889)
 put('n8179634','US sailing directions locate Bass Pyramid at 39°49.3′ S, 147°14.4′ E, within 200 m of the GeoNames position. The alternative marker lies well to the northeast.','https://msi.nga.mil/api/publications/download?key=16694491%2FSFH00000%2FPub127bk.pdf#page=51',url('n8179634'),lat=-39.821667,lon=147.24)
 put('n-489194','The Australian Antarctic Data Centre describes Anchor Rock as a rocky island off Macquarie Island. Its gazetteer lists 54°29.2′ S, 158°55.9′ E, matching this point.','https://data.aad.gov.au/aadc/gaz/display_name.cfm?gaz_id=2437','https://data.aad.gov.au/aadc/gaz/place_names_near_place.cfm?lat=-54.4995&lon=158.9359&offset=1.0&place_name=Macquarie+Island+Station')
 put('n-7309984','Tasmania’s geological survey identifies Reid Rocks as basalt islets near King Island. The marker represents the cluster at the position given by sailing directions.','https://www.mrt.tas.gov.au/mrtdoc/dominfo/download/UR1997_03/UR1997_03.pdf#page=5','https://www.kp44.org/ftp/SailingDirections/127%20East%20Coast%20of%20Australia%20and%20New%20Zealand%20Pilot/Pub127bk.pdf#page=23',lat=-40.25,lon=144.166667,kind='archipelago')
 hold('n-32126723','A New Zealand school boundary document identifies Beacon Rock at the northeast entrance to Port Levy. It does not establish that the rock remains above high tide.','https://web-assets.education.govt.nz/s3fs-public/2025-06/St%20Anne%27s%20School%20%28Woolston%29%203520%20-%20Proposed%20enrolment%20scheme%20%282025%29%20%281%29.pdf#page=7',url('n-32126723'))
 hold('n-21901856','Queensland maps St Helena Island in Moreton Bay. The atlas already lists it within survey outline 275197. The retired marker is nearly 9 km to the west, so the match is uncertain.','https://parks.qld.gov.au/__data/assets/pdf_file/0015/160440/st_helena_map.pdf#page=1',url('n8538803'))
 hold('n3830547','Colombian canal plans place Isla Barú near Pasacaballos and the Canal del Dique. The two published markers are far apart along this coast, and the available survey does not isolate the island.','https://www.findeter.gov.co/system/files/convocatorias/PAF-CORMAGDALENA-O-067-2019/PAF-CORMAGDALENA-O-067-2019%40paf-cormagdalena-o-067-2019_canal-del-dique-hoja-1-hoja-1.pdf#page=1',url('n3830547'))
 return a

if __name__=='__main__':
 a=decisions()
 assert len(a)==402 and set(a)==set(r)
 initial={z['key']:z for z in read(qa/'review-v1.csv')}
 for k,row in a.items():
  assert (row['category']=='quarantine')==(row['confidence']=='unresolved')
  assert row['source'].startswith('https://') and row.get('source2','https://').startswith('https://')
  if 'target' in row:
   assert row['target'] not in initial and row['confidence']=='verified'
  if 'lat' in row: assert abs(row['lat'])<=90 and abs(row['lon'])<=180
 targets=[v['target'] for v in a.values() if 'target' in v]
 assert len(targets)==len(set(targets))
 print('redirects',len(targets))
 print('all',Counter(row['confidence'] for row in a.values()),'substantial',Counter(a[k]['confidence'] for k in rich))
 out.write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf8')
