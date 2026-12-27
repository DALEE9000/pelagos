"""Retain public map evidence with precise name and distance agreement."""
from collections import defaultdict,Counter
import csv
import gzip
import html
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
import zipfile
from deep_text_fetch import RAW,ROOT,init
from local_text_match import distance


def norm(value):
    return "".join(c for c in unicodedata.normalize("NFC",value.casefold()) if c.isalnum())


def index(src,country):
    db=sqlite3.connect((ROOT/"data"/"names2.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)
    labels=defaultdict(set)
    eligible={}
    for k,n,x,y in src.execute("SELECT key,name,x,y FROM wanted WHERE country=?",(country,)):
        if not x or not y or not n:
            continue
        eligible[k]=(n,x,y)
        names={n}
        if k[0]=="n":
            alt=db.execute("SELECT aliases FROM names WHERE id=?",(int(k[1:]),)).fetchone()
            if alt and alt[0]:
                names.update(alt[0].split(","))
        for name in names:
            s=norm(name)
            if len(s)>=3:
                labels[s].add(k)
    db.close()
    return labels,eligible


def candidate(lookup,names,points,limit,margin):
    labels,eligible=lookup
    keys=set()
    for n in names:
        keys.update(labels.get(norm(n),()))
    if not keys or not points:
        return
    scores=[]
    for key in keys:
        n,x,y=eligible[key]
        km=min(distance(y,x,lat,lon) for lat,lon in points)
        if km<=limit+margin:
            scores.append((km,key))
    scores.sort()
    if not scores or scores[0][0]>limit or (len(scores)>1 and scores[1][0]-scores[0][0]<margin):
        return
    return scores[0]


def chunks(stream):
    end=b"</app:Sted>"
    tail=b""
    while part:=stream.read(4*1024*1024):
        parts=(tail+part).split(end)
        tail=parts.pop()
        yield from parts


def fields(block,key):
    return [html.unescape(f.strip()) for f in re.findall(r"<app:"+key+r">([^<]*)</app:"+key+">",block)]


def get(block,key):
    return next(iter(fields(block,key)),None)


def norway(src):
    output=RAW/"no_links.jsonl"
    if output.exists():
        return
    lookup=index(src,"Norway")
    accepted=(b"<app:navneobjekttype>holme",b"<app:navneobjekttype>skj",b"<app:navneobjekttype>\xc3\xb8y")
    counts=Counter()
    categories=Counter()
    total=0
    with zipfile.ZipFile(RAW/"no_archive.zip") as archive, archive.open(archive.namelist()[0]) as inp, output.with_suffix(".partial").open("w",encoding="utf8") as out:
        for i,chunk in enumerate(chunks(inp)):
            if i%200000==0:
                print("Read",i,"Matched",total,flush=True)
            if not any(test in chunk for test in accepted) or b"<app:stedstatus>aktiv<" not in chunk:
                continue
            s=chunk.decode("utf8")
            category=get(s,"navneobjekttype")
            categories[category]+=1
            names=fields(s,"langnavn")
            points=[(float(x),float(y)) for x,y in re.findall(r"<gml:pos>([\d.]+) ([\d.]+)</gml:pos>",s.partition("<app:stedsnavn>")[0])]
            matched=candidate(lookup,names,points,.45,.22)
            if not matched:
                continue
            km,key=matched
            record=dict(key=key,km=km,name=lookup[1][key][0],category=category,municipality=get(s,"kommunenavn"),num=get(s,"stedsnummer"),forms=[])
            for detail in re.findall(r"<app:Stedsnavn>(.*?)</app:Stedsnavn>",s,re.S):
                language=get(detail,"språk")
                for form in re.findall(r"<app:Skrivemåte>(.*?)</app:Skrivemåte>",detail,re.S):
                    label=get(form,"langnavn")
                    maps=[]
                    dated=[]
                    for ref in re.findall(r"<app:Kartforekomst>(.*?)</app:Kartforekomst>",form,re.S):
                        if get(ref,"offentligBruk")=="true":
                            maps.append((get(ref,"kartblad"),get(ref,"produktkode"),get(ref,"utgivelsesår")))
                    for ref in re.findall(r"<app:Dokument>(.*?)</app:Dokument>",form,re.S):
                        if get(ref,"offentligBruk")=="true":
                            dated.append((get(ref,"dokumenttype"),get(ref,"dokumentdato"),get(ref,"beskrivelse")))
                    counts.update([str(q[1]) for q in maps])
                    record["forms"].append(dict(label=label,language=language,status=get(form,"skrivemåtestatus"),
                                        preferred=get(form,"prioritertSkrivemåte"),date=get(form,"statusdato"),maps=maps,dated=dated))
            out.write(json.dumps(record,ensure_ascii=False)+"\n")
            total+=1
    output.with_suffix(".partial").replace(output)
    print("Norway",total,counts.most_common(12),categories.most_common(15),flush=True)


def finland(src):
    lookup=index(src,"Finland")
    output=RAW/"fi_links.jsonl"
    total=0
    with output.open("w",encoding="utf8") as out:
        for filename in RAW.glob("fin_islands_*.csv.gz"):
            for row in csv.DictReader(gzip.open(filename,"rt",encoding="utf8")):
                accuracy=row["accuracy"]
                point=accuracy.startswith("Kerääjä on sijoittanut")
                square=accuracy=="Paikka sijaitsee keruukartalla tämän karttaruudun alueella."
                if not point and not square:
                    continue
                if not re.fullmatch(r"(?:18|19|20)\d\d",row["date"]):
                    continue
                pos=[(float(row["lat"]),float(row["lng"]))]
                matched=candidate(lookup,[row["name"]],pos,.42 if point else .71,.25 if point else .65)
                if matched:
                    km,key=matched
                    row.update(key=key,km=km,point=point,kind=filename.name.split("_")[2].split(".")[0])
                    out.write(json.dumps(row,ensure_ascii=False)+"\n")
                    total+=1
    print("Finland",total,flush=True)


if __name__=="__main__":
    source=init()
    finland(source)
    norway(source)
