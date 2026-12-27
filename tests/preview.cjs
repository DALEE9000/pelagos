const {chromium}=require('../raw/atlas/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
fs.mkdirSync('tests/screens',{recursive:true});
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const tab=await browser.newPage({viewport:{width:1440,height:900}});
    const errors=[];
    tab.on('pageerror',e=>errors.push(e.message));
    tab.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url())});
    const snap=async key=>{await tab.waitForTimeout(1250);await tab.screenshot({path:'tests/screens/'+key+'.png'});};
    const url='http://127.0.0.1:'+(process.argv[2]||'8770')+'/';
    await tab.goto(url);
    await tab.locator('h1').waitFor();
    await snap('start');
    await tab.click('#expand');
    await tab.waitForTimeout(2500);
    await snap('detail');
    await tab.click('#guide');
    await snap('guide');
    await tab.click('[data-filter="2"]');
    await tab.click('[data-place="point-nemo"]');
    await tab.locator('h1',{hasText:'Point Nemo'}).waitFor();
    await snap('nemo');
    await tab.click('#save');
    await tab.click('#saved');
    assert.equal(await tab.locator('#dialog [data-place="point-nemo"]').count(),1);
    await tab.click('#dismiss');
    await tab.fill('#query','Kauai');
    await tab.locator('#results [data-place]').first().waitFor();
    await snap('search');
    await tab.locator('#results [data-place]').first().click();
    await snap('result');
    await tab.click('#random');
    await snap('random');
    await tab.click('#home');
    await tab.setViewportSize({width:1280,height:720});
    await snap('small');
    await tab.setViewportSize({width:390,height:844});
    await tab.reload();
    await snap('mobile');
    await tab.click('#expand');
    await snap('mobile-detail');
    console.log('Errors',errors);
    assert.deepEqual(errors,[]);
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
