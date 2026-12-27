"""Retrieve Overture places release parts from the public catalog for local filtering."""
from pathlib import Path
import re,subprocess,time
from concurrent.futures import ThreadPoolExecutor
RAW=Path(__file__).resolve().parents[1]/'raw/deep'
source='https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/'
def get(job):
    key,size=job
    index=int(key.split('part-')[1].split('-')[0])
    dest=RAW/('first.parquet' if not index else 'overture%02d.parquet'%index)
    if dest.exists() and dest.stat().st_size==int(size):return
    assert re.fullmatch(r'release/2026-12-16\.0/theme=places/type=place/part-[\da-f-]+\.zstd\.parquet',key)
    subprocess.run(['curl.exe','-fsSL','--retry','3','-C','-','--max-time','460',source+key,'-o',str(dest)],check=True)
    assert dest.stat().st_size==int(size)
    print('Ready',index,size,flush=True)
if __name__=='__main__':
    jobs=re.findall('<Key>(.*?)</Key>.*?<Size>(.*?)</Size>',(RAW/'places.xml').read_text(encoding='utf8'))
    with ThreadPoolExecutor(4) as pool:list(pool.map(get,jobs))
