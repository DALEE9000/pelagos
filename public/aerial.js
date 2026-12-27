// On-demand visual check around a pin using the globe's World Imagery layer.
// Mercator tiles stop before the poles. The diagram stays available offline.
import {tileURL} from './data-api.js';
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
export function aerial(p,viewer) {
  if(!viewer||Math.abs(p.lat)>85)return;
  const controls=viewer.querySelector('.aerial-controls'), base=viewer.querySelector('.pictured'), stage=viewer.querySelector('.from-above');
  const [toggle,less,more]=controls.querySelectorAll('button');
  controls.hidden=false;
  let version=0;
  const rad=p.lat*Math.PI/180;
  const widthKM=40075*Math.cos(rad);
  let z=clamp(Math.round(Math.log2(widthKM/Math.max(1.4,Math.sqrt(p.area||1)*2.4)))+1,3,16);
  function render() {
    const request=++version;
    const n=2**z;
    const x=(p.lon+180)*n/360,y=(1-Math.asinh(Math.tan(rad))/Math.PI)*n/2;
    const scale=stage.clientWidth>520?256:205;
    const width=stage.clientWidth,height=stage.clientHeight;
    stage.replaceChildren();
    less.disabled=z<=3;
    more.disabled=z>=17;
    const info=document.createElement('div');
    info.textContent='Loading satellite imagery…';
    stage.append(info);
    const tiles=[];
    const col=width/(scale*2),row=height/(scale*2);
    for(let i=Math.floor(x-col);i<x+col;i++) for(let j=Math.max(0,Math.floor(y-row));j<Math.min(n,y+row);j++){
      const img=new Image();
      img.alt='';
      img.referrerPolicy='no-referrer';
      img.style.cssText='width:'+scale+'px;height:'+scale+'px;left:'+Math.round(width/2+(i-x)*scale)+'px;top:'+Math.round(height/2+(j-y)*scale)+'px';
      img.src=tileURL(z,((i+n)%n),j);
      tiles.push(img);
    }
    Promise.all(tiles.map(im=>im.decode())).then(()=>{
      if(version!==request)return;
      const km=widthKM/n*width/scale;
      stage.replaceChildren(...tiles);
      const bar=document.createElement('span');
      bar.textContent='View spans ≈ '+(km<1?Math.round(km*1000)+' m':km<10?km.toFixed(1)+' km':Math.round(km).toLocaleString()+' km');
      stage.append(bar);
    }).catch(()=>{if(version===request)info.textContent='Imagery unavailable. Try zooming out or return to the atlas view.';});
  }
  toggle.onclick=()=>{
    const show=stage.hidden;
    version++;
    base.hidden=show;
    stage.hidden=!show;
    viewer.querySelector('.aerial-source').hidden=!show;
    more.hidden=less.hidden=!show;
    toggle.textContent=show?'Atlas view':'Satellite view';
    toggle.setAttribute('aria-pressed',String(show));
    if(show)render();
  };
  less.onclick=()=>{if(z>3){z--;render();}};
  more.onclick=()=>{if(z<17){z++;render();}};
  const resize=()=>{if(!stage.hidden&&stage.isConnected)render();};
  const watcher=new ResizeObserver(resize);
  watcher.observe(viewer);
  const cleanup=new MutationObserver(()=>{
    if(!viewer.isConnected){watcher.disconnect();cleanup.disconnect();version++;}
  });
  cleanup.observe(viewer.closest('#dialog-body'),{childList:true});
}
