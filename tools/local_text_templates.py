"""Conservative templates for adapted, credited geography notes.

Each extracted clause has to exist on the selected language page. Quantities
lost in Wikimedia's text-only extraction, weather estimates, inferred island
population from nearby density and travel instructions are deliberately absent.
"""
import re


def squash(value):
    return " ".join(value.split())


def clear_name(value):
    if value:
        value = squash(value)
        if 1 < len(value) < 68 and value[0].isupper() and not re.search(
                r"[\[\]<>|{}!?=\n:;,]|\d{4}|\.\s+[a-z]| {2}| \d+$",value):
            return value


def text(pattern, content):
    match = re.search(pattern,content)
    return match[1] if match else None


def labels(word, group=False):
    if word in ("Kapuloan", "öar","skär","en ögrupp") or group:
        return "island group"
    if word in ("Gamay nga pulo", "en holme","ett skär", "en liten ö"):
        return "islet"
    return "island"


def quantity(raw):
    value = raw.replace(",", ".")
    return value if 0<float(value)<1000000 else None


def place_label(value):
    """Translate unambiguous administrative suffixes, retaining the toponym."""
    value=re.sub(r" (?i:fylke|län)$"," County",value)
    value=re.sub(r" (?i:kommun)$"," Municipality",value)
    value=re.sub(r"^Provinsi (.+)$",r"\1 Province",value)
    return value


# Older administrative names are retained as reported, without implying that
# every municipality or province still has the same borders.
CEB_ADMIN = (
    r"rehiyon ekonomiko|lalawigan|estado|rehiyon|munisipyo|kondado|distrito|"
    r"departamento|prepektura|dibisyon|parokya|emirato|konseho|baranggay|voblast"
)
CEB_COVER = {
    "lasang":"forest","lasang nga dagomkahoy":"coniferous forest",
    "lasang nga sagolsagol":"mixed forest","kaumahan":"farmland",
    "kasagbotan":"grassland","kalapokan ug kapitaan":"wetlands",
    "hyelo":"ice","kabalayan":"built-up land"
}
CEB_RELIEF = {"patag":"flat","medyo bungtoron":"gently hilly",
              "daghan kaayong patag":"mostly flat","kabungtoran":"hilly"}


def cebuano(body):
    raw = body[:2500].replace("\xa0"," ")
    lead = re.search(r"(?:^|\n)(Pulo|Gamay nga pulo|Kapuloan|Hinimo nga pulo) ang (.{1,230}?)\. (?:Nahimutang ni|Ang .{1,130}? nahimutang|Siya nahimutang) sa ([^\n]{2,195}?)(?=,|\. |\.$)", raw)
    if not lead or re.search(r"[\[\]<>|{}]|\(\s*\)", lead[2]):
        return
    island = labels(lead[1])
    src = [squash(lead[1]+" ang "+lead[2]+".")]
    eng = []
    # Administrative names may contain a vernacular label that has no direct
    # English equivalent. Keep it rather than inventing a type of subdivision.
    area=[]
    admin = lead[3]
    for part in re.split(r" ug (?=(?:"+CEB_ADMIN+") sa )",admin):
        m=re.fullmatch("("+CEB_ADMIN+r") sa (.{1,65})",part)
        if not m or not (n:=clear_name(m[2])) or " ug " in n:
            area=[]
            break
        area.append((m[1],n))
    if area:
        src.append("Nahimutang ni sa "+squash(admin)+".")
        english_names = []
        for label, place in area:
            place=place_label(place)
            if label == "rehiyon ekonomiko":
                english_names.append("the "+place+" economic region")
            elif label == "munisipyo" and not re.search(r"\b(?:[Mm]unicip|[Kk]ommun)",place):
                english_names.append("the municipality of "+place)
            else:
                english_names.append(place)
        eng.append("The source places the "+island+" in "+", ".join(english_names)+".")
    score=int(bool(area))
    extent = re.search(r"Naglukop ni og (\d{1,4}\.\d+) km gikan sa amihanan ngadto sa habagatan ug (\d{1,4}\.\d+) km gikan sa sidlakan ngadto sa kasadpan\.",raw)
    if extent and all(0<float(k)<1000 for k in extent.groups()):
        src.append(extent[0])
        eng.append(f"The {island} spans about {extent[1]} km north to south and {extent[2]} km east to west.")
        score+=3
    relief=re.search(r"Ang yuta sa [^\n]{1,90}? ("+"|".join(CEB_RELIEF)+r")\.",raw)
    if relief and not re.search(r"[\[\]<>|{}]",relief[0]):
        src.append(relief[0])
        eng.append("The terrain is "+CEB_RELIEF[relief[1]]+".")
        score+=2
    cover=re.search(r"Hapit nalukop sa ("+"|".join(CEB_COVER)+r") ang palibot sa [^\n\.]{1,90}\.",raw)
    if cover and not re.search(r"[\[\]<>|{}]",cover[0]):
        src.append(cover[0])
        eng.append("The surrounding area is described as mostly "+CEB_COVER[cover[1]]+".")
        score+=1
    if eng and (area or extent or relief):
        return " ".join(src)," ".join(eng),score


