"""Original field notes. A marker represents a place, not a jurisdictional boundary."""
import json
from pathlib import Path
from urllib.parse import quote

photos = json.loads(Path(__file__).with_name('photos.json').read_text(encoding='utf8'))
stories = {}
def entry(key, name, lat, lon, region, country, tag, summary, details, facts, wiki,
          authority=None, *, area=None, aliases="", kind="island", photo=None):
    sources = []
    if isinstance(authority, int):
        authority = ('UNESCO World Heritage Centre', f'https://whc.unesco.org/en/list/{authority}/')
    if authority:
        sources.append(dict(name=authority[0],url=authority[1]))
    if wiki:
        sources.append(dict(name=wiki+' · Wikipedia',url='https://en.wikipedia.org/wiki/'+quote(wiki.replace(" ","_"))))
    meta = photos.get(photo or key, {})
    stories[key]=dict(id=key,name=name,lat=lat,lon=lon,region=region,country=country,kind=kind,
        area=area,summary=summary,tag=tag,aliases=aliases.split('|') if aliases else [],
        sections=[dict(title=title,text=text) for title,text in details],
        facts=[dict(label=label,value=value) for label,value in facts],sources=sources,**meta)

sp='South Pacific'
np='North Pacific'
sa='South Atlantic'
na='North Atlantic'
io='Indian Ocean'
oc='ocean'
ar='archipelago'
fp='French Polynesia'
pn='Pitcairn Islands'
entry('bora-bora','Bora Bora',-16.501,-151.74,sp,fp,'Barrier reef',
    'An extinct volcano rises from a turquoise lagoon. A necklace of coral islets, called motu in Tahitian, traces the outer reef.',
    [('Read the reef','Find Vaitape on the west coast, then look out across the lagoon. The dark break in the reef opposite the village is Teavanui Pass. Ships use this deep channel to cross a barrier that stops most ocean swell.'),
     ('Life on the lagoon','Tourism drives the local economy. Resorts line the outer motu, while the main island holds the largest settlement, Vaitape. The airport sits on a northern islet, so many arrivals make the last leg by boat.'),
     ('What the figures cover','The land figure includes the surrounding islets. The 2022 census counts the wider commune of Bora-Bora, which also includes the atoll of Tūpai. French Polynesia is an overseas collectivity of France.')],
    [('People · 2022','10,758'),('Highest point','727 m'),('Main village','Vaitape')],'Bora Bora',
    ('French regional audit chamber · 2025','https://www.ccomptes.fr/sites/default/files/2025-06/PFR2025006.pdf#page=13'),
    area=30.55,aliases='Pora Pora|Bora-Bora|Porapora',photo='bora-air')
entry('point-nemo','Point Nemo',-48.876667,-123.393333,sp,'International waters','Pole of inaccessibility',
    'Draw a circle with a radius of 2,688 km around this spot. Its rim just grazes three specks of land, and its entire interior is ocean.',
    [('Three distant shores','Look north for Ducie Island, northeast for Motu Nui off Rapa Nui, and south for Maher Island near Antarctica. This is the oceanic pole of inaccessibility, the point farthest from land in the classic calculation.'),
     ('A captain in the void','The nickname honours Captain Nemo, the submariner in Jules Verne’s Twenty Thousand Leagues Under the Seas. The result depends on how a map defines a coastline, especially at the ice edge.')],
    [('Nearest land','2,688 km'),('Calculated','1992')],'Pole of inaccessibility',
    ('NOAA · Where is Point Nemo?','https://oceanservice.noaa.gov/facts/nemo.html'),kind=oc,aliases='Oceanic pole of inaccessibility|Spacecraft cemetery')
entry('rapa-nui','Rapa Nui',-27.12,-109.35,sp,'Chile','Stone monuments',
    'Rano Raraku holds hundreds of moai in different stages of carving. Some figures still lie connected to the volcanic rock.',
    [('Follow the stone','Rapa Nui sculptors carved most of the statues from compacted volcanic ash. From this quarry, routes spread towards ceremonial platforms called ahu along the coast. Most standing figures face inland, towards the communities they watched over.'),
     ('Beyond the cliff','Just off the southwest tip, Motu Nui was the destination of competitors in the birdman tradition. It is also one of the three land points used to locate Point Nemo.')],
    [('Quarry','Rano Raraku'),('Town','Hanga Roa')],'Easter Island',715,aliases='Easter Island|Isla de Pascua|Rapanui')
