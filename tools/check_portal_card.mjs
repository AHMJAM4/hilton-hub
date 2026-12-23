// Player card, compare page and profile header check: open them in a browser and hold
// what they show against the files they read, recounted here.
//   - a name on the board opens that player's card; its ratings, its ten bars, its team's
//     rank and its makes and attempts are the pool file's (site/data/portal_pool_<season>.json)
//   - the card's per-game lines and last five games are recounted from the league's game
//     file, and its zone map has all twelve zones
//   - the arrows step through the board's order, Esc closes the card and gives the
//     keyboard back to the name that opened it, and portal.html?card=<id> opens a card
//   - the compare list is kept across pages; the compare page shows the pool's numbers,
//     marks the best number in a row by the same rule recounted here, adds and removes
//     players, and stops at five
//   - the profile (player.html?pid=<id>) carries the portal header
//   - at phone width neither page scrolls sideways
// The staff's own columns are optional (site/data/staff_columns_<season>.json, not in the
// repository). When they are there, the main one leads the card and the compare page.
//
//   npm install puppeteer-core
//   python -m http.server 8000 --directory ../site
//   node check_portal_card.mjs http://127.0.0.1:8000
//
// Exit code is 1 if anything is off. Run it after a change to js/portal-data.js,
// js/portal-card.js, js/portal-compare.js or js/portal-header.js.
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
    problems.push(`${what}: the page has ${JSON.stringify(have)}, the files give ${JSON.stringify(want)}`);
  }
}
function hold(what, ok) { checks++; if (!ok) problems.push(what); }

// ------------------------------------------------------------------ the files
const getJson = name => fetch(`${base}/data/${name}`).then(r => (r.ok ? r.json() : null)).catch(() => null);
const status = await getJson('status.json');
const season = process.argv[3] || '2026-27';
const pool = await getJson(`portal_pool_${season}.json`);
if (!pool) { console.error(`No pool file for ${season} at ${base}.`); process.exit(2); }
const games = await getJson(`league_games_${season}.json`);
const shots = await getJson(`league_lite_shots_${season}.json`);
const extra = await getJson(`staff_columns_${season}.json`);
const staff = extra && extra.season === pool.season && Array.isArray(extra.columns) ? extra : null;
const staffMain = staff ? staff.columns.map((c, at) => ({ ...c, at })).find(c => c.main && /^staff_[a-z0-9_]+$/.test(c.id)) : null;

const F = pool.fields, P = pool.pctFields;
const players = pool.players.map((row, i) => {
  const p = { p: {} };
  F.forEach((name, at) => { p[name] = row[at]; });
  P.forEach((name, at) => { p.p[name] = pool.pct[i][at]; });
  p.t = pool.teams[p.team];
  if (staffMain) {
    const values = staff.players[p.id], ranks = staff.pct ? staff.pct[p.id] : null;
    p[staffMain.id] = values && typeof values[staffMain.at] === 'number' ? values[staffMain.at] : null;
    p.p[staffMain.id] = ranks && typeof ranks[staffMain.at] === 'number' ? ranks[staffMain.at] : null;
  }
  return p;
});
const byId = new Map(players.map(p => [String(p.id), p]));
const rankOf = new Map(pool.teams.map(t => [String(t.id), t.rank]));

// How the pages print a number: [decimals, signed].
const SHAPE = {
  bpm: [1, true], obpm: [1, true], dbpm: [1, true], onOff: [1, true], netRtg: [1, true],
  pts100: [1], tsPct: [1], fg3Pct: [1], fg3a100: [1], ftPct: [1], astPct: [1], tovPct: [1], trbPct: [1], stlPct: [1], blkPct: [1],
};
if (staffMain) SHAPE[staffMain.id] = [Math.min(4, Math.max(0, Math.round(Number(staffMain.digits) || 0))), !!staffMain.signed];
const fmt = (value, id) => {
  if (value == null) return '—';
  const [digits, signed] = SHAPE[id];
  const text = Number(value).toFixed(digits);
  return signed && value > 0 ? '+' + text : text;
};
const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
const BARS = ['pts100', 'tsPct', 'fg3Pct', 'fg3a100', 'ftPct', 'astPct', 'tovPct', 'trbPct', 'stlPct', 'blkPct'];
const TILES = (staffMain ? [staffMain.id] : []).concat(['bpm', 'obpm', 'dbpm', 'onOff']);
const CLASS_NAMES = { Fr: 'Freshman', So: 'Sophomore', Jr: 'Junior', Sr: 'Senior' };
const feet = inches => Math.floor(inches / 12) + '-' + (Math.round(inches) % 12);

