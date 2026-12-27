"""Build documentary histories from published map references and name slips."""
from collections import Counter,defaultdict
import datetime
import json
import re
import sqlite3
from deep_text_fetch import RAW
from deep_text_scan import norm
from deep_text_pacific import queensland


CCBY="https://creativecommons.org/licenses/by/4.0/"
KOTUS="Nimiarkisto · Kotimaisten kielten keskus (Kotus) via Aalto University"
SSR="Kartverket · Sentralt stedsnavnregister (SSR)"


def records(filename):
    groups=defaultdict(list)
    with (RAW/filename).open(encoding="utf8") as f:
        for line in f:
            row=json.loads(line)
            groups[row["key"]].append(row)
    return groups


def courtesy_list(values):
    if len(values)==1:
        return values[0]
    if len(values)==2:
        return " and ".join(values)
    return ", ".join(values[:-1])+", and "+values[-1]


def finland(keys):
    feature={"17":"islands","3":"an island group","41":"an island","73":"an islet"}
    for key,rows in records("fi_links.jsonl").items():
        rows=[r for r in rows if key in keys and 1850<=int(r["date"])<=2026 and r.get("parish")]
        if not rows:
            continue
        # Prefer a precise mark over a map square, then the earliest field date.
        rows.sort(key=lambda r:(not r["point"],r["date"],r["km"]))
        row=rows[0]
        name=row["name"]
        if not re.fullmatch(r"[\w' \-.,’()]+",name):
            continue
        year=int(row["date"])
        parish=re.sub(r" \d{3,}$","",row["parish"]).strip()
        if len(parish)<2 or len(parish)>44 or not parish[0].isupper():
            continue
        url="https://nimiarkisto.fi/wiki/"+row["s"].rsplit("/",1)[-1]
        evidence=f"The {year} field record in the {parish} parish collection gives the name “{name}” and identifies the feature as {feature[row['kind']]}."
        if row["point"]:
            evidence+=" The collector marked its location on the survey map."
            method="name + collector's map point"
        else:
            evidence+=" The archive identifies a map square, so the match to this particular location is approximate."
            method="name + field map square (approximate)"
        yield (key,KOTUS,name+" · "+parish+" parish collection",url,CCBY,evidence,year,method,row["km"])


MAPS={
    "hovedkartserien-Sjø":("main nautical chart",0),
    "havnekartserien":("harbour chart",1),
    "kystkartserien":("coastal chart",2),
    "norge1til50000":("1:50,000 national map sheet",3),
    "økonomiskKartverk1til5000":("1:5,000 Economic Map sheet",4),
    "økonomiskKartverk1til10000":("1:10,000 Economic Map sheet",5),
    "båtsportkart":("leisure chart",6),
    "turkart":("recreation map",7),
    "rektangelkart1til100000":("1:100,000 historical map sheet",8),
}


def year_of(date):
    if not date or not re.fullmatch(r"\d{4}(?:-\d\d-\d\d)?",date):
        return None
    year=int(date[:4])
    return year if 1750<=year<=2026 else None


def reference_list(form):
    sources={}
    for sheet,product,issued in form["maps"]:
        if product not in MAPS or not sheet or not re.fullmatch(r"[\w\-/.]{1,20}",sheet):
            continue
        if sheet in ("0","00","0000","Ukjent","ukjent","-"):
            continue
        category,rank=MAPS[product]
        evidence=category+" "+sheet
        publication=year_of(issued)
        if publication:
            evidence+=f" ({publication} edition)"
        if rank not in sources or publication:
            sources[rank]=(evidence,publication)
    # A recreation map can clarify a reference but it is a weak sole anchor.
    return [sources[r] for r in sorted(sources)][:3]


