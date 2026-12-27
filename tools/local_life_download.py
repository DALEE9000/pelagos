"""Fetch public input files into raw/local_life, keeping complete prior downloads."""
import re
import shutil
from pathlib import Path
from urllib.parse import unquote
from urllib.request import urlopen

root=Path(__file__).resolve().parents[1]/'raw/local_life'
root.mkdir(parents=True,exist_ok=True)
def fetch(file,url):
    dest=root/file
    if not dest.exists():
        print(file,url,flush=True)
        part=dest.with_suffix(dest.suffix+'.part')
        with urlopen(url,timeout=120) as data, part.open('wb') as out:
            shutil.copyfileobj(data,out)
        part.replace(dest)
    return dest

mv='https://statisticsmaldives.gov.mv/mbs/wp-content/uploads/2023/'
fetch('emp.xlsx',mv+'10/Island-Level-Indicator-Sheet-Emp.xlsx')
fetch('pop.xlsx',mv+'09/Island-Level-Indicator-Sheet-Population.xlsx')
fetch('p3.xlsx',mv+'07/P3.xlsx')
fetch('defs.xlsx',mv+'09/Definitions-Employment.xlsx')
fetch('tutkija.zip','https://mverkkodatashare.blob.core.windows.net/share/tutkija.zip')
fetch('kultur.zip','https://nedlasting.geonorge.no/geonorge/Kulturminner/Kulturminner/GML/Kulturminner_0000_Norge_25833_Kulturminner_GML.zip')
for field in ['enkeltminneart','datering','dateringkvalitet']:
    fetch(f'code{field}.json','https://register.geonorge.no/sosi-kodelister/kulturminner/kulturminne'+field+'.json')
fetch('smr.csv','https://heritagedata.maps.arcgis.com/sharing/rest/content/items/63841b2807504a24942e44955119c339/data')
for code,file in [('F1019','F1019.json'),('CNA35','ie.json')]:
    fetch(file,'https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/'+code+'/JSON-stat/2.0/en')
municipalities='Värmdö Norrtälje Österåker Haninge Vaxholm Östhammar Söderhamn Gävle Piteå Luleå Haparanda Skellefteå Umeå Härnösand Karlskrona Ronneby Kalmar Västervik Valdemarsvik Nyköping Sotenäs Tanum Strömstad Tjörn Orust Lysekil Öckerö'.lower().split()
catalog=fetch('se213.xml','https://catalog.raa.se/store/1/metadata/213')
urls=set(re.findall('https://pub.raa.se/[^"]+gpkg',catalog.read_text('utf8')))
for i,municipality in enumerate(municipalities):
    url,=[url for url in urls if unquote(url).endswith('_'+municipality+'.gpkg')]
    fetch(f'swe-{i}.gpkg',url)
