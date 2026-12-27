"""Download public supplements for the 109,436-place archive pass."""
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request,urlopen
import shutil
import json

raw=Path(__file__).resolve().parents[1]/'raw/deep_life'
raw.mkdir(parents=True,exist_ok=True)

def get(filename,url):
    path=raw/filename
    if path.exists():return path
    part=path.with_suffix(path.suffix+'.part')
    print(filename,flush=True)
    with urlopen(Request(url,headers={'User-Agent':'Pelagos geographic archive/1.0'}),timeout=300) as src,part.open('wb') as dst:
        shutil.copyfileobj(src,dst,1024*1024)
    if part.suffixes[-2] in ('.json','.geojson'):
        assert 'error' not in json.loads(part.read_bytes())
    part.replace(path)
    return path

get('us.zip','https://irma.nps.gov/DataStore/DownloadFile/662624')
get('scot-sm.zip','https://inspire.hes.scot/AtomService/DATA/sam_scotland.zip')
get('scot-lb.zip','https://inspire.hes.scot/AtomService/DATA/lb_scotland.zip')
directorate='https://gis.fiskeridir.no/server/rest/services/Yggdrasil/'
get('aqua_rows.json',directorate+'Akvakulturregisteret/MapServer/0/query?f=json&where=1%3D1&returnGeometry=true&outFields=*&outSR=4326')
for layer in [3,4]:
    prefix=directorate+f'Kystn%C3%A6re_fiskeridata/MapServer/{layer}'
    get(f'fish{layer}.json',prefix+'?f=json')
    query=prefix+'/query?where=1%3D1&'
    get(f'sea{layer}_count.json',query+'f=json&returnCountOnly=true')
    get(f'sea{layer}_0.geojson',query+'f=geojson&outFields=objectid,stedsnavn,dato,oppdatert,art_norsk_1,fiskeri_redskap_1,tidsstart_1,tidsstopp_1,art_norsk_2,fiskeri_redskap_2&outSR=4326&orderByFields=objectid&resultOffset=0&resultRecordCount=5000')
municipalities="""
borgholm ekerö enköping falkenberg finspång gällivare göteborg hammarö
hudiksvall kalix karlshamn karlskoga karlstad kristinehamn kungsbacka kungälv
leksand lidingö nacka norrköping nynäshamn oskarshamn oxelösund stockholm
strängnäs säffle söderköping sölvesborg timrå torsås trosa varberg
vellinge vingåker västerås åmål örebro örnsköldsvik
""".split()
for name in municipalities:
    endpoint='https://pub.raa.se/nedladdning/datauttag/lamningar_v1/kommun/'
    get(f'swe-{name}.gpkg',endpoint+quote(f'lämningar_kommun_{name}.gpkg').lower())
