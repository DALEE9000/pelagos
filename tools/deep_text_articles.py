"""Choose one topical account per eligible island, with exact revision credit."""
from __future__ import annotations

import gzip
import json
import html
import sqlite3
import re
import sys
from collections import Counter,defaultdict
from urllib.parse import quote
from deep_text_fetch import RAW,ROOT,LANGS
from local_text_match import distance
import local_text_build as old
from local_text_templates import extra_english,squash
import book_text as book

sys.path.insert(0,str(RAW/"lib"))
import mwparserfromhell as mw


def rx(value):
    return re.compile(value,re.I)


FEATURE={**old.TOPICS,
    "en":book.ISLAND.pattern,
    "nl":r"eiland|atol|archipel|rotseiland|eilandengroep",
    "et":r"\bsaar(?:\b|e|i)|laid\b|\bkar[iu]\b|saarestik|\batoll\b",
    "it":r"\bisol[aeo]|arcipelago|atollo|\bscoglio",
    "uk":r"острів|остров|атол|архіпелаг",
    "pl":r"wysp\w*|archipelag|atol",
    "ca":r"\bill(?:a|es|ot)|arxipèlag|atol",
    "sw":r"kisiwa|visiwa",
    "cs":r"ostrov|souostroví|atol",
    "tr":r"\bada(?:sı|lar|dır|nın|\b)|takımada|adacık",
    "vi":r"đảo|quần đảo",
    "ms":r"\bpulau|kepulauan|atol",
    "sl":r"\botok|otočje",
    "sk":r"\bostrov|súostrovie",
    "sr":r"острв[ао]|острва|острво|ostrvo|arhipelag","fa":"جزیره","he":"אי |איון",
    "ga":r"oile[aá]n","cy":r"\bynys","is":r"eyj?a\b|\beyjar","ro":"insul",
    "az":"ada[sı]|adadır","lv":"sala|arhipelāg","lt":"sala|salų","hu":"sziget","gl":"illa|illote",
    "eu":"uharte","dv":"ރަށް",
}
TERMS=(
    rx(r"\b(?:geschiedenis|opgericht|ontdekt|vernoemd|vernoeming|koloniale|oorlog|eeuw|aja(?:lugu|looline)|"
       r"sajand\w*|ehitati|rajati|esmakordselt|esimest korda|nime saanud|storia|secolo|scopert[ao]|"
       r"fondata|guerra|battaglia|colonial\w*|archeologi\w*|істор\w*|століт\w*|назван\w*|відкрит\w*|"
       r"odkryt\w*|wojn\w*|założ\w*|wieku|història|descobert\w*|segle|jina lake|historia|karne|"
       r"yüzyıl\w*|tarih\w*|výprav\w*|století|kế\s+thừa|lịch sử|được đặt tên|sejarah|dinamakan|zgodov\w*|"
       r"истори\w*|открив\w*|olivat|perustettiin|uppkallad|uppkallat|uppkallats|anlades|sjökort\w*|"
       r"benannt|erstmals|kartiert|kartografiert|expedition\w*|erkundet|entdeckt|vermessen|"
       r"nannte|benannte|verlieh|dénommée|baptisée|première fois|descubierta|denominada|exploración)\b"),
    rx(r"\b(?:onbewoond\w*|bewoond\w*|bewon\w*|inwoner\w*|bevolking|volkstelling|"
       r"elanik\w*|rahvaarv|asustamata|asustatud|abitat[aeio]|abitanti|disabitat[aeio]|popolazion\w*|"
       r"мешкан\w*|безлюдн\w*|населен\w*|ludnoś\w*|mieszkań\w*|zamieszkan\w*|niezamieszkan\w*|població|"
       r"deshabitada|habitants|wakazi|halina wakazi|wakaazi|nüfus\w*|yerleşim\w*|obyvatel\w*|dân số|"
       r"penduduk|prebival\w*|становни\w*|óbyggð\w*|locuitor\w*|fjölskyl\w*)\b"),
    rx(r"\b(?:visserij|vissers\w*|toerisme|landbouw|economi\w*|kalapüük\w*|kaluri\w*|turism\w*|"
       r"põllumajandus\w*|pesca|pescatori|agricoltura|industria\w*|allevamento|"
       r"рибальств\w*|промис\w*|rybołów\w*|rolnictw\w*|turystyk\w*|ramaderia|conreu|uvuvi|kilimo|"
       r"uchumi|utalii|balıkçılık|tarım|ekonomi\w*|rybolov\w*|kinh tế|ngư dân|perikanan|ribištv\w*|"
       r"walfa\w*|walfang\w*|steinbruch\w*|vissers|pecheurs|pêcheurs|pastoralisme)\b"),
    rx(r"\b(?:natuurreservaat|natuurgebied|beschermd|zeevogel\w*|koraal|looduskaitse\w*|maastikukaitse\w*|"
       r"linnustik\w*|merelind\w*|riserva naturale|area protetta|vulcan\w*|corallin\w*|uccelli|"
       r"заповід\w*|колонія птахів|rezerwat\w*|ptaków|chronion\w*|protegid\w*|ocells|"
       r"kuşları|kuş türleri|koruma alanı|biển san hô|brutgebiet\w*|schutzgebiet\w*|naturschutz\w*|"
       r"natura 2000|linnud|looduskaitse all|naturreservat\w*|Naturdenkmal\w*)\b")
)
ENG_TERMS=[v[1] if isinstance(v[1],re.Pattern) else rx(r"\b(?:"+v[1]+r")\b") for v in book.TOPICS.values()]
ANIMALS=rx(r"\b(?:penguins?|whales?|birds?|species|colonies|rabbits?|goats?|seals?|breeding|wildlife|"
           r"population of (?![0-9])|växter|population d[eu]|vogel\w*|vögel|dieren|meren|uogg\w*)\b")
