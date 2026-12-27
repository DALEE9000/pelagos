"""Build the editorial table from census and heritage data. See data/local_life.md."""
from pathlib import Path
import json
import re
import sqlite3
import sys
from collections import defaultdict,Counter
from dataclasses import dataclass

base=Path(__file__).resolve().parents[1]
raw=base/'raw/local_life'
sys.path.insert(0,str(raw/'lib'))
sys.path.insert(0,str(base))
from local_life_mv import census
from local_life_ie import make as ireland
from local_life_labels import NO,FI,FI_GENERAL,SE,NO_DATE,FI_DATE,DEFINITIONS
import server

def codes(key):
    return {row['codevalue']:row['label'] for row in json.loads((raw/f'code{key}.json').read_text('utf8'))['containeditems']}

no_labels=codes('enkeltminneart')
no_date_labels=codes('datering')
NO.update({'10121':'a lighthouse','10027':'a lighthouse garden'})
FI.update({'kaskiröykkiöt':'a slash-and-burn farming cairn','kiukaat':'a stove'})
registries={
    'no':('Norway’s heritage register','Riksantikvaren · NLOD 1.0'),
    'fi':('Finland’s heritage register','Finnish Heritage Agency · CC BY 4.0'),
    'se':('Sweden’s heritage register','Swedish National Heritage Board · CC0'),
}
work=re.compile(r'kiln|lime|coal|industrial|factory|timber|mine\b|mining|workshop|fishing|trap|bird hunting|smith|farm|field|cultivat|quarry|production|milling|a mill|peat|nets|farming|pasture|cowshed|tenant|rendering|forestry|brick|bakery|industry|smelting|boat(yard|house)')
people=re.compile(r'hut|home|house |habitation|settlement|hearth|farm|village|dwelling|camp|housing|school|tent\b|cabin|cooking|school|church|chapel')
rare=re.compile(r'labyrinth|fish|turf hut|rose|rune|rock carv|rendering|fox trap|hearth|boat|navigati|quarry|net|artillery|trap|trench|peat|kiln|oven|compass|stone-lined|lighthouse|farm mound|tomb|tenant|cooking|sauna|gun |charcoal|pasture|hillfort|abbey|reindeer')
generic={'an isolated archaeological find','an archaeological findspot','an activity area','a stone structure','a building footprint','a pit','a main building','an archaeological layer','a mound','a stone setting','a feature associated with travel'}

@dataclass(frozen=True)
class Site:
    record:str
    label:str
    word:str
    name:str
    when:str
    probable:bool
    link:str
    town:str=''
    @property
    def weight(self):
        return (6*bool(self.when)+5*bool(rare.search(self.label))+3*bool(work.search(self.label))
                +2*bool(people.search(self.label))+bool(self.name)-6*(self.label in generic))

def clean(name):
    if not name or len(name)>50 or re.search(r'[/<>!?\r\n]|\d{5}',name): return ''
    if re.fullmatch(r'(?i)(ukjent|lok|uten navn|tuft|ingen|ufullstendig|[\W\d]+)([. \d]*)',name):return ''
    return ' '.join(name.strip(' .').split())

def decode(kind,row):
    shape,record,*v=row
    if kind=='no':
        name,code,fn,date,confidence,url,protection,category=v
        label=NO.get(code)
        if not label or code not in no_labels:return
        word=no_labels[code]
        when=''
        if confidence in ('1','2') and date:
            dc=int(date)
            when=NO_DATE.get(dc,'')
            period=no_date_labels.get(str(dc),'')
            if not when and re.fullmatch(r'\d{4}-\d{4}',period):when=period.replace('-','–')
        name=clean(name)
        if name.casefold()==word.casefold() or re.search(r'(?i)\b(veg|gata|gate|vei|veien|gaten)\s+\d',name):name=''
        return Site(record,label,word,name,when,confidence=='2',url)
    if kind=='fi':
        name,group,sub,period,url=v
        word=sub if sub in FI else group
        label=FI.get(sub) or FI_GENERAL.get(group)
        if not label:return
        return Site(str(record),label,word,clean(name),FI_DATE.get(period,''),False,url)
    word,name,url,town=v
    if word in SE:return Site(record,SE[word],word,clean(name),'',False,url,town)

def datephrase(s):
    if not s.when:return ''
    return (', probably ' if s.probable else ', ')+('dating to ' if not s.when.startswith(('before','after')) else '')+s.when

