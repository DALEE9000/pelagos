// node tests/hosted.cjs [https://projects.thealphabetagency.com/pelagos/]
const {chromium}=require('../raw/atlas/node_modules/playwright');
const assert=require('node:assert/strict');
const root=process.argv[2]||'http://127.0.0.1:8775/pelagos/';
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1400,height:880}});
    page.setDefaultTimeout(28000);
    const faults=[],responses=[];
    page.on('pageerror',e=>{console.log('JS error',e);faults.push(e.message)});
    page.on('response',r=>{
      if(new URL(r.url()).origin!==new URL(root).origin)return;
      if(r.status()>=400){console.log(r.status(),r.url());faults.push(r.url())}
      responses.push(r.url());
    });
    const idle=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
    await page.goto(root,{waitUntil:'domcontentloaded'});
    await page.locator('#dossier h1',{hasText:'Bora Bora'}).waitFor();
    await page.waitForFunction(()=>Array.from(document.images).some(i=>i.src.includes('bora-air')&&i.naturalWidth));
    await page.waitForTimeout(1200);await idle();
    await page.screenshot({path:'tests/screens/pelagos.png'});
    assert(!responses.some(u=>/earth(-medium|\.jpg)|library\.bin|survey\.bin|special\.bin/.test(u)));
    console.log('First view loads without the full catalog or large Earth textures');
    await page.click('#layers');
    await page.locator('#borders').check();
    await page.click('#layers');
    await page.waitForTimeout(600);
    await page.screenshot({path:'tests/screens/border-preview.png'});
    await page.reload({waitUntil:'domcontentloaded'});
    await page.locator('#dossier h1').waitFor();
    assert(await page.isChecked('#borders'));
    await page.click('#layers');
    await page.click('#map-categories [data-scope-action=all]');
    await page.click('#layers');
    await page.click('#random');
    await page.waitForFunction(()=>!document.querySelector('#random').disabled);
    assert(responses.some(url=>url.includes('/decks/')));
    assert(!responses.some(url=>url.includes('library.bin')));
    await page.fill('#query','Caprera');
    await page.locator('#results [data-place="n3180633"]').click();
    await page.locator('#dossier h1',{hasText:'Caprera'}).waitFor();
    console.log('Border preference and name lookup passed');
    async function hash(k){await page.evaluate(h=>{location.hash=h},k)}
    await hash('factbook/fieldwork');
    await page.locator('#book-count',{hasText:'48,198'}).waitFor();
    await page.click('#book-next');
    await page.waitForFunction(()=>document.querySelector('#book-page')?.value==='2');
    await page.selectOption('#book-source','charts');
    await page.locator('#book-count',{hasText:'9,775'}).waitFor();
    await page.locator('#guide-list [data-place]').first().click();
    await page.locator('#dialog-body',{hasText:'USGS quadrangle'}).waitFor();
    console.log('Paginated catalog and historic map reader passed');
    for(const [key,match] of [['g298163','State of Queensland'],['n-102400190','Dutch Wikipedia'],['g107344','Overture Maps'],['g135097','US National Archives'],['g240561','Kartverket']]){
      await hash('read/'+key);
      await page.locator('#dialog-body',{hasText:match}).waitFor();
      assert(await page.locator('#dialog-body').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
      console.log(key,match);
    }
    await hash('factbook/rich');
    await page.locator('#book-count',{hasText:'26,986'}).waitFor();
    await page.fill('#book-search','beekeeping');
    await page.waitForFunction(()=>/^[1-9]\d* entr/.test(document.querySelector('#book-count')?.textContent));
    console.log('beekeeping',await page.textContent('#book-count'));
    await page.selectOption('#book-source','lang-id');
    await page.fill('#book-search','');
    await page.locator('#book-count',{hasText:'702'}).waitFor();
    await page.click('#index-link');
    await page.locator('#matches',{hasText:'369,396'}).waitFor();
    await page.selectOption('#zones','PYF');
    await page.selectOption('[name=size]','tiny');
    await page.selectOption('[name=named]','no');
    await page.selectOption('[name=sort]','remote');
    await page.locator('#index-results:not([aria-busy]) button').first().waitFor();
    await page.click('#next');
    await page.waitForFunction(()=>document.querySelector('#page-number')?.value==='2');
    console.log('Survey island filters and pagination passed');
    await hash('read/n2089695');
    await page.locator('[data-sites="Settlement"]').click();
    await page.locator('#site-total',{hasText:'56 places'}).waitFor();
    await page.click('#next-site');
    await page.locator('#site-total',{hasText:'2 / 3'}).waitFor();
    console.log('Local settlement directory passed');
    await page.setViewportSize({width:390,height:844});
    await hash('read/n3180633');
    await page.locator('#dialog-body',{hasText:'Caprera'}).waitFor();
    await page.waitForTimeout(600);
    await page.screenshot({path:'tests/screens/phone-reader.png'});
    assert(await page.locator('#dialog-body').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
    console.log('Mobile reading and language filters passed');
    assert.deepEqual(faults,[]);
    assert(responses.some(u=>u.includes('borders0.json')));
    console.log('Verified',root);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
