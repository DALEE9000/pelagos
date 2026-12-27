"""Publish topical Wikipedia extracts after a final pass for scope and context."""
import re
import sqlite3
from urllib.parse import quote

from book_text import DB, CACHE, WILDLIFE, extract

ACCESS = re.compile(
    r"\b(?:opening hours?|open to (?:visitors|the public|tourists)|closed to (?:visitors|the public|tourists)|"
    r"closed (?:on|from) (?:Mondays?|Tuesdays?|Wednesdays?|Thursdays?|Fridays?|Saturdays?|Sundays?)|"
    r"admission (?:costs?|fees?|is)|tickets? costs?|visiting hours?|visitors? (?:must|are|may|cannot|can)|"
    r"accessible|inaccessible|access(?:ed)? (?:only|via|to|from|by|is)|can (?:only )?be (?:visited|reached)|"
    r"permission|permit(?:ted|s)?|off[- ]limits|prohibited|forbidden|can visit|entry to|fee for|"
    r"ferr(?:ies|y) (?:operate|operates|run|runs|travel|travels|daily|service)|"
    r"opens? (?:daily|at|from|between|every)|closes? at|mon(?:day)? to fri(?:day)?|"
    r"opening times?|open (?:year.round|during|seasonally)|admission is|not allowed|"
    r"entry (?:is|requires)|entry fee|is only (?:reached|served)|is served by (?:a |the )?ferry|"
    r"not open to|must (?:obtain|request|apply)|may not (?:enter|visit|land)|"
    r"visits? (?:are|is) (?:restricted|limited|allowed)|best time to visit|time of writing)\b",re.I)
LIFE = re.compile(
    r"\b(?:feral|extinct|native plants?|wildlife|birdlife|subspecies|wild population|habitats?|"
    r"migratory|migrating|mammals?|vertebrates?|insects?|snakes?|monkeys|kangaroos?|deer|hares?|"
    r"wallab(?:y|ies)|lizards?|iguanas?|geckos?|viper|salamanders?|reptiles?|dugong|macaws?|"
    r"fish|wolves|foxes|weasels?|pigs?|sheep|raccoon|tortoise|mice|rats?|cats?|bears?|horses?|"
    r"bison|mongeese|mongooses?|cattle|cows?|zoos?|habitat|chicks?|hatching|burrows?|"
    r"sea (?:lions?|otters?)|crustaceans?|corals?|seagulls?|petrels?|shearwaters?|albatross\w*|"
    r"eagles?|thrush|warblers?|terns?|gannets?|pigeons?|choughs?|fulmars?|squirrels?|geese|"
    r"roosting|swans?|ducks?|cranes?|parrots?|auklets?|kittiwakes?|hawks?|falcons?|boobies|"
    r"snails?|tigers?|starfish|mussels?|invasive|vegetation|sharks?|crocodiles?|algae|spiders?|"
    r"wild population|extinction|plovers?|native fauna|nesting|butterflies|gorillas?|dormice|"
    r"octopus|musk oxen|moose|macaques?|walrus|mouflons?|mating pairs|pairs|"
    r"kākāpō|kakapo|kōkako|mallards?|peacocks?|toads?|adders?|peafowl|"
    r"endemic|murres?|dragons?|vultures?|filter feeders?|booby|cottontails?|tarsiers?|"
    r"raptors?|herons?|skinks?|sparrows?|crayfish|songbirds?|marsupials?|owls?)\b",re.I)
NATURAL_COLONY = re.compile(
    r"\b(?:colony of (?!settlers|lepers|people|prisoners|exiles|the|former|British|French|Spain|Portugal|"
    r"Great Britain|Germany|New [A-Z]|Queensland|Victoria|South Australia)|largest colony|rookery|"
    r"one of the largest colonies|breeding|nesting|rookeries|pairs of|bird census|wild population)\b",re.I)
WRONG = re.compile(r"\b(?:airport|heliport|monument|chapel|shrine|lighthouse|church|light|resort|festival|"
                   r"sanctuary|refuge|park|fort|centre|museum|subregion|transit|reserve|heights|first nation|"
                   r"geography of|tsunami|eruption|conservation area|protected area|congressional district)\b",re.I)
PROSE_BAD = re.compile(r"(?:\b(?:ISBN|ISSN|doi:|citations? needed|may refer to|can refer to|citation required|"
                        r"Wikimedia|Wikipedia|Accessed on|retrieved from|citation needed|copyright|no longer available|"
                        r"Archive[d]? from|map scale|see below|see above|see table|as mentioned above|"
                        r"see text|The following list|Text taken from|should be noted that|see chart|mythical third-century|"
                        r"hostile blacks|inhabited by cannibals|inhabited by islands|"
                        r"on the following page)\b|@[a-z0-9]+\.[a-z]|\b\d{1,2}\s?(?:a\.m\.|p\.m\.))",re.I)
SKIP_EXTRA = {
    # Ambiguous or neighboring features highlighted during manual comparison.
    "Little Stony Petrel Island", "South West Petrel Island", "Isla San Lorenzo Sur",
    "Château d'If", "Santa Maria degli Angeli, Murano", "Finlaggan", "Harumi Futo",
    "North and South Brother Islands (Connecticut)", "Sugar Island 37A",
}
FIELDS = ("lead","history","people","economy","nature")


def animal(text):
    return WILDLIFE.search(text) or LIFE.search(text) or NATURAL_COLONY.search(text)


