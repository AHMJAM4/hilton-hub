// Portal board check: load site/portal.html and hold what it lists against the pool
// file it reads (site/data/portal_pool_<season>.json), recounted here.
//   - the group switch and the small-sample box list the numbers of players the file states
//   - a column sorts into order, blanks last, both ways
//   - position, height, a stat by value and a stat by percentile cut the list to the same
//     players a recount of the file gives, and the rule on screen names every filter
//   - every need lists somebody and prints its rule; a need can be saved and removed
//   - the column picker adds a column, and the export holds the players on screen
//   - when the staff's own columns are there (site/data/staff_columns_<season>.json, which is
//     optional and not in the repository), the board opens on their main rating, shows the
//     file's numbers, and sorts, filters and exports them like any other column
//   - when the careers file is there (site/data/portal_careers_<season>.json), last season's
//     columns are in the menu and off, show that file's numbers once ticked, sort, filter
//     and export like any other column, and a transfer's row names the school he came from
//   - at phone width the page does not scroll sideways (the table scrolls inside its frame)
//
//   npm install puppeteer-core
//   python -m http.server 8000 --directory ../site
//   node check_portal_board.mjs http://127.0.0.1:8000
//
// Exit code is 1 if anything is off. Run it after a change to js/portal-board.js or
// to the shape of the pool file.
import puppeteer from 'puppeteer-core';
import fs from 'fs';

const base = (process.argv[2] || 'http://127.0.0.1:8000').replace(/\/$/, '');
const CHROME = process.env.CHROME_PATH || [
  '/usr/bin/google-chrome',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
].find(p => fs.existsSync(p));
if (!CHROME) { console.error('Chrome not found. Set CHROME_PATH.'); process.exit(2); }

const problems = [];
let checks = 0;
function expect(what, have, want) {
  checks++;
  if (JSON.stringify(have) !== JSON.stringify(want)) {
    problems.push(`${what}: the page has ${JSON.stringify(have)}, the file gives ${JSON.stringify(want)}`);
  }
}
function hold(what, ok) { checks++; if (!ok) problems.push(what); }

const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
const errors = [];
page.on('pageerror', e => errors.push(String(e.message || e).slice(0, 300)));
page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|net::/.test(m.text())) errors.push(m.text().slice(0, 300)); });
// Keep what the export hands to the browser, so its text can be read here.
await page.evaluateOnNewDocument(() => {
  const make = URL.createObjectURL.bind(URL);
  URL.createObjectURL = blob => { window.__exported = blob; return make(blob); };
});

async function open() {
  await page.goto(base + '/portal.html', { waitUntil: 'networkidle2', timeout: 45000 });
  await page.waitForSelector('#pbTable tbody tr', { timeout: 20000 });
}
// What is on screen: the number in the count line, the rule, and the rows drawn.
async function screen() {
  return page.evaluate(() => {
    const heads = [...document.querySelectorAll('#pbTable thead th')].map(th => th.textContent.replace(/[▲▼]/g, '').trim());
    return {
      count: Number(document.querySelector('#pbCount b').textContent.replace(/,/g, '')),
      line: document.getElementById('pbCount').textContent,
      rule: document.getElementById('pbRule').textContent,
      heads,
      names: [...document.querySelectorAll('#pbTable tbody tr .pb-name')].map(a => a.textContent),
      ids: [...document.querySelectorAll('#pbTable tbody tr .pb-name')].map(a => new URL(a.href).searchParams.get('pid')),
    };
  });
}
const press = selector => page.$eval(selector, el => el.click());
async function type(selector, text) {
  await page.$eval(selector, (el, value) => {
    el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }, text);
}

