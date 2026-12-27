import {createMap, coordinate, rings} from './map.js';
import {wrap,rad} from './globe.js';
import {createFactbook} from './factbook.js';

const $ = id=>document.getElementById(id);
const paths={
  globe:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2C6 7 6 17 12 22 18 17 18 7 12 2Z',
  book:'M12 6C9 4 6 4 2 4v15c4 0 7 0 10 2 3-2 6-2 10-2V4c-4 0-7 0-10 2ZM12 6v15',
  bookmark:'M6 3h12a1 1 0 0 1 1 1v17l-7-4.5L5 21V4a1 1 0 0 1 1-1Z',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
  close:'M6 6l12 12M6 18 18 6',
  star:'M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4ZM5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  plus:'M12 5v14M5 12h14',minus:'M5 12h14',
  layers:'M2 7 12 2 22 7 12 12ZM2 12l10 5 10-5M2 17l10 5 10-5',
  target:'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM12 1v3m0 16v3M1 12h3m16 0h3',
  type:'M5 8V5h14v3M12 5v14m-4 0h8',
  outline:'M11 2l9 5 2 6-4 6-9 2-7-7 2-4 5-2Z',
  image:'M4 3h16q2 0 2 2v14q0 2-2 2H4q-2 0-2-2V5q0-2 2-2ZM2 16l6-5 4 4 4-4 6 5M16 7h.1',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 11v6m0-10h.01',
  shuffle:'M3 6h2c7 0 7 12 14 12h2m-3-3 3 3-3 3M3 18h2q3 0 5-3m4-6q2-3 5-3h2m-3-3 3 3-3 3',
  pin:'M19.5 10c0 5-7.5 12-7.5 12S4.5 15 4.5 10a7.5 7.5 0 0 1 15 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  copy:'M9 8h10q2 0 2 2v10q0 1-1 1H10q-2 0-2-2V9q0-1 1-1ZM4 16H3V4q0-1 1-1h12v1',
  ext:'M14 3h7v7M21 3 10 14M9 5H4q-1 0-1 1v14q0 1 1 1h14q1 0 1-1v-5',
  right:'M9 5l7 7-7 7',
  back:'M20 12H4M11 5l-7 7 7 7',
  arrow:'M4 12h16M13 5l7 7-7 7',
  check:'M4 12l5 5L20 6',
  list:'M9 6h12M9 12h12M9 18h12M3 6h.75M3 12h.75M3 18h.75',
  share:'M9 14l6-4M11 7 13 5a4.5 4.5 0 1 1 6 6l-3 3M13 17l-2 2a4.5 4.5 0 1 1-6-6l3-3',
  waves:'M2 7q2-2 5 0t5 0 5 0 5 0M2 12q2-2 5 0t5 0 5 0 5 0M2 17q2-2 5 0t5 0 5 0 5 0',
};
const icon=name=>'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
for (const el of document.querySelectorAll('[data-icon]')) {
  if(el.tagName==='BUTTON') el.setAttribute('aria-label',el.textContent.trim()||el.title);
  el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon));
}
const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link=(s)=>/^(https?:\/\/|\/api\/geometry\?)/i.test(s.url)?'<a href="'+escape(s.url)+'" target="_blank" rel="noopener">'+escape(s.name)+icon('ext')+'</a>':'';
const fmt=n=>Number(n).toLocaleString('en-US',{maximumFractionDigits:2});
const area=n=>n<.000001?'<1 m²':n<.01?fmt(n*1e6)+' m²':fmt(n)+' km²';
const where=p=>[...new Set([p.country,p.region].filter(Boolean))].map(escape);
const kind=p=>p.kind==='feature'?'Geographic feature':p.kind==='ocean'?'Ocean sight':p.kind==='archipelago'?'Archipelago':p.scope==='ice'&&p.tag==='Ice rise'?'Ice rise':'Island';
const compact=matchMedia('(max-width:760px)');
const hash=()=>{try{return decodeURIComponent(location.hash.slice(1));}catch{return '';}};

function stored(key) {
  try {return JSON.parse(localStorage.getItem('pelagos.'+key))||[];} catch {return [];}
}
function save(key,items) {
  try {localStorage.setItem('pelagos.'+key,JSON.stringify(items));}
  catch {notify('Storage unavailable. Changes last for this session.');}
}
function snapshot(p) {
  const {id,name,kind,region,country,lat,lon,image,scope,confidence}=p;
  return {id,name,kind,region,country,lat,lon,image,scope,confidence};
}
import {get,hosted,getScopes,setScopes,getRatings,setRatings} from './data-api.js';
let notice;
function notify(text) {
  $('toast').textContent=text;
  $('toast').hidden=false;
  clearTimeout(notice);
  notice=setTimeout(()=>$('toast').hidden=true,2500);
}
async function copy(value) {
  try {await navigator.clipboard.writeText(value);notify('Copied to clipboard');}
  catch {prompt('Copy this text',value);}
}

const map=createMap(p=>select(p,false,true));
let atlas={features:[],stats:{},sources:[]},selected,detail=false,seq=0;
const journal=stored('journal'), saved=stored('saved');
const categories={
  ocean:'Ocean',freshwater:'Lakes & rivers',ice:'Ice',
  historical:'Historical',other:'Other features',quarantine:'Quarantine'
};
const categoryKeys=Object.keys(categories);
const geographic=categoryKeys.slice(0,-1);
const levels={atlas:'Unrated',verified:'Verified',probable:'Probable',unresolved:'Unresolved'};
const regular=['atlas','verified'];
const quarantineOnly=()=>getScopes().length===1&&getScopes()[0]==='quarantine';
const standard=()=>getRatings().join()===regular.join();
const sight=p=>p.kind==='ocean'&&p.scope!=='quarantine';
const category=p=>sight(p)?'Ocean sight':categories[p.scope]||kind(p);
const outside=p=>p.scope&&!sight(p)&&(!getScopes().includes(p.scope)||p.scope!=='quarantine'&&!getRatings().includes(p.confidence||'atlas'));
const rowCategory=p=>{
  const display=p.confidence?levels[p.confidence]:p.scope&&!sight(p)&&(p.scope!=='ocean'||outside(p))?category(p):'';
  return display?'<span class="row-category '+escape(p.confidence)+'">'+escape(display)+'</span>':'';
};

