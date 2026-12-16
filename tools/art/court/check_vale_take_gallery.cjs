// The on-disk release must work without a dev server, starting and ending on Latest.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const path=require('node:path')
const assert=require('node:assert/strict')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  page.setDefaultTimeout(30000)
  const errors=[],requests=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>{if(!r.failure()?.errorText?.includes('ABORTED'))errors.push(r.url())})
  page.on('request',r=>{if(['media','image'].includes(r.resourceType()))requests.push(r.url())})
  const link=page.getByRole('link',{name:'Watch the exchange',exact:true})
  const latest=async()=>{
   await page.waitForURL(home)
   await link.waitFor()
   assert.equal(await link.getAttribute('href'),'vale.html')
   await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
  }
  const click=(group,value)=>page.click('[data-'+group+'="'+value+'"]')
  const ready=(h,t=0,speed=1,old=false,paused=true)=>page.waitForFunction(([h,t,speed,old,paused])=>{
   const v=document.querySelector('video')
   return v&&!v.hidden&&v.currentSrc.endsWith('/'+(old?'Junction':'ValeTake')+'/review/'+h+'.mp4')&&
    v.readyState>=2&&!v.seeking&&v.videoWidth===1280&&v.videoHeight===720&&v.playbackRate===speed&&
    Math.abs(v.duration-11)<.01&&v.paused===paused&&(paused?Math.floor(24*v.currentTime)===Math.floor(24*t):v.currentTime>t)
  },[h,t,speed,old,paused])
  const proof=(h,sky,f)=>page.waitForFunction(file=>{
   const img=document.querySelector('img'),v=document.querySelector('video')
   return !img.hidden&&img.complete&&img.naturalWidth===1280&&img.naturalHeight===720&&img.currentSrc.endsWith(file)&&v.hidden&&v.paused
  },'/ValeTake/review/'+sky+h+'_'+f+'.webp')
  const layout=async still=>{
   for(const width of [320,375,425,520,768,820,821,1024,1280]){
    await page.setViewportSize({width,height:810})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'width '+width)
   }
   for(const [width,height] of [[1280,720],[1366,768],[1440,810],[1536,864],[1920,1080]]){
    await page.setViewportSize({width,height})
    assert.ok(await page.evaluate(still=>[still?'img':'video','#versions','#height',still?'#sky':'#speed','#play','.times'].every(s=>{
     const r=document.querySelector(s).getBoundingClientRect()
     return r.width>0&&r.height>0&&r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth
    }),still),'controls and view fit '+width+' x '+height)
   }
  }
  await page.goto(home)
  await latest()
  assert.equal(requests.length,1)
  const after=await page.locator('#premiere a[href="aftermath.html"]').count()
  const shear=await page.locator('#premiere a[href="shear.html"]').count()
  const cooling=await page.locator('#premiere a[href^="cooling.html"]').count()
  assert.ok(requests[0].endsWith(cooling?'/Cooling/review/40_burning.webp':shear?'/Shear/review/40_revised.webp':after?'/Aftermath/review/40_sun_bend_aftermath.webp':'/ValeTake/review/cover.webp'))
  await link.click()
  await ready(40)
  await layout(false)
  assert.equal(await page.locator('video').count(),1)
  assert.ok(requests.slice(1).every(u=>u.endsWith('/ValeTake/review/40.mp4')))
  const cues=[0,50,89,121,163,232]
  await click('rate',0.25)
  for(const f of cues){
   await click('stop',f)
   for(const h of [40,150]){
    await click('height',h)
    await ready(h,(f+.5)/24,.25)
    await click('mode','old')
    await ready(h,(f+.5)/24,.25,true)
    assert.equal(await page.locator('#archive').getAttribute('href'),'junction.html')
    assert.ok(await page.locator('#archive').isVisible())
    await click('mode','new')
    await ready(h,(f+.5)/24,.25)
    assert.equal(await page.locator('.times [aria-current=true]').getAttribute('data-stop'),String(f))
   }
  }
  await click('mode','still')
  await proof(150,'sun',232)
  await layout(true)
  for(const h of [150,40]){
   await click('height',h)
   for(const f of [...cues,'cold']){
    if(f==='cold')await click('mode','cold')
    else await click('stop',f)
    for(const sky of ['sun','cloud']){
     await click('sky',sky)
     await proof(h,sky,f)
    }
   }
  }
  await click('stop',89)
  await proof(40,'cloud',89)
  await click('mode','new')
  await ready(40,89.5/24,.25)
  await page.evaluate(()=>{
   for(const q of ['mode=old','height=150','mode=new','height=40','height=150','mode=old']){
    const [k,v]=q.split('=')
    document.querySelector('[data-'+k+'="'+v+'"]').click()
   }
  })
  await ready(150,89.5/24,.25,true)
  await click('rate',.5)
  await page.click('#play')
  await ready(150,4,.5,true,false)
  await click('height',40)
  await ready(40,4,.5,true,false)
  await click('mode','new')
  await ready(40,4,.5,false,false)
  await page.click('#play')
  await page.waitForFunction(()=>document.querySelector('video').paused)
  await click('rate',1)
  await click('stop',232)
  await page.click('#play')
  await ready(40,11)
  await page.click('#play')
  await ready(40,.1,1,false,false)
  assert.ok(await page.locator('#alert').isHidden())
  await page.click('footer a')
  await latest()
  await link.click()
  await ready(40)
  await page.click('header a')
  await latest()
  assert.deepEqual(errors,[])
  console.log('Latest, one initial cover and one film, two cuts at both heights, six stops, 28 stills, replay, sizes, playback and both returns passed.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
