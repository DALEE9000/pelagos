"""Build the island gazetteer. Python 3.10+, SQLite FTS5/RTree, no packages."""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import re
import shutil
import sqlite3
import urllib.request
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw" / "names"
OUT = ROOT / "data" / "names.sqlite"
BASE = "https://download.geonames.org/export/dump/"
SOURCES = {
    f: BASE + f for f in (
        "allCountries.zip", "alternateNamesV2.zip", "countryInfo.txt",
        "admin1CodesASCII.txt", "featureCodes_en.txt", "readme.txt",
    )
}
SOURCES.update({
    "map_units.geojson": "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_map_units.geojson",
    "territories.json": "https://api.worldbank.org/v2/country/all?format=json&per_page=400",
    "indicators.json": "https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL;NY.GDP.PCAP.CD?format=json&source=2&date=2020:2026&per_page=5000",
})
TYPES = {
    "ISL": "Island", "ISLET": "Islet", "ISLS": "Island group",
    "ISLX": "Island section", "ISLT": "Land-tied island",
    "ISLM": "Mangrove island", "ISLF": "Artificial island", "ATOL": "Atoll",
}


def download(refresh):
    RAW.mkdir(parents=True, exist_ok=True)
    for file, url in SOURCES.items():
        target = RAW / file
        if target.is_file() and not refresh:
            continue
        print("Downloading", file, flush=True)
        partial = target.with_suffix(".tmp")
        with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as f:
            shutil.copyfileobj(response, f)
        partial.replace(target)


def extract():
    """Buffer to keep memory usage flat, never inflate the full worldwide dump on disk."""
    selected = set()
    with (RAW / "islands.txt").open("wb") as out, ZipFile(RAW / "allCountries.zip") as z:
        for row in io.BufferedReader(z.open("allCountries.txt"), 2**20):
            if b"\tT\tISL" in row or b"\tT\tATOL\t" in row:
                selected.add(row.partition(b"\t")[0])
                out.write(row)
    print(f"Found {len(selected):,} island features", flush=True)
    with (RAW / "links.txt").open("wb") as out, ZipFile(RAW / "alternateNamesV2.zip") as z:
        for row in io.BufferedReader(z.open("alternateNamesV2.txt"), 2**20):
            if b"\twkdt\t" in row or b"\tlink\t" in row:
                if row.split(b"\t", 2)[1] in selected:
                    out.write(row)


def lines(file):
    with (RAW / file).open(encoding="utf-8") as f:
        for row in f:
            if row.strip() and not row.startswith("#"):
                yield row.rstrip("\n").split("\t")


def load_json(file):
    return json.loads((RAW / file).read_text(encoding="utf-8"))


def name_rows():
    admins = {r[0]: r[1] for r in lines("admin1CodesASCII.txt")}
    wiki, wd = {}, {}
    for _, gid, code, link, *_ in lines("links.txt"):
        if code == "wkdt" and re.fullmatch("Q[1-9][0-9]*", link):
            wd[gid] = link
        elif re.fullmatch(r'https?://[a-z0-9-]+\.wikipedia\.org/wiki/[^<>"\\]+', link):
            link = link.replace("http://", "https://", 1)
            if gid not in wiki or link.startswith("https://en."):
                wiki[gid] = link
    for row in lines("islands.txt"):
        gid, name, ascii_name, alt, lat, lon, _, code, cc, cc2, a1, *rest = row
        population, elevation, _, timezone, updated = rest[-5:]
        assert code in TYPES and -90 <= float(lat) <= 90 and -180 <= float(lon) <= 180
        aliases = ",".join(dict.fromkeys(a for a in alt.split(",") if a and a != name))
        cc2 = ",".join(c for c in cc2.split(",") if c != cc)
        yield (
            int(gid), name, ascii_name, aliases, float(lat), float(lon), code,
            cc, cc2, admins.get(cc + "." + a1), int(population) or None,
            int(elevation) if elevation else None, timezone or None, updated,
            wiki.get(gid), wd.get(gid),
        )


