"""Index all atlas names and field notes. Run after building book_*.sqlite."""
import sqlite3,sys,random,os,re
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
os.environ['PELAGOS_BUILD']='1'
import server as app
from data import cards as notes
from tools import local_compile as regional
from tools import deep_compile as expedition

# These are browsing terms, not predictions of economic activity.
WORDS="""pearl diving|pearling|black pearls|copra|coconut oil|beekeeping|salt pans|sugar cane|sugarcane|sandalwood|vanilla|cocoa|spices|seaweed|cassava|quinoa|sweet potatoes|sago|breadfruit|rice fields|rice cultivation|taro|bananas|sugar plantations|coconut palms|coconuts|bananas|vineyards|wine|coffee|pineapples|cattle|sheep|whaling|tuna|lobster|crayfish|crab|salt production|phosphate|guano|ivory|seal hunting|sponge diving|gold mining|shipbuilding|fur trade|slave trade|sugar mills|rice|aquaculture|fisheries|fishermen|farming|agriculture|fishing|mining|timber|logging|scuba diving|diving|snorkeling|surfing|ecotourism|tourism|shipwrecks|shipwreck|pirates|mutiny|penal colony|leprosy|quarantine|nuclear tests|nuclear testing|naval base|submarines|cold war|world war ii|second world war|first world war|war of 1812|military base|piracy|shipwrecked|wrecks|lighthouses|lighthouse|castaways|explorers|expedition|trade routes|canoes|trading post|monastery|fortress|castle|temple|mosque|chapel|church|missionaries|plantation|slavery|colonization|settlers|archaeology|archaeological sites|archaeological site|artifacts|pottery|ruins|petroglyphs|tombs|bronze age|iron age|burial grounds|legends|mythology|festivals|poetry|music|dialect|language|humpback whales|blue whales|whales|dolphins|manta rays|sharks|sea lions|elephant seals|fur seals|seals|sea otters|sea turtles|hawksbill turtles|green turtles|turtles|iguanas|tortoises|kiwi|penguins|puffins|gannets|albatrosses|albatross|flamingos|herons|seabirds|sea birds|geese|bats|flying foxes|macaques|lemurs|reptiles|lizards|endemic species|endemic|wildlife refuge|bird sanctuary|breeding ground|mangroves|mangrove|rainforest|glaciers|glacier|icebergs|polar bears|walruses|lava flows|caldera|eruptions|eruption|volcanoes|volcano|crater|hot springs|tsunami|earthquake|cyclone|hurricane|waterfalls|caves|coral reefs|coral reef|coral atoll|barrier reef|lagoon|limestone|sand dunes|marine reserve|world heritage site|national park|nature reserve|protected area|conservation|research station|observatory|solar power|renewable energy|abandoned|evacuation|evacuated|uninhabited|volcanic|atoll|archipelago"""
ORDER={s:i for i,s in enumerate(WORDS.split('|'))}
TAG=re.compile(r'\b(?:'+WORDS+r')\b')
EXTRA_TOPICS={'n2089695':['history','people','economy'],'n2178465':['people','economy'],
 'n2186553':['nature'],'n4046132':['history','nature'],'n2963874':['people','history'],
 'n6137005':['history','people','economy'],'n160339':['nature'],'g120013':['history','nature'],
 'n2174873':['history'],'n1730331':['nature','economy'],'n3576939':['history','economy'],'n3879665':['history','people']}
def themes(text):
    items=sorted(set(TAG.findall(text.lower().replace('bee keeping','beekeeping'))),key=ORDER.get)
    titles={'world war ii':'World War II','second world war':'Second World War','first world war':'First World War',
       'bronze age':'Bronze Age','iron age':'Iron Age','cold war':'Cold War','world heritage site':'World Heritage Site'}
    return [titles.get(term,term.capitalize()) for i,term in enumerate(items) if not any(term in t for t in items[:i])][:4]

