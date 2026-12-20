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
      await page.addInitScript(prefixes => {
        let show
        Object.defineProperty(window, 'artNow', {
          set(fn) { show = fn },
          get() {
            return packet => {
              packet.data.reviews = packet.data.reviews.filter(name => !prefixes.some(p => name.startsWith(p)))
              show(packet)
            }
          }
        })
      }, [omit].flat().map(key => 'playback/' + key))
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
    const frame = (height, n, filmName = 'Brew') => page.waitForFunction(([h, number, file]) => {
      const v = document.querySelector('#gamePlayback')
      return v.paused && !v.seeking && v.readyState >= 2 && v.videoWidth === 1920 &&
        v.currentSrc.endsWith('/' + file + h + '.mp4') && Math.abs(v.currentTime - number / 30) < .025
    }, [height, n, filmName])
    await page.goto(home + '?sidehit')
    await frame(40, 0, 'Rivet')
    await click('switches', 'Approach')
    await frame(40, 23, 'Rivet')
    await click('switches', 'Hit')
    await frame(40, 24, 'Rivet')
    await click('heights', '150 m')
    await frame(150, 24, 'Rivet')
    await click('switches', 'Landing')
    await frame(150, 42, 'Rivet')
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/PassageOn150.webp'))
    assert.equal(await page.locator('#matchView').textContent(), 'Watch side hit · 4 s')
    await page.locator('#matchView').click()
    await click('switches', 'Rest')
    await frame(150, 91, 'Rivet')
    await page.goto(home + '?bursts')
    await frame(40, 0, 'Strata')
    await click('switches', 'Bank')
    await frame(40, 14, 'Strata')
    await click('heights', '150 m')
    await frame(150, 14, 'Strata')
    await click('switches', 'Settled')
    await frame(150, 108, 'Strata')
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/PassageOn150.webp'))
    await page.locator('#earlierClips').selectOption('Ground bursts')
    await click('switches', 'Field')
    await frame(40, 26, 'Strata')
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
    await click('gameClips', 'Hedges')
    const tabs = await page.locator('#gameClips button').evaluateAll(buttons => buttons.map(button => {
      const r = button.getBoundingClientRect()
      return r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= innerWidth &&
        button.scrollWidth <= button.clientWidth && document.documentElement.scrollWidth <= innerWidth
    }))
    assert.equal(tabs.length, 5)
    assert.ok(tabs.every(Boolean))
    for (const h of [150, 40]) {
      await click('heights', h + ' m')
      for (const key of ['Original', 'Standing', 'Cut']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const image = document.querySelector('#gamePhoto img')
          return image.currentSrc.endsWith(name) && image.complete && image.naturalWidth === 1920 &&
            image.getBoundingClientRect().width > 0 && image.parentElement.href === image.currentSrc
        }, '/Wattle' + key + h + '.webp')
      }
    }
    await click('gameClips', 'Houses')
    for (const kind of ['House', 'Farm']) {
      if (kind === 'Farm') await page.locator('#matchView').click()
      for (const h of [150, 40]) {
        await click('heights', h + ' m')
        const states = {'Roof hit': 'Hit', Boxes: 'Boxes', Intact: 'Intact', 'South down': 'South', 'North down': 'North'}
        for (const [key, suffix] of Object.entries(states)) {
          await click('treeState', key)
          await page.waitForFunction(name => {
            const image = document.querySelector('#gamePhoto img')
            return image.currentSrc.endsWith(name) && image.complete && image.naturalWidth === 1920 &&
              image.getBoundingClientRect().width > 0 && image.parentElement.href === image.currentSrc
          }, (suffix === 'Hit' || suffix === 'Boxes' ? '/Spall' : '/Course') + kind + suffix + h + '.webp')
        }
      }
    }
    await page.locator('#matchView').click()
    assert.equal(await page.locator('#matchView').textContent(), 'View farmhouse')
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.locator('#earlierClips').selectOption('House fire')
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('battle-34332769d8875fa3.png'))
    await page.locator('#earlierClips').selectOption('Door hits')
    assert.ok(await page.locator('#doorPair').isVisible())
    await page.locator('#earlierClips').selectOption('Tank fittings')
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/PannierFitted40.webp'))
    await page.locator('#earlierClips').selectOption('Tracks and fallow')
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/Fallow40.webp'))
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const [key, prefix] of [['Original', 'SiltBefore'], ['Wet tracks', 'SiltAfter'], ['Fallow', 'Fallow']]) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/' + prefix + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/PassageOn150.webp'))
    await click('gameClips', 'West lane')
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const state of ['Off', 'On']) {
        await click('treeState', 'Tracks ' + state.toLowerCase())
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/Passage' + state + h + '.webp')
      }
    }
    await page.locator('#earlierClips').selectOption('Parked tank')
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const state of ['Before', 'After']) {
        await click('treeState', state)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/Alloy' + state + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/GunNow150.webp'))
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const label of ['Now', 'Before', 'Return fire', 'Gun down']) {
        await click('treeState', label)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/Gun' + label.replaceAll(' ', '') + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const [label, stem] of [['Before', 'AlderAcross'], ['Fields', 'TillWorked'], ['Tank pass', 'TillDrive']]) {
        await click('treeState', label)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/' + stem + h + '.webp')
      }
    }
    const drive = page.locator('#matchView')
    assert.equal(await drive.innerText(), 'Watch drive · 5 s')
    await drive.click()
    await page.waitForFunction(() => {
      const v = document.querySelector('#gamePlayback')
      return !v.hidden && !v.paused && v.currentTime > .1 && v.currentSrc.endsWith('/RideBank.mp4') &&
        v.videoWidth === 1920 && Math.abs(v.duration - 5.05) < .03 && document.documentElement.scrollWidth <= innerWidth
    })
    assert.equal(await drive.innerText(), 'Back to fields')
    await drive.click()
    await page.waitForFunction(() => {
      const v = document.querySelector('#gamePlayback')
      const i = document.querySelector('#gamePhoto img')
      return v.hidden && !v.hasAttribute('src') && i.currentSrc.endsWith('/TillDrive150.webp') && i.clientWidth > 0
    })
    await page.locator('#earlierClips').selectOption('Foliage')
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/AlderAcross40.webp'))
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const key of ['Before', 'Leaves', 'Across']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/' + (key === 'Before' ? 'PannierFitted' : 'Alder' + key) + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/PannierFitted150.webp'))
    for (const h of [150, 40]) {
      await click('heights', h + ' m')
      for (const key of ['Before', 'Fitted', 'Hit']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/' + (key === 'Before' ? 'ReedAfter' : 'Pannier' + key) + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
    for (const height of [40, 150]) {
      await click('heights', height + ' m')
      for (const key of ['Before', 'Growth', 'After']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const img = document.querySelector('#gamePhoto img')
          return img.currentSrc.endsWith(name) && img.complete && img.naturalWidth === 1920 &&
            img.parentElement.href === img.currentSrc && document.documentElement.scrollWidth <= innerWidth
        }, '/' + (key === 'Before' ? 'TreadAfter' : 'Reed' + key) + height + '.webp')
      }
    }
    await page.locator('#matchView').click()
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const key of ['Before', 'After']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const image = document.querySelector('#gamePhoto img')
          return image.currentSrc.endsWith(name) && image.complete && image.naturalWidth === 1920 &&
            image.getBoundingClientRect().width > 0 && image.parentElement.href === image.currentSrc
        }, '/Tread' + key + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
    for (const h of [40, 150]) {
      await click('heights', h + ' m')
      for (const key of ['Original', 'Revised']) {
        await click('treeState', key)
        await page.waitForFunction(name => {
          const image = document.querySelector('#gamePhoto img')
          return image.currentSrc.endsWith(name) && image.complete && image.naturalWidth === 1920 &&
            image.getBoundingClientRect().width > 0 && image.parentElement.href === image.currentSrc
        }, '/Furrow' + key + h + '.webp')
      }
    }
    await page.locator('#matchView').click()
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
    await page.locator('#matchView').click()
    await page.waitForFunction(() => document.querySelector('#gamePhoto img').currentSrc.endsWith('/FurrowRevised150.webp'))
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
    const latest = 'PassageOn40.webp'
    for (const h of [40, 150]) await check(browser, 'Rivet' + h + '.mp4', '?sidehit', latest)
    for (const state of ['Off', 'On']) {
      for (const h of [40, 150]) await check(browser, 'Passage' + state + h + '.webp', '', 'AlloyAfter40.webp')
    }
    for (const state of ['Before', 'After']) {
      for (const h of [40, 150]) await check(browser, ['Passage', 'Alloy' + state + h + '.webp'], '', 'GunNow40.webp')
    }
    for (const h of [40, 150]) await check(browser, 'Strata' + h + '.mp4', '?bursts', latest)
    await check(browser, '', '?fallow', 'Fallow40.webp')
    for (const h of [40, 150]) await check(browser, 'Fallow' + h + '.webp', '?fallow', 'SiltAfter40.webp')
    await check(browser, 'SiltAfter150.webp', '?fallow', latest)
    await check(browser, '', '?ruts', 'SiltAfter40.webp')
    for (const key of ['Before', 'After']) {
      for (const h of [40, 150]) await check(browser, 'Silt' + key + h + '.webp', '?ruts', latest)
    }
    for (const key of ['Before', 'Now', 'Returnfire', 'Gundown']) {
      for (const h of [40, 150]) await check(browser, 'Gun' + key + h + '.webp', '', 'TillDrive40.webp')
    }
    await check(browser, 'Gun', '', 'TillDrive40.webp')
    const leaves = 'AlderAcross40.webp'
    const kit = 'PannierFitted40.webp'
    const planting = 'ReedAfter40.webp'
    const tread = 'TreadAfter40.webp'
    const crops = 'FurrowRevised150.webp'
    const hedges = 'WattleStanding40.webp'
    const house = 'SpallHouseHit40.webp'
    await check(browser, 'SpallFarmBoxes150.webp', '?houses', 'CourseHouseSouth40.webp')
    await check(browser, '', '', latest)
    await check(browser, '', '?leaves', leaves)
    await check(browser, 'Alder', '?leaves', kit)
    for (const key of ['Worked', 'Drive']) {
      for (const h of [40, 150]) await check(browser, 'Till' + key + h + '.webp', '', leaves)
    }
    await check(browser, '', '?kit', kit)
    await check(browser, 'Pannier', '?kit', planting)
    for (const key of ['Leaves', 'Across']) {
      for (const h of [40, 150]) await check(browser, 'Alder' + key + h + '.webp', '', kit)
    }
    await check(browser, '', '?verge', planting)
    for (const key of ['Fitted', 'Hit']) {
      for (const h of [40, 150]) await check(browser, 'Pannier' + key + h + '.webp', '', planting)
    }
    await check(browser, '', '?treads', tread)
    await check(browser, 'Reed', '?verge', tread)
    await check(browser, 'Reed', '?ruts', tread)
    await check(browser, 'Tread', '?ruts', crops)
    for (const key of ['Growth', 'After']) {
      for (const h of [40, 150]) await check(browser, 'Reed' + key + h + '.webp', '', tread)
    }
    await check(browser, '', '?fields', crops)
    await check(browser, 'Tread', '', crops)
    await check(browser, 'Tread', '?treads', crops)
    await check(browser, 'Tread', '?verge', crops)
    for (const key of ['Before', 'After']) {
      for (const h of [40, 150]) await check(browser, 'Tread' + key + h + '.webp', '', crops)
    }
    await check(browser, '', '?hedges', hedges)
    await check(browser, 'Furrow', '', latest)
    await check(browser, ['Tread', 'Furrow'], '', hedges)
    for (const key of ['Original', 'Revised']) {
      for (const h of [40, 150]) await check(browser, ['Tread', 'Furrow' + key + h + '.webp'], '', hedges)
    }
    await check(browser, '', '?houses', house)
    await check(browser, ['Tread', 'Furrow', 'WattleCut150.webp'], '', house)
    await check(browser, ['Tread', 'Furrow', 'Wattle', 'CourseFarmNorth150.webp'], '', field)
    await check(browser, ['Tread', 'Furrow', 'Wattle', 'Course'], '', field)
    await check(browser, '', '?trees', field)
    await check(browser, '', '?battle', 'battle-761e7b9203d99b54.png')
    await check(browser, '', '?smoke', smoke)
    await check(browser, 'MarlFallen150.webp', '', latest)
    await check(browser, 'Marl', '', latest)
    await check(browser, 'Coal', '', latest)
    await check(browser, ['Tread', 'Furrow', 'Wattle', 'Course', 'MarlFallen150.webp'], '', smoke)
    await check(browser, ['Tread', 'Furrow', 'Wattle', 'Course', 'Marl'], '', smoke)
    await check(browser, ['Tread', 'Furrow', 'Wattle', 'Course', 'Coal'], '', field)
    for (const width of [375, 1440]) await film(browser, width)
  } finally {
    await browser.close()
  }
}

run().then(() => console.log('Tread, hedge, house, field, smoke and tank film routes OK')).catch(error => {
  console.error(error)
  process.exitCode = 1
})