def territories():
    geo = {r[0]: r for r in lines("countryInfo.txt")}
    wdi, observations = load_json("indicators.json")
    meta, economies = load_json("territories.json")
    assert meta["pages"] == 1 and wdi["pages"] == 1
    economies = {r["id"]: r for r in economies if r["region"]["id"] != "NA"}
    latest = {}
    for obs in observations:
        key = (obs["countryiso3code"], obs["indicator"]["id"])
        if obs["value"] is not None:
            latest[key] = max(latest.get(key, (0, None)), (int(obs["date"]), obs["value"]))
    units = {}
    for feature in load_json("map_units.geojson")["features"]:
        row = feature["properties"]
        cc = row["ISO_A2_EH"]
        # Map units can share ISO codes. Prefer the main unit (e.g. France over
        # Clipperton and Australia over the Coral Sea Islands).
        if cc not in units or row["ADM0_A3"] == geo.get(cc, [None, None])[1] == row["GU_A3"]:
            units[cc] = row
        if row["ADMIN"] == "United States Minor Outlying Islands":
            units["UM"] = row

    statuses = {
        "AW CW SX": "Constituent country of the Kingdom of the Netherlands",
        "BQ": "Caribbean public bodies of the Netherlands",
        "GG IM JE": "Crown dependency",
        "AI BM KY MS PN SH TC VG": "British overseas territory",
        "FK GS GI": "British overseas territory, disputed",
        "IO PS EH": "Disputed status",
        "GL FO": "Self-governing within the Kingdom of Denmark",
        "CK NU": "Self-governing in free association with New Zealand",
        "TK": "Territory of New Zealand",
        "PR MP": "US commonwealth",
        "VI GU AS": "US territory",
        "UM": "US insular areas",
        "BL MF PF PM WF": "French overseas collectivity",
        "GP MQ GF RE YT": "Overseas France",
        "HK MO": "Special administrative region",
        "AN": "Former territory",
        "AQ": "Antarctic Treaty System",
        "CC CX HM NF": "Australian external territory",
        "SJ": "Norwegian territories",
        "AX": "Autonomous region of Finland",
        "IL": "Country",
    }
    status = {cc: text for group, text in statuses.items() for cc in group.split()}
    for cc, geo_row in geo.items():
        if cc == "CS":
            continue  # Obsolete ISO code without records in this gazetteer.
        iso3, name, capital, currency = (geo_row[i].strip() for i in (1, 4, 5, 10))
        name = {
            "AX": "Åland Islands", "CW": "Curaçao", "RE": "Réunion",
            "BL": "Saint Barthélemy", "CC": "Cocos (Keeling) Islands",
            "FM": "Federated States of Micronesia", "PN": "Pitcairn Islands",
            "SH": "Saint Helena, Ascension and Tristan da Cunha",
        }.get(cc, name)
        if cc == "BG":
            currency = "EUR"
        unit = units.get(cc, {})
        sovereign = unit.get("SOVEREIGNT")
        if cc in {"PS", "EH", "IO", "AQ", "TW", "CK", "NU", "XK"}:
            sovereign = None
        if cc in {"AN", "IO", "UM", "HM", "BV"}:
            currency = capital = None
        if cc in {"NR", "GS", "SJ", "TF", "SH"}:
            capital = None
        if cc == "SH":
            currency = None  # Currencies differ between the three constituent parts.
        econ = economies.get(iso3, {})
        income = econ.get("incomeLevel", {}).get("value")
        pop_year, pop = latest.get((iso3, "SP.POP.TOTL"), (None, None))
        gdp_year, gdp = latest.get((iso3, "NY.GDP.PCAP.CD"), (None, None))
        classification = status.get(cc, unit.get("TYPE"))
        if classification in {"Geo unit", "Geo core", "Sovereignty", "Sovereign country"}:
            classification = "Country"
        yield (
            cc, name, iso3, capital or None, currency or None, sovereign, classification,
            unit.get("SUBREGION") if cc != "UM" else None,
            income, pop, pop_year, gdp, gdp_year,
        )


