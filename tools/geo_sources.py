"""Download public geodata, check and unpack the USGS ArcGIS package for geo_build.py."""
import sys
import json
import urllib.request
import shutil
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / 'raw' / 'geo'
RAW.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(RAW / 'lib'))
import py7zr

LINKS = {
    'global.zip': 'https://www.sciencebase.gov/catalog/file/get/63bdf25dd34e92aad3cda273?name=USGSEsriWCMC_GlobalIslands_v3_mpk.zip',
    'eez_land.zip': 'https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=MarineRegions:eez_land&outputFormat=SHAPE-ZIP',
}
PLATES = 'https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_plates.json'


def load():
    plates = RAW / 'plates.json'
    if not plates.exists():
        with urllib.request.urlopen(PLATES, timeout=60) as src:
            contents = src.read()
        assert json.loads(contents)['type'] == 'FeatureCollection'
        plates.write_bytes(contents)
    for name, url in LINKS.items():
        archive = RAW / name
        if archive.exists() and zipfile.is_zipfile(archive):
            continue
        print('Downloading', name, flush=True)
        partial = archive.with_suffix('.part')
        with urllib.request.urlopen(url, timeout=180) as src, partial.open('wb') as dest:
            shutil.copyfileobj(src, dest, 1048576)
        if not zipfile.is_zipfile(partial):
            raise ValueError(f'Invalid file returned for {url}')
        partial.replace(archive)

    mpk = RAW / 'USGSEsriWCMC_GlobalIslands_v3.mpk'
    with zipfile.ZipFile(RAW / 'global.zip') as package:
        if not mpk.exists() or mpk.stat().st_size != package.getinfo(mpk.name).file_size:
            print('Unpacking USGS archive', flush=True)
            package.extract(mpk.name, RAW)
    target = RAW / 'usgs'
    with py7zr.SevenZipFile(mpk) as package:
        wanted = [item.filename for item in package.list()
                  if item.filename.lower().replace('\\', '/').startswith('v10/globalislandsfix.gdb/')]
        if not wanted:
            raise ValueError(package.getnames()[:20])
        print('Extracting', len(wanted), 'geodatabase files', wanted[:2], flush=True)
        package.extract(path=target, targets=wanted)
    print(list(target.rglob('*.gdb')))


if __name__ == '__main__':
    load()