await open();
const season = await page.evaluate(() => document.getElementById('pbSeason').textContent);
const file = await (await fetch(`${base}/data/portal_pool_${season}.json`)).json();
const F = file.fields, P = file.pctFields;
const players = file.players.map((row, i) => {
  const p = Object.fromEntries(F.map((name, at) => [name, row[at]]));
  p.t = file.teams[p.team];
  p.p = Object.fromEntries(P.map((name, at) => [name, file.pct[i][at]]));
  return p;
});
// The staff's columns, when their file is beside the pool and is for the same season.
const extra = await fetch(`${base}/data/staff_columns_${season}.json`).then(r => (r.ok ? r.json() : null)).catch(() => null);
const staff = extra && extra.season === file.season && Array.isArray(extra.columns) ? extra : null;
const staffCols = staff ? staff.columns : [];
players.forEach(p => {
  const values = staff ? staff.players[p.id] : null, ranks = staff ? staff.pct[p.id] : null;
  staffCols.forEach((c, at) => { p[c.id] = values ? values[at] : null; p.p[c.id] = ranks ? ranks[at] : null; });
});
// Last season, when the careers file is beside the pool: each player's line of the newest
// earlier season, laid on him as the page does (ly_<stat>, blank for a season outside his
// team's rotation, his share of the minutes always there).
const careers = await fetch(`${base}/data/portal_careers_${season}.json`).then(r => (r.ok ? r.json() : null)).catch(() => null);
const past = careers && careers.season === file.season && careers.meta && careers.meta.seasons.length ? careers : null;
const lastSeason = past ? past.meta.seasons[0] : null;
const LAST_COLS = [['bpm', 'BPM', 1, true], ['minPct', 'MIN%', 0], ['usg', 'USG%', 1], ['pts100', 'PTS/100', 1], ['tsPct', 'TS%', 1], ['fg3Pct', '3P%', 1]];
players.forEach(p => {
  const rows = past ? past.players[p.id] : null;
  const n = rows ? rows.findIndex(row => past.meta.seasons[row[past.fields.indexOf('season')]] === lastSeason) : -1;
  const line = n < 0 ? null : Object.fromEntries(past.fields.map((name, at) => [name, rows[n][at]]));
  p.was = line ? { ...line, t: past.teams[line.team], p: Object.fromEntries(past.pctFields.map((name, at) => [name, past.pct[p.id][n][at]])) } : null;
  LAST_COLS.forEach(([id]) => {
    const shown = p.was && (p.was.q || id === 'minPct');
    p['ly_' + id] = shown ? p.was[id] : null;
    p.p['ly_' + id] = shown ? p.was.p[id] : null;
  });
});
const main = staffCols.find(c => c.main);
const openKey = main ? main.id : 'bpm';             // the column the board opens on
const openName = main ? main.label : 'box plus-minus';
const groups = file.meta.groups;
const inGroup = keys => players.filter(p => keys.includes(p.t.group));
// The board's order: the column, blanks last, then minutes, then name.
function ordered(rows, key, dir) {
  return rows.slice().sort((a, b) => {
    const x = a[key], y = b[key];
    if (x == null && y == null) return a.name < b.name ? -1 : 1;
    if (x == null) return 1;
    if (y == null) return -1;
    if (x !== y) return x < y ? -dir : dir;
    return (b.min - a.min) || (a.name < b.name ? -1 : 1);
  });
}
const ids = rows => rows.map(p => String(p.id));

// 1. First load: mid-major players in a rotation, best first by the staff's main rating,
//    or by box plus-minus when there is none.
let now = await screen();
const midRotation = inGroup(['mid']).filter(p => p.q);
expect('players listed on first load', now.count, groups.mid.rotation);
expect('players listed on first load, recounted', now.count, midRotation.length);
expect(`first 100 by ${openName}`, now.ids, ids(ordered(midRotation, openKey, -1)).slice(0, 100));

