"""Offline row, source and matching checks for the published article extracts."""
import math
from pathlib import Path
import sqlite3
from urllib.parse import unquote

from book_text import CACHE, DB, LICENSE
from book_text_publish import ACCESS, PROSE_BAD, FIELDS, animal


def uri(path):
    return path.resolve().as_uri() + "?mode=ro&immutable=1"


def verify():
    db = sqlite3.connect(uri(DB),uri=True)
    db.row_factory = sqlite3.Row
    for prefix,filename in (("gaz","names2"),("geo","geo"),("xref","links2")):
        path = DB.parent / (filename+".sqlite")
        if not path.exists():
            path = DB.parent / (filename.removesuffix("2")+".sqlite")
        db.execute(f"ATTACH DATABASE ? AS {prefix}",(uri(path),))
    assert db.execute("PRAGMA main.quick_check").fetchone()[0]=="ok"
    assert db.execute("SELECT license FROM attribution").fetchone()[0]==LICENSE
    assert not db.execute("""
        SELECT 1 FROM articles a LEFT JOIN gaz.names n ON a.gid=n.id WHERE n.id IS NULL LIMIT 1
    """).fetchone()
    assert not db.execute("""
        SELECT 1 FROM shape_articles a
        LEFT JOIN geo.island_meta g ON a.shape=g.id LEFT JOIN xref.links l ON a.shape=l.shape
        WHERE g.name IS NULL OR l.gid IS NOT NULL LIMIT 1
    """).fetchone()
    if (CACHE / "candidates.sqlite").exists() and (CACHE / "extra.sqlite").exists():
        for alias, filename in (("main_data","candidates.sqlite"),("more","extra.sqlite")):
            db.execute(f"ATTACH DATABASE ? AS {alias}", (uri(CACHE / filename),))
    for table, key in (("articles","gid"),("shape_articles","shape")):
        if len(db.execute("PRAGMA database_list").fetchall()) >= 6:
            assert not db.execute(f"""
                SELECT 1 FROM {table} a
                LEFT JOIN main_data.pages p ON p.page=a.page
                LEFT JOIN more.supplement s ON s.page=a.page
                WHERE coalesce(p.title,s.title) IS NOT a.title LIMIT 1
            """).fetchone()
        count = spatial = 0
        for row in db.execute(f"SELECT * FROM {table}"):
            count += 1
            tag = table, row[key], row["title"]
            assert row["page"] > 0 and row["title"] and row["lead"], tag
            assert row["url"].startswith("https://en.wikipedia.org/wiki/"), tag
            assert unquote(row["url"].partition("/wiki/")[2]).replace("_"," ") == row["title"], tag
            assert row["history_url"] == (
                f"https://en.wikipedia.org/w/index.php?curid={row['page']}&action=history"), tag
            if row["offset_km"] is not None:
                spatial += 1
                assert math.isfinite(row["offset_km"]) and 0 <= row["offset_km"] <= 500, tag
            else:
                assert row["method"] == "linked" and table == "articles", tag
            passages = [row[field] for field in FIELDS if row[field]]
            assert len(set(passages)) == len(passages),tag
            for s in passages:
                assert s.endswith(".") and 28 <= len(s) <= 476 and not (ACCESS.search(s) or PROSE_BAD.search(s)), tag
                assert not any(t in s for t in ("[","{","<",">","  ","()")), tag
            if row["people"]:
                assert not animal(row["people"]), tag
        print(f"{table}: {count:,} entries, {spatial:,} coordinate matches")
    assert not db.execute("SELECT people FROM articles WHERE gid=2079184 AND people IS NOT NULL").fetchone()
    assert "tourism" in db.execute("SELECT economy FROM articles WHERE gid=5850862").fetchone()[0].lower()
    assert "Socotra" in db.execute("SELECT nature FROM articles WHERE gid=70302").fetchone()[0]
    print("All available source, link and passage checks passed.")
    db.close()


if __name__=="__main__":
    verify()
