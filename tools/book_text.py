"""Match island entities to a fixed Wikipedia snapshot and select topical passages."""
from collections import Counter
from dataclasses import dataclass
from math import radians, cos, sin, asin, sqrt
from pathlib import Path
import argparse
import html
import re
import sqlite3
from urllib.parse import quote

from book_text_fetch import CACHE, ROOT, REVISION, REPO
from book_text_scan import aliases, catalog, simple_name

DB = ROOT / "data" / "book_text.sqlite"
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
STOP = re.compile(r"^(?:See also|Maps?|Notes|Bibliography|References?|External links|Further reading|Sources|Citations|Footnotes|Gallery|Works cited|Literature)(?: and .*)?$",re.I)
BAD_INTRO = re.compile(
    r"\b(?:may refer to|may also refer to|can refer to|may stand for|(?:is|was) the name (?:of|given to) (?:two|several|numerous)|disambiguation)\b", re.I)
ISLAND = re.compile(r"\b(?:islands?|islets?|isles?|cays?|atolls?|motus?|skerries|skerry|archipelagos?|reefs?|rocks?)\b", re.I)
SUBJECT = re.compile(
    r"\b(?:is|are|was|were|forms?|comprises?)\s+(?:an?|the)?\s*"
    r"(?:(?!\b(?:on|in|off|near|from|of)\b)[\w\-’]+\s+){0,6}"
    r"(?:islands?|islets?|isles?|cays?|atolls?|motus?|skerries|skerry|archipelagos?|reefs?|rocks?)\b", re.I)
OTHER = re.compile(
    r"\b(?:is|was|are|were)\s+(?:an?|the)\s+(?:[\w-]+\s+){0,4}"
    r"(?:band|film|song|album|book|novel|politician|musician|actor|station|ship|class|genus|species|"
    r"airport|airline|village|hotel|town|city|district|province|municipality|lighthouse|school|footballer|"
    r"bay|stream|channel|street|park|lake|mountain|river|settlement|strait|waterway)\b", re.I)
APPOSITIVE = re.compile(
    r",\s+(?:an?|the) (?:[\w-]+ ){0,3}(?:islands?|islets?|cays?|atolls?|skerries|archipelagos?)[, ]", re.I)


def distance(a, b, c, d):
    a,c = radians(a), radians(c)
    h = sin((a-c)/2)**2 + cos(a)*cos(c)*sin(radians(b-d)/2)**2
    return 12742.018*asin(sqrt(min(1,h)))


def join_candidates(db, names, mappings):
    """Use exact supplied article URLs first, then named spatial coincidences."""
    direct, by_name = mappings
    metadata = {r["id"]:r for r in names.execute("SELECT id,lat,lon,code FROM names")}
    base = ROOT / "data"
    suffix = "2" if (base / "links2.sqlite").exists() else ""
    areas = {}
    for schema, filename in (("xref", "links"+suffix),("geo","geo")):
        path = base / (filename+".sqlite")
        if path.exists():
            names.execute(f"ATTACH DATABASE ? AS {schema}",(path.as_uri()+"?mode=ro&immutable=1",))
    if len(names.execute("PRAGMA database_list").fetchall()) == 3:
        areas = dict(names.execute("SELECT l.gid,g.area FROM xref.links l JOIN geo.island_meta g ON g.id=l.shape"))
    scored = []
    for page,title,intro,lat,lon,dim in db.execute("""
        SELECT p.page,p.title,substr(p.content,1,750),l.lat,l.lon,l.dim
        FROM pages p LEFT JOIN locations l USING (page)
    """):
        linked = direct.get(title, set())
        if not linked and lat is None:
            continue
        start = intro.partition("\n")[0][:500]
        if BAD_INTRO.search(start) or not ISLAND.search(start):
            continue
        noun = SUBJECT.search(start[:340]) or APPOSITIVE.search(start[:260])
        if not noun and OTHER.search(start[:220]):
            continue
        core = title.partition(" (")[0].partition(", ")[0]
        nearby = by_name.get(simple_name(core), set()) if lat is not None and noun else set()
        if "disambiguation" in title.lower() or title.startswith(("List of ", "History of ", "Battle of ")):
            continue
        for gid in linked | nearby:
            n = metadata[gid]
            group = n["code"] in ("ISLS","ATOL")
            area = areas.get(gid) or 0
            if lat is None:
                if len(linked) != 1 or not (noun or ISLAND.search(title)):
                    continue
                km, level = None, 2
            else:
                km = distance(lat,lon,n["lat"],n["lon"])
                if gid in linked:
                    radius = max(100 if group else 12, min(450,sqrt(area)*1.2))
                    if dim:
                        radius = max(radius,min(150,dim/1500))
                    if km > radius:
                        continue
                    level = 0
                else:
                    if km > max(6 if group else 2.5,min(50,sqrt(area)*.8)):
                        continue
                    # A town, a province, a region or a hotel may be named
                    # after the island where it is situated.
                    if OTHER.search(start[:180]) or not noun:
                        continue
                    if not group and re.search(r"\b(?:islands|archipelago|islets)\b",noun.group(),re.I):
                        continue
                    level = 1
            scored.append((level,km or 0,page,gid,km,title))
    used_pages,used_gids = set(),set()
    for level,_,page,gid,km,title in sorted(scored):
        if gid in used_gids or page in used_pages:
            continue
        used_pages.add(page)
        used_gids.add(gid)
        yield gid,page,title,km,("linked + coordinates","alias + coordinates","linked")[level]


