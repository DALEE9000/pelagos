"""Load local CC BY/CC0 research data and CC BY-SA Wikivoyage extracts. Run from project root."""
from pathlib import Path
import sys, csv, gzip, math, sqlite3, bz2, re, html, unicodedata
from urllib.parse import unquote, quote
from xml.etree import ElementTree
from collections import defaultdict
sys.path[:0]=['raw/book/lib','raw/geo/lib']
import shapely, mwparserfromhell
base=Path('raw/book')
conn=sqlite3.connect('data/book_research.sqlite')
geo=sqlite3.connect('file:data/geo.sqlite?mode=ro',uri=True)
def science():
    conn.executescript('''
    DROP TABLE IF EXISTS energy;
    CREATE TABLE energy(shape INTEGER PRIMARY KEY,pop INTEGER,urban REAL,kwh REAL);
    DROP TABLE IF EXISTS glacial;
    CREATE TABLE glacial(shape INTEGER PRIMARY KEY,mainland REAL,connected INTEGER,study_id INTEGER,offset REAL);
    ''')
    for r in csv.DictReader(open(base/'df_total.csv',encoding='utf-8-sig')):
        id=int(r['ALL_Uniq'])
        m=geo.execute('SELECT area FROM island_meta WHERE id=?',(id,)).fetchone()
        if not m or abs(m[0]/float(r['IslandArea'])-1)>.01:continue
        u=float(r['urban_area_rel'] or 'nan')
        k=float(r['ec_2019'] or 'nan')
        conn.execute('INSERT INTO energy VALUES(?,?,?,?)',(id,int(r['Population']),u if 0<u<=100 else None,k if k>0 else None))
    print('Energy',conn.execute('select count(*) from energy').fetchone(),flush=True)
    conn.commit()
    found=defaultdict(list)
    for r in csv.DictReader(open(base/'clim.csv',encoding='latin-1')):
        if r['GMMC'] not in ('0','1') or r['Dist']=='NA':continue
        x,y,a=[float(r[t]) for t in ('Long','Lat','Area')]
        # GADM centroids can be at sea. Require a unique similar-area outline
        # with a nearby centroid and a bounding box that includes the centroid.
        cos=math.cos(math.radians(y))
        possible=[]
        for sid,area in geo.execute('''SELECT m.id,m.area FROM idx r CROSS JOIN island_meta m ON m.id=r.id
        WHERE west<=? AND east>=? AND south<=? AND north>=? AND m.area BETWEEN ? AND ?''',(x+.001,x-.001,y+.001,y-.001,a*.8,a*1.25)):
            blob=geo.execute('SELECT coalesce(preview,geometry) FROM shapes WHERE id=?',(sid,)).fetchone()[0]
            center=shapely.from_geojson(gzip.decompress(blob)).centroid
            d=111.2*math.hypot((center.x-x)*cos,center.y-y)
            if d<min(10,.14+.09*math.sqrt(a)):possible.append((sid,d))
        if len(possible)==1:
            sid,d=possible[0]
            found[sid].append((sid,float(r['Dist']),int(r['GMMC']),int(r['ID']),round(d,3)))
    conn.executemany('INSERT INTO glacial VALUES(?,?,?,?,?)',(v[0] for v in found.values() if len(v)==1))
    conn.commit()
    print('Ice age',conn.execute('select count(*) from glacial').fetchone(),flush=True)

def norm(s):
    s=unquote(s or '').replace('_',' ').lower().split(' (')[0].split(',')[0]
    s=re.sub(r'\s+(?:island|atoll)$','',s)
    return ''.join(a for a in unicodedata.normalize('NFKD',s) if a.isalnum())
