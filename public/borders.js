// Lazy Natural Earth boundaries. Cache unit vectors, cull blocks by spherical
// cap, and reuse the projected paths across tile arrivals and pointer hovers.
const rad=Math.PI/180;
export function borderLayer(redraw) {
  const levels=[],pending=new Set();
  let last='',paths;
  async function load(level) {
    if(levels[level]||pending.has(level))return;
    pending.add(level);
    try{
      const res=await fetch(new URL('./assets/borders'+level+'.json',import.meta.url));
      if(!res.ok)throw Error('Missing boundary file');
      levels[level]=(await res.json()).map(lines=>lines.map(line=>{
        let x=0,y=0,lat=0,lon=0,r=0;
        const xyz=new Float64Array(line.length*1.5);
        for(let i=0,j=0;i<line.length;i+=2,j+=3){
          lon=(x+=line[i])*rad/1e5;lat=(y+=line[i+1])*rad/1e5;
          xyz[j]=Math.sin(lon)*Math.cos(lat);xyz[j+1]=Math.cos(lon)*Math.cos(lat);xyz[j+2]=Math.sin(lat);
          r=Math.max(r,Math.hypot(xyz[j]-xyz[0],xyz[j+1]-xyz[1],xyz[j+2]-xyz[2]));
        }
        return {xyz,r};
      }));
      redraw();
    }catch(e){console.warn('National borders unavailable',e);}
  }
  return (ctx,v)=>{
    let level=v.level<6?0:v.level<9?1:2;
    load(level);
    if(!levels[level])level=levels.findLastIndex(Boolean);
    if(level<0)return;
    const key=[level,v.x,v.y,v.r,v.lat,v.lon,v.w,v.h].join('/');
    if(key!==last){
      last=key;
      const a=Math.cos(v.lon*rad),b=Math.sin(v.lon*rad);
      const reach=Math.hypot(Math.max(v.x,v.w-v.x),Math.max(v.y,v.h-v.y))/v.r;
      const cap=2*Math.sin(Math.asin(Math.min(1,reach))/2);
      paths=levels[level].map(lines=>{
        const path=new Path2D();
        for(const {xyz:g,r} of lines){
          if(2-2*(g[2]*v.s+v.c*(a*g[1]+b*g[0]))>(cap+r+.000001)**2)continue;
          let draw=false;
          for(let j=0;j<g.length;j+=3){
            const flat=a*g[j+1]+b*g[j];
            if(v.c*flat+g[j+2]*v.s<0){draw=false;continue;}
            const x=v.x+v.r*(a*g[j]-b*g[j+1]),y=v.y+v.r*(v.s*flat-v.c*g[j+2]);
            if(draw)path.lineTo(x,y);else path.moveTo(x,y);
            draw=true;
          }
        }
        return path;
      });
    }
    ctx.save();ctx.lineJoin='round';
    for(const [index,path] of paths.entries()){
      if(index)ctx.setLineDash([5,4]);
      ctx.lineWidth=2.35;ctx.strokeStyle='rgba(4,19,28,.60)';ctx.stroke(path);
      ctx.lineWidth=1.1;ctx.strokeStyle=index?'#ffd194':'rgba(249,246,209,.92)';ctx.stroke(path);
    }
    ctx.restore();
  };
}