def read(c,sql,k):return {r[k]:dict(r) for r in c.execute(sql)}
def cards(b):
    c=app.db()
    b.executescript('''
    DROP TABLE IF EXISTS cards;
    CREATE TABLE cards(number INTEGER PRIMARY KEY,pin INTEGER UNIQUE,remote INTEGER,size INTEGER,opposite INTEGER,gap REAL);
    ''')
    # These pin numbers are persistent identifiers in this edition. Color bars
    # compare like metrics only, calculated across the whole survey.
    pins={shape if shape is not None else gid+1000000000:number for number,gid,shape in c.execute('SELECT id,gid,shape FROM pins')}
    sizes={sid:score for sid,score in c.execute('SELECT id,round(100*percent_rank() OVER (ORDER BY area)) FROM island_meta')}
    import numpy as np
    from scipy.spatial import cKDTree
    def sphere(data):
        lat,lon=np.radians(np.array(data)).T
        return np.column_stack((np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)))
    # Use the coordinates of the displayed marker, including editorial pins.
    positions={sid:(lat,lon) for sid,lat,lon in c.execute('SELECT id,lat,lon FROM island_meta')}
    name_points={}
    for gid,lat,lon,code,shape in c.execute('SELECT n.id,n.lat,n.lon,n.code,l.shape FROM names n LEFT JOIN links l ON n.id=l.gid'):
        positions[shape if shape is not None else 1000000000+gid]=(lat,lon)
        if code not in ('ISLX','ISLS') and gid not in app.matched and shape not in app.EDITORIAL_IDS:
            name_points[gid]=(lat,lon)
    for key,gid in app.featured.items():
        p=app.stories[key]
        positions[p.get('shapeId',1000000000+gid)]=(p['lat'],p['lon'])
        if p['kind']=='island':name_points[gid]=(p['lat'],p['lon'])
    tree=cKDTree(sphere(list(name_points.values())))
    targets=np.array(list(name_points))
    scores=dict(c.execute('SELECT pin,round(100*percent_rank() OVER (ORDER BY km)) FROM ranges'))
    ids=list(pins)
    ds,ix=tree.query(-sphere([positions[pin] for pin in ids]),workers=4)
    gap=np.round(12742.018*np.arcsin(ds/2),3)
    b.executemany('INSERT INTO cards VALUES(?,?,?,?,?,?)',((pins[pin],pin,scores[pin],sizes.get(pin),int(targets[i]),float(k)) for pin,i,k in zip(ids,ix,gap)))
    c.close()
