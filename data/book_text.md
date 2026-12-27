# Island reference passages

The text database links 12,644 gazetteer features and 214 additional named USGS shapes to 12,654 distinct English Wikipedia articles. Some place names and mapped shapes have separate entries referring to the same article. An article can describe a group of islands or a community with the same name as the island.

| Available content | Gazetteer entries | Shape entries |
| --- | ---: | ---: |
| Introduction | 12,644 | 214 |
| History or origin of the name | 4,772 | 87 |
| People or settlement | 2,978 | 51 |
| Livelihoods or industry | 1,956 | 42 |
| Geology, ecology or conservation | 3,815 | 84 |

These are source excerpts selected by software from a **1 November 2023 snapshot**. Dates, population estimates and local conditions reflect the original material and may be outdated. The selection favors concise, independently readable passages. Some source articles provide just one useful sentence. An empty field means the selector did not find a suitable passage. It supplies no evidence about whether people live or work on an island.

## Credits and reuse

The excerpts are adapted from articles by **English Wikipedia contributors**. See each row's `title`, `url` and `history_url` for the credited article and contributor history. The source text comes from [Wikimedia's English Wikipedia collection, 20231101.en](https://huggingface.co/datasets/wikimedia/wikipedia/tree/b04c8d1ceb2f5cd4588862100d08de323dccfbaa/20231101.en). The collection was distributed as cleaned plain text. The [dataset card](https://huggingface.co/datasets/wikimedia/wikipedia) lists CC BY-SA 3.0 and GFDL. These selected, edited passages are shared under [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/). See also [Wikimedia's terms for reuse](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_content) and [the earlier license's adaptation clause](https://creativecommons.org/licenses/by-sa/3.0/legalcode.en#s4b). No endorsement is implied.

Edits include sentence selection, grouping by subject, trimming fragments and omitted measurement clauses, normalizing typography, and occasionally restoring an omitted subject from the article title or clarifying an island pronoun. The original article may have been edited or moved since collection. This export provides page IDs and snapshot dates, without exact revision IDs. Attribute all reused extracts with the supplied article title and URL, contributor history, snapshot date, changes and license link. The prose license applies to these passages. Other atlas datasets have their own credits.

## Matching and limitations

* The scan checked 6,407,814 English pages across 41 Parquet files. It compared article links and name variants in [the gazetteer](names.md) with source titles and georeferenced aliases.
* [Wikimedia's English-language geographic tag dump](https://dumps.wikimedia.org/enwiki/latest/) supplied 1,261,757 primary Earth coordinates, matched by stable page ID. This December 2026 geographic snapshot postdates the article text. Its compressed archive SHA-256 was `ba5f8af9e0c6ca8756d6d7a866a6f0de5770abda97d94b1ee01c430907e78f8a`. Only geographic fields were read from the SQL file.
* 10,958 gazetteer records matched a direct article title and coordinates, and 618 matched a name variant and coordinates. Another 1,068 used a unique explicit link with an island-related introduction where no geographic tag was available. Direct links allow greater pin separation for large islands and groups. Alias matches require tighter geographic agreement. The `method` and `offset_km` fields record the basis of each association.
* The 214 other profiles use named shapes with no assigned gazetteer point. In 197 matches the article point lies inside a compatible named polygon. Another 17 points have a matching label and sit very near the shoreline. Every link is an inference. Names that recur across a region, islands sharing names with settlements and groups with overlapping footprints can still cause mistakes.
* The passage selector weighs article headings, mentions of the island, subject terms and dates. It appends up to two consecutive sentences in the same paragraph where the topic continues. Filters suppress malformed templates, repeated passages, animal counts in the human-population field and potentially obsolete visitor instructions. Automatic selection and matching can miss relevant material or preserve an error in the source. Follow the article and its references to investigate further.

## Rebuild and check

The offline verifier requires Python and the distributed atlas databases. It checks links, coordinate status, subject filters, geographic joins, duplicate passages, and source page titles when the original caches are present.

```powershell
python tools/book_text_verify.py
```

The rebuild uses Python 3.12, PyArrow and the [geometry build dependencies](geo.md) under `raw/geo/lib`. The checksummed Wikipedia shards need about 11.6 GB, plus space for local indexes. These development caches are excluded from the portable atlas. Stop the server before replacing the active database.

```powershell
python -m pip install --target raw/book_text/lib pyarrow==27.0.0
python tools/book_text_fetch.py
python tools/book_text_scan.py
python tools/book_text_extra.py
python tools/book_text_match.py
python tools/book_text.py
python tools/book_text_publish.py
python tools/book_text_verify.py
```

The fetcher verifies each compressed shard against the repository's SHA-256 metadata. The scans cache progress by shard under `raw/book_text/`. Rebuild those caches when the underlying gazetteer or Wikipedia source changes. The geographic tag URL is a rolling export, so exact match counts may change on future rebuilds.
