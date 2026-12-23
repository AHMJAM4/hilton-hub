// Check that a game's four factors are the same on every page that shows them.
//
//   node tools/check_four_factors.mjs http://localhost:8000 [season] [--games N]
//
// For each Iowa State game of the season it opens the in-season recap, the box score and the game
// report, reads the eight numbers and eight percentiles each page shows, and checks them against
// numbers worked out here from the game file's records with the pipeline's definitions:
//   eFG% = (FGM + 0.5 x 3PM) / FGA      TOV% = turnovers / possessions
//   ORB% = offensive rebounds / (offensive rebounds + the other team's defensive rebounds)
//   FT rate = FTA / FGA
// and against the Division I single-game spread in the same file, read from Iowa State's side.
// It exits with 1 when any page disagrees.
import puppeteer from 'puppeteer-core';

const base = (process.argv[2] || 'http://localhost:8000').replace(/\/$/, '');
const season = process.argv[3] && !process.argv[3].startsWith('--') ? process.argv[3] : '2026-27';
const at = process.argv.indexOf('--games');
const limit = at > 0 ? Number(process.argv[at + 1]) : Infinity;
const KEYS = ['efg', 'tov', 'orb', 'ftr'];

const file = await (await fetch(`${base}/data/shot_charts_${season}.json`)).json();
const norms = file.gameNorms || {};

function expected(gid) {
  const of = rows => (rows || []).filter(r => String(r.gid) === String(gid));
  const poss = of(file.poss), shots = of(file.shots), fts = of(file.fts), tovs = of(file.turnovers);
  const out = {};
  for (const side of ['off', 'def']) {
    const p = poss.filter(r => r.side === side), s = shots.filter(r => r.side === side);
    const fgm = s.filter(r => Number(r.made) === 1).length, fg3m = s.filter(r => Number(r.made) === 1 && Number(r.val) === 3).length;
    const orb = p.reduce((a, r) => a + (r.oreb || 0), 0), drb = p.reduce((a, r) => a + (r.dreb || 0), 0);
    const value = {
      efg: (fgm + 0.5 * fg3m) / s.length, tov: tovs.filter(r => r.side === side).length / p.length,
      orb: orb / (orb + drb), ftr: fts.filter(r => r.side === side).length / s.length,
    };
    out[side] = KEYS.map(key => ({ value: (value[key] * 100).toFixed(1), pct: percentile(key, value[key], side) }));
  }
  return out;
}

// The normal curve the pages use, written out again here so the check does not lean on the page's code.
function percentile(key, value, side) {
  const n = norms[key];
  if (!n || !(n.sd > 0)) return null;
  let z = (value - n.mean) / n.sd;
  if ((key === 'tov') !== (side === 'def')) z = -z;
  const t = 1 / (1 + 0.2316419 * Math.abs(z)), d = 0.3989423 * Math.exp(-z * z / 2);
  const tail = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
  return Math.max(1, Math.min(99, Math.round((z > 0 ? 1 - tail : tail) * 100)));
}

// Each reader returns {off: [{value, pct} x 4], def: [...]} as the page prints them, or null.
const READERS = {
  recap: () => {
    const table = [...document.querySelectorAll('#lastGameRecapContent table')].find(t => /EFG%/.test(t.innerText) && /Opponent/.test(t.innerText));
    if (!table) return null;
    const row = label => {
      const tr = [...table.querySelectorAll('tr')].find(r => r.cells[0] && r.cells[0].innerText.trim() === label);
      return tr ? [...tr.cells].slice(1).map(td => ({ pct: td.children[0].innerText.replace('%', '').trim(), value: td.children[1].innerText.replace('%', '').trim() })) : null;
    };
    return { off: row('Team'), def: row('Opponent') };
  },
  boxscore: () => {
    const grids = [...document.querySelectorAll('.ff-tiles')];
    if (grids.length !== 2) return null;
    const read = grid => [...grid.children].map(tile => ({ pct: tile.children[1].innerText.replace('%', '').trim(), value: tile.children[2].innerText.replace('%', '').trim() }));
    return { off: read(grids[0]), def: read(grids[1]) };
  },
  report: () => {
    const rows = [...document.querySelectorAll('.ff-grid .ff-row')];
    if (rows.length !== 2) return null;
    const read = row => [...row.querySelectorAll('.ff-box')].map(box => ({ value: box.children[1].innerText.replace('%', '').trim(), pct: box.children[2].innerText.replace(/\D/g, '') }));
    return { off: read(rows[0]), def: read(rows[1]) };
  },
};

const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || '/opt/pw-browsers/chromium', headless: true, args: ['--no-sandbox'] });
let checks = 0;
const problems = [];
const games = file.games.slice(0, limit);
for (const game of games) {
  const want = expected(game.id);
  for (const [name, url] of [['recap', 'inseason.html'], ['boxscore', `boxscore.html?season=${season}&game=${game.id}`], ['report', `report.html?season=${season}&game=${game.id}`]]) {
    const page = await browser.newPage();
    await page.setViewport({ width: 1500, height: 1000 });
    if (name === 'recap') await page.evaluateOnNewDocument(s => { try { localStorage.setItem('hiltonhub_season', s); } catch (e) {} }, season);
    await page.goto(`${base}/${url}`, { waitUntil: 'networkidle2', timeout: 60000 }).catch(() => {});
    if (name === 'recap') {
      // The recap opens on the latest game: pick this game from its menu.
      await page.waitForSelector('#lastGameRecapContent select', { timeout: 20000 }).catch(() => {});
      await page.evaluate((games, id) => {
        const select = document.querySelector('#lastGameRecapContent select');
        if (!select) return;
        const played = [...select.options].filter(o => !/\[PREVIEW\]/.test(o.textContent));
        // Options run newest first, the same order as the file's games.
        const option = played[games.findIndex(g => g.id === id)];
        if (option) { select.value = option.value; select.dispatchEvent(new Event('change')); }
      }, file.games.map(g => ({ id: g.id })), game.id);
    }
    await page.waitForFunction(reader => { try { const r = (0, eval)('(' + reader + ')')(); return !!(r && r.off && r.def); } catch (e) { return false; } }, { timeout: 20000 }, READERS[name].toString()).catch(() => {});
    await new Promise(r => setTimeout(r, name === 'recap' ? 1200 : 300));
    const shown = await page.evaluate(reader => (0, eval)('(' + reader + ')')(), READERS[name].toString());
    await page.close();
    for (const side of ['off', 'def']) {
      KEYS.forEach((key, i) => {
        checks += 2;
        const got = shown && shown[side] && shown[side][i];
        const need = want[side][i];
        if (!got) { problems.push(`${game.date} ${game.opp} ${name}: no ${key} shown for the ${side === 'off' ? 'Iowa State' : 'opponent'} row`); return; }
        if (got.value !== need.value) problems.push(`${game.date} ${game.opp} ${name} ${side} ${key}: shows ${got.value}, the records give ${need.value}`);
        if (String(got.pct) !== String(need.pct ?? '')) problems.push(`${game.date} ${game.opp} ${name} ${side} ${key}: percentile ${got.pct}, expected ${need.pct}`);
      });
    }
  }
}
await browser.close();
console.log(`four factors: ${games.length} games of ${season} on 3 pages, ${checks} checks, ${problems.length} problems`);
for (const line of problems.slice(0, 40)) console.log('  ' + line);
process.exit(problems.length ? 1 : 0);
