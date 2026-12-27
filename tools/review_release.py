"""Publish the reviewed layer overlay without invalidating the original reader blocks."""
import json,gzip,csv,sys,math,sqlite3,re
from collections import Counter,defaultdict
from pathlib import Path
from confidence import review,ledger,BUCKETS
from pages_export import ROOT,save,encode
R=ROOT/'raw/qa'
SITE=ROOT/'catalog'
sys.path.insert(0,str(ROOT/'raw/geo/lib'))
GROUPS=['ocean','freshwater','ice','historical','other','quarantine']
def read(name):return json.load(gzip.open(SITE/(name+'.bin')))
def write(name,obj):save(SITE/(name+'.bin'),obj)
def load(name):return json.loads((R/(name+'.json')).read_text('utf8'))
def tile(lat,lon,step=3):return f'{math.floor((lon+180)/step)}-{math.floor((lat+90)/step)}'
def merge(pins,settings):
    shores=load('shore_decisions')
    names=load('name_decisions')
    flagged={r[3]:r for r in load('report')['found']}
    assert set(shores)|set(names)==set(flagged)
    decisions={}
    for k,v in flagged.items():
        s=shores.get(k);n=names.get(k)
        if not s or not n:result=dict(n or s)
        elif n['action']=='redirect':result=dict(n)
        elif 'quarantine' in (n['action'],s['action']):
            result=dict(n if n['action']=='quarantine' else s)
        elif 'correct' in (s['action'],n['action']):
            result=dict(n if n['action']=='correct' else s)
            for field in ('lat','lon','name'):
                if field not in result and field in s:result[field]=s[field]
        else:result=dict(n)
        if n and n.get('category') and result['action']!='quarantine':result['category']=n['category']
        if result['action'] not in ('retain','quarantine','correct','redirect'):raise ValueError(k)
        assert result.get('reason'),k
        decisions[k]=result
    # Resolve three initial quarantines using the regional references and a
    # containing, island-wide survey outline, after both review passes.
    assert pins['g273810'][6]==273810 and pins['n-21158'][6]==273824
    assert all(decisions[k]['action']=='quarantine' for k in ('g273810','n6113359','n-21158'))
    loc=dict(lat=46.33333333,lon=-63.36666667,category='ocean')
    decisions['n6113359']=dict(action='correct',**loc,reason='The GeoNames reference falls offshore. The Wikidata position for Prince Edward Island lies inside USGS outline 273810.',source='https://www.wikidata.org/wiki/Q15120268')
    decisions['g273810']=dict(action='redirect',target='n6113359',**loc,reason='The provincial geography and survey outline identify Prince Edward Island. The corrected Wikidata pin lies inside the outline.',source='https://www.princeedwardisland.ca/en/information/executive-council-office/island-geography')
    decisions['n-21158']=dict(action='retain',category='ocean',reason='The pin is inside the 4,678 km² survey outline north of the Limfjord. The Danish encyclopedia Lex identifies this island as Vendsyssel-Thy and gives its area as 4,686 km².',source='https://lex.dk/Den_N%C3%B8rrejyske_%C3%98')
    return decisions,flagged
