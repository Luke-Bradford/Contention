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

async function run() {
  const browser = await chromium.launch({channel: process.env.COURT_BROWSER || undefined})
  try {
    await check(browser, '', '', field)
    await check(browser, '', '?trees', field)
    await check(browser, '', '?smoke', smoke)
    await check(browser, 'MarlFallen150.webp', '', smoke)
    await check(browser, 'Marl', '', smoke)
    await check(browser, 'Coal', '', field)
  } finally {
    await browser.close()
  }
}

run().then(() => console.log('Field and smoke gallery routes OK')).catch(error => {
  console.error(error)
  process.exitCode = 1
})
