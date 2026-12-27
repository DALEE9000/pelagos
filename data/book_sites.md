# Site evidence and territory context

## What the records mean

The atlas separates three geographic scales. The first is a point recorded inside an island outline. The second is a nearby point that can lie on another island, across a border or offshore. The third is information about an entire country or territory. None of these alone establishes current habitation, ownership, operating status or the importance of a particular industry to an island.

### Site records

[GeoNames](https://www.geonames.org/export/) and its [contributors](https://www.geonames.org/datasources/) publish the worldwide gazetteer under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [source fields](https://download.geonames.org/export/dump/readme.txt) and [feature codes](https://www.geonames.org/export/codes.html). This build selected 8,537,120 named points from 13,485,778 records using 224 feature codes. The database retains points needed for interior and nearby results. The selected codes, short English labels and editorial categories are in [book_sites.py](../tools/book_sites.py). For each original record append its numeric `gid` to [GeoNames](https://www.geonames.org/).

We checked point coordinates against the full [island outlines](geo.md) in WGS84. Bounding boxes eliminate distant candidates. A strict interior test then excludes holes, shoreline boundaries and nearby water. We omitted 13 points that fell inside multiple polygons. The resulting 900,390 point records are inside 11,043 island shapes. The counts refer to records. Several names can describe one feature, and rounded coordinates can fall on the wrong side of a shoreline. A missing entry says nothing about whether people live there.

| Category | Interior records | Island shapes with a record |
| --- | ---: | ---: |
| Settlement | 591,319 | 6,231 |
| Nature | 158,341 | 4,604 |
| Farming | 39,845 | 1,155 |
| Water | 29,015 | 2,796 |
| Transport | 27,395 | 1,502 |
| Faith | 15,139 | 897 |
| Heritage | 13,652 | 1,153 |
| Learning | 13,017 | 666 |
| Maritime | 5,971 | 2,227 |
| Industry | 3,500 | 322 |
| Health | 2,472 | 256 |
| Science | 724 | 272 |

In `book_sites.sqlite`, `sites.shape` identifies the interior match. The 29,210 positive population values attached to interior settlements are undated. Settlements can overlap or refer to a wider urban area. Summing them would be misleading. `site_counts` reports raw interior counts. `site_top` selects up to four distinct names per category, preferring reported populations for settlements and a range of feature types elsewhere. Join to `sites` by `gid`, and `site_types` by `code`.

`near_sites` contains 1,707,418 separate links for 508,552 reference points, including 353,831 shapes and 154,721 unlinked gazetteer points. The key is the shape ID, or 1,000,000,000 plus the gazetteer ID for an unlinked point. Distances start at the shape’s internal reference coordinate or the unlinked gazetteer coordinate, which can differ from a featured marker. A spherical nearest-neighbor query tests up to three candidates per category within 25 km, omits records matched to the same shape, and retains up to four nearby examples from different categories. Distances are great-circle estimates using a mean Earth radius of 6,371.0088 km. They do not measure distance from a beach or along a route.

### Country and territory context

`book_territory.sqlite` stores selected fields from the CIA’s public-domain *World Factbook*, preserved in the [22 January 2026 archive](https://github.com/factbook/factbook.json/commit/783ed27f7a1116663c10e7b39d162d0c4500505d) by [factbook/factbook.json](https://github.com/factbook/factbook.json), [CC0](https://github.com/factbook/factbook.json/blob/783ed27f7a1116663c10e7b39d162d0c4500505d/LICENSE.md). The date is the archive date. Statistical observations can be much older. Language shares sometimes reflect multiple responses, language spoken at home or another census definition. Consult each profile’s notes before comparing shares.

The [importer](../tools/book_territory.py) cross-checks the GEC filename against the GeoNames FIPS code and the archived short or long name. A small explicit alias list handles spelling differences. Territorial mismatches, including West Bank versus the combined Palestinian Territory and Svalbard versus Svalbard and Jan Mayen, are omitted. The table `factbook` maps to `territories.cc` and contains 234 profiles with languages, 232 with industries and 227 with agricultural products. It retains field notes and per-profile URLs. The importer removes formatting, language sample text and empty fields.

### Reproduction

After building the [gazetteer](names.md), [geography](geo.md) and name crosswalk, use Python 3.12 with NumPy, Shapely, orjson and SciPy. The importer reads the downloaded GeoNames files in `raw/names`. The territory command downloads the pinned archive. Omit `--fetch` to reuse a local copy.

```powershell
python tools/book_sites.py
python tools/book_sites_verify.py --all-shapes
python tools/book_territory.py --fetch
```

The verifier checks SQLite integrity and category samples, independently recomputes every stored distance with the haversine formula, and optionally retests every interior record against the source polygons. The largest distance discrepancy in this build was 0.5 m, consistent with rounding to the nearest metre.
