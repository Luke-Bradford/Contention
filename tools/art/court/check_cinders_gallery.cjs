// Operate the live local site from Latest. No test server or fixture media.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href

;(async()=>{
 const browser=await chromium.launch({headless:true,...(process.platform==='win32'?{channel:'msedge'}:{})})
 try{
  const page=await browser.newPage({viewport:{width:1366,height:768}})
  page.setDefaultTimeout(16000)
  const files=[],errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  page.on('request',r=>{if(['image','media'].includes(r.resourceType()))files.push(r.url())})
  const layout=async()=>{
   for(const width of [1366,1001,940,775,685,491,375,320]){
    await page.setViewportSize({width,height:768})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
     Array.from(document.querySelectorAll('button,header a,footer a,#film')).every(el=>{
      const r=el.getBoundingClientRect()
      if(!r.width||r.bottom<=0||r.top>=innerHeight)return true
      const x=r.x+r.width/2,y=r.y+r.height/2
      return y<0||y>=innerHeight||el.contains(document.elementFromPoint(x,y))
     })),'layout at '+width)
   }
  }
  const check=async(h,cut,angle='side',front=false)=>{
   await page.waitForFunction(([file,front])=>{
    const img=document.querySelector(front?'#premiere img':'#frame img')
    return img?.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith(file)
   },['/Cinders/review/'+angle+'_'+cut+h+'.webp',front])
   const tag='#wreck-'+h+'-'+cut
   if(front){
    assert.equal(await page.getByRole('link',{name:'Compare truck wrecks'}).getAttribute('href'),'cinders.html'+tag)
    return
   }
   for(const [key,val] of [['height',h],['angle',angle],['cut',cut]]){
    const sel=page.locator('[data-'+key+'][aria-pressed=true]')
    assert.equal(await sel.count(),1)
    assert.equal(await sel.getAttribute('data-'+key),String(val))
   }
   assert.ok(await page.locator('#failure').isHidden())
   for(const a of ['header a','footer a']){
    assert.equal(await page.locator(a).evaluate(el=>el.href),home+tag.replace('film','revised'))
   }
   assert.equal(await page.locator('#film').evaluate(el=>el.href),new URL('cooling.html#truck-'+h+'-burning',home).href)
  }
  await page.goto(home+'#wreck-40-revised')
  await check(40,'revised','side',true)
  await page.waitForLoadState('networkidle')
  const initial=await page.evaluate(()=>Array.from(document.querySelectorAll('img[src],video[src],audio[src],source[src]'),
   el=>el.currentSrc||el.src))
  const cover='/Cinders/review/side_revised40.webp'
  assert.equal(initial.length,1)
  assert.ok(initial[0].endsWith(cover))
  assert.ok(files.every(url=>url.endsWith(cover)))
  await layout()
  await page.click('[data-cut="earlier"]')
  await page.click('[data-metres="150"]')
  await check(150,'earlier','side',true)
  await page.click('#premiere .pair a')
  await check(150,'earlier')
  await layout()
  await page.click('header a')
  await check(150,'earlier','side',true)
  await page.click('#premiere .pair a')
  for(const h of [150,40]){
   await page.click('[data-height="'+h+'"]')
   for(const angle of ['side','street']){
    await page.click('[data-angle="'+angle+'"]')
    for(const cut of ['earlier','revised','film']){
     await page.click('[data-cut="'+cut+'"]')
     await check(h,cut,angle)
    }
   }
  }
  assert.ok(files.every(f=>f.endsWith('.webp')))
  await page.click('footer a')
  await check(40,'revised','side',true)
  for(const h of [150,40]){
   await page.click('[data-metres="'+h+'"]')
   await page.click('#premiere .pair a')
   await check(h,'revised')
   await page.click('#film')
   await page.waitForFunction(h=>{
    const v=document.querySelector('video')
    return v&&v.readyState>=2&&!v.seeking&&v.currentSrc.endsWith('/Cooling/review/'+h+'.mp4')&&
     Math.abs(v.currentTime-326/24)<.022
   },h)
   await page.click('header a')
   await page.waitForFunction(h=>document.querySelector('#premiere img')?.currentSrc.endsWith('/Cooling/review/'+h+'_burning.webp'),h)
   await page.click('[data-topic="wreck"]')
   await check(h,'revised','side',true)
  }
  assert.deepEqual(errors,[])
  console.log('12 views, 8 widths, both gallery returns and both fire scenes passed')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
