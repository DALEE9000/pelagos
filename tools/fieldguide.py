"""Collect reference pages and select freely licensed field-guide photography."""
import concurrent.futures as futures
import html
import json
import re
import sys
import time
import urllib.parse as u
import urllib.request as h
from pathlib import Path

raw = Path("raw/atlas")
assets = Path("public/assets")
raw.mkdir(parents=True,exist_ok=True)
assets.mkdir(parents=True,exist_ok=True)
articles = dict(line.split(" ",1) for line in """bora-bora Bora Bora
rapa-nui Easter Island
tristan Tristan da Cunha
socotra Socotra
pitcairn Pitcairn Island
ducie Ducie Island
lord-howe Lord Howe Island
aogashima Aogashima
bouvet Bouvet Island
st-helena Saint Helena
palmyra Palmyra Atoll
henderson Henderson Island (Pitcairn Islands)
midway Midway Atoll
niue Niue
funafuti Funafuti
clipperton Clipperton Island
surtsey Surtsey
heimaey Heimaey
galapagos Galápagos Islands
aldabra Aldabra
diego-garcia Diego Garcia
montserrat Montserrat
tromelin Tromelin Island
eclipse Kiritimati
mauna Hawaii (island)
south-georgia South Georgia
ellesmere Ellesmere Island
jan-mayen Jan Mayen
komodo Komodo (island)
lizard Lizard Island
chagos Great Chagos Bank
macquarie Macquarie Island
whale Whale Island, New Zealand
antarctic Deception Island
saba Saba (island)
azores Pico Island
stromboli Stromboli
madeira Madeira
malta Gozo
faroe Mykines, Faroe Islands
rockall Rockall
emerald Emerald Island (phantom)
great-blue-hole Great Blue Hole
lost-city Lost City Hydrothermal Field
mariana Challenger Deep
point-nemo Point Nemo
sargasso Sargasso Sea
mauritius Mauritius
raja-ampat Raja Ampat Islands
maldives Malé
tubbataha Tubbataha Reef
shirase East Ongul Island
victoria Victoria Island (Canada)
kilwa Kilwa Kisiwani
kerguelen Kerguelen Islands
nauru Nauru
north-sentinel North Sentinel Island
tahiti Tahiti
hawaii Kauai
tuamotu Rangiroa
samoa Savai'i
vanuatu Tanna (island)
gough Gough Island
cocos Cocos Island""".splitlines())

def fetch(url, path):
    if not path.exists():
        req=h.Request(url,headers={"User-Agent":"Pelagos/1.0 educational atlas (local field guide research)"})
        with h.urlopen(req,timeout=22) as f:
            body=f.read()
        path.write_bytes(body)
        time.sleep(.75)
    return path.read_bytes()
def clean(s):
    return " ".join(html.unescape(re.sub(r"<.*?>"," ",s,flags=re.S)).split())
def article(pair):
    key,title=pair
    url="https://en.wikipedia.org/wiki/"+u.quote(title.replace(" ","_"))
    src=fetch(url,raw/(key+".html")).decode("utf8")
    photos=list(dict.fromkeys(re.findall(r'commons/thumb/\w/\w\w/([^/"]+?\.[Jj][Pp][Ee]?[Gg])/',src)))
    src=re.sub("<(style|script).*?</\\1>", "",src,flags=re.S)
    src=src[src.find('class="mw-parser-output'):] if 'class="mw-parser-output' in src else src[src.find("<body"):]
    report=clean(src[:src.find('<h2 id="References"')])
    (raw/(key+".txt")).write_text(report,encoding="utf8")
    return key,[u.unquote(photo) for photo in photos]
def parallel(fn,values):
    with futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs={pool.submit(fn, v):v for v in values}
        for job in futures.as_completed(jobs):
            try:
                yield job.result()
            except Exception as exc:
                print(jobs[job],exc,flush=True)
if __name__=="__main__" and sys.argv[1]=="articles":
    (raw/"photos.json").write_text(json.dumps(dict(parallel(article,articles.items())),indent=2))

def pictures():
    listing=json.loads((raw/"photos.json").read_text())
    options={"bora-bora":5,"rapa-nui":2,"tristan":7,"socotra":3,"lord-howe":10,"bouvet":3,
        "st-helena":3,"palmyra":1,"niue":2,"funafuti":2,"clipperton":2,"galapagos":0,"tromelin":2,
        "jan-mayen":2,"antarctic":2,"saba":1,"madeira":2,"mariana":13,"raja-ampat":1,"mauritius":3,
        "kilwa":1,"nauru":3,"tahiti":1,"hawaii":20,"tuamotu":3,"vanuatu":1,"gough":2,
        "point-nemo":-1,"emerald":-1}
    picks={k:v[options.get(k,0)] for k,v in listing.items() if v and options.get(k,0)>=0}
    picks.update({"bora-alt":listing["bora-bora"][2],"bora-high":listing["bora-bora"][4],"bora-air":listing["bora-bora"][3],"ball":listing["lord-howe"][9]})
    out={}
    for start in range(0,len(picks),15):
        selection=list(picks.items())[start:start+15]
        titles="|".join("File:"+n for k,n in selection)
        req="https://commons.wikimedia.org/w/api.php?"+u.urlencode(dict(action="query",format="json",prop="imageinfo",iiprop="url|extmetadata",iiurlwidth=960,titles=titles))
        info=json.loads(fetch(req,raw/f"credits{start}.json"))["query"]
        for key,name in selection:
            page=next((p for p in info["pages"].values() if p["title"][5:].replace(" ","_")==name and p.get("imageinfo")),None)
            if not page: continue
            img=page["imageinfo"][0]
            meta=img["extmetadata"]
            def get(k): return clean(meta.get(k,{}).get("value",""))
            license=get("LicenseShortName")
            if not license.startswith(("CC BY","CC0","Public domain","Attribution")): continue
            out[key]=dict(image="/assets/"+key+".jpg",credit=get("Artist")+" · "+license,
                creditUrl=img["descriptionurl"],licenseUrl=get("LicenseUrl"),file=name,url=img.get("thumburl",img["url"]))
    def download(pair):
        k,photo=pair
        url=photo.pop("url")
        data=fetch(url,assets/(k+".jpg"))
        if not data.startswith(b"\xff\xd8"):
            raise ValueError("not JPEG")
        return k,photo
    Path("data/photos.json").write_text(json.dumps(dict(parallel(download,out.items())),ensure_ascii=False,indent=2),encoding="utf8")
if __name__=="__main__" and sys.argv[1]=="pictures": pictures()
