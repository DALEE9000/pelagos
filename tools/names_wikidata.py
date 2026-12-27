"""Merge only Wikidata island features with usable terrestrial coordinates."""
from collections import defaultdict
from datetime import date
import math
import re
import unicodedata
from urllib.parse import quote, unquote
from xml.etree import ElementTree


# Earlier entries take priority over broader classes.
FEATURES = {
    "Q42523": ("ATOL", "Atoll"),
    "Q33837": ("ISLS", "Archipelago"),
    "Q13691": ("ISLF", "Artificial island"),
    "Q1161185": ("ISL", "Volcanic island"),
    "Q139595919": ("ISL", "Reef island"),
    "Q139595932": ("ISL", "Limestone island"),
    "Q555937": ("ISLT", "Tidal island"),
    "Q1226252": ("ISLT", "Tied island"),
    "Q216851": ("ISLET", "Skerry"),
    "Q1205140": ("ISL", "Barrier island"),
    "Q503481": ("ISLET", "Cay"),
    "Q162602": ("ISL", "River island"),
    "Q863974": ("ISL", "Lake island"),
    "Q202199": ("ISL", "Inland island"),
    "Q207524": ("ISLET", "Islet"),
    "Q1065592": ("ISL", "Island"),  # No dated evidence of population.
    "Q23442": ("ISL", "Island"),
}
AREA_UNITS = {"Q712226": 1, "Q25343": 1e-6, "Q35852": 0.01, "Q232291": 2.589988110336}
HEIGHT_UNITS = {"Q11573": 1, "Q3710": 0.3048}


def parse(raw, key):
    path = raw / f"wd_{key}.xml"
    if not path.exists():
        print("No local export for", key, flush=True)
        return
    for _, element in ElementTree.iterparse(path):
        if element.tag.endswith("}result"):
            attrs = {node.attrib["name"]: node[0].text or "" for node in element}
            element.clear()
            qid = attrs.pop("item").rsplit("/", 1)[-1]
            if re.fullmatch(r"Q[1-9][0-9]*", qid):
                yield qid, attrs


def read_facts(raw):
    facts = defaultdict(dict)
    for qid, row in parse(raw, "media"):
        article = row.get("article", "")
        if re.fullmatch(r'https://en\.wikipedia\.org/wiki/[^<>"\\]+', article):
            facts[qid]["wiki"] = article
        image = row.get("image", "")
        if image.startswith("http://commons.wikimedia.org/wiki/Special:FilePath/"):
            # Link to the Commons page so each file's author and license are shown.
            filename = unquote(image.split("Special:FilePath/", 1)[1]).replace(" ", "_")
            if filename.lower().endswith((".jpeg", ".jpg", ".png", ".webp", ".tif", ".tiff")):
                url = "https://commons.wikimedia.org/wiki/File:" + quote(filename, safe="")
                facts[qid].setdefault("commons", url)
    for key, units in (("area", AREA_UNITS), ("elevation", HEIGHT_UNITS)):
        for qid, row in parse(raw, key):
            unit = row["unit"].rsplit("/", 1)[-1]
            if unit not in units:
                continue
            value = float(row[key]) * units[unit]
            if (key == "area" and 0 < value <= 3e6) or (key == "elevation" and 0 <= value <= 5000):
                facts[qid].setdefault(key, set()).add(round(value, 8))
    for qid, row in parse(raw, "pop"):
        year = row["time"][:4]
        n = float(row["pop"])
        if year.isdigit() and 1900 <= int(year) <= date.today().year and n.is_integer() and 0 <= n < 5e8:
            facts[qid].setdefault("pops", set()).add((int(year), int(n)))
    for qid, row in parse(raw, "water"):
        water = row["water"].strip()
        if water:
            facts[qid].setdefault("waters", set()).add(water)
    return facts


def read_points(raw):
    points = {}
    for file in ("names", "local"):
        for qid, row in parse(raw, file):
            pm = re.fullmatch(r"Point\(([-.\d]+) ([-.\d]+)\)", row["place"])
            label = row["name"].strip()
            if not pm or not label or re.fullmatch(r"[Q\d.-]+", label):
                continue
            lon, lat = map(float, pm.groups())
            if not (-90 <= lat <= 90 and -180 <= lon <= 180) or lat == lon == 0:
                continue
            if qid not in points:
                points[qid] = (label, lat, lon, set(), set(), set())
            _, _, _, classes, countries, gids = points[qid]
            classes.add(row["class"].rsplit("/", 1)[-1])
            if row.get("cc"):
                countries.add(row["cc"])
            if row.get("gid", "").isdigit():
                gids.add(int(row["gid"]))
    return points


def transliterate(name):
    folded = unicodedata.normalize("NFKD", name)
    ascii_name = folded.encode("ascii", "ignore").decode().strip()
    return ascii_name if re.search("[a-zA-Z]", ascii_name) else name


def key(name):
    words = re.findall(r"\w+", transliterate(name).casefold())
    generic = {"island", "isla", "isle", "pulau", "insel", "île", "ile", "islet", "ilha", "de"}
    return "".join(word for word in words if word not in generic) or "".join(words)


def km(lat, lon, row):
    delta_lon = (lon - row[3] + 180) % 360 - 180
    return math.hypot(lat - row[2], delta_lon * math.cos(math.radians(lat))) * 111.195


