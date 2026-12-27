"""Find remaining coordinate-tagged articles whose opening describes an island."""
import json
from pathlib import Path
import re
import sqlite3
import sys

from book_text_fetch import CACHE
from book_text_scan import cache_db


def scan_extra():
    sys.path.insert(0, str(CACHE / "lib"))
    import pyarrow.parquet as pq
    db = cache_db()
    remaining = {str(p) for p, in db.execute(
        "SELECT page FROM locations EXCEPT SELECT page FROM pages")}
    extra = sqlite3.connect(CACHE / "extra.sqlite")
    extra.executescript("""
        CREATE TABLE IF NOT EXISTS supplement(page INTEGER PRIMARY KEY,title TEXT,content TEXT);
        CREATE TABLE IF NOT EXISTS processed(shard TEXT PRIMARY KEY);
    """)
    key = re.compile(r"\b(?:island|islet|islands|islets|atoll|archipelago|cay|skerry|isle|reef)\b",re.I)
    for part in json.loads((CACHE / "enmeta.json").read_bytes()):
        name = Path(part["path"]).name
        if extra.execute("SELECT 1 FROM processed WHERE shard=?", (name,)).fetchone():
            continue
        source = pq.ParquetFile(CACHE / name)
        count = 0
        for batch in source.iter_batches(batch_size=4096, columns=["id","title","text"]):
            ids, titles, texts = batch.columns
            rows = []
            for idx, pid in enumerate(ids.to_pylist()):
                if pid in remaining:
                    body = texts[idx].as_py()
                    if body and key.search(body[:275]):
                        rows.append((int(pid), titles[idx].as_py(), body))
            count += len(rows)
            extra.executemany("INSERT OR REPLACE INTO supplement VALUES(?,?,?)",rows)
        extra.execute("INSERT INTO processed VALUES(?)", (name,))
        extra.commit()
        print(name,count,flush=True)
    extra.close()
    db.close()


if __name__ == "__main__":
    scan_extra()