// One player's games from the league file, oldest first, with each opponent's rank.
function logOf(id) {
  const at = Object.fromEntries(games.playerFields.map((n, i) => [n, i]));
  const tAt = Object.fromEntries(games.teamFields.map((n, i) => [n, i]));
  const mine = games.playerGames.filter(r => String(games.players[r[at.player]][0]) === String(id));
  return mine.map(r => {
    const team = games.teamGames.find(t => t[tAt.game] === r[at.game] && t[tAt.team] === r[at.team]);
    const opp = games.teams[team[tAt.opp]];
    return {
      date: games.games[r[at.game]][1], rank: rankOf.get(String(opp[0])), pts: r[at.pts], min: r[at.min],
      reb: r[at.oreb] + r[at.dreb], ast: r[at.ast], fga: r[at.fga], fta: r[at.fta], fg3m: r[at.fg3m], fg3a: r[at.fg3a],
    };
  }).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
}
const total = (rows, key) => rows.reduce((sum, r) => sum + r[key], 0);
const perGame = (rows, key) => (rows.length ? (total(rows, key) / rows.length).toFixed(1) : '—');

// ---------------------------------------------------------------- the browser
const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--no-sandbox'] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
const errors = [];
page.on('pageerror', e => errors.push(String(e.message || e).slice(0, 300)));
page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|net::/.test(m.text())) errors.push(m.text().slice(0, 300)); });

async function openBoard(query = '') {
  await page.goto(base + '/portal.html' + query, { waitUntil: 'networkidle2', timeout: 60000 });
  await page.waitForSelector('#pbTable tbody tr', { timeout: 20000 });
}
const cardReady = () => page.waitForFunction(() => {
  const panel = document.getElementById('pcPanel');
  return panel && !panel.hidden && document.querySelector('#pcSplits') && document.querySelector('#pcZones svg, #pcZones .pc-none:not(:only-child), #pcZones .pc-none')
    && !/Loading/.test(document.getElementById('pcZones').textContent);
}, { timeout: 30000 });
const card = () => page.evaluate(() => {
  const panel = document.getElementById('pcPanel');
  const text = sel => { const el = panel.querySelector(sel); return el ? el.textContent.trim() : null; };
  return {
    open: !panel.hidden,
    name: text('#pcName'), team: text('.pc-team a'), level: text('.pc-level'), status: text('.pc-status'), at: text('.pc-at'),
    chips: [...panel.querySelectorAll('.pc-chip')].map(c => c.textContent.trim()),
    tiles: [...panel.querySelectorAll('.pc-tile')].map(t => [t.dataset.stat, t.querySelector('.pc-tile-val').textContent.trim()]),
    bars: [...panel.querySelectorAll('.pc-stat')].map(s => ({
      id: s.dataset.stat, value: s.querySelector('.pc-stat-val').textContent.trim(),
      width: s.querySelector('.pc-bar i') ? s.querySelector('.pc-bar i').style.width : null,
      note: s.querySelector('.pc-note').textContent.trim(), sub: s.querySelector('.pc-sub') ? s.querySelector('.pc-sub').textContent.trim() : null,
    })),
    zones: panel.querySelectorAll('#pcZones .zc-zone').length,
    assisted: text('.pc-h:nth-of-type(n) span') && [...panel.querySelectorAll('.pc-h span')].map(s => s.textContent.trim()).find(s => /assisted/.test(s)) || null,
    splits: [...panel.querySelectorAll('#pcSplits tbody tr')].map(tr => [...tr.children].map(td => td.textContent.trim())),
    games: [...panel.querySelectorAll('#pcGames tbody tr')].map(tr => [...tr.children].map(td => td.textContent.trim())),
    compareHref: panel.querySelector('#pcCompareGo') ? panel.querySelector('#pcCompareGo').getAttribute('href') : null,
    addPressed: panel.querySelector('#pcCompareAdd') ? panel.querySelector('#pcCompareAdd').getAttribute('aria-pressed') : null,
    prevOff: panel.querySelector('.pc-step[data-step="-1"]') ? panel.querySelector('.pc-step[data-step="-1"]').disabled : null,
    address: new URL(location.href).searchParams.get('card'),
  };
});

