// Real HTTPS, local worker and scoped PostgreSQL. Never record credentials or cookies.
import { chromium } from 'playwright-core'
import { readFileSync } from 'node:fs'
import { X509Certificate, createHash } from 'node:crypto'
import assert from 'node:assert/strict'

const origin = 'https://127.0.0.1:18443'
const [password, certificate] = JSON.parse(readFileSync(0, 'utf8'))
const key = new X509Certificate(certificate).publicKey.export({type:'spki', format:'der'})
const pin = createHash('sha256').update(key).digest('base64')
const browser = await chromium.launch({
  args: ['--ignore-certificate-errors-spki-list=' + pin],
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
})
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } })
  const errors = []
  page.on('pageerror', err => errors.push(err.name))
  await page.route('**/*', route => new URL(route.request().url()).origin === origin
    ? route.continue() : route.abort())
  const button = name => page.getByRole('button', { name, exact: true }).first()
  const visible = (pattern, timeout = 8000) => page.getByText(pattern).first().waitFor({ timeout })
  async function start() {
    const before = page.url()
    await button('New investigation').click()
    await button('Start investigation').click()
    await page.waitForURL(url => url.href !== before && url.hash.startsWith('#run='))
  }
  await page.goto(origin)
  const status = path => page.evaluate(async url => (await fetch(url)).status, path)
  assert.equal(await status('/v1/investigations'), 401)
  await page.getByLabel('Owner password').fill(password)
  await button('Sign in').press('Enter')
  await visible(/The shipping tests reached their time limit before finishing/i)
  console.log('PASS anonymous denial, keyboard login and partial control')
  await button('Synthetic intake').click()
  await button('Fetch fixture PR').click()
  await visible(/Intake receipt recorded/i)
  await page.locator('.intake-receipt summary').click()
  const receipt = await page.locator('.intake-receipt code').allTextContents()
  assert.deepEqual(receipt.slice(1), ['1'.repeat(40),'2'.repeat(40)])
  const reconciled = page.waitForResponse(r => r.url() === origin + '/v1/intake/reconcile')
  await button('Reconcile fixture PR').click()
  assert.equal((await (await reconciled).json()).id,receipt[0])
  await visible(/Intake receipt recorded/i)
  await page.keyboard.press('Escape')
  await start()
  await visible(/Verified defect/i, 100000)
  const first = page.url()
  const evidence = await page.evaluate(async url => (await fetch(url)).json(),
    '/v1/investigations/' + first.split('#run=')[1] + '/artifacts/report')
  assert.deepEqual(evidence.violations_cents, [5000])
  assert.deepEqual(evidence.base.map(row => row[1]), [true, true])
  assert.deepEqual(evidence.head.map(row => row[1]), [false, false])
  await button('Review finding').press('Enter')
  const reason = '<img src=x onerror=alert(1)>'
  await page.getByLabel('Reason').fill(reason)
  await button('Save decision').click()
  await page.getByRole('dialog').waitFor({state:'hidden'})
  await page.locator('.activity-row').getByText(reason, {exact:true}).waitFor()
  await button('View trace').click()
  await page.getByRole('dialog').getByText(/completed/i).first().waitFor()
  await page.keyboard.press('Escape')
  await page.getByRole('dialog').waitFor({state:'hidden'})
  assert.equal(await button('View trace').evaluate(el => document.activeElement === el),true)
  assert.equal(await page.locator('img[src=x]').count(), 0)
  console.log('PASS paired evidence, local decision and escaped markup')
  await page.screenshot({path:'reports/workspace.png'})
  for (const width of [768, 320]) {
    await page.setViewportSize({width, height: 800})
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await page.screenshot({path:'reports/narrow.png'})
  await page.setViewportSize({width:1440,height:960})
  await start()
  await button('Cancel investigation').click()
  await page.getByRole('dialog').getByRole('button',{name:/cancel investigation|confirm cancel/i}).click()
  await visible(/cancelled/i)
  await page.goto(first)
  await visible(/historical evidence|stale|superseded|newer replay/i)
  assert.equal(await page.getByRole('button',{name:'Review finding',disabled:false}).count(),0)
  assert.deepEqual(errors, [])
  console.log('PASS narrow reflow, cancellation and stale review guard')
} finally {
  await browser.close()
}
