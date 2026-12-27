# Gazetteer and territory notes

The integrated gazetteer contains 216,168 records from the 27 December 2026 build. It includes inland islands, historical names, island groups and portions of islands. It is a list of geographic features. The separate USGS layer inventories mapped land polygons. A shared name, changing shoreline or imprecise point can produce several entries for one feature. Adding the two counts would overstate coverage.

| Primary feature category | Records |
| --- | ---: |
| Island | 176,533 |
| Islet | 28,600 |
| Land-tied island | 1,108 |
| Artificial island | 289 |
| Mangrove island | 30 |
| Atoll | 362 |
| Island group | 7,974 |
| Portion of an island | 1,272 |

## Data and credits

* [GeoNames](https://www.geonames.org/) and its [contributors](https://www.geonames.org/datasources/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This build filters the worldwide [daily gazetteer](https://download.geonames.org/export/dump/) to the eight island-related terrain [codes](https://www.geonames.org/export/codes.html). It retains 194,363 records. GeoNames supplies the primary labels, alternate names, point positions, assigned territory, additional country codes, first-order administrative names, reported population, point elevation in metres, time zone and selected outbound reference links. An unspecified or zero GeoNames population is recorded as unknown. The gazetteer's last edited date does not date the population. Point elevation does not indicate the highest summit. Administrative labels locate the point and may describe only part of a larger island.
* [Wikidata](https://www.wikidata.org/), [structured data under CC0](https://www.wikidata.org/wiki/Wikidata:Licensing). Queries in [names_fetch_wikidata.py](../tools/names_fetch_wikidata.py) selected coordinates, island classifications, GeoNames IDs, country codes, English labels and links, and dated best-rank population statements. 21,805 supplementary features were added. The build joins existing identifiers in either direction, excludes conflicting IDs and rejects explicit geographic matches over 100 km apart. For additional features it suppresses likely duplicates by a rounded coordinate match or a normalized name within approximately 4 km. Duplicate records and mistaken links can remain. Island subtypes are source classifications. Population figures with a year come from a single non-conflicting value for the latest reported year, which can include a reported zero. A dated zero is historical evidence only.
* There are 220,761 alternate label entries, 147,247 linked Wikidata identifiers, 15,581 Wikipedia links and 10,547 image-page links. Each linked [Wikimedia Commons](https://commons.wikimedia.org/) file has its own authorship and license. No image pixels are stored in the gazetteer. Field-guide images are credited separately.
* Territory names, capitals and currency codes begin with [GeoNames country metadata](https://download.geonames.org/export/dump/countryInfo.txt). [Natural Earth map units](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/) provide subregions and de facto affiliations under [public-domain terms](https://www.naturalearthdata.com/about/terms-of-use/). Labels were shortened or clarified for readability. A reference point can have several associated territories. These source classifications do not establish sovereignty or resolve disputes. Selected uncertain or inapplicable labels were omitted. Capital and currency listings are selective and can change.
* The World Bank, [World Development Indicators](https://datacatalog.worldbank.org/search/dataset/0037712/world-development-indicators). [Population, total](https://data.worldbank.org/indicator/SP.POP.TOTL) draws on UN demographic series and national statistical sources. [GDP per capita, current US$](https://data.worldbank.org/indicator/NY.GDP.PCAP.CD) draws on national accounts, OECD national accounts and World Bank estimates. The build retains the latest available non-null observations during 2020–2026 with separate reporting years. The World Bank source listed 16 December 2026 as its last update. Income groups use [World Bank economy classifications](https://datahelpdesk.worldbank.org/knowledgebase/articles/906519-world-bank-country-and-lending-groups). These economy-wide measures describe the associated territory or country. No national values were apportioned to individual islands. Data adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and the [World Bank dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets). No endorsement is implied.

## Nearby waters

The independent `seas.sqlite` lookup contains labels for 355,514 USGS shape IDs and 132,635 gazetteer IDs. The two counts overlap. The tables are `shape_seas(shape, water)` and `seas(gid, water)`. All matched points and linked polygons use the same label.

The source is [Flanders Marine Institute (2018), IHO Sea Areas, version 3](https://doi.org/10.14284/323), [Marine Regions](https://www.marineregions.org/sources.php), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These sea names reflect the [source's limits and terminology](https://www.marineregions.org/disclaimer.php). The dataset adapts IHO's 1953 publication and includes the Southern Ocean. Place names and sea limits vary across references.

The lookup samples the island pin and, where necessary, four nearby points at successively larger radii up to about 2 km. For large islands and unresolved points, up to 32 shoreline coordinates provide additional samples. A label can contain up to four nearby waters found repeatedly along the coast. Unlinked gazetteer points use a tighter 250 m search and known inland features are skipped. Unresolved locations are left blank. This method can mislabel places near inlets, estuaries and boundaries. Use the labels for exploration only.

After building the spatial crosswalk with the dependencies listed in [geo.md](geo.md), run `python tools/names_seas.py` from the project root. The first run downloads the IHO v3 shapes from the Marine Regions Web Feature Service. The archive in this build had SHA-256 `2c4cae031e105223405ad36051aa0a892d20c1f1f010d00d437126b2d2b7c677`.

## Further references for territorial classifications

[British overseas territories and Crown dependencies](https://www.gov.uk/government/publications/the-central-government-s-concept-of-operations/the-amber-book-appendices-html), [US insular areas](https://www.doi.gov/node/11613), [the Realm of New Zealand](https://gg.govt.nz/office-governor-general/roles-and-functions/governor-general/constitutional-role/constitution/constitution), [Greenland and the Faroe Islands](https://um.dk/en/Foreign-Policy/the-arctic/greenland-and-the-faroe-islands), [the Kingdom of the Netherlands](https://www.government.nl/themes/justice-security-and-defence/security-strategy-for-the-kingdom-of-the-netherlands/question-and-answer/what-are-the-different-parts-of-the-kingdom-of-the-netherlands), [French overseas collectivities](https://vie-publique.fr/fiches/20141-quest-ce-quune-collectivite-doutre-mer), [Åland](https://um.fi/sr/the-special-status-of-the-aland-islands), [Australian Indian Ocean Territories](https://www.infrastructure.gov.au/territories-regions-cities/territories/indian-ocean-territories/cocos-keeling-islands/governance-administration), [Heard and McDonald Islands](https://www.antarctica.gov.au/about-antarctica/australia-in-antarctica/the-territory-of-heard-island-and-mcdonald-islands/), [Bulgaria's currency](https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.pr260101~c830245e42.en.html).

## Local use and rebuild

SQLite runs the gazetteer without a map service or API key. Positive IDs identify GeoNames records. A negative ID encodes a Wikidata-only record, for example −22890 denotes Q22890. The `names_fts` table indexes Unicode words, accent-insensitive Latin text, transliterations and aliases. Join its rowid to `names.id`. Use the `names_rtree` point index for geographic windows, splitting a window at 180° if it crosses the antimeridian. `territories` uses two-letter codes with a separate ISO3 column. `types` stores feature labels.

Python 3.12 with SQLite FTS5 and RTree was used. Files in `raw/names/` are local source caches. The development commands below stage an independent database, leaving the active database unchanged.

```powershell
python tools/names_fetch_wikidata.py
python tools/names.py --wikidata --out raw/names/rebuilt.sqlite
```

The Wikidata service may throttle or time out. Re-running the fetcher reuses completed files. The integrated snapshot used the English name, media and dated population exports. Optional additional language labels, physical measurements and surrounding waters from Wikidata were unavailable during the service outage. To request these additional exports on a later build, append `--extra` to the first command. A build with more exports or later source snapshots may yield different results. To skip Wikidata entirely, omit both the first command and the `--wikidata` switch. To reuse existing filtered GeoNames records, pass `--cached`. To redownload the full GeoNames and territory inputs, pass `--refresh`. New location records require a fresh spatial crosswalk.

Run `python tools/names_verify.py` to check the active gazetteer offline. Add `--compare raw/names/rebuilt.sqlite` to compare every gazetteer, classification and territory row with a rebuild from the same cached sources. The checks cover SQLite integrity, multilingual full-text search, RTree structure and coordinates, territory and feature-code references and linked sea labels.

The GeoNames archive SHA-256 hashes for this snapshot were `179d6cc1d6a19b97e9a7940c5d30d11c5598689bfe7234a6c55b382b2b0716a1` for the world file and `7b41ecd967a0d46a5edd69c6e45e8c90e75f2fdd1f71b44b06ae035f67a78daf` for the alternate name file.
