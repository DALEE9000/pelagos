"""Classify POI evidence by containment. Proximity alone never implies activity on an island."""
from deep_places import raw,root,targets,np,cKDTree,xyz
import sys,sqlite3,re,json,collections,gzip
sys.path.insert(0,str(root/'raw/geo/lib'))
import shapely as sh
t=targets()
db=sqlite3.connect(root/'data/geo.sqlite')
db.execute("attach ? as l",(str(root/'data/links2.sqlite'),))
shape=dict(db.execute("select 'n'||gid,shape from links"))
areas=dict(db.execute("select id,area from island_meta"))
extra={}
for country in ['norway','sweden']:
    for k,id,w in sqlite3.connect(raw/(country+'_join.db')).execute('select * from outlines'):
        if k in t:extra[k]=w
keylist=list(t)
points=xyz([float(x['latitude']) for x in t.values()],[float(x['longitude']) for x in t.values()])
tree=cKDTree(points)
keys=[]
shapes=[]
for k in t:
    sid=int(k[1:]) if k[0]=='g' else shape.get(k)
    if not sid and k in extra:g=sh.from_wkb(extra[k])
    elif sid and .0009<=areas[sid]<=5000:
        g=sh.from_geojson(gzip.decompress(db.execute("select geometry from shapes where id=?",(sid,)).fetchone()[0]))
    else: continue
    if not g.is_valid or g.bounds[2]-g.bounds[0]>180:continue
    keys.append(k);shapes.append(g)
shapes=np.array(shapes)
sh.prepare(shapes)
geom=sh.STRtree(shapes)
print(len(keys),'outlines',flush=True)
uses=collections.defaultdict(dict)
regs=sqlite3.connect(raw/'pois.sqlite')
focus=re.compile('farm|fisher|fishmonger|fish_farm|agricultur|aquaculture|fish_market|farmers_market|seafood_market|ship_build|shipyard|ship_repair|harbor|port_authority|boat_builder|fish_processing|marina$|winery|vineyard|coffee_roast|brewery|lighthouse|hatchery|ferry_terminal|plantation|research_institute|sawmill|dairy|beekeeping|quarry|textile_mill|boat_tour|fishing_charter|maritime_museum|archaeological|historic_site|history_museum|cultural_center|pier$')
usual=re.compile('^(school|primary_school|secondary_school|elementary_school|university|church|mosque|synagogue|temple|museum|campground|camp_site|ecotourism|tourist_attraction|guest_house|hostel|hotel|resort|bed_and_breakfast|bakery|restaurant|grocery_store|clinic|library|fire_station|post_office|hospital|supermarket|community_center|train_station|ferry_service|dive_shop|scuba_diving|airport|tour_operator|public_market|marketplace|coffee_shop|factory|nature_reserve|water_park|cafe|railway_station|general_store|monastery|fortress|castle|military_base|nature_preserve)$')
def insert(k,r,direct):
    i,x,y,name,cat,h,conf,sources=r
    if not name or not cat or len(name)>84 or re.search(r'(https?://|www\.|@|[0-9]{5,})',name):return
    tier=2 if focus.search(cat) else 1 if usual.match(cat) else 0
    if not tier:return
    dist=round(111195*np.hypot(float(t[k]['latitude'])-y,(float(t[k]['longitude'])-x)*np.cos(np.radians(y))))
    if not direct and dist>1200:return
    score=(direct,tier,-dist,conf)
    pair=uses[k]
    if cat in pair and score<=pair[cat][0]:return
    if len(pair)>=6 and cat not in pair:
        lowest=min(pair,key=lambda a:pair[a][0])
        if score<=pair[lowest][0]:return
        del pair[lowest]
    pair[cat]=(score,dict(id=i,name=name,category=cat.replace('_',' '),metres=dist,sources=sources,lat=y,lon=x,scope=('provisional' if k in extra else 'inside') if direct else 'nearby'))
cur=regs.execute("select * from points where confidence>=.80")
while batch:=cur.fetchmany(80000):
    rows=[r for r in batch if r[4] and (focus.search(r[4]) or usual.match(r[4]))]
    if not rows:continue
    xy=np.array([(r[1],r[2]) for r in rows])
    pts=sh.points(xy)
    a,b=geom.query(pts)
    ok=sh.contains(shapes[b],pts[a])
    count=collections.Counter(a[ok])
    for i,j in zip(a[ok],b[ok]):
        if count[i]==1:insert(keys[j],rows[i],True)
    ds,jj=tree.query(xyz(xy[:,1],xy[:,0]),k=8,distance_upper_bound=1.2/6371,workers=2)
    for i,col in zip(*np.where(np.isfinite(ds))):
        insert(keylist[jj[i,col]],rows[i],False)
out=sqlite3.connect(root/'data/deep_places.sqlite')
out.executescript('DROP TABLE IF EXISTS evidence;CREATE TABLE evidence(key TEXT PRIMARY KEY,scope TEXT,items TEXT) WITHOUT ROWID;')
for k,group in uses.items():
    ranked=[r for rank,r in sorted(group.values(),reverse=True,key=lambda z:z[0])]
    scope=ranked[0]['scope']
    items=[r for r in ranked if r['scope']==scope][:(4 if scope!='nearby' else 2)]
    out.execute('INSERT INTO evidence VALUES(?,?,?)',(k,scope,json.dumps(items,ensure_ascii=False,separators=(',',':'))))
out.commit()
print(list(out.execute('select scope,count(*) from evidence group by scope')))
