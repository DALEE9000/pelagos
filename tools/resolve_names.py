"""Reproduce the registry, label and polar review using only frozen local evidence.

Inputs are read-only. Run from the project root with python -B tools/resolve_names.py.
Do not inherit a redirected survey label's prose, pictures or aliases. Where a
second register disagrees on position, the decision applies only to the pin.
"""
import csv
import gzip
import json
import math
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from pathlib import Path

QA = Path("raw/qa")
sys.path[:0] = ["raw/qa/lib", "raw/geo/lib"]
import numpy as np
import shapely as sh

FLAGS = {"Registry redirect", "Retired ID", "Source disagreement", "Feature class",
         "Possible namesake", "Stale pin", "Checked label", "Polar name",
         "Polar setting", "Ice context"}
ADD = "https://data.bas.ac.uk/items/13c4d2f1-8903-4d7f-8977-592121975554/"


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def records(file):
    return json.loads((QA / (file + ".json")).read_bytes())


def db(name):
    con = sqlite3.connect(f"file:data/{name}.sqlite?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    return con


def distance(a, b, c, d):
    a, b, c, d = map(math.radians, map(float, (a, b, c, d)))
    h = math.sin((a - c) / 2)**2 + math.cos(a)*math.cos(c)*math.sin((b - d) / 2)**2
    return 12742*math.asin(min(1, math.sqrt(h)))


def normalized(s):
    folded = unicodedata.normalize("NFKD", (s or "").casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"\W+", "", re.sub(
        r"\b(island|islet|isla|isle|ile|isola|insel|pulau|ostrov|ilha|de|da|do|del|la|des|du|the|l)\b",
        " ", folded))


def source(key):
    if key.startswith("n-"):
        return f"https://www.wikidata.org/wiki/Q{key[2:]}"
    return f"https://www.geonames.org/{key[1:]}/"


def scar(i):
    return f"https://placenames.aq/place-names/{i}"


def result(action, reason, source, **fields):
    return dict(action=action, reason=reason, source=source, **fields)


names, geo = db("names2"), db("geo")
rows = {r["key"]: r for r in read("audit/review.csv") if FLAGS.intersection(r["flags"].split(" | "))}
checked = {r["key"]: r for r in read("audit/checked.csv")}
polar = {r["key"]: r for r in read("audit/antarctica.csv")}
compare = {r["map_key"]: r for r in read("audit/source-comparison.csv")}
redirects = records("redirects")
reclass = records("reclassified")
collisions = records("name_collisions")
water = np.load(QA / "complete.npy", mmap_mode="r")
with gzip.open(QA / "pins.json.gz") as f:
    pins = {p[0]: p for p in json.load(f)}


def entry(k):
    return names.execute("SELECT * FROM names WHERE id=?", (int(k[1:]),)).fetchone()


def shape(sid):
    blob = geo.execute("SELECT geometry FROM shapes WHERE id=?", (int(sid),)).fetchone()[0]
    return sh.from_geojson(gzip.decompress(blob))


def inside(r):
    return ((r["outside_usgs_km"] and float(r["outside_usgs_km"]) == 0) or
            (r["outside_provisional_km"] and float(r["outside_provisional_km"]) == 0))


def outline(r):
    return (f"survey outline {r['survey_id']}" if r["outside_usgs_km"] else "provisional outline")


def windows(r):
    i = int(r["map_serial"]) - 1
    assert pins[r["key"]][7] == i+1
    return water[i, 2:4]


def resolve_checked(k):
    c = checked[k]
    url = c["source_for_reference_feature"]
    if k == "n-21884709":
        assert redirects[k[1:]][2] == 2206189
        return result("redirect", "GeoNames redirects the retired inland pin to Quoin Island in Queensland, more than 2,000 km east.", url, target="n2206189", name="Quoin Island", lat=float(c["reference_lat"]), lon=float(c["reference_lon"]))
    g = shape(k[1:])
    ref = c["reference_feature"]
    assert sh.covers(g, sh.Point(float(c["reference_lon"]), float(c["reference_lat"]))), k
    if k == "g340823":
        return result("correct", "The SCAR position for Korff Ice Rise falls within this outline. Pourquoi Pas Island is over 1,200 km away.", url, name="Korff Ice Rise", category="ice", lat=-79., lon=-69.5)
    t = {"g340754":"n6620703", "g345741":"n6620714", "g340715":"n6628288",
         "g340948":"n6620731", "g340949":"n6624241", "g340912":"n6626286",
         "g340924":"n6623259", "g340965":"n6635461"}[k]
    if k != "g340924":
        assert sh.covers(g, sh.Point(pins[t][3], pins[t][2])), k
    why = (f"The SCAR position for {ref} lies within this outline. "
           f"The register places {c['label']} about {float(c['distance_from_pin_to_original_name_in_registry_km']):,.0f} km from its pin.")
    return result("redirect", why, url, target=t, name=ref, lat=float(c["reference_lat"]), lon=float(c["reference_lon"]))


def antarctic(r):
    k = r["key"]
    p = polar[k]
    region = p["ADD_surface"].lower()
    url = p["SCAR_link"] or ADD
    if k == "g340380":
        assert "Saddle Island" in entry("n6624604")["aliases"]
        return result("redirect", "SCAR and the GeoNames alias both identify Saddle Island at the eastern end of this outline. South Orkney refers to the wider group.", scar(111005), target="n6624604", name="Saddle Island", lat=float(r["latitude"]), lon=float(r["longitude"]))
    if k == "n6620720":
        return result("redirect", "The GeoNames point lies on the mainland. The SCAR position for Sherman Island is much closer to the surveyed Sherman Island outline.", scar(131523), target="g340736")
    if k == "n6625672":
        return result("retain", "The Argentine Biscoe archipelago entry uses these coordinates for the whole island chain. They do not identify an individual island.", scar(100285), category="ice")
    if k == "n6623286":
        return result("retain", "The Chilean register describes a group including Elephant and Clarence islands. This point represents the group near Elephant Island.", scar(106095), category="ice")
    if k == "n6620727":
        return result("correct", "SCAR and Wikidata both place Renaud Island near 65.67° S, about 56 km north of the former pin.", scar(130680), lat=-65.6667, lon=-66., category="ice")
    reliable = {
        "n6620703": "Both the SCAR location and the pin fall inside the surveyed Alexander Island outline.",
        "n6620704": "SCAR describes Berkner as an extensive ice-covered feature. The reported positions are consistent with its scale.",
        "n6620710": "The pin falls inside survey outline 340743. SCAR describes Spaatz as a large ice-covered island.",
        "g340736": "The survey and SCAR both identify Sherman Island here. Ice cover makes the exposed coastline uncertain.",
    }
    if k in reliable:
        return result("retain", reliable[k], url, category="ice")
    conflicts = {
        "g345261": ("SCAR places Drygalski Island at 92.5° E, over 1,300 km west of this polygon.", 124540),
        "g344818": ("The pin falls on an ice shelf. SCAR places Fold Island about 596 km away.", 125241),
        "g376814": ("Grey Island has a separate entry 2.7 km away. The spelling alone cannot identify this small polygon.", 125946),
        "g345730": ("The similarly named Green Rocks lie over 1,100 km away. No local SCAR island match confirms this label.", 125918),
        "n6632302": ("The SCAR entry for Doubtful Island describes a fictional feature at another location.", 113180),
        "n6634903": ("The potential match is High Rock, a nunatak in a different part of Antarctica. It cannot confirm this island.", 2404),
        "n-7195844": ("SCAR identifies Pingvin Rocks in the South Shetlands, thousands of kilometres from this unverified point.", 139096),
    }
    if k in conflicts:
        why, sid = conflicts[k]
        return result("quarantine", why, scar(sid))
    if not p["SCAR_link"]:
        if k.startswith("g") and r["name"].startswith("Survey island"):
            return result("correct", f"The Antarctic Digital Database maps this survey point as {region}. Its outline alone cannot establish a detached island.", ADD, category="ice", name=f"Polar survey {k[1:]}")
        return result("quarantine", f"The Antarctic Digital Database classifies the point as {region}. No local SCAR name match confirms the island.", ADD)
    terms = p["SCAR_types"].lower()
    if terms and not any(s in terms for s in ("island", "islet", "archipelago", "rock", "ice rise")):
        return result("quarantine", f"The nearby SCAR name is classified as {terms}. It does not confirm an island at this pin.", url)
    if "rock" in terms:
        return result("correct", "SCAR identifies a rock in a polar setting. The register does not establish an exposed island shoreline.", url, category="ice")
    if "Ice context" in r["flags"]:
        return result("retain", "Nearby Antarctic gazetteer records describe ice. The named location is retained without assuming a rock coastline.", url, category="ice")
    return result("retain", f"SCAR records the name in this area. The Antarctic Digital Database maps the pin as {region}, so a detached shoreline is uncertain.", url, category="ice")


def registry(r):
    k = r["key"]
    old, status, new, url = redirects[k[1:]]
    if status == "404":
        if inside(r):
            return result("retain", f"The old GeoNames ID {old} is unavailable, but the Wikidata point falls within the {outline(r)}.", source(k))
        if k == "n-4579867":
            return result("quarantine", "The retired record and the linked article use different names. The pin lacks a confirming outline.", source(k))
        return result("quarantine", f"GeoNames ID {old} no longer resolves. No containing outline independently confirms this Wikidata location.", source(k))
    assert status == "200"
    t = "n" + str(new)
    if t not in pins:
        if inside(r):
            return result("retain", f"The Wikidata point lies inside the {outline(r)}. The new GeoNames entry has no separate island pin here.", source(k))
        return result("quarantine", f"GeoNames redirects ID {old} to {new}. No matching island entry or containing outline confirms a replacement.", url)
    a, b = pins[k], pins[t]
    km = distance(*a[2:4], *b[2:4])
    if k == "n-15696502":
        return result("retain", "The Wikidata pin falls inside survey outline 195496. The GeoNames redirect leads to another Île Vierge over 110 km away.", source(k))
    if k == "n-23005964":
        return result("retain", "This record represents the atoll. The GeoNames destination has a separate outline for the principal island.", source(k))
    if k in {"n-5015279", "n-21683460", "n-24323533", "n-21892538", "n-4582241"}:
        return result("quarantine", f"The GeoNames redirect points to {b[1]}, {km:.1f} km away. The similar names alone cannot rule out distinct islands.", url)
    evidence = {
        "n-114571":"The two Ward Island positions agree within 20 m. GeoNames lists Mākaro as an alias.",
        "n-610364":"Both names refer to the Hen and Chickens group. The new GeoNames entry also represents a group.",
        "n-31932299":"Both labels identify the Tuamotu archipelago. The replacement GeoNames entry is a group record.",
        "n-21930108":"GeoNames explicitly lists Observation Cay as a variant of Observatory Cay.",
        "n-49640075":"The points are less than 200 m apart and Göcek Adası is a GeoNames alias.",
        "n-26792246":"The GeoNames destination for this old ID lists Kankramari Char as an alias.",
        "n-23971848":"The new Ashrafi group pin lies within the same outline as the old one.",
        "n-27764610":"The new Hoarafushi pin falls inside the same surveyed outline. GeoNames also records the Horafusi spelling.",
        "n-46489":"Both entries name the Bishop and Clerk Islets as a group. The register links the two identifiers.",
    }
    why = evidence.get(k, f"GeoNames redirects ID {old} to {b[1]}, {km:.1f} km from the retired position.")
    extra = {"name":"Mākaro / Ward Island"} if k == "n-114571" else {}
    if a[6]:
        assert sh.contains_xy(shape(a[6]), b[3], b[2])
    return result("redirect", why, url, target=t, **extra)


MARINE = dict(RK="rock", RKS="rocks", RF="reef", RFC="coral reef", RFU="undersea reef",
              BAR="bar", SHOL="shoal", SHSU="undersea shoals", BNKU="undersea bank",
              SHLU="undersea shoal", BNK="bank", FLTT="tidal flat")
CLASSES = dict(PEN="peninsula", CAPE="cape", PT="point", HLL="hill", MT="mountain",
               SPIT="spit", HDLD="headland", AREA="area", FRST="forest", LK="lake",
               PPL="populated place", BAY="bay", LCTY="locality", RGN="region", BCH="beach")


def classification(r):
    k = r["key"]
    gid, label, lat, lon, code, cc = reclass[k[1:]]
    url = f"https://www.geonames.org/{gid}/"
    # Administrative or settlement cross-links attached to duplicated island
    # records. Both the source island pin and canonical pin lie in one survey.
    duplicates = {"n-5117990":"n1808432","n-13778":"n1717951","n-219737":"n1690650"}
    if k in duplicates:
        t = duplicates[k]
        g = shape(pins[t][6])
        assert all(sh.contains_xy(g,pins[q][3],pins[q][2]) for q in (k,t))
        return result("redirect", f"Both pins lie within the surveyed outline of {pins[t][1]}. The old GeoNames link identifies a different feature class ({code}).", source(t), target=t)
    if k == "n-309172":
        return result("redirect", "The old link names an administrative division. The corresponding GeoNames atoll entry identifies Kwajalein Atoll separately from Kwajalein Island.", source("n2080283"), target="n2080283")
    km = distance(r["latitude"], r["longitude"], lat, lon)
    e = entry(k)
    kind = e["feature_name"] or ""
    cls = MARINE.get(code, CLASSES.get(code, code))
    if code.startswith("ADM"):
        cls = "administrative division"
    if not code:
        return result("quarantine", f"GeoNames ID {gid} has no confirmed feature class in the comparison data.", url)
    if km > 5 or "Dry mainland" in r["flags"]:
        if inside(r) and kind:
            return result("retain", f"The Wikidata {kind.lower()} pin is inside the {outline(r)}. The GeoNames {code} point is {km:.1f} km away.", source(k))
        return result("quarantine", f"The GeoNames {code} point is {km:.1f} km from the pin. The evidence does not confirm a separate island.", url)
    if inside(r) and kind and code not in {"SHSU","SHLU","RFU","BNKU"}:
        return result("retain", f"Wikidata identifies a {kind.lower()} inside the {outline(r)}. The nearby GeoNames entry uses the {code} class.", source(k))
    if code in MARINE:
        if "Outside outline" in r["flags"] and km > 1:
            return result("quarantine", f"The pin lies outside its linked outline and GeoNames records {cls} {km:.1f} km away.", url)
        if inside(r) and code in {"RK","RKS","BAR","RFC","RF"}:
            return result("retain", f"The point lies within the {outline(r)}. GeoNames describes the feature as {cls}, so exposure may vary.", url)
        return result("correct", f"GeoNames classifies this feature as {cls} ({code}). The available outline evidence does not confirm a separate island.", url, category="other")
    if inside(r):
        m = geo.execute("SELECT name,alias FROM island_meta WHERE id=?", (r["survey_id"],)).fetchone()
        if m and normalized(r["name"]) and normalized(r["name"]) in map(normalized,m):
            return result("retain", f"The Wikidata pin and survey label agree within outline {r['survey_id']}. GeoNames uses {code} for the linked feature.", source(k))
    return result("quarantine", f"GeoNames records the linked feature as {cls}. The evidence does not independently establish an island under this name.", url)


def disagreement(r):
    k = r["key"]
    c = compare[k]
    km = float(c["source_delta_km"])
    url = c["geonames"]
    if k == "n2125177":
        g = shape(273855)
        assert all(sh.contains_xy(g, float(c[p+"_lon"]),float(c[p+"_lat"])) for p in ("gazetteer","wikidata"))
        return result("redirect", "The GeoNames and Wikidata positions both fall on the same large Kuril island. The outline carries a misspelling of Iturup.", url, target="g273855", name="Iturup Island")
    # Reviewed translated names and changes of word order in the two
    # registers. Use the group point only, never as an island-specific fix.
    groups = {
        "n148397","n5981953","n3881052","n3873529","n3867899","n3888184","n3894869",
        "n3888572","n3888099","n1815562","n921930","n3563754","n3427040","n4036133",
        "n1651607","n1643839","n1641099","n1629653","n1623119","n1651441","n1716393",
        "n2012921","n2129235","n509709","n935495","n241289","n1836760","n1670653",
    }
    if k in groups:
        return result("retain", f"The two labels refer to the island group. Their representative points differ by {km:.1f} km and do not identify a specific member.", url)
    if inside(r):
        return result("retain", f"The GeoNames point falls within the {outline(r)}. The linked Wikidata position is {km:,.1f} km away.", url)
    e = entry(k)
    near_water, near_land = windows(r)
    same = normalized(r["name"]) and normalized(r["name"]) == normalized(c["other_label"])
    if e["code"] == "ISLX":
        return result("correct", "GeoNames lists this as a former island. Its point represents the historical feature.", url, category="historical")
    if e["code"] in {"ISLS", "ATOL"} and (same or k == "n4033263") and km < 150 and "Dry" not in r["flags"]:
        return result("retain", f"Both registers identify the same named group or atoll. The GeoNames position is representative and differs by {km:,.1f} km.", url)
    if "Outside outline" in r["flags"] or "Dry" in r["flags"] or "Open water" in r["flags"]:
        return result("quarantine", f"GeoNames and Wikidata differ by {km:,.1f} km. Local shoreline checks also flag the GeoNames point.", url)
    if same and 0 <= near_land <= 0.1 and 0 <= near_water <= 0.1 and km <= 50:
        return result("retain", f"Both registers use the same name. The GeoNames point has land and water within the 100 m map sample, though the other position differs by {km:.1f} km.", url)
    return result("quarantine", f"The two registers place the feature {km:,.1f} km apart. No containing outline confirms which location belongs to this name.", url)


def namesake(r, decisions):
    k = r["key"]
    label, km, distant, candidates = collisions[str(int(r["map_serial"]) - 1)]
    sid = int(r["survey_id"])
    m = geo.execute("SELECT name,alias,area FROM island_meta WHERE id=?", (sid,)).fetchone()
    g = shape(sid)
    found = []
    for p in candidates:
        t = p[3]
        b = pins[t]
        if b[6] or b[5] or not sh.contains_xy(g, b[3], b[2]):
            continue
        if decisions.get(t, {}).get("action") in {"redirect", "quarantine"}:
            continue
        n = entry(t)
        if n["code"] in {"ISLS","ISLX","ATOL"}:
            continue
        aliases = {normalized(s) for s in [n["name"],n["ascii"],*(n["aliases"] or "").split(",")]} - {""}
        agrees = (normalized(label) in aliases or normalized(m["alias"]) in aliases)
        found.append((t, agrees))
    agreement = [t for t, ok in found if ok]
    single = len(candidates) == len(found) == 1
    # A point within a broad polygon can represent an offshore feature or a nested islet.
    # Without a matching alias, require a small, unambiguous, single-island footprint.
    # Require the sole island point to be near the survey's interior pin
    # relative to the footprint, and the rival name clearly farther away.
    near_center = False
    if single:
        b = pins[found[0][0]]
        extent = math.sqrt(m["area"] / math.pi)
        offset = distance(*pins[k][2:4], *b[2:4])
        near_center = (offset <= max(0.05, extent) and km > max(4 * extent, 5 * offset))
    if len(agreement) == 1 or (near_center and m["area"] <= 25 and entry(found[0][0])["code"] == "ISL"):
        t = agreement[0] if agreement else found[0][0]
        why = (f"The pin for {pins[t][1]} lies inside survey outline {sid} and agrees with a recorded name variant."
               if agreement else f"Only {pins[t][1]} is recorded inside this small survey outline. The competing label has a match {km:,.1f} km away.")
        return result("redirect", why, source(t), target=t)
    if len(candidates) > 1:
        why = f"Survey outline {sid} contains {len(candidates)} candidate names. A similar name {km:,.1f} km away cannot identify it reliably."
    else:
        why = f"Survey outline {sid} contains a point labelled {candidates[0][0]}. The competing label occurs {km:,.1f} km away and the association is uncertain."
    return result("quarantine", why, source(candidates[0][3]))


def resolve():
    decisions = {}
    for k, r in rows.items():
        f = r["flags"]
        if k in checked:
            decisions[k] = resolve_checked(k)
        elif "Polar" in f or "Ice context" in f:
            decisions[k] = antarctic(r)
        elif "Registry redirect" in f or "Retired ID" in f:
            decisions[k] = registry(r)
        elif "Feature class" in f:
            decisions[k] = classification(r)
        elif "Source disagreement" in f:
            decisions[k] = disagreement(r)
    for k, r in rows.items():
        if "Possible namesake" in r["flags"]:
            decisions[k] = namesake(r, decisions)
    assert set(decisions) == set(rows)
    targets = set()
    for k, d in decisions.items():
        if d["action"] == "redirect":
            t = d["target"]
            assert t != k and t in pins, (k,t)
            assert decisions.get(t, {}).get("action") not in {"redirect","quarantine"}, (k,t)
            if k.startswith("g"):
                assert t not in targets, (k,t)
                targets.add(t)
            d.setdefault("lat",pins[t][2])
            d.setdefault("lon",pins[t][3])
        elif d["action"] == "correct":
            d.setdefault("lat",pins[k][2])
            d.setdefault("lon",pins[k][3])
        assert d["source"].startswith("https://"), k
    print("Decisions",len(decisions),Counter(d["action"] for d in decisions.values()))
    for flag in sorted(FLAGS):
        print(flag, Counter(decisions[k]["action"] for k,r in rows.items() if flag in r["flags"]))
    (QA / "name_decisions.json").write_text(json.dumps(decisions, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    resolve()
