import {earth, satellite, project, invert, clamp, wrap, rad, bounds} from './globe.js';

const $ = id => document.getElementById(id);
const tau = Math.PI * 2;
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const font = 'Manrope, sans-serif';
const compact = matchMedia('(max-width:760px)');
const home = {lat:-10,lon:-167,zoom:1};
const labelPositions = [
  ['NORTH PACIFIC',28,-168], ['SOUTH PACIFIC',-34,-141],
  ['INDIAN OCEAN',-17,77], ['NORTH ATLANTIC',26,-40], ['SOUTH ATLANTIC',-25,-18],
  ['SOUTHERN OCEAN',-55,69], ['ARCTIC OCEAN',82,32],
  ['AUSTRALIA',-24,134,1], ['AFRICA',6,21,1], ['ASIA',43,97,1],
  ['SOUTH AMERICA',-12,-58,1], ['NORTH AMERICA',50,-103,1],
  ['EUROPE',51,19,1], ['ANTARCTICA',-79,145,1],
  ['NEW ZEALAND',-43,172,1],['HAWAIʻI',21,-157,1],
  ['Philippine Sea',18,134,2],['Coral Sea',-16,156,2],['Tasman Sea',-39,160,2],
  ['Bering Sea',57,178,2],['Caribbean Sea',14,-76,2],['Arabian Sea',13,65,2],
  ['Mediterranean Sea',35,18,2],['Labrador Sea',58,-52,2],['Sea of Japan',40,135,2],
  ['Gulf of Alaska',56,-148,2],['Bay of Bengal',14,89,2],['Norwegian Sea',66,1,2]
];

export function coordinate(lat,lon,digits=3) {
  return Math.abs(lat).toFixed(digits)+'° '+(lat<0?'S':'N')+'  '+Math.abs(lon).toFixed(digits)+'° '+(lon<0?'W':'E');
}
export function rings(geo) {
  if (!geo) return [];
  if (geo.type === 'Feature') return rings(geo.geometry);
  if (geo.type === 'Polygon') return geo.coordinates;
  if (geo.type === 'MultiPolygon') return geo.coordinates.flat();
  return [];
}

function stars(canvas) {
  const ctx = canvas.getContext('2d'), w=canvas.width, h=canvas.height;
  let seed=171;
  const rand=()=> (seed=seed*16807%2147483647)/2147483647;
  ctx.clearRect(0,0,w,h);
  for(let i=0;i<w*h/550;i++) {
    const x=rand()*w,y=rand()*h,r=.3+Math.pow(rand(),8)*1.4;
    const light=rand()*.54+.1;
    if (r>1.61) {
      const glow=ctx.createRadialGradient(x,y,0,x,y,r*5);
      glow.addColorStop(0,'rgba(139,204,255,.23)');
      glow.addColorStop(1,'rgba(38,106,175,0)');
      ctx.fillStyle=glow;
      ctx.fillRect(x-r*5,y-r*5,r*10,r*10);
    }
    ctx.beginPath();ctx.arc(x,y,r,0,tau);
    ctx.fillStyle='rgba('+(rand()>.25?'177,210,247':'249,251,255')+','+light+')';
    ctx.fill();
  }
}

function line(ctx,x,y,X,Y) {
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);ctx.stroke();
}
function grid(ctx,v,cache) {
  ctx.lineWidth=.75;
  ctx.strokeStyle=v.r<2100?'rgba(135,219,255,.24)':'rgba(220,244,255,.27)';
  if (cache.camera===v.camera) {
    ctx.stroke(cache.path);
    return;
  }
  const b=bounds(v), step=[30,15,10,5,2,1,.5,.25,.1,.05,.02,.01,.005,.002,.001,.0005,.0002,.0001].find(k=>k*rad*v.r<175)||.0001;
  const a=b.west, z=b.east<a?b.east+360:b.east;
  const inc=Math.max(step/10,(z-a)/300);
  const lonStep=step*Math.max(1,Math.round(1/Math.max(v.c,.08)));
  if ((z-a)/lonStep>96) return;
  const path=new Path2D();
  function pen(start,end,delta,toPoint) {
    let move=true;
    for(let i=start;i<=end+delta;i+=delta) {
      const p=toPoint(Math.min(i,end));
      if (p.z<=0) {move=true;continue;}
      if(move) path.moveTo(p.x,p.y);
      else path.lineTo(p.x,p.y);
      move=false;
    }
  }
  for(let k=Math.ceil(a/lonStep)*lonStep;k<=z;k+=lonStep) pen(b.south,b.north,step/8,i=>project(v,i,k));
  for(let k=Math.ceil(b.south/step)*step;k<=b.north;k+=step) pen(a,z,inc,i=>project(v,k,i));
  cache.camera=v.camera;
  cache.path=path;
  ctx.stroke(path);
}