TOPICS = {
    "history": (
        r"history|etymolog|archaeolog|early|settlement|prehistory|discovery|colonial|exploration",
        r"archaeolog\w*|prehistoric|ancient|artifacts?|artefacts?|pottery|excavat\w*|ruins?|"
        r"first (?:recorded|known|sighted|mapped|charted|settled|discovered|inhabited|visited|landed)|"
        r"named (?:by|for|after)|name (?:comes|derives|originates|is derived)|"
        r"discovered|explorers?|expedition|shipwreck\w*|whalers?|pirates?|voyage|settlers?|"
        r"colon(?:y|ies|ial|i[sz]\w+)|conquer\w*|independence|established|annex\w*|"
        r"human settlement|colonists?|settled in|sighted|charted|history of|"
        r"invasion|fortress|battle|invaded|occupied|military|World War [I12]+|dynasty|"
        r"(?:\d{1,2}(?:st|nd|rd|th) centur(?:y|ies))|BCE?|Neolithic|Bronze Age|Iron Age"),
    "people": (
        r"populat|settlements?|demograph|culture|people|society|inhabitants?|languages?|religion",
        r"population|populated|inhabitants?|inhabited|residents?|uninhabited|unpopulated|"
        r"census|live[sd]? (?:in|on) the island|permanent (?:residents?|settlement)|"
        r"indigenous (?:people|population|communities|language)|"
        r"(?:official|native|local|most common|main|spoken) languages?|"
        r"language (?:is|was|spoken)|speak(?:s|ers)? (?:the |a )?[A-Z][a-z]+|"
        r"traditional (?:culture|custom|music|dance|ceremon\w+)|main village|"
        r"religion|local (?:community|people|customs)|festivals?|islanders|permanent settlement"),
    "economy": (
        r"econom|industr|agricultur|commerce|touris|livelihood|fisheries|fishing|trade|manufactur|mining",
        r"economy|economic (?:activity|activities|mainstay|development|growth|base)|"
        r"livelihoods?|source of (?:income|revenue|employment)|income|GDP|gross domestic product|"
        r"agricultur\w*|cultivation|harvest(?:ing|ed)|crops?|plantations?|farming|farmers?|"
        r"animal husbandry|cattle|sheep farming|fisheries|fishermen|fishing (?:village|industry|communities|port|and|is)|"
        r"tourism|tourist (?:industry|destination|resort)|industr(?:y|ies)|main occupations|"
        r"manufacturing|export\w*|imports?|industrial|quarries|quarrying|mining|trade (?:in|with)|"
        r"trading (?:post|port|centre|center)|commercial (?:fishing|port)|aquaculture|"
        r"salt production|pearl diving|coconut palms?|copra|guano (?:mining|deposits|extraction)"),
    "nature": (
        r"wildlife|flora|fauna|ecolog|habitat|environment|geolog|biodiversity|conservation|biology|natural history|climate|geography",
        r"volcan(?:o|ic|oes|ism)|eruption|caldera|lava|basalt|glaciers?|tectonic|"
        r"coral reefs?|limestone|sand dunes?|rainforests?|mangroves?|seagrass|"
        r"nature reserve|wildlife|protected area|conservation|national park|World Heritage Site|"
        r"endemic|endangered|species|seabirds?|penguins?|sea lions?|seals?|whales?|turtles?|"
        r"Nesting|breeding|Important Bird Area|biodiversity|native (?:birds|trees|plants)|habitat|"
        r"tropical climate|monsoon|wetlands?|typhoons?|hurricanes?|cyclones?|earthquakes?|tsunami"),
}
TOPICS = {name:(re.compile(head,re.I),re.compile(r"\b(?:"+kw+r")\b",re.I)) for name,(head,kw) in TOPICS.items()}
DATES = re.compile(r"\b(?:1[0-9]{3}|20[0-2]\d|\d{1,2}(?:st|nd|rd|th) century|BC|BCE|CE)\b")
ABBR = re.compile(r"\b(?:(?:[A-Z]\.){1,4}|Mr\.|Mrs\.|Dr\.|St\.|Mt\.|Capt\.|Rev\.|Prof\.|Lt\.|Gen\.|Jr\.|Sr\.|e\.g\.|i\.e\.|c\.|ca\.)")
BREAK = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Þ0-9“\"])|(?<=[a-z]\.)(?=[A-Z])")
ORPHAN = re.compile(
    r"^(?:He|She|They|Them|His|Her|Their|Its|It|Him|There|These|This|Those|That|Such|Here|Today|"
    r"Another|Both|Others|Also|And|But|Yet|More|As a result|Although|While|However|Additionally|Moreover|"
    r"Furthermore|Since then|Afterwards|In contrast|By then|At that time|In addition|In fact|For example|"
    r"The (?:latter|former|second|third|other|same)|Nevertheless|Following this|Eventually|Meanwhile|"
    r"Later|Subsequently|Previously|Therefore|Consequently|Thus|Accordingly|During this)\b")
