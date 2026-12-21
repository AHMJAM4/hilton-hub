// Zone chart check: the team page, the player page, the shot charts page and the
// in-season dashboard each draw a shot zone map through site/js/zone-chart.js.
// This loads them at several window sizes and reports, for every chart:
//   - a label that leaves the drawing, sits on another label or spills out of its zone
//   - a court outline that is not on the zones, or a line drawn outside the picture
// With --stress every label is first rewritten to the longest text a zone can
// show ("100.0%" over "888-888"), so a number that has not come up yet is covered too.
//
//   npm install puppeteer-core
//   python -m http.server 8000 --directory ../site
//   node check_zone_charts.mjs http://127.0.0.1:8000 [--stress] [--widths 1280,1536]
//
// Exit code is 1 if any chart has a problem. Run it after a change to the zone
// shapes, the label positions or css/zone-chart.css.
import puppeteer from 'puppeteer-core';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const args = process.argv.slice(2);
const base = (args.find(a => /^https?:/.test(a)) || 'http://127.0.0.1:8000').replace(/\/$/, '');
const stress = args.includes('--stress');
const widthsAt = args.indexOf('--widths');
const widths = (widthsAt >= 0 ? args[widthsAt + 1] : '1280,1366,1536,1920,1024,390').split(',').map(Number);

// The player page needs a player: take the first one on the roster.
const here = path.dirname(fileURLToPath(import.meta.url));
let pid = '';
try {
  const roster = JSON.parse(fs.readFileSync(path.join(here, '../site/data/players_index.json'), 'utf8'));
  pid = String((roster.find(p => p.espnId) || {}).espnId || '');
} catch (e) { /* no roster file yet: the player page is skipped */ }
const PAGES = ['team.html?team=ISU', 'shotcharts.html', 'inseason.html'].concat(pid ? ['player.html?pid=' + pid] : []);

const CHROME = process.env.CHROME_PATH || [
  '/usr/bin/google-chrome',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
].find(p => fs.existsSync(p));
if (!CHROME) { console.error('Chrome not found. Set CHROME_PATH.'); process.exit(2); }