// What the card for one player should say, from the files.
function holdCard(label, shown, p) {
  expect(`${label}: name`, shown.name, p.name);
  expect(`${label}: team`, shown.team, p.t.name);
  hold(`${label}: the level line "${shown.level}" does not give the team's rank ${p.t.rank} of ${pool.teams.length}`,
    p.t.rank == null || shown.level.startsWith(`Team rated ${ordinal(p.t.rank)} of ${pool.teams.length}`));
  if (p.cls) hold(`${label}: no chip for his class`, shown.chips.includes(CLASS_NAMES[p.cls] || p.cls));
  if (p.ht != null) hold(`${label}: no chip for his height`, shown.chips.includes(feet(p.ht)));
  hold(`${label}: no chip for his games and starts`, shown.chips.some(c => c.startsWith(`${p.gp} game`) && c.includes(`${p.gs} start`)));
  expect(`${label}: rating tiles`, shown.tiles, TILES.map(id => [id, fmt(p[id], id)]));
  expect(`${label}: the ten bars`, shown.bars.map(b => [b.id, b.value, b.width]),
    BARS.map(id => [id, fmt(p[id], id), p.p[id] == null ? null : p.p[id] + '%']));
  const three = shown.bars.find(b => b.id === 'fg3Pct');
  expect(`${label}: threes made and tried`, three.sub, `(${p.fg3m}-${p.fg3a})`);
  shown.bars.forEach(b => {
    const pct = p.p[b.id];
    if (pct != null) hold(`${label}: ${b.id} note "${b.note}" does not say ${ordinal(pct)} percentile`, b.note.startsWith(ordinal(pct) + ' percentile'));
  });
  expect(`${label}: address`, shown.address, String(p.id));
}

function holdGames(label, shown, p) {
  const log = logOf(p.id);
  const top150 = log.filter(g => g.rank != null && g.rank <= 150), top50 = log.filter(g => g.rank != null && g.rank <= 50);
  expect(`${label}: season games`, shown.splits[0][1], String(p.gp));
  expect(`${label}: season points a game`, shown.splits[0][3], perGame(log, 'pts'));
  expect(`${label}: season rebounds a game`, shown.splits[0][4], perGame(log, 'reb'));
  expect(`${label}: season threes`, shown.splits[0][7], `${p.fg3m}-${p.fg3a}`);
  const ts = total(log, 'fga') + 0.44 * total(log, 'fta') > 0 ? (100 * total(log, 'pts') / (2 * (total(log, 'fga') + 0.44 * total(log, 'fta')))).toFixed(1) : '—';
  expect(`${label}: season true shooting`, shown.splits[0][6], ts);
  hold(`${label}: season true shooting ${ts} is not the pool's ${p.tsPct}`, p.tsPct == null || Math.abs(Number(ts) - p.tsPct) <= 0.051);
  expect(`${label}: games against the top 150`, shown.splits[1][1], String(top150.length));
  if (top150.length) expect(`${label}: points a game against the top 150`, shown.splits[1][3], perGame(top150, 'pts'));
  expect(`${label}: games against the top 50`, shown.splits[2][1], String(top50.length));
  const recent = log.slice(-5).reverse();
  expect(`${label}: rows under last five games`, shown.games.length, recent.length);
  expect(`${label}: points in the last five games, newest first`, shown.games.map(r => r[3]), recent.map(g => String(g.pts)));
  expect(`${label}: minutes in the last five games`, shown.games.map(r => r[2]), recent.map(g => String(g.min)));
}

// 1. A name on the board opens that player's card.
await page.evaluateOnNewDocument(() => { try { localStorage.removeItem('hiltonhub_portal_compare'); } catch (e) {} });
await openBoard();
const rows = await page.evaluate(() => [...document.querySelectorAll('#pbTable tbody tr .pb-name')].slice(0, 3).map(a => a.dataset.card));
const [first, second] = rows.map(id => byId.get(id));
const listSize = await page.evaluate(() => Number(document.querySelector('#pbCount b').textContent.replace(/,/g, '')));
await page.click('#pbTable tbody tr .pb-name');
await cardReady();
let shown = await card();
holdCard('first row', shown, first);
expect('first row: place on the board', shown.at, `1 of ${listSize.toLocaleString()} on the board`);
expect('first row: status', shown.status, 'Watch list');
expect('first row: previous is off', shown.prevOff, true);
const zonesOf = id => (shots.players.find(x => String(x.id) === String(id)) || { zones: {} }).zones;
const located = Object.values(zonesOf(first.id)).reduce((sum, z) => sum + z[1], 0);
expect('first row: zones drawn', shown.zones, located ? 12 : 0);
if (first.astdPct != null) expect('first row: makes assisted', shown.assisted, Math.round(first.astdPct) + '% of makes assisted');
holdGames('first row', shown, first);

