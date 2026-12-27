// All public coordinates are degrees. Render an orthographic Earth directly from
// an equirectangular texture so markers, coastlines and camera share one sphere.
export const rad = Math.PI / 180;
export const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const wrap = x => ((x + 180) % 360 + 360) % 360 - 180;
export const latY = lat => Math.asinh(Math.tan(clamp(lat, -85.05112878, 85.05112878) * rad));
const yLat = y => Math.atan(Math.sinh(y)) / rad;
import {tileURL} from './data-api.js';
const pi = Math.PI;
const tau = pi * 2;

export function project(view, lat, lon) {
  const l = (lon - view.lon) * rad, a = lat * rad;
  const c = Math.cos(a), s = Math.sin(a), flat = c * Math.cos(l);
  return {
    x: view.x + view.r * c * Math.sin(l),
    y: view.y + view.r * (view.s * flat - view.c * s),
    z: s * view.s + flat * view.c
  };
}

export function invert(view, px, py) {
  const x = (px - view.x) / view.r, y = (view.y - py) / view.r;
  const d = 1 - x * x - y * y;
  if (d < 0) return null;
  const z = Math.sqrt(d);
  return {
    lat: Math.asin(clamp(y * view.c + z * view.s, -1, 1)) / rad,
    lon: wrap(view.lon + Math.atan2(x, z * view.c - y * view.s) / rad)
  };
}

export function bounds(v) {
  // Enclose the viewport by a spherical cap, including dateline & polar caps.
  const angle = Math.asin(Math.min(1, Math.hypot(Math.max(v.x, v.w - v.x), Math.max(v.y, v.h - v.y)) / v.r)) / rad;
  const north = Math.min(90, v.lat + angle), south = Math.max(-90, v.lat - angle);
  const dlon = Math.asin(Math.min(1, Math.sin(angle * rad) / v.c)) / rad;
  const all = north === 90 || south === -90;
  return {north, south, west: all ? -180 : wrap(v.lon - dlon), east: all ? 180 : wrap(v.lon + dlon)};
}

const fragment = `
precision highp float;
uniform vec2 center;
uniform float radius, lon, s, c;
uniform sampler2D earth;
const float pi = 3.14159265359;
vec3 sampleEarth(vec2 point) {
  float z = sqrt(max(0.,1. - dot(point,point)));
  float phi = asin(clamp(point.y * c + z * s, -1., 1.));
  float theta = lon + atan(point.x, z * c - point.y * s);
  vec2 uv = vec2(.5 + theta / (pi * 2.),.5 - phi / pi);
  vec3 rgb = texture2D(earth,uv).rgb;
  float sun = clamp(dot(vec3(point, z), vec3(-.44, .54, .79)), 0., 1.);
  vec3 color = rgb * (.65 + sun * .63);
  color += vec3(.01,.055,.095) * step(rgb.r, rgb.b) * (.68 + sun * .32);
  color += vec3(.02,.15,.32) * pow(1.-z,2.);
  color += vec3(.19,.52,.86) * exp(-z * 11.);
  return color;
}
void main() {
  vec2 point = (gl_FragCoord.xy - center) / radius;
  float dist = (length(point) - 1.) * radius;
  if (dist > 0.) {
    float falloff = dist / min(radius,900.);
    float light = .55 - .22 * point.x + .28 * point.y;
    float opacity = (.63 * exp(-falloff * 128.) + .33 * exp(-falloff * 24.) + .11 * exp(-falloff * 6.)) * light;
    gl_FragColor = vec4(mix(vec3(.04,.36,.85), vec3(.39,.91,1.), exp(-falloff*115.)), opacity);
  } else {
    gl_FragColor = vec4(sampleEarth(point), 1.);
  }
}`;