STOP=rx(r"^(?:notes?|sources?|references?|footnotes|citations|literature|external links|see also|bibliography|"
        r"further reading|gallery|bron\w*|verwijzingen|externe links|artikelen|noten|zie ook|bibliografia|"
        r"viited|välislingid|vaata ka|voci correlate|collegamenti esterni|примітки|посилання|"
        r"література|джерела|uwagi|przypisy|źródła|bibliografia|maelezo|marejeo|referències|kaynakça|"
        r"tham khảo|rujukan|litteratur|galleri|weitere informationen|weblinks|einzelnachweise)\b")
SKIP=rx(r"(?:https?:|\bwww\.|<|>|[\[\]{}|=*#�]|…|\.{2,}|\(\s*[,;:]*\s*\)|"
        r"\b(?:disambiguation|may refer to|citation needed|further information|currently|today|nowadays|"
        r"opening hours|access to|visiting hours|tickets?|costs? [0-9]|illegal to visit|visitors must|trips? to|"
        r"can be reached|how to get|closed to|tourist information|or the other|below|above mentioned|"
        r"kilometres? (?:of|from) the |ISBN|Wikidata|Geonames|daily rainfall|now part of the|"
        r"climate zone|climate classification|annual rainfall|times per day|disputed statement|"
        r"Nasa Earth|NASA Earth|Landsat|metres above sea level|altitude above sea level)\b|"
        r"\b(?:and|of|about|the|a|between|around|has|is|at|as|to|on|near|in|from|up to|some|more than|"
        r"approximately|per|by|van|het|om|till|och|in der|auf|im|de|und|auf etwa|nach|in de|"
        r"circa|av|runt|ca|från|på|med|för|del|per|della|del|le|la|des|du|de la|di|nel)\.$|"
        r"\b(?:in |until |during |since |around |the |between |about |an area of |km |metres? )\s*[.,]"
        r"|[,;:]\s*[,;:.]|\b\d+ \d{3,4}\s*km\s+\d+\b)")
