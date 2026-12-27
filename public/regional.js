// Keep attribution and the limits of a match beside the evidence.
const LANGUAGE=new Intl.DisplayNames(['en'],{type:'language'});
const langName=lang=>{try{return LANGUAGE.of(lang);}catch{return lang;}};
const OSM='https://www.openstreetmap.org/';
const cc='https://creativecommons.org/licenses/by-sa/4.0/';
const odbl='https://opendatacommons.org/licenses/odbl/1-0/';
export function regionalReader({esc,link,fmt}) {
  const credit=(name,url)=>link({name,url});
  const note=html=>'<div class="source-line">'+html+'</div>';
  const mapped=credit('© OpenStreetMap contributors',OSM+'copyright')+' · '+credit('ODbL 1.0',odbl);
  const badge=label=>'<div class="eyebrow">'+esc(label)+'</div>';
  function attribution(a) {
    return 'Adapted from '+credit(a.title,a.url)+' by '+credit(langName(a.lang)+' Wikipedia contributors',a.history_url)+' · '+esc(a.revision||'1 Nov 2023')+' · '+credit('CC BY-SA 4.0',cc);
  }
  function registry(r) {
    const license={CA:credit('OGL Canada','https://open.canada.ca/en/open-government-licence-canada'),QC:credit('CC BY 4.0','https://creativecommons.org/licenses/by/4.0/'),US:'Public domain',ID:credit('Cahya DSN · MIT','https://github.com/cahyadsn/wilayah/blob/master/db/wilayah_pulau.sql')};
    return credit(r.source+' · '+r.identifier,r.link)+' · '+license[r.kind];
  }
  function localNote(d,via) {
    if(via==='port')return '<div class="note-source">'+credit('NGA · World Port Index · Oct 2026','https://msi.nga.mil/Publications/WPI')+'</div>';
    if(!d)return '';
    let text='';
    if(via==='local')text=attribution(d.article||d.stub);
    if(via==='maps')text=credit('USGS · '+d.maps.quad+' · '+d.maps.maps[0].year,d.maps.maps[0].url);
    if(via==='archive')text=archive(d.archive);
    if(via==='poi')text=directory+' · '+esc(d.poi.items[0].sources);
    if(via==='osm')text=mapped;
    if(via==='life')text=d.life.sources.map(link).join(' · ')+(d.outline?' · '+mapped:'');
    if(via.startsWith('register'))text=registry(d.registers[+via.slice(8)]);
    return text?'<div class="note-source">'+text+'</div>':'';
  }
  function article(a,stub) {
    const language=langName(a.lang);
    const original=[['',a.lead],['People & community',a.people],['Work & livelihoods',a.economy],['History',a.history],['Natural world',a.nature]]
      .filter(([,v])=>v).map(([k,v])=>(k?'<h3>'+k+'</h3>':'')+'<p dir="auto" lang="'+esc(a.lang)+'">'+esc(v)+'</p>').join('');
    const intro=a.english?'<p class="opening">'+esc(a.english)+'</p>':'';
    const text=a.english?'<details class="original" '+(stub?'':'open')+'><summary>Read in '+esc(language)+'</summary>'+original+'</details>':original;
    const extra=stub?(a.lang==='ceb'||a.lang==='sv'?'Short geographic record. Many entries were generated automatically and may use older boundaries. ':'Short geographic record. '):'';
    const match=a.method+(a.offset_km!=null?' · '+fmt(+a.offset_km.toFixed(2))+' km between pins':'');
    return '<div class="account local-article">'+badge((stub?(a.score===1?'Administrative location':'Geographic note'):'Island profile')+' · '+language)+
      '<h3 dir="auto">'+esc(a.title)+'</h3>'+intro+text+note(extra+(a.english?(a.revision?'Selected facts adapted in English. ':'Selected facts translated by rule. '):'')+attribution(a)+
      '<br>Matched by '+esc(match)+' · '+credit('Translate full article to English','https://translate.google.com/translate?sl=auto&tl=en&u='+encodeURIComponent(a.url)))+'</div>';
  }
  const archive=a=>'Adapted from '+credit(a.source,a.url)+' · '+credit('CC BY 4.0',a.license);
  const directory=credit('Overture Maps · Dec 2026','https://docs.overturemaps.org/attribution/');
  function material(d) {
    if(!d)return '';
    const life=d.life;
    let out='';
    if(life)out+='<div class="dispatch local-life">'+badge(life.scope==='nearby'?'Nearby archive · '+fmt(life.nearest_km)+' km':life.scope==='provisional'?'Provisional match':life.population!=null?'Census · '+life.year:'Local archive')+
      '<h3>'+esc(life.title)+'</h3><p>'+esc(life.text)+'</p>'+note(life.sources.map(link).join(' · ')+(d.outline?' · '+mapped:''))+'</div>';
    if(d.article)out+=article(d.article,false);
    if(d.archive){
      const a=d.archive;
      out+='<div class="account">'+badge('Name archive · '+a.year)+'<h3 dir="auto">'+esc(a.title)+'</h3><p>'+esc(a.history)+'</p>'+
        note(archive(a)+'<br>Matched by '+esc(a.method)+(a.offset_km!=null?' · '+fmt(Math.round(a.offset_km*1000))+' m between pins':''))+'</div>';
    }
    if(d.maps){
      const m=d.maps;
      out+='<div class="account">'+badge('Historical topographic maps')+'<h3>'+esc(m.quad)+', '+esc(m.state)+'</h3><p>Compare the shores and place names around '+esc(m.title)+' on the USGS quadrangle sheet.</p>'+
        note(m.maps.map(t=>credit(t.year+' · 1 ∶ '+fmt(t.scale)+' · PDF',t.url)).join('<br>'))+
        note('GNIS '+esc(m.gnis)+' · '+fmt(m.metres)+' m between pins. Sheet dates do not establish when the name first appeared.')+'</div>';
    }
    if(d.poi){
      const nearby=d.poi.scope==='nearby';
      const title=nearby?'Nearby places':d.poi.scope==='provisional'?'Inside a provisional outline':'Inside the shoreline';
      out+='<div class="account">'+badge(title)+'<h3>Work &amp; services</h3>'+
        d.poi.items.map(x=>'<p dir="auto">'+credit(x.name,OSM+'?mlat='+x.lat+'&mlon='+x.lon+'#map=17/'+x.lat+'/'+x.lon)+' · '+esc(x.category)+'</p>'+
          note(fmt(x.metres)+' m from pin · '+esc(x.sources.replaceAll(',',', ')))).join('')+
        note(directory+'<br>'+(nearby?'These sites may be across water. ':'')+'Directory listings can change and do not establish employment or permanent residence.')+'</div>';
    }
    if(d.registers)out+='<div class="account registers">'+badge('Place names & records')+d.registers.map(r=>
      '<h3 dir="auto">'+esc(r.title)+'</h3><p>'+esc(r.text)+'</p>'+note(registry(r)+'<br>Matched by name and location · '+fmt(Math.round(r.km*1000))+' m between pins')).join('')+'</div>';
    if(d.uses||d.outline) {
      const outline=d.outline?credit('Provisional outline',OSM+d.outline)+' matched around one gazetteer pin. The linked object may be the surrounding lake. ':'';
      const tiles=(d.uses||[]).map(r=>'<div><b>'+fmt(r.count)+'</b><span>'+esc(r.category)+'</span></div>').join('');
      const named=(d.uses||[]).filter(r=>r.name&&r.ref).map(r=>credit(r.name,OSM+r.ref)+' ('+esc(r.category.toLowerCase())+')').join(' · ');
      out+='<div class="account local-map">'+badge(tiles?'Inside the outline':'Shoreline record')+
        (tiles?'<h3>Buildings & land use</h3><div class="usage">'+tiles+'</div>'+note(named)+note('Counts of map features can include multiple records for a single site. Buildings alone cannot establish who lives or works here.'):'')+
        note(outline+mapped)+'</div>';
    }
    if(d.stub)out+=article(d.stub,true);
    return out;
  }
  function languages(d) {
    if(!d?.links)return '';
    return '<details class="original languages"><summary>More languages · '+fmt(d.links.length)+'</summary>'+note('Article links from Wikidata. These pages may have changed.')+note(d.links.map(([lang,title])=>credit(langName(lang)+' · '+title,'https://'+lang+'.wikipedia.org/wiki/'+encodeURIComponent(title.replaceAll(' ','_')))).join('<br>'))+'</details>';
  }
  function port(p) {
    if(!p)return '';
    const fields=[p.size,p.kind,p.use].filter(Boolean).map(esc).join(' · ');
    const reports=[p.facilities.length?'Reported facilities and services include '+p.facilities.join(', ')+'.':'',
      p.repair&&p.repair!=='None'?'The index rates ship repairs here as “'+p.repair.toLowerCase()+'”.':''].filter(Boolean).join(' ');
    return '<div class="account maritime">'+badge('Closest port in the World Port Index')+
      '<h3>'+esc(p.name)+', '+esc(p.country)+'</h3>'+note(fmt(p.km<10?p.km:Math.round(p.km))+' km from the pin'+(fields?' · '+fields:''))+
      (reports?'<p>'+esc(reports)+'</p>':'')+note('Straight-line distance, including over land. Port activities describe regional infrastructure. The index omits many smaller ports.'+
      '<br>'+credit('NGA · WPI '+p.id+' · Oct 2026','https://msi.nga.mil/Publications/WPI')+' · '+credit('Map this port','https://www.openstreetmap.org/?mlat='+p.lat+'&mlon='+p.lon+'#map=12/'+p.lat+'/'+p.lon))+'</div>';
  }
  return {material,languages,localNote,port};
}
