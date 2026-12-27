// The published atlas uses small immutable blocks. All decompression,
// search, clipping and catalog sorting happen away from the animation loop.
const cache=new Map(),pending=new Map(),live=new Set();
let total=0;
const desktop=new URL(import.meta.url).searchParams.has('desktop');
const base=new URL('../catalog/',import.meta.url);
async function block(path) {
  if(cache.has(path)){
    const entry=cache.get(path);cache.delete(path);cache.set(path,entry);return entry.data;
  }
  if(pending.has(path))return pending.get(path);
  const task=(async()=>{
    const res=await fetch(new URL(path+'.bin'+(/^(layers|shelf|members|decisions|merged|decks\/)/.test(path)?'?v=confidence1':''),base));
    if(!res.ok)throw Error(path+' '+res.status);
    const data=await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).json();
    const size=Number(res.headers.get('content-length'))||140000;
    // The large on-demand directories already have a dedicated promise.
    // Avoid evicting the active coastline when one of them opens.
    if(path==='library'||path==='survey')return data;
    cache.set(path,{data,size});total+=size;
    while(total>4500000&&cache.size>1){
      const oldest=cache.keys().next().value;
      total-=cache.get(oldest).size;cache.delete(oldest);
    }
    return data;
  })();
  pending.set(path,task);
  try{return await task;}finally{pending.delete(path);}
}
const once=path=>{let value;return ()=>value||=block(path).catch(e=>{value=null;throw e;});};
const atlas=once('atlas'),picks=once('special'),tiles=once('tiles'),front=once('shelf'),rawBooks=once('library'),survey=once('survey');
let patched;
async function books(){
  const [data,book]=await Promise.all([layers(),rawBooks()]);
  if(!patched){
    for(const row of book.rows){
      if(data.patches[row[0]])row.splice(5,5,...data.patches[row[0]]);
      if(data.fix[row[0]]?.[2])row[1]=data.fix[row[0]][2];
      if(row[0]==='g340823'){row[7]=2**book.fields.indexOf('all')+2**book.fields.indexOf('gaps');row[8]='';}
    }
    patched=true;
  }
  return book;
}
const rel=url=>!desktop&&url?.startsWith('/')?'public'+url:url;
const fold=s=>String(s||'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const pad=i=>'P'+String(i).padStart(6,'0');
function shape(rings){
  if(!rings)return;
  const parts=rings.map(poly=>poly.map(line=>{
    let x=0,y=0;const out=[];
    for(let i=0;i<line.length;i+=2){x+=line[i];y+=line[i+1];out.push([x/1e6,y/1e6]);}
    return out;
  }));
  return parts.length===1?{type:'Polygon',coordinates:parts[0]}:{type:'MultiPolygon',coordinates:parts};
}
function media(p){if(p?.image)p.image=rel(p.image);return p;}
const layers=once('layers'),members=once('members'),details=once('decisions'),merged=once('merged');
const has=(dict,id)=>Object.prototype.hasOwnProperty.call(dict,id);
const canonical=(q,k)=>has(q.redirects,k)?q.redirects[k]:k;
const scopeIndex=(dir,key)=>(has(dir,key)?dir[key]:0)&7;
const confidence=(data,k)=>has(data.ratings,k)?data.ratings[k]:undefined;
const cohort=(data,dir,k)=>scopeIndex(dir,k)+(confidence(data,k)==='verified'?6:confidence(data,k)==='probable'?11:0);
const categoryIndex=i=>i<6?i:(i-6)%5;
const level=i=>i===5?'unresolved':i<6?'atlas':i<11?'verified':'probable';
const enabled=(env,k)=>!has(env.data.redirects,k)&&env.allowed[cohort(env.data,env.dir,k)];
const visibleStory=(p,ctx)=>p.kind==='ocean'||ctx.allowed[0];
const adjust=(obj,data)=>{
  const fix=data.fix[obj.id];
  obj.confidence=confidence(data,obj.id);
  if(has(data.kinds,obj.id))obj.kind=data.kinds[obj.id];
  if(Array.isArray(fix)){
    [obj.lat,obj.lon,obj.name,obj.shapeId,obj.area]=fix;
  }
  return obj;
};
async function loadRaw(key,env){
  if(desktop){
    const res=await fetch('/api/place?id='+encodeURIComponent(key));
    if(!res.ok)throw Error('Unknown marker');
    return res.json();
  }
  if(key==='bora-bora')return block('home');
  if(!/^[gn]-?\d+$/.test(key)){
    const all=await picks();
    if(!has(all,key))throw Error('Unknown marker');
    return all[key];
  }
  const num=Number(key.slice(1)),route=await block('lookup/'+((num%256+256)%256)),serial=route[key];
  if(!serial)throw Error('Unknown marker');
  const part=Math.floor((serial-1)/192),i=(serial-1)%192;
  const [group,near,patch]=await Promise.all([block('profiles/'+part),block('near/'+part),route['+'+key]?block('plus/'+part):null]);
  const p={...group[i],...patch?.[i]};
  if(!patch&&p.id!==key&&/^[gn]-?\d+$/.test(p.id)){
    const r=await block('lookup/'+((Number(p.id.slice(1))%256+256)%256));
    if(r['+'+p.id])Object.assign(p,(await block('plus/'+part))[i]);
  }
  p.nearby=near[i].map(([id,name,country,distance])=>({id,name:name||'Unnamed island '+id.slice(1),country,distance,kind:'island'}));
  return p;
}
async function place(requested,env){
  const {data}=env;
  let key=canonical(data,requested);
  const raw=await loadRaw(key,env);
  if(!raw?.id)throw Error('Missing island');
  if(has(data.redirects,raw.id)&&raw.id!==key)return place(raw.id,env);
  const p=adjust({...raw},data);
  if(requested!==key)p.redirectFrom=requested;
  const old=data.stories[p.id];
  if(old){
    const story=await loadRaw(old,env),b=story.book||{};
    p.book={...p.book};
    for(const field of ['article','voyage','dispatch','tags'])if(b[field]&&!p.book[field])p.book[field]=b[field];
    if(b.local){
      p.book.local={...p.book.local};
      for(const f of ['article','life','links','media'])if(b.local[f]&&!p.book.local[f])p.book.local[f]=b.local[f];
    }
    if(!p.image&&story.image)for(const f of ['image','thumb','caption','artist','file','credit','creditUrl','license','licenseUrl','source','shared','evidence','evidenceUrl'])p[f]=story[f];
    const refs=[b.article,b.voyage,b.local?.article].filter(a=>a?.url&&a.title);
    p.sources=[...(p.sources||[]),...refs.map(a=>({name:a.title,url:a.url}))];
    p.aliases=[...new Set([...(p.aliases||[]),story.name])].filter(n=>n&&n!==p.name);
  }
  key=p.id;
  const dir=env.dir||(key==='bora-bora'?data.warm:await members());
  p.scope=data.groups[scopeIndex(dir,key)];
  if(dir[key]>=8)p.review=(await details())[key];
  if(p.boundary){p.geometry=shape(p.boundary);delete p.boundary;}
  if(data.merged[key]){
    p.geometry=shape((await merged())[key]);
    const area=p.area<.01?Math.round(p.area*1e6).toLocaleString('en-US')+' m²':p.area.toLocaleString('en-US',{maximumFractionDigits:2})+' km²';
    p.summary=(p.summary||'').split('The pin shows the gazetteer location.')[0].replace('No individual coastline has been linked here.','').trim()+' The linked USGS outline covers approximately '+area+'.';
    p.sources=[...(p.sources||[]),{name:'USGS · Global Islands',url:'https://doi.org/10.5066/P91ZCSGM'}];
    if(desktop)p.sources.push({name:'Download shoreline · GeoJSON',url:'/api/geometry?id='+data.merged[key]});
  }
  if(key==='g340823'){
    // The former label belongs to a different location on the Antarctic Peninsula.
    for(const field of ['image','credit','creditUrl','licenseUrl','file','artist','caption','evidence','evidenceUrl','thumb'])delete p[field];
    p.tag='Ice rise';p.aliases=[];p.book={};p.facts=[];p.sections=[];
    p.summary='Korff Ice Rise is grounded ice surrounded by the floating Ronne Ice Shelf in Antarctica.';
    p.sources=[{name:'SCAR · Korff Ice Rise',url:'https://placenames.aq/place-names/127559'},{name:'USGS · Global Islands',url:'https://doi.org/10.5066/P91ZCSGM'}];
    p.card={number:raw.card?.number,category:'Ice rise',notes:[]};
    if(desktop)p.sources.push({name:'Download shoreline · GeoJSON',url:'/api/geometry?id=g340823'});
  }
  const visible=k=>!has(data.redirects,k)&&env.allowed[cohort(data,dir,k)];
  if(p.kind==='feature'){
    p.tag='Geographic feature';
    if(/^(Island|Atoll|Archipelago|Islet)/.test(p.summary))p.summary=p.review?.reason||p.summary;
  }else if(data.kinds[key]==='archipelago'&&p.tag==='Island'){
    p.tag='Island group';
    p.summary=p.summary?.replace(/^Island in /,'Island group in ');
  }
  const moved=p.review?.originalLat!==undefined;
  const shifted=moved&&Math.hypot(p.lat-p.review.originalLat,(p.lon-p.review.originalLon)*Math.cos(p.lat*Math.PI/180))>.01;
  p.nearby=(shifted?[]:p.nearby||[]).filter(r=>visible(r.id)&&r.id!==key).map(r=>{
    const e=adjust({...r,scope:data.groups[scopeIndex(dir,r.id)]},data);
    if(data.fix[e.id]||data.fix[key])delete e.distance;
    return e;
  });
  if(p.card?.opposite&&(moved||!visible(p.card.opposite.id)||data.fix[p.card.opposite.id])){
    p.card={...p.card,opposite:null,notes:(p.card.notes||[]).filter(r=>r.via!=='opposite')};
  }
  if(p.review?.action==='correct'||p.scope==='quarantine'){
    p.sections=(p.sections||[]).filter(r=>r.title!=='Take a bearing'&&!(moved&&r.title==='Distance to services'));
    if(shifted&&p.book){
      p.book={...p.book};
      for(const field of ['port','town','airport','nearby'])delete p.book[field];
    }
    if(moved&&p.card)p.card={...p.card,notes:(p.card.notes||[]).filter(r=>!['Maritime connections','Distance to services'].includes(r.title))};
  }
  if(!desktop){media(p);if(p.book?.alternate)p.book={...p.book,alternate:media({...p.book.alternate})};}
  return p;
}
const toMarker=([id,name,lat,lon,country,group,shapeId,serial,z,area])=>({id,name:name||'Unnamed island '+shapeId,lat,lon,country,kind:group?'archipelago':'island',shapeId,area});
function inBox(a,b,w,e,s,n){return a>=s&&a<=n&&(w<=e?b>=w&&b<=e:b>=w||b<=e);}
let tileKeys;
async function view(q,request,env){
  const {data,allowed}=env;
  const [w,e,s,n,z]=['west','east','south','north','zoom'].map(k=>Number(q[k]));
  const tier=z<=5?0:z<=9?1:2,step=[360,15,3][tier];
  const caps=q.closest?Infinity:(z<4?105:260);
  const u=[];
  if(tier===0)u.push(z<5?'globe-'+Math.max(3,z):'0-0-0');
  else {
    tileKeys||=new Set(await tiles());
    for(let y=Math.floor((s+90)/step);y<=Math.floor((n+90)/step);y++){
      for(const [min,max] of w<=e?[[w,e]]:[[w,180],[-180,e]]){
        for(let x=Math.floor((min+180)/step);x<=Math.floor((max+180)/step);x++){
          const code=tier+'-'+x+'-'+y;
          if(tileKeys.has(code)||data.transfer[code])u.push(code);
        }
      }
    }
  }
  const found=[];
  // Limit concurrency near the poles, where many longitudes meet.
  for(let i=0;i<u.length;i+=8){
    if(!live.has(request))return [];
    const packs=await Promise.all(u.slice(i,i+8).map(async t=>{
      const rows=tier===0||tileKeys.has(t)?await block('map/'+t):[];
      return data.transfer[t]?rows.concat(data.transfer[t]):rows;
    }));
    for(const pack of packs)for(const orig of pack){
      const serial=orig[7];
      if(!allowed[parseInt(data.serial[serial-1],16)]||orig[8]>Math.max(3,z)&&z<10)continue;
      const fix=data.fix[orig[0]];
      const row=fix?[orig[0],fix[2],fix[0],fix[1],orig[4],orig[5],fix[3],serial,orig[8],fix[4]]:orig;
      if(inBox(row[2],row[3],w,e,s,n))found.push(row);
    }
  }
  found.sort((a,b)=>a[8]-b[8]||Number(!a[1])-Number(!b[1])||b[9]-a[9]);
  const cells=new Set(),seen=new Set(),markers=[],groups=new Map();
  for(const point of found){
    const size=(z<4?160:66)/2**Math.max(z,3),key=Math.floor(point[2]/size)+','+Math.floor(point[3]/size);
    if(z<10&&cells.has(key))continue;
    cells.add(key);
    if(seen.has(point[0]))continue;seen.add(point[0]);
    const p=toMarker(point);
    p.scope=data.groups[categoryIndex(parseInt(data.serial[point[7]-1],16))];
    p.confidence=confidence(data,p.id);
    if(has(data.kinds,p.id))p.kind=data.kinds[p.id];
    markers.push(p);
    if(z>=9&&p.shapeId!=null&&q.lines!=='0'){
      const tile=data.fix[p.id]?.[5]||Math.floor((p.lon+180)/3)+'-'+Math.floor((p.lat+90)/3);
      if(!groups.has(tile))groups.set(tile,[]);
      groups.get(tile).push(p);
    }
    if(markers.length===caps)break;
  }
  if(live.has(request))await Promise.all(Array.from(groups,async ([k,ps])=>{
    const outlines=await block('coast/'+k).catch(()=>null);
    for(const p of ps)if(outlines?.[p.shapeId])p.geometry=shape(outlines[p.shapeId]);
  }));
  return markers;
}
function slice(rows,q,limit=18,fn=x=>x){
  const total=rows.length,pages=Math.ceil(total/limit),page=Math.max(1,Math.min(+q.page||1,pages));
  return {total,page,pages,results:rows.slice((page-1)*limit,page*limit).map(fn)};
}
const bookrow=([id,name,country,region,kind,image,tags,mask,lang,headline],fields)=>({
  id,name,country,region,kind,image:rel(image),tags:tags?tags.split('|'):[],headline,
  topics:fields.filter((k,i)=>Math.floor(mask/2**i)%2&&!['all','rich','accounts','fresh','deep','fieldwork','islanddata','detail','location','gaps'].includes(k))
});
let normalized;
const shard=s=>(s.codePointAt(0)*31+(Array.from(s.slice(0,4))[1]||' ').codePointAt(0))%512;
async function subjects(terms){
  const sets=await Promise.all(terms.filter(t=>Array.from(t).length>1).map(async t=>{
    const hits=new Set();
    const entries=await block('words/'+shard(t));
    for(const word in entries){
      if(!word.startsWith(t))continue;
      let n=0;
      for(const delta of entries[word]){
        if(!delta){n=0;continue;}
        n+=delta;hits.add(n-1);
      }
    }
    return hits;
  }));
  return sets;
}
function namesOf(rows){return normalized||=rows.map(r=>fold(r[1]));}
let lastBook,lastIndex;
function scopedRecord(row,fields,env){
  const k=row[0];
  const out=bookrow(row,fields);
  out.confidence=confidence(env.data,k);
  if(has(env.data.kinds,k))out.kind=env.data.kinds[k];
  out.scope=env.data.groups[scopeIndex(env.dir,k)];
  if(env.data.fix[k]?.[2])out.name=env.data.fix[k][2];
  if(k==='g340823'){out.tags=[];out.image='';out.headline='';out.topics=[];}
  return out;
}
function totals(env){
  const result={};
  for(const [i,k] of env.data.buckets.entries()){
    for(const [topic,n] of Object.entries(env.data.stats[k]))result[topic]=(result[topic]||0)+(env.allowed[i]?n:0);
  }
  return result;
}
async function book(q,env){
  const topic=q.topic||'rich',input=fold(q.q);
  if(!input&&!q.lang&&(!q.page||q.page==='1')){
    const {fields,first}=await front();
    const total=totals(env)[topic]||0;
    const list=env.data.buckets.flatMap((k,i)=>env.allowed[i]&&has(first[k],topic)?first[k][topic]:[]);
    list.sort((a,b)=>a[0]-b[0]);
    return {total,pages:Math.ceil(total/18),page:1,results:list.slice(0,18).map(([,row])=>scopedRecord(row,fields,env))};
  }
  const {fields,rows}=await books(),bit=2**fields.indexOf(topic);
  const key=JSON.stringify([topic,input,q.lang,env.signature]);
  const format=i=>scopedRecord(rows[i],fields,env);
  if(lastBook?.key===key)return slice(lastBook.matches,q,18,format);
  const matches=[];
  const terms=input.split(' ').filter(Boolean);
  const labels=terms.length?namesOf(rows):null;
  const sets=await subjects(terms);
  for(let i=0;i<rows.length;i++){
    const r=rows[i];
    if(!enabled(env,r[0])||!(Math.floor(r[7]/bit)%2)||q.lang&&q.lang!==r[8])continue;
    if(input){
      const label=labels[i];
      if((r[0]==='g340823'||!sets.length||!sets.every(set=>set.has(i)))&&!terms.every(t=>label.includes(t)))continue;
    }
    matches.push(i);
  }
  if(terms.length){
    const rank=i=>labels[i]===input?0:labels[i].startsWith(input)?1:labels[i].includes(input)?2:3;
    matches.sort((a,b)=>rank(a)-rank(b));
  }
  lastBook={key,matches};
  return slice(matches,q,18,format);
}
async function search(q,request,env){
  const text=q.trim(),serial=text.match(/^P0*(\d+)$/i),shapeId=text.match(/^#(\d+)$/);
  if(shapeId){
    const p=await place('g'+shapeId[1],env);
    return enabled(env,p.id)?[p]:[];
  }
  if(serial){
    const i=+serial[1]-1;
    let hit;
    if(i<0||i>=525430)hit=Object.values(await picks()).find(p=>p.card?.number===pad(i+1));
    else if(desktop)hit=(await (await fetch('/api/search?q='+pad(i+1))).json())[0];
    else hit=(await block('profiles/'+Math.floor(i/192)))[i%192];
    const key=hit&&canonical(env.data,hit.id);
    return key&&enabled(env,key)?[await place(key,env)]:[];
  }
  const xy=text.replaceAll('−','-').match(/^([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)$/);
  if(xy){
    const lat=+xy[1],lon=+xy[2],rad=Math.PI/180;
    const rows=(await atlas()).features.filter(x=>visibleStory(x,env)).map(x=>media({...x,scope:'ocean'}));
    const d=1.5;
    if(Math.abs(lat)>90||Math.abs(lon)>180)return [];
    const wrap=x=>(x+540)%360-180;
    const reach=Math.min(35,d/Math.max(.01,Math.cos(lat*rad)));
    rows.push(...await view({west:wrap(lon-reach),east:wrap(lon+reach),north:Math.min(90,lat+d),south:Math.max(-90,lat-d),zoom:13,lines:'0',closest:true},request,env));
    for(const p of rows)p.distance=+((12742.018*Math.asin(Math.sqrt(Math.sin((lat-p.lat)*rad/2)**2+Math.cos(p.lat*rad)*Math.cos(lat*rad)*Math.sin((lon-p.lon)*rad/2)**2)))).toFixed(2);
    return [...new Map(rows.sort((a,b)=>a.distance-b.distance).map(p=>[p.id,p])).values()].slice(0,15);
  }
  const term=fold(text);
  if(!term)return [];
  const parts=term.split(' '),prefix=parts.find(t=>Array.from(t).length>=2);
  const score=name=>name===term?0:name.startsWith(term)?1:name.includes(term)?2:3;
  if(prefix){
    const titles=await block('titles/'+shard(prefix));
    if(!live.has(request))return [];
    const fast=[],seen=new Set();
    for(const [source,original,country,region,kind] of titles.concat(env.data.renamed||[])){
      const id=canonical(env.data,source);
      const alias=source!==id;
      if(alias&&env.data.stories[id]!==source)continue;
      if(seen.has(id)||!enabled(env,id))continue;
      const name=alias?original:env.data.fix[id]?.[2]||original;
      const label=fold(name);
      if(parts.every(t=>label.includes(t))){seen.add(id);fast.push({id,name,country,region,kind:env.data.kinds[id]||kind,confidence:confidence(env.data,id),scope:env.data.groups[scopeIndex(env.dir,id)],rank:score(label)});}
    }
    if(fast.length)return fast.sort((a,b)=>a.rank-b.rank).slice(0,22);
  }
  const {rows,fields}=await books(),labels=namesOf(rows);
  if(!live.has(request))return [];
  const hits=[];
  const compact=term.replaceAll(' ','');
  for(let i=0;i<labels.length;i++){
    if((labels[i].includes(term)||labels[i].replaceAll(' ','').includes(compact))&&enabled(env,rows[i][0]))hits.push(i);
  }
  if(!hits.length&&prefix){
    const sets=await subjects(parts);
    for(const i of sets[0])if(rows[i][0]!=='g340823'&&sets.every(set=>set.has(i))&&enabled(env,rows[i][0]))hits.push(i);
  }
  return hits.sort((a,b)=>score(labels[a])-score(labels[b])||a-b).slice(0,22).map(i=>scopedRecord(rows[i],fields,env));
}
async function query(path,id,scopes,ratings){
  const [name,params]=path.split('?'),q=Object.fromEntries(new URLSearchParams(params));
  const data=await layers();
  const allowed=data.buckets.map((_,i)=>scopes.includes(data.groups[categoryIndex(i)])&&(i===5||ratings.includes(level(i))));
  const env={allowed,data,signature:scopes.join(',')+'|'+ratings.join(',')};
  if(!['view','atlas','zones','place'].includes(name))env.dir=await members();
  switch(name){
    case 'atlas':{
      const a=await atlas();
      return {...a,features:a.features.filter(x=>visibleStory(x,env)).map(x=>media({...x,scope:'ocean'})),
        stats:{...a.stats,book:totals(env),scopes:data.scopes,
          ratings:data.buckets.reduce((counts,k,i)=>{counts[level(i)]=(counts[level(i)]||0)+(data.sizes[k]||0);return counts},{}),
          available:data.buckets.reduce((counts,k,i)=>{
            const cat=data.groups[categoryIndex(i)];
            counts[cat]=(counts[cat]||0)+(i===5||ratings.includes(level(i))?data.sizes[k]||0:0);
            return counts;
          },{})}};
    }
    case 'zones':return (await block('zones')).map(z=>({...z,count:(data.zones[z.code]||[]).reduce((n,v,i)=>n+(allowed[i]?v:0),0)})).filter(z=>z.count);
    case 'place':return place(q.id,env);
    case 'view':return view(q,id,env);
    case 'book':return book(q,env);
    case 'search':return search(q.q,id,env);
    case 'random':{
      const deck=await block('decks/'+Math.floor(Math.random()*64));
      let ids=deck.flatMap(([rich],i)=>allowed[i]?rich:[]);
      if(!ids.length||Math.random()>.91)ids=deck.flatMap(([rich,rest],i)=>allowed[i]?rich.concat(rest):[]);
      if(!ids.length)ids=Object.entries(data.rare).flatMap(([i,keys])=>allowed[i]?keys:[]);
      if(!ids.length)throw Error('No matching islands');
      return place(ids[Math.floor(Math.random()*ids.length)],env);
    }
    case 'sites':{
      const s=await block('sites/'+(+q.shape%512));
      return slice((s[q.shape]||[]).filter(a=>a[5]===q.category&&fold(a[0]).includes(fold(q.q))),q,24,([name,id,lat,lon,pop,,type])=>({name,id,lat,lon,pop,type}));
    }
    case 'index':{
      const key=JSON.stringify([q.zone,q.named,q.size,q.sort,env.signature]);
      const format=([sid,,area,townKm,raw,name,,country])=>{
        const id=canonical(data,raw);
        return {id,confidence:confidence(data,id),name:data.fix[id]?.[2]||name||'Unnamed island '+sid,country,area,townKm,scope:data.groups[scopeIndex(env.dir,id)]};
      };
      if(lastIndex?.key===key)return slice(lastIndex.rows,q,30,format);
      const source=await survey();
      if(!live.has(id))return;
      const rows=source.filter(([,zone,a,,k,,named])=>enabled(env,canonical(data,k))&&(!q.zone||zone===q.zone)&&(!q.named||named===(q.named==='yes'))&&(!q.size||(a<.01?'tiny':a<1?'small':a<100?'medium':'large')===q.size));
      const compare={smallest:(a,b)=>a[2]-b[2],largest:(a,b)=>b[2]-a[2],remote:(a,b)=>b[3]-a[3],town:(a,b)=>a[3]-b[3]};
      rows.sort(compare[q.sort]||((a,b)=>a[5]&&b[5]?a[5].localeCompare(b[5]):Number(!a[5])-Number(!b[5])));
      lastIndex={key,rows};
      return slice(rows,q,30,format);
    }
    default:throw Error('Unknown atlas query');
  }
}
self.onmessage=async({data:{id,path,cancel,scopes=['ocean'],ratings=['atlas','verified']}})=>{
  if(cancel){live.delete(cancel);return;}
  live.add(id);
  try{
    const result=await query(path,id,scopes,ratings);
    if(live.has(id))self.postMessage({id,result});
  }catch(e){if(live.has(id))self.postMessage({id,error:String(e.message)});}
  finally{live.delete(id);}
};