BAD = re.compile(
    r"http|[{}<>\[\]|=]|\\|\s[.,]|, *[,.;:]|:\s*\)|\(\W*\)|\.{2,}|"
    r"\b(?:approximately|roughly|approximately|around|about|or|of|and|is|were|to|at|between|as|from|the|has|was|with|by|in|a|an|its|are)\.$|"
    r"\b(?:citation needed|disambiguation|better source|when\?|who\?|according to the |see also|pictured|read more|"
    r"one of the following|the table|below:|above:|as follows|under construction|current(?:ly)?|recent(?:ly)?|"
    r"next year|last year|202[4-9]|today|nowadays|topographic map|Angewandte Geodäsie|"
    r"based on this|this species|that species|earlier mentioned|this time|these figures|this number|"
    r"the first inhabitants Indigenous|allowed ashore|permission .*visit|illegal to visit|the previous section)\b", re.I)
FRAGMENT = re.compile(r"^(?:(?:First |So )?(?:Named|Mapped|Charted|Discovered|Sighted|Photographed|Surveyed) (?:by|in|from|after|for|during)|"
                      r"The same |With an area of \.|Like the |All of the following|No\. |"
                      r"The following |Following the |The remaining |For this reason|Only one of these|As such|Originally called)",re.I)
WILDLIFE = re.compile(r"\b(?:animals?|flora|fauna|birds?|species|nesting|breeding|whales?|seals?|gulls?|puffins?|"
                      r"penguins?|seabirds?|reptiles?|rabbits?|fishes|fish|cormorants?|terns?|doves?|bats?|"
                      r"dolphins?|wildlife|wolves|turtles?|mammals?|plants?|petrels?|rodents?|foxes|goats?|crabs?)\b",re.I)
HUMANS = re.compile(r"\b(?:people|human|inhabitants?|uninhabited|unpopulated|inhabited by|residents?|islanders|settlers|census)\b",re.I)
PLACE = re.compile(r"\b(?:the|this|on|an?)\s+(?:(?:small|main|inhabited|uninhabited) )?(?:islands?|islets?|atoll|archipelago|cay|isle)\b",re.I)
LOCATION = re.compile(r"\b(?:lies?|located|situated|part of|shore|coast|coastline|north|south|east|west|sea|ocean|"
                      r"lake|river|bay|region|latitude|longitude|territory|shore|largest|near|between)\b",re.I)
