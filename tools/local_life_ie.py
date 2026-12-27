"""Irish census series linked by reviewed table codes and county."""
import json
from pathlib import Path
from collections import defaultdict
import re

raw=Path(__file__).resolve().parents[1]/'raw/local_life'
# CSO F1019 island code -> GeoNames or secondary atlas name ID, CNA35 code.
# Where CNA35 lists several electoral divisions, take an explicit island total
# only. Do not patch historical totals by adding rows.
links={
 '0001':(2967084,None),'0002':(2967082,105600),'0003':(2964964,101600),
 '0006':(2966948,101700),'0007':(-2987177,None),'0009':(2966273,100300),
 '0010':(2965846,None),'0011':(2965702,105000),'0012':(2965473,106000),
 '0013':(2965456,100400),'0014':(-28232474,106100),'0016':(10793998,106200),
 '0018':(3307549,None),'0019':(2964835,107100),'0021':(2964461,100500),
 '0024':(-96378882,103300),'0025':(2964224,None),'0026':(2963972,101900),
 '0027':(2963930,103400),'0028':(3294952,105100),'0029':(2963800,100600),
 '0030':(3286719,None),'0031':(2963734,100700),'0032':(-3776775,100800),
 '0035':(2963664,106300),'0036':(2963662,102000),'0038':(2963642,None),
 '0039':(2963632,104000),'0040':(2961646,102300),'0041':(2963626,103100),
 '0042':(2963622,104100),'0043':(2963651,103900),'0045':(2963613,104200),
 '0046':(2963666,100900),'0047':(2963663,103800),'0048':(-28232476,106400),
 '0049':(2963636,None),'0050':(2963633,106600),'0051':(2965240,107200),
 '0052':(3315634,106700),'0053':(3230742,101000),'0054':(-6034042,None),
 '0055':(2963611,106800),'0056':(2963039,102800),'0057':(-2067687,104400),
 '0058':(2962960,104500),'0059':(2962836,101100),'0060':(2962337,104600),
 '0062':(2962213,None),'0063':(3307525,102400),'0065':(2962099,102600),
 '0066':(2962159,104700),'0067':(2961820,101200),'0070':(2961678,105200),
 '0071':(2961599,None),'0073':(2961495,101300),'0074':(3230099,105300),
 '0077':(2961133,102500),'0078':(2961060,None),'0079':(2961020,105400),
 '0080':(2960959,101500),'0081':(2964439,None),'0083':(2963582,107000),
 '00385':(2963629,102250),'00545':(2963612,104300),
}

def table(file):
    j=json.loads((raw/(file+'.json')).read_text('utf8'))
    dates=j['dimension']['TLIST(A1)']['category']['index']
    field=next(k for k in j['id'] if k.startswith('C02797'))
    labels=j['dimension'][field]['category']
    output={}
    for index,key in enumerate(labels['index']):
        series={}
        for position,year in enumerate(dates):
            offset=0
            for dim,n in zip(j['id'],j['size']):
                at={field:index,'TLIST(A1)':position}.get(dim,0)
                if dim=='C02199V02655':assert j['dimension'][dim]['category']['index'][at]=='-'
                offset=offset*n+at
            value=j['value'][offset]
            if value is not None:series[int(year)]=int(value)
        output[key]=(labels['label'][key],series)
    return output

def agency(code):
    return {'name':f'Central Statistics Office Ireland · {code}', 'url':f'https://data.cso.ie/table/{code}'}

interesting=['kelp','signal tower','ogham','souterrain','booley','mill','lighthouse','kiln','clochan',
             'promontory fort','martello','tower house','fort','medieval','abbey','midden','standing stone',
             'settlement','church','hut','field','chapel','cross','cairn','house','monastery','pier','well','ringfort']

def score(s):
    return next((i for i,k in enumerate(interesting) if k in s[1].lower()),len(interesting)),s[0]

