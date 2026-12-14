// Exercise the actual file:// site in Edge. No web server or network is needed.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../../Saved/Art');
const data=JSON.parse(fs.readFileSync(path.join(root,'latest.js'),'utf8').slice(14,-2)).data;
const assets=data.items.map(i=>i.src.slice(6));
assert.equal(new Set(assets).size,assets.length);
assert.deepEqual(fs.readdirSync(path.join(root,'media')).sort(),assets.sort());
assert.deepEqual(Object.keys(data).sort(),['featured','items']);
for(const item of data.items){
 assert.match(item.src,/^media\/[a-f0-9]{24}\.png$/);
 assert.deepEqual(Object.keys(item).sort(),['height','id','label','name','section','src','team','width']);
}
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const page=await browser.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('requestfailed',r=>{if(!r.failure()?.errorText.includes('ABORTED'))errors.push(r.url())});
  page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
  page.setDefaultTimeout(7000);
  const pick=(sel,name)=>page.locator(sel).getByText(name,{exact:true}).click();
  const shot=async()=>{
   const src=await page.locator('#hero').evaluate(async img=>{await img.decode();return img.getAttribute('src')});
   assert.equal(src,await page.locator('.rail [aria-pressed=true] img').getAttribute('src'));
   assert.equal(await page.locator('h1').textContent(),data.items.find(i=>i.src===src).name);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   return src;
  };
  for(const width of [1440,390,320]){
   await page.setViewportSize({width,height:850});
   await page.goto(pathToFileURL(path.join(root,'index.html')).href);
   const start=await shot();
   assert.equal(start,data.items.find(i=>i.id===data.featured[0]).src);
   await page.locator('.stage').click();
   assert(await page.locator('dialog').isVisible());
   await page.keyboard.press('ArrowRight');
   assert.notEqual(await shot(),start);
   await page.locator('dialog img').evaluate(i=>i.decode());
   await page.keyboard.press('Escape');
   assert(!await page.locator('dialog').isVisible());
   await page.locator('main [data-step="-1"]').click();
   assert.equal(await shot(),start);
   for(const [section,count] of Object.entries({Infantry:14,Vehicles:52,Places:10,Featured:8})){
    await pick('nav',section);
    assert.equal(await page.locator('.rail button').count(),count);
    const teams=await page.locator('.teams button').allTextContents();
    assert.equal(teams.length,section==='Infantry'?3:section==='Vehicles'?7:0);
    for(const team of teams.slice(1)){
     await pick('.teams',team);
     assert.equal(await page.locator('.rail button').count(),data.items.filter(i=>i.team.toUpperCase()===team&&i.section===section).length);
     await shot();
    }
    if(teams.length)await pick('.teams','All');
    await page.locator('.rail button').last().click();
    await shot();
    await page.locator('main [data-step="1"]').click();
    assert.equal(await page.locator('#position').textContent(),'01');
    await shot();
    if(width===1440)await page.locator('.rail img').evaluateAll(images=>Promise.all(images.map(i=>{i.loading='eager';return i.decode()})));
   }
  }
  assert.deepEqual(errors,[]);
  console.log('Current catalogue, local media, categories, factions, navigation and zoom passed at 1440, 390 and 320 px.');
 } finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
