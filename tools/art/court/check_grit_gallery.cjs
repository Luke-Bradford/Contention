// Start on the actual private site. No server or separate player bookmark.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href

const {take,cover}=require('./study_cover.cjs')(home,'grit.html')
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
  const link=page.getByRole('link',{name:'Watch road and verge',exact:true})
  const start=async()=>{
   await page.waitForURL(home)
   await link.waitFor()
   assert.equal(await link.getAttribute('href'),'grit.html')
   await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
  }
  const choose=(key,val)=>page.click('[data-'+key+'="'+val+'"]')
  const sizes=async()=>{
   for(const width of [320,375,425,520,760,920,1280]){
    await page.setViewportSize({width,height:840})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'width '+width)
   }
  }
  const ready=(height,stamp=0,rate=1,paused=true)=>page.waitForFunction(([h,t,s,p])=>{
   const v=document.querySelector('video')
   return v&&!v.hidden&&v.currentSrc.endsWith('/'+(String(h).startsWith('old')?'StreetDamage':'Grit')+'/review/'+String(h).replace('old','')+'.mp4')&&v.readyState>=2&&!v.seeking&&
    v.videoWidth===1280&&v.videoHeight===720&&Math.abs(v.duration-8)<.01&&
    v.playbackRate===s&&v.paused===p&&(p?Math.abs(v.currentTime-t)<.021:v.currentTime>t)
  },[height,stamp,rate,paused])
  await page.goto(home)
  await start()
  await sizes()
  assert.equal(requests.length,1)
  assert.equal(requests[0],new URL('../Court/Organic/'+cover+'/review/cover.webp',home).href)
  assert.equal(await page.locator('#premiere a[href="vale.html"]').count(),Number(take))
  await link.click()
  await ready(40)
  for(const [width,height] of [[1280,720],[1366,768],[1440,810],[1536,864],[1920,1080]]){
   await page.setViewportSize({width,height})
   assert.ok(await page.evaluate(()=>['video','#mode','#height','#speed','#play','.beats'].every(s=>{
    const r=document.querySelector(s).getBoundingClientRect()
    return r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth
   })),'film and controls fit '+width+' x '+height)
  }
  await sizes()
  assert.equal(await page.locator('video').count(),1)
  assert.ok(requests.slice(1).every(u=>u.endsWith('/Grit/review/40.mp4')))
  await choose('rate',0.25)
  for(const f of [31,58,73,185]){
   await choose('frame',f)
   for(const h of [40,150]){
    await choose('height',h)
    await ready(h,(f+.5)/24,.25)
    assert.equal(await page.locator('[data-kind="four"]').isVisible(),h===40)
    await choose('kind','old')
    await ready('old'+h,(f+.5)/24,.25)
    await choose('kind','new')
    await ready(h,(f+.5)/24,.25)
    if(h===40){
     await choose('kind','four')
     await ready('four',(f+.5)/24,.25)
    }
   }
  }
  await choose('height',40)
  await choose('frame',58)
  await ready(40,58.5/24,.25)
  await choose('rate',.5)
  await page.click('#play')
  await ready(40,2,.5,false)
  await choose('height',150)
  await ready(150,2,.5,false)
  await choose('kind','old')
  await ready('old150',2,.5,false)
  await page.evaluate(()=>{
   for(const h of [40,150,40])document.querySelector('[data-height="'+h+'"]').click()
   document.querySelector('[data-kind="four"]').click()
  })
  await ready('four',2,.5,false)
  await choose('rate',1)
  await choose('frame',185)
  await page.click('#play')
  await page.waitForFunction(()=>document.querySelector('video').ended)
  await page.click('#play')
  await ready("four",0,1,false)
  await page.click('#play')
  assert.equal(await page.locator('#alert').isVisible(),false)
  for(const selector of ['footer a','header a']){
   if(selector==='header a'){await link.click();await ready(40)}
   await page.click(selector)
   await start()
  }
  assert.deepEqual(errors,[])
  console.log('Ground gallery passed. One cover, two cameras, four pauses, two controls and reduced layer count, rate, replay and both return links.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