def build(out=OUT, enrich=False):
    out.parent.mkdir(parents=True, exist_ok=True)
    building = out.with_suffix(".building")
    building.unlink(missing_ok=True)
    db = sqlite3.connect(building)
    db.executescript("""
        PRAGMA journal_mode = OFF;
        PRAGMA synchronous = OFF;
        PRAGMA temp_store = MEMORY;
        PRAGMA cache_size = -100000;
        CREATE TABLE names (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, ascii TEXT, aliases TEXT,
            lat REAL NOT NULL, lon REAL NOT NULL, code TEXT, cc TEXT, cc2 TEXT,
            admin TEXT, population INTEGER, elevation INTEGER, timezone TEXT,
            updated TEXT, wiki TEXT, wikidata TEXT
        );
        CREATE TABLE types (code TEXT PRIMARY KEY, label TEXT, description TEXT);
        CREATE TABLE territories (
            cc TEXT PRIMARY KEY, name TEXT, iso3 TEXT, capital TEXT, currency TEXT,
            sovereign TEXT, status TEXT, region TEXT, income TEXT, population INTEGER,
            pop_year INTEGER, gdp_per_capita REAL, gdp_year INTEGER
        );
    """)
    db.executemany("INSERT INTO territories VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", territories())
    db.executemany("INSERT INTO types VALUES(?,?,?)", (
        (r[0][2:], TYPES[r[0][2:]], r[2]) for r in lines("featureCodes_en.txt")
        if r[0].startswith("T.") and r[0][2:] in TYPES
    ))
    db.executemany("INSERT INTO names VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", name_rows())
    if enrich:
        from names_wikidata import add_facts
        add_facts(db, RAW)
    db.executescript("""
        CREATE INDEX names_cc ON names(cc);
        CREATE INDEX names_name ON names(name COLLATE NOCASE);
        CREATE INDEX names_ascii ON names(ascii COLLATE NOCASE);
        CREATE VIRTUAL TABLE names_rtree USING rtree(id,minlon,maxlon,minlat,maxlat);
        INSERT INTO names_rtree SELECT id,lon,lon,lat,lat FROM names;
        CREATE VIRTUAL TABLE names_fts USING fts5(
            name, ascii, aliases, content='names', content_rowid='id',
            tokenize='unicode61 remove_diacritics 2', prefix='2 3'
        );
        INSERT INTO names_fts(names_fts) VALUES('rebuild');
        INSERT INTO names_fts(names_fts) VALUES('optimize');
        INSERT INTO names_fts(names_fts,rank) VALUES('integrity-check',1);
        ANALYZE;
    """)
    db.close()
    db = sqlite3.connect(building.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.execute("PRAGMA cache_size = -100000")
    assert db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    assert db.execute("SELECT rtreecheck('names_rtree')").fetchone()[0] == "ok"
    assert not db.execute("""
        SELECT 1 FROM names n LEFT JOIN territories t ON n.cc=t.cc
        LEFT JOIN types k ON n.code=k.code
        WHERE k.code IS NULL OR (n.cc!='' AND t.cc IS NULL) LIMIT 1
    """).fetchone()
    print("Features, links, QIDs, population, elevation", db.execute(
        "SELECT count(*),count(wiki),count(wikidata),count(population),count(elevation) FROM names"
    ).fetchone())
    db.close()
    building.replace(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Redownload all source files")
    parser.add_argument("--cached", action="store_true", help="Reuse prefiltered local files")
    parser.add_argument("--wikidata", action="store_true", help="Merge the Wikidata exports")
    parser.add_argument("--out", type=Path, default=OUT, help="Output database path")
    options = parser.parse_args()
    if not options.cached:
        download(options.refresh)
        extract()
    build(options.out.resolve(), options.wikidata)