SV_WATER = {
    "Skärgårdshavet":"the Archipelago Sea", "Finska viken":"the Gulf of Finland",
    "Bottniska viken":"the Gulf of Bothnia","Bottenhavet":"the Bothnian Sea",
    "Bottenviken":"the Bothnian Bay","Norra kvarken":"the Kvarken Strait",
    "Ålands hav":"the Sea of Åland","Östersjön":"the Baltic Sea",
}
SV_DIRECTIONS = {
    "norr":"north","söder":"south","öster":"east","väster":"west",
    "nordöst":"northeast","nordost":"northeast","nordväst":"northwest",
    "sydöst":"southeast","sydost":"southeast","sydväst":"southwest",
}
SV_AXIS = {"nord-sydlig":"north to south","öst-västlig":"east to west",
           "sydöst-nordvästlig":"southeast to northwest","sydväst-nordöstlig":"southwest to northeast"}
SV_CITIES = {"Åbo":"Turku","Helsingfors":"Helsinki","Tammerfors":"Tampere",
             "Uleåborg":"Oulu","Vasa":"Vaasa","Björneborg":"Pori"}
SV_REGION = {
    "Egentliga Finland":"Southwest Finland","Södra Savolax":"South Savo",
    "Nyland":"Uusimaa","Norra Savolax":"North Savo","Österbotten":"Ostrobothnia",
    "Mellersta Finland":"Central Finland","Norra Karelen":"North Karelia",
    "Lappland":"Lapland","Norra Österbotten":"North Ostrobothnia",
    "Södra Karelen":"South Karelia","Kymmenedalen":"Kymenlaakso",
    "Birkaland":"Pirkanmaa","Kajanaland":"Kainuu","Päijänne-Tavastland":"Päijät-Häme",
    "Mellersta Österbotten":"Central Ostrobothnia","Egentliga Tavastland":"Kanta-Häme",
    "Södra Österbotten":"South Ostrobothnia"
}
SV_ADMIN=r"kommunen|provinsen|länet|regionen|delstaten|territoriet|prefekturen|distriktet|rådsområdet|landskapet|parishen"