// 2. The group switch and the small-sample box.
await press('#pbGroups [data-group="power"]');
expect('power-conference players in a rotation', (await screen()).count, groups.power.rotation);
await press('#pbGroups [data-group="all"]');
expect('both groups, players in a rotation', (await screen()).count, groups.mid.rotation + groups.power.rotation);
await press('#pbSmall');
expect('both groups, every player', (await screen()).count, groups.mid.players + groups.power.players);
await press('#pbMoreBtn');
now = await screen();
const own = new Set(ids(inGroup(['own'])));
expect('rows drawn after Show all', now.ids.length, groups.mid.players + groups.power.players);
hold(`${file.teams.find(t => t.group === 'own').name} players are on the board`, !now.ids.some(id => own.has(id)));
await press('#pbSmall');
await press('#pbGroups [data-group="mid"]');

// 3. Sorting, both ways, on a column with blanks.
const column = 'fg3Pct';
await press(`#pbTable [data-sort="${column}"]`);
expect(`${column}, high to low`, (await screen()).ids, ids(ordered(midRotation, column, -1)).slice(0, 100));
await press(`#pbTable [data-sort="${column}"]`);
expect(`${column}, low to high`, (await screen()).ids, ids(ordered(midRotation, column, 1)).slice(0, 100));
await press(`#pbTable [data-sort="${openKey}"]`);

// 4. Filters: two positions, a height, a stat by value and a stat by percentile.
await press('#pbPos [data-pos="SG"]');
await press('#pbPos [data-pos="SF"]');
await page.select('#pbHtMin', '76');
await press('#pbStatBtn');
await page.select('#pbStatBox [data-row="0"] [data-part="field"]', 'fg3Pct');
await page.select('#pbStatBox [data-row="0"] [data-part="mode"]', 'pct');
await type('#pbStatBox [data-row="0"] [data-part="value"]', '80');
await press('#pbStatBtn');
await page.select('#pbStatBox [data-row="1"] [data-part="field"]', 'tovPct');
await page.select('#pbStatBox [data-row="1"] [data-part="op"]', '<=');
await type('#pbStatBox [data-row="1"] [data-part="value"]', '15');
const wanted = midRotation.filter(p => ['SG', 'SF'].includes(p.pos) && p.ht != null && p.ht >= 76
  && p.p.fg3Pct != null && p.p.fg3Pct >= 80 && p.tovPct != null && p.tovPct <= 15);
now = await screen();
expect('SG or SF, 6-4 or taller, 3P% 80th percentile or better, TOV% at most 15', now.count, wanted.length);
expect('those players, in order', now.ids, ids(ordered(wanted, openKey, -1)).slice(0, 100));
hold(`the rule on screen leaves a filter out: "${now.rule}"`,
  ['SG or SF', '6-4 or taller', '3P% in the 80th percentile or better', 'TOV% at most 15'].every(part => now.rule.includes(part)));

// 5. Save those filters as a need, clear, bring them back, remove the need.
await type('#pbNeedName', 'Check need');
await press('#pbNeedSave');
await press('#pbClear');
expect('after Clear filters', (await screen()).count, midRotation.length);
const saved = await page.$$eval('#pbNeeds [data-need]', all => all.map(b => b.textContent));
hold('a saved need does not show among the needs', saved.includes('Check need'));
await page.$$eval('#pbNeeds [data-need]', all => all.find(b => b.textContent === 'Check need').click());
expect('the saved need brings its filters back', (await screen()).count, wanted.length);
await press('#pbNeeds [data-drop-need]');
hold('a removed need is still shown', !(await page.$$eval('#pbNeeds [data-need]', all => all.map(b => b.textContent))).includes('Check need'));
await press('#pbClear');

// 6. Every need that comes with the board lists somebody and prints its rule.
const needs = await page.$$eval('#pbNeeds [data-need]', all => all.map(b => [b.dataset.need, b.textContent]));
for (const [id, label] of needs) {
  await press(`#pbNeeds [data-need="${id}"]`);
  now = await screen();
  hold(`the need "${label}" lists nobody`, now.count > 0 && now.count < midRotation.length);
  hold(`the need "${label}" prints no rule`, now.rule.startsWith(label + ':'));
  await press(`#pbNeeds [data-need="${id}"]`);
  expect(`pressing "${label}" again clears it`, (await screen()).count, midRotation.length);
}

