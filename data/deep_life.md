# Coastal history and nearby work

`deep_life.sqlite` supplements only the 109,436 entries labelled “Administrative location only” or “Regional context only” in the frozen `raw/deep/coverage.csv`. The `life` table contains 27,523 distinct atlas keys, each with a card hook, section heading, text and JSON array of source links. Both population and census year remain null throughout. Topic flags describe the displayed evidence and may overlap.

| Evidence shown | Markers |
| --- | ---: |
| Norwegian heritage | 3,736 |
| Norwegian fishing grounds | 3,915 |
| Norwegian aquaculture | 368 |
| Norwegian heritage and fishing grounds | 7,183 |
| Norwegian heritage and aquaculture | 751 |
| Finnish heritage | 5,220 |
| Swedish heritage | 4,038 |
| Irish archaeology | 445 |
| Scottish heritage | 831 |
| United States historic listings | 1,036 |

## Interpreting the distance

The `scope` field records the relationship to the map.

* **Nearby** (27,013 markers) reports a position relative to the marker. A site may lie on another island, on the mainland or underwater.
* **Provisional** (425) means the marker and the full buffered site envelope fit within the same provisional island outline from OpenStreetMap. The geometry may come from a lake's inner ring. The marker alone cannot confirm an island name. The supplied link identifies the source way or relation. These matches are derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and made available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
* **On-island** (85) requires a valid Global Islands polygon of at least 900 m², with both the pin and buffered site envelope strictly inside the mapped shoreline. Pin names and island extents may be uncertain even in this group.

The search extends 1.5 km from the atlas marker. The build calculates WGS84 ellipsoidal distances and bearings to heritage points or centres of small feature envelopes. Nordic, Irish and Scottish envelopes including margins have a maximum width and height of 400 m. US extents have a diagonal under 500 m. Nordic and Scottish ranking favours informative records in the same 125 m distance band and gives priority to strong containment. Irish and US records use the closest eligible result in the archive. The selection excludes ambiguous types and unavailable detail links where possible. A single historic place may help explain the area around several islands.

`nearest_km` measures the closest item actually shown. Fishing grounds use the nearest point of a mapped area in Norway’s UTM 33 projection. An overlap with the marker gives zero, since survey polygons can cover land as well as water. Aquaculture uses the register point. All fishing, aquaculture and maritime wreck reports remain nearby evidence. This cannot establish island employment, actual current production, access rights or current fishing rules.

## Source notes and attribution

* The Nordic and Irish registers use the sources and uncertainty margins in [Local life](local_life.md). Adapted from the [Norwegian Directorate for Cultural Heritage](https://kartkatalog.geonorge.no/metadata/uuid/c72906a0-2bc2-41d7-bea2-c92d368e3c49) under [NLOD 1.0](https://data.norge.no/nlod/no/1.0), [Finnish Heritage Agency](https://www.museovirasto.fi/en/services-and-guidelines/data-systems/kulttuuriympaeristoen-tietojaerjestelmae/kulttuuriympaeristoen-paikkatietoaineistot) and [Irish National Monuments Service](https://data.gov.ie/dataset/national-monuments-service-archaeological-survey-of-ireland) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and [Swedish National Heritage Board](https://catalog.raa.se/store/1/metadata/213) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). This build adds wreck records and 38 further Swedish municipal extracts. Site classifications are translated selectively. Dating evidence refers to the recorded feature. These entries cannot establish that a site survives or can be visited.
* Source data from Fiskeridirektoratet, Norwegian Directorate of Fisheries, under the [Norwegian Licence for Open Government Data](https://www.fiskeridir.no/statistikk-tall-og-analyse/lisens-for-bruk-av-fiskeridirektoratets-data). [Coastal survey](https://www.fiskeridir.no/areal-og-miljo/kystnaere-fiskeridata) layers 3 and 4 supply gear, species and seasons for the first reported fishery where understood. Dates refer to the survey record. [Aquaculture register](https://www.fiskeridir.no/registre/akvakulturregisteret) entries use sites marked active, naming up to two permitted species. No endorsement by the Directorate is implied.
* [Historic Environment Scotland spatial downloads](https://portal.historicenvironment.scot/apex/f?p=PORTAL%3Atermsandconditions). Contains Historic Environment Scotland and OS data © Historic Environment Scotland and Crown Copyright and database right 2026, licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Listed building points and scheduled monument extents with 10 m precision use a 15 m margin. Dates are for the designation. Scottish records remain nearby due to uncertainty matching island names to the outlines.
* [US National Park Service National Register of Historic Places](https://irma.nps.gov/DataStore/Reference/Profile/2210280). Only listed public entries marked unrestricted in both the catalogue and spatial layer with a National Archives reference and listing date are eligible. These records provide nearby context only.

## Rebuild

Use the project databases, frozen coverage file and the Norway and Sweden outlines in `raw/deep/norway_join.db` and `raw/deep/sweden_join.db`. Prepare the local heritage extracts following [Local life](local_life.md). Python dependencies include Shapely 2.1+, pyproj, NumPy, SciPy, pyogrio and openpyxl.

```sh
python tools/deep_life_download.py
python tools/deep_life_spatial.py extract fish no fi se ie us gb
python tools/deep_life.py
```

Downloads and intermediate extracts are cached under `raw/deep_life`. A fresh build from live agency sources can change the selection. The final build checks membership in the frozen gap list, valid source links by prefix, hook lengths, distance bounds, explicit scope language and SQLite integrity.