def clean_prose(row):
    if row["page"] == 1677921:
        # The second sentence conflates the baseline and the measurement year.
        row["lead"] = row["lead"].partition(". ")[0].rstrip(".") + "."
    if row.get("gid")==8180094:
        # A historic name is presented without context in this export.
        return None
    for key in FIELDS:
        s = row.get(key)
        if not s:
            continue
        # Drop a suspect sentence and any dependents after it. Never splice a
        # passage across a missing sentence.
        sentences = re.split(r"(?<=[a-z0-9)]\.) (?=[A-Z])", s)
        keep = []
        for piece in sentences:
            if ACCESS.search(piece) or PROSE_BAD.search(piece):
                break
            keep.append(piece)
        value = " ".join(keep)
        row[key] = value if len(value)>=28 else None
    for key in ("people","history"):
        s = row[key]
        if not s or not animal(s):
            continue
        if key=="history" and not re.search("population|colon(?:y|ies)|species|established|discovered",s,re.I):
            continue
        if not row["nature"] and not re.search(r"\b(?:wars?|military|captain|governors?|sailors?|priests?|"
                                               r"farmers?|census of people|tourists?|ethnic|tribal)\b",s,re.I):
            if re.search("nesting|colon(?:y|ies)|species|wildlife|habitat|breeding|pairs|birdlife|endemic",s,re.I):
                row["nature"] = s
        row[key] = None
    if row["people"] and re.search(
        r"\b(?:host[s]? (?:the|a|an)|population of (?!the |this |about |over |just |more |under |"
        r"around |almost |nearly |less |only |roughly |some |a |up to |at least |[A-Z\d]|"
        r"two |three |four |five |six |seven |eight |nine |ten |one |zero|"
        r"approximately |that |no |between |islanders|residents|people|workers|settlers|fishermen)"
        r"[a-z])", row["people"]):
        row["people"] = None
    if row["history"] and re.search(r"\b(?:song|album|film|episode|TV series)\b",row["history"],re.I):
        row["history"] = None
    if not row["lead"]:
        for field in ("nature","history","people","economy"):
            if row[field]:
                row["lead"],row[field] = row[field],None
                break
    kept = []
    for field in FIELDS:
        passage = row[field]
        if passage and any(passage in other for other in kept):
            row[field] = None
        elif passage:
            kept.append(passage)
    return row if row["lead"] else None


def extras(db):
    raw = sqlite3.connect(CACHE / "candidates.sqlite")
    raw.execute("ATTACH DATABASE ? AS extra",(str(CACHE / "extra.sqlite"),))
    raw.execute("ATTACH DATABASE ? AS x",(str(CACHE / "matches.sqlite"),))
    for kind,ident,page,km,method,title in raw.execute(
            "SELECT * FROM x.candidates ORDER BY kind,km,id"):
        if title in SKIP_EXTRA or WRONG.search(title):
            continue
        target = "articles" if kind=="name" else "shape_articles"
        key = "gid" if kind=="name" else "shape"
        if db.execute(f"SELECT 1 FROM {target} WHERE {key}=? OR page=?",(ident,page)).fetchone():
            continue
        existing = db.execute("SELECT * FROM articles WHERE page=?",(page,)).fetchone()
        if existing:
            values = tuple(existing)[1:9]
        else:
            body = raw.execute("""
                SELECT content FROM pages WHERE page=?
                UNION ALL SELECT content FROM extra.supplement WHERE page=?
            """,(page,page)).fetchone()[0]
            excerpts = extract(body,title)
            if not excerpts:
                continue
            url = "https://en.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="(),-'")
            history_url = f"https://en.wikipedia.org/w/index.php?curid={page}&action=history"
            values = (title,url,history_url,*(excerpts.get(k) for k in FIELDS))
        db.execute(f"INSERT INTO {target} VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (ident,*values,page,method,km))
    raw.close()


def publish(out=DB):
    tmp = out.with_suffix(".staging")
    tmp.unlink(missing_ok=True)
    source = sqlite3.connect((CACHE/"final.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)
    dest = sqlite3.connect(tmp)
    source.backup(dest)
    source.close()
    dest.row_factory = sqlite3.Row
    dest.execute("""
        CREATE TABLE shape_articles(
            shape INTEGER PRIMARY KEY,title TEXT NOT NULL,url TEXT NOT NULL,history_url TEXT NOT NULL,
            lead TEXT NOT NULL,history TEXT,people TEXT,economy TEXT,nature TEXT,
            page INTEGER UNIQUE,method TEXT,offset_km REAL
        )
    """)
    extras(dest)
    for table,key in (("articles","gid"),("shape_articles","shape")):
        for rec in dest.execute(f"SELECT * FROM {table}").fetchall():
            row = clean_prose(dict(rec))
            if row is None:
                dest.execute(f"DELETE FROM {table} WHERE {key}=?",(rec[key],))
            else:
                dest.execute(f"UPDATE {table} SET lead=?,history=?,people=?,economy=?,nature=? WHERE {key}=?",
                             (*(row[k] for k in FIELDS),row[key]))
        print(table)
        for stats in dest.execute(f"""
            SELECT method,count(*),count(history),count(people),count(economy),count(nature)
            FROM {table} GROUP BY method
        """):
            print(tuple(stats))
    print("Unique sources",dest.execute("SELECT count(*) FROM (SELECT page FROM articles UNION SELECT page FROM shape_articles)").fetchone()[0])
    dest.commit()
    assert dest.execute("PRAGMA quick_check").fetchone()[0]=="ok"
    assert not dest.execute("SELECT people FROM articles WHERE gid=2079184 AND people IS NOT NULL").fetchone()
    dest.close()
    tmp.replace(out)


if __name__=="__main__":
    publish()
