"""Create an unpublished draft or an atomically published supplement."""
import argparse
import sqlite3
from deep_text_fetch import ROOT,RAW,init
import deep_text_records as archives
import deep_text_articles as articles


def verify(out,src):
    keys={k for k, in src.execute("SELECT key FROM wanted")}
    assert len(keys)==109436
    assert out.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert not out.execute("SELECT 1 FROM deep_articles JOIN deep_records USING(key) LIMIT 1").fetchone()
    for table in ["deep_articles","deep_records"]:
        assert not {k for k, in out.execute(f"SELECT key FROM {table}")}-keys
        print(table,out.execute(f"SELECT count(*),count(DISTINCT url) FROM {table}").fetchone())
    print("topics",out.execute("SELECT count(history),count(people),count(economy),count(nature),count(english) FROM deep_articles").fetchone())
    assert not out.execute("SELECT 1 FROM deep_articles LEFT JOIN revisions USING(key) WHERE revisions.revid IS NULL OR url NOT LIKE '%oldid='||revid").fetchone()
    assert not out.execute("""SELECT 1 FROM deep_records WHERE history IS NULL OR length(history)<55 OR url NOT LIKE 'https://%' OR license IS NULL""").fetchone()
    assert not out.execute("""SELECT 1 FROM deep_articles WHERE length(lead)<10 OR lead LIKE '%http%' OR lead LIKE '%{{%' OR lead LIKE '%[%'""").fetchone()


def build(draft):
    src=init()
    dst=RAW/"draft.sqlite" if draft else ROOT/"data"/"deep_text.sqlite"
    tmp=dst.with_suffix(".building")
    out=sqlite3.connect(tmp)
    with out:
        for table in ("deep_articles","sources","deep_records","revisions"):
            out.execute("DROP TABLE IF EXISTS "+table)
        articles.insert(out,src)
        known={k for k, in out.execute("SELECT key FROM deep_articles")}
        keys={k for k, in src.execute("SELECT key FROM wanted")}-known
        archives.insert(out,keys)
    verify(out,src)
    out.close()
    src.close()
    tmp.replace(dst)


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--draft",action="store_true")
    build(args.parse_args().draft)
