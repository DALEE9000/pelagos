"""Short, sourced field notes and comparative measurements for each map card."""
import json
import math
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def read(file):
    f=ROOT/(file+'.json')
    return json.loads(f.read_text(encoding='utf-8-sig')) if f.exists() else {}
NOTES=read('hooks')
PHOTOS=read('photo_hooks')
SPECIAL={'point-nemo':525431,'mariana':525432,'great-blue-hole':525433,'lost-city':525434,
         'sargasso':525435,'null':525436,'raja-ampat':525437,'tubbataha':525438,
         'rockall':525439,'arctic-pole':525440,'titanic':525441,'hunga':525442}
DIRECTIONS=['north','northeast','east','southeast','south','southwest','west','northwest']
LABEL={'economy':'Livelihoods','people':'Community','history':'History','nature':'Natural world','lead':'Field note'}
def km(d):
    if d<.001:return 'under 1 m'
    if d<1:return f'{d*1000:,.0f} m'
    return (f'{d:,.1f}' if d<100 else f'{d:,.0f}')+' km'
def heading(p,q):
    a,b,l=map(math.radians,[p['lat'],q['lat'],q['lon']-p['lon']])
    br=math.degrees(math.atan2(math.sin(l)*math.cos(b),math.cos(a)*math.sin(b)-math.sin(a)*math.cos(b)*math.cos(l)))
    return DIRECTIONS[round(br/45)%8]
def short(text):
    if not text:return ''
    if len(text)<=167:return text
    sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z])',text)
    if len(sentences[0])>45 and not re.search(r'(?:St|Mt|Dr|Capt|Mr|U\.S|Gen|Prof)\.$',sentences[0]):return sentences[0]
    return text
def duration(n):
    return f'{n//60}h {n%60:02d}m'
