# Island photographs

The media index links 10,440 gazetteer records to 10,085 distinct [Wikimedia Commons](https://commons.wikimedia.org/) files across 209 nonempty territory codes. A local cache of 367 photographs serves 375 records. The other 10,065 records load their images online. The island and territory labels follow the [gazetteer](names.md). A record can refer to a reef, an archipelago or an inland island. Some files show a related place, habitat or regional satellite view. Most matches are automated. A photo cannot establish whether a feature still exists or who controls it.

## Attribution

Individual images retain their own terms. The file page identifies the image, its contributors, license and source history. The database stores the requested attribution text where available, falling back to the Commons artist field, with the license name and web address. For public domain entries, the license link leads to the file page explaining the basis for that status. Before reusing an image independently, review the linked page for the current terms and any additional credits.

The local thumbnails are unmodified files returned by the Commons image service. Their filenames preserve the Commons page ID. For example, [200892296.jpg](../public/book-media/200892296.jpg) is [Aerial image of Île Vierge (view from the south)](https://commons.wikimedia.org/wiki/Special:Redirect/page/200892296) by Carsten Steger, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The database contains the individual credits for cached and linked files. Remote images require an internet connection. Commons can rename or withdraw a file at any time.

## Matching and quality checks

| Association | Records |
| --- | ---: |
| [Wikidata image statement, P18](https://www.wikidata.org/wiki/Property:P18) | 8,603 |
| [English Wikipedia PageImages](https://www.mediawiki.org/wiki/Extension:PageImages) | 1,465 |
| [Commons depicts statement, P180](https://www.wikidata.org/wiki/Property:P180), via [QLever](https://qlever.dev/wikimedia-commons/) | 370 |
| Additional photographs selected for field notes | 2 |

The importer uses [Commons machine-readable metadata](https://commons.wikimedia.org/wiki/Commons:Machine-readable_data) and limits the index to files declaring CC BY, CC BY-SA, CC0 or public domain. It omits files with missing or ambiguous credits, listed restrictions or other license terms. It checks dimensions, filename and category signals to favor photographs over maps and diagrams. PNG files require evidence of a photographic or remote-sensing source. For secondary matches from PageImages or P180, the file metadata must also contain a distinctive word from the island or article title. Files associated with more than five gazetteer records are dropped.

The local selection prioritizes landscape views, a mix of territories, islands under 500 km² and places with linked articles. The verifier checks source associations and credit fields, decodes every cached JPEG and PNG, and compares the offline folder with the index. Remote links come from the API and are not all fetched during verification.

All 12 dispatches have cached illustrations. The additional selections are a [1973 aerial view of Motuora Island](https://commons.wikimedia.org/wiki/File:Motuora_Island,_Hauraki_Gulf.jpg) by Whites Aviation Ltd, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and [pigeon guillemots on Buldir Island](https://commons.wikimedia.org/wiki/File:Pigeon_Guillemots_on_Buldir_Island_(31823010042).jpg) by USFWSAlaska, public domain. Cousin Island's shoreline record `g120013` uses the image from the Seychelles gazetteer entry `n241364` for its field note. Its map position and geometry remain unchanged.

## Database and rebuild

Join `media.gid` in `book_media.sqlite` to `names.id` in `names2.sqlite`. The `image` field is a local path or HTTPS thumbnail. `file`, `artist`, `credit`, `creditUrl`, `license` and `licenseUrl` identify a work and its attribution. `thumb` and `original` are the two upstream image URLs. The `width` and `height` are original file dimensions. `retrieved` dates the file metadata, and `shared` counts associations to this same Commons file.

The Python importer caches batch results under `raw/book_media/`. The public services evolve and subsequent builds can differ. Use the project root and the generated gazetteer and geometry files. Set `PELAGOS_CONTACT` to the operator's URL or email address when refreshing Wikimedia metadata. The local cache and verification steps use Pillow.

```powershell
python tools/book_media_depicts.py
python tools/book_media_fetch.py direct wiki extra wiki_retry retry depicted png
python tools/book_media_build.py
python tools/book_media_cache.py --limit 355
python tools/book_media_build.py
python tools/book_media_dispatch.py
python tools/book_media_verify.py
```
