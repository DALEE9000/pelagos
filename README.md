# Pelagos

[Open Pelagos](https://projects.thealphabetagency.com/pelagos/) · [Latest finds](https://projects.thealphabetagency.com/pelagos/#factbook/fieldwork) · [Sources and coverage](data/expedition.md)

Explore islands from orbit to the waterline. Spin the globe to look for a reef, open the Factbook to read local accounts, or trace a name back to a historical chart. In **Layers**, turn on **National borders** for land boundaries. Dashed lines show disputed or indefinite boundaries. Your browser remembers this setting.

**Ocean** opens by default with 400,487 records, including 151,946 named entries. Choose **Layers → Location confidence** to explore the follow-up review. **Only** beside a confidence level opens that collection across all geographic settings. **Reset** restores ocean exploration. [Review methods](data/location-review.md) · [All 1,735 follow-up decisions](https://projects.thealphabetagency.com/pelagos/data/confidence-review.csv) · [Full location ledger](https://projects.thealphabetagency.com/pelagos/data/location-review.csv)

## Public site

GitHub Pages publishes this repository from the root of `main`. A push to `main` updates the same live address after the Pages deployment completes. The [Alphabet Agency portfolio](https://projects.thealphabetagency.com/) links to that address. There is no separate portfolio update for changes inside Pelagos.

The site uses `index.html`, `public/` and `catalog/`. A local preview is available with `python tools/preview_site.py` at [the preview address](http://127.0.0.1:8775/pelagos/). No Python runs on the hosted site. The map worker fetches regional blocks, decodes compressed coordinates and searches subject indexes as needed. Hosted downloads contain display geometry. Use the desktop edition to export the original full-resolution survey geometries.

Commit any frontend edits directly. When updating the source data, regenerate the web data before pushing. With the matching desktop databases, preserved baseline and processed files in place, `tools/pages_export.py` builds base profiles and `tools/pages_index.py` builds spatial indexes beneath `raw/deep/web/`. Refresh those files in `catalog/` and then run `python tools/pages_finish.py` to write supplemental profiles, search and opening collections. The exporter reuses existing profile blocks. Use a fresh export directory after baseline changes. Rebuild the [location review](data/location-review.md) after the original indexes. Run `python tests/review.py`. Verify the preview with `node tests/layers.cjs` and `node tests/hosted.cjs` using Playwright and Chrome. The generated web files are versioned. Local databases and downloaded source archives are excluded from normal pushes.

## Desktop edition

The following instructions apply to the complete desktop download with SQLite databases. The web repository includes the deployed reader and build code. Its static preview does not require those databases.

## Start exploring

On Windows, double-click **Start Pelagos.cmd**. In a terminal with Python 3.10 or later, run `python server.py --open`. The local atlas uses [127.0.0.1 on port 8770](http://127.0.0.1:8770/). Keep the server running while you explore. Ctrl+C stops a server launched in your terminal.

The standard Python installation needs SQLite with FTS5 and RTree. The Windows build was tested with Python 3.12 and Chrome. No API key, account or package installation is needed to explore. Bookmarks and progress are kept in local browser storage for this address. Another browser, port, or device has its own journal.

- Drag to spin the world. Zoom with the wheel, pinch, or **+** and **−**. Select a pin or an outline. **Explore** zooms to its shoreline. Use **Factbook** on the card to open a reading view with images, sources, local features and research.
- Try the card arrows to turn through short field notes. **Across the planet** finds the individual island pin closest to the opposite point on Earth. Card identifiers such as **P041475** (Nap-to) work in the globe search. Numbers are stable within this edition.
- Press **/** to search a name, alternate spelling, numeric shape ID or signed latitude and longitude. Try **Pora Pora**, **#343124**, and **−48.8767, −123.3933**.
- The [Factbook](https://projects.thealphabetagency.com/pelagos/#factbook) searches subjects, aliases, names and territories. Try **pearl diving**, **copra**, **beekeeping** or **shipwrecks**. Choose **All named** for records without a published account. **Deep dives** requires history, people, livelihoods and nature. Open [New Hanover](https://projects.thealphabetagency.com/pelagos/#read/n2089695) to explore a survey of food gardens and browse 56 local settlement records.
- Start with [Latest finds](https://projects.thealphabetagency.com/pelagos/#factbook/fieldwork). Use **New sources** for censuses, map features, name registers, new photos and individual source languages. Try [Hopen](https://projects.thealphabetagency.com/pelagos/#read/n9063605) for a trapping cabin, a fox trap and a blubber furnace, [Hithadhoo](https://projects.thealphabetagency.com/pelagos/#read/n1282257) for an employment profile, or [Pulau Sanane](https://projects.thealphabetagency.com/pelagos/#read/n1902979) for an Indonesian account of fishing. **Satellite view** shows imagery centered on the pin. The circle marks the reference location.
- Open **Factbook → Island index** to browse the survey polygons by geographic zone, size, and name availability. The four area bands meet at one hectare, one square kilometre and 100 square kilometres. Use the page number to jump to a specific page.
- Try **R** for a surprise, save a discovery with the bookmark, or open the rank badge for five three-stop missions. A first visit earns 10 XP. A completed mission adds 20 XP.
- In the expanded profile, **Download shoreline** exports the full mapped geometry in GeoJSON when available. The map uses simplified outlines to keep interactions fast.
- The globe, local photographs, text, search and coastline overlays work offline. Most photos and external links require a connection. The browser requests online photographs from Wikimedia Commons and satellite close-ups from Esri World Imagery. A shared link works where the same atlas is running.

## Fieldwork archive

The [supplement](data/expedition.md) revisits all 109,436 priority records. [Download the coverage ledger](https://projects.thealphabetagency.com/pelagos/data/fieldwork.csv) for a direct link to every entry. It adds 31,718 island or provisional matches and 16,558 entries with nearby evidence only. There were no additional matches for 61,160 entries. An archival name, a mapped building and a nearby photograph provide different kinds of information. Use the source filters to explore them individually.

## Original inventory before location review

The following table records the source inventory. [Current counts by category](data/location-review.md) account for redirects and corrections.

| Inventory | Count | Scope |
| --- | ---: | --- |
| USGS Global Islands v3 | 369,396 | All three island size classes in the archive, excluding continents |
| Under one hectare | 161,778 | A subset of mapped shapes, including some very small fragments |
| Gazetteer | 216,168 | GeoNames and Wikidata points, including inland islands, atolls, groups and island sections |
| Spatial links | 60,134 | Conservative one-to-one matches between gazetteer and survey records |
| Named outlines | 78,464 | Mapped features carrying a source name or a matched place name |
| Named entries | 234,497 | All source names after crosswalk and editorial overrides, excluding nine ocean sights |
| Stories and profiles | 27,015 | Includes 27,006 named records plus nine ocean sights |
| New geographic notes | 150,099 | Includes 96,838 short administrative placements. Notes alone do not qualify for Stories |
| Local archives | 3,009 | Heritage and census evidence on 2,576 named and 433 unnamed features |
| New census counts | 236 | Dated island-level figures for Ireland and the Maldives |
| Habitation classifications | 13,743 | Inhabited or uninhabited in the 2025 Indonesian register |
| Provisional outlines | 36,542 | Additional OpenStreetMap matches in Finland, Norway and Sweden, including inland islands |
| Earlier mapped land use | 16,361 | Geographically matched features from Finland, Norway and Indonesia |
| Editor’s picks | 74 | The original 62 expedition landmarks plus 12 new researched accounts |
| Illustrated entries | 15,532 | Includes 579 entries with local images and some shared or regional images |
| Deep dives | 926 | Four subject areas present, including 730 with imagery |
| Local places | 900,390 | Named GeoNames records falling inside 11,043 mapped shorelines |

These counts overlap. A survey feature can be an island, part of a delta, an islet on an atoll or a mapping artifact. The same physical place may have more than one record. The survey starts with 2014 satellite imagery at 30 m resolution. Tides, shifting shores, ice, recent eruptions, and unrecorded islets make a complete count of all existing islands impossible from this snapshot. Use official charts for navigation.

The polygon index keeps every source ID. A position is an approximate reference point. A zero reported for an unknown GeoNames population is treated as missing. A dated Wikidata population can be zero. Only 1,362 records have dated population statements, before screening. The app suppresses three questionable population figures and negative point elevations. Territory GDP, income and population describe the named economy as a whole. The atlas makes no determination of sovereignty. Shared or contested zones are separately labelled where the source distinguishes them.

For the details and data licenses see [islands and tectonic plates](data/geo.md), [places, territories and marine regions](data/names.md), and [photography](data/photos.json). **Map & sources** and each expanded profile provide links. The surface texture is NASA’s [Blue Marble Next Generation](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/) with bathymetry, July 2004, resampled to 8192 × 4096. Globe lighting is simulated. [World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9) has different acquisition dates and resolution by region. Manrope and IBM Plex Mono licenses are in `public/fonts`.

## How the data join works

The [regional source guide](data/regional.md) and the desktop coverage ledger account for every one of the 221,378 records that lacked a story in the previous edition. Browse the [remaining gaps](https://projects.thealphabetagency.com/pelagos/#factbook/gaps). A nearby port describes the surrounding region. A cabin or a historical site does not establish current residence.

Read the [Factbook methods](data/factbook.md), [article selection notes](data/book_text.md), [image credits and selection](data/book_media.md) and [local and national data](data/book_sites.md). Selected encyclopedia and travel passages are adaptations shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Follow each entry for its contributors, article and photo license.

The app reads SQLite databases from `data/` and only serves web assets from `public/`. The main files are `geo.sqlite`, `names2.sqlite`, `links2.sqlite`, `seas.sqlite` and `context.sqlite`. The first three store survey metadata and gzip-compressed GeoJSON, searchable names and territories, and a crosswalk plus a multiscale RTree.

The crosswalk compares normalized names and checks locations against polygons, using simplified outlines for very large islands. It skips group, atoll and partial-island names. It rejects conflicting single-zone country codes. Of the matches, 30,172 pass the name and interior checks, 3,686 have matching names close to the shoreline, and 26,276 represent a single point in an otherwise unnamed outline. The last two categories are provisional. There are separate editorial links for four profiles. Unlinked gazetteer entries retain their coordinates. The number of pins shown on a crowded screen is limited. The paginated index reaches every mapped feature even if a pin overlaps another.

The distance index uses a spherical Earth with mean radius 6,371.009 km. The nearest reference settlement comes from [GeoNames cities500](https://download.geonames.org/export/dump/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which lists towns above 500 people and administrative seats down to PPLA4. Its 238,033 points leave out many smaller communities. The airport comparison uses 4,139 airports marked for scheduled service in [OurAirports](https://ourairports.com/data/) public-domain data. Straight-line distances say nothing about routes, landing rights or access. Nearby-island bearings and distances refer to pins, so they can differ from coast-to-coast readings.

## Development and reproducibility

Run `python tests/atlas_test.py` and `python tests/book_test.py` for integrated checks. The layer-specific checks are `python tools/names_verify.py` and `python tools/geo_verify.py --every`. For browser regression checks, install Playwright under `raw/atlas` with `npm install --prefix raw/atlas playwright`, use a local Chrome installation, start the server, and run `node tests/preview.cjs`, `node tests/offline.cjs`, `node tests/cards.cjs` and `node tests/factbook.cjs`. Screenshots are written under `tests/screens/`.

The read-only API includes `/api/atlas`, `/api/search?q=Rapa%20Nui`, `/api/place?id=bora-bora`, `/api/geometry?id=g282397`, `/api/view?west=175&east=-175&south=-21&north=-15&zoom=10`, `/api/zones`, `/api/index?zone=PYF&size=tiny&named=no&sort=remote&page=1`, and `/api/random`. Use `g` plus the USGS shape ID or `n` plus the gazetteer ID. A negative gazetteer ID denotes a Wikidata-only record.

For a data refresh, stop the server first. Rebuild the two main source databases using the linked data notes, setting the enriched gazetteer output to `data/names2.sqlite`. Then run `python tools/link.py --names names2 --output links2`, `python tools/names_seas.py`, and `python tools/context.py`. The last step requires NumPy, SciPy and the two files `raw/atlas/cities500.zip` and `raw/atlas/airports.csv` from the providers above. Curated prose is maintained in `data/guide.py` and `data/routes.txt`. Each record carries links to the supporting readings. Photo bylines, source files and licenses are stored in `data/photos.json`.

The Factbook APIs include `/api/book?topic=deep&page=1`, `/api/book?topic=rich&q=copra`, `/api/sites?shape=273965&category=Settlement&page=2` and `/api/place?id=n2089695`. Downloaded source archives, optional build libraries, and QA output live outside the runtime dataset. They can be left out when transferring the atlas. Keep all runtime databases together. Reference dates and record counts can change on future rebuilds.
