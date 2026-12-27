"""Fetch open Wikidata structured records. One request at a time with a cooldown."""
import argparse
import shutil
import time
import urllib.parse as parse
import urllib.request as request
from xml.etree import ElementTree as ET

if __package__:
    from .names import RAW
    from .names_wikidata import FEATURES
else:
    from names import RAW
    from names_wikidata import FEATURES

# All entries must be directly classified by Wikidata and geolocated.
# Restricting the set avoids unrelated classes such as submerged rocks.
FILTER = "VALUES ?class { " + " ".join("wd:" + q for q in FEATURES) + " } " \
    "?item wdt:P31 ?class; wdt:P625 ?place . "
COUNTRY = " OPTIONAL { ?item wdt:P1566 ?gid } OPTIONAL { ?item wdt:P17/wdt:P297 ?cc } "


def select(fields, terms, suffix=""):
    return "SELECT " + fields + " WHERE { " + FILTER + terms + " }" + suffix


def quantity(field, prop):
    return select(
        f"?item ?{field} ?unit",
        f"?item p:{prop} ?stmt . ?stmt a wikibase:BestRank; psv:{prop} ?val . "
        f"?val wikibase:quantityAmount ?{field} ; wikibase:quantityUnit ?unit . "
        "FILTER NOT EXISTS { ?stmt pq:P518 ?part }",
    )


QUERIES = {
    "wd_names.xml": select("?item ?class ?gid ?place ?name ?cc",
                           '?item rdfs:label ?name . FILTER(LANG(?name) = "en")' + COUNTRY),
    "wd_pop.xml": select("?item ?pop ?time",
                         "?item p:P1082 ?stmt . ?stmt a wikibase:BestRank; "
                         "ps:P1082 ?pop ; pq:P585 ?time . FILTER NOT EXISTS { ?stmt pq:P518 ?part }"),
    "wd_media.xml": select("?item ?gid ?place ?article ?image",
                           "OPTIONAL { ?item wdt:P1566 ?gid } "
                           "OPTIONAL { ?article schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>. } "
                           "OPTIONAL { ?item wdt:P18 ?image } FILTER(BOUND(?article)||BOUND(?image))"),
}

EXTRA = {
    "wd_area.xml": quantity("area", "P2046"),
    "wd_elevation.xml": quantity("elevation", "P2044"),
    "wd_local.xml": select("?item ?class ?gid ?place (MIN(STR(?label)) AS ?name) ?cc",
                           'FILTER NOT EXISTS { ?item rdfs:label ?en . FILTER(LANG(?en) = "en") } '
                           "?item rdfs:label ?label ." + COUNTRY, " GROUP BY ?item ?class ?gid ?place ?cc"),
    "wd_water.xml": select("?item ?water", '?item wdt:P206 ?body . ?body rdfs:label ?water . '
                           'FILTER(LANG(?water) = "en")'),
}


def fetch(extra=False):
    RAW.mkdir(parents=True, exist_ok=True)
    previous = False
    for file, sparql in (QUERIES | (EXTRA if extra else {})).items():
        path = RAW / file
        if path.is_file():
            continue
        if previous:
            time.sleep(65)
        previous = True
        print("Fetching", file, flush=True)
        url = "https://query.wikidata.org/sparql?" + parse.urlencode(dict(query=sparql, format="xml"))
        req = request.Request(url, headers={
            "User-Agent": "IslandExplorer/1.0 (local educational gazetteer compiler, one-time data enrichment)",
            "Accept": "application/sparql-results+xml"
        })
        temp = path.with_suffix(".partial")
        try:
            with request.urlopen(req, timeout=90) as src, temp.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            for _, el in ET.iterparse(temp):
                el.clear()
            temp.replace(path)
            print(f"{file}: {path.stat().st_size:,} bytes", flush=True)
        except Exception as exc:
            print(f"{file}: {exc}", flush=True)
            if getattr(exc,"code",None) == 429:
                break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extra', action='store_true', help='Include optional exports')
    fetch(parser.parse_args().extra)