entry('pitcairn','Pitcairn Island',-25.06667,-130.10667,sp,pn,'Remote settlement',
    'At Bounty Bay, islanders meet visiting ships in longboats. The village of Adamstown sits high above the landing.',
    [('A single settlement','Pitcairn is the only inhabited island in this four-island British overseas territory. Polynesians lived here long before mutineers from HMS Bounty and their Polynesian companions arrived in 1790.'),
     ('A small export','The island’s bees support a honey trade. Local government work, handicrafts and ship visits also bring cash into an economy shaped by long intervals between supplies.')],
    [('Settlement','Adamstown'),('Access','By sea')],'Pitcairn Island',('Government of Pitcairn','https://www.government.pn/'),aliases='Pitcairn|Pitkern')
entry('ducie','Ducie Island',-24.683,-124.783,sp,pn,'Remote atoll',
    'A few narrow strips of coral frame a shallow lagoon. This tiny atoll marks the northern limit of Point Nemo’s circle of open water.',
    [('The petrel colony','Murphy’s petrels come ashore here in large numbers to nest. The birds spend much of their lives over the open Pacific, returning to a surprisingly small area of dry land.')],
    [('Residents','None permanent'),('Main islet','Acadia')],'Ducie Island',aliases='Ducie Atoll')
entry('henderson','Henderson Island',-24.375,-128.325,sp,pn,'Raised atoll',
    'Walk inland from the beach in satellite view and the green plateau looks almost solid. Under the canopy lies a maze of jagged limestone.',
    [('A lagoon in the air','Uplift raised an ancient reef and lagoon above the waves. Rainwater drains into the porous rock. Four land bird species occur here and nowhere else, including a flightless rail.')],
    [('Heritage listing','1988'),('Rock','Limestone')],'Henderson Island (Pitcairn Islands)',487)
entry('lord-howe','Lord Howe Island',-31.55417,159.085,'Tasman Sea','Australia','Volcanic remnant',
    'Two steep mountains anchor a green crescent. On the west side, a coral reef shelters a lagoon unusually far south of the tropics.',
    [('Find the missing volcano','Lord Howe and the nearby spire of Ball’s Pyramid are remnants of volcanic activity. Erosion has removed most of the original rock above sea level. The much wider submarine foundations remain.'),
     ('An island export','Kentia palms grow wild here. Their durable fronds made them popular indoors around the world and created an export trade in seeds and seedlings.')],
    [('Highest point','875 m'),('State','New South Wales')],'Lord Howe Island',186,aliases='Lord Howe')
entry('ball','Ball’s Pyramid',-31.7542,159.251,'Tasman Sea','Australia','Sea stack',
    'A volcanic blade rises more than half a kilometre from the sea. One small patch of vegetation sheltered a species thought lost.',
    [('The night search','Rats reached Lord Howe Island in 1918 and its giant stick insects disappeared. In 2001 climbers found a surviving population here. A captive breeding effort began with insects collected from the stack.')],
    [('Height','562 m'),('Rediscovery','2001')],"Ball's Pyramid",('Australian Museum','https://australian.museum/learn/animals/insects/entomology-collection-phantom-phasmids/'))
entry('mariana','Challenger Deep',11.3733,142.5917,np,'Mariana Trench','Deep ocean',
    'The seabed here lies almost eleven kilometres below the surface. Even Everest would disappear under more than two kilometres of water.',
    [('A moving target','The trench contains several deep pools. The marker denotes the eastern basin. Researchers used pressure sensors on a submersible, corrected for gravity and the properties of seawater, to estimate a maximum depth of 10,935 m with a six-metre uncertainty.'),
     ('Two people on the bottom','In 1960 Jacques Piccard and Don Walsh descended in the bathyscaphe Trieste. Their pressure sphere hung below a float filled with petrol, which is lighter than water and resists compression.')],
    [('Depth','10,935 m'),('First crewed dive','1960')],'Challenger Deep',('NOAA · Submersible transects','https://repository.library.noaa.gov/view/noaa/33477'),kind=oc,aliases='Mariana Trench|Marianas Trench')
entry('great-blue-hole','Great Blue Hole',17.31528,-87.53444,'Caribbean Sea','Belize','Submerged cave',
    'A dark disk punctures the shallows of Lighthouse Reef. Stalactites on its walls grew when the cave was open to air.',
    [('A record of lower seas','During ice ages, water locked in glaciers lowered sea level. Rain dissolved the exposed limestone and built caves. The returning sea flooded them, leaving a deep chamber beneath the coral rim.')],
    [('Depth','124 m'),('Width','318 m')],'Great Blue Hole',764,kind=oc,aliases='Belize Blue Hole|Lighthouse Reef')