ECON_STRONG = re.compile(r"\b(?:econom\w*|income|industr(?:y|ies)|livelihoods?|agricultur\w*|subsistence|employment|"
                         r"manufactur\w*|fishing village|tourism|trading|produc\w*|plantations?|farm\w*|cultivat\w*|"
                         r"fisheries|GDP|export\w*|commercial)\b",re.I)
PEOPLE_STRONG = re.compile(r"\b(?:population (?:of|was|is|has|in)|inhabitants of|uninhabited|unpopulated|permanent inhabitants?|"
                           r"inhabited by|permanent residents?|total population|people (?:live|lived)|official language|"
                           r"residents? (?:live|lived)|(?:\d+|no) (?:people|residents?|inhabitants?))\b",re.I)


def sanitize(text):
    """Reject missing quantities and fragments left by wiki-template stripping."""
    s = html.unescape(text.replace("\xa0"," ")).strip()
    s = re.sub(r"\s*\((?:[^()]*?)(?:; *;|: *\)|; *, *|, *or historically *\))[^()]*\)", "", s)
    s = re.sub(r"\s*\([^()]{0,100}: *\)", "", s)
    s = re.sub(r", (?:with|covering) (?:a total |an? )?(?:land )?area of(?: about)? +\.$",".",s)
    s = re.sub(r", (?:which is )?(?:approximately|about) +\.$",".",s)
    s = re.sub(r"\s*\([\s/;,.:–—-]*\)", "", s)
    s = re.sub(r"\(\s*[,;:]\s*", "(", s)
    s = re.sub(r"\s*[,;:]\s*\)", ")", s)
    s = re.sub(r"(?i)\b(?:approximately|roughly|around|about|some|nearly|just|over)\s{2,}"
               r"(?=(?:north|south|east|west|off the coast))","",s)
    s = re.sub(r"(?i)\b(a|the|an)  +(?=(?:island|atoll|islet|archipelago)\b)",r"\1 ",s)
    s = re.sub(r"(?i)\b(?:island|islet)  +long and  +wide, ",lambda m:m.group().split()[0]+", ",s)
    s = re.sub(r"\b(lying|located|and|is|lies|situated|approximately)  +(?=(?:north|south|west|east))",r"\1 ",s)
    s = re.sub(r"\b(of|near|between)  +(?=[A-Z])",r"\1 ",s)
    s = re.sub(r", +(?:high|long|wide),",",",s)
    s = re.sub(r"\bthe  +wide (?=[A-Z])","the ",s)
    s = re.sub(r"\b(km|m|mi)2\b",r"\1²",s)
    s = re.sub(r"\b(islanders), are\b",r"\1 are",s)
    s = re.sub(r"\. they ", ". They ",s)
    s = re.sub(r"\ba (island|atoll|islet|archipelago)\b",r"an \1",s)
    s = re.sub(r"([,;]) {2,}(?![.,;])",r"\1 ",s)
    if "  " in s or BAD.search(s) or not 28 <= len(s) <= 390:
        return None
    if not s[0].isupper() or not s.endswith(".") or s.count("(") != s.count(")") or s.count('"')%2:
        return None
    if s.count("“") != s.count("”") or s.count(",")>7 or s.count(";")>1:
        return None
    if len(s.split())<5 or not any(c.islower() for c in s):
        return None
    return s


@dataclass
class Sentence:
    text: str
    heading: str
    para: int
    idx: int
    serial: int
    topics: dict


def sentences(text,title):
    heading = ""
    para = serial = 0
    for line in text.splitlines():
        value = line.strip()
        if not value:
            continue
        if STOP.fullmatch(value):
            return
        if len(value)<70 and not value.endswith((".","!","?","…",")",":","”",'"')):
            heading = value
            continue
        if not value[0].isalnum() or len(value)<35:
            continue
        line = ABBR.sub(lambda m: m.group().replace(".","\ue000"),value)
        for idx,s in enumerate(BREAK.split(line)):
            serial += 1
            if serial>240:
                return
            if serial==1 and re.match(r"^is an? (?:[\w-]+ ){0,3}(?:island|atoll|islet)\b",s):
                # The original subject sometimes consisted solely of an omitted
                # Japanese place-name template. Restore only the article title.
                s = title+" "+s
            valid = sanitize(s.replace("\ue000","."))
            if valid is None:
                continue
            topics = {name:rx.findall(valid) for name,(_,rx) in TOPICS.items()}
            yield Sentence(valid,heading,para,idx,serial,topics)
        para += 1