def swedish(body):
    raw = squash(body[:2000])
    subject = re.search(r"^(.{1,95}?) är (en ö|ö|öar|ett skär|skär|en liten ö|en obebodd ö|en ögrupp|en holme)(?: nära [^.,]{1,38})? i ([^.]{1,54})\.",raw)
    if not subject or re.search(r"är .+ är |[\[\]<>|{}]|\(\s*\)|\(\s*[:,;]|\bkm\b",subject[0]):
        return
    lead = [subject[0]]
    island = labels(subject[2])
    src,eng=[],[]
    score=0
    # Search the location sentence only. Economic regions are not municipalities.
    location = text(r"(?:Den|De|Det|Ön|Öarna) ligger i (.{2,200}?)(?:\. |, i den |, omkring |, km |\.?$)",raw) or ""
    relative = text(r"^(.{2,80}?)(?: och i |,|$)",location) or ""
    if relative.endswith(" i Pargas stad") or relative.startswith("Skärgårdshavet i Pargas stad "):
        relative=relative.split(" i Pargas stad")[0]
    water = SV_WATER.get(relative)
    if relative.startswith("sjön ") and (lake:=clear_name(relative[5:])) and " och " not in lake and " i " not in lake:
        water="Lake "+lake.replace("(norra delen)","(northern part)").replace("(södra delen)","(southern part)")
    if water:
        src.append(relative)
        eng.append(water)
        score+=2
    admin = re.search(r"(?:^| och i | i )("+SV_ADMIN+r") ([^.,]{1,72}?)(?= i | den ekonomiska| och |,|$)",location)
    if admin and (place:=clear_name(admin[2])):
        place=place.removesuffix(" kommun")
        src.append(admin[1]+" "+place)
        english=("the municipality of " if admin[1]=="kommunen" else "")+place_label(place.replace("(tidigare ","(formerly "))
        if admin[1]=="kommunen":
            district=clear_name(text(r"\blandskapet ([^.,]{2,40}?)(?: i den .+| i Finland)?$",location))
            if district:
                src[-1]+=" i landskapet "+district
                english+=", "+SV_REGION.get(district,district)
        eng.append(english)
        score+=1
    elif "Pargas stad" in location:
        src.append("Pargas stad")
        eng.append("Pargas")
        score+=1
    elif "havet utanför Östantarktis" in location or "havet utanför Västantarktis" in location:
        src.append(location)
        eng.append("the waters off "+("East" if "Östantarktis" in location else "West")+" Antarctica")
        score+=1
    english=[]
    if src:
        lead.append(("De" if subject[2] in ("öar","skär") else "Den")+" ligger i "+" och i ".join(src)+".")
        english.append("The source places the "+island+" in "+", in ".join(eng)+".")
    m=re.search(r"Ön ligger omkring (\d{1,4}) kilometer ("+"|".join(SV_DIRECTIONS)+r") om ([^,.]{1,40}?)(?= och |\.|,)",raw)
    if m and (place:=clear_name(m[3])):
        lead.append(m[0]+".")
        english.append("It lies about "+m[1]+" km "+SV_DIRECTIONS[m[2]]+" of "+SV_CITIES.get(place,place)+".")
        score+=2
    area=re.search(r"(?:Öns area är|Arean är) (\d{1,5}(?:,\d+)?) (hektar|kvadratkilometer)\b",raw)
    if area and quantity(area[1]):
        lead.append(area[0]+".")
        english.append("Its reported area is "+quantity(area[1])+(" ha." if area[2]=="hektar" else " km²."))
        score+=2
    length=re.search(r"(?:dess|Öns) största längd är (\d{1,4}(?:,\d+)?) (meter|kilometer)(?: i (\S+) riktning)?",raw)
    span=re.search(r"Den sträcker sig (\d{1,3}(?:,\d+)?) kilometer i nord-sydlig riktning,? och (\d{1,3}(?:,\d+)?) kilometer i öst-västlig riktning\.",raw)
    if length and quantity(length[1]):
        lead.append(length[0].replace("dess","Öns")+".")
        axis=SV_AXIS.get(length[3])
        english.append("It measures "+quantity(length[1])+(" m" if length[2]=="meter" else " km")+" at its longest"+(", running "+axis if axis else "")+".")
        score+=3
    elif span and all(quantity(k) for k in span.groups()):
        lead.append(span[0])
        english.append(f"It spans about {quantity(span[1])} km north to south and {quantity(span[2])} km east to west.")
        score+=3
    rise=re.search(r"Ön höjer sig omkring (\d{1,4}) meter över havsytan\.",raw)
    if rise and quantity(rise[1]):
        lead.append(rise[0])
        english.append("It rises about "+rise[1]+" m above sea level.")
        score+=2
    if score>0:
        return " ".join(lead)," ".join(english),score


