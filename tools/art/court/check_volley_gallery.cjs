// Exercise the private page over file URLs, with the browser's actual video decoder.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
const home=pathToFileURL(path.resolve(process.argv[2]||'Saved/Art/index.html')).href

;(async()=>{
 const browser=await chromium.launch({headless:true,...(process.platform==='win32'?{channel:'msedge'}:{})})
 try{
  const page=await browser.newPage({viewport:{width:1366,height:768}})
  page.setDefaultTimeout(15000)
  const errors=[],files=[]
  page.on('pageerror',err=>errors.push(err.message))
  page.on('request',r=>{if(['image','media'].includes(r.resourceType()))files.push(r.url())})
  const layout=async()=>{
   for(const width of [1366,1001,934,684,490,375,320]){
    await page.setViewportSize({width,height:768})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
     Array.from(document.querySelectorAll('button,header a,footer a')).every(el=>{
      const r=el.getBoundingClientRect()
      if(!r.width||r.bottom<=0||r.top>=innerHeight)return true
      const x=r.x+r.width/2,y=r.y+r.height/2
      return y<0||y>=innerHeight||el.contains(document.elementFromPoint(x,y))
     })),'layout at '+width)
   }
  }
  const preview=async(h,cut)=>{
   await page.waitForFunction(file=>{
    const img=document.querySelector('#premiere img')
    return img?.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith(file)
   },'/Volley/review/'+cut+h+'.webp')
   assert.equal(await page.getByRole('link',{name:'Watch the volley'}).getAttribute('href'),'volley.html#volley-'+h+'-'+cut)
  }
  const video=async(h,cut,n)=>page.waitForFunction(([file,n])=>{
   const v=document.querySelector('video')
   return v&&v.paused&&v.readyState>=2&&!v.seeking&&v.videoWidth===1280&&
     v.currentSrc.endsWith(file)&&Math.abs(v.currentTime-n/24)<.022&&
     Math.abs(v.duration-4)<.01&&document.querySelector('#failure').hidden
  },['/Volley/review/'+cut+h+'.mp4',n])
  await page.goto(home+'#volley-40-revised')
  await preview(40,'revised')
  assert.equal(files.length,1)
  await layout()
  await page.click('[data-cut="earlier"]')
  await preview(40,'earlier')
  await page.click('[data-metres="150"]')
  await preview(150,'earlier')
  assert.ok(files.every(url=>url.endsWith('.webp')))
  await page.click('#premiere .pair a')
  await video(150,'earlier',19)
  assert.ok(files.filter(x=>x.endsWith('.mp4')).every(x=>x.endsWith('/earlier150.mp4')))
  await layout()
  await page.click('#slow')
  await page.click('[data-cut="revised"]')
  await video(150,'revised',19)
  await page.click('[data-frame="32"]')
  await video(150,'revised',32)
  await page.click('[data-height="40"]')
  await video(40,'revised',32)
  assert.equal(await page.locator('video').evaluate(v=>v.playbackRate),.25)
  await page.click('[data-cut="earlier"]')
  await video(40,'earlier',32)
  await page.click('[data-frame="19"]')
  await video(40,'earlier',19)
  await page.click('header a')
  await preview(40,'earlier')
  await page.click('[data-cut="revised"]')
  await preview(40,'revised')
  await page.click('#premiere .pair a')
  await video(40,'revised',19)
  await page.setViewportSize({width:1366,height:768})
  await page.click('#replay')
  await page.waitForFunction(()=>document.querySelector('video').currentTime>.2)
  const paused=await page.locator('video').evaluate(v=>{v.pause();return v.currentTime*24})
  await page.click('[data-cut="earlier"]')
  await video(40,'earlier',paused)
  await page.click('[data-cut="revised"]')
  await video(40,'revised',paused)
  await page.click('#replay')
  await page.waitForFunction(()=>document.querySelector('video').ended)
  const playback=await page.locator('video').evaluate(v=>[v.muted,v.currentTime,v.getVideoPlaybackQuality().droppedVideoFrames])
  assert.deepEqual(playback.slice(0,2),[false,4])
  await page.click('footer a')
  await preview(40,'revised')
  assert.deepEqual(errors,[])
  console.log('All four clips, seven widths, both returns and quarter speed. Muted, seconds, drops',playback)
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
