// From the repository root with a server running:
//   node tests/performance.cjs
//   node tests/performance.cjs http://127.0.0.1:8775/pelagos/
// Run several fresh launches on the same host with a consistent workload.
// Each launch starts a clean browser profile. The server and OS file cache
// may be warm. Compare runs with the same renderer and viewport. Results on
// software renderers such as SwiftShader need separate interpretation.
//
// The probe observes DOM, inputs, Resource Timing and rAF callbacks only.
// Two rAF callbacks mark a paint opportunity, not GPU presentation. The
// first card can appear before the globe texture or full profile arrives.
// Search timings include UI debounce. Card timings start at result click
// and exclude the subsequent animated flight. Both drags make exactly the
// same round trip on the globe. Traffic uses the browser's transferSize
// (approximate headers plus encoded body), including accessible workers.
// Cached or third-party resources may report zero. Startup is sampled
// 1.2 seconds after load, the texture response and the first card frame.
'use strict';
const {chromium}=require('../raw/atlas/node_modules/playwright');
const assert=require('node:assert/strict');
const arg=process.argv[2]||'http://127.0.0.1:8770/';
const base=new URL(/^\d+$/.test(arg)?'http://127.0.0.1:'+arg+'/':arg);
if (!base.pathname.endsWith('/')) base.pathname+='/';
const viewport={width:1440,height:900};
const round=x=>x==null?null:Math.round(x*10)/10;

function observe(){
  const data=window.pelagosProbe={drags:[],cards:[],layers:[],tasks:[],firstCard:null};
  const frames=cb=>requestAnimationFrame(()=>requestAnimationFrame(()=>cb(performance.now())));
  performance.setResourceTimingBufferSize(2000);
  const watch=(type,cb)=>{
    if(PerformanceObserver.supportedEntryTypes.includes(type)){
      new PerformanceObserver(list=>list.getEntries().forEach(cb)).observe({type,buffered:true});
    }
  };
  watch('largest-contentful-paint',e=>data.lcp=e.startTime);
  watch('longtask',e=>data.tasks.push({at:e.startTime,duration:e.duration}));
  let drag,card,layer;
  addEventListener('pointerdown',e=>{
    if(e.target.id!=='map')return;
    const d=drag={start:e.timeStamp,frames:[],moves:0,changes:0};
    let center=document.querySelector('#coords').textContent;
    const frame=t=>{
      if(d!==drag)return;
      d.frames.push(t);
      const text=document.querySelector('#coords').textContent;
      if(text!==center){d.changes++;center=text;}
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  },true);
  addEventListener('pointermove',()=>{if(drag)drag.moves++;},true);
  addEventListener('pointerup',e=>{
    if(!drag)return;
    drag.duration=e.timeStamp-drag.start;
    data.drags.push(drag);
    drag=null;
  },true);
  addEventListener('change',e=>{
    if(e.target.id!=='borders')return;
    const l=layer={on:e.target.checked,at:e.timeStamp};
    data.layers.push(l);
    frames(t=>l.controlMs=t-l.at);
  },true);
  watch('resource',e=>{
    if(!/\/borders\d+\.json(?:\?|$)/.test(e.name)||!layer?.on)return;
    const l=layer;
    l.resourceMs=e.responseEnd-l.at;
    frames(t=>l.afterFetchMs=t-l.at);
  });
  addEventListener('input',e=>{
    if(e.target.id!=='query')return;
    card={query:e.target.value,at:e.timeStamp};
    data.cards.push(card);
  },true);
  addEventListener('click',e=>{
    const row=e.target.closest('#results [data-place]');
    if(row&&card){card.place=row.dataset.place;card.click=e.timeStamp;}
  },true);
  // Only observe card and result mutations, avoiding per-frame map changes.
  const changes=new MutationObserver(()=>{
    const h1=document.querySelector('#dossier h1');
    if(h1&&!data.firstCard){
      data.firstCard=performance.now();
      frames(t=>data.firstFrame=t);
    }
    if(card&&!card.resultDom&&document.querySelector('#results [data-place]')){
      const c=card;
      c.resultDom=performance.now()-c.at;
      frames(t=>c.resultFrame=t-c.at);
    }
    if(card?.place&&location.hash==='#'+card.place&&h1&&!card.cardDom){
      const c=card;
      c.title=h1.textContent;
      c.cardDom=performance.now()-c.click;
      frames(t=>c.cardFrame=t-c.click);
    }
  });
  addEventListener('DOMContentLoaded',()=>{
    for(const id of ['dossier','results'])changes.observe(document.getElementById(id),{subtree:true,childList:true});
  });
}

function resources(){
  return [...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')].map(e=>({
    path:new URL(e.name).pathname,bytes:e.transferSize,encoded:e.encodedBodySize,decoded:e.decodedBodySize,duration:e.duration
  }));
}
async function reportTraffic(page){
  // Worker resource entries live on a separate timeline on the static edition.
  const main=await page.evaluate(resources);
  const workers=(await Promise.all(page.workers().map(w=>w.evaluate(resources)))).flat();
  const list=main.concat(workers);
  const total=(arr,field)=>arr.reduce((s,f)=>s+f[field],0);
  return {requests:list.length,workerRequests:workers.length,transferBytes:total(list,'bytes'),
    workerTransferBytes:total(workers,'bytes'),encodedBodyBytes:total(list,'encoded'),decodedBodyBytes:total(list,'decoded'),
    top:list.sort((a,b)=>b.bytes-a.bytes).slice(0,6).map(r=>[r.path,r.bytes,round(r.duration)])};
}