EXCLUDE=rx(
    r"^(?:Sealand|list of|liste des|lista de|línia|lijst van|el parque|national park|nationalpark|park narodowy|"
    r"nationaal park|réserve naturelle|fylkesvei|history of|battle of|church of|municipality of|centro storico|"
    r"verzeichnis|fauna of|flora of|île-de-france|airport|air force station)\b|"
    r"\b(?:is|was|ist|est|er|är|es|é|è) (?:een|a|an|eine?|en|une?|la|una|um|ett) (?:small |former |old |ehemalige )?"
    r"(?:village|district|settlement|town|city|commune|province|national park|municipality|military base|airport|"
    r"lighthouse|baai|gemeente|stad|dorp|vulkaan|reserve|Stadt|Gemeinde|Ortschaft|Gemeindeteil|Ortsteil|"
    r"Ort|Dorf|See|Seegebiet|Provinz|une ville|réserve|kommune|stad|län|gemeente|halvö|udde|sjö|"
    r"administrative division|demolished building|suburb|building|national reserve|school|township|station)\b")
OFF_TOPIC=rx(
    r"\b(?:is|was|forms) (?:a|an|the) (?:(?:[a-z-]+) ){0,4}(?:village|city|town|settlement|"
    r"administrative district|peninsula|national park|municipal park|nature reserve|bay|mountain|"
    r"fortification|fort|bank|suburb|commune|park|community|reef complex|tourism attraction|garden|"
    r"township|resort|parkland|archaeological site|mountain peak)\b|"
    r"\b(?:ist eine Halbinsel|est une presqu'île|is een schiereiland|on niemimaa|è una penisola|"
    r"είναι χερσόνησος|es una península|er en halvøy|er ei halvøy|ist eine Stadt|est un quartier)\b")
EN_FISH=rx(r"\b(?:fishery|fishing village|residents (?:are|were) (?:mostly |mainly )?fishers|fishing industry|"
           r"local fishermen|subsistence fishing|fish processing|commercial fishing|salt works|quarries|quarrying|"
           r"copra|coconut plantation|boatbuilding|sugar cane|shipbuilding)\b")
NULL_PARENS=re.compile(r"\s*[(（]\s*[,;:、：，]*\s*[)）]")


def sentences(value,lang):
    value=html.unescape(value).replace("\xa0"," ").replace("\u200b","")
    value=re.sub(r"\s+([,.])",r"\1",value)
    value=re.sub(r"(?<=[a-z]{3})\.(?=[A-Z][a-z])",". ",value)
    value=NULL_PARENS.sub("",value)
    value=re.sub(r"(?<=\b[A-Z])\.(?= [A-Z])|\b(?:(?<=\bSt)|(?<=\bDr)|(?<=\bMr)|(?<=\bca)|(?<=\bNr))\.(?= )","∯",value)
    pieces=re.split(r"(?<=[。！？])|(?<=[.?!])\s+(?=[A-ZÀ-Þ\dΑ-ΩА-Я“])",value)
    for s in pieces:
        s=s.strip().replace("∯",".")
        if not 14<=len(s)<=480 or s[-1] not in ".。!" or re.match(r"[a-z]|[:;*-]",s):
            continue
        if SKIP.search(s) or old.FORBID.search(s) or old.BOT.search(s) or re.search(
            r"^(?:I de la |Te vinden |XX wieku|XIX wieku|XXI wieku|Zelfs |Quindi |Dodatkowo )|vogelvluchtpanorama|"
            r"interdiction d.y accéder|visitors may|popular tourist destination|[Pp]rosper a confié|"
            r"ekonomik bölge|ekonomiska regionen|Lappi eyaletinde|taşınabilir|construirii unor depozite",s):
            continue
        if s.count("(")!=s.count(")") or s.count("（")!=s.count("）"):
            continue
        if re.search(r"(?:\w\s{2,}(?:km|met|kil|years?|inhab|people)|\b(?:and|the|from|in|\d+) \.)",s,re.I):
            continue
        yield squash(s)