def single(values):
    if values and len(values) == 1:
        return next(iter(values))
    return None


def add_facts(db, raw):
    if not (raw / "wd_names.xml").exists():
        raise FileNotFoundError("Run tools/names_fetch_wikidata.py before building the extended catalog")
    facts = read_facts(raw)
    points = read_points(raw)
    print(f"Wikidata: {len(points):,} candidate features", flush=True)
    db.executescript("""
        ALTER TABLE names ADD COLUMN source TEXT NOT NULL DEFAULT 'GeoNames';
        ALTER TABLE names ADD COLUMN pop_year INTEGER;
        ALTER TABLE names ADD COLUMN commons TEXT;
        ALTER TABLE names ADD COLUMN area_km2 REAL;
        ALTER TABLE names ADD COLUMN feature_name TEXT;
        ALTER TABLE names ADD COLUMN water TEXT;
        ALTER TABLE names ADD COLUMN elevation_source TEXT;
        UPDATE names SET elevation_source='GeoNames' WHERE elevation IS NOT NULL;
    """)
    countries = {r[0] for r in db.execute("SELECT cc FROM territories")}
    geo, wikidata, tokens, locations = {}, {}, defaultdict(list), set()
    for row in db.execute("SELECT id,name,lat,lon,wikidata,aliases,code,cc FROM names"):
        gid, name, lat, lon, q, aliases, code, cc = row
        geo[gid] = row
        if q:
            wikidata[q] = gid
        locations.add((round(lat, 4), round(lon, 4), code in {"ISLS", "ATOL"}))
        for token in {key(n) for n in (name, *aliases.split(",")) if n}:
            tokens[token].append(row)
    seen = set()
    for qid, (label, lat, lon, classes, ccs, gids) in points.items():
        gid = wikidata.get(qid)
        tagged = {g for g in gids if g in geo}
        if not gid and tagged:
            # Do not overwrite another Q-id, even if reverse identifiers disagree.
            gid = single(tagged)
            if not gid or geo[gid][4]:
                continue
        if gid and (gid in seen or km(lat, lon, geo[gid]) > 100):
            continue
        feature = next((FEATURES[q] for q in FEATURES if q in classes), None)
        if not feature:
            continue
        code, feature_name = feature
        if feature_name == "Island":
            feature_name = None
        ccs.intersection_update(countries)
        info = facts.get(qid, {})
        year = population = None
        if info.get("pops"):
            year = max(info["pops"])[0]
            population = single({n for y, n in info["pops"] if y == year})
            if population is None:
                year = None
        elevation = single(info.get("elevation"))
        elevation = round(elevation) if elevation is not None else None
        area = single(info.get("area"))
        water = ", ".join(sorted(info.get("waters", ()))[:4]) or None
        if not gid:
            # Keep separate IDs for archipelagos coincident with individual islands.
            grouped = code in {"ATOL", "ISLS"}
            marker = (round(lat, 4), round(lon, 4), grouped)
            token = key(label)
            if marker in locations or any(
                (r[6] in {"ISLS", "ATOL"}) == grouped and km(lat, lon, r) < 4
                for r in tokens.get(token, ())
            ):
                continue
            locations.add(marker)
            gid = -int(qid[1:])
            cc = single(ccs) or ""
            cc2 = ",".join(sorted(ccs - {cc}))
            tokens[token].append((gid, label, lat, lon, qid, "", code, cc))
            db.execute("""
                INSERT INTO names(id,name,ascii,aliases,lat,lon,code,cc,cc2,source)
                VALUES(?,?,?,'',?,?,?,?,?,'Wikidata')
            """, (gid, label, transliterate(label), lat, lon, code, cc, cc2))
        else:
            row = geo[gid]
            if label != row[1] and label not in row[5].split(",") and "," not in label:
                extra = (row[5] + "," + label).strip(",")
                db.execute("UPDATE names SET aliases=? WHERE id=?", (extra, gid))
            if row[6] in {"ISLX", "ISLS"} and code not in {"ISLS", "ATOL"}:
                # An article may cover more or less land than the mapped entity.
                feature_name = population = year = area = None
        seen.add(gid)
        db.execute("""
            UPDATE names SET wikidata=?,wiki=coalesce(?,wiki),commons=?,area_km2=?,
                feature_name=?,water=?,population=coalesce(?,population),pop_year=?,
                elevation_source=CASE WHEN elevation IS NULL AND ? IS NOT NULL
                    THEN 'Wikidata' ELSE elevation_source END,
                elevation=coalesce(elevation,?) WHERE id=?
        """, (qid, info.get("wiki"), info.get("commons"), area, feature_name, water,
              population, year, elevation, elevation, gid))
    db.execute("CREATE INDEX names_wikidata ON names(wikidata)")
    assert not db.execute("""
        SELECT 1 FROM names WHERE (id<0 AND (source!='Wikidata' OR wikidata IS NULL))
          OR (pop_year IS NOT NULL AND (population IS NULL OR wikidata IS NULL))
          OR (commons IS NOT NULL AND commons NOT LIKE 'https://commons.wikimedia.org/wiki/File:%')
        LIMIT 1
    """).fetchone()
    for row in db.execute("""
        SELECT source,count(*),count(pop_year),count(commons),count(area_km2),
            count(feature_name),count(water) FROM names GROUP BY source
    """):
        print("Source, features, dated populations, photos, areas, types, water", row, flush=True)
