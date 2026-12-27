"""Cross-check GeoNames country codes and CIA names before importing Factbook fields.

Uses the 22 January 2026 public-domain snapshot from factbook/factbook.json.
Keep these data at jurisdiction level. A territory's exports, languages or crops
cannot establish the corresponding features of any particular island.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
RAW = ROOT/'raw'/'book_territory'
ZIP = RAW/'archive.zip'
COMMIT = '783ed27f7a1116663c10e7b39d162d0c4500505d'
SOURCE = 'https://codeload.github.com/factbook/factbook.json/zip/'+COMMIT
BASE = 'https://github.com/factbook/factbook.json/blob/'+COMMIT+'/'
SNAPSHOT = '2026-01-22'
CREDIT = 'CIA · The World Factbook · 22 January 2026 archive via factbook/factbook.json'

# The codes below are independently cross-checked against the countryInfo FIPS
# column. Alias exceptions only apply if exactly that archived name is present.
ALIASES = {
    'CI':"Côte d'Ivoire", 'VI':'Virgin Islands', 'MM':'Burma', 'MO':'Macau',
    'VA':'Holy See (Vatican City)', 'FK':'Falkland Islands (Islas Malvinas)'
}
# The CIA separately covers West Bank / Gaza and Svalbard / Jan Mayen. The
# country-code rows would apply the information of one area to both.
SKIP = {'PS','SJ','TF','AN'}


def clean(s):
    if not s:
        return None
    s = re.sub(r'<br\s*/?>',' ',s,flags=re.I)
    s = re.sub(r'<[^<>]*?>',' ',s)
    s = ' '.join(html.unescape(s).split())
    s = re.sub(r' +([,.%)])',r'\1',s)
    return s if s and s.casefold() not in {'na','n/a','none'} else None


def normalized(s):
    s = unicodedata.normalize('NFKD',s.casefold().removeprefix('the '))
    return ''.join(c for c in s if c.isalnum())


def field(obj,key):
    data = obj.get(key,{})
    value = data.get('text') or data.get(key,{}).get('text')
    return clean(value),clean(data.get('note'))


def read_codes():
    db = sqlite3.connect((DATA/'names2.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
    names = dict(db.execute('SELECT cc,name FROM territories'))
    db.close()
    codes = {}
    with (ROOT/'raw'/'names'/'countryInfo.txt').open(encoding='utf8') as fp:
        for line in fp:
            if not line.strip() or line.startswith('#'):
                continue
            cc,_,_,fips,*_ = line.split('\t')
            if cc not in names or not fips or cc in SKIP:
                continue
            key = fips.lower()
            if key in codes:
                raise ValueError(f'Non-unique source code {key}')
            codes[key] = cc
    return names,codes


def profiles(archive,codes,names):
    for item in archive.namelist():
        key = Path(item).stem
        if key not in codes or not item.endswith('.json'):
            continue
        cc = codes[key]
        record = json.loads(archive.read(item))
        government = record.get('Government',{}).get('Country name',{})
        short = clean(government.get('conventional short form',{}).get('text'))
        long = clean(government.get('conventional long form',{}).get('text'))
        acceptable = {normalized(text) for text in [short,long] if text}
        if normalized(names[cc]) not in acceptable and (cc not in ALIASES or ALIASES[cc]!=short):
            raise ValueError(f'Mapping requires review: {cc}, {names[cc]}, {short}, {long}')
        language,lnote = field(record.get('People and Society',{}),'Languages')
        industry,inote = field(record.get('Economy',{}),'Industries')
        crops,cnote = field(record.get('Economy',{}),'Agricultural products')
        if not any([language,industry,crops]):
            continue
        # Omit audio samples, spoken slogans and unrelated section text.
        # The field values retain the years of the underlying measurements.
        path = item.split('/',1)[1]
        yield (cc,names[cc],int(SNAPSHOT[:4]),SNAPSHOT,language,industry,crops,BASE+path,
               CREDIT,lnote,inote,cnote,key,short or long)


def build(fetch=False):
    RAW.mkdir(exist_ok=True)
    if fetch:
        request=urllib.request.Request(SOURCE,headers={'User-Agent':'Pelagos/1.0 island reference atlas'})
        with urllib.request.urlopen(request,timeout=70) as r:
            ZIP.write_bytes(r.read())
    names,codes=read_codes()
    with zipfile.ZipFile(ZIP) as archive:
        if archive.comment.decode('ascii')!=COMMIT or archive.infolist()[0].date_time[:3]!=(2026,1,22):
            raise ValueError('Expected the January 22, 2026 archive')
        records=list(profiles(archive,codes,names))
    out=RAW/'territory.sqlite'
    if out.exists():
        out.unlink()
    db=sqlite3.connect(out)
    db.executescript('''
        CREATE TABLE factbook(
            cc TEXT PRIMARY KEY, name TEXT NOT NULL, year INTEGER NOT NULL,
            snapshot TEXT NOT NULL, languages TEXT, industries TEXT, agriculture TEXT,
            url TEXT UNIQUE NOT NULL, credit TEXT NOT NULL,
            language_note TEXT, industry_note TEXT, agriculture_note TEXT,
            gec TEXT UNIQUE NOT NULL, archived_name TEXT NOT NULL
        ) WITHOUT ROWID;
    ''')
    db.executemany('INSERT INTO factbook VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',records)
    db.commit()
    print('Profiles / languages / industries / agriculture',db.execute(
        'SELECT count(*),count(languages),count(industries),count(agriculture) FROM factbook'
    ).fetchone())
    print('Omitted',sorted(set(names)-{row[0] for row in records}))
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert db.execute('SELECT gec FROM factbook WHERE cc="PF"').fetchone()[0]=='fp'
    assert db.execute('SELECT gec FROM factbook WHERE cc="AU"').fetchone()[0]=='as'
    assert db.execute('SELECT gec FROM factbook WHERE cc="AT"').fetchone()[0]=='au'
    db.close()
    out.replace(DATA/'book_territory.sqlite')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',action='store_true',help='Download the specific public-domain archive before import')
    build(parser.parse_args().fetch)