function renderer(canvas) {
  const gl = canvas.getContext('webgl', {alpha:true, premultipliedAlpha:false, antialias:false,depth:false,stencil:false});
  if (!gl) return null;
  const program = gl.createProgram();
  function attach(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
  }
  attach(gl.VERTEX_SHADER,'attribute vec2 xy; void main(){gl_Position=vec4(xy,0.,1.);}');
  attach(gl.FRAGMENT_SHADER, fragment);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,3,-1,-1,3]), gl.STATIC_DRAW);
  const pos = gl.getAttribLocation(program, 'xy');
  gl.enableVertexAttribArray(pos);
  gl.vertexAttribPointer(pos, 2, gl.FLOAT, false, 0, 0);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  const uni = key => gl.getUniformLocation(program, key);
  const center = uni('center'), radius = uni('radius'), lon = uni('lon'), s = uni('s'), c = uni('c');
  gl.enable(gl.SCISSOR_TEST);
  const draw = v => {
    // The expensive globe pass can run below native resolution in motion.
    // Markers and labels keep their own full-resolution drawing surface.
    const d=v.moving ? Math.min(v.dpr,Math.sqrt(1100000/(v.w*v.h))) : v.dpr;
    const width=Math.max(1,Math.floor(v.w*d)),height=Math.max(1,Math.floor(v.h*d));
    if(canvas.width!==width) canvas.width=width;
    if(canvas.height!==height) canvas.height=height;
    gl.viewport(0,0,width,height);
    const x=v.x*d,y=(v.h-v.y)*d,r=v.r*d;
    // Skip fragments beyond the last visible atmospheric glow.
    const extent=r+.9*Math.min(r,900);
    const left=Math.max(0,Math.floor(x-extent)),bottom=Math.max(0,Math.floor(y-extent));
    gl.scissor(left,bottom,Math.max(0,Math.min(width,Math.ceil(x+extent))-left),
      Math.max(0,Math.min(height,Math.ceil(y+extent))-bottom));
    gl.uniform2f(center,x,y);
    gl.uniform1f(radius,r);
    gl.uniform1f(lon,v.lon*rad);
    gl.uniform1f(s,v.s);
    gl.uniform1f(c,v.c);
    gl.drawArrays(gl.TRIANGLES,0,3);
  };
  draw.limit=gl.getParameter(gl.MAX_TEXTURE_SIZE);
  draw.upload=image=>{
    const w=Math.min(draw.limit,2**Math.ceil(Math.log2(image.width)));
    if(w!==image.width||w/2!==image.height) {
      const temp=document.createElement('canvas');
      temp.width=w;temp.height=w/2;
      temp.getContext('2d').drawImage(image,0,0,w,w/2);
      image=temp;
    }
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
    gl.generateMipmap(gl.TEXTURE_2D);
  };
  return draw;
}

// Software projection for machines where WebGL is disabled.
function fallback(canvas, image) {
  const temp = document.createElement('canvas');
  const w = temp.width = Math.min(4096,image.width), h = temp.height = w/2;
  const source = temp.getContext('2d');
  source.drawImage(image,0,0,w,h);
  const data = source.getImageData(0,0,w,h).data;
  temp.width=temp.height=1;
  const ctx = canvas.getContext('2d');
  let img;
  return v => {
    const scale = Math.min(v.dpr, v.moving ? Math.min(.5,Math.sqrt(175000/(v.w*v.h))) : 1.25);
    const width = Math.max(1,Math.round(v.w*scale)), height = Math.max(1,Math.round(v.h*scale));
    if (!img || img.width !== width || img.height !== height) {
      canvas.width = width;
      canvas.height = height;
      img = ctx.createImageData(width,height);
    }
    const out = img.data, dx=1/(scale*v.r), west=v.x/v.r, turn=1.5+v.lon/360;
    const invPi=h/pi, invTau=w/tau;
    // Pixels outside this radius round to fully transparent in the glow.
    const extent=1.43*v.r*scale;
    const left=Math.max(0,Math.floor(v.x*scale-extent)),right=Math.min(width,Math.ceil(v.x*scale+extent));
    out.fill(0);
    for(let j=0;j<height;j++) {
      const y = (v.y - j / scale)/v.r;
      const yy=1-y*y,ys=y*v.s,yc=y*v.c;
      for(let i=left,p=(j*width+left)*4;i<right;i++,p+=4) {
        const x = i*dx-west;
        const d = yy-x*x;
        if(d < -1.04) continue;
        if(d<0) {
          out[p]=30; out[p+1]=153; out[p+2]=244; out[p+3]=173*Math.exp(24*d)+30*Math.exp(4*d);
          continue;
        }
        const z = Math.sqrt(d);
        const a = clamp(Math.floor(h*.5-Math.asin(clamp(yc+z*v.s,-1,1))*invPi),0,h-1);
        const b = Math.floor(turn*w+Math.atan2(x,z*v.c-ys)*invTau)%w;
        const k = 4*(a*w+b);
        const sun = .65 + Math.max(0,-x*.44+y*.54+z*.79)*.63;
        const rim = 180 * Math.exp(-z*11) + 72*(1-z)*(1-z);
        const water=data[k]<data[k+2]?1:0;
        out[p]=data[k]*sun + rim*.2; out[p+1]=data[k+1]*sun + rim*.64 + water*12;
        out[p+2]=data[k+2]*sun+rim+water*22; out[p+3]=255;
      }
    }
    ctx.putImageData(img,0,0);
  };
}