// Geometry survives many frames of a pan, then becomes collectible with its
// viewport response. Keep the latest projected path for tile-only redraws.
const geometryCache=new WeakMap();
function prepare(geometry) {
  const paths=rings(geometry).map(path=>{
    const xyz=new Float64Array(path.length*3);
    for(let i=0,j=0;i<path.length;i++,j+=3) {
      const lon=path[i][0]*rad,lat=path[i][1]*rad,c=Math.cos(lat);
      xyz[j]=c*Math.sin(lon);xyz[j+1]=c*Math.cos(lon);xyz[j+2]=Math.sin(lat);
    }
    return xyz;
  });
  const entry={paths};
  geometryCache.set(geometry,entry);
  return entry;
}
function projectOutline(v,paths) {
  const drawing=new Path2D(),sin=Math.sin(v.lon*rad),cos=Math.cos(v.lon*rad);
  let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
  for(const g of paths) {
    let move=true,lastX,lastY;
    for(let j=0;j<g.length;j+=3) {
      const flat=cos*g[j+1]+sin*g[j];
      if(v.c*flat+g[j+2]*v.s<0) {move=true;continue;}
      const x=v.x+v.r*(cos*g[j]-sin*g[j+1]),y=v.y+v.r*(v.s*flat-v.c*g[j+2]);
      x0=Math.min(x0,x);x1=Math.max(x1,x);
      y0=Math.min(y0,y);y1=Math.max(y1,y);
      if(move) drawing.moveTo(x,y);
      else if(v.moving&&j+3<g.length&&Math.abs(x-lastX)<1&&Math.abs(y-lastY)<1) continue;
      else drawing.lineTo(x,y);
      lastX=x;lastY=y;
      move=false;
    }
    drawing.closePath();
  }
  return x0>v.w||y0>v.h||x1<0||y1<0?null:{drawing,x0,x1,y0,y1};
}
function outline(ctx,v,p,selected,shapes) {
  if(!p.geometry) return;
  const entry=geometryCache.get(p.geometry)||prepare(p.geometry);
  if(entry.camera!==v.camera) {
    entry.camera=v.camera;
    entry.path=projectOutline(v,entry.paths);
  }
  if(!entry.path) return;
  const {drawing}=entry.path;
  ctx.fillStyle=selected?'#ffbc4b20':'#61e4c934';
  ctx.fill(drawing,'evenodd');
  ctx.strokeStyle=selected?'#ffd279':'#65f1d6';
  ctx.lineWidth=selected?2:1.1;
  ctx.stroke(drawing);
  if(!selected&&$('islands').checked) shapes.push({place:p,...entry.path});
}

function point(ctx,x,y,size,diamond=false) {
  ctx.beginPath();
  if(diamond) {
    ctx.moveTo(x,y-size);ctx.lineTo(x+size,y);ctx.lineTo(x,y+size);ctx.lineTo(x-size,y);ctx.closePath();
  } else ctx.arc(x,y,size,0,tau);
}
function marker(ctx,p,curated,hover) {
  const {x,y}=p, diamond=p.place.kind==='ocean';
  const color=diamond?'#d6a4ff':'#56f5e4';
  const radius=(diamond?5.9:curated?4.2:2.6)+(hover?2:0);
  point(ctx,x,y,radius+3,diamond);
  ctx.fillStyle=diamond?'#b17bff4a':'#4ce5e441';
  ctx.fill();
  point(ctx,x,y,radius,diamond);
  ctx.fillStyle=color;
  ctx.shadowColor=color;
  ctx.shadowBlur=curated?10:5;
  ctx.fill();
  ctx.shadowBlur=0;
  ctx.strokeStyle='#d4fffdcd';
  ctx.lineWidth=curated?.85:.5;
  ctx.stroke();
}

