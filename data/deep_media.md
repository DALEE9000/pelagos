# Island photographs and nearby scenes

The 27 December 2026 supplement adds 2,096 distinct photographs across 101 nonempty territory labels. The collection includes 801 named or explicitly depicted subjects, 1,293 nearby views or local references and two wildlife observations. Coverage is uneven. Among these records, 1,283 are in the United Kingdom, where the Geograph project has extensive coastal coverage.

The search started with 109,436 records labeled “Administrative location only” or “Regional context only” in the preserved coverage report. Of these, 1,326 already had illustrations, leaving 108,110 eligible places. The importer excludes those original illustrations and rejects duplicate file IDs. The reference locations follow the [gazetteer](names.md) and [shoreline inventory](geo.md).

## Reading the evidence

* A **named subject** has a [Commons subject coordinate](https://commons.wikimedia.org/wiki/Commons:Geocoding) within 850 m of the pin and a filename that includes the place name or one of its local aliases. Individual names can have several spellings.
* A **depicted subject** has a matching filename and an explicit [depicts statement](https://www.wikidata.org/wiki/Property:P180) on Commons. These files were checked against nearby coordinates or individually reviewed for named places. The importer examined additional local-language links through [QLever](https://qlever.dev/wikimedia-commons/). Wikidata identifiers are [CC0](https://www.wikidata.org/wiki/Wikidata:Licensing).
* A **local reference** mentions the place in its file metadata. The photograph can look out to sea or toward another island. Camera locations use a shorter search radius of 500 m.
* A **nearby scene** shows local scenery and may omit the island itself. This category requires a subject geotag within 380 m or a camera geotag within 255 m. A scene without a name match is excluded if another island pin is more than 25 m closer.
* A **wildlife record** shows an animal. The importer checks the subject coordinate against the complete mapped coastline. The two selected iNaturalist images are Veronica’s anole in Ecuador and [a land crab](https://zoolstud.sinica.edu.tw/issue2.php?Vol=62&no=10) in French Polynesia. Both were shared on Commons. An observation does not establish a resident population.

The scan used the [Commons geographic tag dump](https://dumps.wikimedia.org/commonswiki/latest/commonswiki-latest-geo_tags.sql.gz) described in [the earlier geographic photo index](local_media.md). It found nearby candidates at 11,298 eligible pins, retaining up to 25 tags of each kind at each location. The importer ranked the closest candidates, preferred subject coordinates, then rechecked the selected coordinates and permissions against the Commons API. Antarctic, high-latitude and Pacific pins use the same spherical-distance calculation as other locations.

These associations are mostly automated. Place names can repeat, a camera can be on a moving vessel, and reported coordinates have varying precision. Distances are approximate pin-to-tag measurements. They do not measure the distance to the coast or establish that the island appears in the frame.

## Attribution and reuse

Each file retains its own terms and original credit. The snapshot includes [CC BY](https://creativecommons.org/licenses/by/4.0/), [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) and public-domain files. The exact version, any jurisdiction and an attribution link appear on each record. Public-domain rows link to the file page giving the basis for that status. The importer checks [machine-readable Commons metadata](https://commons.wikimedia.org/wiki/Commons:Machine-readable_data), requires a contributor, and excludes listed restrictions and noncommercial or no-derivatives terms. Confirm current terms and contributor details on the linked page before republishing a photograph.

The collection includes 1,817 CC BY-SA files, 225 CC BY files, 27 CC0 files and 27 public-domain files. The 50 cached JPEGs are unmodified thumbnails returned by Wikimedia. The other 2,046 require an internet connection. Geograph images use licensed Commons copies.

Two locally cached examples are [Veronica’s anole](https://commons.wikimedia.org/wiki/Special:Redirect/page/200792283) by Michael Bakker Paiva and [Tuerkayana latens](https://commons.wikimedia.org/wiki/Special:Redirect/page/202220118) by Mike Burnett, both under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Data and checks

Join `deep_media.sqlite` table `media` to the factbook by `key`. The credit fields match [the prior schema](local_media.md). The `relation` distinguishes `subject`, `vicinity` and `wildlife`. The `distance_m` field is rounded to metres when the match uses coordinates. It is empty for the separate depicts lookup. The `shape` field records the island used for wildlife containment. The geographic tags and detailed evidence remain separate from the atlas pin.

Run the following commands with the original geographic tag dump, the baseline factbook and coverage export in `raw/deep/`, the previous [local-language matching data](local_text.md), and the previous photography caches. Python requires Pillow, NumPy and Shapely. Set `PELAGOS_CONTACT` for Wikimedia metadata refreshes. Third-party source updates or service limits may change a future build.

```powershell
python tools/deep_media_geo.py
python tools/deep_media_items.py
python tools/deep_media_fetch.py --round 1
python tools/deep_media_fetch.py --items
python tools/deep_media_fetch.py --round 2 --cutoff 385 --limit 2600
python tools/deep_media_build.py --stage
python tools/deep_media_cache.py --stage --limit 50
python tools/deep_media_build.py
python tools/deep_media_verify.py
```

The verifier checks eligibility, credits, file uniqueness, location types, direct filename matches, wildlife containment and all cached JPEGs. It uses the cached responses for the online files.