def build():
    c=app.db()
    local,geometries=regional.load()
    discoveries=expedition.load()
    print(len(local),'regional keys',flush=True)
    text=read(c,'SELECT * FROM articles','gid')
    geometry_text=read(c,'SELECT * FROM shape_articles','shape')
    field=read(c,'SELECT * FROM voyage','gid')
    pics=read(c,'SELECT gid,image FROM media','gid')
    shape_pics=dict(c.execute('SELECT s.shape,a.gid FROM shape_articles s JOIN articles a ON s.page=a.page'))
    sites=set(s[0] for s in c.execute('SELECT DISTINCT shape FROM site_counts'))
    science=set(s[0] for s in c.execute('SELECT shape FROM glacial UNION SELECT shape FROM energy'))
    ocean=dict(c.execute('SELECT shape,water FROM shape_seas'))
    waters=dict(c.execute('SELECT gid,water FROM seas'))
    labels=read(c,'SELECT m.* FROM island_meta m LEFT JOIN links l ON l.shape=m.id WHERE l.shape IS NOT NULL OR m.name IS NOT NULL','id')
    link=dict(c.execute('SELECT gid,shape FROM links'))
    rng=random.Random(732)
    rows=[]
    def collect(p,n=None):
        key=p['id']
        sid=p.get('shapeId')
        story=app.stories.get(key)
        gid=n and n['id']
        media=pics.get(app.factbook.MEDIA_LINKS.get(key,gid or shape_pics.get(sid)),{})
        image=p.get('image') or media.get('image')
        a=text.get(gid,{}) if n else geometry_text.get(sid,{})
        v=field.get(gid,{})
        area=p.get('area')
        country=p['country']
        loc=p['region'] or ocean.get(sid) or waters.get(gid) or ''
        prose=' '.join(filter(None,[a.get(k) for k in ('title','lead','history','people','economy','nature')]+[v.get('excerpt')]))
        dispatch=app.factbook.DISPATCHES.get(key)
        if dispatch:prose+=' '+dispatch['title']+' '+dispatch['text']
        if key in notes.PHOTOS:prose+=' '+notes.PHOTOS[key]
        if story:prose+=' '+story['summary']+' '+' '.join(r['text'] for r in story['sections'])
        d=local.get(key,{})
        previous=bool(prose.strip())
        additions,new_topics,english,more,new_image=regional.index(d,previous,image)
        fieldwork=discoveries.get(key,{})
        if fieldwork.get('article'):
            additions=tuple(1 if i==2 else 0 if i==6 else v for i,v in enumerate(additions))
        fieldflags,topics2,paragraph,terms=expedition.describe(fieldwork)
        image=image or new_image or fieldwork.get('media',{}).get('image')
        new_topics.extend(topics2)
        prose+=' '+paragraph
        more+=' '+terms
        prose+=' '+english
        tags=themes(prose) if prose.strip() else []
        topics=[t for t in ('history','people','economy','nature') if a.get(t) or t in EXTRA_TOPICS.get(key,()) or t in new_topics]
        rich=previous or bool(additions[1]) or bool(fieldflags[6])
        sight=p['kind']=='ocean'
        # Make the opening pages varied, readable and easy to explore offline.
        quality=(230*rich+6*len(topics)+4*('economy' in topics)+8*sum(fieldflags[:2])+2*sum(fieldflags[3:])
            +17*('life' in d)+5*('article' in d)+6*bool(d.get('uses'))+4*bool(d.get('registers'))
            +min(6,d.get('stub',{}).get('score',0))
            +14*bool(image)+8*bool(v)+10*bool(image and image.startswith('/'))
            +4*(sid in sites)+3*(sid in science)+7*bool(area and .01<area<350)
            -12*bool(story)+23*bool(dispatch)+17*(key in notes.PHOTOS)+rng.uniform(0,9))
        flags=(int(rich),*(int(k in topics) for k in ('history','people','economy','nature')),
               int(bool(image)),int(bool(story or dispatch)),int(sight),int(sid in sites),int(sid in science),int(bool(v)))
        extra=' '.join(filter(None,[(n['aliases'] if n else ''),n and n['ascii'],n and n['admin'],
                    ' '.join(story['aliases']) if story else '',p.get('tag'),prose,' '.join(tags),more]))
        rows.append((quality,(key,p['name'],country,loc,p['kind'],image,*flags,*additions,*fieldflags,'|'.join(tags)),extra))
    editorial=set()
    for n in c.execute('SELECT * FROM names'):
        gid=n['id']
        story=app.matched.get(gid)
        sid=app.EDITORIAL_SHAPES.get(story,link.get(gid))
        if sid in app.EDITORIAL_IDS and not story:continue
        p=app.item(n,labels.get(sid),story)
        collect(p,n)
        if story:editorial.add(story)
    linked=set(link.values())|set(app.EDITORIAL_IDS)
    for sid,row in labels.items():
        if sid not in linked and row['name']:collect(app.item(g=row))
    for k,p in app.stories.items():
        if k not in editorial:collect(p)
    c.close()
    print(len(rows),'entries',flush=True)
    rows.sort(reverse=True,key=lambda r:r[0])
    # Interleave territories in the high-scoring results.
    seen=Counter()
    def score(r):
        country=r[1][2]
        penalty=min(seen[country]*6,36)
        seen[country]+=1
        return r[0]-penalty
    rows.sort(reverse=True,key=score)
    out=root/'data/factbook.sqlite'
    tmp=out.with_suffix('.building')
    b=sqlite3.connect(tmp)
    b.executescript('''
    PRAGMA journal_mode=OFF;
    PRAGMA synchronous=OFF;
    PRAGMA temp_store=MEMORY;
    DROP TABLE IF EXISTS entries;
    DROP TABLE IF EXISTS library;
    DROP TABLE IF EXISTS totals;
    CREATE TABLE entries(rank INTEGER PRIMARY KEY,key TEXT UNIQUE,name TEXT,country TEXT,region TEXT,
      kind TEXT,image TEXT,rich INT,history INT,people INT,economy INT,nature INT,photos INT,
      picks INT,sights INT,places INT,research INT,voyage INT,
      fresh INT,accounts INT,languages INT,census INT,landuse INT,naming INT,gazette INT,shore INT,newphotos INT,archives INT,status INT,
      fieldwork INT,islanddata INT,vicinity INT,photos2 INT,documents INT,trades INT,reports INT,charts INT,nordic INT,services INT,tags TEXT);
    CREATE TABLE totals(topic TEXT PRIMARY KEY, amount INTEGER);
    CREATE VIRTUAL TABLE library USING fts5(name,body,content='',tokenize='unicode61 remove_diacritics 2');
    ''')
    b.executemany('INSERT INTO entries VALUES(null,'+','.join('?'*len(rows[0][1]))+')',(r for _,r,_ in rows))
    b.executemany('INSERT INTO library(rowid,name,body) VALUES(?,?,?)',((i,r[1],' '.join((r[2] or '',r[3] or '',extra))) for i,(_,r,extra) in enumerate(rows,1)))
    b.execute("INSERT INTO library(library) VALUES('optimize')")
    for topic in ('rich','history','people','economy','nature','photos','picks','sights','places','research','voyage','all',*regional.TOPICS,*expedition.TOPICS):
        pred=topic+'=1' if topic!='all' else 'sights=0'
        b.execute(f'CREATE INDEX sorted_{topic} ON entries(rank) WHERE '+pred)
        b.execute('INSERT INTO totals SELECT ?,count(*) FROM entries WHERE '+pred,(topic,))
    del rows
    regional.store(b,local,geometries)
    b.execute('ATTACH ? AS additions',(str(root/'data/expedition.sqlite'),))
    b.executescript('DROP TABLE IF EXISTS main.discoveries;CREATE TABLE main.discoveries(key TEXT PRIMARY KEY,record BLOB) WITHOUT ROWID;INSERT INTO main.discoveries SELECT * FROM additions.discoveries;')
    b.executemany('INSERT OR REPLACE INTO editions VALUES(?,?,?)',((k,d['article']['lang'],d['article']['score']) for k,d in discoveries.items() if 'article' in d))
    del local,geometries
    cards(b)
    b.commit()
    assert b.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    print(dict(b.execute('SELECT * FROM totals')))
    print(list(b.execute('SELECT key,name,country FROM entries LIMIT 15')))
    b.close()
    tmp.replace(out)
if __name__=='__main__':build()