def paragraphs(wiki,lang):
    chunks=re.split(r"\n={2,5}\s*([^=\n]{1,90}?)\s*={2,5}\s*\n",wiki,maxsplit=30)
    for section,body in zip(chunks[1::2],chunks[2::2]):
        if STOP.search(section) or old.STOP.search(section):
            break
        if re.search(r"(?:transport|ferge|climate|weather|gallery|klima|transportation|links|reiseliv|acceso|anreise)",section,re.I):
            continue
        for raw in body[:5200].splitlines():
            if len(raw)<35 or len(raw)>1700 or raw.startswith(("|","!","*",";","#",":","=","<","{"," ")) or "{{" in raw:
                continue
            if re.search(r"\[\[(?:file|image|datei|category|categorie|category|bestand|kategorie|plík|bild|fil|plik|fichier|immagine):",raw,re.I):
                continue
            raw=re.sub(r"<ref\b[^>]*?/>|<ref\b[^>]*>.*?</ref>","",raw,flags=re.I)
            if not raw or "<ref" in raw:
                continue
            line=mw.parse(raw).strip_code(normalize=True,collapse=True)
            yield section,line


def topics(lang,s):
    if lang=="en":
        matches=[bool(p.search(s)) for p in ENG_TERMS]
        if EN_FISH.search(s):
            matches[2]=True
        if re.search(r"(?i)fishing (?:trip|spot|destination|charter|grounds)|game fishing|recreational fishing",s):
            matches[2]=False
    else:
        matches=[bool(a.search(s) or b.search(s)) for a,b in zip(TERMS,old.TOPIC)]
    if matches[1] and (ANIMALS.search(s) or old.ANIMAL.search(s) or (lang=="en" and book.WILDLIFE.search(s))):
        matches[1]=False
    if matches[2] and re.search(r"(?i)(?:Ministry of|Kementerian|ministerio|istitut|department of|nature reserve)",s):
        matches[2]=False
    if matches[2] and re.search(r"(?i)(?:bern[aà]t pescaire|pescadora|uccelli|martinet blanc|oiseaux|nidification|vissersdorp |"
                               r"vissersdorp van|Brut- und Zugvögel|sea eagles|pêcheurs anglais auraient)",s):
        matches[2]=False
    if matches[0] and re.search(r"(?i)(?:colony of (?:cormorants|birds|seals|penguins|bats)|historischen Gliederung)",s):
        matches[0]=False
    return [tag for tag in (2,0,1,3) if matches[tag]]


