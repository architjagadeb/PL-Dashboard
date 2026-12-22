#!/usr/bin/env node
// One command for the browser checks (screenshots, touch sizes, axe) against the synthetic database.
//
//   npm run e2e                  every spec in web/e2e
//   npm run e2e:axe              the accessibility scan only
//   npm run e2e:screens          screenshots and touch sizes only
//   npm run e2e -- --rebuild     rebuild the synthetic database first
//   npm run e2e -- <playwright arguments>, for example -g "profile"
//
// It builds the synthetic database if it is missing, starts the API on it and a Vite dev server on
// free ports, runs Playwright, and stops both whatever happens. BR-11: the API it starts only ever
// serves the synthetic database, and screenshots go to the system temp folder, outside the repo.

import { spawn } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, rmSync, statSync } from 'node:fs'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const ROOT = path.resolve(WEB, '..')
const CACHE = path.join(tmpdir(), 'pl-dashboard-synthetic')
const DB = path.join(CACHE, 'synthetic.sqlite')
const INSIGHTS = path.join(CACHE, 'insights')
const OUT = path.join(tmpdir(), 'pl-dashboard-e2e', new Date().toISOString().replace(/[:.]/g, '-'))
const PLAYER = '9' // a synthetic player with a similar-players list

const args = process.argv.slice(2)
const playwrightArgs = args.filter((a) => a !== '--rebuild')

/** True when a migration, the builder or the insights code is newer than the cached database. */
function outOfDate() {
  if (!existsSync(DB)) return true
  const built = statSync(DB).mtimeMs
  const migrations = path.join(ROOT, 'backend/database/migrations')
  const insights = ['ml/serve/build.py', 'ml/profiles/types.py'].map((f) => path.join(ROOT, f))
  return [path.join(WEB, 'e2e/synthetic/build_db.py'), ...insights, ...readdirSync(migrations).map((f) => path.join(migrations, f))]
    .some((file) => statSync(file).mtimeMs > built)
}
const rebuild = args.includes('--rebuild') || outOfDate()

const children = []
let stopping = false

function log(message) {
  console.log(`[e2e] ${message}`)
}

/** Starts a long-running process in its own process group, so stop() ends it and its children. */
function start(name, command, commandArgs, options) {
  const child = spawn(command, commandArgs, { ...options, detached: true, stdio: ['ignore', 'pipe', 'pipe'] })
  let output = ''
  const keep = (chunk) => { output = (output + chunk).slice(-4000) }
  child.stdout.on('data', keep)
  child.stderr.on('data', keep)
  child.on('exit', (code) => {
    if (!stopping) {
      console.error(`[e2e] ${name} stopped unexpectedly (exit ${code}). Its last output:\n${output}`)
      stop(1)
    }
  })
  children.push(child)
  return child
}

/**
 * Runs a command to completion, showing its output. It gets its own process group too, so an
 * interrupted run stops it (and Playwright's browsers) along with the servers.
 */
function run(command, commandArgs, options) {
  return new Promise((resolve) => {
    const child = spawn(command, commandArgs, { ...options, detached: true, stdio: 'inherit' })
    children.push(child)
    child.on('exit', (code) => {
      children.splice(children.indexOf(child), 1)
      resolve(code ?? 1)
    })
  })
}

function stop(code) {
  stopping = true
  for (const child of children) {
    try { process.kill(-child.pid, 'SIGTERM') } catch { /* already gone */ }
  }
  process.exit(code)
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = createServer()
    server.unref()
    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address()
      server.close(() => resolve(port))
    })
  })
}

async function waitFor(url, what, timeoutMs = 60000) {
  const until = Date.now() + timeoutMs
  while (Date.now() < until) {
    try {
      const response = await fetch(url)
      if (response.ok) return response
    } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 300))
  }
  throw new Error(`${what} did not answer at ${url} within ${timeoutMs / 1000}s`)
}

process.on('SIGINT', () => stop(130))
process.on('SIGTERM', () => stop(143))

try {
  if (rebuild) {
    log(`building the synthetic database in ${CACHE}`)
    const code = await run('uv', ['run', 'python', 'web/e2e/synthetic/build_db.py', CACHE], {
      cwd: ROOT, env: { ...process.env, PYTHONPATH: ROOT },
    })
    if (code !== 0) throw new Error('building the synthetic database failed')
  } else {
    log(`using the synthetic database in ${CACHE} (--rebuild to build it again)`)
  }

  // Percentiles and forecasts for the synthetic players, from the real batch step.
  if (rebuild) rmSync(INSIGHTS, { recursive: true, force: true })
  if (!existsSync(INSIGHTS)) {
    log('building the synthetic percentiles and forecasts')
    // The synthetic archive has no fixture difficulties, so name a folder that does not exist: the build
    // then runs without them. Leaving --archive out would read the real archive (BR-11).
    const code = await run('uv', ['run', 'python', '-m', 'ml.serve', '--database', DB,
      '--archive', path.join(CACHE, 'no-archive'), '--out', INSIGHTS], { cwd: ROOT })
    if (code !== 0) throw new Error('building the synthetic percentiles and forecasts failed')
  }

  const apiPort = await freePort()
  const webPort = await freePort()
  const accountPort = await freePort()
  log(`starting the API on ${apiPort} (synthetic database) and the dev server on ${webPort}`)
  start('API', 'uv', ['run', 'python', '-m', 'backend.api', '--port', String(apiPort), '--database', DB], { cwd: ROOT })
  start('Dev server', 'npx', ['vite', '--port', String(webPort), '--strictPort', '--bypass-lock'], {
    cwd: WEB, env: { ...process.env, API_PORT: String(apiPort) },
  })
  // The same site with accounts on. The address belongs to nobody: the specs answer for it.
  start('Dev server with accounts', 'npx', ['vite', '--port', String(accountPort), '--strictPort', '--bypass-lock'], {
    cwd: WEB,
    env: {
      ...process.env, API_PORT: String(apiPort), VITE_SUPABASE_URL: 'https://synthetic.invalid', VITE_SUPABASE_PUBLISHABLE_KEY: 'sb_publishable_synthetic',
      VITE_SIGN_IN_METHODS: 'google,x,email,password', VITE_CONTACT: 'hello@example.com', VITE_TURNSTILE_KEY: '',
    },
  })
  const base = `http://localhost:${webPort}`
  const accountBase = `http://localhost:${accountPort}`
  await waitFor(`${base}/api/v1/reference`, 'The API, through the dev server')

  await waitFor(accountBase, 'The dev server with accounts')

  // An open similar-players row for the axe scan: the second result for PLAYER.
  const similar = await (await waitFor(`${base}/api/v1/players/${PLAYER}/similar`, 'The similar-players endpoint')).json()
  const open = similar.results?.[1]?.player?.player_id ?? ''

  mkdirSync(OUT, { recursive: true })
  log(`running Playwright; screenshots and reports go to ${OUT}`)
  const code = await run('npx', ['playwright', 'test', ...playwrightArgs], {
    cwd: WEB,
    env: { ...process.env, SCREENS_BASE: base, ACCOUNT_BASE: accountBase, SCREENS_OUT: OUT, PLAYER, OPEN: open },
  })
  log(code === 0 ? 'all checks passed' : `Playwright exited with ${code}`)
  stop(code)
} catch (error) {
  console.error(`[e2e] ${error.message}`)
  stop(1)
}
