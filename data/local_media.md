# Photographs from island coordinates and local editions

The companion media index adds 2,845 distinct photographs to previously unillustrated named places across 156 territory labels. Of these places, 2,384 lack an article in the atlas’s English text index. Every new record has its own Commons page ID and place key. The importer excludes files from the [original photo index](book_media.md) and the curated atlas. The offline selection contains 100 unmodified Wikimedia thumbnails. The remaining 2,745 photographs load online from Commons.

## What a match means

| Evidence | Records | Interpretation |
| --- | ---: | --- |
| [Commons subject location](https://commons.wikimedia.org/wiki/Commons:Geocoding) | 657 | The coordinates assigned to the subject fall inside the mapped island. A photograph can include several islands. |
| [Commons camera location](https://commons.wikimedia.org/wiki/Commons:Geocoding) | 593 | The photographer’s recorded position falls inside the island. The scene can look out to sea or toward neighboring land. |
| [Wikipedia PageImages](https://www.mediawiki.org/wiki/Extension:PageImages) | 1,595 | An article from one of 23 language editions associates the file with the place. A landmark, habitat, historic scene or regional image can represent the island. |

The geographic search examined 49,804,496 Earth camera and subject records from the [Commons geographic tag dump](https://dumps.wikimedia.org/commonswiki/latest/commonswiki-latest-geo_tags.sql.gz). It tested 72,289 previously unillustrated [island boundaries](geo.md) from 0.002 to 500 km². A deterministic sample of candidates inside each bounding box was tested against the full coastline geometry. An additional margin excluded points estimated to be within 4 m of the shore for subjects or 12 m for cameras. The search yielded candidates on 3,839 islands. The final importer checks the coordinate type and position again against Commons and skips distant satellite scenes in this geographic pass. It considers up to three files per island. The compressed source had SHA-256 digest `c8445922307e1aec82bec8dc15bf09ec42f29d102a5f0f62c863d37e2d787af0`.

The article search uses [Wikimedia database exports](https://dumps.wikimedia.org/), specifically the free page-image property, and [Wikidata identifiers and sitelinks](https://www.wikidata.org/wiki/Wikidata:Licensing) under CC0. Islands without a linked identifier can qualify through a local-language article matched by place name and nearby coordinates. Matching requires a name signal in the file’s title or metadata. If several candidate records share a file, the importer accepts a single direct gazetteer match only when they all resolve to the same Wikidata item. Otherwise it drops the file.

These are automated associations. Shorelines change over time. Rounded coordinates, neighboring rocks, reused place names and galleries can lead to mistakes. The map pin, camera and subject can occupy different spots. The optional caption is a shortened file title in its original language. The linked source supplies context and can be revised or withdrawn.

## Credits and licenses

Each photograph retains its own terms. The importer uses the [machine-readable Commons file metadata](https://commons.wikimedia.org/wiki/Commons:Machine-readable_data). It requires an attribution or artist, image dimensions, an original URL, a thumbnail URL and a license or public-domain basis. It excludes files with listed restrictions, missing attribution or unsupported terms. Filename and category checks suppress maps, logos, diagrams and other unsuitable subjects.

The 27 December 2026 snapshot includes 477 files under [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/), 2,024 under [Creative Commons Attribution–ShareAlike](https://creativecommons.org/licenses/by-sa/4.0/) and 97 under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The individual license link identifies the version and any jurisdiction. A further 247 public-domain entries link to the file page for the basis of that status. Consult the current file page before reuse.

For example, the cached [aerial view of western Norderney](../public/local-media/155702578.jpg) is by Carsten Steger, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The [Commons file page](https://commons.wikimedia.org/wiki/Special:Redirect/page/155702578) provides its full source history.

Join `local_media.sqlite` table `media` on `key` to the factbook. A key beginning with `n` uses the [gazetteer identifier](names.md), which can be negative. A `g` prefix denotes a shoreline record. Original file titles, contributor names and attribution appear in `file`, `artist` and `credit`. The `creditUrl` field links to the full file history. The `license` and `licenseUrl` fields hold the individual terms. `image` provides a local path or online thumbnail. `thumb` and `original` retain the original Wikimedia URLs. `retrieved` dates the metadata. `evidence`, `evidenceUrl` and `lang` explain article matches. Geographic matches store `shape`, `geotag`, `tagLat` and `tagLon` for independent verification.

## Rebuilding

Use the generated gazetteer, shoreline geometry, links, factbook, original photo index, local-language page matches and Wikidata sitelinks. Python requires Pillow and the geospatial dependencies in [the geometry notes](geo.md). Set `PELAGOS_CONTACT` to the operator’s contact address when refreshing remote metadata. The importer caches responses under `raw/local_media/` and uses paced batches. Results may vary with the upstream snapshots.

```powershell
python tools/local_media_geo.py
python tools/local_media_props.py de nl et pl es it pt tr fr --combine
python tools/local_media_fetch.py geo articles --through 3
python tools/local_media_build.py --stage
python tools/local_media_cache.py --stage --limit 100
python tools/local_media_build.py
python tools/local_media_verify.py
```

The verifier retests containment against the full island polygons, checks attribution fields and file links, rejects duplicate files and old associations, and decodes all cached thumbnails. If the development cache is present, it also compares each credit to its stored API response. Remote files are not downloaded during verification.
