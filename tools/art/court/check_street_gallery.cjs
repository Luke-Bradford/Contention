// Run after both the review and the gallery have been published locally.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const {resolve}=require('node:path')
const assert=require('node:assert/strict')

async function test(){
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1360,height:900}})
  page.setDefaultTimeout(15000)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  const home=pathToFileURL(resolve(process.argv[2]||'Saved/Art/index.html')).href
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