export function earth(canvas, redraw) {
  const assets=['earth-small.webp','earth-medium.webp','earth.jpg'];
  let draw,last='',current=-1,loading=null,ready=null,lost=false;
  const failed=new Set();
  function load(level) {
    while(failed.has(level)) level++;
    if(level>=assets.length||lost||loading||ready) return;
    const image=loading=new Image();
    image.decoding='async';
    image.onload=()=>{
      if(loading!==image) return;
      loading=null;ready={image,level};redraw();
    };
    image.onerror=()=>{
      if(loading!==image) return;
      loading=null;failed.add(level);load(level+1);
    };
    image.src=new URL('./assets/'+assets[level],import.meta.url);
  }
  load(0);
  canvas.addEventListener('webglcontextlost',e=>{
    e.preventDefault();
    lost=true;draw=loading=ready=null;current=-1;last='';
  });
  canvas.addEventListener('webglcontextrestored',()=>{lost=false;load(0);});
  return v => {
    if(lost) return;
    // Decode asynchronously. Keep the prior image during a gesture, then
    // reuse one program, vertex buffer and GPU texture for the upgrade.
    if(ready&&(!v.moving||!draw)) {
      const {image,level}=ready;
      ready=null;
      try {
        if(!draw) draw=renderer(canvas);
        if(draw?.upload) draw.upload(image);
        else {
          if(!draw) {
            const backup=canvas.cloneNode();
            backup.dataset.software='true';
            canvas.replaceWith(backup);
            canvas=backup;
          }
          draw=fallback(canvas,image);
        }
        current=level;
        last='';
      } catch(e) {
        console.warn('Earth texture unavailable',e);
        if(current<0) {
          const backup=canvas.cloneNode();
          backup.dataset.software='true';
          canvas.replaceWith(backup);
          canvas=backup;
          draw=fallback(canvas,image);
          current=level;
        } else failed.add(level);
      }
    }
    if(!draw) return;
    const resolution=tau*v.r*v.dpr;
    // Start with the 2K globe. Only spend bandwidth on close-up detail.
    const frugal=navigator.connection?.saveData||/2g/.test(navigator.connection?.effectiveType||'');
    const detail=v.zoom<=1.25?0:resolution>5400&&v.zoom>2.2&&!frugal?2:1;
    const limit=draw.limit||4096;
    if(!v.moving&&current<detail&&limit>2048*2**current) load(current+1);
    const key=[v.x,v.y,v.r,v.w,v.h,v.lat,v.lon,v.moving,v.dpr].join(',');
    if(key!==last) draw(v);
    last=key;
  };
}

// Warp each satellite tile onto the orthographic surface in a grid of affine
// patches. The grid gets finer near the poles and coarser with greater zoom.
function tile(ctx,v,img,x,y,n) {
  const count = clamp(Math.ceil((v.moving?3.5:7)*Math.sqrt(1600/v.r)/Math.max(.25,v.c)),1,v.moving?6:12);
  const size = img.width/count;
  const row=j=>{
    const lat=yLat((.5-(y+j/count)/n)*tau),points=[];
    for(let i=0;i<=count;i++) points.push(project(v,lat,(x+i/count)/n*360-180));
    return points;
  };
  function patch(a,b,c,i,j,sgn) {
    if(a.z<=0 || b.z<=0 || c.z<=0) return;
    if(Math.max(a.x,b.x,c.x)<-3 || Math.min(a.x,b.x,c.x)>v.w+3 ||
       Math.max(a.y,b.y,c.y)<-3 || Math.min(a.y,b.y,c.y)>v.h+3) return;
    const k = sgn / size;
    ctx.save();
    ctx.transform(k*(b.x-a.x),k*(b.y-a.y),k*(c.x-a.x),k*(c.y-a.y),a.x,a.y);
    ctx.beginPath();
    ctx.moveTo(-sgn,-sgn);
    ctx.lineTo(sgn*(size+2),-sgn);
    ctx.lineTo(-sgn,sgn*(size+2));
    ctx.closePath();
    ctx.clip();
    ctx.drawImage(img,-i*size-sgn*.5,-j*size-sgn*.5,img.width+1,img.height+1);
    ctx.restore();
  }
  let top=row(0);
  for(let j=0;j<count;j++) {
    const next=row(j+1);
    for(let i=0;i<count;i++) {
      patch(top[i],top[i+1],next[i],i,j,1);
      patch(next[i+1],next[i],top[i+1],i+1,j+1,-1);
    }
    top=next;
  }
}

