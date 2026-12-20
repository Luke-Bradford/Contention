// Check the actual private gallery. Change only the browser's in-memory release.
const {chromium} = require('playwright')
const {pathToFileURL} = require('node:url')
const path = require('node:path')
const assert = require('node:assert/strict')

const home = pathToFileURL(path.resolve(process.argv[2] || 'Saved/Art/index.html')).href
const field = 'MarlNow40.webp'
const smoke = 'CoalDayAfter40.webp'

async function check(browser, omit, query, expected) {
  const page = await browser.newPage()
  try {
    const errors = []
    page.on('pageerror', err => errors.push(err.message))
    if (omit) {
      await page.addInitScript(prefix => {
        let show
        Object.defineProperty(window, 'artNow', {
          set(fn) { show = fn },
          get() {
            return packet => {
              packet.data.reviews = packet.data.reviews.filter(name => !name.startsWith(prefix))
              show(packet)
            }
          }
        })
      }, 'playback/' + omit)
    }
    await page.goto(home + query)
    await page.waitForFunction(name => {
      const image = document.querySelector('#gamePhoto img')
      return image && image.currentSrc.endsWith('/' + name) && image.complete &&
        image.naturalWidth === 1920 && image.getBoundingClientRect().width > 0
    }, expected, {timeout: 8000})
    assert.deepEqual(errors, [])
  } finally {
    await page.close()
  }
}

async function film(browser, width) {
  const page = await browser.newPage({viewport: {width, height: 840}})
  try {
    page.setDefaultTimeout(8000)
    const errors = []
    page.on('pageerror', err => errors.push(err.message))
    const click = (id, name) => page.locator('#' + id).getByRole('button', {name, exact: true}).click()
    const frame = (height, n) => page.waitForFunction(([h, number]) => {
      const v = document.querySelector('#gamePlayback')
      return v.paused && !v.seeking && v.readyState >= 2 && v.videoWidth === 1920 &&
        v.currentSrc.endsWith('/Brew' + h + '.mp4') && Math.abs(v.currentTime - number / 30) < .025
    }, [height, n])
    await page.goto(home + '?armour')
    await click('switches', 'Plate down')
    await frame(40, 45)
    for (const h of [18, 150, 40]) {
      await click('heights', h + ' m')
      await frame(h, 45)
    }
    await click('switches', 'Turret down')
    await frame(40, 96)
    await click('switches', 'Gun down')
    await frame(40, 103)
    await click('switches', 'Rest')
    await frame(40, 84)
    await page.locator('#resumeSquad').click()
    await page.waitForFunction(() => {
      const v = document.querySelector('#gamePlayback')
      return !v.paused && v.currentTime > 2.86
    })
    await click('gameClips', 'Field edge')
    for (const h of [150, 40]) {
      await click('heights', h + ' m')
      for (const key of ['Before', 'Now', 'Hit', 'Wreck', 'Fallen']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const image = document.querySelector('#gamePhoto img')
          return image.currentSrc.endsWith(name) && image.complete && image.naturalWidth === 1920
        }, '/Marl' + key + h + '.webp')
      }
    }
    await click('gameClips', 'Battle tank')
    await page.locator('#matchView').click()
    await page.waitForFunction(() => {
      const img = document.querySelector('#gamePhoto img')
      return img.currentSrc.endsWith('/battle-c150a2f40c5e82e1.png') && img.complete && img.naturalWidth === 1920
    })
    await click('gameClips', 'Tank film')
    await click('switches', 'Hit')
    await frame(40, 25)
    assert.deepEqual(errors, [])
  } finally {
    await page.close()
  }
}

async function run() {
  const browser = await chromium.launch({channel: process.env.COURT_BROWSER || undefined})
  try {
    await check(browser, '', '', field)
    await check(browser, '', '?trees', field)
    await check(browser, '', '?battle', 'battle-761e7b9203d99b54.png')
    await check(browser, '', '?smoke', smoke)
    await check(browser, 'MarlFallen150.webp', '', smoke)
    await check(browser, 'Marl', '', smoke)
    await check(browser, 'Coal', '', field)
    for (const width of [375, 1440]) await film(browser, width)
  } finally {
    await browser.close()
  }
}

run().then(() => console.log('Field, smoke and tank film routes OK')).catch(error => {
  console.error(error)
  process.exitCode = 1
})
