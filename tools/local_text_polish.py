"""Final cross-language pass over the selected material before publishing."""
from pathlib import Path
from collections import Counter
import re
import sqlite3

from local_text_fetch import ROOT
from local_text_templates import extra_english


EXCLUDE=re.compile(
    r"\b(?:é (?:um bairro|uma cidade|uma freguesia|um município)|"
    r"es (?:un barrio|una ciudad|una localidad|un municipio)|"
    r"est (?:une ville|une commune|un village|une municipalité|une localité)|"
    r"ist (?:eine Stadt|eine Gemeinde|ein Ortsteil|ein Dorf|eine Ortschaft)|"
    r"är (?:en halvö|en stad|en sjö|en vik|ett samhälle)|"
    r"er (?:en by|en kommune|ei bygd|en landsby)|"
    r"adalah (?:sebuah )?(?:kota|desa|kabupaten)|"
    r"— (?:город|деревня|село|район|посёлок))\b|"
    r"是南極洲的岩石|是南极洲的岩石|是[^。，]{0,10}城市，|是[^。，]{0,10}市镇，|"
    r"^(?:列表|分类|分類|Liste |Lista |List |Запрос |Категория:|El [Pp]arque nacional|"
    r"Le [Pp]arc national|[Ll]a [Rr]éserve naturelle|Die Gemeinde |Die Stadt |Elle se |"
    r"Cette île |Les communes |Il s’agit de la ville|Elle est |Il est |Située à |C'est une )"
)
JUNK=re.compile(
    r"\b(?:www|https?|ISBN|GeoNames|Lsjbot|WP):|\(\s*\)|（）|[\[\]{}|�]|"
    r"\b(?:sur environ de|largeur approximative de\.|sur une superficie de\.|environ de longueur|"
    r"est de et|à environ de |est située à de |est situé à de |hauteur de et |pour de large|"
    r"eine Fläche von und |ist etwa lang|gehört zur Gemeinde in der |"
    r"tiene una superficie de y |está a unos de |de longitud por de anchura|"
    r"Bangka Belitung di perairan Islands|à de la |à de l['’]|sur de longueur|une longueur de,|de pour une largeur|"
    r"une superficie de[,.;]|une superficie d['’][.,;]|longue de[,.;]|de large[ ]+et de long)"
)


def clean(text,lang):
    if not text:
        return text
    if lang=="fr":
        text=re.sub(r"\bL([Îî]le)\b",r"L’\1",text)
        text=re.sub(r"\b([lLdD])([îÎ]lots?)\b",r"\1’\2",text)
    text=re.sub(r"\s+([,。])",r"\1",text)
    text=re.sub(r"\(\s*(?:Thai|jap\.|russisch|bengalisch|portugiesisch|chinesisch|norwegisch|indonesisch|französisch|franz\.|englisch|engl\.)\s*:\s*,\s*","(",text)
    text=re.sub(r"\s+\((?:en|in|auf|em)\s+\)", "", text)
    text=re.sub(r"\s*\((?:en|en anglais|en norvégien|en français|en russe|deutsch|oder|em|em inglês)\s*:?\s*\)", "", text)
    if JUNK.search(text):
        return None
    parts=re.split(r"(?<=[。！？])|(?<=[.?!]) (?=[A-ZÀ-Þ])",text) if lang not in ("ja","zh") else re.split(r"(?<=[。！？])",text)
    if len(parts)>1 and len(set(parts))!=len(parts):
        text=("" if lang in ("ja","zh") else " ").join(dict.fromkeys(parts)).strip()
    return text


def polish(db):
    """Run only on a new, unpublished database."""
    stats=Counter()
    db.execute("UPDATE local_stubs SET lead=replace(replace(lead,'  ',' '),'  ',' ') WHERE lang='ceb' AND instr(lead,'  ')")
    for table in ("local_articles","local_stubs"):
        sql=f"SELECT key,lang,lead,history,people,economy,nature,english,score FROM {table} WHERE lang<>'ceb'"
        for key,lang,*raw,score in db.execute(sql).fetchall():
            out=[]
            for original in raw:
                item=clean(original,lang)
                if item and item in out:
                    item=None
                out.append(item)
            if not out[0] or EXCLUDE.search(out[0][:190]):
                db.execute(f"DELETE FROM {table} WHERE key=?",(key,))
                stats["rejected"]+=1
                continue
            if lang in ("de","fr","es","pt"):
                out[-1]=" ".join(extra_english(lang," ".join(x for x in out[:-1] if x))) or None
            if out!=raw:
                db.execute(f"""UPDATE {table} SET lead=?,history=?,people=?,economy=?,nature=?,english=?
                            WHERE key=?""",(*out,key))
                stats["cleaned"]+=1
    print("Final review",dict(stats),flush=True)


if __name__=="__main__":
    db=sqlite3.connect((ROOT/"data"/"local_text.sqlite").as_uri()+"?mode=rw",uri=True)
    with db:
        polish(db)
    db.close()
