# Local life, census history and archaeology

`local_life.sqlite` has 3,009 rows in `life`, keyed by the canonical atlas `place`. Each contains a short `hook`, a section `title` and `text`, JSON `sources` with names and links, and four topic flags. These topics describe the content of a record. Historical evidence of work, trade or settlement cannot establish a present-day occupation or population. Flag counts overlap.

| Collection | Places | Basis |
| --- | ---: | --- |
| Maldives | 171 | Administrative island census and employment tables |
| Ireland | 150 | 65 census matches, 118 archaeological matches, 33 with both |
| Norway and Svalbard | 1,216 | Individual heritage sites |
| Finland, global shoreline | 396 | National archaeological register |
| Finland, additional outlines | 399 | Provisional matches, including inland islands |
| Sweden | 677 | Heritage sites in 27 coastal municipalities |

Only 236 records have a numeric `population` and `year`. Each refers to the 2022 census. Eleven are explicit zeroes. A zero is evidence about the census date only. Missing information always remains null.

## People and work

* [Maldives Bureau of Statistics, Census 2022](https://statisticsmaldives.gov.mv/census-2022/). Table P3 compares resident populations of all nationalities in 2014 and 2022. Its note explicitly identifies L. Gaadhoo as uninhabited in 2022. Employment uses the resident employment-to-population ratio, the percentage of residents aged 15 and over who were employed, as defined in the [employment definitions](https://statisticsmaldives.gov.mv/mbs/wp-content/uploads/2023/09/Definitions-Employment.xlsx). The two tables join by administrative atoll and island name. Alternate spellings were checked against the atlas, using the atoll to distinguish names occurring more than once. Manually reviewed exceptions and omissions are in `tools/local_life_mv.py`. City wards, several localities sharing a landmass, unverified names and resort or industrial totals are excluded. Administrative island boundaries may differ from the satellite shoreline.
* [Central Statistics Office Ireland, F1019](https://data.cso.ie/table/F1019) supplies both-sex island census totals for 2011, 2016 and 2022. The [CNA35 historical series](https://data.cso.ie/table/CNA35) supplies the 1841 comparison for 47 matches with a positive reported count in 1841 and identical island totals in the overlap year 2011. The crosswalk in `tools/local_life_ie.py` uses island codes, including Irish-language names, checked against county and location. Repeated place names in different counties were matched separately. Historical boundaries and census methods can change over time. The comparisons do not establish why a population changed. Source figures adapted from CSO Ireland, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Heritage registers

The build projects complete Global Islands shorelines into each source coordinate system. It excludes invalid geometries and islands smaller than a 30 m square. A match requires the source point or feature envelope and its margin to fall strictly inside just one mapped island. No feature is assigned to the nearest island when outside a shoreline. The feature classifications, names and dates have been selected, translated and summarised. Educational explanations of site types have separate links where used. A count of matching records covers the subset with supported classifications, including multiple records within one archaeological complex. It does not measure how many sites survive or are accessible.

* [Norwegian Directorate for Cultural Heritage, Askeladden](https://kartkatalog.geonorge.no/metadata/uuid/c72906a0-2bc2-41d7-bea2-c92d368e3c49), via Geonorge, [NLOD 1.0](https://data.norge.no/nlod/no/1.0). Individual features in EPSG 25833, excluding underwater records. The bounding box includes a margin of at least 10 m, using the stated precision where larger and a 15 m default. Precision worse than 100 m is excluded. Only dates marked secure or probable in the official [dating code list](https://register.geonorge.no/sosi-kodelister/kulturminner/kulturminnedateringkvalitet) appear, with probable dates qualified. Some entries describe sites that have been removed. Source links may lead to the parent locality. Separate SEFRAK building data are excluded.
* [Finnish Heritage Agency](https://www.museovirasto.fi/en/services-and-guidelines/data-systems/kulttuuriympaeristoen-tietojaerjestelmae/kulttuuriympaeristoen-paikkatietoaineistot), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The research download supplies representative points in EPSG 3067 for recorded fixed antiquities and other cultural heritage. Underwater, suspected, removed and natural features are excluded. The point margin is 10 or 100 m according to the position class and 15 m if blank. Site extents can exceed the point margin.
* Additional Finnish matches use provisional boundaries derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The additional matches are available under ODbL. Each marker must lie inside an eligible outline, with no existing crosswalk link and no overlap with a valid mapped Finnish Global Islands polygon. An OSM source link can identify a lake relation containing an island as an inner ring. These cases are labelled provisional. A pin inside a ring cannot establish the name or extent of an island with certainty.
* [Swedish National Heritage Board, municipal downloads](https://catalog.raa.se/store/1/metadata/213), [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The 27 municipalities are listed in the download script. Only field-confirmed sites classified as archaeological or other cultural remains are used. Each positional uncertainty polygon in EPSG 3006 receives an additional 5 m margin. Ambiguous, unverified and duplicate records are excluded. Coverage is regional.
* [National Monuments Service, Archaeological Survey of Ireland](https://data.gov.ie/dataset/national-monuments-service-archaeological-survey-of-ireland), Department of Housing, Local Government and Heritage, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Irish Transverse Mercator points with a 20 m margin. The atlas uses classifications and survey identifiers, omits extensive description text, and does not infer legal designation.

The island name-to-shoreline links in the atlas can themselves be provisional. Coastal erosion, reclamation, location error and different survey dates can affect any spatial match.

## Rebuild

Run from the project root after building the atlas databases and the Finnish inland outline crosswalk at `raw/local/finland_join.db`. The scripts use Python, NumPy, Shapely 2.1+, pyproj and openpyxl. The downloader keeps completed files in `raw/local_life`. National registers are updated regularly, so a new snapshot can change the counts.

```sh
python tools/local_life_download.py
python tools/local_life_geo.py no fi se inland ie
python tools/local_life.py
```

For this build, all 3,009 keys were checked against the atlas record resolver, all hook lengths were between 80 and 147 characters, all source arrays were non-empty and SQLite integrity checks passed.
