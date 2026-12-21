#!/usr/bin/env node
// Preview of a page on three phones and a computer: one screenshot per device, taken by
// Playwright Chromium (the project's `@playwright/test`, or `playwright` installed in the user
// cache without touching the project), so that Claude "sees" a page or a dialog the way users do.
//
// Usage, from the frontend directory:
//   node <this script> <path or URL>... [--sweep] [--account member] [--wait-for '[role=dialog]']
//                      [--output directory] [--name prefix] [--full-page]
// (The French options of kiln 0.3 are still accepted: --compte, --attendre, --sortie, --nom,
// --pleine-page.)
//
// Reads `.playwright/config` (key=value) and `.playwright/token` at the root of the repo:
//   url=http://localhost:3000        base of relative paths
//   login_<account>=username         account of --account <account> (--account default: login=)
//   login_path=/auth/portal          login page (default); login_next=next: parameter that
//                                    returns to the target page after login
//   username_field / password_field: selectors of the fields (defaults: autocomplete)
//   locale=fr-FR                     browser language (default: the machine's)
//   ready=html[data-hydrated]        element set when the app has taken over (hydration);
//                                    without it, a form submitted too early sends a native GET
// Screenshots go to `.playwright/captures/preview/` by default.
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'

// Chosen devices: the best-selling ranges worldwide and the most common screen widths. Presets
// come from Playwright; all run in Chromium (WebKit is not installed): the layout is checked,
// not Safari's engine.
const PHONES = [
  { name: 'iphone-16', preset: 'iPhone 16' },                 // 393 px, iPhone range
  { name: 'galaxy-a55', preset: 'Galaxy A55' },               // Samsung A series
  { name: 'galaxy-s24', preset: 'Galaxy S24' }                // 360 px, most common mobile width
]
const DEVICES = [
  ...PHONES,
  { name: 'desktop', viewport: { width: 1920, height: 1080 } } // most common desktop resolution
]
const SWEEP_DEVICES = [
  ...PHONES,
  { name: '820x1180', viewport: { width: 820, height: 1180 } },
  { name: '1440x900', viewport: { width: 1440, height: 900 } },
  { name: '1920x1080', viewport: { width: 1920, height: 1080 } },
  { name: '2560x1440', viewport: { width: 2560, height: 1440 } },
  { name: '3840x2160', viewport: { width: 3840, height: 2160 } }
]
const RENDER_DELAY_MS = 1500
const WAIT_TIMEOUT_MS = 15000
const OPTION_ALIASES = {
  '--compte': '--account',
  '--attendre': '--wait-for',
  '--sortie': '--output',
  '--nom': '--name',
  '--pleine-page': '--full-page'
}
// Config keys of kiln 0.3, still read.
const CONFIG_ALIASES = {
  login_suivant: 'login_next',
  champ_identifiant: 'username_field',
  champ_mot_de_passe: 'password_field',
  pret: 'ready'
}

function readArguments(argv) {
  const options = {
    targets: [],
    account: null,
    waitFor: null,
    output: null,
    name: 'preview',
    fullPage: false,
    sweep: false
  }
  for (let index = 0; index < argv.length; index += 1) {
    const argument = OPTION_ALIASES[argv[index]] ?? argv[index]
    if (argument === '--account') options.account = argv[++index]
    else if (argument === '--wait-for') options.waitFor = argv[++index]
    else if (argument === '--output') options.output = argv[++index]
    else if (argument === '--name') options.name = argv[++index]
    else if (argument === '--full-page') options.fullPage = true
    else if (argument === '--sweep') options.sweep = true
    else options.targets.push(argument)
  }
  if (options.targets.length === 0) throw new Error('Missing path or URL of the page.')
  return options
}

function repoRoot(start) {
  let directory = resolve(start)
  while (!existsSync(join(directory, '.git'))) {
    const parent = resolve(directory, '..')
    if (parent === directory) return resolve(start)
    directory = parent
  }
  return directory
}

function gitDirOf(root) {
  const dotGit = join(root, '.git')
  if (!existsSync(dotGit)) return null
  if (statSync(dotGit).isDirectory()) return dotGit
  const match = readFileSync(dotGit, 'utf8').match(/^gitdir:\s*(.+)$/m)
  return match ? resolve(root, match[1].trim()) : null
}

function isAlive(pid) {
  if (typeof pid !== 'number') return false
  try {
    process.kill(pid, 0)
  } catch (error) {
    return error.code === 'EPERM'
  }
  try {
    const stat = readFileSync(`/proc/${pid}/stat`, 'utf8')
    const state = stat.slice(stat.lastIndexOf(')') + 1).trim().split(/\s+/)[0]
    return state !== 'Z'
  } catch {
    return true
  }
}

