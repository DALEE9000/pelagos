"""Interpret typed fields from the Norwegian Directorate of Fisheries."""
import calendar
from datetime import datetime,timezone,timedelta
from urllib.parse import urlencode

source='https://www.fiskeridir.no/areal-og-miljo/kystnaere-fiskeridata'
api='https://gis.fiskeridir.no/server/rest/services/Yggdrasil/Kystn%C3%A6re_fiskeridata/MapServer/'
fish={
    '2524 REKE':'shrimp','611 SILD':'herring','1022 TORSK':'cod','1032 SEI':'saithe',
    '2013 MAKRELL':'mackerel','615 BRISLING':'sprat','1027 HYSE':'haddock','2312 RØDSPETTE':'plaice',
    '1611 HESTMAKRELL':'horse mackerel','2311 KVEITE':'halibut','1051 LYSING':'hake',
    '2411 BREIFLABB':'monkfish','2202 UER':'redfish','2532 KRABBE TASKE':'brown crab',
    '2542 HUMMER':'lobster','2541 SJØKREPS':'Norway lobster','2221 ROGNKJEKS':'lumpfish',
    '1034 LYR':'pollack','1023 LANGE':'ling','1021 BROSME':'tusk','2539 ANNEN KRABBE':'crab',
    '412 PIGGHÅ':'spiny dogfish','2354 PIGGVAR':'turbot','1024 BLÅLANGE':'blue ling',
    '1711 GRÅSTEINBIT':'Atlantic wolffish','2341 TUNGE':'sole',
}
gear={
    10:'seine nets',11:'purse seines',12:'beach seines',14:'light-assisted purse seines',
    15:'light-assisted beach seines',20:'gillnets',21:'drift nets',22:'set gillnets',
    30:'hooks',31:'floating lines',32:'fishing lines',33:'handlines or jigs',35:'automated longlines',
    41:'fyke nets',42:'pots',43:'bag nets',50:'trawls',51:'bottom trawls',55:'shrimp trawls',
    61:'seines or trawls',
}
months={m:calendar.month_name[i] for i,m in enumerate('JAN FEB MAR APR MAI JUN JUL AUG SEP OKT NOV DES'.split(),1)}
farmed={
    'Laks':'salmon','Ørret':'trout','Regnbueørret':'rainbow trout','Blåskjell':'blue mussels',
    'Torsk':'cod','Kveite':'halibut','Røye':'Arctic char','Kamskjell':'scallops','Hummer':'lobster',
    'Sukkertare (oppdrett)':'sugar kelp','Butare':'winged kelp','Søl':'dulse','Lyr':'pollack',
}

def position(m,heading):
    if m<50:return 'within 50 m of the marker'
    cardinal=['north','northeast','east','southeast','south','southwest','west','northwest'][int((heading+22.5)%360//45)]
    distance=f'{round(m/10)*10} m' if m<995 else f'{m/1000:.2f} km'
    return f'about {distance} {cardinal} of the marker'

def year(value):
    if not value or value < -315619200000 or value>1798761599999:return ''
    dt=datetime(1970,1,1,tzinfo=timezone.utc)+timedelta(milliseconds=value)
    return str(dt.year) if 1960<=dt.year<=2026 else ''

def make(rows):
    for layer,dm,heading,r in sorted(rows,key=lambda s:s[1]):
        pos=position(dm,heading)
        if layer=='aqua':
            if r['status_lokalitet']!='AKTIV' or not r['navn'] or not r['lokalitet_url_ekstern']:continue
            name=r['navn'].title()
            choices=[farmed[w] for w in (r['til_arter'] or '').split(', ') if w in farmed]
            if not choices:continue
            species=' and '.join(choices[:2])
            hook=f'Norway’s aquaculture register lists {name}, a site approved for {species}, {pos}.'
            if len(hook)>155:hook=f'Norway’s aquaculture register lists a site approved for {species} {pos}.'
            body=f'At {name}, {pos}, the aquaculture licence covers {species}. A registered licence does not establish production or employment on the island.'
            ref=[dict(name=f"Directorate of Fisheries · Aquaculture {r['loknr']}",url=r['lokalitet_url_ekstern'])]
            yield dm,hook,'Nearby aquaculture',body,ref
            continue
        if r['art_norsk_1'] not in fish or not r['stedsnavn']:continue
        name=' '.join(r['stedsnavn'].split()).strip('. -')
        if len(name)<2 or name.casefold() in {'ingen','ukjent','null','ingen navn','ikke angitt'}:continue
        if name.isupper():name=name.title()
        target=fish[r['art_norsk_1']]
        method=gear.get(r['fiskeri_redskap_1'])
        start=months.get(r['tidsstart_1'])
        end=months.get(r['tidsstopp_1'])
        when=''
        if start and end:
            if start==end:when=' in '+start
            elif (start,end)==('January','December'):when=' year-round'
            else:when=f' from {start} through {end}'
        reported=year(r.get('dato'))
        revised=year(r.get('oppdatert'))
        date=f' The entry dates to {reported}' if reported else ''
        if date and revised and revised>reported:date+=f', with an update in {revised}'
        if date:date+='.'
        if dm<=.01:
            phrase='overlaps the marker'
        elif dm<50:
            phrase='comes within 50 m of the marker'
        else:
            phrase='reaches a point '+pos
        hook=f'The mapped {target} fishing ground at {name} {phrase}.'
        if len(hook)>155:hook=f'A mapped Norwegian fishing ground for {target} {phrase}.'
        if len(hook)<80:hook=hook[:-1]+f'. The survey lists {method}.' if method else hook.replace('mapped','mapped Norwegian coastal')
        action=' using '+method if method else ''
        body=f'Norway’s coastal survey records fishing for {target}{action}{when} at {name}. The mapped fishing area {phrase}.{date} This records use of nearby waters and does not establish island jobs or current fishing rules.'
        # Use a name query, since ArcGIS numeric object IDs can change across releases.
        quoted=r['stedsnavn'].replace("'","''")
        params={'where':"stedsnavn='"+quoted+"'","outFields":"stedsnavn,dato,oppdatert,art_norsk_1,fiskeri_redskap_1,tidsstart_1,tidsstopp_1","returnGeometry":"false","f":"pjson"}
        refs=[dict(name='Norwegian Directorate of Fisheries · Coastal survey',url=source),
              dict(name='Fishing record · '+name,url=api+str(layer)+'/query?'+urlencode(params))]
        yield dm,hook,'Fishing grounds nearby',body,refs
