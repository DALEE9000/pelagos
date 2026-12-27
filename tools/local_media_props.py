"""Collect free page images by Wikidata identifier from language-specific SQL dumps."""
import argparse
import gzip
import hashlib
import json
import re
from urllib.parse import quote
from urllib.request import Request,urlopen
import time

if __package__:
    from .book_media_fetch import USER_AGENT
    from .local_media_fetch import BANNED, DATA, PAGES, RAW, db_ro, existing, photo
    from .local_media_extra import fresh
else:
    from book_media_fetch import USER_AGENT
    from local_media_fetch import BANNED, DATA, PAGES, RAW, db_ro, existing, photo
    from local_media_extra import fresh


IMAGES=re.compile(rb"^\((\d+),'page_image_free','(.+)',NULL\)[,;]$",re.M)
ITEMS=re.compile(rb"^\((\d+),'wikibase_item','(Q\d+)',",re.M)
DISAMBIG=re.compile(rb"^\((\d+),'disambiguation',",re.M)
SITELINKS=DATA.parent/'raw'/'local'/'dump_links.sqlite'
PROPS=RAW/'properties'


def targets():
    _,covered=existing()
    db=db_ro(DATA/'names2.sqlite')
    out={q.encode():dict(key='n'+str(i),name=name,qid=q) for i,name,q in db.execute("""
        SELECT id,name,wikidata FROM names
        WHERE wikidata IS NOT NULL AND code<>'ISLX'
    """) if 'n'+str(i) not in covered}
    db.close()
    for q,row in fresh().items():
        out[q.encode()]=dict(key=row['key'],name=row['name'],qid=q)
    return out


def source(lang):
    assert re.fullmatch(r'[a-z]{2,3}|simple',lang)
    filename=lang+'.page_props.sql.gz'
    existing=PAGES.parent/filename
    if existing.exists():
        return existing
    path=PROPS/filename
    if path.exists():
        return path
    url=f'https://dumps.wikimedia.org/{lang}wiki/latest/{lang}wiki-latest-page_props.sql.gz'
    tmp=path.with_suffix('.part')
    with urlopen(Request(url,headers={'User-Agent':USER_AGENT}),timeout=120) as response, tmp.open('wb') as out:
        size=int(response.headers.get('Content-Length',0))
        if size>180000000:
            raise ValueError('Unexpectedly large image-property dump')
        while block:=response.read(1024*1024):
            out.write(block)
            if out.tell()>180000000:
                raise ValueError('Image-property dump exceeds size budget')
    if size and tmp.stat().st_size!=size:
        raise ValueError('Incomplete image-property dump')
    tmp.replace(path)
    time.sleep(1.5)
    return path


def scan(path,lang,wanted):
    pictures=[]
    previous=[]
    with gzip.open(path,'rb') as stream:
        while chunk:=stream.read(8*1024**2):
            chunk+=stream.readline()
            # The page key sorts first. Carry the final page forward so the
            # image and item statements remain together across block edges.
            images=IMAGES.findall(chunk)
            items=ITEMS.findall(chunk)
            excluded=set(DISAMBIG.findall(chunk))
            if previous:
                more_imgs,more_items,more_excluded=previous
                images[:0]=more_imgs
                items[:0]=more_items
                excluded|=more_excluded
            link={page:q for page,q in items if q in wanted and page not in excluded}
            for page,title in images:
                qid=link.get(page)
                if not qid:
                    continue
                name=title.decode('utf8','replace').replace("\\'","'").replace('\\"','"').replace('_',' ')
                if photo(name) and not BANNED.search(name):
                    pictures.append(dict(wanted[qid],page=int(page),lang=lang,image=name))
            previous=(images[-1:],items[-1:],{images[-1][0]} & excluded if images else set())
    return list({row['page']:row for row in pictures}.values())


def collect(langs):
    PROPS.mkdir(exist_ok=True)
    candidates=targets()
    print('Wikidata island entities',len(candidates),flush=True)
    for lang in langs:
        dst=PROPS/(lang+'.json')
        if dst.is_file():
            continue
        path=source(lang)
        print(lang,'bytes',path.stat().st_size,flush=True)
        rows=scan(path,lang,candidates)
        print(lang,'page images',len(rows),flush=True)
        with path.open('rb') as f:
            checksum=hashlib.file_digest(f,'sha256').hexdigest()
        temp=dst.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(sha256=checksum,images=rows),ensure_ascii=False),'utf8')
        temp.replace(dst)


def combine():
    # Numeric page links are stable even when the local sitelink table is
    # still being generated. A later pass can attach the native page title.
    db=(db_ro(SITELINKS) if SITELINKS.exists() and
        not SITELINKS.with_suffix('.sqlite-journal').exists() else None)
    merged=[]
    for path in sorted(PROPS.glob('*.json')):
        for row in json.loads(path.read_bytes())['images']:
            lang=row['lang']
            if db and row['key'].startswith('n'):
                site=db.execute("SELECT title FROM links WHERE gid=? AND lang=? AND qid=?",
                                 (int(row['key'][1:]),lang,row['qid'])).fetchone()
            else:
                site=None
            title=site['title'] if site else row['name']
            link=(f'https://{lang}.wikipedia.org/wiki/'+quote(title.replace(' ','_'),safe="(),-'")
                  if site else f'https://{lang}.wikipedia.org/w/index.php?curid='+str(row['page']))
            merged.append(dict(row,title=title,url=link,method='page image + Wikidata'))
    if db:
        db.close()
    print('Total supplementary article images',len(merged),flush=True)
    tmp=RAW/'additional_pictures.tmp'
    tmp.write_text(json.dumps(merged,ensure_ascii=False),'utf8')
    tmp.replace(RAW/'additional_pictures.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lang',nargs='*')
    parser.add_argument('--combine',action='store_true')
    args=parser.parse_args()
    if args.lang:
        collect(args.lang)
    if args.combine:
        combine()