// Runs in the page. Returns one entry per chart that is on screen.
function inspect(stressed) {
  const out = [];
  document.querySelectorAll('.zc').forEach((zc, index) => {
    const plot = zc.querySelector('.zc-plot').getBoundingClientRect();
    if (!plot.width) return;
    const svg = zc.querySelector('svg');
    const toSvg = svg.getScreenCTM().inverse();
    const zones = [...zc.querySelectorAll('.zc-zone')];
    const labels = [...zc.querySelectorAll('.zc-lbl')];
    if (stressed) {
      const oneDecimal = labels.some(l => l.querySelector('b').textContent.includes('.'));
      labels.forEach(l => {
        l.querySelector('b').textContent = oneDecimal ? '100.0%' : '100%';
        let sub = l.querySelector('span');
        if (!sub) { sub = document.createElement('span'); l.appendChild(sub); }
        sub.textContent = '888-888';
      });
    }
    const problems = [];
    const shown = el => getComputedStyle(el).display !== 'none';
    const boxes = labels.map((l, i) => {
      // A corner label is a plate: the plate is what must fit. Elsewhere it is the text.
      const plate = l.classList.contains('zc-lbl--edge');
      const parts = plate ? [l.getBoundingClientRect()] : [...l.children].filter(shown).map(c => c.getBoundingClientRect());
      return {
        plate, zone: zones[i] ? zones[i].dataset.zcName : '?', text: [...l.children].filter(shown).map(c => c.textContent).join(' '),
        l: Math.min(...parts.map(p => p.left)), r: Math.max(...parts.map(p => p.right)),
        t: Math.min(...parts.map(p => p.top)), b: Math.max(...parts.map(p => p.bottom))
      };
    });
    boxes.forEach((a, i) => {
      const over = Math.max(plot.left - a.l, a.r - plot.right, plot.top - a.t, a.b - plot.bottom);
      if (over > 0.5) problems.push(`${a.zone} "${a.text}" leaves the drawing by ${over.toFixed(1)}px`);
      for (let j = i + 1; j < boxes.length; j++) {
        const b = boxes[j];
        if (a.l < b.r && b.l < a.r && a.t < b.b && b.t < a.b) problems.push(`${a.zone} and ${b.zone} overlap`);
      }
      if (!a.plate && zones[i]) {
        // Corners of the text box, pulled in a little: a line box is taller than its digits.
        const dx = (a.r - a.l) * 0.06, dy = (a.b - a.t) * 0.12;
        const outside = [[a.l + dx, a.t + dy], [a.r - dx, a.t + dy], [a.l + dx, a.b - dy], [a.r - dx, a.b - dy]].filter(([x, y]) => {
          const p = svg.createSVGPoint(); p.x = x; p.y = y;
          return !zones[i].isPointInFill(p.matrixTransform(toSvg));
        }).length;
        if (outside) problems.push(`${a.zone} "${a.text}" spills out of its zone (${outside} of 4 corners)`);
      }
    });
    const edge = zc.querySelector('.zc-court .zc-edge');
    if (edge && zones.length) {
      const e = edge.getBoundingClientRect();
      const zr = zones.map(z => z.getBoundingClientRect());
      const off = Math.max(
        Math.abs(e.left - Math.min(...zr.map(r => r.left))), Math.abs(e.right - Math.max(...zr.map(r => r.right))),
        Math.abs(e.top - Math.min(...zr.map(r => r.top))), Math.abs(e.bottom - Math.max(...zr.map(r => r.bottom))));
      if (off > 3) problems.push(`court outline is ${off.toFixed(1)}px off the zones`);
    }
    const pic = svg.getBoundingClientRect();
    zc.querySelectorAll('.zc-court *, .zc-zone').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.left < pic.left - 1 || r.right > pic.right + 1 || r.top < pic.top - 1 || r.bottom > pic.bottom + 1) problems.push('drawn outside the picture: ' + (el.getAttribute('class') || el.tagName));
    });
    const main = zc.querySelector('.zc-lbl b'), sub = zc.querySelector('.zc-lbl span');
    out.push({
      index, width: Math.round(plot.width), labels: labels.length,
      main: main ? Math.round(parseFloat(getComputedStyle(main).fontSize) * 10) / 10 : 0,
      sub: sub && shown(sub) ? Math.round(parseFloat(getComputedStyle(sub).fontSize) * 10) / 10 : 0,
      problems
    });
  });
  return out;
}

const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
let failed = 0, charts = 0;
for (const pg of PAGES) {
  for (const w of widths) {
    const page = await browser.newPage();
    await page.setViewport({ width: w, height: w < 700 ? 844 : Math.round(w * 0.5625) });
    const errors = [];
    page.on('pageerror', e => errors.push(String(e.message || e).slice(0, 200)));
    page.on('dialog', d => d.dismiss().catch(() => {}));
    await page.goto(base + '/' + pg, { waitUntil: 'networkidle2', timeout: 60000 }).catch(e => errors.push('load: ' + e.message));
    await page.evaluate(() => document.fonts && document.fonts.ready).catch(() => {});
    await new Promise(r => setTimeout(r, 1500));
    const found = await page.evaluate(inspect, stress).catch(e => { errors.push('check: ' + e.message); return []; });
    if (!found.length) errors.push('no zone chart on the page');
    const bad = found.filter(c => c.problems.length);
    charts += found.length;
    if (bad.length || errors.length) failed++;
    console.log(`${bad.length || errors.length ? 'FAIL' : 'ok  '}  ${pg} at ${w}px: ` +
      found.map(c => `${c.width}px court, numbers ${c.main}px${c.sub ? ' and ' + c.sub + 'px' : ', one line'}`).join(' | '));
    errors.forEach(e => console.log('        error   ' + e));
    bad.forEach(c => c.problems.forEach(p => console.log(`        chart ${c.index + 1}   ${p}`)));
    await page.close();
  }
}
await browser.close();
console.log(`\n${charts} charts checked${stress ? ' with the longest labels' : ''}; ${failed ? failed + ' page loads have problems.' : 'no problems.'}`);
process.exit(failed ? 1 : 0);