export function satellite(redraw) {
  const tiles = new Map();
  let timer,pending=0,cache,key='',drawn=new Set();
  function refresh() {
    if(!timer) timer=setTimeout(()=>{timer=null;redraw();},45);
  }
  function start(path,attempt=1) {
    pending++;
    const img=new Image();
    img.decoding='async';
    tiles.set(path,img);
    img.onload=()=>{
      pending--;
      refresh();
    };
    img.onerror=()=>{
      pending--;
      if (attempt<2) {
        setTimeout(()=>{if(tiles.get(path)===img){img.retry=true;refresh();}},650);
      } else img.failed=true;
      refresh();
    };
    img.src=path;
  }
  return (ctx,v) => {
    if (v.r < 2100 || Math.abs(v.lat)>85.05) {
      if(cache){cache=null;key='';drawn.clear();}
      return false;
    }
    const level = Math.min(18,Math.round(Math.log2(tau*v.r*Math.max(.08,v.c)/256)));
    const n = 2**level, cx = (v.lon+180)/360*n, cy = (.5-latY(v.lat)/tau)*n;
    const scale = tau*v.r*v.c/n;
    const visible = [],missing=[];
    const pad = v.r<8000?1.22:1.04;
    let firstX=Math.floor(cx-v.x/scale*pad), lastX=Math.floor(cx+(v.w-v.x)/scale*pad);
    // A wide screen near a pole may span multiple wraps of the same tiles.
    // Each longitude has only one projected position on the globe.
    if(lastX-firstX>=n) {
      firstX=Math.round(cx-n/2);
      lastX=firstX+n-1;
    }
    let failed=0;
    for(let y=Math.max(0,Math.floor(cy-v.y/scale*pad));y<=Math.min(n-1,Math.floor(cy+(v.h-v.y)/scale*pad));y++) {
      for(let x=firstX;x<=lastX;x++) {
        const path = tileURL(level,((x%n)+n)%n,y);
        const img = tiles.get(path);
        if(!img||img.retry) {
          if(!v.moving) missing.push({path,dist:(x+.5-cx)**2+(y+.5-cy)**2,attempt:img?2:1});
        } else {
          // Refresh recently seen tiles to retain them when panning back.
          if(!v.moving){tiles.delete(path);tiles.set(path,img);}
          if(img.naturalWidth) visible.push({img,x,y});
          if(img.failed) failed++;
        }
      }
    }
    missing.sort((a,b)=>a.dist-b.dist);
    for(const t of missing) {
      if(pending>=6) break;
      start(t.path,t.attempt);
    }
    while(tiles.size>Math.max(224,visible.length+missing.length+failed+12)) tiles.delete(tiles.keys().next().value);
    if(!visible.length || failed>visible.length) return false;
    if(!v.moving&&ctx.canvas.width*ctx.canvas.height<=5000000) {
      // Warp each loaded tile once for this camera. Later arrivals extend
      // the same mosaic without re-clipping every previous triangle.
      const camera=[v.lat,v.lon,v.r,v.x,v.y,v.dpr,v.w,v.h].join('/');
      if(!cache) cache=document.createElement('canvas').getContext('2d');
      if(camera!==key) {
        key=camera;drawn.clear();
        if(cache.canvas.width!==ctx.canvas.width) cache.canvas.width=ctx.canvas.width;
        if(cache.canvas.height!==ctx.canvas.height) cache.canvas.height=ctx.canvas.height;
        cache.setTransform(v.dpr,0,0,v.dpr,0,0);
        cache.clearRect(0,0,v.w,v.h);
      }
      for(const t of visible) {
        const slot=t.y+'/'+t.x;
        if(drawn.has(slot)) continue;
        tile(cache,v,t.img,t.x,t.y,n);
        drawn.add(slot);
      }
      ctx.drawImage(cache.canvas,0,0,cache.canvas.width/v.dpr,cache.canvas.height/v.dpr);
    } else for(const t of visible) tile(ctx,v,t.img,t.x,t.y,n);
    ctx.fillStyle = 'rgba(0,15,28,.17)';
    ctx.fillRect(0,0,v.w,v.h);
    return true;
  };
}
