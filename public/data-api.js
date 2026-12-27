// The desktop atlas reads SQLite locally. Pages uses an isolated worker and
// fetches a spatial tile, directory or card block only when a reader needs it.
export const hosted=document.documentElement.hasAttribute('data-pages');
let worker,seq=0;
const inflight=new Map();
function request(path,signal){
  if(!worker){
    worker=new Worker(new URL('./atlas-worker.js',import.meta.url),{type:'module'});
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
    worker.postMessage({id,path});
  });
}
export async function get(path,signal) {
  if(hosted)return request(path,signal);
  const res=await fetch('/api/'+path,{signal});
  if(!res.ok) throw Error('Could not load data');
  return res.json();
}
export function tileURL(z,x,y){
  return hosted?'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/'+z+'/'+y+'/'+x:'/tiles/'+z+'/'+x+'/'+y+'.jpg';
}
