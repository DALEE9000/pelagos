"""Reader additions shared between desktop and static profile builds."""
import json,zlib
def attach(c,p):
    row=c.execute('select record from discoveries where key=?',(p['id'],)).fetchone()
    if row:apply(p,json.loads(zlib.decompress(row[0])))
def apply(p,d):
    book=p['book']
    local=book.setdefault('local',{})
    outline=d.pop('geometry',None)
    if outline is not None:
        p['geometry']=outline
        p['summary']=p['summary'].split(' No individual coastline')[0]+' The boundary follows a provisional OpenStreetMap match.'
        p['sources'].extend([dict(name='Provisional outline · © OpenStreetMap contributors',url='https://www.openstreetmap.org/'+d['outline']),
            dict(name='Outline license · ODbL',url='https://www.openstreetmap.org/copyright'),
            dict(name='Download provisional outline · GeoJSON',url='/api/geometry?id='+p['id'])])
    if 'article' in d:
        local.pop('stub',None)
    local.update(d)
    if m:=d.get('media'):
        photo={k:m[k] for k in ('image','credit','creditUrl','license','licenseUrl','file','source','shared','thumb','caption','evidence','evidenceUrl','artist','relation')}
        if p.get('image'):book['alternate']=photo
        else:p.update(photo)
    additions=[]
    def add(title,text,via):
        if not text:return
        if len(text)>205:text=text[:201].rsplit(' ',1)[0].rstrip(',.')+'…'
        additions.append(dict(title=title,text=text,via=via))
    life=d.get('life')
    if life and life['scope']!='nearby':add(life['title'],life['hook'],'life')
    if a:=d.get('article'):add('Island account',a.get('english') or a['lead'],'local')
    if a:=d.get('archive'):add('Name in the archives',a['history'],'archive')
    if m:=d.get('maps'):
        years=' and '.join(str(n['year']) for n in m['maps'])
        add('Survey archive',f"The USGS places {m['title']} on the {m['quad']} sheet. Open the {years} survey maps in the Factbook to inspect the surrounding landscape.",'maps')
    if life and life['scope']=='nearby':add(life['title'],life['hook'],'life')
    if uses:=d.get('uses'):
        examples=', '.join(x['category'].lower()+' ('+str(x['count'])+')' for x in uses[:4])
        add('Mapped features','OpenStreetMap records '+examples+' within the '+('provisional ' if outline else '')+'outline. These features cannot establish year-round residence.','osm')
    if poi:=d.get('poi'):
        x=poi['items'][0]
        place={'inside':'inside this mapped shoreline','provisional':'within this provisional outline','nearby':f"about {x['metres']:,} m from the pin, possibly across water"}[poi['scope']]
        add('Local directory' if poi['scope']!='nearby' else 'Nearby places',f"Overture Maps lists {x['name']} ({x['category']}) {place}.",'poi')
    if outline and not additions:add('Shoreline match',p['summary'],'osm')
    if additions:
        notes=p['card']['notes']
        p['card']['notes']=(additions+notes)[:10]
