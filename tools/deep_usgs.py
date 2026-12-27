"""Link GNIS island records to small-scale historical survey series by map name and state."""
from pathlib import Path
from collections import defaultdict,Counter
import gzip,sqlite3,math,csv,json,re,unicodedata,zipfile,io
from urllib.parse import quote
from deep_sheets import codes,BASE,RAW
root=RAW.parents[1]
def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.lower()) if c.isalnum())
def canonical(s):
    return norm(re.sub(r'\b(the|islands?|isles?|islets?)\b',' ',s,flags=re.I))
def main():
    maps=defaultdict(list)
    for f in (RAW/'sheets').glob('*.txt.gz'):
        for path in gzip.decompress(f.read_bytes()).decode().splitlines():
            m=re.match(r'([A-Z]+)_(.*?)_(\d+)_(\d{4})_(\d+)_geo\.pdf',path.rsplit('/',1)[-1])
            if not m:continue
            state,name,code,year,scale=m.groups()
            if int(scale)>64000 or int(year)>2006 or int(year)<1870:continue
            maps[state,norm(name)].append((int(year),int(scale),path))
    r=sqlite3.connect(root/'data/names2.sqlite')
    target=defaultdict(list)
    with (RAW/'coverage.csv').open(encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            if x['addition'] not in ('Administrative location only','Regional context only') or x['country'] not in ('United States','Puerto Rico','Guam','U.S. Virgin Islands','American Samoa','Northern Mariana Islands'):continue
            k=x['key']
            row=r.execute('select aliases from names where id=?',(int(k[1:]),)).fetchone() if k.startswith('n') else None
            for name in {canonical(v) for v in [x['name']]+(row[0].split(',') if row and row[0] else [])}:
                if len(name)>1:target[name].append((k,float(x['latitude']),float(x['longitude'])))
    result=defaultdict(list)
    z=zipfile.ZipFile(RAW.parent/'local/usdom.zip')
    for line in io.TextIOWrapper(z.open(z.namelist()[0]),encoding='utf-8-sig',errors='replace'):
        if '|Island|' not in line:continue
        fields=line.rstrip().split('|')
        if len(fields)<17 or fields[2]!='Island':continue
        num,name,state,quad=fields[0],fields[1],codes.get(fields[4]),fields[7]
        try:lat,lon=float(fields[15]),float(fields[16])
        except ValueError:continue
        if (state,norm(quad)) not in maps:continue
        candidates=sorted((111.195*math.hypot(a-lat,math.cos(math.radians(lat))*(b-lon)),k) for k,a,b in target[canonical(name)])
        if not candidates or candidates[0][0]>.5:continue
        dist,k=candidates[0]
        if len(candidates)>1 and candidates[1][0]<max(.08,2*dist):continue
        sheets=sorted(maps[state,norm(quad)])
        chosen=[sheets[0]]
        if sheets[-1][0]>chosen[0][0]+5:chosen.append(sheets[-1])
        info=[dict(year=y,scale=scale,url=BASE+quote(path)) for y,scale,path in chosen]
        result[k].append((k,name,num,state,quad,round(dist*1000),json.dumps(info,separators=(',',':'))))
    out=sqlite3.connect(root/'data/deep_usgs.sqlite')
    out.executescript('DROP TABLE IF EXISTS charts;CREATE TABLE charts(key TEXT PRIMARY KEY,title TEXT,gnis TEXT,state TEXT,quad TEXT,metres INT,maps TEXT) WITHOUT ROWID;')
    out.executemany('INSERT INTO charts VALUES(?,?,?,?,?,?,?)',(v[0] for v in result.values() if len(v)==1))
    out.commit()
    print(out.execute('select count(*),min(json_extract(maps,"$[0].year")) from charts').fetchone())
    print(out.execute('select * from charts limit 1').fetchone())
if __name__=='__main__':main()
