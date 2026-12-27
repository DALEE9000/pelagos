// node tests/layers.cjs [published or desktop URL]
const {chromium}=require('../raw/atlas/node_modules/playwright');
const assert=require('node:assert/strict');
const {gunzipSync}=require('node:zlib');
const {readFileSync}=require('node:fs');
const root=process.argv[2]||'http://127.0.0.1:8775/pelagos/';
const layer=JSON.parse(gunzipSync(readFileSync('catalog/layers.bin')));
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1360,height:866}});
    const faults=[];
    page.on('pageerror',e=>faults.push(e.message));
    page.on('response',r=>{if(r.status()>=400&&new URL(r.url()).origin===new URL(root).origin)faults.push(r.status()+' '+r.url())});
    await page.goto(root,{waitUntil:'domcontentloaded'});
    await page.locator('#dossier h1',{hasText:'Bora Bora'}).waitFor();
    await page.evaluate(async()=>{
      window.api=await import(new URL('./data-api.js',document.querySelector('script[type=module][src]').src).href);
    });
    const get=path=>page.evaluate(path=>api.get(path),path);
    const search=q=>get('search?q='+encodeURIComponent(q));
    const lookup=k=>get('place?id='+k);
    assert.deepEqual(await page.evaluate(()=>api.getScopes()),['ocean']);
    const atlas=await get('atlas');
    assert.equal(atlas.stats.book.all,layer.stats.ocean.all);
    assert.deepEqual(atlas.stats.scopes,layer.scopes);
    const q=await lookup('n-21884709');
    assert.equal(q.id,'n2206189');
    assert(q.lon>150&&q.lon<151&&q.lat<-22&&q.lat>-23);
    const quoin=await search('Quoin Island');
    assert(quoin.some(p=>p.id===q.id));
    assert(quoin.every(p=>p.scope==='ocean'&&p.id!=='n-21884709'));
    assert(!(await search('Mackinac Island')).some(p=>p.id==='n5000469'));
    const desert=await get('view?west=130.7&east=130.9&south=-22.7&north=-22.4&zoom=11');
    assert(!desert.some(p=>p.name.includes('Quoin')));
    const queensland=await get('view?west=150.78&east=150.81&south=-22.58&north=-22.55&zoom=11');
    assert(queensland.some(p=>p.id===q.id&&p.geometry));
    const pei=await lookup('g273810');
    assert(pei.id==='n6113359'&&pei.geometry&&pei.scope==='ocean'&&pei.lon < -63.36);
    assert.equal((await lookup('n-21158')).scope,'ocean');
    const moved=await get('view?west=-63.38&east=-63.35&south=46.32&north=46.34&zoom=11');
    assert(moved.some(p=>p.id==='n6113359'&&p.geometry));
    const ross=await lookup('g345741');
    assert.equal(ross.id,'n6620714');
    assert(ross.geometry&&ross.name==='Ross Island');
    const ashrafi=await lookup('n-23971848');
    assert(ashrafi.geometry&&!/Antarctic|No individual coastline/.test(ashrafi.summary));
    const ice=await lookup('g340823');
    assert.equal(ice.name,'Korff Ice Rise');
    assert.equal(ice.scope,'ice');
    const flagged=await lookup('n5880029');
    assert.equal(flagged.scope,'quarantine');
    assert(flagged.review.source&&flagged.review.action==='quarantine');
    console.log('Quoin, Ross, Ashrafi, Korff and Barren passed');
    for(const scope of layer.groups){
      await page.evaluate(s=>api.setScopes([s]),scope);
      const front=await get('book?topic=all');
      const second=await get('book?topic=all&page=2');
      assert.equal(front.total,layer.stats[scope].all);
      assert.equal(front.total,second.total);
      assert([...front.results,...second.results].every(p=>p.scope===scope));
      const surprise=await get('random');
      assert.equal(surprise.scope,scope);
      const zones=await get('zones');
      const index=await get('index?sort=largest');
      assert.equal(zones.reduce((s,z)=>s+z.count,0),index.total);
      assert(index.results.every(r=>r.scope===scope));
      if(scope==='freshwater')assert((await search('Mackinac Island')).some(p=>p.id==='n5000469'));
      if(scope==='ice'){
        assert((await search('Korff')).some(p=>p.id==='g340823'));
        assert((await get('book?topic=all&q=korff')).results.some(p=>p.id==='g340823'));
      }
      console.log(scope,front.total,index.total);
    }
    await page.reload({waitUntil:'domcontentloaded'});
    await page.locator('#dossier h1').waitFor();
    await page.click('#layers');
    await page.locator('#map-categories [data-scope="quarantine"]:checked').waitFor();
    await page.click('#map-categories [data-only="ocean"]');
    await page.locator('#map-categories [data-scope="ocean"]:checked').waitFor();
    assert.deepEqual(faults,[]);
    console.log('Verified',root);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