def clean(para):
    if len(para)<90 or para.lstrip().startswith(('{','*','!',':','|','#',';','<')):return ''
    code=mwparserfromhell.parse(para)
    for w in code.filter_wikilinks():
        if re.match(r'(?i)(file|image|category):',str(w.title)): code.remove(w)
    for t in code.filter_tags():
        if str(t.tag).lower() in ('ref','gallery') and code.contains(t): code.remove(t)
    for w in code.filter_wikilinks():
        if not w.text and code.contains(w):w.text=str(w.title).split('#')[0]
    line=' '.join(html.unescape(code.strip_code()).split())
    if len(line)<85 or re.search(r'[\[\]{}|<>@]|https?:|(?:\b(?:you|your|we|us|visit|visitors|should|travellers?|travelers?|tourists?|see also|advice|safety|warning|warningbox|currently)\b)|\s[,\.]|\(\s*\)',line,re.I):return ''
    parts=re.split(r'(?<=[.!?]) +(?=[A-Z])',line)
    text=''
    for part in parts:
        if len(part)+len(text)>860:break
        text=(text+' '+part).strip()
    return text if len(text)>=85 and text[-1] in '.?!”' else ''
def voyage():
    conn.executescript('DROP TABLE IF EXISTS voyage; CREATE TABLE voyage(gid INTEGER PRIMARY KEY,title TEXT,url TEXT,kind TEXT,excerpt TEXT);')
    names=defaultdict(list)
    for gid,name,wiki,x,y,area in sqlite3.connect('file:data/names2.sqlite?mode=ro',uri=True).execute('SELECT id,name,wiki,lon,lat,area_km2 FROM names'):
        for k in {norm(name),norm((wiki or '').split('/wiki/')[-1])}:
            if k:names[k].append((gid,x,y,area))
    n=0
    for _,page in ElementTree.iterparse(bz2.open(base/'voyage.xml.bz2','rb'),events=['end']):
        if not page.tag.endswith('}page'):continue
        title=page.findtext('{*}title')
        key=norm(title)
        if key in names and page.findtext('{*}ns')=='0' and page.find('{*}redirect') is None:
            rev=page.findtext('{*}revision/{*}id')
            raw=page.findtext('{*}revision/{*}text') or ''
            pos=re.search(r'(?i)\{\{geo\s*\|\s*(-?[\d.]+)\s*\|\s*(-?[\d.]+)',raw)
            if pos and re.search(r'(?i)\b(?:islands?|atoll|isle|archipelago|islet)\b',raw[:1700]):
                try:lat,lon=map(float,pos.groups())
                except ValueError:continue
                matches=[]
                for gid,x,y,area in names[key]:
                    km=111.2*math.hypot((lon-x)*math.cos(math.radians(y)),lat-y)
                    if km<=min(35,6+math.sqrt(area or 0)*.45):matches.append(gid)
                if len(matches)==1:
                    gid=matches[0]
                    # Manual review excluded a namesake town, a lost area unit
                    # and two broad digressions from the selected paragraphs.
                    if gid in {-30632355,-25046183,2961133,3580614}:continue
                    sections=re.split(r'(?im)^={2,}\s*([^=\n]+?)\s*={2,}\s*$',raw)
                    candidates={'':sections[0]}
                    candidates.update({k.lower().strip():v for k,v in zip(sections[1::2],sections[2::2])})
                    for k in ('culture','people','economy','history','flora and fauna','understand','background','geography',''):
                        v=candidates.get(k,'')
                        excerpt=next((t for p in v.splitlines() if (t:=clean(p))),None)
                        if excerpt:
                            url='https://en.wikivoyage.org/w/index.php?title='+quote(title.replace(' ','_'))+'&oldid='+rev
                            conn.execute('INSERT OR IGNORE INTO voyage VALUES(?,?,?,?,?)',(gid,title,url,k,excerpt))
                            n+=1
                            break
        page.clear()
    conn.commit()
    print('Travel accounts',n,flush=True)
if __name__=='__main__':
    if 'voyage' not in sys.argv:science()
    if 'science' not in sys.argv:voyage()
    conn.close()
