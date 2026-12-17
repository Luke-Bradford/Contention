// Exercise the published file:// route, including camera changes during playback.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const {readFileSync}=require('node:fs')
const assert=require('node:assert/strict')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  const errors=[], requests=[]
  page.setDefaultTimeout(9500)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>{if(!r.failure()?.errorText?.includes('ABORTED'))errors.push(r.url())})
  page.on('request',r=>{if(['media','image'].includes(r.resourceType()))requests.push(r.url())})
  const link=page.getByRole('link',{name:/^Watch (?:the exchange|Junction under fire)$/})
  const click=(group,value)=>page.click('#'+group+' [data-value="'+value+'"]')
  const ready=(h,t,paused=true)=>page.waitForFunction(([h,t,paused])=>{
   const v=document.querySelector('video')
   return v&&!v.hidden&&v.currentSrc.endsWith('/'+h+'.mp4')&&v.readyState>=2&&!v.seeking&&
    v.videoWidth===1280&&v.videoHeight===720&&Math.abs(v.duration-11)<.01&&
    v.paused===paused&&(paused?Math.abs(v.currentTime-t)<.021:v.currentTime>t)
  },[h,t,paused],{timeout:paused?15000:25000})
  const size=async w=>{
   await page.setViewportSize({width:w,height:820})
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'width '+w)
  }
  const widths=[1440,1024,996,820,480,375,320]
  await page.goto(home)
  await link.waitFor()
  await page.waitForFunction(()=>document.querySelector('#premiere img').naturalWidth===1280)
  assert.equal(requests.length,1)
  const source=readFileSync(new URL('latest.js',home),'utf8').trim()
  const release=/^window\.artNow\(([\s\S]+)\);$/.exec(source)
  assert.ok(release,'Expected the published gallery data')
  const {reviews}=JSON.parse(release[1]).data
  assert.ok(reviews.includes('junction.html'))
  const outcomes=reviews.includes('mobility.html')
  assert.equal(await page.locator('#premiere a[href="mobility.html"]').count(),Number(outcomes))
  const cover=await page.locator('#premiere img').evaluate(i=>i.currentSrc)
  assert.equal(requests[0],cover)
  const openControl=async()=>{
   await link.click()
   await ready(40,0)
   if(reviews.includes('vale.html')){
    await page.click('[data-mode="old"]')
    await page.waitForFunction(()=>document.querySelector('video').currentSrc.endsWith('/Junction/review/40.mp4'))
    await page.click('#archive')
    await ready(40,0)
   }
  }
  for(const w of widths)await size(w)
  await openControl()
  assert.ok(requests.every(x=>x.endsWith('/40.mp4')||x.endsWith(cover)))
  for(const w of widths)await size(w)
  await page.click('summary')
  for(const f of [24,44,55,72,82,104,128,161,226]){
   await page.click('[data-frame="'+f+'"]')
   await ready(40,(f+.5)/24)
  }
  const stamp=226.5/24
  await click('height',150)
  await ready(150,stamp)
  await click('mode','still')
  for(const h of [150,40]){
   await click('height',h)
   for(const key of ['before','wall','fire','later']){
    await click('times',key)
    for(const sky of ['sun','cloud']){
     await click('sky',sky)
     await page.waitForFunction(file=>{
      const img=document.querySelector('img')
      return !img.hidden&&img.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith(file)&&
       document.querySelector('video').paused
     },'/'+sky+h+'-'+key+'.webp')
    }
   }
  }
  await click('mode','film')
  await ready(40,stamp)
  await click('speed','.5')
  await page.click('#replay')
  await ready(40,.25,false)
  await click('height',150)
  await ready(150,.3,false)
  assert.equal(await page.locator('video').evaluate(v=>v.playbackRate),.5)
  await page.locator('video').evaluate(v=>v.pause())
  await click('speed','1')
  await page.click('#replay')
  await page.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:18500})
  await ready(150,11)
  assert.ok(await page.locator('#problem').isHidden())
  await page.click('footer a')
  await link.waitFor()
  await openControl()
  await page.click('header a')
  await link.waitFor()
  assert.equal(page.url(),home)
  await page.getByRole('button',{name:'Changes',exact:true}).click()
  await page.waitForFunction(()=>document.querySelector('#comparison')?.naturalWidth===1920)
  await page.getByRole('button',{name:'Latest',exact:true}).click()
  await link.waitFor()
  assert.deepEqual(errors,[])
  console.log('Latest to junction and back. Both cameras, nine cues, playback, end, 16 stills, all widths and Changes passed.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
