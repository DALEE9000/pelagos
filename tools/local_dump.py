"""Wikidata wb_items_per_site SQL dump, CC0. Restrict to the atlas's island entities."""
import gzip,sqlite3,re
from local_qids import ids,RAW
wanted={q[1:].encode():(n,q) for q,n in ids().items()}
def rows():
    with gzip.open(RAW/'wb_items_per_site.sql.gz') as src:
        for line in src:
            if not line.startswith(b'('):continue
            _,entity,site,title=line.split(b',',3)
            if entity not in wanted or not site.endswith(b"wiki'"):continue
            lang=site[1:-5].decode().replace('_','-')
            if not re.fullmatch(r'[a-z]{2,3}(?:-[a-z]+)?|simple',lang):continue
            title=title.rstrip()[1:-3].decode().replace("\\'","'").replace('\\\\','\\').replace('\\"','"')
            yield *wanted[entity],lang,title
c=sqlite3.connect(RAW/'dump_links.sqlite')
c.executescript('DROP TABLE IF EXISTS links; CREATE TABLE links(gid INTEGER,qid TEXT,lang TEXT,title TEXT,PRIMARY KEY(gid,lang)) WITHOUT ROWID;')
c.executemany('INSERT OR IGNORE INTO links VALUES(?,?,?,?)',rows())
c.execute('CREATE INDEX bylang ON links(lang,title)')
c.commit()
print(c.execute('SELECT count(distinct gid),count(*) from links').fetchone())
print(list(c.execute('SELECT lang,count(*) n FROM links GROUP BY lang ORDER BY n DESC LIMIT 25')))
c.close()