def extract(text,title):
    topic_name = title.partition(" (")[0].partition(", ")[0]
    stem = re.sub(r"\s+(?:Island|Islands|Islet|Atoll|Archipelago)$","",topic_name,flags=re.I).casefold()
    pool = list(sentences(text,topic_name))
    # A missing first sentence can leave a pronoun with no referent. Allow an
    # explicit restoration only where the opening clearly defines this island.
    first = text.partition(". ")[0][:350]
    if SUBJECT.search(first) and not re.search(r"\b(islands|islets)\b",first,re.I):
        for s in pool:
            if s.para==0 and s.idx==1 and re.match(
                r"^(?:It (?:lies|is|was|has|covers|forms)|Its (?:population|economy|name|area))\b",s.text
            ):
                s.text = re.sub(r"^Its\b","The island’s",re.sub(r"^It\b","The island",s.text))
    def anchor(s):
        return len(stem)>2 and stem in s.text.casefold()
    leads = [s for s in pool if not ORPHAN.search(s.text) and not FRAGMENT.search(s.text)
             and s.serial<=14 and (anchor(s) or ISLAND.search(s.text) or s.serial==1)]
    if not leads:
        return None
    def lead_score(s):
        return (18 if s.serial==1 else 0) + (6 if not s.heading else 0) + (5 if ISLAND.search(s.text) else 0) + (7 if anchor(s) else 0) + (4 if LOCATION.search(s.text) else 0) - s.serial
    lead = max(leads,key=lead_score)
    selected = {lead.serial}
    results = {"lead":lead.text}
    scores = []
    for s in pool:
        if s.serial in selected or ORPHAN.search(s.text) or FRAGMENT.search(s.text) or len(s.text)<38:
            continue
        for topic, (section,_) in TOPICS.items():
            matches = s.topics[topic]
            if not matches:
                continue
            if topic in {"history","people"} and WILDLIFE.search(s.text) and not HUMANS.search(s.text):
                continue
            if topic=="people" and re.search(r"\b(?:his|her|he|she|census data|the (?:table|figures)|parking|on [A-Z]\w*(?: Island| islet),)\b",s.text,re.I):
                continue
            if topic=="people" and not anchor(s) and re.search(r"\b(?:island of|live on|people on)\s+['’]?[A-Z]",s.text):
                continue
            if topic=="people" and not PEOPLE_STRONG.search(s.text) and matches==["resident"]:
                continue
            if topic=="history" and re.search(r"\b(?:breeding|species|wildlife|volcanic|named for these|colonies of)\b",s.text,re.I):
                continue
            if topic=="economy" and re.search(r"\b(?:name .*export|disappointing|album|chemical industry|his |her |overcrowded|so \d+%)",s.text,re.I):
                continue
            if topic=="nature" and re.search(r"\b(?:hunting|headhunters?|headhun(t|ting)|warfare|crops?|agriculture|farmers?)\b",s.text,re.I):
                continue
            if topic=="nature" and re.search(r"not (?:permitted|allowed)|illegal|written permission|offence to visit",s.text,re.I):
                continue
            if topic=="economy" and not ECON_STRONG.search(s.text) and not section.search(s.heading):
                if not (PLACE.search(s.text) or anchor(s)):
                    continue
            score = 2
            if anchor(s):
                score += 8
            elif PLACE.search(s.text):
                score += 6
            elif not s.heading and s.para<3:
                score += 3
            elif topic in {"nature","history","people"}:
                score -= 4
            if s.serial<10:
                score += 3
            if s.serial>80:
                score -= 2
            if section.search(s.heading):
                score += 7
            elif not s.heading:
                score += 5
            elif any(rx.search(s.heading) for key,(rx,_) in TOPICS.items() if key!=topic):
                score -= 3
            if s.idx==0:
                score += 2
            score += 2*min(3,len(set(matches)))
            if topic in {"history","people"} and DATES.search(s.text):
                score += 4
            if topic=="history" and re.search("named|name comes|first|archaeolog|discovered",s.text,re.I):
                score += 3
            if topic=="people" and PEOPLE_STRONG.search(s.text):
                score += 6
            if topic=="people" and re.search(r"\b(?:\d{2,}|inhabitants of|census)\b",s.text):
                score += 3
            if topic=="economy" and ECON_STRONG.search(s.text):
                score += 5
            if topic=="nature" and re.search("endemic|breeding|national park|World Heritage|protected|species",s.text,re.I):
                score += 3
            if topic=="nature" and re.search(r"endemic|breeding|species",s.text,re.I) and anchor(s):
                score += 3
            if len(s.text) > 300:
                score -= 3
            if score>=10:
                scores.append((-score,s.serial,topic,s))
    chosen = {"lead":lead}
    for _,_,topic,s in sorted(scores):
        if topic in results or s.serial in selected:
            continue
        results[topic] = s.text
        selected.add(s.serial)
        chosen[topic] = s
    # Extend an excerpt only with consecutive sentences in the same paragraph.
    # Reserve the strongest independent facts first to prevent duplication.
    by_serial = {s.serial:s for s in pool}
    for topic, start in chosen.items():
        for serial in range(start.serial+1,start.serial+3):
            nxt = by_serial.get(serial)
            if not nxt or nxt.para!=start.para or serial in selected or FRAGMENT.search(nxt.text):
                break
            if len(results[topic])+len(nxt.text)>475:
                break
            other = any(terms for tag,terms in nxt.topics.items() if topic!=tag)
            if topic=="lead":
                if not (LOCATION.search(nxt.text) or anchor(nxt) or PLACE.search(nxt.text)):
                    break
                if other and len(results[topic])>150:
                    break
            elif not nxt.topics[topic]:
                expansion = {
                    "people":r"homes|families|communities|reside|spoken|village|population|ethnic",
                    "nature":r"coral|birds|predators|animals|flora|fauna|wildlife|lava|vegetation|beaches|forest|national park|nest|geolog",
                    "economy":r"sector|products|services|exports|exported|trade|goods|markets|food|fishing|transport|visitor|employment",
                    "history":r"(?i)\b(?:\d{4}|war|landing|expedition|settlers?|explored|settlement|historical|voyage|colony|named)\b",
                }
                if other or not re.search(expansion[topic],nxt.text,re.I):
                    break
            if topic in {"people","history"} and WILDLIFE.search(nxt.text) and not HUMANS.search(nxt.text):
                break
            if topic=="economy" and other and not ECON_STRONG.search(nxt.text):
                break
            results[topic] += " "+nxt.text
            selected.add(serial)
    return results