function categoryNotice(p,reader=false){
  if(!p.scope&&!p.review)return '';
  const flagged=p.scope==='quarantine',review=p.review;
  const label='<span class="scope-tag">'+escape(category(p))+'</span>'+
    (p.confidence?'<span class="review-status rating '+escape(p.confidence)+'">'+levels[p.confidence]+'</span>':review?'<span class="review-status">Reviewed record</span>':'');
  const hidden=outside(p)?'<div class="scope-hidden">Outside your filters <button type="button" data-include="'+escape(p.scope)+'" data-level="'+escape(p.confidence||'atlas')+'">Show in results</button></div>':'';
  let detail='';
  if(review){
    const {reason,source,originalName,originalLat,originalLon}=review;
    const original=[originalName,Number.isFinite(originalLat)&&Number.isFinite(originalLon)?coordinate(originalLat,originalLon,4):''].filter(Boolean);
    const attribution=typeof source==='string'&&/^https?:\/\//i.test(source)?link({name:'Review source',url:source}):
      typeof source==='object'&&source?.url?link({name:source.name||'Review source',url:source.url}):escape(source);
    detail='<div class="review-copy">'+escape(reason||'This entry needs further review.')+
      (original.length?'<small>Original record · '+escape(original.join(' · '))+'</small>':'')+
      (attribution?'<small class="review-refs">'+attribution+(review.source2?link({name:'Second source',url:review.source2}):'')+'</small>':'')+'</div>';
  }else if(flagged)detail='<div class="review-copy">This entry needs further review. Its name or position may be unreliable.</div>';
  if(!reader&&!detail&&!hidden&&(!p.scope||p.scope==='ocean'||sight(p)))return '';
  return '<div class="category-note'+(flagged?' flagged':'')+'" role="note">'+label+hidden+detail+'</div>';
}

function scopeControls(){
  return '<div class="scope-title"><strong>Island categories</strong><button type="button" data-scope-action="all">Select all</button></div>'+
    '<div class="scope-set" role="group" aria-label="Island categories">'+geographic.map(k=>
      '<div class="scope-line'+(k==='quarantine'?' flagged':'')+'"><label>'+
        '<input type="checkbox" data-scope="'+k+'" aria-label="'+categories[k]+'">'+categories[k]+
        '<small data-scope-count="'+k+'"></small></label>'+
        '<button type="button" data-only="'+k+'" aria-label="Show only '+categories[k]+'">Only</button></div>').join('')+
    '</div><div class="scope-title confidence-title"><strong>Location confidence</strong><button type="button" data-scope-action="default">Reset</button></div>'+
    '<div class="scope-set confidence-set" role="group" aria-label="Location confidence">'+
    Object.entries(levels).map(([k,title])=>{
      const unresolved=k==='unresolved';
      return '<div class="scope-line '+k+'"><label><input type="checkbox" '+(unresolved?'data-scope="quarantine"':'data-rating="'+k+'"')+' aria-label="'+title+'"><span>'+title+'</span>'+
        '<small data-rating-count="'+k+'"></small></label><button type="button" '+(unresolved?'data-only="quarantine"':'data-rating-only="'+k+'"')+' aria-label="Show only '+title+'">Only</button></div>';
    }).join('')+'</div><div class="scope-hint" role="status"></div>';
}
$('map-categories').innerHTML=$('book-categories').innerHTML=scopeControls();
function syncScopes(message=''){
  const scopes=getScopes();
  const counts=atlas.stats.available||{};
  const ratings=getRatings();
  for(const el of document.querySelectorAll('[data-rating]'))el.checked=!quarantineOnly()&&ratings.includes(el.dataset.rating);
  for(const el of document.querySelectorAll('[data-rating-count]')){
    const n=atlas.stats.ratings?.[el.dataset.ratingCount];
    el.textContent=n==null?'':fmt(n);
  }
  for(const input of document.querySelectorAll('[data-scope]'))input.checked=scopes.includes(input.dataset.scope);
  for(const count of document.querySelectorAll('[data-scope-count]')){
    const n=counts[count.dataset.scopeCount];
    count.textContent=n==null?'':fmt(n);
  }
  const label=quarantineOnly()?'Unresolved':ratings.length===1&&!scopes.includes('quarantine')?levels[ratings[0]]:scopes.length===1?categories[scopes[0]]:scopes.length===categoryKeys.length?'All categories':scopes.length+' categories';
  $('scope-open').querySelector('span').textContent=label;
  $('scope-open').setAttribute('aria-label','Island categories · '+label);
  $('layers').classList.toggle('custom-layers',scopes.length!==1||scopes[0]!=='ocean'||!standard());
  $('layers').title='Map layers · '+label;
  for(const hint of document.querySelectorAll('.scope-hint')){
    hint.textContent=message||(quarantineOnly()?'Quarantine shows disputed records in all settings.':ratings.includes('probable')?'Probable locations have supporting evidence but remain uncertain.':'Unrated entries were outside this review. Unresolved records stay in quarantine across all settings.');
  }
}
function positionLayers(){
  const panel=$('options');
  if(panel.hidden)return;
  const top=$('controls').getBoundingClientRect().top;
  const nav=document.querySelector('header').getBoundingClientRect().bottom;
  const space=document.documentElement.clientHeight-nav;
  panel.style.top=Math.round(nav+Math.max(8,(space-panel.offsetHeight)/2)-top)+'px';
}
function toggleBookScopes(open){
  $('book-categories').hidden=!open;
  $('scope-open').setAttribute('aria-expanded',String(open));
}
$('scope-open').onclick=()=>toggleBookScopes($('book-categories').hidden);
$('scope-chooser').addEventListener('focusout',e=>{
  if(e.relatedTarget&&!$('scope-chooser').contains(e.relatedTarget))toggleBookScopes(false);
});
$('dialog').addEventListener('cancel',e=>{
  if($('book-categories').hidden)return;
  e.preventDefault();toggleBookScopes(false);$('scope-open').focus();
});
window.addEventListener('resize',positionLayers);
let scopeRequest,committed=getScopes(),committedRatings=getRatings();
async function changeScopes(next,ratings=getRatings()){
  if(!next.length){
    syncScopes('Keep one category selected. Choose Only to switch to a different category.');
    return;
  }
  scopeRequest?.abort();
  const request=scopeRequest=new AbortController();
  setScopes(next);
  setRatings(ratings.length?ratings:regular);
  syncScopes('Updating categories…');
  map.refreshScopes();
  if(!results.hidden)suggest();
  if(selected)refreshNotices();
  book.invalidate();
  zones=null;
  filters.page=1;
  if($('dialog').open&&$('index-results'))refreshIndex();
  try{
    const response=await get('atlas',request.signal);
    if(request.signal.aborted)return;
    atlas=response;
    committed=getScopes();committedRatings=getRatings();
    syncScopes();
  }catch(error){
    if(request.signal.aborted)return;
    setScopes(committed);setRatings(committedRatings);
    syncScopes('Unable to load these categories. Your previous filters have been restored.');
    map.refreshScopes();
    if(selected)refreshNotices();
    zones=null;
    if($('dialog').open&&$('index-results'))refreshIndex();
  }
  map.setPlaces(atlas.features);
  if(!results.hidden)suggest();
  book.refresh();
  positionLayers();
  if(selected)refreshReferences(selected,request);
}
async function refreshReferences(current,request){
  // The nearby list and antipode can change independently of the selection.
  let profile;
  try{
    profile=await get('place?id='+encodeURIComponent(current.id),request.signal);
  }catch{return;}
  if(request.signal.aborted||selected!==current||profile?.id!==current.id)return;
  const note=current.card?.notes?.[noteIndex];
  selected=profile;
  map.focus(profile);
  noteIndex=Math.max(0,profile.card?.notes?.findIndex(n=>n.title===note?.title&&n.via===note?.via)??0);
  if(!$('dossier').hidden){
    const scroll=$('dossier').querySelector('.scroll')?.scrollTop||0;
    const expanded=$('remote')?.getAttribute('aria-expanded')==='true';
    dossier(profile);
    if(expanded&&$('remote')){
      $('remote').setAttribute('aria-expanded','true');
      $('remote-info').hidden=false;
      map.resize();
    }
    $('dossier').querySelector('.scroll').scrollTop=scroll;
  }
  if($('dialog').open&&$('reader-category')){
    const nearby=$('dialog-body').querySelector('[data-nearby]');
    if(nearby)nearby.innerHTML=nearbyRows(profile);
    book.refreshReferences(profile);
  }
}
function refreshNotices(){
  const notice=$('card-category');
  if(notice)notice.innerHTML=categoryNotice(selected);
  const read=$('reader-category');
  if(read)read.innerHTML=categoryNotice(selected,true);
  map.resize();
}
document.addEventListener('change',event=>{
  const {scope:k,rating}=event.target.dataset;
  if(k)changeScopes(categoryKeys.filter(id=>id===k?event.target.checked:getScopes().includes(id)),quarantineOnly()?regular:getRatings());
  if(rating){
    const next=Object.keys(levels).slice(0,3).filter(id=>id===rating?event.target.checked:!quarantineOnly()&&getRatings().includes(id));
    if(!next.length){
      if(getScopes().includes('quarantine'))changeScopes(['quarantine']);
      else syncScopes('Keep one confidence level selected or use Only.');
    }else changeScopes(quarantineOnly()?categoryKeys:getScopes(),next);
  }
});
document.addEventListener('click',event=>{
  if(!event.target.closest('#scope-chooser,[data-browse-scopes]'))toggleBookScopes(false);
  const btn=event.target.closest('[data-only],[data-scope-action],[data-include],[data-rating-only]');
  if(!btn)return;
  if(btn.dataset.only)changeScopes([btn.dataset.only],quarantineOnly()?regular:getRatings());
  else if(btn.dataset.ratingOnly)changeScopes(geographic,[btn.dataset.ratingOnly]);
  else if(btn.dataset.include)changeScopes([...getScopes(),btn.dataset.include],[...getRatings(),btn.dataset.level]);
  else if(btn.dataset.scopeAction==='default')changeScopes(['ocean'],regular);
  else changeScopes(categoryKeys.slice(),['atlas','verified','probable']);
});
syncScopes();

