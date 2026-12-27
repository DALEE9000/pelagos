"""Compile source-language articles and a strictly separate geography collection."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sqlite3
import time

from local_text_templates import cebuano,swedish,extra_english,squash
from local_text_fetch import ROOT, RAW, REVISION, REPO
from local_text_polish import polish


# An island subject must be explicit in the opening prose, even for a Wikidata
# join. Exclude nearby towns with similar names and non-island feature pages.
TOPICS = {
    "sv":r"\b(?:ö|öar|ön|holme|holmar|ögrupp|skär|atoll)\b",
    "fi":r"saar(?:i|et|isto)|luoto|atolli",
    "no":r"\b(?:øy|øyer|øygruppe|øya|holme|skjær|atoll)",
    "nn":r"\b(?:øy|øyar|øygruppe|øya|holme|skjer|atoll)",
    "da":r"\b(?:ø|øer|øgruppe|øen|holm|atol)\b",
    "id":r"\bpulau\b|kepulauan|atol\b",
    "ja":"島|環礁|岩礁","ko":"섬|무인도|열도|환초|군도","zh":"島|岛|礁|沙洲|屿|嶼",
    "el":"νησί|νησι[δωώ]|νήσο|νησάκι|νησίδα|βραχονησ",
    "hr":r"\botok\b|otoci\b|otoč|atol\b|hrid\b",
    "ru":r"\bостров(?:ок|а|ов|ки|ной)?\b|архипелаг|атолл",
    "ar":"جزيرة|جزر|أرخبيل",
    "fr":r"\b(?:îles?|îlots?|archipel|atoll)\b",
    "es":r"\b(?:islas?|islotes?|archipiélago|atolón)\b",
    "pt":r"\b(?:ilhas?|ilhéus?|arquipélago|atol)\b",
    "de":r"(?:insel(?:n|gruppe)?|archipel|atoll)\b",
}


def rx(exp):
    return re.compile(exp, re.I)


HISTORY=rx(
    r"\b(?:histori\w*|bosætt\w*|grundades|uppfördes|namng\w*|navngi\w*|etablert|oppdag\w*|"
    r"kartlag\w*|kalla opp|krig\w*|nimensä|nimetty|perustet\w*|rakennett\w*|sodassa|asutettiin|"
    r"sejarah|didirikan|penjajahan|peninggalan|berasal dari|perang|kerajaan|masa kolonial|"
    r"ιστορ\w*|αρχαιό\w*|πόλεμο\w*|ονομάστηκε|povijest\w*|rata\b|izgrađen\w*|"
    r"истори\w*|назван\w*|открыт\w*|экспедиц\w*|войн\w*|основан\w*|колони\w*|"
    r"siècle\w*|siglo\w*|século\w*|jahrhundert\w*|geschichte\w*|entdeckt|benannt|erbaut|krieg\w*|"
    r"histoire|historique|histoire|história|expédition\w*|expedição|expedición|découvert\w*|guerre|"
    r"guerra|descubiert\w*|descobert\w*|fundad[oa]|constru[íi]\w*|construit\w*|nommée)\b|"
    r"来歴|歴史|建設|築城|戦争|時代|遺跡|開拓|命名|発見|歷史|历史|世紀|世纪|建于|建於|"
    r"建成|命名|戰爭|战争|발견|역사|전쟁|건설|지명은|تاريخ|اكتشف|الحرب"
)
PEOPLE=rx(
    r"\b(?:invån\w*|bosatt\w*|obebodd\w*|bebodd\w*|befolk\w*|innbygg\w*|fastbu\w*|ubebodd\w*|"
    r"indbyg\w*|folketal\w*|budde|huslydar|asuka\w*|asuu|väkiluku|asukasmäärä|asumaton|"
    r"penduduk\w*|berpenduduk|berpenghuni|dihuni|masyarakat|permukiman|suku bangsa|"
    r"πληθυσμ\w*|κάτοικ\w*|κατοίκ\w*|ακατοίκη\w*|stanovni\w*|stanovnik\w*|nenaseljen\w*|"
    r"населени\w*|населя\w*|жител\w*|необитаем\w*|прожива\w*|habitants?|habitante\w*|inhabitée?s?|"
    r"inhabité\w*|deshabit\w*|desabitad\w*|población|população|population|recensement|censo|"
    r"einwohner\w*|bevölkerung\w*|unbewohnt\w*|bewohnt\w*)\b|人口|無人島|住民|居民|無人居住|无人居住|"
    r"인구|무인도|거주|주민|السكان|يسكن|تعداد"
)
ECONOMY=rx(
    r"\b(?:fiske\w*|gårdsbruk|lantbruk\w*|jordbruk\w*|turism\w*|turistnæring\w*|nærings\w*|"
    r"närings\w*|fiskeri\w*|landbrug\w*|elinkein\w*|kalastus\w*|maatalou\w*|matkailu\w*|"
    r"nelayan|pencaharian|budidaya|perkebunan|penambangan|pertanian|perikanan|pariwisata|"
    r"αλιε\w*|γεωργ\w*|τουρισμ\w*|κτηνοτροφ\w*|ribar\w*|turiz\w*|poljopriv\w*|"
    r"экономи\w*|рыболов\w*|промыс\w*|добыч\w*|туризм\w*|хозяйств\w*|"
    r"économie|économique|pêche\w*|agricultur\w*|pesc[ao]\w*|industrie\w*|élevage|"
    r"wirtschaft\w*|fischerei|landwirtschaft\w*|tourism\w*|produção|economia|economía|"
    r"ganader\w*|pecuária|exploitation|mineração|plantations?|minería)\b|"
    r"漁業|漁師|水産業|水産物|農業|牧畜|養殖|農作物|渔业|农业|養殖|養蚕|産業|"
    r"산업|어업|농업|관광업|صيد الأسماك|السياحة|زراعة|اقتصاد"
)
NATURE=rx(
    r"\b(?:naturreserv\w*|nationalpark\w*|vulkan\w*|vegetation\w*|korall\w*|fågel\w*|fugl\w*|klipp\w*|"
    r"skog\w*|kasvillis\w*|metsä\w*|luonnon\w*|suojelu\w*|linnus\w*|lintu\w*|kalli\w*|"
    r"mangrove|bakau|karang|kelapa|vegetasi|pasir|hutan|cagar alam|flora|fauna|habitat|gunung api|"
    r"πτην\w*|βλάστηση|ηφαίστ\w*|χλωρίδα|πανίδα|prirod\w*|ptica|šuma|šumom|"
    r"птиц\w*|морж\w*|тюлен\w*|растительн\w*|флора|фауна|заповедник\w*|вулкан\w*|ледник\w*|"
    r"protégée?|naturel\w*|réserve\w*|forêts?|oiseaux|flore|faune|volc\w*|glacier\w*|"
    r"vegetación|vegetação|aves|bosques?|florestas?|arrecife\w*|protegida|reserva|"
    r"naturschutz\w*|vögel|vogel\w*|gletscher\w*|wald\w*)\b|"
    r"野鳥|海鳥|海鸟|動物|植物|自然保護|天然記念物|火山|珊瑚|サンゴ|森林|生態|生态|"
    r"동물|식물|생태|화산|천연기념물|الطيور|محميّة|مرجانية|الغطاء النباتي"
)
TOPIC=(HISTORY,PEOPLE,ECONOMY,NATURE)
ANIMAL=rx(r"penguin|tělen|bird|fugl|fågel|linnu|linnut|tjur|korall|selar|population (?:de|des|d’|d'|av) |"
          r"población de (?!\d)|população de (?!\d)|птиц|пингвин|tortue|colonie de|mosquitos|"
          r"manchot|pingouin|phoque|oiseaux|robben|vögel|人口密度の|海鳥|海鸟|鳥類|野鳥|企鹅|企鵝|ペンギン")
STOP=rx(r"^(?:källor|se även|kjelder|kilder|referanse\w*|eksterne lenk\w*|lähteet|katso myös|"
        r"viitteet|aiheesta muualla|referensi|pranala luar|lihat pula|bacaan lanjutan|daftar pustaka|"
        r"脚注|関連項目|外部リンク|参考文献|参考资料|參考資料|外部連結|外部链接|相关条目|參見|각주|"
        r"같이 보기|외부 링크|출처|παραπομπές|πηγές|εξωτερικοί σύνδεσμοι|izvori|poveznice|"
        r"примечания|источники|литература|ссылки|المراجع|المصادر|مراجع|مصادر|انظر أيضا|"
        r"références|notes et références|voir aussi|liens externes|bibliographie|bibliografía|referências|"
        r"referencias|enlaces externos|ligações externas|web links|weblinks|einzelnachweise|literatur|"
        r"seealso|external links|references)\b")
FORBID=rx(
    r"\[|\]|[<>|{}*_�]|https?:|www\.|\.pdf\b|@|ISBN|DOI\b|[█►©]|\(\s*[,;:]+\s*\)|"
    r"(?<!\d)  +(?:km|hektar|millimeter|°|mg|meter|m²|kvadrat|asukasta|habitants|person)|"
    r"\b(?:saat ini|hari ini|sekarang|nåværende|idag|i dag|for tiden|nykyään|actuellement|today|"
    r"öppettider|biljetter|åpningstid\w*|billetter|åbningstid\w*|opening hours|buka|tiket|jadwal|"
    r"biaya|tarif|aujourd.hui|horaires?|ouvert au public|derzeit|öffnungszeiten|eintritt|"
    r"actualmente|horario|atualmente|ingressos|сегодня|настоящее время)\b|現在|目前|営業時間|開館|運賃|入場|입장료|현재"
)
BOT=rx(
    r"Årsmedeltemperaturen|Klimatet i området|del(?:en|arna) av landet|km [^.,]{1,17} om huvudstaden|"
    r"terrängen (?:på|runt|kring)|Öns area är|största längd är|den ekonomiska regionen|"
    r"genomsnittlig årsnederbörd|klimatzonen|nederbörden|medeltemperaturen|"
    r"huvudstad(?:en)? [A-ZÅÄÖ]|meteorologisk|namnet antyder|omkring [0-9]+ kilometer|"
    r"Secara astronomis|titik koordinat|survey toponim|Pembakuan Nama Rupabumi|penggunaan nama|"
    r"hasil surve[iy] toponimi|tidak diketahui arti|penggantian nama|belum diketahui arti|"
    r"Kementerian Kelautan dan Perikanan|Tim Kerja Pusat KKP|Kementrian Kelautan dan Perikanan|"
    r"WP:|Geonames|Lsjbot"
)


def neat(paragraph,lang):
    value = paragraph.replace("\xa0"," ").replace("\u200b","")
    if lang=="fr":
        value=re.sub(r"^\s*R(ocheuse et couverte d['’]arbres|ocheuse et désertique|ocheuse et couverte d.une légère végétation),[^.]{0,40} elle s['’]étend sur environ  +de longueur[^.]*\.",r"L’île est r\1.",value)
        value=re.sub(r"\((?:en|nom en) [a-zé-]*\s*\)", "", value)
        value=re.sub(r"\s+,",",",value)
    value = re.sub(r"\s*[\(（]\s*[,;、:；：]*\s*[\)）]","",value)
    value = re.sub(r"([(\（])\s*[,;、:；：]\s*",r"\1",value)
    value = re.sub(r"[,;、:；：]\s*([）)])",r"\1",value)
    value = re.sub(r"\s+([.。])",r"\1",value)
    value = re.sub(r"(?<!\.)\.\.(?!\.)",".",value)
    if lang in ("ja","zh"):
        value=value.replace("，、","，").replace("、。","。")
    return value


def snippets(lang,content):
    """Yield complete sentences, preserving paragraph and section boundaries."""
    chapter=""
    for number,p in enumerate(content[:18000].splitlines()):
        p=neat(p.strip(),lang)
        if not p:
            continue
        if len(p)<70 and STOP.search(p):
            return
        if len(p)<45 and not re.search(r"[.。!?؟]",p):
            chapter=p
            continue
        if lang in ("zh","ja"):
            pieces=re.split(r"(?<=[。！？])",p)
        else:
            # Protect common abbreviations and dates (e.g. 1. januar).
            p=re.sub(r"(?<=[0-9])\.(?= [a-zæøå])|(?<=\b[A-Z])\.(?= [A-Z])", "∯",p)
            p=re.sub(r"\b(ca|f\.eks|bl\.a|bl\.a\.m|m\.fl|m\.ö\.h|m\.o\.h|т\.д|т\.е|др|ο\.τ|τ|χλμ|st|nr|n|M|Dr|z\.B|bzw|sog|т|г|в)\.(?=\s)",r"\1∯",p)
            pieces=re.split(r"(?<=[.?!؟]) +(?=[^a-zæøåäö])",p)
        for s in pieces:
            s=s.strip().replace("∯",".")
            if (len(s)<(9 if lang in ("ja","zh") else 19) or len(s)>550
                or s[-1] not in ".。!?"
                or FORBID.search(s) or BOT.search(s)
                or re.search(r"\b(?:environ|longueur|largeur|approximative|de|à|du|des|une|une superficie de|sur|a|del|con|la|d'une|mit|etwa|ungefähr|bis|vom|von|un|um|und|den|der|die|das)\.$",s)
                or re.search(r"\b(?:environ|mesure|environ de|atteint|superficie de|située à|de|à|hauteur de|etwa|von|eine|über|largo|unos|tiene)  +[a-zàéü]",s)
                or s.count("(")!=s.count(")") or s.count("（")!=s.count("）")
                or re.search(r"[,;]\s*[,;.]|\.\.\.|\. \.|[,;]?\s*\b(?:km|km²|m²)\.$",s) and not re.search(r"\d ?(?:km|km²|m²)\.$",s)
                or re.match(r"(?:(?:\d{1,4})\s*[-–:]|[-–•□]|\.|[a-zåäö])",s)
                or not any(c.isalpha() for c in s)):
                continue
            # Known errors from losses of superscript units in simplified text.
            if lang in ("ja","zh") and re.search(r"(?:面積|面积)[^。、，]{0,16}?\d\s*(?:km|千米)(?![²2])|坐标。|座標。|に  +として",s):
                continue
            yield number,squash(s),chapter


def topics(value,chapter):
    for i,rgx in enumerate(TOPIC):
        if rgx.search(value) and not (i==1 and ANIMAL.search(value)):
            yield i
    if HISTORY.fullmatch(chapter) and re.search(r"(?:1[0-9]{3}|20[0-2]\d)\b|[0-9]{4}年",value):
        yield 0


def article(lang,raw):
    if not re.search(TOPICS[lang],raw[:210],re.I):
        return
    if lang=="sv" and re.search(r"är en (?:halvö|udde|vik|sjö|ort|stad)\b",raw[:125]):
        return
    if lang=="fr" and re.search(r"est une (?:localité|ville|commune|baie|ancienne commune|municipalité)\b",raw[:145]):
        return
    if lang=="id":
        # Several Indonesian template stubs accidentally give a neighboring
        # island's place name in their administrative note. Reject that clause.
        intro=squash(raw[:220])
        raw="\n".join(p for p in raw.splitlines() if not (
            (m:=re.search(r"^Secara administrasi\w*,? (Pulau [A-Z][A-Za-z\-]+(?: [A-Z][a-z\-]+)*) ",p))
            and m[1] not in intro
        ))
    lines=list(snippets(lang,raw))
    if not lines or lines[0][0]>5 or not re.search(TOPICS[lang],lines[0][1],re.I):
        return
    # Keep a coherent opening, give independent topics their own passages.
    lead=lines[0][1]
    sections=[None]*4
    ranks=[0]*4
    used={0}
    for j,(n,s,c) in enumerate(lines[1:3],1):
        if next(topics(s,c),None) is not None or len(lead)+len(s)>400:
            break
        if n-lines[0][0] > 3:
            break
        lead+=("" if lang in ("ja","zh") else " ")+s
        used.add(j)
    for i,(n,s,c) in enumerate(lines):
        if i in used:
            continue
        for tag in dict.fromkeys(topics(s,c)):
            if tag==1 and ANIMAL.search(s):
                continue
            # Prefer dated events, otherwise the most self-contained excerpt.
            rank=1+min(3,len(s)/110)+int(bool(tag==0 and re.search(r"\d{4}",s)))
            if rank>ranks[tag]:
                sections[tag]=i
                ranks[tag]=rank
            break
    used.update(i for i in sections if i is not None)
    chosen=[]
    for tag,i in enumerate(sections):
        if i is None:
            chosen.append(None)
            continue
        n,s,c=lines[i]
        for j in (i+1,i+2):
            if j in used or j>=len(lines) or lines[j][0]!=n:
                break
            k,next_s,chapter=lines[j]
            if len(s)+len(next_s)>460 or (tag==1 and ANIMAL.search(next_s)):
                break
            related=set(topics(next_s,chapter))
            if related and tag not in related:
                break
            s+=("" if lang in ("ja","zh") else " ")+next_s
            used.add(j)
        chosen.append(s)
    body=" ".join([lead]+[s for s in chosen if s])
    english=" ".join(extra_english(lang,body)) or None
    length=len(body)*(2 if lang in ("ja","zh","ko") else 1)
    # A dated event or livelihood can be important even in a short article.
    substantial=(length>=195 or bool(chosen[0] or chosen[2]) or
                 (length>=105 and (chosen[3] or re.search(r"\b(?:1[5-9][0-9]{2}|20[0-2][0-9])\b|\d{4}年",body))))
    if lang=="sv" and BOT.search(raw[:620]) and not (chosen[0] or chosen[2]):
        substantial=False
    if lang=="id" and not any(chosen) and not re.search(
        r"nelayan|ekonomi|penduduk|vegetasi|hutan|karang|pasir|sejarah|perang|abad|abad ke|kerajaan",body,re.I):
        substantial=False
    if lang=="fi" and "Kreikan saari" in body and "Hallinnollisesti" in body and not (chosen[0] or chosen[2] or chosen[3]):
        substantial=False
    if lang=="fr" and ("L’île est rocheuse" in body or "appartenant administrativement" in body) and not (chosen[0] or chosen[2] or chosen[1]):
        substantial=False
    if lang=="hr" and not (chosen[0] or chosen[2] or chosen[3]) and length<300:
        substantial=False
    if substantial:
        score=20+min(12,length//110)+sum(w for w,s in zip((4,3,5,2),chosen) if s)
    else:
        if length<85 and not english:
            return
        score=2+min(6,length//90)+sum(1 for s in chosen if s)
    return (lead,*chosen,english,score)


def parse(lang,raw):
    if lang in ("sv","ceb"):
        geo=(swedish if lang=="sv" else cebuano)(raw)
        if lang=="sv" and (not BOT.search(raw[:550]) or HISTORY.search(raw) or ECONOMY.search(raw)):
            source=article(lang,raw)
            if source and (source[-1]>=20 or not geo):
                return source
        if geo:
            lead,english,score=geo
            return (lead,None,None,None,None,english,score)
        return
    return article(lang,raw)


TABLES=("local_articles","local_stubs")
SCHEMA="""(key TEXT PRIMARY KEY,lang TEXT,title TEXT,url TEXT,history_url TEXT,
    lead TEXT,history TEXT,people TEXT,economy TEXT,nature TEXT,page INTEGER,method TEXT,
    offset_km REAL,english TEXT,score INTEGER) WITHOUT ROWID"""


def compile_table(destination,waiting=None):
    db=sqlite3.connect((RAW/"matches.sqlite").as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    known=[r[0] for r in db.execute("SELECT lang FROM complete ORDER BY lang")]
    if waiting:
        known.extend(lang for lang in waiting if lang not in known)
    temp=destination.with_suffix(".building")
    if temp.exists():
        raise FileExistsError(temp)
    out=sqlite3.connect(temp)
    out.execute("PRAGMA journal_mode=OFF")
    out.execute("PRAGMA synchronous=OFF")
    out.execute("PRAGMA cache_size=-170000")
    for table in TABLES:
        out.execute(f"CREATE TABLE {table}"+SCHEMA)
    out.execute("""CREATE TABLE sources(lang TEXT PRIMARY KEY,snapshot TEXT,archive TEXT,metadata TEXT,
          contributors TEXT,license TEXT,edits TEXT,geo_digest TEXT,props_digest TEXT)""")
    best={}
    for lang in known:
        for _ in range(110):
            language=db.execute("SELECT * FROM complete WHERE lang=?",(lang,)).fetchone()
            if language:
                break
            time.sleep(2)
        if not language:
            print("Skipped unavailable language",lang,flush=True)
            continue
        if lang not in TOPICS and lang!="ceb":
            continue
        out.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?)",(
            lang,"2023-11-01",f"{REPO}/tree/{REVISION}/20231101.{lang}",
            f"https://dumps.wikimedia.org/{lang}wiki/latest/",f"{lang}.wikipedia.org contributors",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            "Excerpted, condensed and normalized. Selected facts translated to English by rules.",
            language["geo_digest"],language["props_digest"]))
        counts=Counter()
        for p in db.execute("SELECT * FROM pages WHERE lang=? ORDER BY page",(lang,)):
            data=parse(lang,p["content"])
            if not data:
                continue
            key=p["key"]
            lead,history,people,economy,nature,english,score=data
            substantive=score>=20
            # Prefer stronger topical content, then independently checked joins.
            rank=(substantive,score,int(lang not in ("ceb","sv")),int(lang!="ceb"),
                ("name + coordinates","Wikidata","Wikidata + coordinates").index(p["method"]),
                int(bool(english)),len(lead),-(p["offset_km"] or 0))
            if key in best and best[key][0]>=rank:
                continue
            row=(key,lang,p["title"],p["url"],p["history_url"],lead,history,people,economy,nature,
                 p["page"],p["method"],p["offset_km"],english,score)
            best[key]=(rank,row)
            counts[TABLES[int(not substantive)]]+=1
        print(lang,dict(counts),flush=True)
    db.close()
    for is_stub,table in enumerate(TABLES):
        out.executemany(f"INSERT INTO {table} VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (row for key,(rank,row) in sorted(best.items()) if rank[0]!=bool(is_stub)))
        print(table,*out.execute(f"SELECT count(*),count(english),min(score),max(score) FROM {table}").fetchone(),flush=True)
    polish(out)
    out.commit()
    assert out.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert not out.execute("SELECT 1 FROM local_articles JOIN local_stubs USING(key) LIMIT 1").fetchone()
    out.close()
    temp.replace(destination)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft",action="store_true")
    parser.add_argument("--wait",nargs="*",help="Wait for any in-progress language scans after processing ready sources")
    args=parser.parse_args()
    compile_table(RAW/"draft.sqlite" if args.draft else ROOT/"data"/"local_text.sqlite",args.wait)
