// Run against a locally started atlas. Simulate an offline browser without dropping localhost.
const assert=require('node:assert/strict');
const {chromium}=require('../raw/atlas/node_modules/playwright');
const fs=require('node:fs');
(async()=>{
  const b=await chromium.launch({headless:true,channel:'chrome'});
  try{
    const page=await b.newPage({viewport:{width:1366,height:768},acceptDownloads:true});
    const root='http://127.0.0.1:8770/';
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/*',route=>{
      const url=route.request().url();
      return !url.startsWith(root)||url.startsWith(root+'tiles/')?route.abort():route.continue();
    });
    await page.goto(root);
    await page.locator('h1',{hasText:'Bora Bora'}).waitFor();
    await page.click('#expand');
    await page.waitForTimeout(2000);
    assert(await page.locator('#esri').isHidden());
    await page.screenshot({path:'tests/screens/offline.png'});
    const r=await page.request.get(root+'api/geometry?id=bora-bora');
    assert(r.ok());
    assert(r.headers()['content-disposition'].includes('island-282397'));
    let g=await r.json();
    assert.equal(g.type,'Polygon');
    assert(g.coordinates[0].length>200);
    const dl=page.waitForEvent('download',{timeout:7000});
    await page.getByText('Download shoreline',{exact:false}).click();
    const path=await (await dl).path();
    const raw=fs.readFileSync(path);
    assert.deepEqual(JSON.parse(raw.toString()),g);
    await page.click('#guide');
    await page.click('#index-link');
    await page.selectOption('#zones','PYF');
    await page.selectOption('select[name=size]','tiny');
    await page.selectOption('select[name=named]','no');
    await page.selectOption('select[name=sort]','remote');
    await page.locator('#matches',{hasText:'1,080'}).waitFor();
    await page.screenshot({path:'tests/screens/filtered.png'});
    await page.locator('#index-results .row').first().click();
    await page.locator('h1',{hasText:'Unnamed island'}).waitFor();
    await page.click('#save');
    await page.reload();
    await page.locator('#save[aria-pressed=true]').waitFor();
    await page.click('#expand');
    await page.waitForTimeout(1800);
    await page.screenshot({path:'tests/screens/unnamed.png'});
    assert.deepEqual(errors,[]);
    console.log('Passed offline globe,',g.coordinates[0].length,'shore vertices, actual GeoJSON download, filtered index, persistence');
  } finally {await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