const FRONT_LABELS = ['nuxt', 'next', 'astro', 'vite-react', 'tauri', 'streamlit', 'dash', 'data', 'dev']
const BACK_LABELS = new Set(['django', 'fastapi'])

function worktreeDevServer(root) {
  const gitDir = gitDirOf(root)
  if (!gitDir) return null
  const devDir = join(gitDir, 'ion-repo-dev')
  if (!existsSync(devDir)) return null
  const entries = []
  for (const name of readdirSync(devDir).sort()) {
    if (!name.endsWith('.json')) continue
    try {
      const record = JSON.parse(readFileSync(join(devDir, name), 'utf8'))
      if (typeof record.port === 'number' && typeof record.pid === 'number') {
        entries.push({ label: name.slice(0, -5), pid: record.pid, port: record.port })
      }
    } catch { /* ignore unreadable or invalid state file */ }
  }
  if (entries.length === 0) return null
  for (const preferred of FRONT_LABELS) {
    const match = entries.find((entry) => entry.label === preferred)
    if (match) return match
  }
  return entries.find((entry) => !BACK_LABELS.has(entry.label)) ?? entries[0]
}

function isLocalUrl(url) {
  try {
    const { hostname } = new URL(url)
    return hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '::1' || hostname === '[::1]'
  } catch {
    return false
  }
}

function resolveBase(config, server) {
  const base = config.url ?? 'http://localhost:3000'
  if (!server || !isLocalUrl(base)) return base
  if (!isAlive(server.pid)) {
    throw new Error(`dev server (${server.label}, pid ${server.pid}) stopped — run 'ion repo dev' check 'ion repo dev logs ${server.label}', or 'ion repo dev stop' to forget it`)
  }
  const url = new URL(base)
  url.port = String(server.port)
  return url.href
}

function readConfig(root) {
  const file = join(root, '.playwright', 'config')
  const config = {}
  if (!existsSync(file)) return config
  for (const line of readFileSync(file, 'utf8').split('\n')) {
    const clean = line.trim()
    if (!clean || clean.startsWith('#') || !clean.includes('=')) continue
    const position = clean.indexOf('=')
    const key = clean.slice(0, position).trim()
    config[CONFIG_ALIASES[key] ?? key] = clean.slice(position + 1).trim()
  }
  return config
}

