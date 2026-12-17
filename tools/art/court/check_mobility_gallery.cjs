// Exercise the actual lightweight release over file://, starting on the master site.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1360,height:900}})
  const errors=[],requests=[]
  page.setDefaultTimeout(15000)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>{if(!r.failure()?.errorText?.includes('ABORTED'))errors.push(r.url())})
  page.on('request',r=>{if(['media','image'].includes(r.resourceType()))requests.push(r.url())})
  const link=page.getByRole('link',{name:'Compare vehicle outcomes',exact:true})
  const full=page.getByRole('link',{name:/^Watch (?:the exchange|Junction under fire)$/})
  const checkHome=async()=>{
   await link.waitFor()
   assert.equal(await link.getAttribute('href'),'mobility.html')
   assert.equal(await full.getAttribute('href'),await page.locator('a[href="vale.html"]').count()?'vale.html':'junction.html')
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
     v.videoWidth===1280&&v.videoHeight===720&&Math.abs(v.duration-6)<.01&&
     v.playbackRate===speed&&v.paused===paused&&
     (paused?Math.abs(v.currentTime-t)<.021:v.currentTime>t)
  },[file,t,paused,speed])
  await page.goto(home)
  await checkHome()
  await widths()
  assert.equal(requests.length,1)
  assert.equal(requests[0],await page.locator('#premiere img').evaluate(i=>i.currentSrc))
  await link.click()
  await ready('hold40')
  assert.ok(requests.slice(1).every(url=>url.endsWith('/hold40.mp4')))
  assert.equal(await page.locator('video').count(),1)
  await widths()
  await click('speed',.25)
  for(const frame of [34,46,51,142]){
   await page.click('[data-frame="'+frame+'"]')
   const stamp=(frame+.5)/24
   await ready('hold40',stamp,true,.25)
   await click('take','roll')
   await ready('roll40',stamp,true,.25)
   await click('height','150')
   await ready('roll150',stamp,true,.25)
   await click('take','hold')
   await ready('hold150',stamp,true,.25)
   await click('height','40')
   await ready('hold40',stamp,true,.25)
  }
  await page.evaluate(()=>{
   for(const value of ['roll','hold','150','40','roll','150'])document.querySelector('[data-value="'+value+'"]').click()
  })
  await ready('roll150',142.5/24,true,.25)
  await click('speed',.5)
  await page.click('#both')
  await ready('hold150',.45,false,.5)
  await click('height',40)
  await ready('hold40',.45,false,.5)
  await click('speed',1)
  await ready('roll40',.1,false)
  await ready('roll40',6)
  assert.equal(await page.locator('#take [aria-pressed=true]').innerText(),'Pass B')
  assert.equal(await page.locator('#problem').isVisible(),false)
  await page.click('summary')
  assert.equal(await page.locator('details p').isVisible(),true)
  await page.click('footer a')
  await checkHome()
  await link.click()
  await ready('hold40')
  await page.click('header a')
  await checkHome()
  assert.deepEqual(errors,[])
  console.log('One cover, one initial film, two passes at both heights, matched pauses, speed, replay and both returns OK')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
