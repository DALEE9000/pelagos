"""Integrity, provenance, overlap and content checks for multilingual notes."""
from collections import Counter
from pathlib import Path
import argparse
import re
import sqlite3
from local_text_fetch import ROOT, RAW
from local_text_build import TABLES


def verify(path):
    db=sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)
    db.row_factory=sqlite3.Row
    assert db.execute("PRAGMA quick_check").fetchone()[0]=="ok"
    assert not db.execute("SELECT key FROM local_articles INNER JOIN local_stubs USING(key) LIMIT 1").fetchone()
    languages={r[0] for r in db.execute("SELECT lang FROM sources WHERE snapshot='2023-11-01' AND license LIKE '%by-sa/4.0/'")}
    evidence=RAW/"matches.sqlite"
    if evidence.exists():
        db.execute("ATTACH DATABASE ? AS raw",(evidence.as_uri()+"?mode=ro",))
        assert not db.execute("""SELECT 1 FROM sources s LEFT JOIN raw.complete c USING(lang)
            WHERE c.lang IS NULL OR c.geo_digest<>s.geo_digest OR c.props_digest<>s.props_digest LIMIT 1""").fetchone()
    for table in TABLES:
        article=table=="local_articles"
        if evidence.exists():
            assert not db.execute(f"""SELECT x.key FROM {table} x LEFT JOIN raw.pages p
                ON p.lang=x.lang AND p.page=x.page LEFT JOIN raw.eligible e ON e.key=x.key
                WHERE e.key IS NULL OR p.key IS NULL OR x.key<>p.key OR x.title<>p.title OR
                p.method<>x.method OR p.url<>x.url OR p.history_url<>x.history_url LIMIT 1""").fetchone()
        totals=Counter()
        langs=Counter()
        issues=Counter()
        examples={}
        for row in db.execute(f"SELECT * FROM {table}"):
            assert row["lang"] in languages and row["lead"] and row["title"]
            assert bool(row["score"]>=20)==article
            assert row["url"].startswith(f"https://{row['lang']}.wikipedia.org/wiki/")
            assert str(row["page"]) in row["history_url"]
            assert row["method"] in ("name + coordinates","Wikidata","Wikidata + coordinates")
            assert (row["method"]=="Wikidata")==(row["offset_km"] is None)
            assert row["method"]!="name + coordinates" or row["offset_km"]<=12
            assert row["lang"]!="ceb" or not article
            if not article and row["lang"]=="ceb":
                assert row["english"]
            langs[row["lang"]]+=1
            totals.update(["total",row["method"]])
            if not article:
                totals["admin only" if row["score"]==1 else "richer"]+=1
            excerpts=[]
            for k in ("lead","history","people","economy","nature","english"):
                if row[k]:
                    totals[k]+=1
                    excerpts.append(row[k])
            if len(excerpts)!=len(set(excerpts)):
                issues["duplicate"]+=1
                examples.setdefault("duplicate",row["key"])
            contents=" ".join(excerpts)
            for label,pattern in (
                ("markup",r"[\[\]{}|�]|https?://"),
                ("empty",r"\(\)|（）|\s{2,}"),
                ("units",r"\b(?:area är|sträcker sig|pinta-ala on|pinta-ala on noin|de longueur pour une largeur approximative de) (?:hektar|kilometer|neliökilometriä|km)\b"),
                ("fragments",r"\b(?:du|de|environ|sur|approximative|largeur) \.|Bangka Belitung di perairan Islands"),
                ("boilerplate",r"Årsmedeltemperaturen|Tim Kerja Pusat KKP|Ang kasarangang giiniton|Secara astronomis"),
            ):
                if re.search(pattern,contents):
                    issues[label]+=1
                    examples.setdefault(label,row["key"])
        print(table,"languages",dict(sorted(langs.items())),flush=True)
        print(table,"totals",dict(totals),flush=True)
        print(table,"manual review",dict(issues),examples,flush=True)
    db.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft",action="store_true")
    args=parser.parse_args()
    verify(RAW/"draft.sqlite" if args.draft else ROOT/"data"/"local_text.sqlite")
