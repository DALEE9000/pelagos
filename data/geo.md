# Global island index

`geo.sqlite` contains the 369,396 source features in all three island classes from the public USGS Global Islands archive. The continental layer is excluded. The map is an inventory for exploration. A satellite survey cannot certify the existence, uniqueness or current extent of every rock, shoal or tidal feature.

| USGS source class | Features |
| --- | ---: |
| Big Islands | 22,471 |
| Small Islands | 269,391 |
| Very Small Islands | 77,534 |

## Provenance and transformations

* [Roger Sayre (2023), Global Islands, USGS](https://doi.org/10.5066/P91ZCSGM), [public-domain catalog entry](https://data.usgs.gov/datacatalog/data/USGS%3A63bdf25dd34e92aad3cda273). This is the USGS, Esri and UNEP-WCMC v3 map package. The feature class names in its geodatabase retain a v2 prefix. The [published method](https://doi.org/10.1080/1755876X.2018.1529714) starts from 30 m Landsat imagery of 2014. [Supplementary outlines](https://data-gis.unep-wcmc.org/portal/home/item.html?id=1786e91b4f9040989d3f62ffaf7e8c4a) include work from UNEP-WCMC and Island Conservation. The survey includes some delta and estuary features and can miss small or recent landforms.
* The `id` field preserves `ALL_Uniq`. Original vertices are transformed from World Mollweide to WGS84, longitude then latitude, and rounded to seven decimal places for storage. Digital precision does not confer survey accuracy. Display pins are points on the polygons. The two sides of Wrangel Island remain parts of the same feature. Source ring winding is retained. Generalized previews are simplified in geographic coordinates.
* Area in km² and coastline length in km use `Area_Geode` and `Coast_Geod`. The source reports zeroes for three slivers along the antimeridian, IDs 83932, 83933 and 84104. They retain projected `IslandArea` and `IslandCoas` estimates. Two of these estimates exceed their assigned size threshold. The database consequently has 77,532 areas below 0.0036 km². Treat these slivers and extremely small features with caution. A coastline's measured length depends on mapping scale.
* 52,188 records have source labels before the separate GeoNames crosswalk. Labels may denote a group, delta or nearby feature. The build prioritizes `Name_USGSO`, then WCMC and local labels. Where a WCMC identifier matches multiple features only the largest receives that extra label. Empty, numeric-only and generic unnamed entries are skipped.
* [Flanders Marine Institute (2024), Union of the ESRI Country shapefile and the Exclusive Economic Zones, version 4](https://doi.org/10.14284/698), [Marine Regions](https://www.marineregions.org/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Geographic labels are derived from polygon intersections. Multiple zones are shown where each occupies more than 1% of the feature or 0.001 square degree. Overlapping claims and joint zones use the source's own classification. A zone offers geographic context only. It cannot establish sovereignty or resolve disputes. Of 382 unmatched features, 379 are south of 60° S and three are in the Danube Delta. See [terms](https://www.marineregions.org/disclaimer.php). This atlas is intended for learning and research. Use official sources for navigation or legal boundaries.
* [Peter Bird (2003), PB2002](https://doi.org/10.1029/2001GC000252), [GIS conversion by Hugo Ahlenius, Nordpil](https://github.com/fraxen/tectonicplates), [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). The label samples the plate model at the map pin. Some islands cross several plates. The point label describes only the sampled location. This step fills 28,740 empty fields and supersedes 4,033 differing source labels.

## Local database

Use `island_meta` for the small attributes and `idx(id,west,east,south,north)` for spatial queries. `idx` is an SQLite R-tree whose coordinates round outward. A viewport crossing 180° needs two longitude ranges. For marker queries, also filter `lon` and `lat` to the visible area. The `islands` view adds the `shapes` table, keyed by the same ID. Both `geometry` and `preview` are gzip-compressed GeoJSON geometry objects. Use `coalesce(preview,geometry)` for quick outlines. The largest full outline exceeds 30 MB even when compressed.

## Rebuild and check

Python 3.12 was used for the build. The shipped database requires no geoprocessing libraries at runtime. From the project root, run the following to rebuild, allowing several GB of temporary workspace under `raw/geo/`. Close the local server before replacing the database.

```powershell
python -m pip install --target raw/geo/lib shapely==2.2.0 pyogrio==0.13.0 py7zr==1.1.5 orjson==3.13.0 numpy==2.5.5 pyproj
python tools/geo_sources.py
python tools/geo_build.py
python tools/geo_verify.py --every
```

The verifier checks database structure, IDs, bounds, counts, source classes and shared-island handling. With `--every` it also decompresses the full archive and every preview, checks JSON and polygon rings, and tests all coordinates against WGS84 limits. It does not validate cartographic accuracy or coastline topology. The USGS archive SHA-256 was `e60201b2ab925118705b9562af4a29a8aab59fc8ffdd03d36b3dbca950361783`. The PB2002 file SHA-256 was `922918f970baf7e645821a4a728b945dbb5eeac1337d71d087fba021bcc79e21`. The Marine Regions WFS publishes a live layer that can change in future builds.
