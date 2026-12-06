import { readFileSync } from 'node:fs';
import { probePenpot } from './probe.mjs';
import { chromium } from 'playwright';

const BASE = process.env.PENPOT_URL;
const FILE = process.env.PENPOT_FLYT_FILE;
const ENV_FILE = process.env.PENPOT_AGENT_ENV;
const TITLE_PREFIX = process.env.PENPOT_FILE_TITLE || '';
if (!BASE || !FILE || !ENV_FILE) {
  throw new Error('PENPOT_URL, PENPOT_FLYT_FILE, and PENPOT_AGENT_ENV must be set');
}

function parseEnvFile(path) {
  const entries = [];
  for (const rawLine of readFileSync(path, 'utf8').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    const eq = line.indexOf('=');
    if (eq <= 0) continue;
    const key = line.slice(0, eq).trim();
    let value = line.slice(eq + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    entries.push([key, value]);
  }
  return Object.fromEntries(entries);
}

const env = parseEnvFile(ENV_FILE);
if (!env.PENPOT_EMAIL || !env.PENPOT_PASSWORD) {
  throw new Error('PENPOT_EMAIL and PENPOT_PASSWORD must be set in PENPOT_AGENT_ENV');
}

const log = (message) => console.log(`${new Date().toISOString()} ${message}`);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function openFile(context) {
  const page = await context.newPage();
  await page.setViewportSize({ width: 1600, height: 1000 });
  await page.goto(`${BASE}/#/auth/login`, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#email', { timeout: 10000 }).catch(() => {});
  if (page.url().includes('login')) {
    await page.fill('#email', env.PENPOT_EMAIL);
    await page.fill('#password', env.PENPOT_PASSWORD);
    await page.keyboard.press('Enter');
    await page.waitForURL((url) => !url.toString().includes('login'), { timeout: 15000 });
  }
  await page.goto(FILE, { waitUntil: 'domcontentloaded' });
  await page.waitForLoadState('networkidle', { timeout: 20000 }).catch(() => {});
  log(`opened: ${await page.title()}`);
  return page;
}

async function healthy(page) {
  if (page.isClosed()) return false;
  try {
    if (page.url().includes('login')) return false;
    if (TITLE_PREFIX) {
      const title = await page.title();
      if (!title.startsWith(TITLE_PREFIX)) return false;
    }
    const probe = await probePenpot();
    if (!probe.ok) log(`probe failed: ${probe.reason}`);
    return probe.ok;
  } catch {
    return false;
  }
}

const launchArgs = process.env.PENPOT_DEBUG_PORT
  ? [`--remote-debugging-port=${process.env.PENPOT_DEBUG_PORT}`]
  : [];
const browser = await chromium.launch({ headless: true, args: launchArgs });
let shuttingDown = false;

async function shutdown(code) {
  if (shuttingDown) return;
  shuttingDown = true;
  await browser.close().catch(() => {});
  process.exit(code);
}

process.on('SIGTERM', () => {
  void shutdown(0);
});
process.on('SIGINT', () => {
  void shutdown(0);
});
browser.on('disconnected', () => {
  if (!shuttingDown) {
    log('browser disconnected, exiting');
    process.exit(1);
  }
});

const context = await browser.newContext();
await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: BASE });
let page = await openFile(context);
while (!shuttingDown) {
  await sleep(60000);
  if (shuttingDown) break;
  if (!(await healthy(page))) {
    log('tab unhealthy, reopening');
    await page.close().catch(() => {});
    page = await openFile(context).catch((error) => {
      log(`reopen failed: ${error.message}`);
      return page;
    });
  }
}