// A secret of the repo: its file, else Bitwarden through the machine's `secrets get` command.
function readSecret(root, relativePath) {
  const file = join(root, relativePath)
  if (existsSync(file)) return readFileSync(file, 'utf8').trim()
  try {
    return execFileSync('secrets', ['get', relativePath], { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim()
  } catch (error) {
    throw new Error(`No ${relativePath}, nor in Bitwarden (${error.message.split('\n')[0]}).`)
  }
}

// Login through the login page, with the target page as return parameter (`next`): we land
// there logged in without reloading, so the session the app keeps in memory stays valid.
async function logIn(page, config, root, account, target) {
  const key = account === 'default' || account === 'defaut' ? 'login' : `login_${account}`
  const username = config[key]
  if (!username) throw new Error(`No ${key}= in .playwright/config.`)
  const password = readSecret(root, '.playwright/token')
  const portal = config.login_path ?? '/auth/portal'
  const address = new URL(portal, target.origin)
  address.searchParams.set(config.login_next ?? 'next', target.pathname + target.search)
  await page.goto(address.href, { waitUntil: 'load' })
  await waitUntilReady(page, config)
  await page.locator(config.username_field ?? 'input[autocomplete=username]').first().fill(username)
  const field = page.locator(config.password_field ?? 'input[autocomplete=current-password]').first()
  await field.fill(password)
  await field.press('Enter')
  await page.waitForURL(url => !url.pathname.startsWith(portal), { timeout: WAIT_TIMEOUT_MS })
}

async function waitUntilReady(page, config) {
  if (config.ready) await page.locator(config.ready).waitFor({ state: 'attached', timeout: WAIT_TIMEOUT_MS })
}

// A single page, which takes the shape of each device in turn (size, density, touch, mobile
// browser): one login per run, and a dialog opened once is captured on all four. Limit: what
// the server renders according to the browser stays that of the first load; the layout
// follows each screen.
async function emulate(session, devices, device, defaultAgent) {
  const profile = device.preset ? devices[device.preset] : { viewport: device.viewport, deviceScaleFactor: 1 }
  await session.send('Emulation.setDeviceMetricsOverride', {
    width: profile.viewport.width,
    height: profile.viewport.height,
    deviceScaleFactor: profile.deviceScaleFactor ?? 1,
    mobile: Boolean(profile.isMobile)
  })
  await session.send('Emulation.setTouchEmulationEnabled', { enabled: Boolean(profile.hasTouch) })
  await session.send('Emulation.setUserAgentOverride', { userAgent: profile.userAgent ?? defaultAgent })
}

function routeSlug(target) {
  let pathname = target
  try {
    if (target.includes('://')) pathname = new URL(target).pathname
  } catch { /* keep raw target */ }
  const clean = pathname
    .split('?')[0]
    .split('#')[0]
    .replace(/^\/+|\/+$/g, '')
    .replace(/[^a-zA-Z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
  return clean || 'home'
}

function screenshotPath(output, options, target, device) {
  const prefix = options.targets.length > 1 ? `${options.name}-${routeSlug(target)}` : options.name
  return join(output, `${prefix}-${device.name}.png`)
}

function measureLayout() {
  const vw = window.innerWidth
  const overflowPx = Math.max(0, Math.round(document.documentElement.scrollWidth - vw))
  const overflow = overflowPx > 0

  const isHidden = (el) => {
    const style = window.getComputedStyle(el)
    if (style.display === 'none' || style.visibility === 'hidden') return true
    const rect = el.getBoundingClientRect()
    return rect.width === 0 && rect.height === 0
  }

  const isClippedByAncestor = (el) => {
    let parent = el.parentElement
    while (parent && parent !== document.documentElement) {
      const ox = window.getComputedStyle(parent).overflowX
      if (ox === 'hidden' || ox === 'clip' || ox === 'auto' || ox === 'scroll') {
        const prect = parent.getBoundingClientRect()
        if (prect.right <= vw + 0.5 && prect.left >= -0.5) return true
      }
      parent = parent.parentElement
    }
    return false
  }

  const describe = (el, rect) => {
    let label = el.tagName.toLowerCase()
    if (el.id) label += `#${el.id}`
    const classes = typeof el.className === 'string'
      ? el.className.trim().split(/\s+/).filter(Boolean).slice(0, 3)
      : []
    if (classes.length > 0) label += `.${classes.join('.')}`
    const delta = Math.max(Math.round(rect.right - vw), Math.round(-rect.left))
    return delta > 0 ? `${label} (+${delta}px)` : label
  }

  const raw = []
  if (document.body) {
    for (const el of document.body.querySelectorAll('*')) {
      if (isHidden(el) || isClippedByAncestor(el)) continue
      const rect = el.getBoundingClientRect()
      if (rect.right > vw + 0.5 || rect.left < -0.5) raw.push({ el, rect })
    }
  }

  // Keep the deepest offending elements so a stretched parent does not hide the culprit.
  const elements = []
  for (const item of raw) {
    const hasOffendingChild = raw.some((other) => other.el !== item.el && item.el.contains(other.el))
    if (!hasOffendingChild) {
      elements.push(describe(item.el, item.rect))
      if (elements.length >= 5) break
    }
  }

  return { overflow, overflowPx, elements }
}

async function capture(page, session, devices, device, options, target, output, defaultAgent, consoleErrors) {
  await emulate(session, devices, device, defaultAgent)
  await page.waitForTimeout(RENDER_DELAY_MS)
  const layout = await page.evaluate(measureLayout)
  const file = screenshotPath(output, options, target, device)
  await page.screenshot({ path: file, fullPage: options.fullPage })
  const errors = [...new Set(consoleErrors)]
  consoleErrors.length = 0
  return { file, ...layout, consoleErrors: errors }
}

function formatDetails(result) {
  const parts = []
  if (result.overflow) parts.push(`HORIZONTAL OVERFLOW (+${result.overflowPx}px)`)
  if (result.elements.length > 0) parts.push(`elements: ${result.elements.join(', ')}`)
  if (result.consoleErrors.length > 0) parts.push(`console: ${result.consoleErrors.join(' | ')}`)
  return parts.join(' ; ')
}

// The Chromium expected by the loaded Playwright version installs on first run (a few
// seconds afterwards): a new machine or a Playwright upgrade has nothing to do.
async function launchChromium(chromium, binDir) {
  try {
    return await chromium.launch()
  } catch (error) {
    if (!String(error.message).includes('Executable doesn')) throw error
    const cli = binDir ? join(binDir, 'playwright') : null
    if (cli && existsSync(cli)) {
      execFileSync(cli, ['install', 'chromium'], { stdio: 'ignore' })
    } else {
      execFileSync('npx', ['playwright', 'install', 'chromium'], { stdio: 'ignore' })
    }
    return chromium.launch()
  }
}

function playwrightCacheDir() {
  if (process.env.ION_PLAYWRIGHT_CACHE) return resolve(process.env.ION_PLAYWRIGHT_CACHE)
  const base = process.env.XDG_CACHE_HOME || join(homedir(), '.cache')
  return join(base, 'ion-repo', 'playwright')
}

function loadPlaywright() {
  try {
    const playwright = createRequire(join(process.cwd(), 'package.json'))('@playwright/test')
    return { playwright, binDir: join(process.cwd(), 'node_modules', '.bin') }
  } catch (error) {
    if (error.code !== 'MODULE_NOT_FOUND') throw error
  }

  const cacheDir = playwrightCacheDir()
  mkdirSync(cacheDir, { recursive: true })
  const cachePkg = join(cacheDir, 'package.json')
  if (!existsSync(cachePkg)) writeFileSync(cachePkg, '{"private":true}\n')

  try {
    const playwright = createRequire(cachePkg)('playwright')
    return { playwright, binDir: join(cacheDir, 'node_modules', '.bin') }
  } catch (error) {
    if (error.code !== 'MODULE_NOT_FOUND') throw error
  }

  execFileSync(
    'npm',
    ['install', '--prefix', cacheDir, '--no-save', '--no-package-lock', '--no-audit', '--no-fund', '--silent', 'playwright'],
    { stdio: 'inherit' }
  )
  const playwright = createRequire(cachePkg)('playwright')
  return { playwright, binDir: join(cacheDir, 'node_modules', '.bin') }
}

async function main() {
  const options = readArguments(process.argv.slice(2))
  const root = repoRoot(process.cwd())
  const config = readConfig(root)
  const server = worktreeDevServer(root)
  const base = resolveBase(config, server)
  const { playwright: { chromium, devices }, binDir } = loadPlaywright()
  const output = resolve(options.output ?? join(root, '.playwright', 'captures', 'preview'))
  mkdirSync(output, { recursive: true })
  const devicesList = options.sweep ? SWEEP_DEVICES : DEVICES
  const filterFaults = options.sweep || options.targets.length > 1
  let faultCount = 0
  const browser = await launchChromium(chromium, binDir)
  try {
    // No size imposed by Playwright: the emulation of each device gives it.
    const context = await browser.newContext({ locale: config.locale ?? Intl.DateTimeFormat().resolvedOptions().locale, viewport: null })
    const page = await context.newPage()
    const session = await context.newCDPSession(page)
    const consoleErrors = []
    page.on('console', (message) => {
      if (message.type() === 'error') consoleErrors.push(message.text())
    })
    page.on('pageerror', (error) => {
      consoleErrors.push(error.message)
    })

    for (let index = 0; index < options.targets.length; index += 1) {
      const route = options.targets[index]
      const url = new URL(route, base).href
      const target = new URL(url)
      consoleErrors.length = 0
      try {
        if (index === 0 && options.account !== null) await logIn(page, config, root, options.account, target)
        else await page.goto(url, { waitUntil: 'load', timeout: WAIT_TIMEOUT_MS * 2 })
        await waitUntilReady(page, config)
        if (options.waitFor) await page.locator(options.waitFor).first().waitFor({ timeout: WAIT_TIMEOUT_MS })
      } catch (error) {
        const message = String(error.message)
        if (message.includes('ERR_CONNECTION_REFUSED') || message.includes('ECONNREFUSED')) {
          const current = worktreeDevServer(root)
          if (current && !isAlive(current.pid)) {
            throw new Error(`dev server (${current.label}, pid ${current.pid}) stopped during capture — check 'ion repo dev logs ${current.label}'`)
          }
          throw new Error(`server at ${base} refused connection (is it running? Try 'ion repo dev')`)
        }
        throw error
      }
      const defaultAgent = await page.evaluate(() => navigator.userAgent)
      for (const device of devicesList) {
        const result = await capture(page, session, devices, device, options, route, output, defaultAgent, consoleErrors)
        const details = formatDetails(result)
        if (details) faultCount += 1
        if (filterFaults) {
          if (details) console.log(`${route}\t${device.name}\t${result.file}\t${details}`)
        } else {
          console.log(`${device.name}\t${result.file}${details ? `\t${details}` : ''}`)
        }
      }
    }
    if (filterFaults && faultCount === 0) {
      console.log(`OK: 0 faults (${options.targets.length} route(s) × ${devicesList.length} sizes, screenshots in ${output})`)
    }
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  console.error(`preview: ${error.message}`)
  process.exit(1)
})