// 2. The arrows follow the board's order; Esc closes and hands the keyboard back.
await page.click('.pc-step[data-step="1"]');
await cardReady();
shown = await card();
holdCard('second row, by the next arrow', shown, second);
expect('second row: place on the board', shown.at, `2 of ${listSize.toLocaleString()} on the board`);
await page.keyboard.press('ArrowLeft');
await cardReady();
expect('back to the first row with the left arrow key', (await card()).name, first.name);
await page.keyboard.press('Escape');
const closed = await page.evaluate(() => ({
  hidden: document.getElementById('pcPanel').hidden, address: new URL(location.href).searchParams.get('card'),
  focus: document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.card || null : null,
  locked: document.documentElement.classList.contains('pc-open'),
}));
expect('after Esc', closed, { hidden: true, address: null, focus: String(first.id), locked: false });

// 3. The compare list: added from a card, counted on the board, carried in the link.
await page.click('#pbTable tbody tr .pb-name');
await cardReady();
await page.click('#pcCompareAdd');
let state = await page.evaluate(() => ({
  pressed: document.getElementById('pcCompareAdd').getAttribute('aria-pressed'), pill: document.getElementById('pbCompare').textContent,
  href: document.getElementById('pbCompare').getAttribute('href'), kept: localStorage.getItem('hiltonhub_portal_compare'),
}));
expect('after Add to compare list', state, { pressed: 'true', pill: 'Compare1', href: `compare.html?ids=${first.id}`, kept: JSON.stringify([String(first.id)]) });
await page.click('.pc-step[data-step="1"]');
await cardReady();
expect("the second card's Compare link", (await card()).compareHref, `compare.html?ids=${first.id},${second.id}`);
await page.click('.pc-step[data-step="-1"]');
await cardReady();
await page.click('#pcCompareAdd');
state = await page.evaluate(() => ({ pressed: document.getElementById('pcCompareAdd').getAttribute('aria-pressed'), pill: document.getElementById('pbCompare').textContent, kept: localStorage.getItem('hiltonhub_portal_compare') }));
expect('after taking him off the list again', state, { pressed: 'false', pill: 'Compare', kept: '[]' });

// 4. A card opens from its address: an Iowa State player, and a player short of the floor for threes.
const own = players.filter(p => p.t.group === 'own').sort((a, b) => b.min - a.min)[0];
await openBoard('?card=' + own.id);
await cardReady();
shown = await card();
holdCard('Iowa State player by address', shown, own);
expect('Iowa State player: status', shown.status, 'On the roster');
hold('Iowa State player: the card shows a place on a board he is not on', shown.at === '');
holdGames('Iowa State player', shown, own);
const floor = pool.meta.floors.fg3Pct;
const short = players.find(p => p.q && p.fg3Pct != null && p.fg3a < floor.min && p.t.group === 'mid');
if (short) {
  await openBoard('?card=' + short.id);
  await cardReady();
  const three = (await card()).bars.find(b => b.id === 'fg3Pct');
  expect('a percentage short of its floor', [three.width, three.note], [null, `on ${short.fg3a} attempts, ${floor.min} needed for a percentile`]);
}

