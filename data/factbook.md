# How to read an island card

The globe and Factbook present different parts of the same inventory. The island index lists survey polygons. The Factbook lists names, including points with no matched polygon. Every name in the source gazetteer remains searchable, as do names attached only to a survey polygon. A source name can refer to a group, a river island, an islet or an island section. Some physical islands have several entries.

## Coverage

The directory combines 216,168 gazetteer records with 18,330 additional named polygons, merges three named shapes and one duplicate gazetteer record through editorial IDs, and adds three original island or group destinations without matching gazetteer records. This gives 234,497 named entries. Nine ocean sights bring the searchable directory to 234,506 entries. The map has a wider inventory of 525,430 source pins including unnamed shapes. Some adjacent pins resolve to the same card.

The Stories collection includes profiles with a written account from at least one source. It covers 26,282 entries, including 13,154 new accounts from [regional sources](regional.md). Depth varies from a brief historical name note to multiple accounts. Automated matches and sentence selection can be wrong, particularly when a town, province or island group shares a name with an island.

| Collection | Entries | Selection |
| --- | ---: | --- |
| History | 12,790 | Historical or place-name passage |
| People | 6,725 | Community, language, settlement or occupancy passage |
| Livelihoods | 4,242 | Local economic, agricultural, industrial or historical activity |
| Nature | 6,822 | Ecology, natural history or geological passage |
| Deep dives | 921 | All four subjects |
| Photos | 13,436 | Local or linked photo, related scene or satellite image |
| Local sites | 9,464 | Named records with features strictly inside a linked shoreline |
| Research | 10,577 | Named records linked to either scientific survey below |

Topic flags come from selected encyclopedia passages and explicitly tagged field notes. A subject can appear elsewhere in a profile. Search the full text for more. Results favor profiles with several subjects, photographs, small land areas and a mix of territories. Subject buttons use vocabulary found in the accounts. A tag such as whaling can refer to an activity that ended long ago. The surprise button favors written accounts and occasionally returns a little-documented pin.

## What comes from where

- [English Wikipedia](book_text.md) supplies 12,858 credited accounts from 12,654 distinct articles with a snapshot date of 1 November 2023. These passages were selected and grouped automatically. Article links may open newer text. The reading view includes contributor links.
- [English Wikivoyage](https://dumps.wikimedia.org/enwikivoyage/) supplies 840 additional extracts from the December 2026 download. The matching step requires an island-related page, a normalized name or article title, one geographic candidate within a size-dependent radius of 6–35 km and a usable source paragraph. These descriptions can cover a larger travel destination. The reading view links each revision and its contributor history. Both collections of adapted passages are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- [Original field notes](dispatches.json) have their own citations. The [short versions](hooks.json) introduce these stories on the map. The [illustrated highlights](photo_hooks.json) paraphrase information in the associated encyclopedia entries. Other cards select a brief passage or use computed facts such as neighbor bearings, shoreline length or seasonal daylight. No resident count is inferred from silence.
- [Photo notes](book_media.md) document 10,440 gazetteer links to 10,085 distinct files, of which 367 are cached. The directory also includes the expedition photos, shape records sharing an article with a gazetteer record and an editorial photo match for Cousin. Cards link to file credits. A thumbnail may show a local species, a feature or a regional scene. Remote files can change or be withdrawn.
- [Site notes](book_sites.md) document the GeoNames places and the January 2026 archive of the CIA World Factbook for 234 countries and territories. Industry and language data in the territory section refer to that whole area. A nearby landmark can be across the water. A recorded plantation or industrial site does not demonstrate current employment. Browse the site directories for all records within mapped shorelines.

## Two scientific surveys

[Weigelt, Jetz and Kreft (2013)](https://doi.org/10.5061/dryad.fv94v) published bioclimatic and physical data for marine islands under CC0. We matched 10,759 source shapes using the study coordinates, a bounding box tolerance of 0.001 degrees, area ratio between 0.8 and 1.25, and a centroid difference under 0.14 km plus 9% of the square root of area in km², capped at 10 km. Ambiguous matches were discarded. The distance is from the study centroid to the closest mainland coast. The land connection field models sea level 122 m lower during the last glacial maximum. Neither is a reconstruction of a particular travel route.

[Ramundo et al. (2026)](https://zenodo.org/records/20427506) published the Global Islands Energy Transition Dataset under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). A match requires the original USGS identifier and an area agreement within 1%. This left 4,042 records. The app rounds the LandScan ambient population to two significant digits. It describes average human presence and can diverge from a census. The supplied dictionary does not date the population field. Urban land share and estimated 2019 electricity use are model products. Missing or nonpositive modeled values for those two variables are omitted. The atlas does not infer household income from a grid cell.

## Scores, time and distance

Card numbers P000001 through P525430 follow the original pin index in this edition. Twelve additional numbers denote editorial destinations without an inventory pin. Several merged source locations resolve to one number. A score of 90 for remoteness means a marker's distance to the closest town in GeoNames cities500 ranks around the 90th percentile of all source pins. A town on the same island counts. A populated island far out at sea can score low. Size uses the area percentile among 369,396 mapped shapes. Scores round to the nearest integer. Daylight uses solar declinations of ±23.44 degrees at the solstices, assuming a flat horizon and ignoring refraction.

Across the planet finds an antipode by reversing the three-dimensional unit vector of the displayed marker. A spatial tree finds the nearest individual gazetteer island pin to that opposite point, including inland islands. Group and section records are excluded from the target pool. Distances are great-circle distances between points on a mean-radius Earth. Map pins can be approximate or provisional.

## Rebuild

Follow the linked gazetteer, shoreline, photo, text, local site and territory instructions first. Stop the server before replacing an index. The runtime uses standard Python and SQLite with ten attached databases. NumPy, SciPy, Shapely and mwparserfromhell are needed during development.

1. In `raw/book`, save [Weigelt et al.'s CSV](https://zenodo.org/records/4971536) as `clim.csv`, the energy dataset's `df_total.csv` under its original filename, and the [English Wikivoyage pages archive](https://dumps.wikimedia.org/enwikivoyage/latest/enwikivoyage-latest-pages-articles.xml.bz2) as `voyage.xml.bz2`. The latest archive moves over time.
2. Run `python tools/book_research.py`. It builds `book_research.sqlite`. The arguments `science` and `voyage` each rebuild just their own tables.
3. Follow the [regional rebuild instructions](regional.md), then run `python tools/build_factbook.py` after all supporting databases are complete. This creates the full-text index, collection totals and card metrics. Run `python tools/local_coverage.py` and `python -m unittest discover -s tests -p "*_test.py"`. Coverage assertions are tied to this edition.
4. Run `python tools/package.py` to create and verify the portable ZIP. The package excludes raw downloads and development-only installations.
