"""Build and test a portable archive without development caches."""
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from pathlib import Path

root=Path(__file__).resolve().parents[1]
def files():
    for name in ('index.html','server.py','Start Pelagos.cmd','README.md','.gitignore'):
        yield root/name
    for p in sorted((root/'catalog').rglob('*.bin')):
        if p.parent.name not in ('sites','profiles','plus','near'):
            yield p
    for d in ('tools','tests','data','public'):
        for p in sorted((root/d).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts or 'screens' in p.parts:continue
            if p.name in ('names.sqlite','links.sqlite') or p.suffix=='.building':continue
            yield p
if __name__=='__main__':
    target=root/'Pelagos.zip'
    with ZipFile(target,'w',compression=ZIP_DEFLATED,compresslevel=2) as z:
        for p in files():
            z.write(p,Path('Pelagos')/p.relative_to(root),compress_type=ZIP_STORED if p.suffix in {'.jpg','.woff2'} else ZIP_DEFLATED)
    with ZipFile(target) as z:
        assert z.testzip() is None
        print(len(z.filelist),'files verified,',target.stat().st_size,'bytes')