entry('lost-city','Lost City',30.11667,-42.11667,na,'Atlantis Massif','Hydrothermal vents',
    'White mineral towers rise from the Atlantic seafloor. Here seawater reacts with mantle rock and emerges warm, alkaline and rich in hydrogen.',
    [('A different kind of chimney','This rock–water reaction is called serpentinization. When the vent fluid mixes with colder seawater, carbonate minerals precipitate. Over time, those grains build towers as tall as buildings. Microbes in the pores can live on the chemical energy.')],
    [('Discovered','2000'),('Chimney height','Up to 60 m')],'Lost City Hydrothermal Field',('Woods Hole Oceanographic Institution','https://www.whoi.edu/press-room/news-release/whoi-scientists-and-engineers-explore-lost-city-in-the-atlantic/'),kind=oc,aliases='Lost City Hydrothermal Field')
entry('sargasso','Sargasso Sea',28,-60,na,'North Atlantic gyre','Ocean currents',
    'Four currents encircle a sea without a coastline. Floating mats of golden-brown Sargassum shelter young turtles and fish.',
    [('Follow the gyre','The Gulf Stream, North Atlantic Current, Canary Current and North Equatorial Current trace a clockwise loop. Its shifting interior defines this sea. The pin marks a representative point within it.'),
     ('A forest without roots','Some Sargassum species complete their entire life cycle afloat. Gas-filled bladders keep the branching fronds in sunlight while small animals hide below.')],
    [('Borders','4 currents'),('Habitat','Floating algae')],'Sargasso Sea',('NOAA · Sargasso Sea','https://oceanservice.noaa.gov/facts/sargassosea.html'),kind=oc)
entry('null','Null Island',0,0,'Gulf of Guinea','Equatorial Atlantic','Cartographic fiction',
    'The equator crosses the prime meridian in open water. Countless pieces of misplaced data have ended up here.',
    [('An island of errors','Some mapping systems use zero for a missing latitude or longitude. When both values go missing, the result looks like a real position. Cartographers named this imaginary island to help flag those mistakes.')],
    [('Latitude','0°'),('Longitude','0°')],'Null Island',('Library of Congress','https://blogs.loc.gov/maps/2016/04/the-geographical-oddity-of-null-island/'),kind=oc,aliases='Zero Zero|0 0')
entry('tristan','Tristan da Cunha',-37.115,-12.285,sa,'Saint Helena, Ascension and Tristan da Cunha','Remote settlement',
    'The village of Edinburgh of the Seven Seas occupies a sliver of flat ground between a volcano and the Atlantic.',
    [('When the ground opened','In 1961 an eruption near the village forced the whole community to evacuate. Most islanders returned in 1963. The new cone remains visible at the edge of the settlement.'),
     ('Two kinds of harvest','Tristan rock lobster supports an export fishery. Islanders also work family plots called the Potato Patches, separated by low stone walls that shelter crops from wind.')],
    [('Settlement','Edinburgh'),('Summit','2,060 m')],'Tristan da Cunha',('Tristan da Cunha · Island memories','https://www.tristandc.com/volcanic-memories-2021-05.php'),aliases='Tristan')
entry('socotra','Socotra',12.51,53.92,io,'Yemen','Endemic species',
    'Dragon’s blood trees spread dense crowns like upturned umbrellas. Cut bark releases the red resin that gave them their name.',
    [('Isolation in numbers','UNESCO estimates that 37% of the archipelago’s plant species occur nowhere else. Seasonal winds and rugged limestone plateaus create sharply different habitats over a short distance.'),
     ('An old trading coast','Sailors crossing between Arabia, Africa and South Asia traded in the island’s aloes and resins. Today fishing and livestock remain important livelihoods.')],
    [('Main town','Hadibu'),('Language','Soqotri')],'Socotra',1263,aliases='Soqotra|Suqutra')
entry('aogashima','Aogashima',32.457,139.767,np,'Japan','Nested volcano',
    'Inside a steep volcanic rim sits a second, neatly formed cone. This island hundreds of kilometres offshore belongs to Tokyo.',
    [('A mountain inside a crater','The outer walls of the Ikenosawa caldera enclose Maruyama, a smaller cone built during a later eruption. The most destructive historical eruptions in the 1780s forced survivors to leave the island for decades.')],
    [('Island length','3.5 km'),('Prefecture','Tokyo')],'Aogashima',('Smithsonian · Global Volcanism Program','https://volcano.si.edu/volcano.cfm?vn=284060'),aliases='Aoga-shima|青ヶ島')