def indonesian(value):
    facts=[]
    ocean=text(r"(?:berada di|terletak di|perairan) (Samudera Hindia|Samudra Hindia|Samudra Pasifik|Selat Makassar|Laut Flores|Selat Karimata|Laut Banda|Laut Jawa|Laut Sulawesi)\b",value)
    body={
        "Samudera Hindia":"the Indian Ocean","Samudra Hindia":"the Indian Ocean",
        "Samudra Pasifik":"the Pacific Ocean","Selat Makassar":"the Makassar Strait",
        "Laut Flores":"the Flores Sea","Selat Karimata":"the Karimata Strait",
        "Laut Banda":"the Banda Sea","Laut Jawa":"the Java Sea","Laut Sulawesi":"the Celebes Sea"
    }
    group=clear_name(text(r"(?:gugusan|gugusan pulau) Kepulauan ([^.,]{2,48}?)(?=[.,]| dan | yang | di )",value))
    if group:
        facts.append("It belongs to the "+group+" Islands"+(" in "+body[ocean] if ocean else "")+".")
    elif ocean:
        facts.append("It lies in "+body[ocean]+".")
    admin=re.search(r"Kecamatan ([^,.]{2,45}), Kabupaten ([^,.]{2,45})(?:, (?:Provinsi )?([^,.]{2,45}))?, Indonesia\.",value)
    if admin and clear_name(admin[1]) and clear_name(admin[2]) and (not admin[3] or clear_name(admin[3])):
        facts.append("The source places it in "+admin[1]+" District, "+admin[2]+" Regency"+(", "+admin[3] if admin[3] else "")+".")
    if re.search(r"(?:pulau (?:kecil )?(?:yang )?(?:tercatat )?|pulau ini )(?:tidak|tak) (?:berpenghuni|berpenduduk|dihuni)",value,re.I):
        facts.append("The account describes the island as uninhabited.")
    elif re.search(r"(?:adalah|merupakan) (?:nama )?(?:sebuah )?pulau (?:kecil )?(?:yang )?berpenghuni",value,re.I):
        facts.append("The account describes the island as inhabited.")
    if re.search(r"(?:mata pencaharian|pekerjaan utama|sebagian besar penduduk)[^.]{0,70}?(?:sebagai|adalah|merupakan) nelayan\b",value,re.I):
        facts.append("Fishing is reported as a local livelihood.")
    if re.search(r"(?:vegetasi|ditumbuhi|tumbuh|terdapat)[^.]{0,55}?\b(?:pohon )?kelapa\b",value,re.I):
        facts.append("Coconut palms grow on the island.")
    if re.search(r"(?:dikelilingi oleh|ditumbuhi|terdapat) (?:hutan )?(?:mangrove|bakau)\b",value,re.I):
        facts.append("The account also mentions mangroves." if facts else "The account mentions mangroves.")
    return facts


FI_GROUP={
    "Dodekanesian":"the Dodecanese","Kykladien":"the Cyclades","Pohjoisen Egean":"the North Aegean Islands",
    "Jooniansaarten":"the Ionian Islands","Argo-Saronisiin":"the Argo-Saronic Islands",
    "Pohjoisten Sporadien":"the Northern Sporades","Pohjoisen Egean saarten":"the North Aegean Islands",
    "Argo-Saronisten saarten":"the Argo-Saronic Islands",
}
PREFECTURES={
    "長崎":"Nagasaki","沖縄":"Okinawa","愛媛":"Ehime","山口":"Yamaguchi","広島":"Hiroshima",
    "香川":"Kagawa","鹿児島":"Kagoshima","徳島":"Tokushima","熊本":"Kumamoto","岡山":"Okayama",
    "大分":"Oita","兵庫":"Hyogo","島根":"Shimane","三重":"Mie","宮城":"Miyagi","和歌山":"Wakayama",
    "宮崎":"Miyazaki","福岡":"Fukuoka","高知":"Kochi","静岡":"Shizuoka","新潟":"Niigata",
    "神奈川":"Kanagawa","石川":"Ishikawa","山形":"Yamagata","岩手":"Iwate","愛知":"Aichi",
    "青森":"Aomori","秋田":"Akita","千葉":"Chiba","佐賀":"Saga","福井":"Fukui","滋賀":"Shiga",
}
RU_WATER={
    "Тихом океане":"the Pacific Ocean","Атлантическом океане":"the Atlantic Ocean",
    "Средиземном море":"the Mediterranean Sea","Восточно-Сибирском море":"the East Siberian Sea",
    "Баренцевом море":"the Barents Sea","Каспийском море":"the Caspian Sea",
    "Эгейском море":"the Aegean Sea","Белом море":"the White Sea",
    "Японском море":"the Sea of Japan","Чёрном море":"the Black Sea","Охотском море":"the Sea of Okhotsk",
    "Балтийском море":"the Baltic Sea","Карском море":"the Kara Sea","море Лаптевых":"the Laptev Sea",
    "Беринговом море":"the Bering Sea","Северном Ледовитом океане":"the Arctic Ocean",
}
FR_NORWAY={"Vestland","Hordaland","Rogaland","Nordland","Troms og Finnmark",
           "Møre og Romsdal","Viken","Vestfold et Telemark","Trøndelag","Agder"}
