// Capture real product screenshots of the running app for the README.
// Puppeteer is not a project dependency (keeps `npm install` lean). To
// regenerate screenshots:
//   npm i -D puppeteer && node scripts/shoot.mjs
// (API on :8001 and web on :5174 must be running and seeded.)
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'
import puppeteer from 'puppeteer'

const __dirname = dirname(fileURLToPath(import.meta.url))
const OUT = resolve(__dirname, '../../docs/screenshots')
mkdirSync(OUT, { recursive: true })

const WEB = 'http://localhost:5174'
const API = 'http://localhost:8001'

const shots = [
  { path: '/', name: 'dashboard', theme: 'light' },
  { path: '/', name: 'dashboard-dark', theme: 'dark' },
  { path: '/goals', name: 'goals', theme: 'light' },
  { path: '/expenses', name: 'expenses', theme: 'light' },
  { path: '/investments', name: 'investments', theme: 'dark' },
  { path: '/invoices', name: 'invoices', theme: 'light' },
  { path: '/loans', name: 'loans', theme: 'light' },
  { path: '/insights', name: 'insights', theme: 'light' },
]

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await puppeteer.launch({ headless: 'new', args: ['--no-sandbox'] })
const page = await browser.newPage()
await page.setViewport({ width: 1440, height: 960, deviceScaleFactor: 2 })

// get a token from the API and prime localStorage
const res = await fetch(`${API}/api/v1/auth/login`, {
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({ email: 'demo@finsight360.in', password: 'demo1234' }),
})
const { access_token, refresh_token } = await res.json()
if (!access_token) throw new Error('login failed — is the API seeded?')

await page.goto(`${WEB}/login`, { waitUntil: 'networkidle2' })
await page.evaluate((a, r) => {
  localStorage.setItem('fs360.access', a)
  localStorage.setItem('fs360.refresh', r)
}, access_token, refresh_token)

for (const shot of shots) {
  await page.evaluate((theme) => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('fs360.theme', theme)
  }, shot.theme)
  await page.goto(`${WEB}${shot.path}`, { waitUntil: 'networkidle2' })
  await sleep(1400) // let charts/animations settle
  await page.screenshot({ path: `${OUT}/${shot.name}.png` })
  console.log(`✓ ${shot.name}.png`)
}

// login page (no auth) — light
await page.evaluate(() => { localStorage.clear(); document.documentElement.classList.remove('dark') })
await page.goto(`${WEB}/login`, { waitUntil: 'networkidle2' })
await sleep(800)
await page.screenshot({ path: `${OUT}/login.png` })
console.log('✓ login.png')

await browser.close()
console.log('done ->', OUT)