def card(c,p,n,g,story,metric):
    key=p['id']
    info=p.get('book',{})
    sid=g['id'] if g else None
    pin=sid if sid is not None else (n['id']+1000000000 if n else None)
    index=c.execute('SELECT number,remote,size,opposite,gap FROM cards WHERE pin=?',(pin,)).fetchone()
    serial=index['number'] if index else SPECIAL.get(key)
    notes=[]
    def add(title,text,via='',score=0):
        if not text or any(text==a[1] for a in notes):return
        notes.append((title,text,via,score))
    if story:
        add('Field note',p['summary'],'',100)
        for s in p['sections'][:2]:
            if s['title'] not in ('Distance to services','Shoreline match') and not s['title'].startswith('Territory'):
                add(s['title'],s['text'],'',24)
    if key in NOTES:add('Field note',NOTES[key],'',110)
    if key in PHOTOS:add('Field note',PHOTOS[key],'article',105)
    local=info.get('local',{})
    if life:=local.get('life'):
        add(life['title'],life['hook'],'life',83)
    def excerpt(text):
        text=short(text)
        if len(text)<230:return text
        return text[:215].rsplit(' ',1)[0].rstrip('.,')+'…'
    for i,reg in enumerate(local.get('registers',[])):
        if reg['history'] or reg.get('indigenous') or reg.get('script') or reg['kind']!='US' or reg.get('description'):
            add('Historical record' if reg['history'] else 'Habitation · 2025' if reg.get('status') else 'Place names' if reg['kind']!='US' else 'Survey note',
                excerpt(reg['text']),'register'+str(i),66 if reg['history'] or reg.get('indigenous') else 53 if reg.get('status') else 32)
    if a:=local.get('article') or local.get('stub'):
        narrative='article' in local
        line=a.get('english') or a['lead']
        if a.get('english'):
            sentences=re.split(r'(?<=[.!?])\s+(?=[A-Z])',line)
            detail=[s for s in sentences if re.search(r'\b(residents?|livelihoods?|fishing|work|tourism|agriculture|population|cultivation|farming|inhabited|uninhabited)\b',s,re.I)]
            if detail:line=' '.join(detail[:2])
            elif len(sentences)>1 and sentences[0].startswith('The source places'):line=' '.join(sentences[1:])
        add('Island profile' if narrative else 'Geographic note',excerpt(line),'local',
            (59 if a.get('english') else 38) if narrative else (31 if a['score']>1 else 17))
    if uses:=local.get('uses'):
        places=sorted(uses,key=lambda r:(not r['name'],r['category'] in ('Buildings','Homes','Cabins','Saunas'),-r['count']))
        labels=[r['category'].lower()+' ('+str(r['count'])+')' for r in places[:4]]
        only=places[0]['category']=='Buildings'
        title='Inside the provisional outline' if local.get('outline') else 'Inside the mapped coast'
        text=title+', OpenStreetMap lists '+', '.join(labels)+'.'
        if places[0]['name']:text+=' One named feature is '+places[0]['name']+'.'
        else:text+=' These records give no year-round population count.'
        add('Mapped features',text,'osm',26 if only else 43)
    article=info.get('article',{})
    for k,base in [('economy',49),('nature',48),('history',47),('people',41),('lead',29)]:
        line=short(article.get(k))
        if not line:continue
        # Prefer self-contained sentences and unusual details to bare definitions.
        score=base+(7 if 60<=len(line)<=155 else 0)
        if re.search(r'\b(?:only|rare|endemic|traditional|known for|unique|first|last|largest|smallest|extinct|remains|surviv\w+|income)\b',line,re.I):score+=10
        if re.match(r'(?i)^(?:he|she|these|this was|however|they|his|her|those|such|then|since then|as a result|therefore|another|in addition|also|it was later)\b',line):score-=22
        if len(line)>210:score-=25
        add(LABEL[k],line,'article',score)
    if info.get('voyage'):
        v=short(info['voyage']['excerpt'])
        add('Field account',v,'voyage',36 if len(v)<=180 else 10)
    sites=info.get('sites',{})
    if sites.get('Settlement'):
        s=sites['Settlement']
        examples=', '.join(x['name'] for x in s['items'][:3])
        line=(f"GeoNames places {s['count']:,} settlement records inside this shoreline, including {examples}." if s['count']>3 else
              f"GeoNames lists {examples} within the mapped shoreline. The records do not establish current occupancy.")
        add('On the map',line,'',21)
    for category in ['Heritage','Science','Farming','Maritime','Industry','Nature']:
        if category not in sites:continue
        s=sites[category]['items'][0]
        add(category+' site',f"GeoNames records {s['name']} ({s['type']}) inside this island’s mapped coast. The record may be historical.",'',18)
        break
    if info.get('ice'):
        ice=info['ice']
        dist=ice['mainland']
        hypothesis='may have been joined to the mainland' if ice['connected'] else 'likely remained separated from the mainland'
        add('Ice age',f"At the last glacial maximum, when seas were about 122 m lower, this island {hypothesis}. The study puts today’s mainland about {km(dist)} from its center.",'',28)
    if g and g['area']<.0009:add('Survey limit',p['summary'],'',85)
    near=next((r for r in p['nearby'] if not r['name'].startswith('Unnamed') and r['distance']>.025 and r['name']!=p['name']),None)
    water=next((a['value'] for a in p['facts'] if a['label']=='Nearby waters'),'').split(' / ')[0]
    if near:
        name=near['name']
        bearing=heading(p,near)
        d=km(near['distance'])
        if not (g and .0009<=g['area']<1) and not (water and n and not g):
            add('Neighbor',f"{name} lies {d} to the {bearing}, measured between the two map pins.",'',21 if not g else 13)
    if g and g['coast'] and g['area']>=.0009:
        land=g['area']
        ratio=g['coast']/math.sqrt(4*math.pi*land)
        if land<1 and near:
            value=f"{land*100:,.1f} hectares" if land>=.01 else f"{land*1e6:,.0f} m²"
            add('Field note',f"Just {value} of land, with {km(g['coast'])} of shoreline. The pin for {name} sits {d} to the {bearing}.",'',22)
        if ratio>=1.6:
            add('Shoreline',f"Trace the coast and you’d cover {km(g['coast'])}. That’s {ratio:.1f} times the shore of a circular island with the same area.",'',23 if ratio>3 else 15)
        elif not story and (land>=1 or not near):add('Shoreline',p['summary'],'',11)
    if metric:
        add('Isolation',f"The closest town in the cities500 survey is {metric['town']}, {km(metric['km'])} away. The nearest airport with scheduled service is {km(metric['airkm'])} away as the crow flies.",'',25 if metric['km']>250 else 8)
    if port:=info.get('port'):
        suffix=' Reported facilities include '+', '.join(port['facilities'][:3])+'.' if port['facilities'] else ''
        add('Maritime connections',f"The closest World Port Index entry is {port['name']}, {port['country']}, {km(port['km'])} from the pin in a straight line."+suffix,'port',20)
    if 'daylight' in info:
        june,dec=info['daylight']
        if min(june,dec)==0:
            month='June' if june>dec else 'December'
            line=f"At this latitude, the sun stays above a flat horizon for all 24 hours at the {month} solstice. Six months later it never rises."
        elif abs(june-dec)<12:
            line=f"Near the equator, daylight barely shifts. The two solstices here differ by only about {abs(june-dec)} minutes." if june!=dec else "So close to the equator, a day here lasts about 12 hours at either solstice."
        else:
            line=f"At this latitude, expect about {duration(june)} of daylight at the June solstice and {duration(dec)} at the December solstice."
        add('Under the sun',line,'',23 if min(june,dec)==0 else 10)
    if info.get('near'):
        mark=info['near'][0]
        add('In the vicinity',f"GeoNames places {mark['name']} ({mark['type']}) about {km(mark['km'])} from the reference point. It can lie across open water.",'',9)
    for entry in p['sections']:
        if entry['title'].startswith('Territory · '):
            units=[part for part in entry['text'].split('  /  ') if part!='Country']
            if units:add('Territory',' · '.join([entry['title'].split(' · ',1)[1]]+[part.replace(' · ',' ') for part in units]),'',16)
        if 'Economy-wide figures' in entry['title']:
            add('Territory economy',entry['title'].split(' · ')[0]+' · '+entry['text'],'',12)
    if water and n and not g and near:
        add('Field note',f"The atlas places this {p['tag'].lower()} near the {water}. The pin for {name} lies {d} to the {bearing}.",'',22)
    if n and not g and not story:add('Location',p['summary'],'',4)
    notes.sort(key=lambda a:-a[3])
    cls=p['tag']
    if cls in ('Island','Mapped island') and water:cls=water
    elif cls in ('Island','Mapped island') and g and g['area']<1:cls='Under 1 km²'
    if cls=='Mapped island':cls='Island'
    result=dict(number=f'P{serial:06d}' if serial else key,category=cls,
        notes=[dict(title=t,text=s,via=v) for t,s,v,_ in notes[:8]])
    if index:
        result.update(remote=index['remote'],size=index['size'])
        if metric:result.update(town=metric['town'],distance=metric['km'])
        opposite=c.execute('SELECT n.name,t.name country FROM names n LEFT JOIN territories t ON n.cc=t.cc WHERE n.id=?',(index['opposite'],)).fetchone()
        dest='n'+str(index['opposite'])
        place=', '.join(filter(None,(opposite['name'],opposite['country'])))
        message=f"The point directly opposite this marker lies {km(index['gap'])} from {place}, the closest individual island pin in the gazetteer."
        result['opposite']=dict(id=dest,name=opposite['name'],text=message)
        result['notes'].insert(1,dict(title='Across the planet',text=message,via='opposite'))
    p['card']=result
