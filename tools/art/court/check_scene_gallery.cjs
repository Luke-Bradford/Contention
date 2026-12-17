const {chromium}=require('playwright')
const {pathToFileURL}=require('node:url'),path=require('node:path'),assert=require('node:assert/strict')
// The art worktree can sit under the shared Saved/Court directory.
const repo=path.resolve(__dirname,'../../..')
const shared=path.dirname(repo)
const base=path.basename(shared)==='Court'&&path.basename(path.dirname(shared))==='Saved'
 ?path.dirname(shared):path.join(repo,'Saved')
const saved=process.argv.find(a=>a.startsWith('--saved='))?.slice('--saved='.length)??base
assert.ok(path.isAbsolute(saved),'--saved requires an absolute path to the private Saved directory')
const site=path.join(saved,'Art')
function readRelease(){
 const file=path.join(site,'latest.js')
 const release=require('node:fs').readFileSync(file,'utf8').trim()
 const wrapped=/^window\.artNow\(([\s\S]+)\);$/.exec(release)
 assert.ok(wrapped,'Unexpected gallery release wrapper in '+file)
 const {data}=JSON.parse(wrapped[1])
 assert.ok(data&&Array.isArray(data.items),'Invalid gallery data in '+file)
 return data
}
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1440,height:920}})
  const errors=[], images=[], media=[]
  page.on('request',r=>{if(r.resourceType()==='media')media.push(r.url())})
  page.setDefaultTimeout(7500)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>{if(!r.failure()?.errorText?.includes('ABORTED')) errors.push(r.url())})
  page.on('request',r=>{if(r.resourceType()==='image')images.push(r.url())})
  const home=pathToFileURL(path.join(site,'index.html')).href
  async function frame(key,height,phase='after'){
   const name=({village:'vale_01_village_40',valley:'vale_05_lowsun_150'})[key]||key+'-'+height
   await page.waitForFunction(t=>document.querySelector('#comparison').src.includes(t)&&!document.querySelector('#comparison').hidden,phase+'/'+name+'.webp')
   assert.equal(await page.locator('#comparison').evaluate(e=>e.naturalWidth),1920)
   assert.match(await page.locator('#phase').innerText(),/^15 Dec · (Before|After) · /i)
   assert.ok((await page.locator('#full').getAttribute('href')).includes(phase+'/'+name+'.png'))
  }
  const data=readRelease()
  const reviews=data.reviews||[]
  const drift=reviews.includes('drift.html')
  if(process.argv.includes('--require-drift'))assert.ok(drift,'missing smoke comparison')
  assert.ok(!drift||!reviews.includes('volume.html'),'duplicate volume entry')
  const volume=drift||reviews.includes('volume.html')
  if(process.argv.includes('--require-volume'))assert.ok(volume,'missing revised fire')
  assert.ok(!volume||!reviews.includes('runoff.html'),'duplicate burnout entries')
  const runoff=volume||reviews.includes('runoff.html')
  const burnout=page.getByRole('link',{name:'Watch burnout',exact:true})
  if(process.argv.includes('--require-runoff'))assert.ok(runoff,'missing Vale spill comparison')
  const wreck=reviews.includes('wreck-fire.html')
  const junction=reviews.includes('junction.html')
  const mobility=junction&&reviews.includes('mobility.html')
  const slate=reviews.includes('roof.html')
  if(process.argv.includes('--require-roof'))assert.ok(slate,'missing roof comparison')
  const grit=reviews.includes('grit.html')
  if(process.argv.includes('--require-grit'))assert.ok(grit,'missing ground comparison')
  const take=junction&&reviews.includes('vale.html')
  if(process.argv.includes('--require-take'))assert.ok(take,'the continuous comparison requires both vale.html and junction.html')
  const after=take&&reviews.includes('aftermath.html')
  const shear=after&&reviews.includes('shear.html')
  if(process.argv.includes('--require-shear'))assert.ok(shear,'missing comparison at landing')
  if(process.argv.includes('--require-after'))assert.ok(after,'missing stopped vehicle comparison')
  const cooling=shear&&reviews.includes('cooling.html')
  if(process.argv.includes('--require-cooling'))assert.ok(cooling,'missing truck comparison')
  const volley=cooling&&reviews.includes('volley.html')
  if(process.argv.includes('--require-volley'))assert.ok(volley,'missing volley comparison')
  const cinders=cooling&&reviews.includes('cinders.html')
  if(process.argv.includes('--require-cinders'))assert.ok(cinders,'missing cold wreck comparison')
  const cover=cinders?'Cinders/review/side_revised40.webp':volley?'Volley/review/revised40.webp':cooling?'Cooling/review/40_burning.webp':shear?'Shear/review/40_revised.webp':after?'Aftermath/review/40_sun_bend_aftermath.webp':take?'ValeTake/review/cover.webp':grit?'Grit/review/cover.webp':slate?'Slate/review/cover.webp':drift?'Drift/review/impact.webp':volume?'Volume/review/impact.webp':runoff?'Runoff/review/impact.webp':wreck?'WreckFire/review/impact.webp':mobility?'Mobility/review/impact.webp':'Junction/review/sun40-fire.webp'
  const recent=page.getByRole('link',{name:'Compare wreck fire',exact:true})
  if(process.argv.includes('--require-wreck'))assert.ok(wreck,'missing Vale wreck release')
  if(process.argv.includes('--require-junction'))assert.ok(junction,'missing Vale junction release')
  const still='battle-f1fa9218d6bd6e59.png'
  const hasSnapshot=reviews.includes(still)
  if(process.argv.includes('--require-infantry')){
   assert.ok(hasSnapshot,'missing Vale capture')
   for(const name of ['Base','Fitted'])assert.ok(reviews.includes('playback/Pack'+name+'.webp'),'missing pack view')
   for(const name of ['Plant40','Plant150','PlantRight'])
    assert.ok(reviews.includes('playback/'+name+'.mp4'),'missing '+name)
  }
  if(process.argv.includes('--require-contact')){
   for(const name of ['Contact40','Contact150'])assert.ok(reviews.includes('playback/'+name+'.mp4'),'missing '+name)
  }
  if(process.argv.includes('--require-breakup')){
   for(const name of ['Break40','Break150'])assert.ok(reviews.includes('playback/'+name+'.mp4'),'missing '+name)
  }
  async function studies(){
   if(hasSnapshot&&await page.locator('#battleFrame').isVisible())
    await page.getByRole('button',{name:'Studies',exact:true}).click()
  }
  async function landing(){
   await studies()
   if(grit||slate||runoff||wreck||junction){
    await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
    assert.equal(await burnout.isVisible(),runoff)
    assert.equal(await recent.isVisible(),wreck)
    if(wreck)assert.equal(await recent.getAttribute('href'),'wreck-fire.html')
    if(junction){
     const film=page.getByRole('link',{name:take?'Watch the exchange':'Watch Junction under fire',exact:true})
     await film.waitFor()
     assert.equal(await film.getAttribute('href'),take?'vale.html':'junction.html')
    }
    await page.getByRole('button',{name:'Changes',exact:true}).click()
   }
   await frame('village',40)
  }
  await page.goto(home)
  if(hasSnapshot){
   await page.waitForFunction(()=>document.querySelector('#battleFrame img').naturalWidth===1920)
   assert.equal(images.length,1)
   assert.ok(images[0].endsWith('/'+still))
   assert.deepEqual(media,[])
   images.length=0
   await studies()
  }
  if(grit||slate||runoff||wreck||junction){
   await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
   assert.equal(images.length,1)
   assert.ok(images[0].endsWith('/'+cover))
   assert.deepEqual(media,[])
   await page.setViewportSize({width:320,height:800})
   const lead=page.locator('#premiere')
   if(cinders){
    const link=lead.getByRole('link',{name:'Compare truck wrecks',exact:true})
    async function checkTruck(h,cut){
     assert.equal(await link.getAttribute('href'),'cinders.html#wreck-'+h+'-'+cut)
     assert.equal(await lead.getByRole('group',{name:'Wreck version',exact:true}).isVisible(),true)
     assert.equal(await lead.locator('[data-stage]').first().isVisible(),false)
     for(const [key,val] of [['metres',h],['cut',cut],['topic','wreck']]){
      const selected=lead.locator('[data-'+key+'][aria-pressed="true"]')
      assert.equal(await selected.count(),1)
      assert.equal(await selected.getAttribute('data-'+key),String(val))
     }
     await page.waitForFunction(file=>{
      const i=document.querySelector('#premiere img')
      return i.complete&&i.naturalWidth===1280&&i.currentSrc.endsWith(file)
     },'/Cinders/review/side_'+cut+h+'.webp')
    }
    await checkTruck(40,'revised')
    await lead.locator('[data-cut="earlier"]').click()
    await lead.locator('[data-metres="150"]').click()
    await checkTruck(150,'earlier')
    assert.deepEqual(media,[])
    const comparison=await browser.newPage({viewport:{width:320,height:800}})
    try{
     await comparison.goto(await link.evaluate(a=>a.href))
     const frame=async end=>comparison.waitForFunction(end=>{
      const im=document.querySelector('#frame img')
      return im&&im.complete&&im.naturalWidth===1280&&im.currentSrc.endsWith('/Cinders/review/'+end+'.webp')
     },end)
     await frame('side_earlier150')
     await comparison.click('[data-angle="street"]')
     await frame('street_earlier150')
     await comparison.click('[data-cut="film"]')
     await frame('street_film150')
     await comparison.click('[data-height="40"]')
     await frame('street_film40')
     await comparison.click('[data-angle="side"]')
     await frame('side_film40')
     await comparison.click('header a')
     await comparison.waitForFunction(()=>document.querySelector('#premiere img')?.currentSrc.endsWith('/Cinders/review/side_revised40.webp'))
    }finally{await comparison.close()}
    await lead.locator('[data-metres="40"]').click()
    await lead.locator('[data-cut="revised"]').click()
    await checkTruck(40,'revised')
    await lead.locator(volley?'[data-topic="volley"]':'[data-topic="truck"]').click()
   }
   if(volley){
    async function verifyVolley(h,cut){
     const link=lead.getByRole('link',{name:'Watch the volley',exact:true})
     assert.equal(await link.getAttribute('href'),'volley.html#volley-'+h+'-'+cut)
     assert.equal(await link.locator('strong').innerText(),'Watch the volley')
     assert.equal(await lead.getByRole('group',{name:'At the flash'}).isVisible(),true)
     await page.waitForFunction(tail=>{
      const img=document.querySelector('#premiere img')
      return img?.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith(tail)
     },'/Volley/review/'+cut+h+'.webp')
    }
    await verifyVolley(40,'revised')
    await page.goto('about:blank')
    await page.goto(home+'#volley-150-earlier')
    await verifyVolley(150,'earlier')
    const player=await browser.newPage()
    try{
     await player.goto(new URL(await lead.locator('.pair a').getAttribute('href'),home).href)
     await player.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
     assert.ok(await player.locator('video').evaluate(v=>v.currentSrc.endsWith('/Volley/review/earlier150.mp4')))
     for(const link of ['header a','footer a'])assert.equal(await player.locator(link).evaluate(a=>a.href),home+'#volley-150-earlier')
     await player.click('header a')
     await player.waitForFunction(()=>document.querySelector('#premiere img')?.currentSrc.endsWith('/Volley/review/earlier150.webp'))
    }finally{await player.close()}
    await lead.locator('[data-topic="landing"]').click()
    assert.equal(await lead.getByRole('group',{name:'At landing'}).isVisible(),true)
    await lead.locator('[data-topic="volley"]').click()
    await verifyVolley(150,'earlier')
    await lead.locator('[data-metres="40"]').click()
    await lead.locator('[data-cut="revised"]').click()
    await verifyVolley(40,'revised')
    await lead.locator('[data-topic="truck"]').click()
    await page.waitForFunction(()=>document.querySelector('#premiere img').currentSrc.endsWith('/Cooling/review/40_burning.webp'))
   }
   if(cooling){
    assert.equal(await lead.locator('a').first().getAttribute('href'),'cooling.html#truck-40-burning')
    const title=await lead.locator('h1').innerText()
    const timing=await lead.locator('.pair small').innerText()
    const description=await lead.locator('.pair p').innerText()
    assert.ok(description.includes('truck on the left'))
    const filmPage=await browser.newPage()
    try{
     await filmPage.goto(new URL('cooling.html',home).href)
     await filmPage.waitForFunction(()=>document.querySelector('video')?.readyState>=1)
     assert.equal(await filmPage.locator('h1').innerText(),title)
     const length=await filmPage.locator('video').evaluate(v=>v.duration)
     const about=await filmPage.locator('#about').innerText()
     assert.ok(about.includes('truck on the left'))
     const compressed=Number(about.match(/last (\d+) seconds/)[1])
     assert.equal(timing,length+' seconds · Stereo · Time-lapse from '+(length-compressed)+' s')
    }finally{await filmPage.close()}
    await lead.locator('[data-topic="landing"]').click()
    await page.waitForFunction(()=>document.querySelector('#premiere img').currentSrc.endsWith('/Shear/review/40_revised.webp'))
   }
   const roof=page.getByRole('link',{name:'Watch roof collapse',exact:true})
   const streetFilm=page.getByRole('link',{name:'Watch road and verge',exact:true})
   const films=[
    [streetFilm,'grit.html','/Grit/review/40.mp4',8],
    [roof,'roof.html','/Slate/review/40.mp4',10],
    [burnout,'drift.html','/Drift/review/spill40.mp4',10],
    [burnout,'volume.html','/Volume/review/spill40.mp4',10],
    [burnout,'runoff.html','/Runoff/review/spill40.mp4',10],
    [recent,'wreck-fire.html','/WreckFire/review/day40_new.mp4',5],
    [page.getByRole('link',{name:'Compare vehicle outcomes',exact:true}),'mobility.html','/Mobility/review/hold40.mp4',6],
    [page.getByRole('link',{name:take?'Watch the exchange':'Watch Junction under fire',exact:true}),take?'vale.html':'junction.html',take?'/ValeTake/review/40.mp4':'/Junction/review/40.mp4',11]
   ]
   const published=films.filter(([,file])=>reviews.includes(file))
   assert.equal(await lead.locator('a').count(),published.length+Number(after))
   if(after){
    const compare=lead.getByRole('link',{name:'Compare vehicle damage',exact:true})
    if(shear){
     for(const [key,value,h,cut] of [['cut','earlier',40,'earlier'],['metres',150,150,'earlier'],['cut','revised',150,'revised'],['metres',40,40,'revised']]){
      const button=lead.locator('[data-'+key+'="'+value+'"]')
      await button.click()
      await page.waitForFunction(s=>{
       const img=document.querySelector('#premiere img')
       return img.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith('/Shear/review/'+s)
      },h+'_'+cut+'.webp')
      assert.equal(await button.getAttribute('aria-pressed'),'true')
      const fragment=h===40&&cut==='revised'?'':'#landing-'+h+'-'+cut
      assert.equal(await compare.getAttribute('href'),'shear.html'+fragment)
      const label=cut==='earlier'?'Earlier':'Revised'
      assert.equal(await lead.locator('figcaption').innerText(),label+' · '+h+' m · Blender staging · Live battle check pending')
      if(h===150&&cut==='earlier'){
       await compare.click()
       await page.waitForFunction(()=>document.querySelector('img')?.currentSrc.endsWith('/Aftermath/review/150_sun_bend_aftermath.webp'))
       await page.locator('header a').click()
       await page.waitForFunction(()=>{
        const card=document.querySelector('#premiere')
        const img=card?.querySelector('img')
        return card&&!card.hidden&&img?.complete&&img.naturalWidth===1280&&img.currentSrc.endsWith('/Shear/review/150_earlier.webp')
       })
       assert.equal(await compare.getAttribute('href'),'shear.html'+fragment)
      }
     }
     assert.deepEqual(media,[])
    }
    const damage=shear?'shear.html':'aftermath.html'
    assert.equal(await compare.getAttribute('href'),damage)
    assert.equal(await lead.locator('a').first().getAttribute('href'),damage)
    assert.equal(await compare.locator('small').innerText(),'3 outcomes · 3-second replay · 40 m / 150 m')
    const prior=lead.locator('nav.studies a[href="vale.html"]')
    assert.equal(await prior.count(),1)
    assert.equal(await prior.locator('small').innerText(),cooling?'11 seconds · Earlier comparison':'11 seconds · Stereo · 40 m / 150 m')
   }
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   for(const [item,address,clip,duration] of published){
    await item.waitFor()
    assert.equal(await item.getAttribute('href'),address)
    if(address==='vale.html')assert.equal(await item.locator('small').innerText(),cooling?'11 seconds · Earlier comparison':duration+' seconds · Stereo · 40 m / 150 m')
    if(item===streetFilm||item===roof||item===burnout||item===recent){
     assert.equal(await item.locator('small').innerText(),duration+' seconds each · Stereo · 40 m / 150 m')
    }
    assert.ok(await item.evaluate(a=>{
     const link=a.getBoundingClientRect(),container=a.closest('nav, #premiere').getBoundingClientRect()
     return link.left>=0&&link.right<=innerWidth&&link.top>=container.top&&link.bottom<=container.bottom
    }),address+' must fit at 320px')
    await item.click()
    await page.waitForURL('**/'+address)
    await page.waitForFunction(([path,seconds])=>{
     const v=document.querySelector('video')
     return v?.readyState>=2&&v.paused&&Math.abs(v.duration-seconds)<.04&&v.currentSrc.endsWith(path)
    },[clip,duration])
    assert.ok(media.length&&media.every(url=>url.endsWith(clip)))
    for(const selector of ['header a','footer a'])assert.equal(await page.locator(selector).evaluate(a=>a.href),home)
    if(address==='grit.html'){
     await page.click('#mode [data-kind="four"]')
     await page.waitForFunction(()=>{
      const v=document.querySelector('video')
      return v?.readyState>=2&&v.paused&&v.currentSrc.endsWith('/Grit/review/four.mp4')
     })
     await page.click('#play')
     await page.waitForFunction(()=>document.querySelector('video').currentTime>0.1)
     await page.click('#play')
     assert.equal(await page.locator('video').evaluate(v=>v.paused&&!v.ended&&v.currentTime>0.1),true)
    }
    if(address==='drift.html'){
     await page.click('#fire [data-value="volume"]')
     await page.waitForFunction(()=>{
      const v=document.querySelector('video')
      return v?.readyState>=2&&v.paused&&v.currentSrc.endsWith('/Volume/review/spill40.mp4')
     })
    }
    if(address==='volume.html'||address==='drift.html'){
     await page.click('#fire [data-value="previous"]')
     await page.waitForFunction(()=>{
      const v=document.querySelector('video')
      return v?.readyState>=2&&v.paused&&v.currentSrc.endsWith('/Runoff/review/spill40.mp4')
     })
    }
    await page.click(item===burnout?'footer a':'header a')
    await page.waitForURL(home)
    await studies()
    await page.waitForFunction(()=>document.querySelector('#premiere img')?.naturalWidth===1280)
    media.length=0
   }
   await page.setViewportSize({width:1440,height:920})
   images.length=0
  }
  await landing()
  await page.waitForTimeout(350)
  // A PO bookmark goes straight to the game frame, without preloading staging art.
  const snapshot=await browser.newPage({viewport:{width:390,height:844}})
  try{
   const fetched=[]
   snapshot.on('request',r=>{if(['image','media'].includes(r.resourceType()))fetched.push(r.url())})
   const bookmark=page.getByRole('link',{name:hasSnapshot?'Battle snapshot · 17 Dec':'Battle snapshot',exact:true})
   assert.ok(await bookmark.isVisible())
   const url=await bookmark.evaluate(a=>a.href)
   assert.equal(url,home+'?battle')
   await snapshot.goto(url)
   if(hasSnapshot){
    await snapshot.waitForFunction(()=>document.querySelector('#battleFrame img').naturalWidth===1920)
    assert.match(await snapshot.locator('#shotDate').innerText(),/17 Dec 2026.*14:39.*Unreal staging.*40 m/)
    assert.equal(await snapshot.locator('#changes').isVisible(),false)
    assert.equal(await snapshot.locator('#categories a:visible').count(),0)
    assert.ok(fetched[0].endsWith('/'+still))
    assert.ok(await snapshot.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    assert.equal(fetched.length,1)
    const choices=snapshot.getByRole('navigation',{name:'Game footage'})
    const switches=snapshot.locator('#switches'), player=snapshot.locator('#gamePlayback')
    const choose=name=>choices.getByRole('button',{name,exact:true}).click()
    const loaded=async (file,seconds=10)=>{
     await snapshot.waitForFunction(([name,length])=>{
      const v=document.querySelector('#gamePlayback')
      return v.readyState>=2&&v.currentSrc.endsWith('/'+name+'.mp4')&&Math.abs(v.duration-length)<.01
     },[file,seconds])
     await switches.waitFor({state:'visible'})
     const label=file.startsWith('Break')?/17 Dec 2026.*Blender study.*Staged sound/:/17 Dec 2026.*Unreal staging.*Silent/
     assert.match(await snapshot.locator('#shotDate').innerText(),label)
     assert.ok(await snapshot.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    }
    const paused=async time=>snapshot.waitForFunction(t=>{
     const v=document.querySelector('#gamePlayback')
     return v.paused&&!v.controls&&!v.seeking&&Math.abs(v.currentTime-t)<.01
    },time)
    const resumed=async time=>snapshot.waitForFunction(t=>{
     const v=document.querySelector('#gamePlayback')
     return v.controls&&!v.paused&&v.currentTime>t&&document.querySelector('#resumeSquad').hidden
    },time)
    const cue=async (label,frame)=>{
     await switches.getByRole('button',{name:label,exact:true}).click()
     await paused(frame/30)
    }
    assert.equal(await switches.isVisible(),false)
    const match=snapshot.locator('#matchView')
    const available=file=>reviews.includes('playback/'+file+'.mp4')
    const packs=['Base','Fitted'].every(name=>reviews.includes('playback/Pack'+name+'.webp'))
    if(packs){
     assert.equal(await match.innerText(),'Compare packs')
     await match.click()
     await snapshot.waitForFunction(()=>Array.from(document.querySelectorAll('#packPair img')).every(x=>x.naturalWidth===1920))
     assert.equal(await snapshot.locator('#packPair').isVisible(),true)
     assert.equal(await snapshot.locator('#gamePhoto').isVisible(),false)
     assert.match(await snapshot.locator('#shotDate').innerText(),/12 m/)
     for(const width of [320,390,1440]){
      await snapshot.setViewportSize({width,height:844})
      assert.ok(await snapshot.evaluate(()=>{
       const boxes=Array.from(document.querySelectorAll('#packPair .detail'),el=>el.getBoundingClientRect())
       return document.documentElement.scrollWidth<=innerWidth&&boxes.length===2&&
        boxes[0].width>=120&&boxes[0].right<=boxes[1].left&&boxes[1].right<=innerWidth
      }))
     }
     await snapshot.setViewportSize({width:390,height:844})
     await match.click()
     assert.equal(await snapshot.locator('#gamePhoto').isVisible(),true)
     await match.click()
    }
    if(available('Plant40')&&available('Plant150')){
     await choose('Crossing')
     assert.equal(await snapshot.locator('#packPair').isVisible(),false)
     await loaded('Plant40',20)
     await cue('Blast',23)
     await cue('House',180)
     await cue('Gap',322)
     await match.click()
     await loaded('Plant150',20)
     await paused(322/30)
     await cue('Plant',368)
     await cue('Top',392)
     await match.click()
     await loaded('Plant40',20)
     await paused(392/30)
     await player.press('Space')
     await resumed(392/30)
     await cue('Halt',580)
     await switches.getByRole('button',{name:'Resume'}).click()
     await resumed(580/30)
     await cue('Gap',322)
     await player.evaluate(v=>{v.preload='metadata';v.load()})
     await snapshot.waitForFunction(()=>{
      const v=document.querySelector('#gamePlayback')
      return v.controls&&v.readyState>=1&&v.currentTime===0&&document.querySelector('#resumeSquad').hidden
     })
     await switches.waitFor({state:'visible'})
    }
    if(available('PlantRight')){
     await choose('Wall')
     await loaded('PlantRight',6)
     assert.equal(await match.isVisible(),false)
     await cue('Plant',41)
     await cue('Brace',50)
     await cue('Top',65)
     await cue('Land',87)
     await player.press('Enter')
     await resumed(87/30)
    }
    if(available('Break40')&&available('Break150')){
     await choose('Breakup')
     await loaded('Break40',6)
     assert.equal(await snapshot.locator('#stagedExchange').isVisible(),false)
     await cue('Door',46)
     await match.click()
     await loaded('Break150',6)
     await paused(46/30)
     await cue('Glass',31)
     await cue('Fire',146)
     await cue('Cold wreck',155)
     await match.click()
     await loaded('Break40',6)
     await paused(155/30)
     await choose('Snapshot')
     assert.equal(await player.getAttribute('src'),null)
    }else{
     assert.equal(await choices.getByRole('button',{name:'Breakup'}).count(),0)
    }
    if(available('Contact40')&&available('Contact150')){
     await choose('Truck hit')
     await loaded('Contact40')
     assert.equal(await snapshot.locator('#battleFrame h1').innerText(),'Brodek Vale')
     await cue('Hit',74)
     await match.click()
     await loaded('Contact150')
     await paused(74/30)
     assert.match(await snapshot.locator('#shotDate').innerText(),/150 m/)
     await choose('Snapshot')
     assert.equal(await switches.isVisible(),false)
     assert.equal(await match.isVisible(),packs)
     assert.equal(await player.getAttribute('src'),null)
     assert.equal(await snapshot.locator('#gamePhoto').getAttribute('href'),still)
     assert.equal(await snapshot.locator('#battleFrame h1').innerText(),'Brodek Vale')
     await choose('Truck hit')
     await loaded('Contact40')
    }
    if(take)assert.equal(await snapshot.locator('#stagedExchange').getAttribute('href'),'vale.html')
    // A media byte range can arrive while leaving the player. Count the actual
    // files opened next, and reject a request for anything other than this clip.
    const last=fetched.length, active=await player.evaluate(v=>v.currentSrc)
    await snapshot.getByRole('button',{name:'Changes',exact:true}).click()
    assert.equal(await snapshot.locator('#gamePlayback').getAttribute('src'),null)
    fetched.splice(1,last-1)
    for(let i=fetched.length-1;i>0;i--)if(fetched[i]===active)fetched.splice(i,1)
   }
   await snapshot.waitForFunction(()=>document.querySelector('#comparison')?.naturalWidth===1920)
   assert.equal(await snapshot.locator('#premiere').isVisible(),false)
   assert.equal(await snapshot.locator('#after').getAttribute('aria-pressed'),'true')
   assert.match(await snapshot.locator('#phase').textContent(),/Unreal.*40 m/)
   assert.match(await snapshot.locator('#full').getAttribute('href'),/BattlePairs\/after\/vale_01_village_40\.png/)
   assert.equal(fetched.length,hasSnapshot?2:1,JSON.stringify(fetched))
   assert.ok(fetched.at(-1).includes('/BattlePairs/after/vale_01_village_40.webp'))
   if(hasSnapshot&&['Break40','Break150'].every(file=>reviews.includes('playback/'+file+'.mp4'))){
    await snapshot.goto(home+'?breakup')
    await snapshot.waitForFunction(()=>{
     const v=document.querySelector('#gamePlayback')
     return v.paused&&v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime-1/30)<.01
    })
    assert.equal(await snapshot.locator('#gameClips [aria-pressed=true]').innerText(),'Breakup')
    assert.ok(await snapshot.locator('#resumeSquad').isVisible())
    await snapshot.locator('#resumeSquad').click()
    await snapshot.waitForFunction(()=>!document.querySelector('#gamePlayback').paused)
    await snapshot.getByRole('button',{name:'Snapshot',exact:true}).click()
    assert.equal(await snapshot.locator('#gamePlayback').getAttribute('src'),null)
   }
   if(hasSnapshot&&['Plant40','Plant150'].every(name=>reviews.includes('playback/'+name+'.mp4'))){
    await snapshot.goto(home+'?crossing')
    await snapshot.waitForFunction(()=>{
     const v=document.querySelector('#gamePlayback')
     return v.readyState>=2&&v.currentSrc.endsWith('/Plant40.mp4')&&v.paused&&!v.seeking&&!v.controls&&Math.abs(v.currentTime-392/30)<.015
    })
    assert.equal(await snapshot.locator('#gameClips [aria-pressed=true]').innerText(),'Crossing')
    await snapshot.getByRole('button',{name:'Snapshot',exact:true}).click()
    assert.equal(await snapshot.locator('#gamePlayback').getAttribute('src'),null)
    assert.equal(await snapshot.locator('#gamePhoto').isVisible(),true)
   }
   if(hasSnapshot&&reviews.includes('playback/PlantRight.mp4')){
    await snapshot.goto(home+'?wall')
    await snapshot.waitForFunction(()=>{
     const v=document.querySelector('#gamePlayback')
     return v.readyState>=2&&v.currentSrc.endsWith('/PlantRight.mp4')&&v.paused&&!v.seeking&&!v.controls&&Math.abs(v.currentTime-65/30)<.015
    })
    assert.equal(await snapshot.locator('#gameClips [aria-pressed=true]').innerText(),'Wall')
    await snapshot.getByRole('button',{name:'Snapshot',exact:true}).click()
    assert.equal(await snapshot.locator('#gamePlayback').getAttribute('src'),null)
   }
  }finally{await snapshot.close()}
  console.log('Initial picture requests',images)
  assert.equal(images.length,1)
  assert.deepEqual(media,[])
  await page.click('#before')
  await frame('village',40,'before')
  await page.keyboard.press('ArrowRight')
  await frame('valley',150)
  await page.click('#before')
  await frame('valley',150,'before')
  await page.keyboard.press('ArrowRight')
  await frame('cottage',40)
  await page.click('#before')
  await frame('cottage',40,'before')
  await page.click('#after')
  await frame('cottage',40)
  await page.click('#play')
  await frame('cottage',40,'before')
  await frame('cottage',40)
  await page.click('#play')
  assert.equal(await page.locator('#play').textContent(),'Play')
  await page.click('#detail')
  assert.equal(await page.locator('.photo-frame').evaluate(e=>e.classList.contains('zoomed')),true)
  await page.keyboard.press('ArrowRight')
  await frame('barn',40)
  await page.click('#before')
  await frame('barn',40,'before')
  await page.locator('#subjects button').nth(4).click()
  await frame('east',150)
  await page.click('#before')
  await frame('east',150,'before')
  await page.click('#after')
  await frame('east',150)
  console.log('Requests for all comparisons',images.length)
  await page.click('#before');await frame('east',150,'before')
  await page.click('#detail')
  const open=()=>page.getByRole('button',{name:'Effects',exact:true}).click()
  const ready=()=>page.waitForFunction(()=>{const v=document.querySelector('#movie');return v.readyState>=3&&v.videoWidth===1024&&v.currentTime>0})
  assert.equal(await page.locator('#movie').getAttribute('src'),null)
  const street=page.getByRole('link',{name:'Street damage',exact:true})
  const house=(data.reviews||[]).includes('house-fire.html')
  const url=house?'house-fire.html':'street-damage.html'
  const announced=(data.reviews||[]).includes(url)
  if(process.argv.includes('--require-fire'))assert.ok(house,'house fire missing from gallery release')
  if(process.argv.includes('--require-street'))assert.ok(announced,'street review missing from gallery release')
  assert.equal(await street.isVisible(),announced,'street menu must match the published release')
  if(announced){
   assert.equal(await street.getAttribute('href'),url)
   if(house)assert.equal(await street.locator('small').textContent(),'Staged fire · 16 Dec')
   for(const width of [1024,820,490,480,320]){
    await page.setViewportSize({width,height:800})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'gallery overflow '+width)
   }
   await street.click()
   await page.waitForURL('**/'+url)
   for(const h of ['40','150']){
    await page.click('[data-view="'+h+'"]')
    await page.waitForFunction(height=>{
     const v=document.querySelector('video:not([hidden])')
     return v?.id==='v'+height&&v.readyState>=2&&v.paused&&Math.abs(v.duration-8)<.04
    },h)
   }
   await page.click('header a')
   await landing()
   await page.setViewportSize({width:1440,height:920})
  }
  const cab=page.getByRole('link',{name:'Truck damage',exact:true})
  const exchange=page.getByRole('link',{name:'Vehicle combat',exact:true})
  const vehicles=(data.reviews||[]).includes('vehicles.html')
  const newFilm=vehicles||(data.reviews||[]).includes('exchange.html')
  if(process.argv.includes('--require-vehicles'))assert.ok(vehicles,'three vehicle takes missing from gallery')
  if(process.argv.includes('--require-exchange'))assert.ok(newFilm,'vehicle comparison missing from gallery')
  assert.equal(await exchange.isVisible(),newFilm)
  if(newFilm){
   const info=await exchange.getAttribute('aria-describedby')
   assert.ok(info&&await page.locator('#'+info).textContent()===(vehicles?'Staged · Armour':'Staged · 7.5 s'))
  }
  const paired=newFilm||await cab.isVisible()
  const detail=async()=>{
   if(newFilm){
    assert.ok(!await cab.isVisible())
    await exchange.click()
    await page.waitForURL(vehicles?'**/vehicles.html':'**/exchange.html')
    await page.click('footer a[href="cab-fire.html"]')
   }else await cab.click()
   await inFilm()
  }
  const inFilm=async()=>page.waitForFunction(()=>{const v=document.querySelector('video');return v&&Math.abs(v.duration-9)<.04&&v.readyState>=2&&v.paused})
  if(paired){
   assert.equal(await page.getByRole('button',{name:'Effects',exact:true}).count(),0)
   await detail()
   for(const a of ['header a','footer a']){
    assert.equal(await page.locator(a).evaluate(link=>link.href),home)
   }
   await page.click('#slow')
   await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&v.playbackRate===.25&&!v.paused})
   await page.click('[data-f="178"]')
   for(const cam of ['40','150','close']){
    await page.click('[data-cam="'+cam+'"]')
    await page.waitForFunction(id=>{
     const v=document.querySelector('video')
     return v.paused&&v.readyState>=2&&!v.seeking&&v.src.includes('/'+id+'.mp4')&&Math.floor(v.currentTime*24)===177
    },cam)
   }
   await page.click('[data-f="217"]')
   await page.waitForFunction(()=>{const i=document.querySelector('img');return !i.hidden&&i.naturalWidth===1280})
   await page.click('[data-take="cold"]')
   await page.waitForFunction(()=>Math.abs(document.querySelector('video').duration-5)<.04)
   for(const w of [1366,1024,820,760,390,320]){
    await page.setViewportSize({width:w,height:w<850?810:768})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'viewer overflow '+w)
   }
   await page.click('header a');await landing()
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'gallery overflow at 320')
  }else{
   await open();await ready()
   const movie=page.locator('#movie')
   assert.ok(Math.abs(await movie.evaluate(v=>v.duration)-7)<.04)
   assert.ok((await movie.getAttribute('src')).includes('/truck.mp4'))
   assert.ok(media.every(url=>url.includes('truck.mp4')))
   assert.ok(images.every(url=>url.includes('.webp')&&!url.includes('TruckDamage')))
   for(const [i,key] of ['intact.webp','damaged.webp','battle.png'].entries()){
    await page.locator('#sceneButtons button').nth(i+1).click()
    await page.waitForFunction(k=>{
     const still=document.querySelector('#still')
     return !still.hidden&&still.src.includes(k)&&still.naturalWidth>0
    },key)
    assert.ok(await movie.isHidden())
    assert.equal(await page.locator('#movieError').isHidden(),true)
    assert.ok(await page.locator('#slow').isHidden())
   }
   await page.locator('#sceneButtons button').first().click();await ready()
   await page.click('#slow');await page.click('#replay');await ready()
   assert.equal(await page.locator('#movie').evaluate(v=>v.playbackRate),.5)
   await page.click('#back')
   await frame('east',150,'before')
   assert.ok(await page.locator('.photo-frame').evaluate(e=>e.classList.contains('zoomed')))
   await page.waitForFunction(()=>!document.querySelector('#movie').hasAttribute('src'))
   assert.ok(images.every(url=>url.includes('.webp')||url.includes('battle.png')))
   for(const w of [1366,1024,820,760,390,320]){
     await page.setViewportSize({width:w,height:w<850?810:768})
     assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'overflow at '+w)
     await open();await ready()
     assert.ok(await page.locator('#cinema').evaluate(el=>el.scrollWidth<=innerWidth),'movie overflow '+w)
     await page.keyboard.press('Escape');await page.locator('#cinema').waitFor({state:'hidden'})
   }
  }
  await page.getByRole('button',{name:'Gallery',exact:true}).click()
  await page.getByRole('button',{name:'Places',exact:true}).click()
  await page.locator('#hero').waitFor()
  await page.evaluate(()=>document.querySelector('#hero').decode())
  assert.equal(await page.locator('#hero').evaluate(e=>e.naturalWidth),1920)
  const gallery=page.getByRole('button',{name:'Gallery',exact:true})
  assert.equal(await gallery.getAttribute('aria-pressed'),'true')
  await gallery.click()
  const src=await page.locator('#hero').getAttribute('src')
  if(paired){
   await page.emulateMedia({reducedMotion:'reduce'})
   await detail()
   await page.click('footer a');await landing()
   await page.emulateMedia({reducedMotion:'no-preference'})
  }else{
   await open();await ready();await page.keyboard.press('Escape')
   assert.equal(await page.locator('#hero').getAttribute('src'),src)
   assert.equal(await page.getByRole('button',{name:'Places',exact:true}).getAttribute('aria-pressed'),'true')
   await page.getByRole('button',{name:'Changes',exact:true}).click()
   await frame('east',150)
   await page.emulateMedia({reducedMotion:'reduce'})
   await open()
   await page.waitForFunction(()=>document.querySelector('#movie').readyState>=2)
   assert.equal(await page.locator('#movie').evaluate(v=>v.paused),true)
   await page.click('#back')
   await page.emulateMedia({reducedMotion:'no-preference'})
  }
  const expectReel=async()=>{
   if(newFilm){
    await page.waitForURL(vehicles?'**/vehicles.html':'**/exchange.html')
    await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
    await page.click('header a')
   }else if(paired){
    await inFilm();await page.click('header a')
   }else{
    await page.locator('#cinema').waitFor();await page.click('#back')
   }
   await landing()
  }
  // Check a direct bookmark with no referrer, then the three original reels.
  await page.goto('about:blank')
  await page.goto(home+'#effects')
  await expectReel()
  for(const folder of ['','Followup/','Kills/']){
   await page.goto(pathToFileURL(path.join(saved,'Court/Combat',folder,'index.html')).href)
   await page.waitForFunction(()=>!document.querySelector('#toggle').disabled)
   assert.equal(await page.locator('canvas').count(),1)
   await page.click('#toggle')
   await page.waitForFunction(()=>document.querySelector('#toggle').textContent==='Replay')
   assert.equal(await page.locator('#toggle').textContent(),'Replay')
   assert.equal(await page.locator('#home').evaluate(a=>a.href),home)
   await page.click('#reel')
   await expectReel()
  }
  if(take){
   for(const paired of [true,false]){
    const p=await browser.newPage({viewport:{width:320,height:800}})
    p.on('pageerror',e=>errors.push(e.message))
    await p.addInitScript(paired=>{
     let render
     const reviews=paired?['junction.html','vale.html']:['vale.html']
     Object.defineProperty(window,'artNow',{
      set(fn){render=fn},
      get(){return doc=>render({...doc,data:{...doc.data,reviews,changes:[],movies:[]}})}
     })
    },paired)
    await p.goto(home)
    await p.getByRole('button',{name:paired?'Gallery':'Featured',exact:true}).waitFor()
    assert.equal(await p.locator('#premiere a[href="vale.html"]').count(),Number(paired))
    assert.equal(await p.getByRole('button',{name:'Latest',exact:true}).count(),Number(paired))
    if(paired)await p.getByRole('link',{name:'Watch the exchange',exact:true}).waitFor()
    await p.close()
   }
  }
  if(grit||slate){
   // Limit the release in this browser tab. No changes to the real site.
   const only=[...(slate?[['roof.html']]:[]),...(grit?[['grit.html']]:[]),...(grit&&slate?[['grit.html','roof.html']]:[])]
   for(const list of [...only,...(runoff?only.map(a=>a.concat(drift?'drift.html':volume?'volume.html':'runoff.html')):[])]){
    const isolated=await browser.newPage({viewport:{width:320,height:800}})
    isolated.on('pageerror',e=>errors.push(e.message))
    await isolated.addInitScript(list=>{
     let render
     Object.defineProperty(window,'artNow',{
      set(fn){render=fn},
      get(){return doc=>render({...doc,data:{...doc.data,reviews:list,changes:[],movies:[]}})}
     })
    },list)
    await isolated.goto(home)
    await isolated.getByRole('link',{name:list.includes('grit.html')?'Watch road and verge':'Watch roof collapse',exact:true}).waitFor()
    assert.equal(await isolated.locator('#premiere a').count(),list.length)
    assert.equal(await isolated.getByRole('link',{name:'Watch burnout',exact:true}).count(),list.some(k=>['drift.html','volume.html','runoff.html'].includes(k))?1:0)
    assert.equal(await isolated.getByRole('button',{name:'Changes',exact:true}).count(),0)
    await isolated.getByRole('button',{name:'Gallery',exact:true}).click()
    await isolated.locator('main').waitFor()
    await isolated.close()
   }
  }
  assert.deepEqual(errors,[])
  console.log('All controls and gallery return verified')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
