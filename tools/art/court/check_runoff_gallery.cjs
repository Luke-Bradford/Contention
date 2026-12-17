// Exercise the actual lightweight release over file://, starting on the master site.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')
const index=path.resolve(process.argv[2]||'Saved/Art/index.html')
const home=pathToFileURL(index).href
const release=require('node:fs').readFileSync(path.join(path.dirname(index),'latest.js'),'utf8').trim()
const wrapped=/^window\.artNow\(([\s\S]+)\);$/.exec(release)
assert.ok(wrapped,'Missing release')
const {reviews}=JSON.parse(wrapped[1]).data
assert.ok(Array.isArray(reviews),'Missing review list')
// #971 publishes #989 only beside the complete earlier Junction controls.
const take=reviews.includes('vale.html')&&reviews.includes('junction.html')
const drift=reviews.includes('drift.html')
if(process.argv.includes('--require-drift'))assert.ok(drift)
const revised=drift||reviews.includes('volume.html')
assert.ok(revised||reviews.includes('runoff.html'),'Missing burnout comparison')
if(process.argv.includes('--require-volume'))assert.ok(revised)
const initial=drift?'Drift':revised?'Volume':'Runoff'
const current=drift?'drift':'volume'
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1360,height:900}})
  const errors=[],requests=[]
  page.setDefaultTimeout(15000)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>{
   const reason=r.failure()?.errorText??'unknown failure'
   if(!reason.includes('ABORTED'))errors.push([r.url(),reason])
  })
  page.on('request',r=>{if(['media','image'].includes(r.resourceType()))requests.push(r.url())})
  const link=page.getByRole('link',{name:'Watch burnout',exact:true})
  const checkHome=async()=>{
   await link.waitFor()
   assert.equal(await link.getAttribute('href'),drift?'drift.html':revised?'volume.html':'runoff.html')
   await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
   assert.equal(page.url(),home)
  }
  const click=(id,key)=>page.click('#'+id+' [data-value="'+key+'"]')
  const widths=async()=>{
   for(const width of [320,375,520,760,920,1280]){
    await page.setViewportSize({width,height:840})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'width '+width)
   }
  }
  const ready=(file,t=0,paused=true,speed=1,folder=initial)=>page.waitForFunction(([file,t,paused,speed,folder])=>{
   const v=document.querySelector('video')
   return v&&v.currentSrc.endsWith('/'+folder+'/review/'+file+'.mp4')&&v.readyState>=2&&!v.seeking&&
     v.videoWidth===1920&&v.videoHeight===1080&&Math.abs(v.duration-10)<.01&&
     v.playbackRate===speed&&v.paused===paused&&
     (paused?Math.abs(v.currentTime-t)<.021:v.currentTime>t)
  },[file,t,paused,speed,folder])
  await page.goto(home)
  await checkHome()
  await widths()
  assert.equal(requests.length,1)
  assert.equal(await page.locator('#premiere a[href="vale.html"]').count(),Number(take))
  const cover=take?'/ValeTake/review/cover.webp':reviews.includes('grit.html')?'/Grit/review/cover.webp':reviews.includes('roof.html')?'/Slate/review/cover.webp':'/'+initial+'/review/impact.webp'
  assert.ok(requests[0].endsWith(cover))
  await link.click()
  await ready('spill40')
  assert.ok(requests.slice(1).every(url=>url.endsWith('/'+initial+'/review/spill40.mp4')))
  assert.equal(await page.locator('video').count(),1)
  await widths()
  await click('speed',.25)
  for(const frame of [23,revised?77:76,177,248]){
   await page.click('[data-frame="'+frame+'"]')
   const stamp=(frame+.5)*5/128
   for(const height of [40,150]){
    await click('height',height)
    for(const take of ['dry','spill']){
     await click('take',take)
     await ready(take+height,stamp,true,.25)
     if(revised){
      await click('fire','previous')
      await ready(take+height,stamp,true,.25,'Runoff')
      if(drift){
       await click('fire','volume')
       await ready(take+height,stamp,true,.25,'Volume')
      }
      await click('fire',current)
      await ready(take+height,stamp,true,.25)
     }
    }
   }
  }
  await page.evaluate(()=>{
   for(const value of ['dry','spill','40','dry','150'])document.querySelector('[data-value="'+value+'"]').click()
  })
  await ready('dry150',248.5*5/128,true,.25)
  await click('speed',.5)
  await page.click('#both')
  await ready('dry150',.42,false,.5)
  await click('height',40)
  await ready('dry40',.42,false,.5)
  if(revised){
   await click('fire','previous')
   await ready('dry40',.42,false,.5,'Runoff')
   if(drift){
    await click('fire','volume')
    await ready('dry40',.42,false,.5,'Volume')
   }
   await click('fire',current)
   await ready('dry40',.42,false,.5)
  }
  await click('speed',1)
  await ready('spill40',.1,false)
  await ready('spill40',10)
  assert.equal(await page.locator('#take [aria-pressed=true]').innerText(),'Spill')
  assert.equal(await page.locator('#problem').isVisible(),false)
  await page.click('summary')
  const notes=page.locator('details p')
  assert.equal(await notes.count(),2)
  for(const p of await notes.all())assert.equal(await p.isVisible(),true)
  await page.click('footer a')
  await checkHome()
  await link.click()
  await ready('spill40')
  await page.click('header a')
  await checkHome()
  assert.deepEqual(errors,[])
  console.log('One cover, one initial film, two passes at both heights, matched pauses, speed, replay and both returns OK')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