// 7. The column picker and the export.
await press('#pbColsBtn');
const hadColumn = (await screen()).heads.includes('TRB%');
await press('#pbColsBox [data-col="trbPct"]');
hold('ticking TRB% in the column picker does not change the table', (await screen()).heads.includes('TRB%') !== hadColumn);
await press('#pbColsReset');
await press('#pbColsBtn');
await press(`#pbNeeds [data-need="${needs[0][0]}"]`);
now = await screen();
await press('#pbExport');
const csv = await page.evaluate(() => window.__exported ? window.__exported.text() : '');
const lines = csv.replace(/^\ufeff/, '').split('\r\n');
const cells = line => line.match(/("([^"]|"")*"|[^,]*)(,|$)/g).slice(0, -1).length;
expect('rows in the export', lines.length - 1, now.count);
hold('the export has no percentile columns', P.every(name => lines[0].split(',').includes(name + '_percentile')));
hold('an export row has a different number of cells from the header', lines.every(line => cells(line) === cells(lines[0])));
hold('the export leaves out a staff column or its percentile',
  staffCols.every(c => lines[0].split(',').includes(c.label) && lines[0].split(',').includes(c.label + ' percentile')));
await press('#pbClear');

// 8. The staff's own columns, when their file is there.
if (staff) {
  const shownAs = (value, c) => (value == null ? '—' : (c.signed && value > 0 ? '+' : '') + Number(value).toFixed(c.digits));
  now = await screen();
  hold(`the board does not say it is sorted by ${main ? main.label : 'the main rating'}: "${now.line}"`, !main || now.line.includes('sorted by ' + main.label));
  hold('the main staff column is not the first stat column', !main || now.heads[7] === main.label);
  // Every staff column on screen, and the numbers in the first 100 rows held against the file.
  await press('#pbColsBtn');
  for (const c of staffCols) {
    if (!(await screen()).heads.includes(c.label)) await press(`#pbColsBox [data-col="${c.id}"]`);
  }
  now = await screen();
  hold('a staff column is missing from the table after ticking it', staffCols.every(c => now.heads.includes(c.label)));
  const onScreen = await page.evaluate(labels => {
    const heads = [...document.querySelectorAll('#pbTable thead th')].map(th => th.textContent.replace(/[▲▼]/g, '').trim());
    const at = labels.map(label => heads.indexOf(label));
    return [...document.querySelectorAll('#pbTable tbody tr')].map(tr => at.map(i => tr.children[i].querySelector('.pb-val').textContent));
  }, staffCols.map(c => c.label));
  const first = ordered(midRotation, openKey, -1).slice(0, 100);
  expect('staff numbers in the first 100 rows', onScreen, first.map(p => staffCols.map(c => shownAs(p[c.id], c))));
  // Sort by another staff column, then filter the main one by percentile and by value.
  const second = staffCols.find(c => !c.main) || staffCols[0];
  await press(`#pbTable [data-sort="${second.id}"]`);
  expect(`${second.label}, high to low`, (await screen()).ids, ids(ordered(midRotation, second.id, -1)).slice(0, 100));
  await press(`#pbTable [data-sort="${openKey}"]`);
  const rated = (main || staffCols[0]);
  const values = midRotation.map(p => p[rated.id]).filter(v => v != null).sort((a, b) => a - b);
  const cut = values[Math.floor(values.length * 0.75)];
  await press('#pbStatBtn');
  await page.select('#pbStatBox [data-row="0"] [data-part="field"]', rated.id);
  await page.select('#pbStatBox [data-row="0"] [data-part="mode"]', 'pct');
  await type('#pbStatBox [data-row="0"] [data-part="value"]', '90');
  expect(`${rated.label} in the 90th percentile or better`, (await screen()).count,
    midRotation.filter(p => p.p[rated.id] != null && p.p[rated.id] >= 90).length);
  await page.select('#pbStatBox [data-row="0"] [data-part="mode"]', 'value');
  await type('#pbStatBox [data-row="0"] [data-part="value"]', String(cut));
  now = await screen();
  expect(`${rated.label} at least ${cut}`, now.count, midRotation.filter(p => p[rated.id] != null && p[rated.id] >= cut).length);
  hold(`the rule on screen does not name the staff column: "${now.rule}"`, now.rule.includes(`${rated.label} at least ${cut}`));
  await press('#pbClear');
  await press('#pbColsReset');
  await press('#pbColsBtn');
  now = await screen();
  hold('after "Back to the first set" the main staff column is not first', !main || now.heads[7] === main.label);
}