def norwegian_row(key,row):
    if row["category"]=="øyr" or not row["num"] or not row["num"].isdigit():
        return
    label=row["name"]
    candidates=[]
    for form in row["forms"]:
        if not form["label"] or not re.fullmatch(r"[\w' \-.,’()]+",form["label"]):
            continue
        current=form["status"] in ("godkjent","vedtatt","vedtattNavneledd")
        matches=norm(form["label"])==norm(label)
        # A formerly rejected spelling can still occur on a specific map, but a
        # free-standing rejected alternative is not an accepted record.
        if not matches and not current:
            continue
        mapped=reference_list(form)
        old_years=[year_of(d) for k,d,b in form["dated"] if k=="SSR" and b=="Skrivemåtestatusdato fra SSR" and year_of(d)]
        inherited=min(old_years) if old_years else None
        decision=year_of(form["date"]) if form["status"]=="vedtatt" else None
        editions=[y for _,y in mapped if y]
        if not mapped or not (inherited or decision or editions):
            continue
        # The 1991 transition date was a blanket legal status assignment.
        if inherited==1991 and not (decision or editions):
            continue
        if not current and not editions and not inherited:
            continue
        candidates.append(((matches,current,len(mapped),bool(inherited),bool(decision)),form,mapped,inherited,decision,editions))
    if not candidates:
        return
    _,form,mapped,inherited,decision,editions=max(candidates,key=lambda q:q[0])
    original=form["label"]
    year=inherited or decision or min(editions)
    charts=courtesy_list([x for x,_ in mapped])
    if inherited:
        text=f"Norway’s place-name register preserves a {inherited} spelling record for “{original}”."
    elif decision:
        text=f"A {decision} naming decision in Norway’s place-name register records the spelling “{original}”."
    else:
        text=f"Norway’s place-name register traces “{original}” to published maps."
    text+=f" Kartverket documents this form on {charts}."
    alternatives=[f for f in row["forms"] if f["preferred"]=="true" and f["label"]!=original
        and f["status"] in ("vedtatt","godkjent") and f["language"]==form["language"]
        and re.fullmatch(r"[\w' \-.,’()]+",f["label"] or "")]
    if alternatives:
        alt=alternatives[0]
        if alt["status"]=="vedtatt" and year_of(alt["date"]) and year_of(alt["date"])>=year:
            text+=f" A {year_of(alt['date'])} decision lists “{alt['label']}” as the preferred spelling."
        else:
            text+=f" The register lists “{alt['label']}” as the preferred spelling."
    elif decision and inherited and decision>inherited:
        text+=f" The formal spelling decision is dated {decision}."
    elif form["status"] in ("avslått","avslåttNavneledd","historisk"):
        # Suppress obsolete forms where the same entry offers no accepted form.
        return
    elif form["status"] not in ("vedtatt","godkjent","vedtattNavneledd"):
        return
    url="https://stadnamn.kartverket.no/fakta/"+row["num"]
    return (key,SSR,original+" · Kartverket "+row["num"],url,CCBY,text,year,
            "name + chart or map evidence + coordinates",row["km"])


def norway(keys):
    for key,rows in records("no_links.jsonl").items():
        if key not in keys:
            continue
        rows.sort(key=lambda r:r["km"])
        if len(rows)>1 and rows[1]["km"]-rows[0]["km"]<.15:
            continue
        candidate=norwegian_row(key,rows[0])
        if candidate:
            yield candidate


def insert(out,keys):
    out.execute("""CREATE TABLE deep_records(key TEXT PRIMARY KEY,source TEXT,title TEXT,url TEXT,license TEXT,
        history TEXT,year INTEGER,method TEXT,offset_km REAL) WITHOUT ROWID""")
    for gen in (finland,norway,queensland):
        result=list(gen(keys))
        if not result:
            continue
        out.executemany("INSERT INTO deep_records VALUES(?,?,?,?,?,?,?,?,?)",result)
        print(gen.__name__,len(result),min(r[6] for r in result),max(r[6] for r in result),flush=True)


if __name__=="__main__":
    from deep_text_fetch import init
    db=init()
    keys={k for k, in db.execute("SELECT key FROM wanted")}
    out=sqlite3.connect(RAW/"record_preview.sqlite")
    out.execute("DROP TABLE IF EXISTS deep_records")
    with out:
        insert(out,keys)
    for r in out.execute("SELECT key,history FROM deep_records ORDER BY random() LIMIT 6"):
        print(*r)
    out.close()