FR_WATER={"mer de Norvège":"the Norwegian Sea","mer Égée":"the Aegean Sea",
          "mer Baltique":"the Baltic Sea","mer Méditerranée":"the Mediterranean Sea",
          "mer du Nord":"the North Sea","mer de Barents":"the Barents Sea",
          "golfe de Finlande":"the Gulf of Finland","golfe de Botnie":"the Gulf of Bothnia"}


def french(body):
    result=[]
    county=text(r"comté de (.{2,28}?)(?=[.,]| en Norvège| appartenant)",body[:320])
    town=clear_name(text(r"(?:administrativement à |(?:dans la|île de la|îlot de la) (?:commune|municipalité) de )([^,.]{2,38}?)(?=[.,]| en Norvège| (?:du|dans le|et le) comté)",body[:320]))
    if town and any(f in town for f in (" dans "," du "," de "," et "," au ")):
        town=None
    if county in FR_NORWAY:
        county=county.replace(" et "," og ")
        result.append("The source places it in "+(town+", " if town else "")+county+" County, Norway.")
    sea=text(r"dans (?:la|le) ("+"|".join(FR_WATER)+")",body[:260])
    if sea:
        result.append("It lies in "+FR_WATER[sea]+".")
    elif re.search(r"une (?:petite )?île (?:située )?sur la Loire\b",body):
        result.append("It is a river island in the Loire.")
    rock=text(r"(rocheuse et couverte d['’]arbres|rocheuse et désertique|rocheuse et couverte d.une légère végétation)",body)
    if rock:
        cover="wooded" if "arbres" in rock else ("barren" if "désertique" in rock else "sparsely vegetated")
        result.append("The terrain is described as rocky and "+cover+".")
    return result