function describeDrag(d){
  const gaps=d.frames.slice(1).map((t,i)=>t-d.frames[i]).sort((a,b)=>a-b);
  assert(gaps.length>3&&d.changes>2,'Globe did not move during drag');
  const p=q=>round(gaps[Math.ceil(gaps.length*q)-1]);
  return {durationMs:round(d.duration),inputMoves:d.moves,coordinateChanges:d.changes,
    intervals:gaps.length,p50Ms:p(.5),p95Ms:p(.95),maxMs:p(1),over50Ms:gaps.filter(x=>x>50).length};
}

async function run(){
  const browser=await chromium.launch({headless:true,channel:'chrome'});
  try{
    const page=await browser.newPage({viewport,deviceScaleFactor:1});
    page.setDefaultTimeout(20000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('response',r=>{
      if(r.status()<400)return;
      const u=new URL(r.url());
      errors.push([r.status(),u.pathname+(u.pathname.endsWith('/api/view')?u.search:'')]);
    });
    await page.addInitScript(observe);
    await page.goto(base.href,{waitUntil:'load'});
    await page.locator('#dossier h1',{hasText:'Bora Bora'}).waitFor();
    await page.waitForFunction(()=>window.pelagosProbe.firstFrame&&
      performance.getEntriesByType('resource').some(e=>/\/earth[^/]*\.(jpg|webp|avif)/i.test(e.name)));
    await page.waitForTimeout(1200);
    const startup=await page.evaluate(()=>{
      const p=window.pelagosProbe;
      const nav=performance.getEntriesByType('navigation')[0];
      const canvas=document.querySelector('#earth');
      const gl=canvas.dataset.software?null:canvas.getContext('webgl');
      const ext=gl?.getExtension('WEBGL_debug_renderer_info');
      return {
        renderer:gl?gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER):'Canvas 2D software fallback',
        firstByte:nav.responseStart,domContentLoaded:nav.domContentLoadedEventEnd,load:nav.loadEventEnd,
        firstContentfulPaint:performance.getEntriesByName('first-contentful-paint')[0]?.startTime,
        largestContentfulPaint:p.lcp,firstCardDom:p.firstCard,firstCardFrame:p.firstFrame,
        textureResponse:Math.min(...performance.getEntriesByType('resource').filter(e=>/\/earth[^/]*\.(jpg|webp|avif)/i.test(e.name)).map(e=>e.responseEnd)),
        longestTask:Math.max(0,...p.tasks.map(e=>e.duration))
      };
    });
    const renderer=startup.renderer;
    delete startup.renderer;
    const report={url:base.href,browser:browser.version(),viewport,renderer,
      note:'Cold headless Chrome sample, no throttling. Compare repeated runs on the same host. Frames are rAF callbacks, not displayed GPU frames. Worker bytes are included. Top rows list path, transferred bytes and duration in ms.',
      startupMs:Object.fromEntries(Object.entries(startup).map(([k,v])=>[k,round(v)])),
      startupTraffic:await reportTraffic(page)};
    const drag=async()=>{
      await page.mouse.move(435,414);
      await page.mouse.down();
      await page.mouse.move(670,478,{steps:36});
      await page.mouse.move(435,414,{steps:36});
      await page.mouse.up();
      await page.waitForTimeout(400);
    };
    const borders=async on=>{
      await page.locator('#layers').click();
      await page.locator('#borders').setChecked(on);
      await page.waitForFunction(expected=>{
        const toggle=window.pelagosProbe.layers.at(-1);
        return toggle?.on===expected&&toggle.controlMs&&(!expected||toggle.afterFetchMs);
      },on);
      await page.locator('#layers').click();
      await page.waitForTimeout(300);
    };
    assert.equal(await page.isChecked('#borders'),false);
    await drag();
    await borders(true);
    await drag();
    await borders(false);
    for(const [query,key] of [['P000275','n2089695'],['P041475','n1873625']]){
      await page.locator('#query').fill(query);
      const row=page.locator('#results [data-place="'+key+'"]');
      await row.waitFor();
      await page.waitForFunction(()=>window.pelagosProbe.cards.at(-1)?.resultFrame);
      await row.click();
      await page.waitForFunction(id=>{
        const c=window.pelagosProbe.cards.at(-1);
        return c?.place===id&&c.cardFrame;
      },key);
      // Allow the designed 780 ms flight to finish between card switches.
      await page.waitForTimeout(1150);
    }
    const data=await page.evaluate(()=>window.pelagosProbe);
    assert.equal(data.drags.length,2);
    assert.equal(data.cards.length,2);
    report.drags={bordersOff:describeDrag(data.drags[0]),bordersOn:describeDrag(data.drags[1])};
    report.borders=data.layers.map(l=>({on:l.on,controlFrameMs:round(l.controlMs),
      responseMs:round(l.resourceMs),frameAfterFetchMs:round(l.afterFetchMs)}));
    report.cards=data.cards.map(c=>({query:c.query,place:c.place,title:c.title,searchDomMs:round(c.resultDom),
      searchFrameMs:round(c.resultFrame),clickToCardDomMs:round(c.cardDom),clickToCardFrameMs:round(c.cardFrame)}));
    report.totalTraffic=await reportTraffic(page);
    report.errors=errors;
    console.log(JSON.stringify(report,null,2));
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