// 5. The compare page.
const cmp = () => page.evaluate(() => ({
  ids: [...document.querySelectorAll('#cmpTable thead th[data-id]')].map(th => th.dataset.id),
  names: [...document.querySelectorAll('#cmpTable thead .cmp-name')].map(a => a.textContent),
  count: document.getElementById('cmpCount').textContent,
  address: new URL(location.href).searchParams.get('ids'),
  kept: localStorage.getItem('hiltonhub_portal_compare'),
  stats: Object.fromEntries([...document.querySelectorAll('#cmpTable tr[data-stat]')].map(tr => [tr.dataset.stat,
    [...tr.querySelectorAll('td')].map(td => ({ value: td.querySelector('.cmp-val').textContent.trim(), best: td.classList.contains('best'),
      pct: td.querySelector('.cmp-pct') ? td.querySelector('.cmp-pct').textContent : null }))])),
  lines: Object.fromEntries([...document.querySelectorAll('#cmpTable tr[data-line]')].map(tr => [tr.dataset.line, [...tr.querySelectorAll('td')].map(td => td.textContent.trim())])),
  zones: [...document.querySelectorAll('#cmpZones .cmp-zone')].map(z => [z.dataset.id, z.querySelectorAll('.zc-zone').length]),
  ownPressed: [...document.querySelectorAll('#cmpOwn [aria-pressed="true"]')].map(b => b.dataset.id),
  rowsOff: document.querySelectorAll('#cmpList .cmp-row:disabled').length, rows: document.querySelectorAll('#cmpList .cmp-row').length,
  tagged: [...document.querySelectorAll('#cmpTable thead th[data-id]')].filter(th => th.querySelector('.cmp-tag.own')).map(th => th.dataset.id),
}));
const cmpReady = n => page.waitForFunction(count => document.querySelectorAll('#cmpTable thead th[data-id]').length === count
  && (count === 0 || (document.querySelector('#cmpTable tr[data-line]') && !/Loading/.test(document.getElementById('cmpZones').textContent))), { timeout: 30000 }, n);
const trio = [own, first, second];
await page.goto(`${base}/compare.html?ids=${trio.map(p => p.id).join(',')}`, { waitUntil: 'networkidle2', timeout: 60000 });
await cmpReady(3);
let view = await cmp();
expect('compare: players, in the order asked for', view.ids, trio.map(p => String(p.id)));
expect('compare: names', view.names, trio.map(p => p.name));
expect('compare: the list is kept in the browser', view.kept, JSON.stringify(trio.map(p => String(p.id))));
expect('compare: the Iowa State player is tagged', view.tagged, [String(own.id)]);
expect('compare: his button is pressed', view.ownPressed, [String(own.id)]);
const lowerIsBetter = new Set(pool.meta.lowerIsBetter);
Object.keys(SHAPE).forEach(id => {
  expect(`compare: ${id}`, view.stats[id].map(c => c.value), trio.map(p => fmt(p[id], id)));
  expect(`compare: ${id} percentiles`, view.stats[id].map(c => c.pct), trio.map(p => (p.p[id] == null ? null : ordinal(p.p[id]))));
  // The best number in the row, by the page's rule: a percentage short of its floor does not count, and a tie marks nobody.
  const floorOf = pool.meta.floors[id];
  const fair = trio.filter(p => p[id] != null && !(floorOf && p[floorOf.field] < floorOf.min));
  let want = trio.map(() => false);
  if (fair.length >= 2 && id !== 'fg3a100') {
    const top = fair.reduce((best, p) => ((lowerIsBetter.has(id) ? p[id] < best[id] : p[id] > best[id]) ? p : best));
    if (fair.filter(p => p[id] === top[id]).length === 1) want = trio.map(p => p === top);
  }
  expect(`compare: ${id} best mark`, view.stats[id].map(c => c.best), want);
});
const logs = trio.map(p => logOf(p.id));
expect('compare: points a game', view.lines['season.ppg'], logs.map(l => perGame(l, 'pts')));
expect('compare: games against the top 150', view.lines['top150.g'], logs.map(l => String(l.filter(g => g.rank != null && g.rank <= 150).length)));
expect('compare: points a game, last five', view.lines['last5.ppg'], logs.map(l => perGame(l.slice(-5), 'pts')));
expect('compare: a zone map each', view.zones, trio.map(p => [String(p.id), Object.values(zonesOf(p.id)).reduce((s, z) => s + z[1], 0) ? 12 : 0]));

