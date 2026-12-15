import { chromium } from 'playwright-core'
import { readFileSync } from 'node:fs'
import { X509Certificate, createHash } from 'node:crypto'
import assert from 'node:assert/strict'

const [password, certificate, revision, staged] = JSON.parse(readFileSync(0, 'utf8'))
const key = new X509Certificate(certificate).publicKey.export({type:'spki', format:'der'})
const pin = createHash('sha256').update(key).digest('base64')
const browser = await chromium.launch({
  args: ['--ignore-certificate-errors-spki-list=' + pin],
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
})
try {
  const page = await browser.newPage({viewport:{width:1440,height:960}})
  const origin = 'https://127.0.0.1:18444'
  await page.route('**/*', r => new URL(r.request().url()).origin === origin ? r.continue() : r.abort())
  await page.goto(origin)
  assert.equal(await page.locator('meta[name=revision]').getAttribute('content'),revision)
  const status = path => page.evaluate(async url => (await fetch(url)).status,path)
  assert.equal(await status('/v1/investigations'),401)
  await page.getByLabel('Owner password').fill(password)
  await page.getByRole('button',{name:'Sign in'}).press('Enter')
  await page.getByRole('heading',{name:/lost free delivery/i}).waitFor({timeout:7000})
  assert.equal(await page.getByRole('button',{name:/New investigation|Review finding|Synthetic intake/}).count(),0)
  await page.getByText(revision.slice(0,12),{exact:true}).first().waitFor()
  const branch = staged ? 'Git branch staging' : 'Branch unavailable'
  assert.ok((await page.locator('body').innerText()).includes(branch))
  await page.getByText(/Shipping requirement 7 · version 1/).first().waitFor()
  assert.match(await page.locator('.diff').innerText(), /fixtures\/demo\/base.py/)
  assert.match(await page.locator('.diff').innerText(), /fixtures\/demo\/head.py/)
  assert.equal(await page.locator('.removed code').textContent(),'    return cents >= 5000')
  assert.equal(await page.locator('.added code').textContent(),'    return cents > 5000')
  await page.locator('.provenance > summary').click()
  assert.match(await page.locator('.provenance').innerText(), /Failed.*lines 1, 2/i)
  assert.doesNotMatch(await page.locator('body').innerText(), /[a-f0-9]{64}/)
  await page.locator('.provenance').screenshot({path:'reports/test-details.png'})
  await page.locator('.provenance details summary').click()
  assert.match(await page.locator('.provenance').innerText(), /[a-f0-9]{64}/)
  await page.locator('.provenance details summary').click()
  await page.locator('.provenance > summary').click()
  const report = await page.getByRole('link',{name:/Report JSON/}).getAttribute('href')
  assert.match(report,/^\/v1\/investigations\/[a-f0-9-]+\/artifacts\/report$/)
  assert.deepEqual(await page.evaluate(async url => (await (await fetch(url)).json()).violations_cents,report),[5000])
  await page.getByRole('heading',{name:/lost free delivery/i}).evaluate(el => el.closest('main').scrollTop = 0)
  await page.screenshot({path:'reports/preview.png'})
  for (const width of [768, 320]) {
    await page.setViewportSize({width, height:800})
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    assert.ok((await page.locator('body').innerText()).includes(branch))
  }
  await page.setViewportSize({width:1440, height:960})
  await page.getByRole('button',{name:'$50.00',exact:true}).press('Enter')
  await page.getByRole('dialog').getByText(/delivery charged/i).first().waitFor()
  await page.keyboard.press('Escape')
  await page.getByRole('button',{name:'Sign out'}).click()
  await page.getByLabel('Owner password').waitFor()
  assert.equal(await status(report),401)
  console.log('PASS Windows Edge, anonymous denial, revision, R7, $50, artifact and revocation',revision)
} finally {
  await browser.close()
}
