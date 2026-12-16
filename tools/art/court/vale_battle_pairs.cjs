// Encode the unchanged, full-resolution captures for the offline gallery.
const {chromium} = require('playwright')
const fs = require('node:fs')
const path = require('node:path')
const {pathToFileURL} = require('node:url')
const {createHash} = require('node:crypto')

function digest(file) {
  return createHash('sha256').update(fs.readFileSync(file)).digest('hex')
}

async function publish(before, after, out) {
  const sources = {before, after}
  const names = {village:'vale_01_village_40', valley:'vale_05_lowsun_150'}
  const data = {views:{}}
  const pinned = JSON.parse(fs.readFileSync(path.join(__dirname,'vale_battle_release.json'),'utf8')).schedule
  let baseline
  if (fs.existsSync(out)) throw Error('Use a new output directory')
  const browser = await chromium.launch({channel:'msedge',headless:true})
  try {
    const page = await browser.newPage()
    for (const [phase,folder] of Object.entries(sources)) {
      const log = fs.readFileSync(path.join(folder,'vale.log'),'utf8')
      const camera = log.split(/\r?\n/).filter(s=>s.includes('Display: -ContentionAt ') &&
          /Contention\.Camera(Look|Height|Pitch) /.test(s)).map(s=>s.slice(s.indexOf('Contention.Camera')))
      const run = log.match(/Battle started on brodek_vale, scenario valley \(seed \d+, data hash \w+\)/)
      if (!run || camera.length!==15 || !camera[1].endsWith('Height 40') ||
          !camera[13].endsWith('Height 150')) throw Error('Check camera schedule')
      const config = JSON.stringify([run[0],camera])
      if (baseline && baseline!==config) throw Error('Different camera or battle inputs')
      if (config!==JSON.stringify(pinned)) throw Error('Unexpected scenario, data or camera schedule')
      baseline = config
      const dest = path.join(out,phase)
      fs.mkdirSync(dest,{recursive:true})
      for (const [key,name] of Object.entries(names)) {
        const png = path.resolve(dest,name+'.png')
        const webp = png.replace(/\.png$/,'.webp')
        fs.copyFileSync(path.join(folder,name+'.png'),png,fs.constants.COPYFILE_EXCL)
        await page.goto(pathToFileURL(png).href)
        const encoded = await page.evaluate(async()=>{
          const img=document.images[0]
          await img.decode()
          if(img.naturalWidth!==1920 || img.naturalHeight!==1080)throw Error('Check dimensions')
          const c=document.createElement('canvas')
          c.width=1920
          c.height=1080
          c.getContext('2d').drawImage(img,0,0)
          return c.toDataURL('image/webp',.90).split(',')[1]
        })
        fs.writeFileSync(webp, Buffer.from(encoded,'base64'))
        data.views[key] ??= {name,height:key==='village'?40:150}
        data.views[key][phase] = {png:digest(png),webp:digest(webp)}
      }
    }
    data.schedule=JSON.parse(baseline)
    fs.writeFileSync(path.join(out,'views.json'),JSON.stringify(data,null,2)+'\n')
  } finally {
    await browser.close()
  }
}

publish(...process.argv.slice(2)).catch(error=>{console.error(error);process.exitCode=1})
