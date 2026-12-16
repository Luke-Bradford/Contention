// Verify the camera and selected moment from the private home page, over file URLs.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href
;(async()=>{
 // Prefer the installed Edge build on the Windows art workstation.
 const options={headless:true}
 let browser
 if(process.platform==='win32'){
  try{browser=await chromium.launch({...options,channel:'msedge'})}
  catch(err){
   if(!/not found|doesn.t exist|not installed/i.test(err.message))throw err
  }
 }
 browser??=await chromium.launch(options)
 try{
  const page=await browser.newPage({viewport:{width:1366,height:768}})
  page.setDefaultTimeout(18000)
  const errors=[],files=[]
  page.on('pageerror',err=>errors.push(err.message))
  page.on('requestfailed',r=>{if(!r.failure()?.errorText.includes('ABORTED'))errors.push(r.url())})
  page.on('request',r=>{if(['image','media'].includes(r.resourceType()))files.push(r.url())})
  const preview=async(h,phase)=>{
   await page.waitForFunction(end=>{
    const img=document.querySelector('#premiere img')
    return img&&img.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith(end)
   },'/Cooling/review/'+h+'_'+phase+'.webp')
   assert.equal(await page.getByRole('link',{name:'Watch the full film'}).getAttribute('href'),'cooling.html#truck-'+h+'-'+phase)
  }
  const layout=async()=>{
   const result=await page.evaluate(()=>{
    if(document.documentElement.scrollWidth>innerWidth)return 'Overflow'
    for(const b of document.querySelectorAll('button,a')){
     const r=b.getBoundingClientRect()
     if(!r.width||r.bottom<=0||r.top>=innerHeight)continue
     const x=r.x+r.width/2,y=r.y+r.height/2
     if(y>=innerHeight||y<0)continue
     if(!b.contains(document.elementFromPoint(x,y))&&!b.closest('#premiere .pair > a'))return b.outerHTML.slice(0,180)
    }
    return ''
   })
   assert.equal(result,'')
  }
  const frame=async(h,n)=>page.waitForFunction(([h,n])=>{
   const v=document.querySelector('video')
   return v&&v.paused&&v.readyState>=2&&!v.seeking&&v.videoWidth===1280&&
     v.currentSrc.endsWith('/Cooling/review/'+h+'.mp4')&&Math.abs(v.currentTime-n/24)<.028&&
     Math.abs(v.duration-21)<.01&&document.querySelector('#failure').hidden
  },[h,n])
  await page.goto(home+'#truck-40-burning')
  await preview(40,'burning')
  assert.equal(files.length,1)
  for(const width of [1366,1001,934,684,490,375,320]){
   await page.setViewportSize({width,height:768})
   await layout()
  }
  await page.click('[data-stage="cold"]')
  await preview(40,'cold')
  await page.click('[data-metres="150"]')
  await preview(150,'cold')
  await page.click('[data-stage="burning"]')
  await preview(150,'burning')
  assert.ok(files.every(s=>s.endsWith('.webp')))
  await page.click('#premiere .pair a')
  await frame(150,326)
  await layout()
  await page.click('#slow')
  await page.click('[data-height="40"]')
  await frame(40,326)
  assert.equal(await page.locator('video').evaluate(v=>v.playbackRate),.5)
  for(const n of [96,188,326,480]){
   await page.click('[data-frame="'+n+'"]')
   await frame(40,n)
   assert.ok((await page.locator('#clock').innerText()).startsWith(n>=264?'Time-lapse':'Real time'))
  }
  await page.click('header a')
  await preview(40,'cold')
  await page.click('[data-topic="landing"]')
  await page.getByRole('link',{name:'Compare vehicle damage'}).waitFor()
  await page.click('[data-topic="truck"]')
  await preview(40,'cold')
  await page.click('#premiere .pair a')
  await frame(40,480)
  await page.setViewportSize({width:1366,height:768})
  await layout()
  await page.click('#replay')
  await page.waitForFunction(()=>{const v=document.querySelector('video');return !v.paused&&v.currentTime>.13&&v.currentTime<2})
  await page.click('[data-height="150"]')
  await page.waitForFunction(()=>{const v=document.querySelector('video');return v.readyState>=2&&!v.paused&&v.currentSrc.endsWith('/150.mp4')&&v.currentTime>.25&&v.currentTime<6})
  await page.click('footer a')
  await preview(150,'burning')
  assert.deepEqual(errors,[])
  console.log('One initial still. Both cameras and returns, four cues, half speed, playback and seven widths passed.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
