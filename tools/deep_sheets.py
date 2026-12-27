"""Public USGS HTMC catalog. No map raster download is necessary."""
from pathlib import Path
import re,sys,xml.etree.ElementTree as et,urllib.request,urllib.parse,concurrent.futures,time,gzip
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'raw/deep'
BASE='https://prd-tnm.s3.amazonaws.com/'
prefix='StagedProducts/Maps/HistoricalTopo/PDF/'
codes=dict(zip('01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56 60 66 69 72 78'.split(),'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI'.split()))
def sheets(state):
    target=RAW/'sheets'/(state+'.txt.gz')
    if target.exists():return
    params={'list-type':'2','prefix':prefix+state+'/'}
    items=[]
    while True:
        for i in range(4):
            try:
                with urllib.request.urlopen(BASE+'?'+urllib.parse.urlencode(params),timeout=35) as u:
                    xml=et.fromstring(u.read())
                break
            except Exception:
                if i==3:raise
                time.sleep(2**i)
        items.extend(item.text for item in xml.findall('.//{*}Key') if item.text.endswith('_geo.pdf'))
        token=xml.findtext('{*}NextContinuationToken')
        if not token:break
        params['continuation-token']=token
        time.sleep(.3)
    target.write_bytes(gzip.compress(('\n'.join(items)).encode()))
    print(state,len(items),flush=True)
if __name__=='__main__':
    (RAW/'sheets').mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(sheets,codes.values()))
