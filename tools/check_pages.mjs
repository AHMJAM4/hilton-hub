// Page check: load every page from a local server and report script errors,
// missing local files and the hosts each page reaches outside the site. A page that
// status.json lists as having parts not built yet must say so in its note. The pages
// that can show an earlier season are then loaded once more for each season the
// site lists (SITE.seasons), and must say they are showing it.
//
//   npm install puppeteer-core
//   python -m http.server 8000 --directory ../site
//   node check_pages.mjs http://127.0.0.1:8000 [outDir]
//
// The host serves pages without ".html" (/inseason.html is sent on to /inseason). To check
// the site as the host serves it, start Cloudflare's local server from the repo root and
// give its address instead:
//
//   npx wrangler dev
//   node check_pages.mjs http://127.0.0.1:8787
//
// Screenshots land in outDir (default ./shots). Exit code is 1 if any page has an error.
import puppeteer from 'puppeteer-core';
import fs from 'fs';

const base = (process.argv[2] || 'http://127.0.0.1:8000').replace(/\/$/, '');
const outDir = process.argv[3] || 'shots';
const PAGES = [
  'index.html', 'inseason.html', 'boxscore.html', 'report.html', 'lineupstudies.html',
  'shotcharts.html', 'team.html?team=ISU', 'playerstats.html', 'player.html', 'compare.html',
  'blindrank.html', 'rankings.html', 'transactions.html', 'portal.html'
];
const CHROME = process.env.CHROME_PATH || [
  '/usr/bin/google-chrome',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
].find(p => fs.existsSync(p));
// The pages with a season switch: how each is told the season and where it says which season
// it is showing. The hub reads the choice kept in the browser, and the box score, the report
// and the shot charts must follow that choice when their address names no season, so a click
// from the hub stays in the season. Two more are given it in the address and one by its menu.
const SEASON_PAGES = [
  { page: 'inseason.html', how: 'kept', shows: '#seasonLabel' },
  { page: 'boxscore.html', how: 'kept', shows: '#seasonSelect' },
  { page: 'report.html', how: 'kept', shows: '#rptSzn' },
  { page: 'lineupstudies.html', how: 'address', shows: '#lsSeasonLbl' },
  { page: 'playerstats.html', how: 'address', shows: '#psSeasonLbl' },
  { page: 'shotcharts.html', how: 'kept', shows: '#scSeason' },
  { page: 'team.html?team=ISU', how: 'menu', shows: '#tmSeason' },
];
// Files a page asks for and does without: the staff's own columns are kept out of the repository,
// and a site with one season built has no careers file.
const OPTIONAL = [/^\/data\/staff_columns_[\w-]+\.json$/, /^\/data\/portal_careers_[\w-]+\.json$/];

if (!CHROME) { console.error('Chrome not found. Set CHROME_PATH.'); process.exit(2); }
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
let failed = 0, loaded = 0, seasons = [];
const pause = ms => new Promise(r => setTimeout(r, ms));

// Load one page and report on it. entry (optional) asks for a season other than the one the site opens on.
async function load(pg, season, entry) {
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  const errors = [], missing = [], external = new Set();
  page.on('pageerror', e => errors.push(String(e.message || e).slice(0, 300)));
  page.on('console', m => {
    if (m.type() === 'error' && !/Failed to load resource|net::/.test(m.text())) errors.push(m.text().slice(0, 300));
  });
  page.on('request', r => { if (!r.url().startsWith(base) && /^https?:/.test(r.url())) external.add(new URL(r.url()).host); });
  page.on('response', r => {
    const path = r.url().replace(base, '').split('?')[0];
    if (r.url().startsWith(base) && r.status() >= 400 && !OPTIONAL.some(rule => rule.test(path))) missing.push(r.status() + ' ' + path);
  });
  page.on('dialog', d => d.dismiss().catch(() => {}));
  let address = pg;
  if (entry) {
    await page.evaluateOnNewDocument(kept => { try { localStorage.setItem('hiltonhub_season', kept); } catch (e) { /* no storage */ } }, season);
    if (entry.how === 'address') address += (pg.includes('?') ? '&' : '?') + 'season=' + encodeURIComponent(season);
  }
  try { await page.goto(base + '/' + address, { waitUntil: 'networkidle2', timeout: 45000 }); }
  catch (e) { errors.push('navigation: ' + e.message.slice(0, 200)); }
  if (entry && entry.how === 'menu') {
    await page.select(entry.shows, season).catch(e => errors.push(`no ${season} in the menu ${entry.shows}: ` + e.message.slice(0, 120)));
    await page.waitForNetworkIdle({ idleTime: 500, timeout: 30000 }).catch(() => {});
  }
  await pause(2000);
  if (entry) {
    const says = await page.$eval(entry.shows, el => ('value' in el && el.tagName !== 'BUTTON' ? el.value : el.textContent.trim())).catch(() => null);
    if (says !== season) errors.push(`asked for ${season}, and ${entry.shows} says ${JSON.stringify(says)}`);
  } else {
    if (!seasons.length) {
      seasons = await page.evaluate(() => (typeof SITE !== 'undefined' && Array.isArray(SITE.seasons) ? SITE.seasons.filter(s => s !== SITE.currentSeason) : [])).catch(() => []);
    }
    // The note about parts not built yet: the page finds its own entries in status.json by its
    // file name, which must also work where the address has no ".html".
    const file = pg.split('?')[0];
    const note = await page.evaluate(async () => {
      const status = await fetch('data/status.json').then(r => (r.ok ? r.json() : null)).catch(() => null);
      const shown = document.querySelector('.data-status-note span');
      return { status, text: shown ? shown.textContent : '' };
    }).catch(() => null);
    if (note && note.status && !note.status.placeholder) {
      const due = (note.status.pending || []).filter(item => typeof item !== 'string' && item.pages && item.pages.includes(file)).map(item => item.what);
      const absent = due.filter(what => !note.text.includes(what));
      if (absent.length) errors.push(`status.json lists ${due.length} part(s) not built yet for ${file}, and the page's note leaves out: ${absent.join('; ')}`);
    }
  }
  const name = (entry ? season + '_' : '') + pg.replace(/[^a-z0-9]+/gi, '_');
  await page.screenshot({ path: `${outDir}/${name}.jpg`, type: 'jpeg', quality: 70 }).catch(() => {});
  const bad = errors.length + missing.length;
  failed += bad ? 1 : 0;
  loaded++;
  console.log(`${bad ? 'FAIL' : 'ok  '}  ${pg}` + (entry ? `  on ${season}` : '') + (external.size ? `   (reaches: ${[...external].join(', ')})` : ''));
  [...new Set(missing)].forEach(m => console.log('        missing ' + m));
  [...new Set(errors)].forEach(m => console.log('        error   ' + m));
  await page.close();
}

for (const pg of PAGES) await load(pg);
for (const season of seasons) for (const entry of SEASON_PAGES) await load(entry.page, season, entry);
await browser.close();
const what = `${PAGES.length} pages` + (seasons.length ? ` and ${SEASON_PAGES.length} of them again on ${seasons.join(', ')}` : '');
console.log(failed ? `\n${failed} of ${loaded} page loads have problems (${what}).` : `\nAll ${loaded} page loads were clean: ${what}.`);
process.exit(failed ? 1 : 0);