const ranks=['Explorer','Navigator','Wayfinder','Cartographer','Oceanographer','Admiral'];
const rankMarks=[0,50,150,400,1000,2500];
const missions=[
  ['Volcanic islands','outline',[
    ['bora-bora','Find the extinct volcano encircled by coral islets in French Polynesia.'],
    ['aogashima','Search south of Tokyo for a volcanic cone inside a crater.'],
    ['tristan','Find the South Atlantic island whose village evacuated in 1961.']
  ]],
  ['Below the surface','waves',[
    ['great-blue-hole','Look for a flooded limestone cave off Belize.'],
    ['lost-city','Find white mineral towers on the Atlantis Massif.'],
    ['mariana','Follow a famous 1960 dive into the Mariana Trench.']
  ]],
  ['A world apart','pin',[
    ['point-nemo','Where in the ocean are you farthest from land?'],
    ['ducie','Look north of that spot for a remote atoll of nesting petrels.'],
    ['rapa-nui','Find a volcanic quarry on a Chilean island full of stone giants.']
  ]],
  ['Rare survivors','star',[
    ['socotra','Which island in the Indian Ocean has dragon’s blood trees?'],
    ['ball','Find the volcanic spire where giant stick insects survived.'],
    ['henderson','Look for four unique land birds on a raised Pacific atoll.']
  ]],
  ['A sailor’s atlas','globe',[
    ['null','Find the imaginary island at zero latitude and longitude.'],
    ['sargasso','Which Atlantic sea is bounded by four currents?'],
    ['pitcairn','Look for a settlement famous for the mutiny on the Bounty.']
  ]]
];
const visited=id=>journal.some(item=>item.id===id);
const complete=([,,clues])=>clues.every(([id])=>visited(id));
function progress() {
  const xp=journal.length*10+missions.filter(complete).length*20;
  const i=rankMarks.findLastIndex(n=>n<=xp),next=rankMarks[i+1];
  const percent=next?100*(xp-rankMarks[i])/(next-rankMarks[i]):100;
  const title=ranks[i];
  $('rank').textContent=title;
  $('xp').textContent=fmt(xp)+' XP';
  $('progress').title='Expedition log and missions · '+fmt(journal.length)+' discovered';
  document.querySelector('.xp span').style.width=percent+'%';
  return {xp,title,next,percent};
}
function visit(p,quiet) {
  // Refresh legacy snapshots when an updated record is opened.
  for(const [name,list] of [['saved',saved],['journal',journal]]){
    const item=list.find(s=>s.id===p.id);
    if(item&&(item.scope!==p.scope||item.name!==p.name||item.confidence!==p.confidence)){
      Object.assign(item,snapshot(p));
      save(name,list);
    }
  }
  if(!visited(p.id)) {
    journal.unshift(snapshot(p));save('journal',journal);
    const mission=missions.find(m=>m[2].some(([id])=>id===p.id)&&complete(m));
    if(!quiet) notify(mission?'+30 XP · '+mission[0]+' complete':'+10 XP · '+p.name+' discovered');
  }
  progress();
}
function updateBookmark() {
  const on=saved.some(item=>item.id===selected.id);
  $('save').setAttribute('aria-pressed',on);
  $('save').title=on?'Remove from saved':'Save place';
}
function bookmark() {
  const i=saved.findIndex(item=>item.id===selected.id);
  if(i>=0) saved.splice(i,1);else saved.unshift(snapshot(selected));
  notify(i>=0?'Removed from saved':'Saved to your collection');
  updateBookmark();
  save('saved',saved);
}