def extra_english(lang, body):
    """Extract only exact, positively phrased patterns from selected excerpts."""
    result=[]
    if lang=="id":
        return indonesian(body)
    if lang=="fi":
        group=text(r"kuuluu (.{1,40}?) (?:saariryhmään|saariin)",body)
        if group in FI_GROUP:
            result.append("It belongs to "+FI_GROUP[group]+".")
        loc=text(r"(?:Saaren|Sen) pinta-ala on (?:noin )?(\d+(?:,\d+)?) (?:neliökilometriä|km²)",body)
        if loc and quantity(loc):
            result.append("Its reported area is about "+quantity(loc)+" km².")
        span=re.search(r"Saari on (?:noin )?(\d{1,4}(?:,\d+)?) (kilometriä|metriä) pitkä, (\d{1,4}(?:,\d+)?) (kilometriä|metriä) leveä",body)
        if span and quantity(span[1]) and quantity(span[3]):
            result.append("It measures about "+quantity(span[1])+(" m" if span[2]=="metriä" else " km")+
                          " long and "+quantity(span[3])+(" m" if span[4]=="metriä" else " km")+" across.")
        pop=re.search(r"(?:se|saari) on asumaton(?: \(vuonna (\d{4})\))?[.,]",body,re.I)
        if pop:
            result.append("The source lists it as uninhabited"+(" in "+pop[1] if pop[1] else "")+".")
        count=re.search(r"Vuonna (\d{4}) [^,. ]{1,45} oli (\d{1,6}) asukasta\b",body)
        if count:
            result.append(f"In {count[1]} the reported population was {int(count[2]):,}.")
    elif lang in ("no","nn","da","sv"):
        municipality=clear_name(text(r"\bi ([A-ZÆØÅÄÖ][a-zæøåäöáéðü\-]+) kommun(?:e)?\b",body))
        if municipality:
            result.append("The source places it in the municipality of "+municipality+".")
        if re.search(r" er (?:en |ei |eit )?(?:ubebodd|ubebodd[e]?|ufolkesett|folketom|folketom[e]?|ubygd|aud) (?:øy|ø)\b| är en obebodd ö\b",body):
            result.append("The account describes the island as uninhabited.")
        named=re.search(r"(?:Øya|Ho|Den|Øen|Ön|Dei|De|Han|Øyane) (?:var |vart |ble |blev )(?:oppdaga og |kartlagd og |kartlagt og )?(?:namngjeven|namngitt|navngitt|namngjevne|navngivet|namngavs)(?: i| i [a-z]+| av [^\d,.]{2,96} i(?: [a-z]+)?) (\d{4})\b",body)
        if named:
            result.append("The name dates to "+named[1]+", according to the account.")
        surveyed=re.search(r"(?:Øya|Ho|Den|Øen|Dei|De|Han) (?:var |vart |ble |blev )(?:først )?(?:kartlagd|kartlagt|kartlagde|kartlagte|kortlagt) (?:og namngjeven )?(?:i|i [a-z]+|av [^\d,.]{2,96} i(?: [a-z]+)?) (\d{4})\b",body)
        if surveyed:
            result.append("The account records a mapping survey in "+surveyed[1]+".")
        fishing = re.search(r"(?:Fiske|Fiskeri|Fiske og [a-z]+) (?:er|har vore|har vært|var) (?:den |ei |en )?(?:viktig|viktigaste|viktigste|hovud|hoved)[a-zæøå]* ?næring",body)
        if fishing:
            result.append("Fishing is listed among the local livelihoods.")
        population=re.search(r"(?:Øya|Øen|Ho|Den|Ön) (?:hadde|hade|hadd|havde) (?:i )?(\d{4}) (\d{1,6}) (?:innbyggjarar|innbyggere|invånare|indbyggere)\b",body)
        if population:
            result.append(f"In {population[1]} the reported population was {int(population[2]):,}.")
    elif lang=="hr":
        if re.search(r"\bje nenaseljen[ia]? (?:otok|otočić|hrid)\b",body):
            result.append("The account describes it as uninhabited.")
        for term,units,label in [("površina","km²","area"),("Dužina obalne crte","km","coastline length")]:
            metric=text(term+r" (?:mu )?iznosi (\d+(?:,\d+)?) "+units+r"\.",body)
            if metric and quantity(metric):
                result.append("Its reported "+label+" is "+quantity(metric)+" "+units+".")
    elif lang=="el":
        area=text(r"έχει έκταση (\d+(?:,\d+)?) (?:τ\.χλμ|τετραγωνικ)",body)
        if area and quantity(area):
            result.append("Its reported area is "+quantity(area)+" km².")
        census=text(r"απογραφή του (\d{4})[ ,]+δεν υπάρχουν μόνιμοι κάτοικοι",body)
        if census:
            result.append("The "+census+" census recorded no permanent residents.")
    elif lang=="ja":
        opening=body.split("。")[0]
        prefecture=text(r"(?:(?:は|は、|の|日本の|日本、|にある))("+"|".join(PREFECTURES)+r")県",opening)
        if prefecture and opening.count("県")==1 and not re.search(r"境|付近|県沖",opening):
            result.append("The source places it in "+PREFECTURES[prefecture]+" Prefecture, Japan.")
        if re.search(r"無人島(?:である|となっている)?[。、]",opening+"。"):
            result.append("The source describes it as an uninhabited island.")
        naming=text(r"(\d{4})年に[^。、]{1,35}により命名された",body)
        if naming:
            result.append("The account dates the naming of the island to "+naming+".")
    elif lang=="ko":
        if re.search(r"무인도(?:이다|로서|다|인)\b",body[:200]):
            result.append("The source describes the island as uninhabited.")
    elif lang=="zh":
        if re.search(r"島上無人居住|岛上无人居住|是[^。，]{0,24}無人島|是[^。，]{0,24}无人岛",body[:240]):
            result.append("The source describes the island as uninhabited.")
        height=text(r"(?:海拔最高點|海拔最高点|最高点海拔|最高點海拔)(?:高度)?(?:為|为)?(\d{1,4})米",body)
        if height and 0<int(height)<5000:
            result.append("Its highest point is listed as "+height+" m above sea level.")
        population=re.search(r"((?:18|19|20)\d\d)年人口(?:為|为)?(\d{1,8})人?[。，]",body)
        if population:
            result.append(f"In {population[1]} the reported population was {int(population[2]):,}.")
    elif lang in ("fr","es","pt","de","ru","ar"):
        patterns={"fr":r"\b(?:est une (?:petite )?île|est un (?:petit )?îlot) (?:rocheu[xse]* )?inhabité",
            "es":r"\b(?:es|recibe) una (?:pequeña )?isla (?:rocosa )?deshabitada","pt":r"\bé uma (?:pequena )?ilha (?:rochosa )?desabitada",
            "de":r"\bist eine (?:kleine,? )?unbewohnte (?:Fels)?[Ii]nsel\b|[.] Die Insel ist unbewohnt[.]",
            "ru":r"(?:—|–|-) (?:небольшой )?необитаемый остров\b|[.] Остров необитаем[.]",
            "ar":"جزيرة غير مأهولة بالسكان"}
        if re.search(patterns[lang],body[:230]):
            result.append("The account describes the island as uninhabited.")
        if lang=="fr":
            result.extend(french(body))
        if lang=="de":
            descriptions={
                "in der tonganischen Inselgruppe Vavaʻu":"It belongs to the Vavaʻu group in Tonga.",
                "liegt in der Landgemeinde Saaremaa im Kreis Saare":"The account places it in Saaremaa Municipality, Saare County, Estonia.",
                "Insel im Stockholmer Schärengarten":"It belongs to the Stockholm Archipelago.",
                "Insel in der Themse":"It is a river island in the Thames.",
                "Insel in der Lagune von Venedig":"It lies in the Venetian Lagoon.",
            }
            for phrase,description in descriptions.items():
                if phrase in body[:350]:
                    result.append(description)
                    break
            area=re.search(r"(?:Die Insel|Sie) (?:hat eine Fläche von|ist|umfasst) (?:etwa |circa |rund )?(\d{1,5}(?:,\d+)?) (ha|km²)(?: groß)?[.,]",body)
            if area and quantity(area[1]):
                result.append("Its reported area is about "+quantity(area[1])+" "+area[2]+".")
        if lang=="es":
            province=clear_name(text(r"perteneciente a la provincia de ([^,.]{2,36}?)(?=[.,]| en )",body))
            if province and " del " not in province and " que " not in province:
                result.append("The account places it in the province of "+province+".")
            sea=text(r"en el (mar Tirreno|mar Mediterráneo|mar Caribe|golfo de México|océano Atlántico|océano Pacífico|océano Índico|mar de China Meridional)\b",body[:280])
            if sea:
                translation={"mar Tirreno":"Tyrrhenian Sea","mar Mediterráneo":"Mediterranean Sea","mar Caribe":"Caribbean Sea","golfo de México":"Gulf of Mexico","océano Atlántico":"Atlantic Ocean","océano Pacífico":"Pacific Ocean","océano Índico":"Indian Ocean","mar de China Meridional":"South China Sea"}
                result.append("It lies in the "+translation[sea]+".")
        if lang=="ru":
            water=text(r"\bв ("+"|".join(RU_WATER)+r")\b",body[:170])
            if water:
                result.append("It lies in "+RU_WATER[water]+".")
    return result
