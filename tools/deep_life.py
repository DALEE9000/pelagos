"""New evidence only for the two untouched categories in raw/deep/coverage.csv."""
from pathlib import Path
from datetime import date
import sys
import re
import json
import sqlite3
import gzip
from collections import Counter
import deep_life_fish as fish
import local_life as heritage
from local_life_labels import DEFINITIONS

base=Path(__file__).resolve().parents[1]
raw=base/'raw/deep_life'
heritage.SE.update({'Fartygs-/båtlämning':'the remains of a boat or ship',
                    'Område med fartygslämningar':'an area with ship remains'})
heritage.NO.update({'2042':'a shipwreck','2056':'part of a ship','2039':'a boat find'})
heritage.FI.update({'hylyt (puu)':'the wreck of a wooden vessel','hylyt (metalli)':'the wreck of a metal vessel'})
heritage.FI_GENERAL['alusten hylyt']='a shipwreck'

def near(region):
    path='us_public' if region=='us' else region+'_joined'
    with gzip.open(raw/(path+'.jsonl.gz'),'rt',encoding='utf8') as f:
        for line in f:yield json.loads(line)

def explanation(kind,site):
    if (kind,site.word) not in DEFINITIONS:return '',[]
    path,gloss=DEFINITIONS[kind,site.word]
    agency,url={
        'fi':('Finnish Heritage Agency · Archaeology guide','https://akp.nba.fi/wiki/'),
        'se':('Swedish National Heritage Board · Site types','https://app.raa.se/open/fornsok/lamningstyp/definition?id='),
        'no':('Store norske leksikon · '+site.word,'https://snl.no/'),
    }[kind]
    return ' '+gloss,[dict(name=agency,url=url+str(path))]

