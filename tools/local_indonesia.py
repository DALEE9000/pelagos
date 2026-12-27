"""Indonesian Ministry of Home Affairs, decree 300.2.2-2430 of 2025.
Read the public MIT-licensed Cahya DSN transcription as data only."""
import csv,math,re,sqlite3,unicodedata
from collections import defaultdict, Counter
from pathlib import Path
root=Path(__file__).resolve().parents[1]
raw=root/'raw/local'
def key(t):
    t=unicodedata.normalize('NFKD',t.lower())
    t=re.sub(r'\b(pulau|island|islet|pulo|p)\b','',t)
    return ''.join(x for x in t if x.isalnum())
def rows(file):
    for line in (raw/(file+'.sql')).read_text(encoding='utf-8-sig').splitlines():
        if not line.startswith("('") or not line.rstrip().endswith(('),',');',')')):continue
        record=line.rstrip().rstrip(',;')[1:-1]
        yield next(csv.reader([record],quotechar="'",escapechar='\\'))
def build():
    c=sqlite3.connect(root/'data/names2.sqlite')
    c.execute('ATTACH ? AS g',(str(root/'data/geo.sqlite'),))
    c.execute('ATTACH ? AS e',(str(raw/'original.sqlite'),))
    index=defaultdict(list)
    for k,name,aliases,a,b in c.execute("""
      SELECT e.key,n.name,n.aliases,n.lat,n.lon FROM names n JOIN entries e ON e.key='n'||n.id WHERE cc='ID' AND code NOT IN ('ISLX','ISLS')
      UNION ALL SELECT e.key,g.name,g.alias,g.lat,g.lon FROM island_meta g JOIN entries e ON e.key='g'||g.id WHERE iso='IDN'"""):
        for label in set(key(t) for t in [name]+(aliases or '').split(',')):
            if len(label)>=2:index[label].append((k,a,b))
    regions=dict(rows('wilayah'))
    matches=defaultdict(list)
    for fields in rows('pulau'):
        if len(fields) not in (5,7):continue
        code,title,y,x,status=fields[:5]
        if status not in ('BP','TBP','') or not re.fullmatch(r'\d\d\.\d\d\.\d{5}',code):continue
        try:y,x=float(y),float(x)
        except ValueError:continue
        candidates=[]
        for k,a,b in index[key(title)]:
            dist=111.195*math.hypot(y-a,(x-b)*math.cos(math.radians(a)))
            if dist<=1.1:candidates.append((dist,k))
        if not candidates:continue
        candidates.sort()
        km,k=candidates[0]
        if len(candidates)>1 and candidates[1][0]<max(km*2,.045):continue
        reg=regions.get(code[:5],'')
        province=regions.get(code[:2],'')
        label=', '.join(t for t in [reg,province] if t)
        if not label:continue
        matches[k].append((k,title,code,status,label,round(km,4)))
    items=[v[0] for v in matches.values() if len(v)==1]
    db=sqlite3.connect(root/'data/local_indonesia.sqlite')
    db.executescript("""DROP TABLE IF EXISTS islands;
    CREATE TABLE islands(place TEXT PRIMARY KEY,title TEXT,code TEXT UNIQUE,status TEXT,region TEXT,km REAL) WITHOUT ROWID;""")
    db.executemany('INSERT INTO islands VALUES(?,?,?,?,?,?)',items)
    db.commit()
    print(len(items),Counter(i[3] for i in items),Counter(int(i[5]*10) for i in items))
    print(items[:4])
    db.close()
if __name__=='__main__':build()