// Remove one, add one by search, fill the list to five.
await page.click(`#cmpTable [data-drop="${second.id}"]`);
await cmpReady(2);
view = await cmp();
expect('compare: after removing a player', [view.ids, view.address], [[String(own.id), String(first.id)], `${own.id},${first.id}`]);
await page.$eval('#cmpSearch', (el, value) => { el.value = value; el.dispatchEvent(new Event('input', { bubbles: true })); }, second.name);
await page.click(`#cmpList .cmp-row[data-id="${second.id}"]`);
await cmpReady(3);
expect('compare: after adding him back by search', (await cmp()).ids, [String(own.id), String(first.id), String(second.id)]);
await page.$eval('#cmpSearch', el => { el.value = ''; el.dispatchEvent(new Event('input', { bubbles: true })); });
for (let n = 4; n <= 5; n++) {
  await page.click('#cmpList .cmp-row[aria-pressed="false"]');
  await cmpReady(n);
}
view = await cmp();
hold(`compare: with five players ${view.rows - view.rowsOff} rows of the list can still be pressed, not 0 unpicked ones`,
  await page.evaluate(() => [...document.querySelectorAll('#cmpList .cmp-row')].every(b => b.disabled || b.getAttribute('aria-pressed') === 'true')));
hold('compare: the count line does not say the list is full', /5 of 5 players/.test(view.count));
await page.click('#cmpClear');
await cmpReady(0);
expect('compare: after Clear', [(await cmp()).ids, await page.evaluate(() => localStorage.getItem('hiltonhub_portal_compare'))], [[], '[]']);
await page.goto(`${base}/compare.html?add=${first.id}`, { waitUntil: 'networkidle2', timeout: 60000 });
await cmpReady(1);
expect('compare: ?add= puts a player on the list', (await cmp()).ids, [String(first.id)]);

// 6. The portal header on the profile.
await page.goto(`${base}/player.html?pid=${first.id}&name=${encodeURIComponent(first.name)}`, { waitUntil: 'networkidle2', timeout: 60000 });
await page.waitForSelector('#portalHeaderStrip', { timeout: 20000 });
const header = await page.evaluate(() => ({
  tiles: [...document.querySelectorAll('#portalHeaderStrip .pc-tile')].map(t => [t.dataset.stat, t.querySelector('.pc-tile-val').textContent.trim()]),
  chips: [...document.querySelectorAll('#portalHeaderStrip .pc-chip')].map(c => c.textContent.trim()),
  links: [...document.querySelectorAll('#portalHeaderStrip .pc-btn')].map(a => a.getAttribute('href')),
  status: document.querySelector('#portalHeaderStrip .pc-status').textContent,
  marked: document.documentElement.classList.contains('has-portal-header'),
}));
expect('profile header: ratings', header.tiles, TILES.map(id => [id, fmt(first[id], id)]));
expect('profile header: links', header.links, [`portal.html?card=${first.id}`, `compare.html?add=${first.id}`]);
expect('profile header: status', header.status, 'Watch list');
hold('profile header: no chip for the team rank', header.chips.includes(`Team rated ${ordinal(first.t.rank)} of ${pool.teams.length}`));
hold('profile header: the page is not marked as carrying it', header.marked);

// 7. Phone width.
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await openBoard('?card=' + first.id);
await cardReady();
const phone = await page.evaluate(() => {
  const panel = document.getElementById('pcPanel'), body = panel.querySelector('.pc-body');
  return { panel: Math.round(panel.getBoundingClientRect().width), window: window.innerWidth, inner: body.scrollWidth - body.clientWidth };
});
hold(`at 390 wide the card is ${phone.panel} wide in a ${phone.window} window`, phone.panel === phone.window);
hold(`at 390 wide the card scrolls sideways by ${phone.inner}`, phone.inner <= 1);
await page.goto(`${base}/compare.html?ids=${own.id},${first.id}`, { waitUntil: 'networkidle2', timeout: 60000 });
await cmpReady(2);
const phoneCmp = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
hold(`at 390 wide the compare page is ${phoneCmp[0]} wide and scrolls sideways`, phoneCmp[0] <= phoneCmp[1] + 1);

await browser.close();
errors.forEach(e => problems.push('script error: ' + e));
problems.forEach(p => console.log('FAIL  ' + p));
console.log(problems.length ? `\n${problems.length} problem${problems.length === 1 ? '' : 's'} in ${checks} checks.`
  : `Player card and compare: ${checks} checks passed for ${season}`
    + ` (cards for ${first.name}, ${second.name} and ${own.name}${short ? ', floor note for ' + short.name : ''}; `
    + (staffMain ? `staff rating ${staffMain.label} leads` : 'no staff columns file') + (status && status.through ? `; data through ${status.through}` : '') + ').');
process.exit(problems.length ? 1 : 0);
