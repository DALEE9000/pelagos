"""Compile linked, credited Commons photography for Pelagos from cached API responses."""
import argparse
import collections
from html.parser import HTMLParser
import re
import sqlite3
import unicodedata
from urllib.parse import urlsplit

if __package__:
    from .book_media_fetch import BOOK, RAW, THUMBS, NAMES, names, entries, page_images, photo, photo_png, additional_sources
else:
    from book_media_fetch import BOOK, RAW, THUMBS, NAMES, names, entries, page_images, photo, photo_png, additional_sources

SCHEMA = """
CREATE TABLE media (
  gid INTEGER PRIMARY KEY,
  image TEXT NOT NULL, credit TEXT NOT NULL, creditUrl TEXT NOT NULL,
  license TEXT NOT NULL, licenseUrl TEXT NOT NULL,
  file TEXT NOT NULL, thumb TEXT NOT NULL, original TEXT NOT NULL,
  source TEXT NOT NULL, retrieved TEXT NOT NULL,
  width INTEGER NOT NULL, height INTEGER NOT NULL,
  artist TEXT NOT NULL, commons_id INTEGER NOT NULL, shared INTEGER NOT NULL
);
CREATE INDEX media_file ON media(commons_id);
"""

UNSUITABLE = re.compile(
    r'(?:^|\|)(?:old |historical |topographic |geological |locator |nautical |political |relief )*'
    r'(?:maps? |charts? of|maps$|heraldry|flags? of|drawings of|paintings of|coats of arms|etchings|'
    r'military maps|portraits of|seals of|nude |naked |naturism|woodcuts|stamps of|'
    r'files with no machine-readable license|images of people|files with inappropriate|'
    r'files with a derivative|engravings of|postcards of|illustrations of|'
    r'images with watermarks|images with borders|aerial maps|photographs of maps|'
    r'duplicate|disputed |deletion requests|files awaiting license review|images requiring |'
    r'signatures of|posters of|currency of|coins of|flags with|images from books|lithographs of)',
    re.I)
HARMFUL = re.compile(r'\b(?:nude|nudity|naked|nudists?|nudism|pornographic|sexually explicit|sexual acts|topless)\b',re.I)
PHOTO_EVIDENCE = re.compile(
    r'\b(?:aerial|orthophot|satellite|ISS\d|sentinel|landsat|nasa|earth observatory|modis|aster|'
    r'panoramio|taken with|photograph|digital camera|geocover|drone|luchtfoto|air photo|a[eé]rien|luftbild)',re.I)
GENERIC = set("""
    the and of for from dei des del der van von archipelago atoll cay cays key keys islet islets
    island islands isle isles islander rock rocks reef reefs cape head point bay north south west east
    northern eastern southern western upper lower outer middle inner big bay new small little great
    saint san santa fort sea lake lake river bridge port point low house old water long white beach
    black red green blue hill harbour harbor outlying group national state park historic reserve
    insel inseln ile iles ilha ilhas isla islas isola isole ostrov ostrova salu sal insula
    jima shima gili pulau kepulauan ko dao atoll atolls cayo motu lago lac grande nord sud
    islandia sankt agios major minor
""".split())


def words(text):
    normalized=unicodedata.normalize('NFKD',text.casefold())
    normalized=''.join(c for c in normalized if not unicodedata.combining(c))
    return {word for word in re.findall(r'[^\W\d_]{3,}',normalized) if word not in GENERIC}


def reference_tokens(page):
    meta=page['imageinfo'][0]['extmetadata']
    return words(' '.join((page['title'][5:], meta.get('Categories',{}).get('value',''),
                           plain(meta.get('ImageDescription',{}).get('value','')))))


class PlainText(HTMLParser):
    """Keep artist display text, omitting hidden formatting and external HTML."""
    def __init__(self):
        super().__init__()
        self.parts=[]
        self.skip=[]

    def handle_starttag(self,tag,attrs):
        style=dict(attrs).get('style') or ''
        if tag in ('style','script') or 'display:none' in style.replace(' ',''):
            self.skip.append(tag)
        elif tag in ('br','li','div','p'):
            self.parts.append(' ')

    def handle_endtag(self,tag):
        if self.skip and self.skip[-1]==tag:
            self.skip.pop()
        if tag in ('li','div','p'):
            self.parts.append(' ')

    def handle_data(self,data):
        if not self.skip:
            self.parts.append(data)


def plain(value):
    parser=PlainText()
    parser.feed(value)
    parser.close()
    return ' '.join(''.join(parser.parts).replace('\u200e','').replace('\u200f','').split())


def verified(link,domain):
    if not link:
        return False
    p=urlsplit(link)
    return p.netloc.lower()==domain and p.scheme=='https' and p.path.startswith('/')