authorities = {
    'midway': ('US Fish and Wildlife Service','https://www.fws.gov/refuge/midway-atoll'),
    'palmyra': ('US Fish and Wildlife Service','https://www.fws.gov/refuge/palmyra-atoll'),
    'heimaey': ('US Geological Survey','https://pubs.usgs.gov/gip/heimaey/'),
    'jan-mayen': ('Norwegian Polar Institute','https://npolar.no/en/themes/jan-mayen/'),
    'bouvet': ('Norwegian Polar Institute','https://npolar.no/en/themes/bouvetoya/'),
    'mauna': ('National Park Service','https://home.nps.gov/subjects/geology/plate-tectonics-oceanic-hotspots.htm'),
    'hawaii': ('National Park Service','https://home.nps.gov/subjects/geology/plate-tectonics-oceanic-hotspots.htm'),
    'vanuatu': ('Global Volcanism Program','https://volcano.si.edu/volcano.cfm?vn=257100'),
    'stromboli': ('Global Volcanism Program','https://volcano.si.edu/volcano.cfm?vn=211040'),
}
groups = {'galapagos','raja-ampat','kerguelen','tubbataha'}
for line in Path(__file__).with_name('routes.txt').read_text(encoding='utf8').splitlines():
    if not line or line.startswith('#'): continue
    key,name,lat,lon,region,country,tag,summary,title,body,label,value,wiki,*other=line.split('|')
    unesco = int(other[0]) if other and other[0] else None
    entry(key,name,float(lat),float(lon),region,country,tag,summary,[(title,body)],[(label,value)],wiki,
          unesco or authorities.get(key),aliases='|'.join(other[1:]),kind=ar if key in groups else 'island')

entry('arctic-pole','Arctic Pole of Inaccessibility',85.8,176.15,'Arctic Ocean','Central Arctic','Pole of inaccessibility',
    'The most remote point in the Arctic Ocean lies hundreds of kilometres from the North Pole. Drift ice moves across it year-round.',
    [('Finding the centre','The geographic North Pole follows Earth’s axis. This point is defined by the distances to the nearest coasts. When researchers recalculated it using modern shoreline data, their result lay more than 200 km from the position many earlier maps used. The marker follows the original Rees and colleagues study.')],
    [('Study published','2014'),('Latitude','85°48′ N')],'Pole of inaccessibility',
    ('Polar Record · Finding the Arctic pole of inaccessibility','https://www.cambridge.org/core/journals/polar-record/article/abs/finding-the-arctic-pole-of-inaccessibility/C0F1264693FD8B22B81ADBFC6AA5DA16'),kind=oc,aliases='Northern pole of inaccessibility|Arctic pole')
entry('titanic','RMS Titanic',41.732,-49.947,na,'South of Newfoundland','Shipwreck',
    'The bow and stern lie apart on the seafloor, nearly four kilometres below the Atlantic. An international search team found the wreck in 1985.',
    [('Following the debris','The searchers looked for scattered debris, a much wider target than the hull. A boiler with a distinctive pattern of rivets gave them their first clear identification. Later expeditions used a small remotely operated vehicle to examine the interior. The marker represents the wreck area.')],
    [('Sank','1912'),('Depth','About 3,800 m')],'Wreck of the Titanic',
    ('Woods Hole Oceanographic Institution','https://www.whoi.edu/press-room/news-release/titanic-40th/'),kind=oc,aliases='Titanic|Titanic wreck')
entry('hunga','Hunga Tonga–Hunga Haʻapai',-20.536,-175.382,sp,'Tonga','Submarine volcano',
    'An island grew between two rocky fragments in 2014–15. An explosive eruption in January 2022 removed most of the joined island.',
    [('Which coastline is real?','Both fragments are high points on the rim of a much larger submerged caldera. Compare the surveyed outlines here with satellite imagery. The two layers can show different stages in a short-lived coastline. The pin marks the volcanic system.')],
    [('Major eruption','15 Jan 2022')],'2022 Hunga Tonga–Hunga Haʻapai eruption and tsunami',
    ('Smithsonian · Global Volcanism Program','https://volcano.si.edu/volcano.cfm?vn=243040'),kind=oc,aliases='Hunga Tonga|Hunga Haapai')