def select(lang,lead_text,wiki,title):
    if lang not in FEATURE or not lead_text or EXCLUDE.search(title) or EXCLUDE.search(lead_text[:155]):
        return
    if OFF_TOPIC.search(lead_text[:230]) or re.search(r" (?:peninsula|yarımadası|nature reserve|national park)$",title,re.I):
        return
    if not re.search(FEATURE[lang],lead_text[:260],re.I):
        return
    lead_lines=list(sentences(lead_text,lang))
    if not lead_lines or not re.search(FEATURE[lang],lead_lines[0],re.I):
        return
    lead=lead_lines[0]
    if not lead_text.lstrip().startswith(lead[:9]) and lang not in ("ja","ko","zh"):
        return
    possible=defaultdict(list)
    attached=topics(lang,lead)
    for p in lead_lines[1:12]:
        tags=topics(lang,p)
        if tags:
            for t in tags:
                possible[t].append((1,p))
        elif len(lead)+len(p)<300 and lead==lead_lines[0] and p==lead_lines[1]:
            lead+=("" if lang in ("ja","zh") else " ")+p
    if wiki:
        for section,line in paragraphs(wiki[:38000],lang):
            for p in sentences(line,lang):
                if p in lead or (lang=="en" and (book.FRAGMENT.search(p) or book.ORPHAN.search(p))):
                    continue
                tags=topics(lang,p)
                for tag in tags:
                    possible[tag].append((0,p))
    output=[None]*4
    used=set()
    for tag in (2,0,1,3):
        candidates=[]
        for initial,s in possible[tag]:
            if s in used:
                continue
            dated=bool(re.search(r"\b(?:1[1-9]\d\d|20[012]\d)\b|\d{4}年",s))
            priority=initial+min(2.5,len(s)/110)+int(dated)+int(tag==2)
            if tag==1 and "population" in s.lower() and not dated:
                priority-=1
            if tag==3 and len(s)<45 and not dated:
                continue
            candidates.append((priority,s))
        if candidates:
            _,s=max(candidates)
            used.add(s)
            output[tag]=s
    if not attached and not any(output):
        return
    if not any(output[:3]) and not set(attached).intersection({0,1,2}):
        if not re.search(r"(?i)nest|breeding|endemic|protected|reserve|conserv|heritage|looduskaitse|maastikukaitse|"
                         r"schutzgebiet|naturreserv|natuurreserv|nationalpark|parco nazionale|природоохорон|"
                         r"自然保護|préservation|protégé|réserve naturelle|réserve ornithologique"," ".join([lead,output[3] or ""])):
            return
    body=" ".join([lead]+[v for v in output if v])
    score=20+sum(w for w,s in zip((5,4,5,2),output) if s)+min(10,len(body)//115)
    english=None
    if lang!="en":
        english=extra_english(lang,body)
        for expr,phrase in [
            (r"een van de onbewoonde eilanden|onbewoond eiland|un[’']isol(?:a|etta) disabitata|(?:isolotto|scoglio) (?:roccioso )?disabitato|asustamata (?:kalju)?saar|острів безлюдний|безлюдний острів|wyspa niezamieszkana|niezamieszkana wyspa",
             "The account describes the island as uninhabited."),
            (r"een van de bewoonde eilanden|een bewoond eiland|un’isola abitata|un'isola abitata|asustatud saar",
             "The account describes the island as inhabited."),
        ]:
            if re.search(expr,lead,re.I):
                english.append(phrase)
        if lang=="et":
            if re.search(r"\b(?:Saar|Rahu|Laid) on looduskaitse all\b",body):
                english.append("The source identifies the island as a protected natural site.")
            reserve=re.search(r"(?:kuulub|asub) ([A-ZÕÄÖÜ][\wõäöü\-]+) (looduskaitseala|maastikukaitseala)",body)
            if reserve:
                english.append("It lies within "+reserve[1]+(" Nature Reserve." if reserve[2]=="looduskaitseala" else " Landscape Conservation Area."))
        if lang=="fi" and (m:=re.search(r"Saaressa asui (\d{1,6}) asukasta vuonna (\d{4})\.",body)):
            english.append(f"In {m[2]}, the island had {int(m[1]):,} residents.")
        if lang=="fi" and (m:=re.search(r"se on asumaton \((\d{4})\)",body)):
            english.append(f"The island was listed as uninhabited in {m[1]}.")
        if lang=="nn" and (m:=re.search(r"Ved folketeljinga i (\d{4}) budde det (\d{1,5}) personar (?:her|på øya)\.",body)):
            english.append(f"The {m[1]} census recorded {int(m[2]):,} people here.")
        if lang=="ms" and re.search(r"pulau (?:yang )?(?:tidak|tak) berpenghuni",lead,re.I):
            english.append("The account describes the island as uninhabited.")
        if lang=="zh" and re.search(r"一座無人島|一座无人岛",lead):
            english.append("The account describes the island as uninhabited.")
        if lang=="el" and re.search(r"είναι ακατοίκητ\w* (?:νησίδα|βραχονησίδα|νησί)",lead):
            english.append("The account describes the island as uninhabited.")
        if lang=="el" and (m:=re.search(r"απογραφή (?:του )?(\d{4}) δεν έχει μόνιμους κατοίκους",body)):
            english.append(f"The {m[1]} census recorded no permanent residents.")
        if lang=="de":
            if "unbewohnte Binneninsel" in lead or "Gruppe von unbewohnten Inseln" in lead:
                english.append("The account describes the island as uninhabited.")
            if m:=re.search(r"(?:Das )?UK Antarctic Place-Names Committee benannte die Insel (\d{4}) nach ([^,.]{2,55})[,\.]",body):
                if m[2].strip() and m[2][0].isupper():
                    english.append("In "+m[1]+" the UK Antarctic Place-Names Committee named the island after "+m[2].strip()+".")
        english=" ".join(dict.fromkeys(english)) or None
    return (lead,*output,english,score)


def eligible_ids(src):
    lookup={}
    for rec in src.execute("""SELECT t.key,t.name,t.country,t.x,t.y,l.qid,l.lang,l.title
             FROM links l JOIN wanted t ON t.key='n'||l.gid"""):
        key,name,country,lon,lat,qid,lang,title=rec
        if lang in LANGS:
            lookup[(qid,lang)]=(key,name,country,lon,lat,title)
    return lookup


def select_live(src):
    wanted=eligible_ids(src)
    candidates={}
    stats=Counter()
    for filename in sorted(RAW.glob("*.json.gz")):
        lang=filename.name.split(".")[0]
        if lang not in FEATURE:
            continue
        obj=json.loads(gzip.decompress(filename.read_bytes()))
        for page in obj["query"]["pages"]:
            if page.get("ns")!=0 or not page.get("revisions"):
                continue
            properties=page.get("pageprops") or {}
            q=properties.get("wikibase_item")
            if not q or "disambiguation" in properties or (q,lang) not in wanted:
                continue
            key,name,country,x,y,db_title=wanted[q,lang]
            title=page["title"]
            coords=[r for r in page.get("coordinates",[]) if r.get("primary") and r.get("globe")=="earth"]
            km=None
            if coords:
                km=distance(y,x,coords[0]["lat"],coords[0]["lon"])
                if km>5:
                    continue
            revision=page["revisions"][0]
            wiki=revision["slots"]["main"].get("content","")
            raw=page.get("extract","")
            result=select(lang,raw,wiki,title)
            if not result:
                continue
            lead,history,people,economy,nature,english,score=result
            priority=(score+int(lang=="en")*4,int(bool(english)),int(km is not None),
                      len(lead),lang)
            if key in candidates and priority<candidates[key][0]:
                continue
            url=f"https://{lang}.wikipedia.org/w/index.php?oldid={revision['revid']}"
            pid=page["pageid"]
            hist=f"https://{lang}.wikipedia.org/w/index.php?curid={pid}&action=history"
            method="Wikidata + coordinates" if km is not None else "Wikidata"
            row=(key,lang,title,url,hist,lead,history,people,economy,nature,pid,method,km,english,score)
            candidates[key]=(priority,row,(key,q,revision["revid"],revision["timestamp"],obj["fetched"]))
            stats[lang]+=1
    print("Selected",len(candidates),dict(stats),flush=True)
    return candidates


def insert(out,src):
    out.execute("CREATE TABLE deep_articles"+old.SCHEMA)
    out.execute("""CREATE TABLE sources(lang TEXT PRIMARY KEY,snapshot TEXT,archive TEXT,metadata TEXT,
        contributors TEXT,license TEXT,edits TEXT)""")
    out.execute("""CREATE TABLE revisions(key TEXT PRIMARY KEY,qid TEXT,revid INTEGER,revision_time TEXT,retrieved TEXT)""")
    candidates=select_live(src)
    for _,row,meta in candidates.values():
        out.execute("INSERT INTO deep_articles VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",row)
        out.execute("INSERT INTO revisions VALUES(?,?,?,?,?)",meta)
    for lang, in out.execute("SELECT DISTINCT lang FROM deep_articles"):
        out.execute("INSERT INTO sources VALUES(?,?,?,?,?,?,?)",(
            lang,"See revisions per record",f"https://{lang}.wikipedia.org/",f"https://{lang}.wikipedia.org/w/api.php",
            f"{lang}.wikipedia.org contributors","https://creativecommons.org/licenses/by-sa/4.0/",
            "Extracted, shortened and normalized. Selected facts translated into English by explicit rules."))
