# The island supplement

This edition revisits all 109,436 entries with only regional context or a short administrative location in the previous edition. An island record can be a name in a historical collection, a survey map, an image, an article or a feature located within a mapped or provisional outline. A nearby record gives context without assigning a business, fishery, resident or landmark to the island.

| Starting coverage | Island or provisional match | Nearby evidence only | No additional match | Total |
| --- | ---: | ---: | ---: | ---: |
| Regional context | 3,628 | 7,731 | 30,176 | 41,535 |
| Administrative location | 28,090 | 8,827 | 30,984 | 67,901 |
| Total | 31,718 | 16,558 | 61,160 | 109,436 |

The [coverage ledger](fieldwork.csv) links all 109,436 entries to their public reader pages. The [Latest finds collection](https://projects.thealphabetagency.com/pelagos/#factbook/fieldwork) includes both kinds of match. Select **New sources** to narrow the collection to [island records](https://projects.thealphabetagency.com/pelagos/#factbook/islanddata) or [nearby evidence only](https://projects.thealphabetagency.com/pelagos/#factbook/vicinity). The older geographic collections overlap these groups. Counts across the source layers below cannot be added together.

## Sources and limits

- [648 island accounts in 32 languages and 18,700 name histories](deep_text.md) include Kartverket decisions, Finnish field records and Queensland name histories. Dates record documentation or naming, unless a source identifies an earlier event. For an example, open [Three Islands](https://projects.thealphabetagency.com/pelagos/#read/g298163).
- [27,523 heritage and fishery entries](deep_life.md) include 85 within mapped shorelines, 425 provisional matches and 27,013 records of nearby activity. Only the first group qualifies for a new story through this layer. Together with the article extracts this produced 733 additional profiles.
- [2,096 credited illustrations](deep_media.md) include 801 subjects, two wildlife records and 1,293 nearby views. See the relationship and file credit beside each image. Individual file licenses apply. The desktop edition includes 50 additional cached images.
- [USGS Historical Topographic Map Collection](https://ngmdb.usgs.gov/topoview/) sheets are available for 9,775 names. We matched GNIS island names or aliases, state and quadrangle within 500 m, then linked historical USGS PDFs for those quadrangles. A sheet may omit the island's label. Inspect the map to determine what an edition shows.
- [Overture Maps Places](https://docs.overturemaps.org/guides/places/), release 2026-12-16.0, provided selected directory records for 15,438 markers. We used a minimum confidence of 0.80 and prioritized locations inside shorelines. Where no inside match was available, an entry within 1,200 m of the pin may be shown as nearby. The coordinates may be approximate or across water. See the provider next to each entry, the [source attribution list](https://docs.overturemaps.org/attribution/) and [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and [CC0](https://creativecommons.org/publicdomain/zero/1.0/) terms for the respective sources. Category descriptions have been normalized.
- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), via Geofabrik. Norway and Sweden contribute 8,459 provisional outline matches and 862 entries with mapped uses. The [supplemental database](field_osm.jsonl.gz) and [earlier regional database](local_osm.sqlite) are distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Decompress the supplement as newline-delimited JSON, keyed by Pelagos ID. The geometry field is GeoJSON. A provisional polygon may include a larger parent feature or the surrounding lake. The settlement status of a marker cannot be inferred from an outline.
- The optional land borders use [Natural Earth Admin 0](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-boundary-lines/), public domain, simplified for the globe at three levels of detail. Dashed lines include disputed or indefinite boundaries. The atlas takes no position on territorial or maritime claims.

## Rebuilding

The desktop tables retain the input rows and provenance. The working directory for the supplement is `raw/deep`, with the previous edition's coverage.csv and original.sqlite frozen before indexing. The source-specific scripts begin with `deep_` in tools. The build sequence is `python tools/deep_compile.py` followed by `python tools/build_factbook.py`. Run the tests against a matching snapshot. The tools use optional data-processing libraries and downloaded archives outside the published web repository. New snapshots can change counts and matches.