// 9. Last season's columns, when the careers file is there.
if (past) {
  const short = lastSeason.slice(2);
  const shownAs = (value, digits, signed) => (value == null ? '—' : (signed && value > 0 ? '+' : '') + Number(value).toFixed(digits));
  await press('#pbColsBtn');
  const menu = await page.evaluate(() => ({
    groups: [...document.querySelectorAll('#pbColsBox h4')].map(h => h.textContent),
    on: [...document.querySelectorAll('#pbColsBox [data-col^="ly_"]')].filter(box => box.checked).map(box => box.dataset.col),
    there: [...document.querySelectorAll('#pbColsBox [data-col^="ly_"]')].map(box => box.dataset.col),
  }));
  hold(`the Columns menu has no group "Last season (${lastSeason})"`, menu.groups.includes(`Last season (${lastSeason})`));
  expect("last season's columns in the menu", menu.there, LAST_COLS.map(([id]) => 'ly_' + id));
  expect("last season's columns shown before anyone ticks one", menu.on, []);
  for (const [id] of LAST_COLS) await press(`#pbColsBox [data-col="ly_${id}"]`);
  now = await screen();
  hold("a column of last season is missing from the table after ticking it", LAST_COLS.every(([, label]) => now.heads.includes(`${short} ${label}`)));
  await press('#pbTable [data-sort="ly_bpm"]');
  now = await screen();
  const byLast = ordered(midRotation, 'ly_bpm', -1).slice(0, 100);
  expect(`${short} BPM, high to low`, now.ids, ids(byLast));
  const onScreen = await page.evaluate(labels => {
    const heads = [...document.querySelectorAll('#pbTable thead th')].map(th => th.textContent.replace(/[▲▼]/g, '').trim());
    const at = labels.map(label => heads.indexOf(label));
    return [...document.querySelectorAll('#pbTable tbody tr')].map(tr => ({
      values: at.map(i => tr.children[i].querySelector('.pb-val').textContent),
      from: tr.querySelector('.pb-from') ? tr.querySelector('.pb-from').textContent : null,
    }));
  }, LAST_COLS.map(([, label]) => `${short} ${label}`));
  expect("last season's numbers in the first 100 rows", onScreen.map(row => row.values),
    byLast.map(p => LAST_COLS.map(([id, , digits, signed]) => shownAs(p['ly_' + id], digits, signed))));
  expect('the school each of those players came from', onScreen.map(row => row.from),
    byLast.map(p => (p.was && String(p.was.t.id) !== String(p.t.id) ? 'from ' + p.was.t.name : null)));
  hold('nobody in the mid-major rotation changed schools, so the "from" tag is untested', midRotation.some(p => p.was && String(p.was.t.id) !== String(p.t.id)));
  // A rule on a column of last season, by value.
  const cutAt = byLast[Math.min(49, byLast.length - 1)].ly_bpm;
  await press('#pbStatBtn');
  await page.select('#pbStatBox [data-row="0"] [data-part="field"]', 'ly_bpm');
  await page.select('#pbStatBox [data-row="0"] [data-part="mode"]', 'value');
  await type('#pbStatBox [data-row="0"] [data-part="value"]', String(cutAt));
  expect(`${short} BPM at least ${cutAt}`, (await screen()).count, midRotation.filter(p => p.ly_bpm != null && p.ly_bpm >= cutAt).length);
  // The export carries the school he was at and those columns.
  await press('#pbExport');
  const sheet = (await page.evaluate(() => (window.__exported ? window.__exported.text() : ''))).replace(/^\ufeff/, '').split('\r\n');
  const head = sheet[0].split(',');
  hold(`the export has no team_${lastSeason} column`, head.includes(`team_${lastSeason}`) && head.includes(`conference_${lastSeason}`));
  hold("the export leaves out a column of last season or its percentile",
    LAST_COLS.every(([id]) => head.includes(`${id}_${lastSeason}`) && head.includes(`${id}_${lastSeason}_percentile`)));
  const firstRow = sheet[1].match(/("([^"]|"")*"|[^,]*)(,|$)/g).slice(0, -1).map(cell => cell.replace(/,$/, '').replace(/^"|"$/g, '').replace(/""/g, '"'));
  const top = ordered(midRotation.filter(p => p.ly_bpm != null && p.ly_bpm >= cutAt), 'ly_bpm', -1)[0];
  expect('the first export row: his school last season and his box plus-minus there',
    [firstRow[head.indexOf(`team_${lastSeason}`)], Number(firstRow[head.indexOf(`bpm_${lastSeason}`)])], [top.was.t.name, top.ly_bpm]);
  await press('#pbClear');
  await press('#pbTable [data-sort="' + openKey + '"]');
  await press('#pbColsReset');
  await press('#pbColsBtn');
  hold('after "Back to the first set" a column of last season is still in the table', !(await screen()).heads.some(label => label.startsWith(short + ' ')));
}