const sprites=new Map(),widths=new Map();
function sprite(p,dpr,hover=false) {
  const key=[dpr,p.place.kind==='ocean',p.curated,hover].join('/');
  let image=sprites.get(key);
  if(!image) {
    image=document.createElement('canvas');
    image.width=image.height=Math.ceil(56*dpr);
    const pen=image.getContext('2d');
    pen.scale(dpr,dpr);
    marker(pen,{x:28,y:28,place:p.place},p.curated,hover);
    sprites.set(key,image);
  }
  return image;
}
function textWidth(ctx,text) {
  const id=ctx.font+'|'+ctx.letterSpacing+'|'+text;
  if(!widths.has(id)) {
    if(widths.size>3000) widths.clear();
    widths.set(id,ctx.measureText(text).width);
  }
  return widths.get(id);
}

function active(ctx,p,v) {
  const {x,y}=p,color='#ffca69';
  for(const r of [24,15,7]) {
    point(ctx,x,y,r);
    ctx.fillStyle=r===7?'#ffbe4a':r===15?'#ffa61b3d':'#ffc1501d';
    ctx.strokeStyle=r===7?'#fff9db':r===15?'#ffce74ee':'#ffca6973';
    ctx.lineWidth=r===7?2:1;
    ctx.shadowColor='#ffb431';
    ctx.shadowBlur=r===7?14:0;
    ctx.fill();ctx.stroke();
  }
  ctx.shadowBlur=0;
  ctx.font='750 '+(compact.matches?'12px ':'14px ')+font;
  let name=p.place.name;
  if(name.length>26) name=name.slice(0,25)+'…';
  const width=textWidth(ctx,name)+26;
  const reverse=x+width+65>v.edge && x-width-60>(compact.matches?48:65);
  const offset=compact.matches?39:50;
  const end=x+(reverse?-offset:offset);
  const Y=y+(y<84?offset:-offset);
  const X=clamp(reverse?end-width:end,10,v.w-width-10);
  ctx.strokeStyle=color;ctx.lineWidth=1;
  ctx.beginPath();ctx.moveTo(x+(reverse?-11:11),y+(Y<y?-11:11));ctx.lineTo(end+(reverse?9:-9),Y);ctx.lineTo(reverse?X+width:X,Y);ctx.stroke();
  ctx.beginPath();ctx.roundRect(X,Y-16,width,32,8);
  ctx.fillStyle='#122132f5';ctx.fill();ctx.strokeStyle='#ffce78c4';ctx.stroke();
  ctx.fillStyle='#ffdc91';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.fillText(name,X+width/2,Y+.25);
  p.rect=[X,Y-16,width,32];
}

