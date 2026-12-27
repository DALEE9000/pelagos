# Island accounts in 18 languages

These notes supplement the [English reference collection](book_text.md). Each of the 159,297 selected atlas keys has one linked page. No key appears in both collections or both tables of this supplement. A key can represent an individual island, a group or a separately named map feature. Counts therefore describe atlas records.

| Material | Records | With selected facts in English |
| --- | ---: | ---: |
| Source-language accounts | 9,039 | 2,682 |
| Geographic notes with additional detail | 53,261 | 52,542 |
| Administrative location alone | 96,997 | 96,997 |
| All geographic notes | 150,258 | 149,539 |

Among the accounts, 3,214 have a separate history or naming passage, 2,852 describe residents or settlement, 1,398 discuss livelihoods or economic activity and 2,921 cover nature. These topics can overlap. An empty field means that software found no suitable extract. It says nothing about whether an island has residents, commercial activity or a recorded history.

## How to read the material

Each page reflects a **1 November 2023 snapshot** and may describe much older observations. Administrative names, boundaries and census figures can be out of date. A record of habitation refers to the source account. Use the linked article, its contributor history and its underlying references for further research.

The two tables in `local_text.sqlite` serve different purposes.

- `local_articles` has longer descriptions or topical excerpts. Its score starts at 20 and rewards length and distinct topics. A shorter account can qualify through a concrete event, an occupation, a dated population or a description of the landscape.
- `local_stubs` contains condensed source notes. A score of 1 denotes administrative placement alone. Higher scores reflect additional content such as the name of a lake, a measured span, a terrain description, surrounding vegetation or other details in short articles. These scores rank available detail. They do not measure accuracy.

Many Swedish and Cebuano entries come from standard geographic templates. The [Lsjbot project](https://sv.wikipedia.org/wiki/Anv%C3%A4ndare:Lsjbot) describes the automation behind much of this material. Some notes repeat gazetteer or map data. A repeated name or location is not independent confirmation. Descriptions of nearby land cover refer to the surrounding area. Density and rainfall estimates from generic regional templates are excluded. A text extractor may omit figures originally rendered by templates, so only legible quantities are used for English adaptations.

## Credits and license

Adapted from **Wikipedia contributors** in each article's language. Every record includes `lang`, the source `title`, its `url` and the contributor `history_url` based on the source page ID. The `sources` table links each language archive and the associated metadata. Live articles may have moved or changed.

The source is the [Wikimedia Wikipedia dataset](https://huggingface.co/datasets/wikimedia/wikipedia/tree/b04c8d1ceb2f5cd4588862100d08de323dccfbaa) at revision `b04c8d1ceb2f5cd4588862100d08de323dccfbaa`. The [dataset card](https://huggingface.co/datasets/wikimedia/wikipedia/blob/b04c8d1ceb2f5cd4588862100d08de323dccfbaa/README.md) identifies the original license. The excerpts and English adaptations in this collection are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) in accordance with [Wikimedia's reuse terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_content) and the [earlier license's adaptation clause](https://creativecommons.org/licenses/by-sa/3.0/legalcode.en#s4b).

Changes include selecting, condensing and grouping source passages, normalizing punctuation and formatting, pruning incomplete sentences and translating selected factual clauses through language-specific rules. English text is selective. It can omit most of an article. Keep the source article link, contributor attribution and changes notice with reused material and apply the same license to adaptations.

| Source language | Accounts | Geographic notes |
| --- | ---: | ---: |
| Arabic | 30 | 11 |
| Cebuano | 0 | 117,433 |
| Danish | 79 | 6 |
| Finnish | 767 | 168 |
| French | 1,093 | 1,341 |
| German | 2,501 | 157 |
| Greek | 344 | 34 |
| Croatian | 54 | 223 |
| Indonesian | 699 | 317 |
| Japanese | 482 | 47 |
| Korean | 57 | 4 |
| Norwegian Nynorsk | 356 | 22 |
| Norwegian Bokmål | 270 | 44 |
| Portuguese | 118 | 10 |
| Russian | 657 | 57 |
| Spanish | 650 | 14 |
| Swedish | 598 | 30,332 |
| Chinese | 284 | 38 |

## Matching and checks

The build screened 220,060 candidate language pages for 166,563 distinct keys from the original atlas records without English accounts. Stable page identifiers connect each text snapshot to [Wikimedia database dumps](https://dumps.wikimedia.org/) downloaded in December 2026. The later geographic metadata can differ from the 2023 text. The software reads page properties and [primary Earth coordinates](https://www.mediawiki.org/wiki/Extension:GeoData/geo_tags_table) as compressed text, without executing SQL from the dumps. The source table preserves the metadata files' SHA-256 digests.

| Matching evidence | Accounts | Geographic notes |
| --- | ---: | ---: |
| Wikidata and compatible coordinates | 6,380 | 103,640 |
| Wikidata without a primary coordinate | 1,333 | 742 |
| Name or alias plus nearby coordinates | 1,326 | 45,876 |

Name matching normalizes accents and punctuation and rejects contradictory identifiers or ambiguous near ties. Name-only joins require coordinates within 1.25 km of a gazetteer point or 450 m of a map shape's representative point, with allowance for larger mapped islands up to 12 km. Existing Wikidata matches permit more distance for large islands and archipelagos. Each `method` and `offset_km` records this evidence. Islands sharing a name with a settlement, overlapping groups, later page moves and inaccurate source coordinates can still cause erroneous matches.

## Rebuild

Use Python 3.12 with PyArrow available to the matching script. The default initial download covers twelve languages. Repeat the first two commands with language arguments `ru ar fr`, then `es pt de`, after each batch is matched and checked. The downloader checks archive sizes and SHA-256 digests and limits simultaneous local archive storage. Completed language matches persist in `raw/local_text/matches.sqlite`. Verified Parquet shards can then be discarded. An exact historical rebuild requires the cached metadata tables and the same original eligible-key list.

```powershell
python -X utf8 tools/local_text_fetch.py
python -X utf8 tools/local_text_match.py
python -X utf8 tools/local_text_build.py
python -X utf8 tools/local_text_verify.py
```

The verifier checks SQLite integrity, key overlap, language provenance, page identity, contributor links, join evidence and common formatting errors. Software checks and human spot checks cannot certify every claim or translation.
