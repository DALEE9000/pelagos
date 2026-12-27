"""Sample Marine Regions IHO sea labels at atlas pins and near shorelines."""
from collections import Counter
import gzip
from pathlib import Path
import shutil
import sqlite3
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = ROOT / "raw" / "names"
sys.path.insert(0, str(ROOT / "raw" / "geo" / "lib"))
import numpy as np
import pyogrio
import shapely as sh

URL = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
       "&request=GetFeature&typeName=MarineRegions:iho&outputFormat=SHAPE-ZIP")


class Seas:
    def __init__(self):
        path = RAW / "iho.zip"
        if not path.exists() or not zipfile.is_zipfile(path):
            RAW.mkdir(exist_ok=True, parents=True)
            with urllib.request.urlopen(URL, timeout=180) as src, path.open("wb") as dst:
                shutil.copyfileobj(src, dst, 1024 ** 2)
        meta, _, wkb, values = pyogrio.raw.read(path)
        assert meta["crs"] == "EPSG:4326"
        self.labels = [str(v) for v in values[list(meta["fields"]).index("name")]]
        self.seas = sh.from_wkb(wkb)
        self.bounds = sh.bounds(self.seas)
        sh.prepare(self.seas)

    def lookup(self, x, y):
        result = np.full(len(x), -1, dtype=np.int16)
        for i, (sea, (w, s, e, n)) in enumerate(zip(self.seas, self.bounds)):
            ids = np.nonzero((x >= w) & (x <= e) & (y >= s) & (y <= n) & (result < 0))[0]
            hits = sh.contains_xy(sea, x[ids], y[ids])
            result[ids[hits]] = i
        return result

    def sample(self, x, y, radii):
        # The map treats even small islands as holes in the water polygons.
        # Try a short ring around each missing pin, stopping at the first hit.
        choices = self.lookup(x, y)
        for radius in radii:
            ids = np.flatnonzero(choices < 0)
            if not ids.size:
                break
            px, py = x[ids], y[ids]
            height = radius / 111.195
            width = height / np.maximum(0.01, np.cos(np.radians(py)))
            xq = np.concatenate((px + width, px - width, px, px))
            yq = np.concatenate((py, py, py + height, py - height))
            results = self.lookup((xq + 180) % 360 - 180, yq).reshape(4, -1)
            # Where different seas share a boundary, prefer the majority.
            scores = (results[:, None, :] == results[None, :, :]).sum(axis=1)
            scores[results < 0] = 0
            choices[ids] = results[scores.argmax(axis=0), np.arange(len(ids))]
        return choices

    def classify(self, db):
        shapes = db.execute("SELECT id,lon,lat,area FROM geo.island_meta").fetchall()
        x, y = np.asarray([r[1:3] for r in shapes], dtype=float).T
        indices = self.sample(x, y, (.3, 1, 2))
        shape_seas = {r[0]: self.labels[i] for r, i in zip(shapes, indices) if i >= 0}
        print("Shape pin matches", len(shape_seas), flush=True)
        # A large island can face several seas. Use shoreline samples to capture
        # these and to resolve locations deep inside the IHO land mask.
        owners, samples = [], []
        for (shape, _, _, area), i in zip(shapes, indices):
            if i >= 0 and area < 100:
                continue
            blob = db.execute("SELECT coalesce(preview,geometry) FROM geo.shapes WHERE id=?", (shape,)).fetchone()[0]
            outline = sh.from_geojson(gzip.decompress(blob))
            coords = sh.get_coordinates(outline)
            sample = coords[np.linspace(0, len(coords)-1, min(len(coords), 32), dtype=int)]
            owners.extend([shape] * len(sample))
            samples.extend(sample)
        shore = {}
        if samples:
            x, y = np.asarray(samples).T
            for shape, i in zip(owners, self.sample(x, y, (.4, 2))):
                if i >= 0:
                    shore.setdefault(shape, Counter())[self.labels[i]] += 1
        for shape, counter in shore.items():
            # Skip isolated secondary hits on other waters.
            labels = [name for name, n in counter.most_common(4) if n >= 2]
            if labels:
                shape_seas[shape] = " / ".join(labels)
        print("Shape matches including shores", len(shape_seas), flush=True)
        named_seas = {gid: shape_seas[shape] for shape, gid in db.execute(
            "SELECT shape,gid FROM xref.links") if shape in shape_seas}
        others = db.execute("""
            SELECT n.id, n.lon, n.lat FROM gaz.names n LEFT JOIN xref.links l ON n.id=l.gid
            WHERE l.gid IS NULL
            AND coalesce(n.feature_name,'') NOT IN ('River island','Lake island','Inland island')
        """).fetchall()
        x, y = np.asarray([r[1:] for r in others], dtype=float).T
        for row, i in zip(others, self.sample(x, y, (.25,))):
            if i >= 0:
                named_seas[row[0]] = self.labels[i]
        print("Gazetteer matches", len(named_seas), flush=True)
        return named_seas, shape_seas


def build():
    tmp = DATA / "seas.building"
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp, uri=True)
    version = "2" if all((DATA / (name + "2.sqlite")).exists() for name in ("links","names")) else ""
    for schema, stem in (("geo", "geo"), ("gaz", "names"+version), ("xref", "links"+version)):
        uri = (DATA / f"{stem}.sqlite").as_uri() + "?mode=ro&immutable=1"
        db.execute(f"ATTACH DATABASE ? AS {schema}", (uri,))
    named, shapes = Seas().classify(db)
    db.executescript("""
        CREATE TABLE seas(gid INTEGER PRIMARY KEY, water TEXT NOT NULL);
        CREATE TABLE shape_seas(shape INTEGER PRIMARY KEY, water TEXT NOT NULL);
        CREATE TABLE attribution(source TEXT, url TEXT, license TEXT, note TEXT);
        INSERT INTO attribution VALUES(
            'Flanders Marine Institute (2018), IHO Sea Areas v3',
            'https://doi.org/10.14284/323','https://creativecommons.org/licenses/by/4.0/',
            'Nearby waters estimated by sampling atlas pins and coastlines.'
        );
    """)
    db.executemany("INSERT INTO seas VALUES(?,?)", named.items())
    db.executemany("INSERT INTO shape_seas VALUES(?,?)", shapes.items())
    db.commit()
    assert db.execute("PRAGMA main.quick_check").fetchone()[0] == "ok"
    assert named and shapes
    db.close()
    tmp.replace(DATA / "seas.sqlite")


if __name__ == "__main__":
    build()
