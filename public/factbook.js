import {regionalReader} from './regional.js';
import {aerial} from './aerial.js';
// Shared state keeps readers on the same page when they come back from an island.
export function createFactbook({$,get,icon,esc,link,modal,fmt,where,kind,coordinate,area,chart,extra,visited,select,selected,atlas,showIndex,bookmark,saved,copy,categoryNotice,rowCategory}) {
  const filters=[
    ['rich','Stories'],['all','All named'],['sights','Ocean sights'],['history','History'],
    ['people','People'],['economy','Livelihoods'],['nature','Nature'],['photos','Photos'],
    ['places','Local sites'],['research','Research'],['picks','Editor’s picks'],['deep','Deep dives'],
    ['fieldwork','Latest finds'],['census','Census'],['languages','Source languages'],['landuse','Mapped land use'],
    ['archives','Local archives'],['naming','Place names'],['gazette','Geographic notes'],['newphotos','New photos'],
    ['shore','New outlines'],['fresh','New coverage'],['status','Habitation · ID'],
    ['detail','Geographic detail'],['location','Location only'],['gaps','Research gaps'],
    ['islanddata','Island records'],['reports','New accounts'],['documents','Name archives'],
    ['trades','Fisheries'],['charts','Historic maps'],['photos2','Field photos'],['nordic','Nordic outlines'],
    ['services','Work & services'],['vicinity','Nearby evidence only'],['accounts','Earlier accounts']
  ];
  const names={...Object.fromEntries(filters),voyage:'Field notes'};
  const state={q:'',page:1,topic:'rich',lang:''};
  const editions='ar ca cs da de el en es et eu fi fr gl hr id is it ja ko lt ms nl nn no pl pt ro ru sl sr sv tr uk vi zh'.split(' ');
  const langName=new Intl.DisplayNames(['en'],{type:'language'});
  let load,debounce,restore=0;
  const cc='https://creativecommons.org/licenses/by-sa/4.0/';
  const credit=(name,url)=>link({name,url});
  const regional=regionalReader({esc,link,fmt});
  const badgeList=p=>p.headline||p.tags?.slice(0,3).join(' · ')||p.topics.filter(t=>t!=='photos').slice(0,3).map(t=>names[t]).join(' · ');
  function result(p) {
    const photo=p.image?'<img loading="lazy" referrerpolicy="no-referrer" alt="" src="'+esc(p.image)+'">':'<span class="symbol">'+icon(p.kind==='ocean'?'waves':p.topics.includes('photos')?'image':'pin')+'</span>';
    const title='<span class="row-info"><b>'+esc(p.name)+'</b><small>'+rowCategory(p)+(where(p).join(' · ')||kind(p))+'</small><small class="tags">'+esc(badgeList(p)||kind(p))+'</small></span>';
    return '<button class="row" data-place="'+esc(p.id)+'">'+photo+title+icon(visited(p.id)?'check':'right')+'</button>';
  }
  async function page(n,offset=0) {
    load?.abort();
    const req=load=new AbortController();
    state.page=n;
    const list=$('guide-list');
    if(!list)return;
    list.setAttribute('aria-busy','true');
    $('book-count').textContent='Searching…';
    try {
      const res=await get('book?'+new URLSearchParams(state),req.signal);
      if(req.signal.aborted||list!==$('guide-list'))return;
      state.page=res.page;
      $('book-count').textContent=fmt(res.total)+' '+(res.total===1?'entry':'entries');
      $('book-prev').disabled=state.page<=1;
      $('book-next').disabled=state.page>=res.pages;
      $('book-page').value=state.page;
      $('book-page').disabled=res.pages<2;
      $('book-page').max=Math.max(1,res.pages);
      $('book-pages').textContent=' / '+fmt(Math.max(1,res.pages));
      list.innerHTML=res.results.map(result).join('')||'<p class="empty">No matches in these categories. Try All named, another category or a shorter search.</p>';
      list.scrollTop=offset;
    } catch(e) {
      if(e.name!=='AbortError'&&list===$('guide-list')){
        $('book-count').textContent='Unavailable';
        list.innerHTML='<p>Couldn’t load the Factbook. Try another collection.</p>';
      }
    } finally {if(req===load)list.removeAttribute('aria-busy');}
  }
  function invalidate(){
    clearTimeout(debounce);
    load?.abort();
    restore=0;state.page=1;
    if(!$('dialog').open||!$('guide-list'))return;
    $('guide-list').setAttribute('aria-busy','true');
    $('book-count').textContent='Updating…';
  }
  function refresh(){
    const counts=atlas().stats.book;
    if(!counts||!$('dialog').open||!$('guide-list'))return;
    for(const el of document.querySelectorAll('[data-total]'))el.textContent=fmt(counts[el.dataset.total]||0);
    for(const btn of document.querySelectorAll('[data-filter]')){
      const key=filters[+btn.dataset.filter][0];
      btn.title=fmt(counts[key]||0)+' entries'+(key==='deep'?' with history, people, livelihoods and nature':'');
    }
    for(const opt of $('book-source').options){
      if(names[opt.value])opt.textContent=names[opt.value]+' · '+fmt(counts[opt.value]||0);
    }
    if(state.topic==='rich'&&!counts.rich){
      state.topic='all';
      for(const btn of document.querySelectorAll('[data-filter]')){
        const on=filters[+btn.dataset.filter][0]==='all';
        btn.setAttribute('aria-pressed',String(on));
        if(on)btn.scrollIntoView({block:'nearest',inline:'nearest'});
      }
    }
    page(1);
  }
  function library(start='',language='') {
    clearTimeout(debounce);
    if(start&&filters.some(([k])=>k===start)){
      Object.assign(state,{topic:start,lang:start==='languages'&&editions.includes(language)?language:'',page:1,q:''});
      restore=0;
    }
    const counts=atlas().stats.book;
    if(!counts)return showIndex();
    if(!counts.rich&&state.topic==='rich')state.topic='all';
    const buttons=[0,12,11,1,3,4,5,6,7,8,9,10,2].map(idx=>{
      const [key,title]=filters[idx];
      return '<button data-filter="'+idx+'" title="'+fmt(counts[key])+' entries'+(key==='deep'?' with history, people, livelihoods and nature':'')+'" aria-pressed="'+(key===state.topic)+'">'+title+'</button>';
    }).join('');
    const other=filters.slice(13).map(([key,label])=>'<option value="'+key+'" '+(key===state.topic&&!state.lang?'selected':'')+'>'+label+' · '+fmt(counts[key])+'</option>').join('')+
      '<optgroup label="Profiles by source language">'+editions.map(k=>[langName.of(k),k]).sort().map(([label,k])=>'<option value="lang-'+k+'" '+(k===state.lang?'selected':'')+'>'+esc(label)+'</option>').join('')+'</optgroup>';
    modal('Island Factbook',`
      <div class="book-stats"><span><b data-total="rich">${fmt(counts.rich||0)}</b> stories &amp; profiles</span><span><b data-total="all">${fmt(counts.all||0)}</b> named entries</span><span><b data-total="photos">${fmt(counts.photos||0)}</b> with imagery</span></div>
      <div class="finder">
        <label>${icon('search')}<input aria-label="Search the Factbook" type="search" id="book-search" placeholder="Island, territory or subject" maxlength="95" autocomplete="off"></label>
        <button id="index-link">${icon('list')}Island index</button>
        <button id="missions-link">${icon('star')}Missions</button>
      </div>
      <div class="book-collections"><select id="book-source" aria-label="Explore new sources"><option value="" disabled ${filters.slice(13).some(([k])=>k===state.topic)?'':'selected'}>New sources</option>${other}</select>
      <div class="filters" role="group" aria-label="Collections">${buttons}</div></div>
      <div id="guide-list"></div>
      <div class="book-footer"><span id="book-count" role="status"></span>
        <form id="book-pager">
          <button id="book-prev" title="Previous page" type="button" disabled>${icon('back')}</button>
          <input id="book-page" type="number" inputmode="numeric" min="1" aria-label="Factbook page" disabled>
          <span id="book-pages"></span>
          <button id="book-next" title="Next page" type="button" disabled>${icon('arrow')}</button>
        </form>
      </div>`);
    $('dialog').classList.add('library');
    $('index-link').onclick=showIndex;
    $('missions-link').onclick=()=>{$('dialog').close();$('progress').click();};
    $('book-search').value=state.q;
    document.querySelector('.library [aria-pressed="true"]')?.scrollIntoView({block:'nearest',inline:'nearest'});
    $('book-search').oninput=e=>{
      state.q=e.target.value;
      restore=0;
      clearTimeout(debounce);
      load?.abort();
      debounce=setTimeout(()=>page(1),180);
    };
    $('book-search').onkeydown=e=>{if(e.key==='Enter'){clearTimeout(debounce);page(1);}};
    function choose(btn) {
      clearTimeout(debounce);
      for(const b of document.querySelectorAll('[data-filter]'))b.setAttribute('aria-pressed',b===btn);
      if(btn)$('book-source').selectedIndex=0;
      state.topic=btn?filters[+btn.dataset.filter][0]:$('book-source').value;
      state.lang=state.topic.startsWith('lang-')?state.topic.slice(5):'';
      if(state.lang)state.topic='languages';
      restore=0;
      page(1);
    }
    for(const btn of document.querySelectorAll('[data-filter]'))btn.onclick=()=>choose(btn);
    $('book-source').onchange=()=>choose(null);
    $('book-prev').onclick=()=>page(state.page-1);
    $('book-next').onclick=()=>page(state.page+1);
    $('book-pager').onsubmit=e=>{e.preventDefault();page(+$('book-page').value||1);};
    $('book-page').onchange=e=>page(Math.max(1,Math.floor(+e.target.value||1)));
    $('guide-list').onclick=async e=>{
      const btn=e.target.closest('[data-place]');
      if(!btn)return;
      restore=$('guide-list').scrollTop;
      if(state.topic==='sights')return;
      e.stopPropagation();
      const place=await select(btn.dataset.place);
      if(place)read(place);
    };
    page(state.page,restore);
  }
  const section=(heading,body)=>body?'<section class="paragraph"><h3>'+esc(heading)+'</h3><p>'+esc(body)+'</p></section>':'';
  const note=html=>'<div class="source-line">'+html+'</div>';
  function editorial(p) {
    if(!atlas().features.some(f=>f.id===p.id))return '';
    return '<p class="opening">'+esc(p.summary)+'</p>'+atlas().features.find(f=>f.id===p.id).sections.map(s=>section(s.title,s.text)).join('');
  }
  function stories(p) {
    const b=p.book||{},a=b.article,v=b.voyage,d=b.dispatch;
    let out=editorial(p);
    if(d)out+='<div class="dispatch"><div class="eyebrow">Pelagos field note</div>'+section(d.title,d.text)+note(d.sources.map(link).join(' · '))+'</div>';
    if(a)out+='<div class="account"><div class="eyebrow">Island profile · 2023</div><p class="opening">'+esc(a.lead)+'</p>'+
      section('People & community',a.people)+section('Work & livelihoods',a.economy)+
      section('History',a.history)+section('Natural world',a.nature)+
      note('Adapted from '+credit(a.title,a.url)+' by '+credit('Wikipedia contributors',a.history_url)+'. Passages selected and grouped by topic from 1 November 2023. '+credit('CC BY-SA 4.0',cc))+'</div>';
    if(v)out+='<div class="account">'+section('From Wikivoyage · '+v.title,v.excerpt)+note('Adapted from '+credit(v.title,v.url)+' by '+credit('Wikivoyage contributors','https://en.wikivoyage.org/w/index.php?action=history&title='+encodeURIComponent(v.title))+'. '+credit('CC BY-SA 4.0',cc))+'</div>';
    return out;
  }
  const siteName=s=>credit(s.name,'https://www.geonames.org/'+s.id+'/')+' <span>'+esc(s.type)+(s.pop?' · '+fmt(s.pop)+' people':s.km!=null?' · '+fmt(s.km)+' km':'')+'</span>';
  function sites(b) {
    const list=b.sites||{},near=b.near;
    const order=['Settlement','Farming','Industry','Maritime','Heritage','Science','Faith','Learning','Health','Transport','Nature','Water'];
    const group=(title,total,items)=>'<div class="site-group"><b>'+esc(title)+(total?' <em>'+fmt(total)+'</em>':'')+'</b><div>'+items.map(s=>'<div>'+siteName(s)+'</div>').join('')+
      (total>items.length?'<button class="more-sites" data-sites="'+esc(title==='Settlements'?'Settlement':title)+'">Browse all '+fmt(total)+icon('right')+'</button>':'')+'</div></div>';
    let out='';
    if(b.sites)out+='<h3>Inside the mapped shoreline</h3>'+note('Selected GeoNames records by category. Counts cover all mapped sites in each category. A listing can be historical. Settlement populations are undated.')+
      order.filter(k=>list[k]).map(k=>group(k==='Settlement'?'Settlements':k,list[k].count,list[k].items)).join('');
    if(near)out+='<h3>Around the island</h3>'+note('Distances from the reference pin. These places may be across the water or on other islands.')+group('Within 25 km',0,near);
    if(out)out+=note(credit('GeoNames','https://www.geonames.org/')+' · '+credit('CC BY 4.0','https://creativecommons.org/licenses/by/4.0/'));
    return out;
  }
  function directory(p,category,offset) {
    let request,timer;
    modal(category==='Settlement'?'Settlements':category,`
      <button id="back-to-island">${icon('back')}${esc(p.name)}</button>
      <div class="finder"><label>${icon('search')}<input type="search" placeholder="Find a place" id="site-query" aria-label="Search local places" maxlength="80"></label></div>
      <div class="source-line">GeoNames points inside this outline. Population counts are undated. Some sites may be historical.</div>
      <div id="site-list"></div>
      <div class="book-footer"><span id="site-total"></span>
        <button id="prev-site">${icon('back')}Previous</button>
        <button id="next-site">Next${icon('arrow')}</button></div>`);
    $('dialog').classList.add('directory');
    const list=$('site-list');
    async function loadPage(n) {
      request?.abort();
      const req=request=new AbortController();
      const params=new URLSearchParams({category,shape:p.shapeId,page:n,q:$('site-query').value});
      try{
        const data=await get('sites?'+params,req.signal);
        if(req.signal.aborted||list!==$('site-list'))return;
        list.innerHTML=data.results.map(s=>'<div>'+siteName(s)+'<small>'+coordinate(s.lat,s.lon,4)+'</small></div>').join('')||'<p>No matching places.</p>';
        $('site-total').textContent=data.total?fmt(data.total)+' places · '+data.page+' / '+fmt(data.pages):'0 places';
        $('prev-site').disabled=data.page===1;
        $('next-site').disabled=data.page>=data.pages;
        $('prev-site').onclick=()=>loadPage(data.page-1);
        $('next-site').onclick=()=>loadPage(data.page+1);
        list.scrollTop=0;
      }catch(e){if(e.name!=='AbortError')list.textContent='This list is unavailable.';}
    }
    $('site-query').oninput=()=>{clearTimeout(timer);timer=setTimeout(()=>{if(list===$('site-list'))loadPage(1);},150);};
    $('back-to-island').onclick=()=>{read(p);$('dialog-body').scrollTop=offset;};
    loadPage(1);
  }
  function research(b) {
    let out='';
    const g=b.ice,e=b.power;
    if(g){
      const land=g.connected?'the island likely joined the mainland by land':'a water gap likely still separated the island from the mainland';
      out+=section('When the seas were lower','The study places the island’s center about '+fmt(g.mainland<10?g.mainland:Math.round(g.mainland))+' km from the nearest mainland coast. At the last glacial maximum, when sea level was roughly 122 m lower, '+land+'.')+
        note('Modeled from a shoreline matched by area and location. '+credit('Weigelt, Jetz & Kreft · 2013','https://zenodo.org/records/4971536'));
    }
    if(e){
      const sig=x=>fmt(Number(x.toPrecision(2)));
      const urban=e.urban?' The estimated urban footprint covers '+(e.urban<.01?'less than 0.01':sig(e.urban))+'% of the mapped land.':'';
      const power=e.kwh?' A separate model puts 2019 electricity consumption at about '+sig(e.kwh>1e6?e.kwh/1e6:e.kwh/1e3)+(e.kwh>1e6?' GWh':' MWh')+'.':'';
      out+=section('Population & energy estimates','LandScan estimates an average presence of about '+sig(e.pop)+' people within the survey outline. This figure includes daytime activity and can differ from a resident census.'+urban+power)+
        note('Model estimates. The dataset gives no reference year for population. '+credit('Ramundo et al. · 2026','https://zenodo.org/records/20427506'));
    }
    if(b.daylight)out+='<h3>Daylight at the solstices</h3><div class="sun">'+b.daylight.map((n,i)=>'<div><span>'+(i?'December':'June')+'</span><span class="hours"><i style="width:'+(n/14.4)+'%"></i></span><b>'+Math.floor(n/60)+'h '+String(n%60).padStart(2,'0')+'m</b></div>').join('')+'</div>'+note('Approximate daylight at the pin, assuming a flat horizon and ignoring atmospheric refraction.');
    return out;
  }
  function territory(b) {
    const t=b.territory;
    if(!t)return '';
    return '<div class="country-notes"><div class="eyebrow">Territory context</div><h3>'+esc(t.name)+'</h3>'+
      note('These records cover the whole territory. Individual islands may differ. Language shares may include multiple responses or refer to a language spoken at home.')+
      [['Languages',t.languages],['Industries',t.industries],['Agriculture',t.agriculture]].filter(([,v])=>v).map(([name,v])=>'<p><b>'+name+'</b> '+esc(v)+'</p>').join('')+
      note(credit('CIA · The World Factbook',t.url)+' · Archive of 22 January 2026')+'</div>';
  }
  function figure(p) {
    return '<figure><a href="'+esc(p.creditUrl)+'" target="_blank" rel="noopener"><img referrerpolicy="no-referrer" src="'+esc(p.image)+'" alt="'+esc(p.file||p.name)+'"></a><figcaption>'+
      (p.evidence?esc(p.caption)+' · '+credit(p.evidence,p.evidenceUrl)+'<br>':p.id==='n4046132'?'Pigeon guillemots on Buldir · ':p.file?'Related image · ':'')+credit(p.artist||p.credit,p.creditUrl)+(p.licenseUrl?' · '+credit(p.license||'License',p.licenseUrl):'')+'</figcaption></figure>';
  }
  function opposite(p){
    const other=p.card?.opposite;
    return other?section('Across the planet',other.text)+'<button class="jump-across" data-place="'+esc(other.id)+'">'+icon('globe')+'Visit '+esc(other.name)+icon('arrow')+'</button>':'';
  }
  function refreshReferences(p){
    if($('reader-opposite'))$('reader-opposite').innerHTML=opposite(p);
  }
  function read(p) {
    if(!p)return;
    const b=p.book||{};
    const t=atlas().features.find(f=>f.id===p.id);
    const base={...p,sections:t?(p.sections||[]).filter(s=>!t.sections.some(o=>o.title===s.title)):p.sections};
    const lead=p.image?p:b.alternate;
    const landscape=lead?figure(lead):'<div class="read-chart">'+chart(p)+'</div>';
    const body=stories(p)+regional.material(b.local);
    const lacksEvidence=!t&&!b.article&&!b.dispatch&&!b.voyage&&(b.local?.life?.scope==='nearby'||(!b.local?.life?.people&&!b.local?.life?.economy))&&!b.local?.article?.people&&!b.local?.article?.economy&&!b.local?.registers?.some(r=>r.status);
    const coverage=lacksEvidence?note('The atlas has no verified local account of residents or livelihoods for this entry. Missing data do not imply that an island is uninhabited.'):'';
    const record=p.card;
    const measures=record?.remote!=null?`<div class="data-line">
      <div><b>${esc(record.category)}</b><small>Classification</small></div>
      <div><b>${record.remote} / 100</b><small>Remoteness</small></div>
      <div><b>${record.size!=null?record.size+' / 100':b.local?.outline?'Provisional':'Point only'}</b><small>${record.size!=null?'Size rank':'Shoreline'}</small></div>
    </div><div class="source-line">Rounded percentiles compare distance to a GeoNames town across all pins and land area across all mapped shorelines. Higher means farther or larger.</div>`:'';
    modal('Island Factbook',`<div class="reading">
      <div class="read-bar">
        <button id="return-book">${icon('back')}Browse</button>
        <button id="read-pin" title="Show on map">${icon('globe')}Map</button>
        <button id="read-save" aria-label="Save place">${icon('bookmark')}</button>
        <button id="read-copy" title="Copy reading link">${icon('share')}</button>
      </div>
      <div class="read-title"><div class="eyebrow">${record?esc(record.number)+' · ':''}${kind(p)} · <span class="read-coordinates">${coordinate(p.lat,p.lon,3)}</span></div>
        <h2>${esc(p.name)}</h2><div class="where">${[...where(p),p.area?esc(area(p.area)):''].filter(Boolean).join(' · ')}</div></div>
      <div id="reader-category">${categoryNotice(p,true)}</div>
      <div class="landscape">
        <div class="pictured">${landscape}</div>
        <div class="from-above" role="img" aria-label="Satellite view centered on the atlas marker" hidden></div>
        <div class="aerial-controls" hidden>
          <button type="button" aria-pressed="false">Satellite view</button>
          <button type="button" aria-label="Zoom satellite view out" hidden>−</button>
          <button type="button" aria-label="Zoom satellite view in" hidden>+</button>
          <span class="aerial-source source-line" hidden>${credit('Imagery © Esri and contributors','https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9')}</span>
        </div>
      </div>
      <div class="read-text">${body||'<p class="opening">'+esc(p.summary)+'</p>'}${regional.languages(b.local)}${coverage}
        ${b.tags?.length?'<div class="connections"><div class="eyebrow">Explore other islands by subject</div><div class="filters">'+b.tags.map(t=>'<button data-subject="'+esc(t)+'">'+esc(t)+icon('arrow')+'</button>').join('')+'</div></div>':''}
        ${p.image&&b.alternate?figure(b.alternate):''}
        ${sites(b)}${regional.port(b.port)}${research(b)}
        <div id="reader-opposite">${opposite(p)}</div>
        ${territory(b)}
        <div class="eyebrow">Atlas record</div>
        ${measures}
        ${!t&&body?'<p>'+esc(p.summary)+'</p>':''}
        ${extra(base,p.facts||[])}
      </div>
    </div>`);
    $('dialog').classList.add('reader');
    aerial(p,document.querySelector('.reading .landscape'));
    for(const btn of document.querySelectorAll('[data-sites]'))btn.onclick=()=>directory(p,btn.dataset.sites,$('dialog-body').scrollTop);
    for(const btn of document.querySelectorAll('[data-subject]'))btn.onclick=()=>{
      Object.assign(state,{topic:'rich',page:1,q:btn.dataset.subject,lang:''});
      restore=0;
      library();
    };
    const refresh=()=>$('read-save').setAttribute('aria-pressed',String(saved.some(s=>s.id===p.id)));
    refresh();
    $('read-save').onclick=()=>{bookmark();refresh();};
    $('read-pin').onclick=()=>{$('dialog').close();if(!document.querySelector('aside.detail'))$('expand').click();};
    $('return-book').onclick=library;
    $('read-copy').onclick=async()=>{
      await copy(location.href.split('#')[0]+'#read/'+encodeURIComponent(p.id));
      if($('read-copy'))$('read-copy').innerHTML=icon('check');
    };
    $('dialog-body').scrollTop=0;
  }
  return {library,read,invalidate,refresh,refreshReferences,localNote:regional.localNote};
}
