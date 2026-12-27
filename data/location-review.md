# Pelagos location review

[Open the public audit trail](https://projects.thealphabetagency.com/pelagos/data/location-review.csv) · [Explore the globe](https://projects.thealphabetagency.com/pelagos/)

The worldwide scan of the map at revision `4c61295` flagged 6,925 distinct records. The review used spatial checks, source comparisons and individual decisions on conflicts. It did not independently survey every island. Each CSV row links the original ID, label and coordinates to the current destination and records the reason and a source. A position in quarantine is the original disputed position.

| Decision | Records | Treatment |
| --- | ---: | --- |
| Corrected | 3,572 | 2,358 changed position. The other 1,214 had a name or feature classification corrected. |
| Redirected | 447 | Old links lead to the surviving record. 428 survey outlines were linked to their destinations. |
| Retained | 1,171 | The evidence supports keeping the pin. A group or atoll can have a reference point over water. |
| Quarantined | 1,735 | The location, identity or evidence conflicts remain unresolved. These entries carry a warning and stay out of normal exploration. |

## What the filters include

**Ocean** opens by default. Use **Layers** or the category selector in the Factbook to combine categories or select **Only**. The browser remembers the choice. Search, nearby links, surprise picks and the island index follow the selection. Ocean sights have a separate map toggle. Bookmarks and links always open their place, including a warning when it is outside the active categories.

| Category | Island records | Named entries | Survey outlines |
| --- | ---: | ---: | ---: |
| Ocean | 400,411 | 151,870 | 323,755 |
| Lakes & rivers | 114,689 | 73,816 | 43,314 |
| Ice | 165 | 122 | 60 |
| Historical | 658 | 658 | 25 |
| Unclassified | 7,324 | 5,849 | 1,993 |
| Quarantine | 1,735 | 1,735 | 249 |
| Total | 524,982 | 234,050 | 369,396 |

The columns overlap. The island count includes named groups and survey fragments. It starts from 525,430 spatial entries, collapses four repeated IDs, includes three additional editorial island records and removes 447 redirects. Nine editorial ocean sights are separate. The Factbook has 26,986 stories and profiles across all categories, including those sights. Historical records include former names and features marked historical by a source. Ice includes shelf features and islands whose shorelines are hard to interpret under ice. Unclassified covers mixed settings and features such as rocks, reefs and shoals. Quarantine takes precedence over every geographic setting.

## How decisions were made

- The scan checked linked outlines, distance from land and water, disagreements between geographic registers, inactive identifiers, feature types, competing names and polar settings. The shoreline review covered 3,519 records and the registry and polar review covered 3,487. Eighty-one appeared in both.
- Small point adjustments require a confirmed name link, a nearby location inside the full outline and a second containment check after coordinate rounding. The procedure avoids moving a group, lagoon or bay center just to put it on land. Longer corrections require separate evidence. Unresolved conflicts go to quarantine. The release checks every amended survey point against its full polygon.
- An island in a lake or river can be correctly placed far from the ocean. The setting estimate uses marine land polygons, lake and coastline layers, surface water and local water references. Polar areas use Antarctic data. Narrow channels, deltas, canals, tidal flats, former islands and ice margins remain difficult. These categories are for exploration. Use current nautical charts for navigation.
- The [retired Quoin pin](https://projects.thealphabetagency.com/pelagos/#read/n-21884709) now opens [the Queensland record](https://www.geonames.org/2206189/quoin-island.html). [Korff Ice Rise](https://placenames.aq/place-names/127559) replaces an unrelated Antarctic label. The [Prince Edward Island](https://www.princeedwardisland.ca/en/information/executive-council-office/island-geography) outline contains the [alternative registered position](https://www.wikidata.org/wiki/Q15120268). [Lex](https://lex.dk/Den_N%C3%B8rrejyske_%C3%98) confirms the North Jutlandic Island location and approximate size.

## Evidence and reuse

The review draws on [USGS Global Islands](https://doi.org/10.5066/P91ZCSGM), [GeoNames contributors](https://www.geonames.org/) (CC BY 4.0), [Wikidata](https://www.wikidata.org/) (CC0), [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/), [GSHHG](https://www.soest.hawaii.edu/wessel/gshhg/), [JRC Global Surface Water](https://global-surface-water.appspot.com/download) (EC JRC/Google, maximum extent 1984–2021), the [SCAR Antarctic Digital Database](https://data.bas.ac.uk/items/13c4d2f1-8903-4d7f-8977-592121975554/) and the [SCAR Composite Gazetteer](https://placenames.aq/information/data-services). Individual records cite national and regional authorities where applicable.

The derived setting data use [OSM coastline polygons](https://osmdata.openstreetmap.de/data/land-polygons.html) © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The derived database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Download [members.bin](https://projects.thealphabetagency.com/pelagos/catalog/members.bin) and [layers.bin](https://projects.thealphabetagency.com/pelagos/catalog/layers.bin) as gzip-compressed JSON. In members, each active ID maps to a value whose low three bits index the groups array in layers. An omitted active ID has value 0. Bit 3 indicates a review note. Layers also contains the retired IDs, amended positions and category codes by map slot. Code 9 suppresses a duplicate or redirected slot.

## Verification

Run `python tests/review.py` on the released files. With the static preview running, `node tests/layers.cjs` checks the reader, filters and redirects. Pass a deployed URL or the desktop URL to check the corresponding edition.

The shared map worker applies the review to both editions. The source databases, raw desktop endpoints, older coverage ledgers and original reader blocks preserve the pre-review data. A rebuild requires the matching local snapshots and audit inputs. The release sequence after the baseline scan is `tools/classify_coasts.py`, `tools/scope_candidates.py`, `tools/resolve_shores.py`, `tools/resolve_names.py` and `tools/review_release.py`. Recheck any explicit decisions against new source versions before rebuilding.