function rows(list) {
  return list.map(p=>{
    const subtitle=rowCategory(p)+(where(p).join(' · ')||kind(p));
    const distance=p.distance!=null?(p.distance<1?fmt(p.distance*1000)+' m':fmt(p.distance)+' km')+' · ':'';
    const photo=p.image?'<img alt="" src="'+escape(p.image)+'" loading="lazy">':'<span class="symbol">'+icon(p.kind==='ocean'?'waves':'pin')+'</span>';
    return '<button class="row" data-place="'+escape(p.id)+'">'+photo+'<span class="row-info"><b>'+escape(p.name)+'</b><small>'+distance+subtitle+'</small></span>'+icon('right')+'</button>';
  }).join('');
}
function chart(p) {
  const paths=rings(p.geometry);
  let d='';
  if(paths.length) {
    let radius=.000001;
    const lines=paths.map(path=>path.map(([lon,lat])=>{
      const x=wrap(lon-p.lon)*Math.cos(p.lat*rad), y=p.lat-lat;
      radius=Math.max(radius,Math.abs(x)/1.7,Math.abs(y));
      return [x,y];
    }));
    d=lines.map(points=>'M'+points.map(([x,y])=>(180+73*x/radius).toFixed(1)+','+(100+73*y/radius).toFixed(1)).join('L')+'Z').join('');
  }
  const x=180-(p.lon+180)*4, y=100-(90-p.lat)*4;
  const backdrop=d?'':[-1440,0,1440].filter(dx=>x+dx<360&&x+dx+1440>0).map(dx=>
    '<image href="'+new URL('./assets/earth-small.webp',import.meta.url).href+'" width="1440" height="720" x="'+(x+dx)+'" y="'+y+'"/>'
  ).join('');
  return '<svg class="chart" viewBox="0 0 360 200" aria-label="'+(d?'Island coastline':'Location map')+'">'+backdrop+'<defs><pattern id="net" width="30" height="25" patternUnits="userSpaceOnUse"><path d="M0 25V0H30" stroke="#508bb978" fill="none"/></pattern></defs><rect width="360" height="200" fill="url(#net)"/><path d="'+d+'" fill="#1b887c" fill-rule="evenodd" stroke="#6bfce1" stroke-width="1.4"/><g transform="translate(180 100)"><circle r="24" stroke="#ffc66aac" fill="#ffc96018"/><circle r="10" stroke="#ffc66a" fill="#ffc96022"/><circle r="4" fill="#ffce7a"/><path d="M0-50V-16M0 16V50M-50 0H-16M16 0H50" stroke="#ffde9f9c"/></g></svg>';
}
document.addEventListener('error',event=>{
  const img=event.target;
  if(!(img instanceof HTMLImageElement))return;
  if(img.closest('.hero')&&selected){
    const hero=img.closest('.hero');
    hero.querySelector('.credit')?.remove();
    hero.querySelector('.camera-label')?.remove();
    img.parentElement.outerHTML=chart(selected);
  } else if(img.closest('.reading figure')) {
    const caption=img.closest('figure').querySelector('figcaption');
    img.classList.add('unavailable');
    if(caption)caption.prepend('Image unavailable · ');
  } else if(img.closest('.row')) {
    img.outerHTML='<span class="symbol">'+icon('pin')+'</span>';
  }
},true);
function photo(p) {
  const credit=p.creditUrl?'<a class="credit" href="'+escape(p.creditUrl)+'" title="'+escape(p.credit)+'" target="_blank" rel="noopener">'+escape(p.credit)+'</a>':'';
  const camera=p.relation==='vicinity'?'<span class="camera-label">Nearby view</span>':p.source==='Commons · camera location'?'<span class="camera-label" title="'+escape(p.evidence)+'">View from island</span>':'';
  return p.image?'<button id="inspect" title="Enlarge photograph" aria-label="Enlarge photograph"><img alt="'+escape(p.caption||p.name)+'" src="'+escape(p.image)+'"></button>'+credit+camera:chart(p);
}
function nearbyRows(p){
  return p.nearby?.length?'<div class="section"><h3>Nearby places</h3>'+rows(p.nearby)+'</div>':'';
}
function extra(p,facts) {
  const all=[...(p.sources||[])];
  if(p.creditUrl) all.push({name:'Photo · '+p.credit,url:p.creditUrl});
  if(p.licenseUrl) all.push({name:'Image license',url:p.licenseUrl});
  const rest=facts.length?'<dl>'+facts.map(f=>{
    const wide=String(f.value).length+String(f.label).length>36;
    return '<div'+(wide?' class="wide"':'')+'><dt>'+escape(f.label)+'</dt><dd>'+escape(f.value)+'</dd></div>';
  }).join('')+'</dl>':'';
  const sections=(p.sections||[]).map(s=>'<h3>'+escape(s.title)+'</h3><p>'+escape(s.text)+'</p>').join('');
  const aliases=p.aliases?.length?'<h3>Also known as</h3><p>'+p.aliases.map(escape).join(' · ')+'</p>':'';
  const nearby='<div data-nearby>'+nearbyRows(p)+'</div>';
  const exportLink=hosted&&p.geometry?'<a href="#" data-outline>Download display outline · GeoJSON'+icon('ext')+'</a>':'';
  const sources=all.length?'<div class="section"><h3>Sources</h3>'+all.map(link).join('')+exportLink+'</div>':'';
  return '<div class="extra">'+rest+sections+aliases+nearby+sources+'</div>';
}
let noteIndex=0;
function fieldNote(p) {
  const notes=p.card?.notes||[];
  if(!notes.length)return;
  const note=notes[noteIndex];
  const a=p.book?.article,v=p.book?.voyage;
  let source='';
  if(note.via==='article'&&a)source='<a href="'+escape(a.url)+'" target="_blank" rel="noopener">Adapted from '+escape(a.title)+'</a> · <a href="'+escape(a.history_url)+'" target="_blank" rel="noopener">Wikipedia contributors · 2023</a>';
  if(note.via==='voyage'&&v)source='<a href="'+escape(v.url)+'" target="_blank" rel="noopener">Adapted from '+escape(v.title)+' · Wikivoyage contributors</a>';
  if(source)source='<div class="note-source">'+source+' · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a></div>';
  if(note.via==='opposite')source='<button class="jump-across" data-place="'+escape(p.card.opposite.id)+'">'+icon('globe')+'Visit '+escape(p.card.opposite.name)+icon('arrow')+'</button>';
  $('note-title').textContent=note.title;
  $('note-counter').textContent=(noteIndex+1)+' / '+notes.length;
  $('note-body').innerHTML='<p dir="auto">'+escape(note.text)+'</p>'+source+book.localNote(p.book?.local,note.via);
}
function dossier(p) {
  const card=$('dossier');
  const facts=[...(p.facts||[])];
  if(p.area>0) facts.unshift({label:'Land area',value:area(p.area)});
  const record=p.card;
  const ranked=facts.filter(f=>String(f.value).length<=18&&String(f.label).length<=16&&!['Region','Time zone','Plate at marker','Nearby waters'].includes(f.label));
  if(record?.distance!=null)ranked.push({label:'To town',value:record.distance<1?fmt(Math.round(record.distance*1000))+' m':fmt(+record.distance.toFixed(1))+' km'});
  if(record&&ranked.length<3&&p.book?.daylight) {
    const mins=p.book.daylight[0];
    ranked.push({label:'June daylight',value:Math.floor(mins/60)+'h '+String(mins%60).padStart(2,'0')+'m'});
  }
  if(record&&ranked.length<3&&Number.isFinite(p.nearby?.[0]?.distance)) {
    const dist=p.nearby[0].distance;
    ranked.push({label:'Next pin',value:dist<1?fmt(Math.round(dist*1000))+' m':fmt(+dist.toFixed(1))+' km'});
  }
  const primary=ranked.slice(0,3);
  const rest=facts.filter(f=>!primary.includes(f));
  const stats=primary.length?'<div class="facts">'+primary.map(f=>'<div><span>'+escape(f.label)+'</span><b>'+escape(f.value)+'</b></div>').join('')+'</div>':'';
  const action=detail?icon('back')+'Globe':'Explore'+icon('arrow');
  const summary=record?.notes.length?`<div class="note">
    <div class="note-nav"><span id="note-title"></span>
      <button id="note-prev" aria-label="Previous field note">${icon('right')}</button>
      <span id="note-counter"></span>
      <button id="note-next" aria-label="Next field note">${icon('right')}</button></div>
    <div id="note-body" aria-live="polite"></div></div>`:'<p class="summary">'+escape(p.summary)+'</p>';
  const classification=record?'<div class="registry"><span>'+escape(record.number)+'</span><em>'+escape(record.category)+'</em></div>':'';
  const remoteness=record?.remote!=null?`<button id="remote" aria-expanded="false" aria-controls="remote-info" title="How is remoteness calculated?">Remoteness ${icon('info')}<i><i style="width:${record.remote}%"></i></i><b>${record.remote}<span> / 100</span></b></button>
    <div id="remote-info" hidden>Distance to ${escape(record.town)} · ${fmt(record.distance)} km. The score ranks distance to the closest GeoNames cities500 town among all atlas pins. A town on the same island counts, even far out at sea. Smaller settlements may be closer.</div>`:'';
  const location=where(p).join('<i></i>')||escape(p.tag);
  const title='<h1 title="'+escape(p.name)+'">'+escape(p.name)+'</h1>';
  const heroLabel=p.scope==='ocean'&&!sight(p)?'Ocean '+kind(p).toLowerCase():kind(p);
  const hero='<div class="hero"><span class="category"><i class="'+(p.kind==='ocean'?'diamond':'dot')+'"></i>'+heroLabel+'</span>'+photo(p)+'</div>';
  card.hidden=false;
  card.classList.toggle('detail',detail);
  card.innerHTML=`
    <div class="hero-actions">
      <button id="save" aria-label="Save place">${icon('bookmark')}</button>
      <button id="close-card" title="Hide place" aria-label="Hide place">${icon('close')}</button>
    </div>
    ${detail?'<div class="sticky">'+title+'</div>':''}
    <div class="scroll">
      ${detail?'':hero}
      <div class="body">
        ${classification}${detail?'':title}
        <div id="card-category">${categoryNotice(p)}</div>
        <div class="where">${location}</div>
        <button class="position" title="Copy coordinates">${icon('pin')}${coordinate(p.lat,p.lon,4)}${icon('copy')}</button>
        ${stats}${remoteness}
        ${summary}
        ${detail?extra(p,rest):''}
      </div>
    </div>
    <div class="actions">
      <button class="primary" id="expand">${action}</button>
      <button class="secondary" id="read">${icon('book')}Factbook</button>
      <button class="secondary" id="share" aria-label="Copy place link" title="Copy link">${icon('share')}</button>
    </div>`;
  updateBookmark();
  if($('remote'))$('remote').onclick=()=>{
    $('remote-info').hidden=!$('remote-info').hidden;
    $('remote').setAttribute('aria-expanded',String(!$('remote-info').hidden));
    map.resize();
  };
  if($('note-title')){
    fieldNote(p);
    const turn=step=>{noteIndex=(noteIndex+record.notes.length+step)%record.notes.length;fieldNote(p);map.resize();};
    $('note-prev').onclick=()=>turn(-1);
    $('note-next').onclick=()=>turn(1);
  }
  $('save').onclick=bookmark;
  $('read').onclick=()=>book.read(p);
  if($('inspect')) $('inspect').onclick=()=>{
    const credit=p.creditUrl?link({name:p.credit,url:p.creditUrl}):'';
    const license=p.licenseUrl?link({name:'Image license',url:p.licenseUrl}):'';
    modal(p.name,'<img class="full-photo" src="'+escape(p.image)+'" alt="'+escape(p.caption||p.name)+'">'+(p.evidence?'<p>'+escape(p.evidence)+'</p>':'')+credit+license);
  };
  $('close-card').onclick=collapse;
  $('share').onclick=()=>copy(location.href.split('#')[0]+'#'+encodeURIComponent(p.id));
  card.querySelector('.position').onclick=()=>copy(p.lat.toFixed(6)+', '+p.lon.toFixed(6));
  $('expand').onclick=()=>{
    detail=!detail;dossier(p);
    map.jump(p,detail);
  };
  $('restore').hidden=true;
  map.resize();
}
function collapse() {
  if(!selected) return;
  $('dossier').hidden=true;
  $('restore').innerHTML=icon('pin')+escape(selected.name);
  $('restore').hidden=false;
  map.resize();
}
function activate(p,initial=false,local=false) {
  if (!p?.id) return;
  if(p.redirectFrom){
    for(const [name,list] of [['saved',saved],['journal',journal]]){
      const i=list.findIndex(item=>item.id===p.redirectFrom);
      if(i===-1)continue;
      list.splice(i,1);
      if(!list.some(item=>item.id===p.id))list.splice(i,0,snapshot(p));
      save(name,list);
    }
  }
  selected=p;detail=false;noteIndex=0;
  if(p.redirectFrom&&hash()===p.redirectFrom)history.replaceState(null,'','#'+encodeURIComponent(p.id));
  else if(hash()!==p.id && !initial) history.pushState(null,'','#'+encodeURIComponent(p.id));
  document.title=p.name+' · Pelagos';
  visit(p,initial);
  map.focus(p);
  dossier(p);
  if(local) map.pan(p);
  else if(!initial) map.jump(p);
  $('dossier').classList.add('enter');
}
async function select(p,initial=false,local=false) {
  const id=typeof p==='string'?p:p.id;
  const key=++seq;
  hideSearch();
  $('dialog').close();
  if(!initial){$('options').hidden=true;$('layers').setAttribute('aria-expanded',false);}
  try {
    const place=await get('place?id='+encodeURIComponent(id));
    if(seq===key){activate(place,initial,local);return place;}
  } catch {
    if(key!==seq) return;
    const fallback=atlas.features.find(f=>f.id===id);
    if(fallback){activate(fallback,initial,local);return fallback;}
    else notify('Place unavailable. Try another island.');
  }
}
$('restore').onclick=()=>{dossier(selected);map.jump(selected,detail);};
$('random').onclick=async()=>{
  const key=++seq;
  $('random').disabled=true;
  try {
    const p=await get('random');
    if(key===seq) activate(p);
  } catch {notify('Random discovery unavailable. Try again.');}
  finally {$('random').disabled=false;}
};
function reset() {
  hideSearch();
  if(hash()) history.pushState(null,'',location.pathname+location.search);
  if(getScopes().includes('ocean')&&getRatings().includes('atlas'))map.reset();
  return startingPlace();
}
async function startingPlace(){
  const scopes=getScopes();
  if(scopes.includes('ocean')&&getRatings().includes('atlas'))return select('bora-bora',true);
  // On a fresh visit, use the same stable first entry as the selected shelf.
  const ticket=++seq;
  try{
    const {results}=await get('book?topic=all&page=1');
    if(ticket!==seq||scopes.join()!==getScopes().join())return;
    if(!results.length){map.reset();return;}
    const current=await select(results[0].id,true);
    if(current)map.jump(current);
  }catch{
    if(ticket===seq)notify('Choose a place on the map or in the Factbook.');
  }
}
$('home').onclick=reset;
$('explore').onclick=reset;
async function openLink(){
  const key=hash();
  if(key==='factbook'||key.startsWith('factbook/')){
    if(!selected)await startingPlace();
    book.library(...key.split('/').slice(1,3));
  }else if(key.startsWith('read/')){
    const target=key.slice(5);
    history.replaceState(null,'','#'+encodeURIComponent(target));
    const place=await select(target);
    if(place)book.read(place);
  }else if(key)await select(key);
  else reset();
}
window.addEventListener('hashchange',openLink);
document.addEventListener('click',e=>{
  if(e.target.closest('[data-outline]')&&selected?.geometry){
    e.preventDefault();
    const p=selected;
    const data={type:'Feature',geometry:p.geometry,properties:{id:p.id,name:p.name,source:p.book?.local?.outline?'© OpenStreetMap contributors, ODbL 1.0':'USGS',displayOnly:true}};
    const a=document.createElement('a');
    a.download=p.id+'-display.geojson';
    a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/geo+json'}));
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    return;
  }
  const row=e.target.closest('[data-place]');
  if(row) select(row.dataset.place);
  if(!e.target.closest('.search-wrap,#options,#layers,.widen-search')) hideSearch();
  if(!e.target.closest('#options,#layers')) {
    $('options').hidden=true;$('layers').setAttribute('aria-expanded',false);
  }
});
$('layers').onclick=()=>{
  $('options').hidden=!$('options').hidden;
  $('layers').setAttribute('aria-expanded',!$('options').hidden);
  if(!$('options').hidden){
    $('options').scrollTop=0;
    if(compact.matches&&!results.hidden)hideSearch();
    positionLayers();
  }
};
function modal(title,body) {
  toggleBookScopes(false);
  $('scope-chooser').hidden=title!=='Island Factbook'&&title!=='Island index';
  $('dialog').classList.remove('catalog','library','reader','directory');
  if($('dialog').open) $('dialog').close();
  $('dialog-title').textContent=title;
  $('dialog-body').innerHTML=body;
  $('dialog-body').scrollTop=0;
  $('dialog').showModal();
}

