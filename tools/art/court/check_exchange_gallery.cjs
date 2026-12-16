// From the repo root, with Playwright and Edge installed and the gallery published.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const {resolve}=require('node:path')
const assert=require('node:assert/strict')

async function test(){
 const home=pathToFileURL(resolve(process.argv[2]||'Saved/Art/index.html')).href
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1360,height:850}})
  page.setDefaultTimeout(10000)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  const open=page.getByRole('link',{name:'Vehicle combat',exact:true})
  const fit=async()=>{
   for(const width of [1360,1024,820,760,650,480,390,320]){
    await page.setViewportSize({width,height:800})
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow at '+width)
   }
  }
  const frame=async (name,f)=>page.waitForFunction(([name,f])=>{
   const v=document.querySelector('video')
   return v?.paused&&v.readyState>=2&&!v.seeking&&v.duration===7.5&&
    v.src.endsWith('/'+name+'?v='+exchangeMedia[name].slice(0,12))&&
    Math.floor(v.currentTime*24)===f&&document.querySelector('#notice').hidden
  },[name+'.mp4',f])
  const jump=f=>page.click('[data-f="'+f+'"]')
  const go=async()=>{
   await open.click()
   await page.waitForURL('**/exchange.html')
   await frame('stopped40',0)
  }
  await page.goto(home)
  await open.waitFor()
  await fit()
  await go()
  assert.equal(await page.locator('video').count(),1)
  await fit()
  for(const f of [70,71,73,95,178,0]){
   await jump(f)
   await frame('stopped40',f)
   assert.equal(await page.locator('[data-f="'+f+'"]').getAttribute('aria-pressed'),'true')
  }
  await jump(73)
  await page.click('#slow')
  for(const [selector,name] of [['height="150"','stopped150'],['take="moving"','moving150'],['height="40"','moving40']]){
   await page.click('[data-'+selector+']')
   await frame(name,73)
   assert.equal(await page.locator('video').evaluate(v=>v.playbackRate),.25)
  }
  await page.click('#play')
  await page.waitForFunction(()=>{const v=document.querySelector('video');return !v.paused&&v.currentTime>3.15})
  await page.evaluate(()=>{
   for(const s of ['height="150"','take="stopped"','height="40"','take="moving"','height="150"']){
    document.querySelector('[data-'+s+']').click()
   }
  })
  await page.waitForFunction(()=>{
   const v=document.querySelector('video')
   return v.src.includes('moving150.mp4')&&v.playbackRate===.25&&!v.paused&&v.readyState>=2&&
    !v.seeking&&v.currentTime>3.2&&v.currentTime<4.7&&document.querySelector('#notice').hidden
  })
  await page.click('#play')
  await page.waitForFunction(()=>document.querySelector('video').paused)
  await page.click('#slow')
  await jump(178)
  await frame('moving150',178)
  await page.click('#play')
  await page.waitForFunction(()=>{const v=document.querySelector('video');return !v.paused&&v.currentTime<1&&v.playbackRate===1})
  await page.evaluate(()=>{document.querySelector('video').currentTime=7.3})
  await page.waitForFunction(()=>document.querySelector('video').ended&&document.querySelector('#play').textContent==='Replay')
  await page.evaluate(()=>{document.querySelector('video').src='missing.mp4'})
  await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('unavailable'))
  await page.click('[data-take="stopped"]')
  await jump(95)
  await frame('stopped150',95)
  for(const link of ['header a','footer a[href="index.html"]']){
   await page.click(link)
   await open.waitFor()
   assert.equal(page.url(),home)
   await go()
  }
  await page.click('footer a[href="cab-fire.html"]')
  await page.waitForURL('**/cab-fire.html')
  await page.click('header a')
  await open.waitFor()
  assert.equal(page.url(),home)
  assert.deepEqual(errors,[])
  console.log('All four views, jumps, rate, rapid switches, replay, recovery and returns verified')
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
