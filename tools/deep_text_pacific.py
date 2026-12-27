"""Read public naming authority information for Australian island records."""
import json
import gzip
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from deep_text_fetch import RAW,UA,init
from deep_text_scan import index,candidate


SERVICE="https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Basemaps/FoundationData/FeatureServer/4/query?"
QUEENSLAND="© State of Queensland · Queensland Place Names Gazetteer"

# Individually checked descriptions keyed by the state's stable reference
# number. The year points to the event described, not necessarily the naming.
HISTORIES={
    2038:(1874,"E. P. Bedwell surveyed these waters between 1874 and 1877 aboard Pearl and Llewellyn. The gazetteer leaves open whether he supplied the group’s name or someone else named it for him."),
    2995:(1802,"Matthew Flinders marked this island “M-1” in September 1802 while circumnavigating Australia. In 1879, surveyor E. P. Bedwell replaced that label with Blackcombe, one of several names he borrowed from Cumberland in England."),
    7425:(1819,"The gazetteer attributes the name to Phillip Parker King in 1819. It suggests that the cliff at the northern end gave him the idea."),
    7808:(1885,"The name may honour Lieutenant J. W. Combe, who served aboard HMS Paluma from 1885 to 1888. The date of naming remains uncertain."),
    8619:(1961,"The Queensland Place Names Board named Cowrie Island on 3 January 1961."),
    12011:(1867,"The gazetteer suggests a link to Eva, a schooner that disappeared during a cyclone on the night of 3–4 March 1867."),
    12727:(1974,"Queensland traces the name to two survey documents for Torres Strait, cadastral map 4m.2 from 1974 and survey plan TS268 from 1987."),
    16112:(1867,"The island is thought to take its name from Captain Louis Hope. Queensland’s Parliament granted him 2,560 acres of land in 1867."),
    16113:(1770,"On 13 June 1770, James Cook gave the islands a name drawn from his predicament. Endeavour had run aground, and Cook hoped to reach the islands once the crew freed the ship from the reef."),
    16332:(1886,"The name probably commemorates R. F. Hoskyn, who surveyed the area aboard HMS Myrmidon in 1886 and 1887."),
    20201:(1884,"The islet is said to honour James Lowrie, among the earliest licensed pilots to guide ships through Torres Strait. His licence dates to 12 August 1884."),
    22650:(1981,"A 1981 document from the Anthropology Museum’s Aboriginal Resource Unit records the name Moinbung for these islands."),
    26334:(1966,"Queensland’s Place Names Board named Pelican Island on 1 April 1966."),
    26533:(1879,"Surveyor E. P. Bedwell named the islet in 1879 while working aboard the chartered steamer Llewellyn. The gazetteer leaves the reason for the bird name unresolved."),
    26995:(1889,"The islet takes its name from George Pirie, who commanded the survey vessel HMS Paluma from 1889 to 1892."),
    27119:(1920,"In the 1920s and 1930s, locals compared the rounded profiles of small islands to plum puddings. A tuft of greenery on top completed the resemblance."),
    30924:(1897,"The name reportedly honours the daughters of the Kent family. Their family tended the lighthouse on neighbouring Kent Island, which dates to 1897."),
    34350:(1770,"The Queensland gazetteer dates the name Three Islands to 10 August 1770, during James Cook’s voyage aboard Endeavour."),
    34604:(1852,"The island likely takes its name from Tinana Creek. Surveyor William Labatt named the creek in 1852."),
    34783:(1882,"Surveyor A. J. Aldridge named Tomato Island on 28 September 1882."),
    35579:(1770,"James Cook charted the pair as the Two Brothers Islands on 28 May 1770. Matthew Flinders used separate names, Peaked Island and Flat Island."),
    36092:(1961,"By 1868 this was one of three islands in the Whitsundays called Pine Island. In 1961 Queensland’s Place Names Board distinguished it from its neighbours by naming it for Charlie Volskow, a local fisherman."),
    36827:(1986,"Queensland’s Governor in Council named Wave Break Island on 25 October 1986."),
    37379:(1770,"The group takes its name from Whitsunday Island, which in turn took the name of the passage James Cook named on 4 June 1770 near the feast of Whitsun. The state accepted the name for the group in 1960."),
    47550:(1981,"When Queensland adopted Little Woody Island in 1981, it also recognised Walangoora. A 2011 decision recorded both Walangoora and Nalangoora as alternatives."),
    47557:(1996,"The Wondunna Aboriginal Corporation’s 1996 Badtjala word list records Gneer, the source of a Badtjala name for Picnic Island."),
    47559:(1996,"The Queensland gazetteer traces Weenandin, a Badtjala name for Round Island, to the Wondunna Aboriginal Corporation’s 1996 word list.")
}


def queensland(allowed):
    if not (RAW/"au-qld-open.json").exists():
        return
    src=init()
    lookup=index(src,"Australia")
    src.close()
    rows=json.loads((RAW/"au-qld-open.json").read_bytes())["features"]
    done=set()
    for item in rows:
        q=item["attributes"]
        ref=q["ref_no"]
        if ref not in HISTORIES or ref in done or not (q["origin"] or q["history"]):
            continue
        matched=candidate(lookup,[q["place_name"]],[(q["latitude_dd"],q["longitude_dd"])],.95,.4)
        if not matched or matched[1] not in allowed:
            continue
        km,key=matched
        year,history=HISTORIES[ref]
        url=SERVICE+urlencode({"where":"ref_no="+str(ref),"outFields":"ref_no,place_name,origin,history",
                               "returnGeometry":"false","f":"html"})
        yield key,QUEENSLAND,q["place_name"]+" · "+str(ref),url,"https://creativecommons.org/licenses/by/4.0/",history,year,"name + Queensland gazetteer coordinates",km
        done.add(ref)


def get(name,url):
    target=RAW/name
    if not target.exists():
        with urlopen(Request(url,headers={"User-Agent":UA}),timeout=90) as response:
            data=response.read()
            target.write_bytes(data)
    return target.read_bytes()


if __name__=="__main__":
    qs=json.loads(get("au-qld-source.json","https://www.data.qld.gov.au/api/3/action/resource_show?id=82c23453-00d4-4979-b44d-5690c1717913"))
    print("REST endpoint",qs["result"]["url"],flush=True)
    service=qs["result"]["url"]+"/query?"
    assert service=="https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Basemaps/FoundationData/FeatureServer/4/query?"
    q={"where":"UPPER(description) LIKE '%ISLAND%' OR UPPER(description) LIKE '%ISLET%'",
        "outFields":"ref_no,place_name,description,status,currency,gazetted_date,origin,history,longitude_dd,latitude_dd",
        "returnGeometry":"false","f":"json"}
    records=json.loads(get("au-qld-open.json",service+urlencode(q)))
    print(records.get("error"),len(records.get("features",[])),records.get("exceededTransferLimit"),flush=True)
    if records.get("features"):
        print(str(records["features"][0])[:600])
