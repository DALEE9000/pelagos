// The published atlas uses small immutable blocks. All decompression,
// search, clipping and catalog sorting happen away from the animation loop.
const cache=new Map(),pending=new Map(),live=new Set();
let total=0;
const base=new URL('../catalog/',import.meta.url);
async function block(path) {
  if(cache.has(path)){
    const entry=cache.get(path);cache.delete(path);cache.set(path,entry);return entry.data;
  }
  if(pending.has(path))return pending.get(path);
  const task=(async()=>{
    const res=await fetch(new URL(path+'.bin',base));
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
const atlas=once('atlas'),picks=once('special'),tiles=once('tiles'),front=once('front'),books=once('library'),survey=once('survey');
const rel=url=>url?.startsWith('/')?'public'+url:url;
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
async function place(key){
  let p;
  if(key==='bora-bora')p=await block('home');
  else if(!/^[gn]-?\d+$/.test(key))p=(await picks())[key];
  else{
    const num=Number(key.slice(1)),route=await block('lookup/'+((num%256+256)%256)),serial=route[key];
    if(!serial)throw Error('Unknown marker');
    const part=Math.floor((serial-1)/192),i=(serial-1)%192;
    const [group,near,patch]=await Promise.all([block('profiles/'+part),block('near/'+part),route['+'+key]?block('plus/'+part):null]);
    p={...group[i],...patch?.[i]};
    if(!patch&&p.id!==key&&/^[gn]-?\d+$/.test(p.id)){
      const r=await block('lookup/'+((Number(p.id.slice(1))%256+256)%256));
      if(r['+'+p.id])Object.assign(p,(await block('plus/'+part))[i]);
    }
    if(p.boundary){p.geometry=shape(p.boundary);delete p.boundary;}
    p.nearby=near[i].map(([id,name,country,distance])=>({id,name:name||'Unnamed island '+id.slice(1),country,distance,kind:'island'}));
  }
  if(!p)throw Error('Missing island');
  media(p);media(p.book?.alternate);
  return p;
}
const toMarker=([id,name,lat,lon,country,group,shapeId,serial,z,area])=>({id,name:name||'Unnamed island '+shapeId,lat,lon,country,kind:group?'archipelago':'island',shapeId,area});
function inBox(a,b,w,e,s,n){return a>=s&&a<=n&&(w<=e?b>=w&&b<=e:b>=w||b<=e);}
let tileKeys;
async function view(q,request){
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
          if(tileKeys.has(code))u.push(code);
        }
      }
    }
  }
  const found=[];
  // Limit concurrency near the poles, where many longitudes meet.
  for(let i=0;i<u.length;i+=8){
    if(!live.has(request))return [];
    for(const pack of await Promise.all(u.slice(i,i+8).map(t=>block('map/'+t)))){
      for(const p of pack)if((p[8]<=Math.max(3,z)||z>=10)&&inBox(p[2],p[3],w,e,s,n))found.push(p);
    }
  }
  found.sort((a,b)=>a[8]-b[8]||Number(!a[1])-Number(!b[1])||b[9]-a[9]);
  const cells=new Set(),markers=[],groups=new Map();
  for(const point of found){
    const size=(z<4?160:66)/2**Math.max(z,3),key=Math.floor(point[2]/size)+','+Math.floor(point[3]/size);
    if(z<10&&cells.has(key))continue;
    cells.add(key);
    const p=toMarker(point);
    markers.push(p);
    if(z>=9&&p.shapeId!=null&&q.lines!=='0'){
      const tile=Math.floor((p.lon+180)/3)+'-'+Math.floor((p.lat+90)/3);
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
async function book(q){
  const topic=q.topic||'rich',input=fold(q.q);
  if(!input&&!q.lang&&(!q.page||q.page==='1')){
    const pre=(await front())[topic];
    if(pre)return {...pre,results:pre.results.map(media)};
  }
  const {fields,rows}=await books(),bit=2**fields.indexOf(topic);
  const key=JSON.stringify([topic,input,q.lang]);
  const format=i=>bookrow(rows[i],fields);
  if(lastBook?.key===key)return slice(lastBook.matches,q,18,format);
  const matches=[];
  const terms=input.split(' ').filter(Boolean);
  const labels=terms.length?namesOf(rows):null;
  const sets=await subjects(terms);
  for(let i=0;i<rows.length;i++){
    const r=rows[i];
    if(!(Math.floor(r[7]/bit)%2)||q.lang&&q.lang!==r[8])continue;
    if(!sets.every(set=>set.has(i))||(!sets.length&&input&&!labels[i].includes(input)))continue;
    matches.push(i);
  }
  if(terms.length){
    const rank=i=>labels[i]===input?0:labels[i].startsWith(input)?1:labels[i].includes(input)?2:3;
    matches.sort((a,b)=>rank(a)-rank(b));
  }
  lastBook={key,matches};
  return slice(matches,q,18,format);
}
async function search(q,request){
  const text=q.trim(),serial=text.match(/^P0*(\d+)$/i),shapeId=text.match(/^#(\d+)$/);
  if(shapeId)return [await place('g'+shapeId[1])];
  if(serial){
    const i=+serial[1]-1;
    if(i<0||i>=525430)return Object.values(await picks()).filter(p=>p.card?.number===pad(i+1)).map(media);
    return [media((await block('profiles/'+Math.floor(i/192)))[i%192])];
  }
  const xy=text.replaceAll('−','-').match(/^([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)$/);
  if(xy){
    const lat=+xy[1],lon=+xy[2],rad=Math.PI/180;
    const rows=(await atlas()).features.map(x=>({...x}));
    const d=1.5;
    if(Math.abs(lat)>90||Math.abs(lon)>180)return [];
    const wrap=x=>(x+540)%360-180;
    const reach=Math.min(35,d/Math.max(.01,Math.cos(lat*rad)));
    rows.push(...await view({west:wrap(lon-reach),east:wrap(lon+reach),north:Math.min(90,lat+d),south:Math.max(-90,lat-d),zoom:13,lines:'0',closest:true},request));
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
    const fast=[];
    for(const [id,name,country,region,kind] of titles){
      const label=fold(name);
      if(parts.every(t=>label.includes(t)))fast.push({id,name,country,region,kind,rank:score(label)});
    }
    if(fast.length)return fast.sort((a,b)=>a.rank-b.rank).slice(0,22);
  }
  const {rows,fields}=await books(),labels=namesOf(rows);
  if(!live.has(request))return [];
  const hits=[];
  const compact=term.replaceAll(' ','');
  for(let i=0;i<labels.length;i++){
    if(labels[i].includes(term)||labels[i].replaceAll(' ','').includes(compact))hits.push(i);
  }
  if(!hits.length&&prefix){
    const sets=await subjects(parts);
    for(const i of sets[0])if(sets.every(set=>set.has(i)))hits.push(i);
  }
  return hits.sort((a,b)=>score(labels[a])-score(labels[b])||a-b).slice(0,22).map(i=>bookrow(rows[i],fields));
}
async function query(path,id){
  const [name,params]=path.split('?'),q=Object.fromEntries(new URLSearchParams(params));
  switch(name){
    case 'atlas':{const a=await atlas();a.features.forEach(media);return a;}
    case 'zones':return block('zones');
    case 'place':return place(q.id);
    case 'view':return view(q,id);
    case 'book':return book(q);
    case 'search':return search(q.q,id);
    case 'random':{
      const deck=await block('draw/'+Math.floor(Math.random()*128));
      const ids=deck[Math.random()<.91?0:1];
      return place(ids[Math.floor(Math.random()*ids.length)]);
    }
    case 'sites':{
      const s=await block('sites/'+(+q.shape%512));
      return slice((s[q.shape]||[]).filter(a=>a[5]===q.category&&fold(a[0]).includes(fold(q.q))),q,24,([name,id,lat,lon,pop,,type])=>({name,id,lat,lon,pop,type}));
    }
    case 'index':{
      const key=JSON.stringify([q.zone,q.named,q.size,q.sort]);
      const format=([sid,,area,townKm,id,name,,country])=>({id,name:name||'Unnamed island '+sid,country,area,townKm});
      if(lastIndex?.key===key)return slice(lastIndex.rows,q,30,format);
      const source=await survey();
      if(!live.has(id))return;
      const rows=source.filter(([,zone,a,,,,named])=>(!q.zone||zone===q.zone)&&(!q.named||named===(q.named==='yes'))&&(!q.size||(a<.01?'tiny':a<1?'small':a<100?'medium':'large')===q.size));
      const compare={smallest:(a,b)=>a[2]-b[2],largest:(a,b)=>b[2]-a[2],remote:(a,b)=>b[3]-a[3],town:(a,b)=>a[3]-b[3]};
      rows.sort(compare[q.sort]||((a,b)=>a[5]&&b[5]?a[5].localeCompare(b[5]):Number(!a[5])-Number(!b[5])));
      lastIndex={key,rows};
      return slice(rows,q,30,format);
    }
    default:throw Error('Unknown atlas query');
  }
}
self.onmessage=async({data:{id,path,cancel}})=>{
  if(cancel){live.delete(cancel);return;}
  live.add(id);
  try{
    const result=await query(path,id);
    if(live.has(id))self.postMessage({id,result});
  }catch(e){if(live.has(id))self.postMessage({id,error:String(e.message)});}
  finally{live.delete(id);}
};