def build(out):
    names = catalog()
    db = sqlite3.connect(CACHE / "candidates.sqlite")
    tmp = out.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    book = sqlite3.connect(tmp)
    book.executescript("""
        CREATE TABLE articles(
            gid INTEGER PRIMARY KEY,title TEXT NOT NULL,url TEXT NOT NULL,history_url TEXT NOT NULL,
            lead TEXT NOT NULL,history TEXT,people TEXT,economy TEXT,nature TEXT,
            page INTEGER UNIQUE,method TEXT,offset_km REAL
        );
        CREATE TABLE attribution(source TEXT,archive TEXT,snapshot TEXT,license TEXT,changes TEXT);
    """)
    book.execute("INSERT INTO attribution VALUES(?,?,?,?,?)",(
        "English Wikipedia contributors", f"{REPO}/tree/{REVISION}/20231101.en", "2023-11-01", LICENSE,
        "Selected and grouped sentences from a cleaned Wikipedia text export. Removed markup residue and adjusted typography."))
    mappings = aliases(names)
    count = Counter()
    for gid,page,title,km,method in join_candidates(db,names,mappings):
        body = db.execute("SELECT content FROM pages WHERE page=?",(page,)).fetchone()[0]
        sections = extract(body,title)
        if not sections:
            count["rejected"] += 1
            continue
        url = "https://en.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="(),-'")
        history_url = f"https://en.wikipedia.org/w/index.php?curid={page}&action=history"
        book.execute("INSERT INTO articles VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(
            gid,title,url,history_url,sections["lead"],sections.get("history"),sections.get("people"),
            sections.get("economy"),sections.get("nature"),page,method,km))
        count[method] += 1
        count.update(sections.keys())
    print(count,flush=True)
    book.commit()
    assert book.execute("PRAGMA quick_check").fetchone()[0]=="ok"
    db.close()
    names.close()
    book.close()
    tmp.replace(out)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=CACHE / "final.sqlite")
    build(parser.parse_args().out)