function overlay(ctx,v,places,more,focus) {
  const points=[],occupied=new Map();
  const islands=$('islands').checked,sights=$('sights').checked;
  function collision(x,y,w,h) {
    for(let i=Math.floor((y-h/2)/32);i<=Math.floor((y+h/2)/32);i++) {
      const row=occupied.get(i);
      if(row) for(const r of row) if(Math.abs(r[0]-x)<(w+r[2])/2&&Math.abs(r[1]-y)<(h+r[3])/2) return true;
    }
    return false;
  }
  function spot(x,y,w,h) {
    const box=[x,y,w,h];
    for(let i=Math.floor((y-h/2)/32);i<=Math.floor((y+h/2)/32);i++) {
      if(!occupied.has(i)) occupied.set(i,[]);
      occupied.get(i).push(box);
    }
  }
  const pin=(place,curated,selected=false)=>{
    if (!place||(!selected&&(!(place.kind==='ocean'?sights:islands)||place.id===focus?.id))) return;
    const p=project(v,place.lat,place.lon);
    if(p.z<.08 || p.x<-8 || p.x>v.w+8 || p.y<-8 || p.y>v.h+8) return;
    if (!selected && collision(p.x,p.y,curated?18:11,curated?18:11)) return;
    p.place=place;p.curated=curated;
    points.push(p);
    spot(p.x,p.y,selected?47:curated?18:11,selected?47:curated?18:11);
    return p;
  };
  const current=pin(focus,true,true);
  places.forEach(place=>pin(place,true));
  more.forEach(place=>pin(place,false));
  for(const p of points) if(p!==current) {
    if(v.moving) ctx.drawImage(sprite(p,v.dpr),p.x-28,p.y-28,56,56);
    else marker(ctx,p,p.curated,false);
  }
  if (current) {
    active(ctx,current,v);
    const [x,y,w,h]=current.rect;
    spot(x+w/2,y+h/2,w+9,h+9);
  }
  if ($('labels').checked) {
    ctx.textAlign='center';ctx.textBaseline='middle';
    ctx.shadowColor='#000c';ctx.shadowBlur=5;
    for(const p of points) {
      if(p===current || (!p.curated&&v.zoom<2) || (p.place.name.length>25&&v.zoom<3)) continue;
      if(p.z<.31 || v.zoom<1.25&&compact.matches) continue;
      ctx.font=(p.curated?'650 12px ':'600 11px ')+font;
      const name=p.place.name, width=textWidth(ctx,name)+10;
      const X=p.x,Y=p.y+20;
      if (collision(X,Y,width,19)||X-width/2<4||X+width/2>v.w) continue;
      spot(X,Y,width,21);
      ctx.fillStyle=p.curated?'#e6f6ff':'#cde3f3';ctx.fillText(name,X,Y);
      p.rect=[X-width/2,Y-9,width,18];
    }
    if(v.zoom<4) for(const [name,lat,lon,kind] of labelPositions) {
      const {x,y,z}=project(v,lat,lon);
      if(z<.39||kind===2&&v.zoom<1.55||x<30||x>v.w-30||y<10||y>v.h-10||compact.matches&&kind) continue;
      const big=!kind, size=big?12:10;
      ctx.font=(kind===2?'italic 500 ':big?'650 ':'700 ')+size+'px '+font;
      ctx.letterSpacing=big?'3.6px':'1.9px';
      const w=textWidth(ctx,name);
      if(!collision(x,y,w+5,19)) {
        ctx.fillStyle=big?'#c4e5ffb8':'#d4e6f9b5';ctx.fillText(name,x,y);
        spot(x,y,w+5,22);
      }
      ctx.letterSpacing='0px';
    }
    ctx.shadowBlur=0;
  }
  return points;
}