// 10. Phone width: the page itself must not scroll sideways.
await page.evaluate(() => { try { Object.keys(localStorage).filter(k => k.startsWith('hiltonhub_portal_')).forEach(k => localStorage.removeItem(k)); } catch (e) { /* nothing kept */ } });
await page.setViewport({ width: 390, height: 844 });
await open();
const phone = await page.evaluate(() => {
  // On a phone css/mobile.css makes the table its own scrolling frame; on a wider screen it is the box around it.
  const frames = [document.querySelector('#pbTable'), document.querySelector('#pbTable table')];
  const name = document.querySelector('#pbTable tbody .pb-name').closest('td');
  return {
    page: document.documentElement.scrollWidth, window: window.innerWidth,
    scrolls: frames.some(el => el.scrollWidth > el.clientWidth + 1),
    pinned: getComputedStyle(name).position === 'sticky',
  };
});
hold(`at 390 wide the page is ${phone.page} wide and scrolls sideways`, phone.page <= phone.window + 1);
hold('at 390 wide the table does not scroll inside its frame', phone.scrolls);
hold("at 390 wide the player's name does not stay in view when the table is scrolled", phone.pinned);
expect('players listed at phone width', (await screen()).count, groups.mid.rotation);

await browser.close();
errors.forEach(e => problems.push('script error: ' + e));
problems.forEach(p => console.log('FAIL  ' + p));
console.log(problems.length ? `\n${problems.length} problem${problems.length === 1 ? '' : 's'} in ${checks} checks.`
  : `Portal board: ${checks} checks passed for ${season} (${groups.mid.rotation.toLocaleString()} mid-major and ${groups.power.rotation.toLocaleString()} power-conference players in a rotation; `
    + (staff ? `${staffCols.length} staff column${staffCols.length === 1 ? '' : 's'}, opening on ${openName}` : 'no staff columns file, opening on box plus-minus')
    + (past ? `; last season ${lastSeason} for ${players.filter(p => p.was).length.toLocaleString()} players` : '; no careers file') + ').');
process.exit(problems.length ? 1 : 0);
