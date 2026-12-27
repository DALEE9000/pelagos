"""Collect candidate island articles and primary coordinates from static Wikimedia exports."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
import unicodedata
from urllib.parse import unquote

from book_text_fetch import ROOT, CACHE


def catalog():
    namesfile = ROOT / "data" / "names2.sqlite"
    if not namesfile.exists():
        namesfile = ROOT / "data" / "names.sqlite"
    db = sqlite3.connect(namesfile.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    return db


def article_url_title(url):
    if not url or not url.startswith("https://en.wikipedia.org/wiki/"):
        return ""
    return unquote(url.partition("/wiki/")[2].partition("#")[0]).replace("_", " ").strip()


GENERIC = re.compile(r"\b(?:island|islands|islet|islets|archipelago|atoll|isla|isle|île|ile|pulau|ilha|de|of|the)\b")


def simple_name(title):
    lowered = unicodedata.normalize("NFKD", title.casefold())
    return "".join(c for c in GENERIC.sub("", lowered) if c.isalnum())


def aliases(db):
    by_name = defaultdict(set)
    links = defaultdict(set)
    for row in db.execute("SELECT id, name,ascii,aliases,wiki FROM names"):
        gid = row["id"]
        url_name = article_url_title(row["wiki"])
        if url_name:
            links[url_name].add(gid)
        for alias in (row["name"], row["ascii"], *row["aliases"].split(",")):
            if alias and (key := simple_name(alias)) and len(key) >= 3:
                by_name[key].add(gid)
    return links, by_name


def cache_db():
    db = sqlite3.connect(CACHE / "candidates.sqlite", timeout=60)
    db.executescript("""
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = NORMAL;
        PRAGMA temp_store = MEMORY;
        CREATE TABLE IF NOT EXISTS pages (
            page INTEGER PRIMARY KEY, title TEXT, content TEXT, shard TEXT
        );
        CREATE TABLE IF NOT EXISTS complete (shard TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS locations (
            page INTEGER PRIMARY KEY, lat REAL, lon REAL, dim INTEGER
        );
    """)
    return db


def locations(db):
    if db.execute("SELECT count(*) FROM locations").fetchone()[0]:
        return
    # Do not execute the SQL file. Parse only the primary terrestrial tag fields.
    prefix = re.compile(rb"\(\d+,(\d+),'earth',1,([-\d.]+),([-\d.]+),(NULL|\d+),")
    with gzip.open(CACHE / "geo_tags.sql.gz") as f:
        def rows():
            for line in f:
                for pid, lat, lon, dim in prefix.findall(line):
                    yield int(pid), float(lat), float(lon), int(dim) if dim != b"NULL" else None
        db.executemany("INSERT OR IGNORE INTO locations VALUES(?,?,?,?)", rows())
    db.commit()
    print("Primary coordinates:", db.execute("SELECT count(*) FROM locations").fetchone()[0], flush=True)


def scan():
    sys.path.insert(0, str(CACHE / "lib"))
    import pyarrow.parquet as pq
    db = cache_db()
    links, by_name = aliases(catalog())
    locations(db)
    for shard in json.loads((CACHE / "enmeta.json").read_bytes()):
        path = CACHE / Path(shard["path"]).name
        if db.execute("SELECT 1 FROM complete WHERE shard=?", (path.name,)).fetchone():
            continue
        for _ in range(180):
            if path.exists() and path.stat().st_size == shard["size"]:
                break
            time.sleep(1)
        else:
            print("Missing", path.name, flush=True)
            continue
        count = 0
        source = pq.ParquetFile(path)
        for batch in source.iter_batches(batch_size=2048, columns=["id", "title", "text"]):
            ids, titles, texts = batch.columns
            rows = []
            for i, title in enumerate(titles.to_pylist()):
                if (title not in links and
                        simple_name(title.partition(" (")[0].partition(", ")[0]) not in by_name):
                    continue
                content = texts[i].as_py()
                if content:
                    rows.append((int(ids[i].as_py()), title, content, path.name))
            count += len(rows)
            db.executemany("INSERT OR REPLACE INTO pages VALUES(?,?,?,?)", rows)
        db.execute("INSERT INTO complete VALUES(?)", (path.name,))
        db.commit()
        print(path.name, count, "candidates", flush=True)
    db.close()


if __name__ == "__main__":
    scan()
