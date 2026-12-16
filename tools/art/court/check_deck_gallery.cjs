// Exercise the actual lightweight release over file://, starting on the master site.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')
const index=path.resolve(process.argv[2]||'Saved/Art/index.html')
const home=pathToFileURL(index).href
const release=require('node:fs').readFileSync(path.join(path.dirname(index),'latest.js'),'utf8').trim()
const wrapped=/^window\.artNow\(([\s\S]+)\);$/.exec(release)
assert.ok(wrapped,'Missing master release')
const {reviews}=JSON.parse(wrapped[1]).data
assert.ok(Array.isArray(reviews)&&reviews.includes('wreck-fire.html'),'Missing wreck release')
// #971 publishes #989 only beside the complete earlier Junction controls.
const take=reviews.includes('vale.html')&&reviews.includes('junction.html')
const drift=reviews.includes('drift.html')
const volume=drift||reviews.includes('volume.html')
const newer=volume||reviews.includes('runoff.html')
const roof=reviews.includes('roof.html')
const top=take?'ValeTake':reviews.includes('grit.html')?'Grit':roof?'Slate':null
const cover=top?new URL('../Court/Organic/'+top+'/review/cover.webp',home).href:new URL('../Court/Organic/'+(drift?'Drift':volume?'Volume':newer?'Runoff':'WreckFire')+'/review/impact.webp',home).href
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
  const link=page.getByRole('link',{name:'Compare wreck fire',exact:true})
  const checkHome=async()=>{
   await link.waitFor()
   assert.equal(await link.getAttribute('href'),'wreck-fire.html')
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
  const ready=(file,t=0,paused=true,speed=1)=>page.waitForFunction(([file,t,paused,speed])=>{
   const v=document.querySelector('video')
   return v&&v.currentSrc.endsWith('/'+file+'.mp4')&&v.readyState>=2&&!v.seeking&&
     v.videoWidth===1920&&v.videoHeight===1080&&Math.abs(v.duration-5)<.01&&
     v.playbackRate===speed&&v.paused===paused&&
     (paused?Math.abs(v.currentTime-t)<.021:v.currentTime>t)
  },[file,t,paused,speed])
  await page.goto(home)
  await checkHome()
  await widths()
  assert.equal(requests.length,1)
  assert.equal(await page.locator('#premiere a[href="vale.html"]').count(),Number(take))
  assert.equal(requests[0],cover,'Cover must match the independent release record')
  assert.equal(await page.getByRole('link',{name:'Watch burnout',exact:true}).isVisible(),newer)
  await link.click()
  await ready('day40_new')
  assert.ok(requests.slice(1).every(url=>url.endsWith('/day40_new.mp4')))
  assert.equal(await page.locator('video').count(),1)
  await widths()
  await click('speed',.25)
  for(const frame of [16,58,102]){
   await page.click('[data-frame="'+frame+'"]')
   const stamp=(frame+.5)*5/128
   for(const light of ['day','dusk']){
    await click('light',light)
    for(const height of [40,150]){
     await click('height',height)
     for(const take of ['old','new']){
      await click('take',take)
      await ready(light+height+'_'+take,stamp,true,.25)
     }
    }
   }
  }
  await page.evaluate(()=>{
   for(const value of ['old','new','day','40','old','150'])document.querySelector('[data-value="'+value+'"]').click()
  })
  await ready('day150_old',102.5*5/128,true,.25)
  await click('speed',.5)
  await page.click('#both')
  await ready('day150_old',.42,false,.5)
  await click('height',40)
  await ready('day40_old',.42,false,.5)
  await click('speed',1)
  await ready('day40_new',.1,false)
  await ready('day40_new',5)
  assert.equal(await page.locator('#take [aria-pressed=true]').innerText(),'Revised')
  assert.equal(await page.locator('#problem').isVisible(),false)
  await page.click('summary')
  const notes=page.locator('details p')
  assert.equal(await notes.count(),2)
  for(const p of await notes.all())assert.equal(await p.isVisible(),true)
  await page.click('footer a')
  await checkHome()
  await link.click()
  await ready('day40_new')
  await page.click('header a')
  await checkHome()
  assert.deepEqual(errors,[])
  console.log('One cover, one initial film, two passes at both heights and light levels, matched pauses, speed, replay and both returns OK')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