def nordic(kind):
    who,by=heritage.registries[kind]
    selected={}
    decoded={}
    for key,dm,bearing,on,row in near(kind):
        if key in selected and selected[key][0][:2]>(on,-int(dm//125)):continue
        if row[0] not in decoded:decoded[row[0]]=heritage.decode(kind,[None,*row])
        site=decoded[row[0]]
        if not site:continue
        # Prefer high-information entries where several sites are at roughly
        # the same distance. Do not imply global nearest-neighbour coverage.
        score=(on, -int(dm//125), site.weight, -dm)
        if key not in selected or selected[key][0]<score:selected[key]=(score,dm,bearing,site)
    for key,((on,*_),dm,bearing,site) in selected.items():
        position=fish.position(dm,bearing)
        label=site.label
        age=heritage.datephrase(site)
        name=f' under “{site.name}”' if site.name else ''
        if on>1:
            hook=f'{who} records {label} within the provisional OpenStreetMap outline.'
            intro=f'{who} lists {label}{name}{age}. The site falls within a provisional OpenStreetMap outline around this marker.'
        elif on:
            hook=f'{who} records {label} inside this island’s mapped shoreline{age}.'
            intro=f'{who} lists {label}{name}{age}. The recorded location falls inside the mapped shoreline.'
        else:
            hook=f'{who} maps {label} {position}.'
            if len(hook)<80:hook=f'{who} records the location of {label} {position}.'
            intro=f'{who} lists {label}{name}{age}. The recorded site lies {position}.'
        if site.town:intro+=f' The site is in {site.town} municipality.'
        gloss,extra=explanation(kind,site)
        if not gloss and site.word and not site.name:intro+=f' The register uses the term “{site.word}”.'
        text=intro+gloss
        title='Island heritage' if on else 'Heritage nearby'
        refs=[dict(name=f'{by} · {site.record}',url=site.link)]+extra
        if on>1:
            kind_of_link='relation' if on%2 else 'way'
            refs.append(dict(name='© OpenStreetMap contributors · ODbL',url=f'https://www.openstreetmap.org/{kind_of_link}/{on//2}'))
            title='Provisional heritage match'
        people=int(bool(heritage.people.search(label)))
        work=int(bool(heritage.work.search(label)))
        yield key,(dm,hook,title,text,refs,1,people,work,0,on,kind)

irish={
    'Promontory fort - coastal':'a coastal promontory fort',
    'Ringfort - rath':'a ringfort','Ringfort - cashel':'a stone ringfort',
    'Ritual site - holy well':'a holy well','Cross - High cross':'a high cross',
    'Cairn - clearance cairn':'a clearance cairn','House - indeterminate date':'an undated house',
    'House - medieval':'a medieval house','House - early medieval':'an early medieval house',
    'Castle - tower house':'a tower house','Kiln - kelp drying':'a kelp-drying kiln',
    'Weir - fish':'a fish weir','Kiln - lime':'a lime kiln','Mine - copper':'a copper mine',
    'Mill - corn':'a corn mill','Water mill - horizontal-wheeled':'a horizontal watermill',
    'Settlement deserted - medieval':'a deserted medieval settlement','Standing stone - pair':'a pair of standing stones',
    'Martello tower':'a Martello tower','Ogham stone':'an Ogham stone',
}
def ireland():
    selected={}
    for key,dm,bearing,on,row in near('ie'):
        record,term,location,county,url=row
        if re.search('redundant|unclassified|possible|non-arch|not[ ]+an|unidentified|unknown|uncertain',term,re.I):continue
        if term in ('Structure','Building','Architectural fragment','Designed landscape feature'):continue
        if (' - ' in term or '/' in term or '(' in term or len(term)>28) and term not in irish:continue
        if not url.startswith('https://heritagedata.maps.arcgis.com/'):continue
        if key not in selected or dm<selected[key][0]:selected[key]=(dm,bearing,row)
    for key,(dm,bearing,row) in selected.items():
        record,term,location,county,url=row
        label=irish.get(term,('an ' if term[0] in 'AEIOU' else 'a ')+term.lower())
        if term in ('Barracks','Earthworks'):label=term.lower()
        ref=record.rstrip('-')
        pos=fish.position(dm,bearing)
        hook=f'The Archaeological Survey of Ireland maps {label} {pos}.'
        if len(hook)<80:hook=hook.replace(' maps ',' records the location of ')
        text=f'In County {county.title()}, Irish survey record {ref} describes {label}. The recorded location lies {pos}.'
        refs=[dict(name='Irish National Monuments Service · '+ref,url=url)]
        yield key,(dm,hook,'Archaeology nearby',text,refs,1,int(bool(heritage.people.search(label))),int(bool(heritage.work.search(label))),0,0,'ie')

def scotland():
    selected={}
    for key,dm,bearing,on,row in near('gb'):
        score=(on,-int(dm//125),row[1].startswith('SM'),-dm)
        if key not in selected or score>selected[key][0]:selected[key]=(score,dm,bearing,row)
    for key,((on,*_),dm,bearing,(_,ref,name,since,category,area,url)) in selected.items():
        name=re.sub(r'\s*,\s*',', ',' '.join(name.split())).strip(' ,.')
        name=name.replace(';',',').replace(':',' –')
        when=date.fromisoformat(since)
        listed=ref.startswith('LB')
        kind='listed building' if listed else 'scheduled monument'
        pos='inside the mapped shoreline' if on else fish.position(dm,bearing)
        hook=f'Historic Environment Scotland maps a {kind} {pos}.'
        if len(name)<50:
            alt=f'“{name}” is part of a Scottish heritage designation {pos}.'
            if 80<=len(alt)<=155:hook=alt
        text=f'Historic Environment Scotland places “{name}” in {area}, {pos}.'
        text+=f' The {kind} record gives a designation date of {when.day} {when:%B %Y}.'
        title='Scottish heritage' if on else 'Scottish heritage nearby'
        refs=[dict(name='Historic Environment Scotland · '+ref,url=url)]
        yield key,(dm,hook,title,text,refs,1,0,0,0,on,'gb')

def usa():
    selected={}
    for key,dm,bearing,on,row in near('us'):
        if key not in selected or dm<selected[key][0]:selected[key]=(dm,bearing,row)
    for key,(dm,bearing,(pid,name,listed,kind,state,url)) in selected.items():
        if name.isupper():name=name.title()
        name=' '.join(name.split()).replace(';',',')
        when=date.fromisoformat(listed)
        pos=fish.position(dm,bearing)
        hook=f'The National Register places {name} {pos}.'
        if len(hook)>155 or len(hook)<80:
            hook=f'A historic {kind.lower()} {pos} joined the US National Register in {when.year}.'
        text=f'{name} joined the National Register of Historic Places on {when.day} {when:%B %Y}. The National Park Service maps this {kind.lower()} in {state.title()}, {pos}.'
        refs=[dict(name='US National Archives · '+pid,url=url),
              dict(name='National Park Service · National Register',url='https://irma.nps.gov/DataStore/Reference/Profile/2210280')]
        yield key,(dm,hook,'Historic listing nearby',text,refs,1,0,0,0,0,'us')

def add_fisheries(items):
    fdata=json.load(gzip.open(raw/'fish_joined.json.gz'))
    for key,rows in fdata.items():
        evidence=next(fish.make(rows),None)
        if not evidence:continue
        dm,hook,title,text,src=evidence
        code='aqua' if 'aquaculture' in title else 'fish'
        if key in items:
            hd,hh,ht,body,refs,_,people,_,_,inside,_=items[key]
            if inside:
                # Leave the strictly contained record independent of offshore evidence.
                continue
            title='Fishing and heritage nearby'
            items[key]=(min(hd,dm),hook,title,text+' '+body,src+refs,1,people,1,0,0,'no+'+code)
        else:items[key]=(dm,hook,title,text,src,0,0,1,0,0,code)

def main():
    from deep_life_spatial import candidates
    target={r['key'] for r in candidates()}
    items={}
    for region in ('no','fi','se'):items.update(nordic(region))
    items.update(ireland())
    items.update(usa())
    items.update(scotland())
    add_fisheries(items)
    assert set(items)<=target
    c=sqlite3.connect(base/'data/deep_life.sqlite')
    c.executescript('''BEGIN;
        DROP TABLE IF EXISTS life;
        CREATE TABLE life(place TEXT PRIMARY KEY, population INTEGER, year INTEGER, hook TEXT NOT NULL,
             title TEXT NOT NULL, text TEXT NOT NULL, sources TEXT NOT NULL, history INTEGER NOT NULL,
             people INTEGER NOT NULL, economy INTEGER NOT NULL, nature INTEGER NOT NULL,
             nearest_km REAL NOT NULL,scope TEXT NOT NULL,dataset TEXT NOT NULL) WITHOUT ROWID;
        ''')
    stats=Counter()
    for key,(dm,hook,title,text,refs,h,p,e,n,on,ds) in sorted(items.items()):
        assert refs and all(r['url'].startswith('https://') and r['name'] for r in refs),(key,refs)
        assert 0<=dm<=1500 and 80<=len(hook)<=155,(key,hook,dm)
        if not on:assert 'marker' in text and 'marker' in hook
        if on>1:assert 'provisional' in text and 'provisional' in hook
        stats[ds]+=1
        scope='on-island' if on==1 else 'provisional' if on>1 else 'nearby'
        c.execute('INSERT INTO life VALUES (?,NULL,NULL,?,?,?,?,?,?,?,?,?,?,?)',
                  (key,hook,title,text,json.dumps(refs,ensure_ascii=False),h,p,e,n,round(dm/1000,5),scope,ds))
    c.commit()
    c.execute('VACUUM')
    assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)
    print(stats)
    print(c.execute('SELECT count(*),sum(history),sum(people),sum(economy),sum(scope="on-island"),min(length(hook)),max(length(hook)),count(distinct text) FROM life').fetchone())

if __name__=='__main__':main()
