// Exercise the selected private files directly, including both routes home.
const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
const path=require('node:path')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1280,height:720}})
  page.setDefaultTimeout(15000)
  const errors=[],requests=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>{if(!r.failure()?.errorText?.includes('ABORTED'))errors.push(r.url())})
  page.on('request',r=>{if(['image','media'].includes(r.resourceType()))requests.push(r.url())})
  const latest=async()=>{
   await page.waitForURL(home)
   const link=page.getByRole('link',{name:'Compare vehicle damage',exact:true})
   await link.waitFor()
   assert.equal(await link.getAttribute('href'),'aftermath.html')
   await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
   assert.equal(await page.getByRole('link',{name:'Watch the exchange',exact:true}).getAttribute('href'),'vale.html')
   return link
  }
  const click=(key,value)=>page.click('[data-'+key+'="'+value+'"]')
  const still=(h,sky,angle,outcome)=>page.waitForFunction(end=>{
   const img=document.querySelector('img'),v=document.querySelector('video')
   return !img.hidden&&img.complete&&img.naturalWidth===1280&&img.naturalHeight===720&&img.currentSrc.endsWith(end)
    &&v.hidden&&v.paused&&!v.hasAttribute('src')&&document.querySelector('#failure').hidden
  },'/Aftermath/review/'+[h,sky,angle,outcome].join('_')+'.webp')
  const movie=(h,paused)=>page.waitForFunction(([h,paused])=>{
   const v=document.querySelector('video')
   return !v.hidden&&!v.seeking&&v.currentSrc.endsWith('/Aftermath/review/'+h+'.mp4')&&
    v.readyState>=2&&v.videoWidth===1280&&v.videoHeight===720&&Math.abs(v.duration-3)<.01&&
    v.paused===paused&&document.querySelector('#failure').hidden
  },[h,paused])
  async function layout(){
   for(const [width,height] of [[320,720],[375,800],[540,800],[541,800],[720,768],[821,740],[1024,768],[1920,1080],[1280,720]]){
    await page.setViewportSize({width,height})
    assert.ok(await page.evaluate(()=>{
     if(document.documentElement.scrollWidth>innerWidth)return false
     const r=document.querySelector('#frame').getBoundingClientRect()
     const inside=b=>b.left>=-1&&b.right<=innerWidth+1
     return inside(r)&&Math.abs(r.width-r.height*16/9)<1&&
      Array.from(document.querySelectorAll('button:not([hidden])')).every(b=>inside(b.getBoundingClientRect()))
    }),String(width))
   }
  }
  await page.goto(home)
  await (await latest()).click()
  await still(40,'sun','bend','aftermath')
  assert.ok(requests.length>0&&requests.every(r=>r.endsWith('/Aftermath/review/40_sun_bend_aftermath.webp')))
  await layout()
  for(const h of [40,150]){
   await click('height',h)
   for(const sky of ['sun','cloud']){
    await click('sky',sky)
    for(const angle of ['bend','street','reverse']){
     await click('view',angle)
     for(const name of ['parked','burnt','mobility','aftermath']){
      await click('case',name)
      await still(h,sky,angle,name)
      assert.equal(await page.locator('button[aria-pressed="true"]').count(),4)
     }
    }
   }
  }
  assert.equal(requests.filter(r=>r.endsWith('.mp4')).length,0)
  await page.click('#reveal')
  assert.ok(await page.isVisible('#key'))
  await page.click('#reveal')
  await page.click('#replay')
  await movie(150,false)
  await page.evaluate(()=>{const v=document.querySelector('video');v.pause();v.currentTime=.94})
  await movie(150,true)
  await page.click('#slow')
  await click('height',40)
  await movie(40,true)
  assert.ok(await page.evaluate(()=>{
   const v=document.querySelector('video')
   return Math.abs(v.currentTime-.94)<.02&&v.playbackRate===.5
  }))
  await layout()
  await page.click('#replay')
  await still(40,'cloud','reverse','aftermath')
  await page.click('#replay')
  await movie(40,false)
  await page.waitForFunction(()=>document.querySelector('video').ended)
  await click('view','bend')
  await still(40,'cloud','bend','aftermath')
  await page.click('#replay')
  await movie(40,false)
  await click('height',150)
  await movie(150,false)
  await click('case','parked')
  await still(150,'cloud','bend','parked')
  assert.ok(requests.filter(r=>r.endsWith('.mp4')).every(r=>r.endsWith('/Aftermath/review/40.mp4')||r.endsWith('/Aftermath/review/150.mp4')))
  await page.click('footer a')
  await (await latest()).click()
  await still(40,'sun','bend','aftermath')
  await page.click('header a')
  await latest()
  assert.deepEqual(errors,[])
  console.log('Latest, all 48 stills, two replays, camera change, half speed, responsive controls and both returns passed.')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
