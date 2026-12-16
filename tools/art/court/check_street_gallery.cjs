// Run after both the review and the gallery have been published locally.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const {resolve}=require('node:path')
const assert=require('node:assert/strict')

async function house(page,home,fit,frame,click){
 const open=async()=>{
  await page.getByRole('link',{name:'Street damage',exact:true}).click()
  await page.waitForURL('**/house-fire.html')
  await frame(40,0)
  assert.equal(await page.locator('video').count(),1)
  assert.equal(await page.locator('[data-take="house"]').getAttribute('aria-pressed'),'true')
  assert.match(await page.locator('video').getAttribute('src'),/HouseFire\/review\/40\.mp4\?v=/)
 }
 const cold=async key=>page.waitForFunction(view=>{
  const i=document.querySelector('#stage img')
  return i?.naturalWidth===1280&&i.src.includes('/'+view+'.webp?v=')&&document.querySelector('video').paused
 },key)
 await open()
 await fit()
 await click('[data-frame="cold"]')
 await cold(40)
 await fit()
 await click('[data-view="150"]')
 await cold(150)
 await click('[data-view="close"]')
 await cold('close')
 await click('[data-frame="38"]')
 await frame('close',38)
 await page.setViewportSize({width:1360,height:900})
 for(const scene of ['street','house']){
  await click('[data-take="'+scene+'"]')
  await frame(40,0)
  assert.equal(await page.locator('[data-view="close"]').isVisible(),scene==='house')
  const frames=scene==='house'?[0,24,38,67,158]:[0,30,59,91,105,190]
  for(const f of frames){
   await click('[data-frame="'+f+'"]')
   await frame(40,f)
   await click('[data-view="150"]')
   await frame(150,f)
   assert.ok((await page.locator('video').getAttribute('src')).includes(
    (scene==='house'?'HouseFire':'StreetDamage')+'/review/150.mp4?v='))
   await click('[data-view="40"]')
   await frame(40,f)
  }
 }
 await click('[data-frame="cold"]')
 await cold(40)
 await click('#play')
 await page.waitForFunction(()=>document.querySelector('video').currentTime>.32)
 await click('#slow')
 await click('[data-view="150"]')
 await page.waitForFunction(()=>{
  const v=document.querySelector('#v150')
  return v&&!v.paused&&v.playbackRate===.5&&v.currentTime>.3&&v.currentTime<3
 })
 await click('#slow')
 await page.waitForFunction(()=>document.querySelector('video').ended)
 await click('[data-view="close"]')
 await frame('close',191)
 assert.equal(await page.locator('#play').textContent(),'Replay')
 await click('#play')
 await page.waitForFunction(()=>!document.querySelector('video').paused)
 await click('#play')
 await page.waitForFunction(()=>document.querySelector('video').paused)
 await page.evaluate(()=>document.querySelector('video').dispatchEvent(new Event('error')))
 await page.locator('#notice').waitFor({state:'visible'})
 await click('[data-view="40"]')
 await page.locator('#notice').waitFor({state:'hidden'})
 await click('footer a')
 await page.waitForURL(home)
 await open()
 await click('header a')
 await page.waitForURL(home)
 await page.getByRole('link',{name:'Street damage',exact:true}).waitFor()
 console.log('PASS two scenes, all angles, burnt state, seek, replay, speed, recovery, both returns, 320–1360')
}

async function test(){
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1360,height:900}})
  page.setDefaultTimeout(15000)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  const home=pathToFileURL(resolve(process.argv.slice(2).find(a=>!a.startsWith('--'))||'Saved/Art/index.html')).href
  const click=async selector=>page.locator(selector).click()
  const fit=async()=>{
   for(const width of [1360,1024,820,760,490,390,320]){
    await page.setViewportSize({width,height:820})
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width)
   }
  }
  const frame=async (h,f)=>page.waitForFunction(([view,frame])=>{
    const v=document.querySelector('video:not([hidden])')
    return v?.id==='v'+view&&v.readyState>=2&&!v.seeking&&v.paused&&Math.abs(v.duration-8)<.04
      &&v.videoWidth===1280&&Math.floor(v.currentTime*24)===frame
  },[h,f])
  const open=async()=>{
    await page.getByRole('link',{name:'Street damage',exact:true}).click()
    await page.waitForURL('**/street-damage.html')
    await frame(40,0)
  }
  await page.goto(home)
  await page.getByRole('link',{name:'Street damage',exact:true}).waitFor()
  await fit()
  const href=await page.getByRole('link',{name:'Street damage',exact:true}).getAttribute('href')
  if(process.argv.includes('--require-fire'))assert.equal(href,'house-fire.html')
  if(href==='house-fire.html'){
    await house(page,home,fit,frame,click)
    assert.deepEqual(errors,[])
    return
  }
  await open()
  await fit()
  await page.setViewportSize({width:1360,height:900})
  const jumps=await page.locator("[data-frame]").evaluateAll(nodes=>nodes.map(b=>Number(b.dataset.frame)))
  assert.equal(jumps.length,6)
  assert.equal(jumps.at(-1),Math.round(await page.locator("#v40").evaluate(v=>v.duration*24))-2)
  for(const f of jumps){
   await click('[data-frame="'+f+'"]')
   await frame(40,f)
   await click('[data-view="150"]')
   await frame(150,f)
   await click('[data-view="40"]')
   await frame(40,f)
  }
  assert.equal(await page.locator('#start').textContent(),'Replay')
  await click('#start')
  await page.waitForFunction(()=>{const v=document.querySelector('#v40');return !v.paused&&v.currentTime<1})
  await click('[data-frame="0"]')
  await frame(40,0)
  await click('#slow')
  await click('#start')
  await page.waitForFunction(()=>document.querySelector('#v40').currentTime>.7)
  await click('[data-view="150"]')
  await page.waitForFunction(()=>{
   const a=document.querySelector('#v40'),b=document.querySelector('#v150')
   return a.paused&&!b.paused&&b.playbackRate===.5&&b.currentTime>=a.currentTime&&b.currentTime<2
  })
  await click('#slow')
  await page.waitForFunction(()=>document.querySelector('#v150').ended)
  await click('#start')
  await page.waitForFunction(()=>!document.querySelector('#v150').paused)
  await click('#start')
  await click('footer a')
  await page.waitForURL(home)
  await open()
  await click('header a')
  await page.waitForURL(home)
  await page.getByRole('link',{name:'Street damage',exact:true}).waitFor()
  assert.deepEqual(errors,[])
  console.log('PASS two heights, frame seeks, playback, speed, two returns, widths 320–1360')
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
