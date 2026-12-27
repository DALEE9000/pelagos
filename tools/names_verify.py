"""Offline integrity tests for the extended gazetteer and adjacent sea labels."""
import argparse
from pathlib import Path
import sqlite3


DATA = Path(__file__).resolve().parents[1] / "data"


def uri(path):
    return path.resolve().as_uri() + "?mode=ro&immutable=1"


def verify(path, links, seas, compare=None):
    db = sqlite3.connect(uri(path), uri=True)
    db.execute("PRAGMA cache_size = -100000")
    assert db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    assert db.execute("SELECT rtreecheck('names_rtree')").fetchone()[0] == "ok"
    assert not db.execute("""
        SELECT 1 FROM names n LEFT JOIN names_rtree r ON r.id=n.id
        LEFT JOIN types k ON n.code=k.code LEFT JOIN territories t ON n.cc=t.cc
        WHERE n.lat NOT BETWEEN -90 AND 90 OR n.lon NOT BETWEEN -180 AND 180
        OR n.lat NOT BETWEEN r.minlat AND r.maxlat OR n.lon NOT BETWEEN r.minlon AND r.maxlon
        OR r.id IS NULL OR k.code IS NULL OR (n.cc!='' AND t.cc IS NULL)
        OR n.name='' OR (n.id<0 AND n.wikidata!='Q'||(-n.id))
        OR (n.population IS NULL AND n.pop_year IS NOT NULL)
        OR (n.population=0 AND n.pop_year IS NULL) LIMIT 1
    """).fetchone()
    for query in ('"Bora Bora"', 'tahiti', 'Pitcair*', '"ジャワ島"', '"大溪地"'):
        assert db.execute("SELECT rowid FROM names_fts WHERE names_fts MATCH ? LIMIT 1",
                          (query,)).fetchone(), query
    assert not db.execute("""
        SELECT 1 FROM territories WHERE
        (population IS NULL) != (pop_year IS NULL)
        OR (gdp_per_capita IS NULL) != (gdp_year IS NULL) LIMIT 1
    """).fetchone()
    n = db.execute("SELECT count(*) FROM names").fetchone()[0]
    assert n == db.execute("SELECT count(*) FROM names_rtree").fetchone()[0]
    print(f"{n:,} gazetteer features, indexes and source references verified.")
    if compare:
        db.execute("ATTACH DATABASE ? AS original", (uri(compare),))
        for table in ("names", "types", "territories"):
            for a, b in (("main", "original"), ("original", "main")):
                assert not db.execute(
                    f"SELECT * FROM {a}.{table} EXCEPT SELECT * FROM {b}.{table} LIMIT 1"
                ).fetchone(), table
        print("Rebuilt records agree with the integrated snapshot.")
    if seas.exists() and links.exists():
        db.execute("ATTACH DATABASE ? AS waters", (uri(seas),))
        db.execute("ATTACH DATABASE ? AS xref", (uri(links),))
        assert db.execute("PRAGMA waters.quick_check").fetchone()[0] == "ok"
        assert not db.execute("""
            SELECT 1 FROM waters.seas s LEFT JOIN main.names n ON s.gid=n.id
            WHERE n.id IS NULL OR s.water='' LIMIT 1
        """).fetchone()
        assert not db.execute("""
            SELECT 1 FROM xref.links l LEFT JOIN waters.seas n ON n.gid=l.gid
            LEFT JOIN waters.shape_seas g ON g.shape=l.shape
            WHERE n.water IS NOT g.water LIMIT 1
        """).fetchone()
        for gid, text in [(4033649, "South Pacific Ocean"), (5850862, "North Pacific Ocean"),
                          (1648148, "South China Sea"), (2648147, "North Sea")]:
            hit = db.execute("SELECT water FROM waters.seas WHERE gid=?", (gid,)).fetchone()
            assert hit and text in hit[0], (gid, hit)
        print("Linked point and shape sea labels agree.")
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    current = "2" if (DATA / "names2.sqlite").exists() else ""
    parser.add_argument("--db", type=Path, default=DATA / f"names{current}.sqlite")
    parser.add_argument("--links", type=Path, default=DATA / f"links{current}.sqlite")
    parser.add_argument("--seas", type=Path, default=DATA / "seas.sqlite")
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    verify(args.db, args.links, args.seas, args.compare)