// Retain the filter and page while a visitor inspects individual islands.
const filters={zone:'',size:'',named:'',sort:'name',page:1};
let zones, indexRequest;
function indexRow(p) {
  const location=rowCategory(p)+escape(p.country||p.region||'');
  const land=p.area!=null?escape(area(p.area)):'Area unavailable';
  const town=p.townKm==null?'':(p.townKm<1?fmt(p.townKm*1000)+' m':fmt(p.townKm)+' km')+' to town';
  return '<button class="row" data-place="'+escape(p.id)+'"><span class="row-info"><b>'+escape(p.name)+'</b><small>'+location+'</small></span><span class="measure"><b>'+land+'</b><small>'+town+'</small></span>'+icon('right')+'</button>';
}
async function showPage(page=1) {
  indexRequest?.abort();
  const request=indexRequest=new AbortController();
  const results=$('index-results');
  filters.page=Math.max(1,Math.floor(Number(page)||1));
  $('matches').textContent='Loading…';
  results.setAttribute('aria-busy',true);
  try {
    const response=await get('index?'+new URLSearchParams(filters),request.signal);
    if(request.signal.aborted||results!==$('index-results')) return;
    const {total,pages,results:list}=response;
    filters.page=response.page;
    $('matches').textContent=fmt(total)+(total===1?' island':' islands');
    $('page-number').max=Math.max(1,pages);
    $('page-number').value=total?filters.page:1;
    $('page-number').disabled=pages<2;
    $('page-total').textContent=' / '+fmt(Math.max(1,pages));
    $('previous').disabled=filters.page<=1;
    $('next').disabled=filters.page>=pages;
    results.innerHTML=list.length?list.map(indexRow).join(''):'<p class="empty">No mapped islands match. Try a larger area range or a different zone.</p>';
    results.scrollTop=0;
  } catch(e) {
    if(e.name!=='AbortError'&&results===$('index-results')) {
      $('matches').textContent='Unavailable';
      results.innerHTML='<p class="empty">The island index is unavailable. Change a filter or try again.</p>';
    }
  } finally {
    if(request===indexRequest) results.removeAttribute('aria-busy');
  }
}
async function showIndex() {
  hideSearch();
  modal('Island index',`
    <form id="index-form">
      <label>Map zone<select name="zone" id="zones"><option value="">All zones</option></select></label>
      <label>Land area<select name="size">
        <option value="">Any area</option><option value="tiny">Under 1 ha</option>
        <option value="small">1 ha to &lt;1 km²</option><option value="medium">1 to &lt;100 km²</option>
        <option value="large">100 km² or more</option>
      </select></label>
      <label>Recorded name<select name="named">
        <option value="">All islands</option><option value="yes">Named</option><option value="no">Unnamed</option>
      </select></label>
      <label>Sort by<select name="sort">
        <option value="name">Name A–Z</option><option value="smallest">Smallest first</option>
        <option value="largest">Largest first</option><option value="remote">Most remote</option><option value="town">Nearest town</option>
      </select></label>
    </form>
    <div class="index-note">Remoteness uses distance to a GeoNames town. Very small shapes may be survey artifacts.</div>
    <div class="index-bar"><strong id="matches" aria-live="polite"></strong><button id="clear-index">Clear filters</button></div>
    <div id="index-results"></div>
    <div class="index-bar page-bar">
      <button id="index-back">${icon('back')}Factbook</button>
      <form id="paging">
        <button type="button" id="previous" aria-label="Previous page" title="Previous page" disabled>${icon('right')}</button>
        <input type="number" inputmode="numeric" id="page-number" title="Jump to page" aria-label="Jump to page" value="1" min="1" disabled>
        <span id="page-total"></span>
        <button type="button" id="next" aria-label="Next page" title="Next page" disabled>${icon('right')}</button>
      </form>
    </div>`);
  $('dialog').classList.add('catalog');
  const form=$('index-form');
  const reflect=()=>{for(const select of form.elements) select.value=filters[select.name];};
  reflect();
  form.onchange=e=>{filters[e.target.name]=e.target.value;showPage();};
  $('clear-index').onclick=()=>{
    Object.assign(filters,{zone:'',size:'',named:'',sort:'name'});
    reflect();
    showPage();
  };
  $('index-back').onclick=()=>$('guide').click();
  $('previous').onclick=()=>showPage(filters.page-1);
  $('next').onclick=()=>showPage(filters.page+1);
  const jump=()=>{
    const value=$('page-number');
    const page=Math.min(+value.max,Math.max(1,Math.floor(+value.value||filters.page)));
    value.value=page;
    if(page!==filters.page) showPage(page);
  };
  $('page-number').onchange=jump;
  $('paging').onsubmit=e=>{e.preventDefault();jump();};
  refreshIndex();
}
let zoneRequest;
async function refreshIndex(){
  const form=$('index-form');
  if(!form)return;
  zoneRequest?.abort();
  const request=zoneRequest=new AbortController();
  showPage(filters.page);
  try {
    const data=zones||await get('zones',request.signal);
    if(request.signal.aborted||form!==$('index-form'))return;
    zones=data;
    $('zones').replaceChildren(new Option('All zones',''));
    for(const zone of zones) {
      const opt=new Option(zone.name,zone.code);
      opt.title=zone.name+' · '+fmt(zone.count);
      $('zones').add(opt);
    }
    if(filters.zone&&!zones.some(z=>z.code===filters.zone)){
      filters.zone='';
      showPage(1);
    }
    $('zones').value=filters.zone;
  } catch {
    if(!request.signal.aborted&&form===$('index-form')) $('zones').options[0].text='Zones unavailable';
  }
}
function missionCard([title,symbol,clues]) {
  const count=clues.filter(([id])=>visited(id)).length;
  const done=count===clues.length;
  const list=clues.map(([id,clue])=>{
    const p=atlas.features.find(f=>f.id===id);
    const seen=visited(id);
    const name=p?.name||journal.find(entry=>entry.id===id)?.name;
    const prompt=seen&&name?escape(name):p?'Reveal and visit':'Reveal outside filters';
    return '<button class="clue" data-place="'+id+'">'+icon(seen?'check':'target')+'<span>'+escape(clue)+'<small>'+prompt+'</small></span>'+icon('right')+'</button>';
  }).join('');
  return '<details class="mission '+(done?'complete':'')+'"><summary>'+icon(done?'check':symbol)+'<b>'+escape(title)+'</b><span>'+count+' / '+clues.length+'</span>'+icon('right')+'</summary>'+list+'</details>';
}
$('dismiss').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{
  if(e.target!==$('dialog')) return;
  const rect=$('dialog').getBoundingClientRect();
  if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom) $('dialog').close();
};
const book=createFactbook({$,get,icon,esc:escape,link,modal,fmt,where,kind,coordinate,area,chart,extra,visited,select,selected:()=>selected,atlas:()=>atlas,showIndex,bookmark,saved,copy,categoryNotice,rowCategory});
$('guide').onclick=()=>{hideSearch();book.library();};
const collectionHint='<div class="scope-tip">Saved places and discoveries stay available across categories. <button type="button" data-browse-scopes>Browse categories</button></div>';
$('saved').onclick=()=>modal('Saved places',collectionHint+(rows(saved)||'<p>Tap the bookmark on a place to add it to this collection.</p>'));
$('dialog-body').addEventListener('click',e=>{
  if(!e.target.closest('[data-browse-scopes]'))return;
  book.library('all');
  toggleBookScopes(true);
  $('scope-open').focus();
});
$('progress').onclick=()=>{
  const {title,xp,percent,next}=progress();
  const count=atlas.features.filter(f=>journal.some(p=>p.id===f.id)).length;
  modal('Expedition log',`
    <div class="journal"><span class="badge">${icon('star')}</span>
      <div><strong>${title}</strong> <small>${fmt(xp)} XP</small><span class="xp"><span style="width:${percent}%"></span></span></div>
    </div>
    <p>${next?fmt(next-xp)+' XP until your next rank. ':''}You’ve explored ${fmt(journal.length)} places across all categories.${atlas.features.length?' You’ve visited '+count+' of the '+atlas.features.length+' landmarks in view.':''}</p>
    ${collectionHint}
    <div class="kicker">Missions · ${missions.filter(complete).length} of ${missions.length} complete</div>
    <p>Follow the clues on the globe or reveal a destination. Earn 10 XP per new place and 20 bonus XP per mission.</p>
    <div class="missions">${missions.map(missionCard).join('')}</div>
    <div class="kicker">${journal.length} ${journal.length===1?'discovery':'discoveries'}</div>
    ${rows(journal)}`);
  $('dialog-body').insertAdjacentHTML('beforeend','<div class="tip">Progress and saved places stay in this browser.</div>');
};
$('about').onclick=()=>{
  const {stats,sources}=atlas;
  modal('Map & sources',`
    <p>The atlas combines ${fmt(stats.islands)} mapped islands and ${fmt(stats.names)} gazetteer entries. The datasets overlap. Small rocks, shifting shores and unnamed islets may be missing.</p>
    <h3>Reading the Factbook</h3><p>Stories include original field notes and automatically selected passages from credited sources. Historical accounts, populations and access details may be outdated. Map labels can include island groups, duplicate names and inland islands. Related images may show nearby scenery. Most images need a connection.</p>
    <h3>Island cards</h3><p>Use the arrows for more notes. You can look up a number like P041475 in the globe search. Remoteness ranks distance to a town in the cities500 survey. Across the planet finds the individual island pin closest to your antipode, the point directly through Earth. Distances use map pins, including inland islands, and ignore coastlines.</p>
    <h3>Using the globe</h3><p>Drag to rotate, scroll or pinch to zoom, and select a marker to read its profile. Zoom closer to reveal more places. Satellite close-ups need an internet connection.</p>
    <h3>Island categories</h3><p>Ocean is selected by default. Open Map layers or the category selector in the Factbook to include lakes and rivers, ice, historical records or entries with an uncertain setting. Quarantine holds records flagged for review. Direct links and saved places always open.</p>
    <h3>Location confidence</h3><p>Verified records have corroborating geographic evidence. Probable records have support but still carry a caveat. Unresolved records stay in quarantine. Unrated entries were outside the follow-up review. Ratings concern location and identity only. <a href="https://projects.thealphabetagency.com/pelagos/data/confidence-review.csv" target="_blank" rel="noopener">Download the confidence review (CSV)</a></p>
    <p>Category estimates use shoreline data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a> and other geographic sources. Estuaries, seasonal channels and ice shelves can be difficult to classify. <a href="https://projects.thealphabetagency.com/pelagos/data/location-review.csv" target="_blank" rel="noopener">Download the location review (CSV)</a></p>
    <h3>Keyboard controls</h3><p>Focus the globe to move with arrow keys. Use + or − to zoom, / to search, R for a surprise and Esc to close panels.</p>
    <h3>Sources and credits</h3>
    ${sources.map(s=>link(s)+(s.description?'<p>'+escape(s.description)+'</p>':'')).join('')}
    <h3>Map limits</h3><p>Use this map for discovery only. Outlines are approximate. Geographic labels and territory data do not define political boundaries.</p>`);
};

