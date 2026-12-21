// Page check: load every page from a local server and report script errors,
// missing local files and the hosts each page reaches outside the site.
//
//   npm install puppeteer-core
//   python -m http.server 8000 --directory ../site
//   node check_pages.mjs http://127.0.0.1:8000 [outDir]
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
// Files a page asks for and does without: the staff's own columns are kept out of the repository.
const OPTIONAL = [/^\/data\/staff_columns_[\w-]+\.json$/];

if (!CHROME) { console.error('Chrome not found. Set CHROME_PATH.'); process.exit(2); }
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
let failed = 0;
for (const pg of PAGES) {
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
  try { await page.goto(base + '/' + pg, { waitUntil: 'networkidle2', timeout: 45000 }); }
  catch (e) { errors.push('navigation: ' + e.message.slice(0, 200)); }
  await new Promise(r => setTimeout(r, 2000));
  await page.screenshot({ path: `${outDir}/${pg.replace(/[^a-z0-9]+/gi, '_')}.jpg`, type: 'jpeg', quality: 70 }).catch(() => {});
  const bad = errors.length + missing.length;
  failed += bad ? 1 : 0;
  console.log(`${bad ? 'FAIL' : 'ok  '}  ${pg}` + (external.size ? `   (reaches: ${[...external].join(', ')})` : ''));
  [...new Set(missing)].forEach(m => console.log('        missing ' + m));
  [...new Set(errors)].forEach(m => console.log('        error   ' + m));
  await page.close();
}
await browser.close();
console.log(failed ? `\n${failed} of ${PAGES.length} pages have problems.` : `\nAll ${PAGES.length} pages loaded cleanly.`);
process.exit(failed ? 1 : 0);