def describe(kind,sites,osm):
    who,by=registries[kind]
    selected=[]
    for candidate in sorted(sites,key=lambda s:(-s.weight,s.record)):
        if any(s.label==candidate.label for s in selected):continue
        selected.append(candidate)
        if len(selected)==3:break
    first=selected[0]
    if osm:
        target='relation' if osm%2 else 'way'
        osm_source={'name':'© OpenStreetMap contributors · ODbL','url':f'https://www.openstreetmap.org/{target}/{osm//2}'}
    examples=[dict(name=f'{by} · {s.record}',url=s.link) for i,s in enumerate(selected) if s.link not in [x.link for x in selected[:i]]]
    if osm:examples.append(osm_source)
    labels=[s.label for s in selected]
    combined=' and '.join(labels[:2])
    if len(selected)>1 and not first.when:
        hook=f'{who} maps {combined} on this island.'
    elif first.name and not osm:
        hook=f'{who} lists {first.label} under “{first.name}”{datephrase(first)}.'
    else:
        hook=f'{who} records {first.label} here{datephrase(first)}.'
    if first.town and len(hook)<80:hook=f'In {first.town} municipality, {who} records {first.label} on this island.'
    if len(hook)<80:hook=f'{who} classifies a site on this island as {first.label} (“{first.word}”){datephrase(first)}.'
    if len(hook)>155:
        hook=f'{who} records {first.label} here{datephrase(first)}.'
    if osm:
        hook=f'{who} maps {first.label} here, according to the OpenStreetMap outline around the atlas marker.'
        if len(first.name)<25 and first.name:
            short=f'The Finnish site “{first.name}” is {first.label}, here according to the OpenStreetMap outline around the atlas marker.'
            if len(short)<=155:hook=short
    title='Traces of island life'
    if work.search(first.label):title='Traces of island work'
    elif first.when:title='The island through time'
    elif first.town:title=f'Heritage in {first.town}'
    if osm:title='Heritage · provisional outline'
    if first.name:
        text=f'The entry for “{first.name}” describes {first.label}'
    else:
        text=f'{who} identifies {first.label} on this island'
    text+=datephrase(first)+'.'
    if first.town and first.town not in title:text+=f' The site is in {first.town} municipality.'
    if (kind,first.word) in DEFINITIONS:
        path,gloss=DEFINITIONS[kind,first.word]
        agency,url={
            'fi':('Finnish Heritage Agency · Archaeology guide','https://akp.nba.fi/wiki/'),
            'se':('Swedish National Heritage Board · Site types','https://app.raa.se/open/fornsok/lamningstyp/definition?id='),
            'no':('Store norske leksikon · '+first.word,'https://snl.no/'),
        }[kind]
        examples.append(dict(name=agency,url=url+str(path)))
        text+=' '+gloss
    elif len(selected)==1:
        text+=f' The local term in the register is “{first.word}”.'
    if len(selected)>1:
        text+=' Other entries here describe '+ ' and '.join(labels[1:])+'.'
    if len(sites)>1:
        text+=f' In all, {len(sites):,} records matched the mapped island.'
    if osm:text+=' This site falls here according to the OpenStreetMap outline around the atlas marker. The match is provisional.'
    return hook,title,text,examples,int(any(people.search(l) for l in labels)),int(any(work.search(l) for l in labels))

def heritage(c,path):
    inland=path=='inland'
    kind='fi' if inland else path
    byisle=defaultdict(list)
    if inland:
        osmids=dict(sqlite3.connect((base/'raw/local/finland_join.db').as_uri()+'?mode=ro',uri=True).execute('select place,osm from outlines'))
    for line in (raw/f'{path}.jsonl').read_text('utf8').splitlines():
        row=json.loads(line)
        if (site:=decode(kind,row)):byisle[row[0]].append(site)
    for sid,sites in sorted(byisle.items()):
        if inland:
            key='n'+str(sid)
            osm=osmids[key]
        else:
            gid=c.execute("SELECT gid FROM links WHERE shape=?",(sid,)).fetchone()
            key=('n'+str(gid[0])) if gid else ('g'+str(sid))
            osm=None
        hook,title,text,sources,peopleflag,workflag=describe(kind,sites,osm)
        yield (key,None,None,hook,title,text,sources,1,peopleflag,workflag,0)

def main():
    out=sqlite3.connect(base/'data/local_life.sqlite')
    c=server.db()
    out.executescript('''
    BEGIN;
    DROP TABLE IF EXISTS life;
    CREATE TABLE life(place TEXT PRIMARY KEY, population INTEGER, year INTEGER,
       hook TEXT NOT NULL,title TEXT NOT NULL,text TEXT NOT NULL,sources TEXT NOT NULL,
       history INTEGER NOT NULL, people INTEGER NOT NULL,economy INTEGER NOT NULL,nature INTEGER NOT NULL)
       WITHOUT ROWID;
    ''')
    for country in ('mv','no','fi','se','inland','ie'):
        rows=census(c) if country=='mv' else ireland(c) if country=='ie' else heritage(c,country)
        stats=Counter()
        for key,pop,year,hook,title,text,sources,h,p,e,n in rows:
            _,_,story=server.records(c,key)
            if story:key=story
            assert len(hook)<=155,(key,hook)
            assert sources and all(v['url'].startswith('https://') for v in sources)
            out.execute('INSERT INTO life VALUES (?,?,?,?,?,?,?,?,?,?,?)',(key,pop,year,hook,title,text,json.dumps(sources,ensure_ascii=False),h,p,e,n))
            stats['total']+=1
            stats['people']+=p
            stats['work']+=e
        print(country,dict(stats))
    out.commit()
    out.execute('VACUUM')
    assert out.execute('PRAGMA integrity_check').fetchone()==('ok',)
    print(out.execute('SELECT count(*),sum(history),sum(people),sum(economy),count(population) FROM life').fetchone())

if __name__=='__main__':main()