def make(c):
    latest,previous=table('F1019'),table('ie')
    byisle=defaultdict(list)
    for line in (raw/'ie.jsonl').read_text('utf8').splitlines():
        shape,r,kind,town,county,url=json.loads(line)
        if not kind or re.search('redundant|unclassified|possible|non-arch|not[ ]+an|unidentified',kind,re.I):continue
        if not url.startswith('https://heritagedata.maps.arcgis.com/'):continue
        gid=c.execute('SELECT gid FROM links WHERE shape=?',(shape,)).fetchone()
        key='n'+str(gid[0]) if gid else 'g'+str(shape)
        byisle[key].append((r,kind,town,county,url))
    census={'n'+str(g):(k,v) for k,(g,v) in links.items()}
    for key in sorted(set(byisle)|set(census)):
        src=[]
        text=[]
        hook=None
        pop=year=None
        hasold=people=jobs=False
        if key in census:
            recent,old=census[key]
            title,series=latest[recent]
            name=title.split(',')[0].split(' (')[0]
            assert set(series)=={2011,2016,2022}
            pop=series[2022]
            year=2022
            people=True
            src.append(agency('F1019'))
            start=2011
            if old:
                _,earlier=previous[str(old)]
                if earlier.get(1841) and earlier.get(2011)==series[2011]:
                    series.update(earlier)
                    start=1841
                    hasold=True
                    src.append(agency('CNA35'))
            start_count=f'{series[start]:,} '+('person' if series[start]==1 else 'people') if series[start] else 'no people'
            hook=f'Ireland’s census counted {start_count} on {name} in {start}. The 2022 census count was {pop:,}.'
            if series[start]==pop:
                hook=f'The Irish census recorded {start_count} on {name} in both {start} and 2022. The 2016 count was {series[2016]:,}.'
            if start==1841:
                text.append(f'In 1841, the census counted {series[start]:,} people on {name}.')
            text.append(f'Irish census counts for {name} were {series[2011]:,} in 2011, {series[2016]:,} in 2016 and {pop:,} in 2022.')
        examples=[]
        for row in sorted(byisle.get(key,[]),key=score):
            if any(r[1]==row[1] for r in examples):continue
            examples.append(row)
            if len(examples)==3:break
        if examples:
            labels=[]
            for r,kind,town,county,url in examples:
                src.append(dict(name='Irish National Monuments Service · '+r.rstrip('-'),url=url))
                label={'Clochan':'a clochan','Kiln - kelp drying':'a kelp-drying kiln','Promontory fort - coastal':'a coastal promontory fort',
                    'House - early medieval':'an early medieval house','House - medieval':'a medieval house','House - indeterminate date':'an undated house',
                    'Ritual site - holy well':'a holy well','Ogham stone':'an ogham stone','Booley hut':'a booley hut','Field system':'a field system',
                    'Martello tower':'a Martello tower','Ringfort - rath':'a ringfort','Ringfort - cashel':'a stone ringfort'}.get(kind)
                if not label:label={
                    'Enclosure - large enclosure':'a large enclosure','Castle - tower house':'a tower house',
                    'Pier/Jetty':'a pier or jetty','Religious house - Augustinian canons':'a house of Augustinian canons',
                    'Kiln - lime':'a lime kiln','Water mill - horizontal-wheeled':'a horizontal-wheel watermill',
                    'Settlement deserted - medieval':'a deserted medieval settlement','House - 18th/19th century':'an 18th- or 19th-century house',
                    'Cross - High cross':'a high cross','Designed landscape - belvedere':'a belvedere',
                    'House - fortified house':'a fortified house','Barracks':'barracks'
                }.get(kind,('an ' if kind[0] in 'AEIOU' else 'a ')+kind.lower())
                labels.append(label)
                if re.search('hut|settlement|house|habitation|church',kind,re.I):people=True
                if re.search('kelp|kiln|mill|mine|fishing|smithy|field system',kind,re.I):jobs=True
            joined=', '.join(labels[:-1])+' and '+labels[-1] if len(labels)>1 else labels[0]
            text.append(f'The Archaeological Survey of Ireland records {joined} on the mapped island.')
            if not hook:
                hook=f'In County {examples[0][3].title()}, the Archaeological Survey of Ireland maps {labels[0]} on this island.'
                if len(hook)>155:hook=f'Ireland’s archaeological survey records {labels[0]} on the mapped island.'
                if len(examples)==1:text.append(f'The survey lists the site in County {examples[0][3].title()} under reference {examples[0][0].rstrip("-")}.')
        if len(hook)<80:hook=hook.replace(' on this island.', ' within the mapped outline of this island.')
        heading='Population and heritage' if examples and year else ('Census history' if year else 'Island archaeology')
        yield key,pop,year,hook,heading,' '.join(text),src,int(hasold or bool(examples)),int(people),int(jobs),0