def image_record(page, date):
    images=page.get('imageinfo')
    png=photo_png(page.get('title'))
    if not images or not (png or photo(page['title'])):
        return 'missing or unsuitable file'
    info=images[0]
    w,h=info['width'],info['height']
    if info['mime']!=('image/png' if png else 'image/jpeg') or w<400 or h<230 or not .60<=w/h<=3.6:
        return 'dimensions or format'
    meta=info['extmetadata']
    def value(key):
        return meta.get(key,{}).get('value') or ''
    if value('Restrictions') or UNSUITABLE.search(value('Categories')):
        return 'restricted or unsuitable category'
    if png:
        tags=page['title']+' '+value('Categories')
        if not PHOTO_EVIDENCE.search(tags) or re.search(r'basemap|diagram|locator|[Mm]aps? of|relief|map of|[Tt]opographical',tags):
            return 'nonphotographic or ambiguous PNG'
    if HARMFUL.search(value('Categories')+' '+value('ImageDescription')):
        return 'excluded subject'
    artist=plain(value('Attribution')) or plain(value('Artist'))
    if (not artist or not any(c.isalpha() for c in artist)
            or artist.casefold().startswith(('unknown','anonymous','unbekannt','inconnu','n/a','no author','own work','uploaded by'))
            or re.search(r'@\S+\.|\(at\)|\[at\]|notification|contact me|\b(?:e-?)?mail\b|please let me know',artist,re.I)
            or len(artist)>190 or 'http://' in artist or 'https://' in artist or '<' in artist or '>' in artist):
        return 'missing or ambiguous credit'
    license_name=plain(value('LicenseShortName'))
    credit_url=info.get('descriptionurl')
    if not verified(credit_url,'commons.wikimedia.org'):
        return 'unrecognized page URL'
    if license_name=='Public domain' and value('Copyrighted')=='False':
        # Public domain is a status. The file page explains its specific basis.
        license_url=credit_url
    elif license_name=='CC0' or re.fullmatch(r'CC BY(?:-SA)? [1-4]\.[05](?: [a-z]{2,3})?', license_name):
        license_url=value('LicenseUrl').replace('http://','https://',1)
        if not verified(license_url,'creativecommons.org'):
            return 'missing license link'
    else:
        return 'other terms'
    thumb=info.get('thumburl')
    original=info.get('url')
    if not verified(original,'upload.wikimedia.org') or not any(
        verified(thumb,host) for host in ('thumb.wikimedia.org','upload.wikimedia.org')):
        return 'missing thumbnail'
    # File paths are canonical without optional request tracking parameters.
    thumb=thumb.split('?',1)[0]
    original=original.split('?',1)[0]
    return dict(credit=artist+' · '+license_name, creditUrl=credit_url, license=license_name,
                licenseUrl=license_url, file=page['title'][5:], thumb=thumb, original=original,
                retrieved=date, width=w, height=h, artist=artist, commons_id=page['pageid'])


def compile_media():
    photos={}
    tokens={}
    rejected=collections.Counter()
    for kind in ('direct','extra','retry','depicted','png'):
        for title,page,date in entries(kind):
            record=image_record(page,date)
            if isinstance(record,str):
                rejected[record]+=1
            else:
                photos[title]=record
                tokens[title]=reference_tokens(page)
    alternate=page_images() | page_images('wiki_retry')
    db=sqlite3.connect(NAMES.as_uri()+'?mode=ro',uri=True)
    places={gid:name for gid,name in db.execute('SELECT id,name FROM names')}
    db.close()
    matches={}
    for gid,direct,wiki in names():
        fallback=alternate.get(wiki)
        if direct in photos:
            matches[gid]=dict(gid=gid,source='Wikidata P18',**photos[direct])
        elif fallback in photos:
            # PageImages can show a nearby island, a generic regional image or wildlife.
            title=re.sub(r'\(.*?\)','',wiki).split(',')[0]
            if not words(places[gid]+' '+title).intersection(tokens[fallback]):
                rejected['weak article-photo match']+=1
                continue
            matches[gid]=dict(gid=gid,source='English Wikipedia PageImages',**photos[fallback])
    for gid,title in additional_sources().items():
        if gid not in matches and title in photos:
            if not words(places[gid]).intersection(tokens[title]):
                rejected['weak subject-photo match']+=1
                continue
            matches[gid]=dict(gid=gid,source='Commons depicts P180',**photos[title])
    usage=collections.Counter(m['commons_id'] for m in matches.values())
    rows=[]
    for row in matches.values():
        n=usage[row['commons_id']]
        if n>5:
            rejected['overused image']+=1
            continue
        row['shared']=n
        path=THUMBS/(str(row['commons_id'])+('.png' if row['file'].lower().endswith('.png') else '.jpg'))
        row['image']='/book-media/'+path.name if path.is_file() else row['thumb']
        rows.append(row)
    print('Skipped',rejected,flush=True)
    return rows


def build(path):
    data=compile_media()
    if not data:
        raise RuntimeError('No eligible Commons files. Fetch metadata before building.')
    temp=path.with_suffix('.building')
    db=sqlite3.connect(temp)
    db.execute('DROP TABLE IF EXISTS media')
    db.executescript(SCHEMA)
    cols=list(data[0])
    sql='INSERT INTO media ('+', '.join(cols)+') VALUES ('+', '.join(':'+c for c in cols)+')'
    db.executemany(sql,data)
    db.commit()
    assert db.execute('PRAGMA quick_check').fetchone()==('ok',)
    print('By source:',list(db.execute('SELECT source,count(*),count(DISTINCT commons_id) FROM media GROUP BY source')))
    print('Total records, unique images, local records:',db.execute(
        "SELECT count(*),count(distinct commons_id),sum(image LIKE '/book-media/%') FROM media").fetchone())
    db.close()
    temp.replace(path)


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--stage',action='store_true',help='Generate a test build in the raw cache.')
    args=arg.parse_args()
    build(RAW/'preview.sqlite' if args.stage else BOOK)
