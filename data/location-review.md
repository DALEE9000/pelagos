# Pelagos location review

[Open the public audit trail](https://projects.thealphabetagency.com/pelagos/data/location-review.csv) · [Explore the globe](https://projects.thealphabetagency.com/pelagos/)

The worldwide scan of the map at revision `4c61295` flagged 6,925 distinct records. The review used spatial checks, source comparisons and individual decisions on conflicts. It did not independently survey every island. Each CSV row links the original ID, label and coordinates to the current destination and records the reason and a source. A position in quarantine is the original disputed position.

| Decision | Records | Treatment |
| --- | ---: | --- |
| Corrected | 3,572 | 2,358 changed position. The other 1,214 had a name or feature classification corrected. |
| Redirected | 447 | Old links lead to the surviving record. 428 survey outlines were linked to their destinations. |
| Retained | 1,171 | The evidence supports keeping the pin. A group or atoll can have a reference point over water. |
| Quarantined | 1,735 | The location, identity or evidence conflicts remain unresolved. These entries carry a warning and stay out of normal exploration. |

The table above describes the initial pass at [revision e571e1a](https://github.com/DALEE9000/pelagos/tree/e571e1a). The two current ledgers reflect the follow-up below.

## Follow-up on all 1,735 quarantined records

[Download the second review](https://projects.thealphabetagency.com/pelagos/data/confidence-review.csv). The first 343 rows cover entries with substantial profiles. Each row preserves the previous reason and citation, the new evidence and links, and the final destination. We compared local accounts, national registers, survey geometry and independent place identifiers. The review combines individual research with programmatic geographic and name checks.

| Location confidence | Substantial profiles | All reviewed | Display |
| --- | ---: | ---: | --- |
| Verified | 153 | 235 | Included in the appropriate category |
| Probable | 118 | 298 | Opt in under Location confidence |
| Unresolved | 72 | 1,202 | Quarantine only |
| Total | 343 | 1,735 | |

A rating concerns the feature's identity, classification and mapped position. It does not rate articles, photographs or estimated population. **Unrated** covers the rest of the atlas, including earlier corrections outside this follow-up. The location picker counts current destinations. A verified feature may be a lagoon, a fort or an administrative area under **Other features**.

The review corrected 40 point positions, including 11 probable positions that remain opt-in. It linked 89 duplicates to verified records. The full location ledger now contains 3,964 corrections, 536 redirects, 1,223 retained pins and 1,202 quarantines. For example, the [Barren Islands](https://projects.thealphabetagency.com/pelagos/#read/n5880037) now open at a coastal entry supported by the [US national register](https://edits.nationalmap.gov/apps/gaz-domestic/public/summary/1398630). The [Phoenix Islands](https://projects.thealphabetagency.com/pelagos/#read/n4030911) retain their article on the group record. The [Atafu outline](https://projects.thealphabetagency.com/pelagos/#read/g341125) remains uncertain because several named islets share the footprint.

## What the filters include

**Ocean** opens with Unrated and Verified enabled, showing 400,487 records and 151,946 named entries. Open **Layers** or use the Factbook category selector. Check **Probable** to include tentative records. Choose **Only** beside a confidence level to browse that level globally. Unresolved records have a separate quarantine across all settings. **Reset** restores the default. These settings persist in the browser.

Search, nearby links, surprise picks and the island index follow the selection. Ocean sights have a separate toggle. Bookmarks and direct links remain accessible outside the filters. The following counts include every confidence level.

| Category | Island and related records | Named entries | Survey outlines |
| --- | ---: | ---: | ---: |
| Ocean | 400,577 | 152,036 | 323,808 |
| Lakes & rivers | 114,733 | 73,860 | 43,315 |
| Ice | 167 | 124 | 60 |
| Historical | 691 | 691 | 25 |
| Other features | 7,523 | 6,048 | 1,994 |
| Quarantine | 1,202 | 1,202 | 194 |
| Total | 524,893 | 233,961 | 369,396 |

The columns overlap. The count starts from 525,430 spatial entries, collapses four repeated IDs, adds three editorial island records and removes 536 redirects. Nine editorial ocean sights are separate. The Factbook has 26,970 stories and profiles across all categories, including those sights. Historical records include former names and features marked historical by a source. Ice includes shelf features and islands whose shores are hard to interpret under ice. Other features covers mixed settings, geographic regions, rocks, reefs and shoals. Quarantine takes precedence over every geographic setting.

## How decisions were made

- The scan checked linked outlines, distance from land and water, disagreements between geographic registers, inactive identifiers, feature types, competing names and polar settings. The shoreline review covered 3,519 records and the registry and polar review covered 3,487. Eighty-one appeared in both.
- Small point adjustments require a confirmed name link, a nearby location inside the full outline and a second containment check after coordinate rounding. The procedure avoids moving a group, lagoon or bay center just to put it on land. Longer corrections require separate evidence. Unresolved conflicts go to quarantine. The release checks every amended survey point against its full polygon.
- An island in a lake or river can be correctly placed far from the ocean. The setting estimate uses marine land polygons, lake and coastline layers, surface water and local water references. Polar areas use Antarctic data. Narrow channels, deltas, canals, tidal flats, former islands and ice margins remain difficult. These categories are for exploration. Use current nautical charts for navigation.
- The [retired Quoin pin](https://projects.thealphabetagency.com/pelagos/#read/n-21884709) now opens [the Queensland record](https://www.geonames.org/2206189/quoin-island.html). [Korff Ice Rise](https://placenames.aq/place-names/127559) replaces an unrelated Antarctic label. The [Prince Edward Island](https://www.princeedwardisland.ca/en/information/executive-council-office/island-geography) outline contains the [alternative registered position](https://www.wikidata.org/wiki/Q15120268). [Lex](https://lex.dk/Den_N%C3%B8rrejyske_%C3%98) confirms the North Jutlandic Island location and approximate size.

## Evidence and reuse

The review draws on [USGS Global Islands](https://doi.org/10.5066/P91ZCSGM), [GeoNames contributors](https://www.geonames.org/) (CC BY 4.0), [Wikidata](https://www.wikidata.org/) (CC0), [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/), [GSHHG](https://www.soest.hawaii.edu/wessel/gshhg/), [JRC Global Surface Water](https://global-surface-water.appspot.com/download) (EC JRC/Google, maximum extent 1984–2021), the [SCAR Antarctic Digital Database](https://data.bas.ac.uk/items/13c4d2f1-8903-4d7f-8977-592121975554/) and the [SCAR Composite Gazetteer](https://placenames.aq/information/data-services). Individual records cite national and regional authorities where applicable.

The derived setting data use [OSM coastline polygons](https://osmdata.openstreetmap.de/data/land-polygons.html) © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The derived database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Download [members.bin](https://projects.thealphabetagency.com/pelagos/catalog/members.bin) and [layers.bin](https://projects.thealphabetagency.com/pelagos/catalog/layers.bin) as gzip-compressed JSON. In members, each active ID maps to a value whose low three bits index the groups array in layers. An omitted active ID has value 0. Bit 3 indicates a review note. Layers also contains the retired IDs, amended positions and category codes by map slot. The ratings dictionary is keyed by current ID. Each spatial slot stores a hexadecimal index into the buckets array. An x suppresses a repeated or redirected slot.

## Verification

Run `python tests/review.py` on the released files. With the static preview running, `node tests/layers.cjs` checks the reader, filters and redirects. Pass a deployed URL or the desktop URL to check the corresponding edition.

The shared map worker applies the review to both editions. The source databases, raw desktop endpoints, older coverage ledgers and original reader blocks preserve the pre-review data. A rebuild requires the matching local snapshots and audit inputs. The release sequence after the baseline scan is `tools/classify_coasts.py`, `tools/scope_candidates.py`, `tools/resolve_shores.py`, `tools/resolve_names.py` the three `tools/confidence_*.py` research scripts and `tools/review_release.py`. The follow-up uses the frozen initial CSV at `raw/qa/review-v1.csv` and the same local evidence snapshots. The companion `tools/confidence.py` reconciles the three research files, applies final editorial decisions and writes both ledgers. Recheck any explicit decisions against new source versions before rebuilding.
