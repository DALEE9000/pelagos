# Island accounts and documentary name histories

This supplement covers 19,348 of the 109,436 atlas keys whose earlier coverage report said “Administrative location only” or “Regional context only”. Each key occurs once. This is a count of linked atlas records, which may include archipelagos, individual islands, rocks and other named features. It is not a census of separate land masses.

| Type of evidence | Atlas entries |
| --- | ---: |
| Wikipedia articles in 32 languages | 648 |
| Norwegian spelling records with named map or chart references | 15,126 |
| Finnish field records with a collector’s point | 2,123 |
| Finnish field records with an approximate map square | 1,425 |
| Queensland place-name histories | 26 |

The 18,700 documentary records are kept separate from the 648 article extracts. An archival date can mark an existing name’s appearance in a collection, a spelling decision, or the date of an event recounted in a historical note. **A date alone establishes neither the origin of the name nor when people reached an island.**

## Article credits

`deep_articles` contains short, selected extracts adapted from the Wikipedia contributors credited on each article. Each `url` opens the specific revision used, and `history_url` opens the list of contributors and revisions. The `revisions` table links each key to its Wikidata identifier, revision identifier, revision time and retrieval date. The `sources` table records the language, credit, endpoint and license. The edition was retrieved on 27 December 2026 using the [MediaWiki Action API](https://www.mediawiki.org/wiki/API:Query), with [text extracts](https://www.mediawiki.org/wiki/Extension:TextExtracts#API) and [article revisions](https://www.mediawiki.org/wiki/API:Revisions).

The adaptations are shared under [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/). They were shortened, grouped by subject and normalized. Some factual clauses were translated into English using explicit language patterns. Retain the specific article title, source and history links, identify Wikipedia contributors in the corresponding language, state the changes and keep adapted material under the applicable share-alike terms. See [Wikimedia’s licensing terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_content).

There are 120 English source articles and 201 additional accounts with selected facts in English. The remaining entries are in the language of their source. Separate passages cover history in 174 entries, people in 169, livelihoods in 61, and ecology or conservation in 227. These counts overlap. A brief account can give the relevant information in the lead alone. A description of an island as inhabited or uninhabited is the source’s statement and may be out of date. It is not a fresh population estimate.

Language codes in this edition are `ar ca cs de el en es et eu fi fr gl hr id is it ja ko lt ms nl nn pl pt ro ru sl sr tr uk vi zh`.

## Documentary sources and reuse

The `deep_records` table gives a source credit, title, record URL, license link, short English account, relevant year, matching method and distance in kilometres. These documentary notes are available under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Retain each record’s original source credit and link and note that the material has been selected and adapted.

- **Kartverket, Norway.** The [complete central place-name register](https://kartkatalog.geonorge.no/no/metadata/e1c50348-962d-4047-8325-bdc265c853ed) is provided through [Geonorge’s national GML series](https://nedlasting.geonorge.no/geonorge/Basisdata/StedsnavnKomplettSSR/GML/). For each spelling, the notes cite actual chart or map sheet numbers and a documented spelling date, formal decision, or dated edition. The older spelling date comes from the public register’s spelling-status field. A chart’s publication year is given only where the register supplies one. Software update dates and blank edition years are excluded. Kartverket explains [the purpose and sources of the register](https://kartverket.no/api-og-data/stedsnavndata). Individual links open the official fact sheets.
- **Nimiarkisto, Kotimaisten kielten keskus (Kotus), Finland.** The [Names Archive](https://en.kotus.fi/corpora-and-other-material/the-names-archive/) records geographic names collected in the field. The metadata was accessed through [Aalto University’s linked open data service](https://ldf.fi/kotus-names-archive/sparql), using place classes for islands, groups and islets. Each record links to the original archive entry. The notes use only the [licensed database metadata](https://nimiarkisto.fi/wiki/Nimiarkisto%3ATietosuojak%C3%A4yt%C3%A4nt%C3%B6). No survey maps, scans or private contributor information are included. A source page can require registration to view images.
- **© State of Queensland, Department of Natural Resources and Mines, Manufacturing and Regional and Rural Development, 2026.** The [open Queensland Place Names Gazetteer](https://www.data.qld.gov.au/dataset/place-names-gazetteer-queensland/resource/82c23453-00d4-4979-b44d-5690c1717913) supplies [name origins and historical evidence](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Basemaps/FoundationData/FeatureServer/4). Individual accounts were rewritten in English from specific gazetteer reference numbers. Possibilities and uncertain attributions are identified as such.

## Matching and limitations

The starting list is frozen in the development snapshot `raw/deep/coverage.csv`. Article joins require the exact Wikidata identifier from a pre-existing island sitelink. Of the 648 article matches, 263 have a compatible independent primary coordinate within 5 km. The other 385 have no primary coordinate and depend on the identifier and island-related text. The selector checks topic terms in the article and excludes generic location and administrative material where possible. It can still miss a useful passage or misclassify language, especially where a settlement, a protected site and an island have the same name. The collection is selective and does not exhaust all pages in every language.

Documentary records require a normalized matching name or a known alias and coordinates. The maximum separation is 450 m for Norway, 420 m for Finnish field points, 710 m for approximate Finnish map squares and 950 m for Queensland. Nearby competing matches are rejected. The distances refer to representative coordinates. The Finnish map-square entries explicitly identify their uncertainty. The checks cannot eliminate every same-name ambiguity in a dense archipelago.

## Rebuild

Use Python 3.12 with `mwparserfromhell` 0.7.3. The development cache contains the downloaded Wikipedia responses, matching Finnish field records, the extracted Norwegian records and the Australian source data. The downloader honors an edition-freeze marker at `raw/deep_text/pause.txt`. Removing that marker starts a new collection and can change revision dates and coverage.

```powershell
python -X utf8 tools/deep_text_finland.py
python -X utf8 tools/deep_text_norway.py
python -X utf8 tools/deep_text_pacific.py
python -X utf8 tools/deep_text_scan.py
python -X utf8 tools/deep_text_build.py --draft
```

Use the build script without `--draft` to publish a newly reviewed edition. The build checks SQLite integrity, eligibility in the frozen coverage list, disjoint keys, source links and revision numbers before replacing the output file. Published file SHA-256 is `2f606afadd463998851a426ba7203f9531ec52e471a71c2e66c63f5054e1aae0`.
