"""World Port Index regional context, independent of island-level evidence."""
from pathlib import Path
import csv,zipfile,io,json,sqlite3
import numpy as np
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parents[1]
def records():
    with zipfile.ZipFile(root/'raw/local/ports.zip') as archive:
        for row in csv.DictReader(io.TextIOWrapper(archive.open('UpdatedPub150.csv'),encoding='utf-8-sig')):
            def read(k):return row[k].strip().replace('Unknown','')
            lat,lon=float(row['Latitude']),float(row['Longitude'])
            if abs(lat)>90 or abs(lon)>180 or (not lat and not lon):continue
            features=[t for key,t in (
              ('Facilities - Container','containers'),('Facilities - Oil Terminal','oil terminal'),('Facilities - Solid Bulk','dry bulk'),
              ('Facilities - LNG Terminal','LNG terminal'),('Facilities - Ro-Ro','roll-on/roll-off cargo'),('Facilities - Breakbulk','breakbulk cargo'),
              ('Services - Ice Breaking','icebreaking'),('Services -Diving','diving services'),('Services - Electrical Repair','electrical repairs'),
              ('Facilities - Wharves','wharves'),('Communications - Rail','rail links'),('Supplies - Provisions','provisions'),
              ('Supplies - Potable Water','drinking water'),('Supplies - Diesel Oil','diesel')) if read(key)=='Yes']
            yield dict(id=read('World Port Index Number').removesuffix('.0'),name=read('Main Port Name'),country=read('Country Code'),
                 lat=round(lat,6),lon=round(lon,6),kind=read('Harbor Type'),size=read('Harbor Size'),use=read('Harbor Use'),
                 facilities=features,repair=read('Repairs'),publication=read('Sailing Direction or Publication'))
def xyz(data):
    lat,lon=np.radians(np.array(data)).T
    return np.column_stack((np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)))
def run():
    ports=list(records())
    tree=cKDTree(xyz([(p['lat'],p['lon']) for p in ports]))
    c=sqlite3.connect(root/'data/names2.sqlite')
    c.execute('ATTACH ? AS g',(str(root/'data/geo.sqlite'),))
    c.execute('ATTACH ? AS e',(str(root/'raw/local/original.sqlite'),))
    positions=list(c.execute("""SELECT e.key,n.lat,n.lon FROM names n JOIN entries e ON e.key='n'||n.id
        UNION ALL SELECT e.key,g.lat,g.lon FROM island_meta g JOIN entries e ON e.key='g'||g.id"""))
    ds,idx=tree.query(xyz([(y,x) for k,y,x in positions]),workers=3)
    kms=12742.018*np.arcsin(ds/2)
    db=sqlite3.connect(root/'data/local_ports.sqlite')
    db.executescript("""DROP TABLE IF EXISTS ports; DROP TABLE IF EXISTS maritime;
      CREATE TABLE ports(id INTEGER PRIMARY KEY,payload TEXT);
      CREATE TABLE maritime(place TEXT PRIMARY KEY,port INTEGER,km REAL) WITHOUT ROWID;""")
    db.executemany('INSERT INTO ports VALUES(?,?)',((i,json.dumps(p,ensure_ascii=False,separators=(',',':'))) for i,p in enumerate(ports)))
    db.executemany('INSERT INTO maritime VALUES(?,?,?)',((k,int(i),round(float(km),2)) for (k,_,_),i,km in zip(positions,idx,kms)))
    db.commit()
    print(len(ports),len(positions),sum(kms<25),sum(kms<100))
if __name__=='__main__':run()