def run():
    rows=json.load(gzip.open(R/'pins.json.gz'));pins={r[0]:r for r in rows}
    settings=load('settings')
    decisions,flagged=merge(pins,settings)
    review(decisions,pins,settings)
    redirects={k:v['target'] for k,v in decisions.items() if v['action']=='redirect'}
    for k,t in redirects.items():
        assert t in pins and t not in redirects and decisions.get(t,{}).get('action')!='quarantine',(k,t,decisions.get(t))
    reviews={};fix={};transfers=defaultdict(list);extra={};merged={}
    geo=sqlite3.connect((ROOT/'data/geo.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
    byShape={r[6]:r for r in rows if r[6]}
    def amend(k,lat,lon,name,sid,area):
        r=pins[k]
        if (lat,lon,name,sid)==(r[2],r[3],r[1],r[6]):return
        original=byShape[sid] if sid else r
        fix[k]=[lat,lon,name or r[1],sid,area,tile(*original[2:4])]
        # A canonical target can acquire a new position and an outline in two passes.
        if sid:
            import shapely as sh
            blob=geo.execute('select geometry from shapes where id=?',(sid,)).fetchone()[0]
            assert sh.intersects_xy(sh.from_geojson(gzip.decompress(blob)),lon,lat),k
        for level,step in ((1,15),(2,3)):
            dest=tile(lat,lon,step)
            if dest!=tile(*r[2:4],step):
                pack=transfers[str(level)+'-'+dest]
                if r not in pack:pack.append(r)
    for k,d in decisions.items():
        row=pins[k];a=d['action']
        assert d.get('source','').startswith(('http://','https://')),k
        if a=='redirect':continue
        if a=='quarantine':settings[k]='quarantine'
        elif d.get('category'):settings[k]=d['category']
        rev=dict(d)
        if a=='correct':
            lat,lon=d.get('lat',row[2]),d.get('lon',row[3])
            assert abs(lat)<=90 and abs(lon)<=180
            if lat!=row[2] or lon!=row[3]:rev.update(originalLat=row[2],originalLon=row[3])
            if d.get('name') and d['name']!=row[1]:rev.update(originalName=row[1])
            amend(k,lat,lon,d.get('name',row[1]),row[6],row[9])
        reviews[k]=rev
    for k,t in redirects.items():
        r=pins[k];target=pins[t];d=decisions[k]
        if not r[6] or target[6]:
            if d.get('name') and d['name']!=target[1]:
                amend(t,target[2],target[3],d['name'],target[6],target[9])
                reviews[t]=dict(action='correct',reason=d['reason'],source=d.get('source',''),originalName=target[1])
            continue
        assert t not in merged
        lat,lon=d.get('lat',target[2]),d.get('lon',target[3])
        if decisions.get(t,{}).get('action')=='retain':
            lat,lon=target[2:4]
        sid=r[6]
        blob=geo.execute('select coalesce(preview,geometry) from shapes where id=?',(sid,)).fetchone()[0]
        merged[t]=encode(json.loads(gzip.decompress(blob)))
        name=d.get('name') or target[1]
        amend(t,lat,lon,name,sid,r[9])
        reviews[t]=dict(action='correct',reason=d['reason'],source=d.get('source','https://doi.org/10.5066/P91ZCSGM'),originalName=r[1])
        if t in decisions:reviews[t].update(decisions[t])
        if (lat,lon)!=tuple(target[2:4]):reviews[t].update(originalLat=target[2],originalLon=target[3])
        settings[t]=d.get('category') or (settings[k] if settings[t]=='other' and settings[k] in ('ocean','freshwater','ice') else settings[t])
        extra[t]=k
    ratings={}
    kinds={}
    for k,d in decisions.items():
        if 'confidence' not in d:continue
        t=redirects.get(k,k)
        assert t not in ratings or ratings[t]==d['confidence'],(k,t)
        ratings[t]=d['confidence']
        if t!=k:
            assert decisions.get(t,{}).get('confidence','verified')=='verified'
            reviews.setdefault(t,dict(action='retain',reason=d['reason'],source=d['source']))
            if d.get('source2'):reviews[t].setdefault('source2',d['source2'])
            settings[t]=d['category']
        if d.get('kind'):kinds[t]=d['kind']
    # Preserve user-facing source IDs for every decision, including retired keys.
    library=read('library')
    rich_ids={row[0] for row in library['rows'] if row[7]&1}
    # Preserve narrative material only on independently matched entities.
    # Never forward Gullholmen's story to the differently named Revlingen.
    stories={t:k for k,t in redirects.items() if k in rich_ids and k!='g233592' and decisions[k].get('confidence')=='verified'}
    by_id={row[0]:row for row in library['rows'] if row[0] in stories or row[0] in stories.values()}
    credit_mask=sum(1<<j for j,topic in enumerate(library['fields']) if topic in ('rich','accounts','deep','history','nature','people','economy','photos','voyage','languages'))
    patches={}
    for target,source in stories.items():
        a,b=by_id[target],by_id[source]
        a[7]|=b[7]&credit_mask
        a[7]&=~(1<<library['fields'].index('gaps'))
        for idx in (5,6,8,9):
            if not a[idx]:a[idx]=b[idx]
        patches[target]=a[5:10]
    fields=['key','original_name','territory','action','destination','scope','original_lat','original_lon','active_lat','active_lon','active_name','evidence','source','pelagos_url','confidence','substantial','second_source','prior_evidence','prior_source']
    report=[]
    for k,d in decisions.items():
        t=redirects.get(k,k);o=pins[k];r=pins[t]
        lat,lon,label=fix.get(t,r[2:4]+[r[1]])[:3]
        line=[k,o[1],o[4],d['action'],t,settings[t],o[2],o[3],lat,lon,label,d['reason'],d.get('source',''),'https://projects.thealphabetagency.com/pelagos/#read/'+t,d.get('confidence',''),k in rich_ids,d.get('source2',''),d.get('priorReason',''),d.get('priorSource','')]
        report.append(dict(zip(fields,line,strict=True)))
    ledger(report,fields)
    counts=Counter(d['action'] for d in decisions.values())
    print('Actions',counts,'redirects',len(redirects),'merges',len(merged),'updates',len(fix),'transfers',len(transfers),flush=True)
    # One byte per spatial serial, compressed. Inactive aliases and repeated
    # editorial pins have a reserved value; they never consume a map cell.
    atlas=read('atlas');sights=set()
    for p in atlas['features']:
        if p['kind']=='ocean':sights.add(p['id'])
        else:settings.setdefault(p['id'],'ocean')
    def group(key):return GROUPS.index(settings.get(key,'ocean'))
    def bucket(k):
        return group(k)+{'verified':6,'probable':11}.get(ratings.get(k),0)
    code=[];seen=set()
    for r in rows:
        k=r[0]
        code.append('x' if k in redirects or k in seen else format(bucket(k),'x'))
        seen.add(k)
    members={k:group(k)+(8 if k in reviews else 0) for k in settings if k not in redirects and (group(k) or k in reviews)}
    write('members',members);write('decisions',reviews)
    write('merged',merged)
    countsByScope=Counter(v for k,v in settings.items() if k not in redirects)
    sizes=Counter(BUCKETS[bucket(k)] for k in settings if k not in redirects)
    zones=defaultdict(lambda:[0]*len(BUCKETS))
    for sid,zone,a,d,k,label,n,c in read('survey'):
        zones[zone][bucket(redirects.get(k,k))]+=1
    fields=library['fields']
    summary={key:dict.fromkeys(fields,0) for key in BUCKETS}
    first={key:defaultdict(list) for key in BUCKETS}
    draws=[[ [[],[]] for k in BUCKETS] for _ in range(64)]
    nums=Counter();renamed=[]
    for rank,record in enumerate(library['rows']):
        k=record[0]
        if k in redirects:continue
        assert k in settings or k in sights,k
        if k in fix and fix[k][2]!=record[1]:
            record[1]=fix[k][2]
            renamed.append(record[:5])
            if k=='g340823':
                record[5]=record[6]=record[8]=record[9]=''
                record[7]=(1<<fields.index('all'))|(1<<fields.index('gaps'))
        i=bucket(k);cat=BUCKETS[i]
        mask=record[7]
        if k not in sights:
            rich=0 if mask&1 else 1
            draws[nums[i,rich]%64][i][rich].append(k)
            nums[i,rich]+=1
        for j,f in enumerate(fields):
            if mask&(1<<j):
                summary[cat][f]+=1
                if len(first[cat][f])<18:first[cat][f].append([rank,record])
    # Small cohorts must remain selectable with any random draw.
    # Keep their keys separate so the larger decks stay disjoint.
    rare={str(i):[key for deck in draws for part in deck[i] for key in part] for i in range(len(BUCKETS)) if nums[i,0]+nums[i,1]<128}
    for i,deck in enumerate(draws):write('decks/'+str(i),deck)
    write('shelf',dict(fields=fields,first=first))
    home=read('home')
    warm=[home['id']]+[x['id'] for x in home.get('nearby',[])]+[home['card']['opposite']['id']]
    write('layers',dict(groups=GROUPS,stories=stories,patches=patches,buckets=BUCKETS,rare=rare,ratings=ratings,kinds=kinds,sizes=sizes,renamed=renamed,serial=''.join(code),scopes=countsByScope,stats=summary,zones=zones,redirects=redirects,fix=fix,transfer=transfers,merged=extra,warm={k:members.get(k,0) for k in warm},actions=counts))
    print('Scopes',countsByScope,'book',{k:v['all'] for k,v in summary.items()},'total',sum(countsByScope.values()),flush=True)
    (R/'release-stats.json').write_text(json.dumps(dict(scopes=countsByScope,actions=counts,stats=summary)))
if __name__=='__main__':run()
