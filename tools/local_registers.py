"""Join Canadian and US naming records to named atlas markers."""
from pathlib import Path
from collections import Counter,defaultdict
import sqlite3,math,unicodedata,re,io,zipfile,csv,sys,json
root=Path(__file__).resolve().parents[1]
raw=root/'raw/local'
def tokens(name):
    a=''.join(x for x in unicodedata.normalize('NFKD',name.lower()) if not unicodedata.combining(x))
    a=re.sub(r"\b(island|islands|isle|islet|islets|ile|iles|ilot|ilots|de|des|du|la|l|aux|a|the|atoll)\b",' ',a)
    return ''.join(x for x in a if x.isalnum())
def read(key):
    z=zipfile.ZipFile(raw/(key+'.zip'))
    return io.TextIOWrapper(z.open(z.namelist()[0]),encoding='utf-8-sig',errors='replace')
def prepare():
    c=sqlite3.connect((root/'data/names2.sqlite').as_uri()+'?mode=ro',uri=True)
    c.execute('ATTACH ? AS g',(str(root/'data/geo.sqlite'),))
    c.execute('ATTACH ? AS e',(str(raw/'original.sqlite'),))
    labels=defaultdict(list)
    for key,name,lat,lon,cc,aliases in c.execute("""
    SELECT e.key,n.name,n.lat,n.lon,n.cc,n.aliases FROM names n JOIN entries e ON e.key='n'||n.id WHERE cc IN ('US','CA','PR','GU','AS','MP','VI')
    UNION ALL SELECT e.key,g.name,g.lat,g.lon,CASE WHEN g.iso='CAN' THEN 'CA' ELSE 'US' END,g.alias FROM island_meta g JOIN entries e ON e.key='g'||g.id WHERE iso IN ('USA','CAN')"""):
        for label in set(tokens(t) for t in [name]+(aliases or '').split(',')):
            if len(label)>=2:labels[(cc=='CA',label)].append((key,lat,lon))
    return labels
labels=prepare()
def find(ca,name,x,y):
    try:x,y=float(x),float(y)
    except (ValueError,TypeError):return
    candidates=[]
    for key,a,b in labels.get((ca,tokens(name)),()):
        d=111.195*math.hypot(a-y,math.cos(math.radians(a))*(b-x))
        if d<=1.1:candidates.append((d,key))
    if not candidates:return
    candidates.sort()
    if len(candidates)>1 and candidates[1][0]<max(.045,2*candidates[0][0]):return
    return candidates[0]
def valid_year(s):
    return s and not s.startswith(('0000','1900-01-01','1970-01-01')) and re.fullmatch(r'\d\d\d\d-\d\d-\d\d',s)

def canada():
    ind=set(r['CGNDB ID'] for r in csv.DictReader(read('ca_ind')) if r['Concise Code']=='ISL')
    for r in csv.DictReader(read('ca')):
        if r['Concise Code']!='ISL':continue
        name=r['Geographical Name']
        match=find(True,name,r['Longitude'],r['Latitude'])
        if not match:continue
        num=r['CGNDB ID']
        lang=r['Language']
        dated=r['Decision Date']
        desc=[]
        script=r['Syllabic Form']
        if lang in ('Undetermined','Uncoded languages','Multiple languages','Unknown'):lang=''
        if num in ind:desc.append('Natural Resources Canada includes '+name+' in its Indigenous Geographical Names register.')
        if script and script!=name:desc.append('The name also appears in syllabics as '+script+'.')
        if lang:desc.append('The recorded language of the name is '+lang+'.')
        if valid_year(dated):desc.append('The federal register dates the naming decision to '+dated+'.')
        if not desc:continue
        yield match,dict(source='Natural Resources Canada',title=name,link='https://geonames.nrcan.gc.ca/search-place-names/unique?id='+num,
            text=' '.join(desc),identifier=num,kind='CA',history=False,indigenous=num in ind,lang=lang,script=script)
    for r in csv.DictReader(open(raw/'qc.csv',encoding='utf-8-sig')):
        if r['Type_entite'] not in ('Île','Îles','Îlot','Îlots'):continue
        name=r['ToponymeRedresse']
        match=find(True,name,r['Longitude'],r['Latitude'])
        if not match:continue
        date=r['Date_decision']
        fields=[]
        if valid_year(date):fields.append('Québec records a decision on '+name+' dated '+date+'.')
        if r['Municipalite']:fields.append('The register places it in '+r['Municipalite']+'.')
        if r['Origine_linguistique'] not in ('Indifférencié','Autre','Inconnu',''):fields.append('The listed linguistic origin is “'+r['Origine_linguistique']+'”.')
        if not fields:continue
        yield match,dict(source='Commission de toponymie du Québec',title=name,identifier=r['Identifiant'],kind='QC',history=False,
                link='https://toponymie.gouv.qc.ca/ct/ToposWeb/fiche.aspx?no_seq='+r['Identifiant'],text=' '.join(fields))
def united():
    ids={}
    for line in read('usdom'):
        if '|Island|' not in line:continue
        fields=line.rstrip().split('|')
        if len(fields)<17 or fields[2]!='Island':continue
        num,name=fields[:2]
        pair=find(False,name,fields[16],fields[15])
        if pair:ids[num]=(pair,name,fields[3],fields[5],fields[7],fields[12])
    for fields in csv.reader(read('usdes'),delimiter='|'):
        num=fields[0] if fields else None
        if num not in ids:continue
        pair,name,state,county,quad,date=ids[num]
        def clean(s):
            s=' '.join(s.split()).strip()
            if not s or 'Incomplete record' in s or len(s)<11 or len(s)>1600 or '�' in s or 'http' in s:return ''
            if s[-1] not in '?!.”"':s+='.'
            return s
        _,desc,history=fields
        history=clean(history)
        desc=clean(desc)
        details=[]
        if history:details.append(history)
        if desc and desc!=history:details.append(desc)
        if date and len(date)==10 and date!='01/01/1900':details.append('The database lists a Board on Geographic Names date of '+date+' (month/day/year).')
        if quad:details.append('The USGS map sheet is “'+quad+'”'+(', '+county if county else '')+', '+state+'.')
        if not details:continue
        yield pair,dict(source='US Geological Survey · GNIS',title=name,identifier=num,kind='US',history=bool(history),
              link='https://www.usgs.gov/us-board-on-geographic-names/download-gnis-data',text=' '.join(details),description=desc or None)
def build():
    db=sqlite3.connect(root/'data/local_registers.sqlite')
    db.executescript('DROP TABLE IF EXISTS registers;CREATE TABLE registers(place TEXT,kind TEXT,record TEXT,km REAL,PRIMARY KEY(place,kind));')
    for stream in [canada,united]:
        good={}
        for (dist,key),data in stream():
            pair=(key,data['kind'])
            if pair not in good or dist<good[pair][0]:good[pair]=(dist,data)
        db.executemany('INSERT INTO registers VALUES(?,?,?,?)',((k,kd,json.dumps(d,ensure_ascii=False),round(m,4)) for (k,kd),(m,d) in good.items()))
        db.commit()
        print(stream.__name__,len(good),Counter((d['kind'],d['history'],d.get('indigenous',False)) for _,d in good.values()),flush=True)
    print(db.execute('SELECT count(distinct place) FROM registers').fetchone())
if __name__=='__main__':build()