import {borderLayer} from './borders.js';
import {get} from './data-api.js';
export function createMap(onSelect) {
  const borders=borderLayer(redraw);
  try{$('borders').checked=localStorage.getItem('pelagos.borders')==='1';}catch{}
  $('borders').addEventListener('change',()=>{try{localStorage.setItem('pelagos.borders',$('borders').checked?'1':'0');}catch{}});
  const canvas=$('map'), ctx=canvas.getContext('2d'), hint=$('hint'),sky=$('sky');
  const halo=document.createElement('canvas');
  halo.setAttribute('aria-hidden','true');
  halo.style.cssText='pointer-events:none;display:none;width:56px;height:56px;inset:0 auto auto 0';
  canvas.after(halo);
  const v={...home},gridCache={};
  let places=[],more=[],focus=null,points=[],shapes=[],hover=null;
  let request=0,motion,timer,controller,drag,rad0=1,lastView='',pendingView='',hoverFrame=0,cursor;
  const globe=earth($('earth'),redraw), tiles=satellite(()=>{if(!v.moving&&$('imagery').checked)redraw();});
  const pointers=new Map();
  function resize() {
    const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio,2);
    if(!w||!h) return;
    const card=$('dossier'),right=compact.matches||card.hidden?0:card.offsetWidth;
    const visibleHeight=h-(card.hidden?0:card.offsetHeight+29);
    const resized=w!==v.w||h!==v.h||dpr!==v.dpr;
    if(!resized&&right===v.right&&visibleHeight===v.visibleHeight) return;
    if(resized) {
      Object.assign(v,{w,h,dpr});
      for(const c of [canvas,sky]) {
        if(c.width!==Math.floor(w*dpr)) c.width=w*dpr;
        if(c.height!==Math.floor(h*dpr)) c.height=h*dpr;
      }
      sprites.clear();
      stars(sky);
      ctx.setTransform(dpr,0,0,dpr,0,0);
    }
    v.right=right;
    v.visibleHeight=visibleHeight;
    v.edge=right?w-right-30:w;
    v.x=(w-right)/2;
    v.y=compact.matches?(visibleHeight+36)*.5:(h-64)*.5;
    rad0=compact.matches?Math.max(95,Math.min(w*.465,(visibleHeight-54)*.5)):Math.min((h-134)*.5,(w-right)*.399);
    rad0=Math.max(rad0,75);
    document.documentElement.style.setProperty('--axis',v.x+'px');
    document.documentElement.style.setProperty('--air-height',visibleHeight+'px');
    clearHover();
    if(motion||pointers.size) redraw();
    else settle();
  }
  function syncProjection() {
    v.r=rad0*v.zoom;
    v.c=Math.cos(v.lat*rad);
    v.s=Math.sin(v.lat*rad);
    v.level=Math.max(0,Math.log2(tau*v.r/256));
  }
  function paint(time) {
    request=0;
    if(motion) motion(time);
    if(!v.w||!v.h) return;
    syncProjection();
    v.camera=[v.lat,v.lon,v.r,v.x,v.y,v.w,v.h,v.moving].join('/');
    globe(v);
    ctx.clearRect(0,0,v.w,v.h);
    const showImagery=$('imagery').checked&&tiles(ctx,v);
    if($('esri').hidden===showImagery) $('esri').hidden=!showImagery;
    if ($('grid').checked) grid(ctx,v,gridCache);
    if ($('borders').checked) borders(ctx,v);
    shapes=[];
    if ($('lines').checked && v.zoom>2) {
      for (const p of more) if (p.id!==focus?.id) outline(ctx,v,p,false,shapes);
      if (focus) outline(ctx,v,focus,true,shapes);
    }
    points=overlay(ctx,v,places,more,focus);
    if(cursor&&!v.moving) updateHover();
    const coords=coordinate(v.lat,v.lon);
    if($('coords').textContent!==coords) $('coords').textContent=coords;
    const target=105*6371/v.r;
    const unit=10**Math.floor(Math.log10(target));
    const dist=unit*(target/unit>=5?5:target/unit>=2?2:1);
    if(v.lastRadius!==v.r) {
      v.lastRadius=v.r;
      $('measure').style.width=dist*v.r/6371+'px';
      const label=dist>=1?Math.round(dist)+' km':Math.round(dist*1000)+' m';
      if($('measure').textContent!==label) $('measure').textContent=label;
      $('in').disabled=v.zoom>=maxZoom();
      $('out').disabled=v.zoom<=.7;
    }
  }
  function redraw() {if(!request) request=requestAnimationFrame(paint);}
  function maxZoom() {return 256 * 2**18 / (tau*rad0);}
  function settle(inFrame=false) {
    v.moving=false;
    if(!inFrame) redraw();
    clearTimeout(timer);
    if(!v.w||!v.h) return;
    // Background tabs can fire the timer before the first animation frame.
    // Snapshot the settled camera without relying on paint() having run.
    syncProjection();
    const params={...bounds(v),zoom:Math.floor(v.level)};
    if(!Object.values(params).every(Number.isFinite)) return;
    params.lines=$('lines').checked?'1':'0';
    const view='view?'+new URLSearchParams(params);
    if(controller&&!controller.signal.aborted&&pendingView===view) return;
    controller?.abort();
    if(lastView===view) return;
    timer=setTimeout(async()=>{
      const owner=controller=new AbortController();
      pendingView=view;
      try {
          const result=await get(view,owner.signal);
          if(!owner.signal.aborted){lastView=view;more=result;redraw();}
      } catch(e) {if(e.name!=='AbortError') console.warn('Unable to load local map',e);}
      finally {if(controller===owner) {controller=null;pendingView='';}}
    },120);
  }
  function stop() {
    motion=null;
    clearTimeout(timer);
    controller?.abort();
    v.moving=true;
    clearHover();
  }
  function move(lat,lon,zoom=v.zoom,duration=780) {
    stop();
    const from={...v},delta=wrap(lon-v.lon),ratio=clamp(zoom,.7,maxZoom())/v.zoom;
    const start=performance.now(), arc=Math.hypot(delta,lat-v.lat);
    const pull=Math.min(1,arc/24)*Math.log(Math.max(1,Math.min(from.zoom,zoom)));
    motion=t=>{
      const a=duration&& !reduce.matches ? clamp((t-start)/duration,0,1):1;
      const k=a*a*(3-2*a);
      v.lat=clamp(from.lat+(lat-from.lat)*k,-90,90);
      v.lon=wrap(from.lon+delta*k);
      v.zoom=clamp(from.zoom*ratio**k/Math.exp(pull*Math.sin(k*Math.PI)),.7,maxZoom());
      if(a<1) redraw();
      else {motion=null;settle(true);}
    };
    redraw();
  }
  function jump(p,detail=false) {
    let zoom=1;
    if(detail) {
      const paths=rings(p.geometry);
      let radius=0;
      for(const path of paths) for(const [lon,lat] of path) {
        radius=Math.max(radius,Math.hypot((lat-p.lat),wrap(lon-p.lon)*Math.cos(p.lat*rad))*rad);
      }
      if(!radius) radius=p.area?Math.sqrt(p.area/Math.PI)*1.45/6371:(p.kind==='ocean'?.11:.0009);
      const size=compact.matches?Math.min(v.x,v.y):rad0;
      zoom=clamp(.58*size/(radius*rad0),1,maxZoom());
    }
    move(p.lat,p.lon,zoom,detail?1160:880);
  }
  function clearHover() {
    if(hoverFrame) cancelAnimationFrame(hoverFrame);
    hoverFrame=0;
    cursor=null;
    hover=null;
    if(!hint.hidden) hint.hidden=true;
    if(halo.style.display!=='none') halo.style.display='none';
    if(!pointers.size) canvas.style.cursor='grab';
  }
  function updateHover() {
    if(hoverFrame) cancelAnimationFrame(hoverFrame);
    hoverFrame=0;
    if(!cursor||v.moving) return;
    const p=hit(cursor.x,cursor.y);
    if(hover===p) return;
    hover=p;
    canvas.style.cursor=p?'pointer':'grab';
    const show=p&&p.place.id!==focus?.id;
    hint.hidden=!show;
    if(show) {
      hint.textContent=p.place.name;
      hint.style.top=Math.max(38,p.y-15)+'px';
      hint.style.left=clamp(p.x,70,v.w-70)+'px';
    }
    // A small transparent layer keeps hover changes off the main canvas.
    if(show&&p.curated!==undefined) {
      const image=sprite(p,v.dpr,true);
      if(halo.width!==image.width||halo.height!==image.height) halo.width=halo.height=image.width;
      const pen=halo.getContext('2d');
      pen.clearRect(0,0,halo.width,halo.height);pen.drawImage(image,0,0);
      halo.style.transform='translate('+(p.x-28)+'px,'+(p.y-28)+'px)';
      halo.style.display='block';
    } else halo.style.display='none';
  }
  function zoomAt(mult,x=v.x,y=v.y,originX=x,originY=y) {
    stop();
    // Multiple wheel or touch events can arrive between animation frames.
    // Always anchor them to the latest camera, including midpoint movement.
    v.c=Math.cos(v.lat*rad);
    v.s=Math.sin(v.lat*rad);
    const here=invert(v,originX,originY);
    v.zoom=clamp(v.zoom*mult,.7,maxZoom());
    v.r=rad0*v.zoom;
    const after=invert(v,x,y);
    if(here&&after) {
      v.lat=clamp(v.lat+here.lat-after.lat,-90,90);
      v.lon=wrap(v.lon+here.lon-after.lon);
    }
    redraw();
    if(!pointers.size) timer=setTimeout(settle,150);
  }
  const xy=e=>({x:e.offsetX,y:e.offsetY});
  function hit(x,y) {
    const radius=compact.matches?17:12;
    const target=points.find(p=>{
      const r=p.rect;
      return (r&&x>=r[0]&&x<=r[0]+r[2]&&y>=r[1]&&y<=r[1]+r[3])||(x-p.x)**2+(y-p.y)**2<radius*radius;
    });
    if(target) return target;
    const shape=shapes.find(s=>x>=s.x0&&x<=s.x1&&y>=s.y0&&y<=s.y1&&ctx.isPointInPath(s.drawing,x*v.dpr,y*v.dpr,'evenodd'));
    if(shape) return {place:shape.place,x,y};
  }
  canvas.addEventListener('wheel',e=>{
    e.preventDefault();
    const {x,y}=xy(e);
    zoomAt(Math.exp(clamp(-e.deltaY*(e.deltaMode===1?.06:e.deltaMode===2?.8:.0028),-.9,.9)),x,y);
  },{passive:false});
  canvas.addEventListener('pointerdown',e=>{
    if(e.button!==0) return;
    stop();canvas.setPointerCapture(e.pointerId);
    const pos=xy(e);
    pointers.set(e.pointerId,pos);
    drag={...pos,lat:v.lat,lon:v.lon,moved:pointers.size>1};
    if(pointers.size===2) {
      const [a,b]=pointers.values();
      drag.dist=Math.max(1,Math.hypot(a.x-b.x,a.y-b.y));
      drag.midX=(a.x+b.x)/2;drag.midY=(a.y+b.y)/2;
    }
    canvas.style.cursor='grabbing';
  });
  canvas.addEventListener('pointermove',e=>{
    const {x,y}=xy(e);
    if(!pointers.has(e.pointerId)) {
      if(pointers.size||e.pointerType==='touch') return;
      cursor={x,y};
      if(!hoverFrame&&!v.moving) hoverFrame=requestAnimationFrame(updateHover);
      return;
    }
    pointers.set(e.pointerId,{x,y});
    if(pointers.size>2) return;
    if(pointers.size===2) {
      const [a,b]=pointers.values();
      const dist=Math.max(1,Math.hypot(a.x-b.x,a.y-b.y));
      const midX=(a.x+b.x)/2,midY=(a.y+b.y)/2;
      if(drag.dist) zoomAt(dist/drag.dist,midX,midY,drag.midX,drag.midY);
      drag.dist=dist;drag.midX=midX;drag.midY=midY;
      return;
    }
    const dx=x-drag.x,dy=y-drag.y;
    if(Math.abs(dx)+Math.abs(dy)>3) drag.moved=true;
    if(!drag.moved) return;
    v.lat=clamp(drag.lat+dy/v.r/rad,-90,90);
    v.lon=wrap(drag.lon-dx/v.r/rad/Math.max(.06,Math.cos(drag.lat*rad)));
    redraw();
  });
  function release(e) {
    if(!pointers.delete(e.pointerId)) return;
    if(pointers.size) {
      drag={...[...pointers.values()][0],lat:v.lat,lon:v.lon,moved:true};
      return;
    }
    const {x,y}=xy(e);
    const p=!drag.moved&&e.type==='pointerup'&&hit(x,y);
    drag=null;canvas.style.cursor='grab';settle();
    if(p) onSelect(p.place);
  }
  canvas.addEventListener('pointerup',release);
  canvas.addEventListener('pointercancel',release);
  canvas.addEventListener('lostpointercapture',release);
  canvas.addEventListener('pointerleave',clearHover);
  canvas.addEventListener('dblclick',e=>{const {x,y}=xy(e);if(!hit(x,y)) zoomAt(2.5,x,y);});
  $('north').onclick=()=>move(v.lat,v.lon,1);
  $('locate').onclick=()=>focus?move(focus.lat,focus.lon):move(home.lat,home.lon,1);
  $('in').onclick=()=>move(v.lat,v.lon,v.zoom*2,250);
  $('out').onclick=()=>move(v.lat,v.lon,v.zoom/2,250);
  canvas.addEventListener('keydown',e=>{
    const k=50/v.r/rad;
    const d={ArrowLeft:[0,-k],ArrowRight:[0,k],ArrowUp:[k,0],ArrowDown:[-k,0]}[e.key];
    if(d) {e.preventDefault();move(v.lat+d[0],v.lon+d[1]/Math.max(.04,v.c),v.zoom,165);}
  });
  $('options').onchange=e=>e.target.id==='lines'?settle():redraw();
  new ResizeObserver(resize).observe(canvas);
  const refreshFonts=()=>{widths.clear();redraw();};
  document.fonts.ready.then(refreshFonts);
  document.fonts.addEventListener('loadingdone',refreshFonts);
  resize();
  return {
    setPlaces:ps=>{places=ps;redraw();},
    refreshScopes() {
      // A different set of layers needs a fresh query even at the same camera.
      clearTimeout(timer);
      controller?.abort();
      lastView=pendingView='';
      more=[];places=[];points=[];shapes=[];
      clearHover();
      if(motion||pointers.size) redraw();
      else settle();
    },
    focus:p=>{focus=p;redraw();},
    pan:p=>move(p.lat,p.lon,v.zoom,470),
    reset:()=>move(home.lat,home.lon,1),
    jump,resize
  };
}
