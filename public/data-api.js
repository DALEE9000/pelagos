// Both readers share a scope-aware spatial worker. The desktop reader
// still loads full profiles and site directories from its SQLite service.
export const hosted=document.documentElement.hasAttribute('data-pages');
const categories=['ocean','freshwater','ice','historical','other','quarantine'];
let active=['ocean'];
function clean(values){
  const keep=categories.filter(k=>Array.isArray(values)&&values.includes(k));
  return keep.length?keep:['ocean'];
}
try{active=clean(JSON.parse(localStorage.getItem('pelagos.scopes')));}catch{}
export function getScopes(){return active.slice();}
export function setScopes(values){
  active=clean(values);
  try{localStorage.setItem('pelagos.scopes',JSON.stringify(active));}catch{}
  return getScopes();
}
let worker,seq=0;
const inflight=new Map();
function request(path,signal){
  if(!worker){
    const url=new URL('./atlas-worker.js',import.meta.url);
    if(!hosted)url.searchParams.set('desktop','1');
    worker=new Worker(url,{type:'module'});
    worker.onmessage=({data:{id,result,error}})=>{
      const pending=inflight.get(id);
      if(!pending)return;
      pending.done();
      if(error)pending.reject(Error(error));else pending.resolve(result);
    };
    worker.onerror=()=>{
      for(const p of inflight.values()){p.done();p.reject(Error('Atlas worker failed'));}
      worker.terminate();worker=null;
    };
  }
  return new Promise((resolve,reject)=>{
    const id=++seq;
    const abort=()=>{inflight.delete(id);worker?.postMessage({cancel:id});reject(new DOMException('Aborted','AbortError'));};
    if(signal?.aborted)return abort();
    signal?.addEventListener('abort',abort,{once:true});
    inflight.set(id,{resolve,reject,done:()=>{inflight.delete(id);signal?.removeEventListener('abort',abort);}});
    worker.postMessage({id,path,scopes:active});
  });
}
export async function get(path,signal) {
  if(hosted||!path.startsWith('sites?'))return request(path,signal);
  const res=await fetch('/api/'+path,{signal});
  if(!res.ok) throw Error('Could not load data');
  return res.json();
}
export function tileURL(z,x,y){
  return hosted?'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/'+z+'/'+y+'/'+x:'/tiles/'+z+'/'+x+'/'+y+'.jpg';
}