const input=$('query'),results=$('results');
let debounce,lookup,index;
function hideSearch() {
  clearTimeout(debounce);lookup?.abort();
  input.value='';input.blur();results.hidden=true;
  input.setAttribute('aria-expanded','false');
  document.querySelector('.search-wrap').classList.remove('open');
}
function suggest() {
  clearTimeout(debounce);lookup?.abort();
  const q=input.value.trim();
  index=-1;
  if(!q) {
    results.innerHTML='<button id="search-index">'+icon('list')+'Browse island index'+icon('arrow')+'</button><div class="kicker">Start exploring</div>'+rows(atlas.features.slice(0,5))+'<div class="tip">Look up a name, a card like P000275, a shoreline like #343124 or coordinates such as −16.5, −151.74.</div>';
    $('search-index').onclick=showIndex;
    return;
  }
  results.innerHTML='<div class="empty">Searching…</div>';
  debounce=setTimeout(async()=>{
    const request=lookup=new AbortController();
    try {
      const query=q.replaceAll('−','-');
      const list=await get('search?q='+encodeURIComponent(query),request.signal);
      const coordinates=/^[-+]?\d+(\.\d+)?\s*,\s*[-+]?\d+(\.\d+)?$/.test(query);
      if(request.signal.aborted||input.value.trim()!==q)return;
      results.innerHTML=list.length?(coordinates?'<div class="kicker">Closest places</div>':'')+rows(list):
        '<div class="empty">No places found. '+(getScopes().length<categoryKeys.length||getRatings().length<3?'<button class="widen-search" type="button" data-scope-action="all">Search all categories</button>':'Try a shorter name.')+'</div>';
    } catch(e) {if(e.name!=='AbortError') results.innerHTML='<div class="empty">Search is unavailable. Try again.</div>';}
  },160);
}
function showSearch() {
  document.querySelector('.search-wrap').classList.add('open');
  input.setAttribute('aria-expanded','true');
  results.hidden=false;input.focus();suggest();
}
input.onfocus=showSearch;
input.oninput=suggest;
$('search-open').onclick=showSearch;
$('search-close').onclick=hideSearch;
input.onkeydown=e=>{
  const items=results.querySelectorAll('.row');
  if(!items.length) return;
  if(e.key==='Enter') items[Math.max(index,0)]?.click();
  if(!['ArrowUp','ArrowDown'].includes(e.key)) return;
  e.preventDefault();
  items[index]?.classList.remove('highlight');
  index=(index+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;
  items[index].classList.add('highlight');
  items[index].scrollIntoView({block:'nearest'});
};
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||$('dialog').open) return;
  if(e.key==='Escape') {
    if(!$('options').hidden) {$('layers').click();$('layers').focus();}
    else if(!results.hidden) hideSearch();
    else collapse();
    return;
  }
  if(e.target===input) return;
  if(e.key==='/') {e.preventDefault();showSearch();}
  if(e.key.toLowerCase()==='r') $('random').click();
  if(['+','='].includes(e.key)) $('in').click();
  if(e.key==='-') $('out').click();
});

async function start() {
  progress();
  try {
    const response=await get('atlas');
    if(!scopeRequest)atlas=response;
    syncScopes();
    map.setPlaces(atlas.features);
    if(hash()) await openLink();
    else {
      const first=getScopes().includes('ocean')&&atlas.features.find(p=>p.id==='bora-bora');
      if(first) activate(first,true);
      await startingPlace();
    }
  } catch {notify('Could not connect to the atlas. Reload to retry.');}
}
start();
