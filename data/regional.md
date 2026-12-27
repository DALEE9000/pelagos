# Regional research and coverage

The previous edition listed 234,497 named entries, of which 13,119 had a written profile. Its other nine stories concern ocean sights. This pass examined the remaining 221,378 named records. Names can refer to groups, inland islands and sections, and several names can describe the same land.

## What changed

The rows below are exclusive. Each marker appears once, assigned to the first applicable row.

| Best addition to the previous gap | Entries |
| --- | ---: |
| A written island profile, heritage account, census account or historical name note | 13,154 |
| A photo, detailed geographic note, register record, mapped feature or provisional outline | 98,788 |
| Only an administrative placement in an additional source | 67,901 |
| Only regional context, with no island-specific addition in these collections | 41,535 |
| Total | 221,378 |

The first three rows give [179,843 records with new coverage](http://127.0.0.1:8770/#factbook/fresh). The final row is the [open research list](http://127.0.0.1:8770/#factbook/gaps). Extra article links, satellite availability and distances to ports do not count as island-specific results.

[coverage.csv](coverage.csv) gives names, coordinates, source types, topic flags and local reading links for all 221,378. The flags mark the presence of records. In particular, a 1 in habitation_status means a classification exists. It does not mean the island is inhabited. Census and archive flags describe this supplement. A zero in a source column means no such addition was matched. Topic flags describe accounts, not counts of people or proof that an activity continues today.

## Follow a source

- The [language notes](local_text.md) document the 9,039 longer accounts and 150,258 short geographic records drawn from 18 Wikipedia editions. Of those short records, 96,997 are administrative placements, many from automated Cebuano or Swedish pages. Geographic notes often repeat gazetteer data. The reader credits each contributor history and marks adaptations. Use **New sources** for individual languages, for example [Indonesian](http://127.0.0.1:8770/#factbook/languages/id). Selected facts are translated into English by rules. The external translation link opens a translation service with the original article URL. No text is sent automatically.
- [Local life](local_life.md) covers 3,009 heritage, archaeology and census records in Ireland, the Maldives, Finland, Norway and Sweden. Of these, 433 refer to unnamed mapped polygons accessible on the globe. The 236 newly integrated 2022 census counts include 11 explicit zeros. When present these figures take priority over less specific population data on the card.
- [Photography](local_media.md) describes 2,845 new images, including 100 local copies. The captions distinguish a geotag for the subject from a geotag for the photographer. A camera on an island can point back out to sea. Images are matched automatically and remain subject to their individual licenses. The satellite control requests Esri World Imagery tiles only when selected in the reader. It is available within 85 degrees of the equator. Resolution varies, and a pin can be displaced.
- The [World Port Index](https://msi.nga.mil/Publications/WPI) from NGA provides regional context, using [the 28 October 2026 snapshot preserved by Spatial Workflow](https://www.spatialworkflow.io/world-port-index-yes-no-unknown/). We used the 3,807 positions and affirmative services recorded in UpdatedPub150.csv. A spherical nearest-neighbor lookup gives great-circle distance to the nearest listed port, even across land. This measure describes neither a route nor which port residents use. Smaller local harbors may be absent. The port records are excluded from the island livelihood and population filters.
- Other language links use the [Wikidata sitelinks export](https://dumps.wikimedia.org/wikidatawiki/latest/) under CC0. Links are keyed by the gazetteer’s matched item and can include newer or differently scoped articles. None count as a new story on the strength of a link alone.

## Official names and habitation

Matches require an island name or alias after case, diacritic and common geographic prefix normalization, plus coordinates no more than 1.1 km apart. When a second candidate is within twice the best distance or within 45 m, the ambiguous match is skipped. Distances are approximate. Records from several jurisdictions can describe the same island.

- [Natural Resources Canada](https://open.canada.ca/data/dataset/e27c6eba-3c5d-4051-9db2-082dc6411c2c) supplies 21,380 records, with 1,715 matches in the [Indigenous names collection](https://open.canada.ca/data/dataset/f426088b-dde4-4502-9600-6bfa37556f8e). The register identifies a name's recorded language, variant script or decision date where available. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
- The [Commission de toponymie du Québec](https://www.donneesquebec.ca/recherche/fr/dataset/toponymes-officiels) supplies 3,483 matches. Municipalities, dates and language labels are adapted from French under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). A naming decision does not date the first use of a name.
- The [USGS Geographic Names Information System](https://www.usgs.gov/us-board-on-geographic-names/download-gnis-data) supplies 4,306 public-domain records. Of these, 2,793 contain a historical note. Original historic language and spellings can be dated or offensive. Descriptions, board dates and map sheets alone do not qualify as written history. The Canadian, Québec and US sources together cover 25,690 distinct entries.
- [Indonesia’s Ministry of Home Affairs decree 300.2.2-2430 of 2025](https://peraturan.bpk.go.id/Download/384720/Kepmendagri%20Nomor%20300.2.2-2430%20Tahun%202025.pdf) uses BP for berpenduduk and TBP for tidak berpenduduk. The [Cahya DSN transcription](https://github.com/cahyadsn/wilayah/tree/master/db) and region names were joined to 16,441 entries. Of these, 1,323 were listed as inhabited and 12,420 as uninhabited. Another 2,698 lack a status. These categories do not supply census totals, distinguish seasonal use or establish current occupation. Copyright © 2017–2026 Cahya DSN, [MIT license](local_indonesia.LICENSE).

## Community mapping

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The independent derivative database [local_osm.sqlite](local_osm.sqlite) is provided under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/), along with its transformation code. The reader and search index incorporate this material alongside other separately licensed sources. The [Geofabrik downloads](https://download.geofabrik.de/) cover Finland, Norway and Indonesia.

We tested island markers against valid polygons, including islands inside lake boundaries. The 28,083 Finnish provisional outlines link the smallest enclosing candidate with a single eligible unmatched point. The OSM object can be the surrounding lake. These features remain outside the original USGS survey and area percentiles. The outlines table stores gzip-compressed GeoJSON.

The usage table reports counts by category within survey or provisional boundaries, with an example public landmark where available. Only points and wholly enclosed closed ways passing the tag filters are counted. We skip ambiguous overlaps and do not publish individual housing names or links. The Indonesian pass excludes generic untyped buildings. Across 16,361 entries we matched 702,244 features. Separate points and buildings may describe the same establishment. Counts measure mapped features, not households, jobs or residents.

## Rebuilding the supplement

The shipped runtime reads the consolidated factbook.sqlite. Source tables remain in data for inspection. The archive excludes download caches. Building the regional layers requires a copy of the earlier index or an index with the same keys in raw/local/original.sqlite. Use Python 3.12 with NumPy, SciPy, Shapely and osmium. The three linked guides above describe additional dependencies and downloads.

1. Save the federal [Canada names](https://ftp.maps.canada.ca/pub/nrcan_rncan/vector/geobase_cgn_toponyme/prov_csv_eng/cgn_canada_csv_eng.zip) and [Indigenous names](https://ftp.maps.canada.ca/pub/nrcan_rncan/vector/geobase_cgn_toponyme/prov_csv_eng/cgn_indg_csv_eng.zip) as ca.zip and ca_ind.zip under raw/local. Save the Québec CSV as qc.csv and the USGS DomesticNames_National_Text and FeatureDescriptionHistory_National_Text ZIPs as usdom.zip and usdes.zip. Run `python tools/local_registers.py`.
2. Save wilayah_pulau.sql and wilayah.sql from the linked Indonesian repository as pulau.sql and wilayah.sql. Run `python tools/local_indonesia.py`. Save [the port archive](https://data.spatialworkflow.io/nga-world-port-index-2026-10-28.zip) as ports.zip and run `python tools/local_ports.py`. Save the Wikidata wb_items_per_site SQL gzip as wb_items_per_site.sql.gz and run `python tools/local_dump.py`.
3. Store finland.osm.pbf, norway.osm.pbf and indonesia.osm.pbf in raw/local. Run `python tools/local_osm.py` with each argument set below in order.

```
water finland
join finland FI AX
sites finland FIN ALA
sites norway NOR SJM
typed indonesia IDN
```

4. Run `python tools/local_compile.py` for the OSM tables. Build the life, media and language supplements. Stop the server and run `python tools/build_factbook.py`, then `python tools/local_coverage.py`. Newer sources can change totals. The compiled regional table stores zlib-compressed JSON by atlas key. The API also exposes these fields in the book.local object.
5. Run the [Factbook tests](factbook.md) and `node tests/regional.cjs` with the server live on port 8770. The browser test checks the reader, maps, source filters, individual language collections, attribution and offline fallbacks.
