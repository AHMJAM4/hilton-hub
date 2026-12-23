// What the portal pages share: the pool file (data/portal_pool_<season>.json) turned into
// one object per player, the columns a page can show, each player's earlier seasons
// (data/portal_careers_<season>.json), and the two league files the player card and the
// compare page read a single player's shots and games from.
//
// The board (js/portal-board.js), the player card (js/portal-card.js), the compare page
// (js/portal-compare.js) and the header on the profile (js/portal-header.js) all go through
// this file, so a number and its percentile are the same on every one of them.
(function () {
  'use strict';
  const SITE = window.SITE || (window.SITE = {});

  // Every stat column a portal page can show. digits: decimals printed. sub: the makes and
  // attempts printed under a percentage. A column without `pct` gets no percentile bar.
  const COLS = [
    { id: 'bpm', label: 'BPM', group: 'Rating', digits: 1, pct: true, signed: true,
      tip: 'Box plus-minus, an estimate: points per 100 possessions better than an average Division I player' },
    { id: 'obpm', label: 'OBPM', group: 'Rating', digits: 1, pct: true, signed: true, tip: 'The offensive part of box plus-minus' },
    { id: 'dbpm', label: 'DBPM', group: 'Rating', digits: 1, pct: true, signed: true, tip: 'The defensive part of box plus-minus' },
    { id: 'gp', label: 'GP', group: 'Role', digits: 0, tip: 'Games played against Division I teams' },
    { id: 'gs', label: 'GS', group: 'Role', digits: 0, tip: 'Games started' },
    { id: 'min', label: 'MIN', group: 'Role', digits: 0, tip: 'Minutes played' },
    { id: 'mpg', label: 'MPG', group: 'Role', digits: 1, tip: 'Minutes per game' },
    { id: 'minPct', label: 'MIN%', group: 'Role', digits: 0, pct: true, tip: "Share of the team's minutes he has played" },
    { id: 'usg', label: 'USG%', group: 'Role', digits: 1, pct: true, tip: "Share of the team's possessions he used while on the floor" },
    { id: 'pts100', label: 'PTS/100', group: 'Scoring', digits: 1, pct: true, tip: 'Points per 100 possessions on the floor' },
    { id: 'tsPct', label: 'TS%', group: 'Scoring', digits: 1, pct: true, tip: 'True shooting: points per two shooting chances, free throws included' },
    { id: 'fg2Pct', label: '2P%', group: 'Scoring', digits: 1, pct: true, sub: ['fg2m', 'fg2a'], tip: 'Two-point percentage' },
    { id: 'fg3Pct', label: '3P%', group: 'Scoring', digits: 1, pct: true, sub: ['fg3m', 'fg3a'], tip: 'Three-point percentage' },
    { id: 'fg3a100', label: '3PA/100', group: 'Scoring', digits: 1, pct: true, tip: 'Three-point attempts per 100 possessions' },
    { id: 'ftPct', label: 'FT%', group: 'Scoring', digits: 1, pct: true, sub: ['ftm', 'fta'], tip: 'Free throw percentage' },
    { id: 'ftr', label: 'FT RATE', group: 'Scoring', digits: 1, pct: true, tip: 'Free throw attempts per 100 field goal attempts' },
    { id: 'ast100', label: 'AST/100', group: 'Ball', digits: 1, pct: true, tip: 'Assists per 100 possessions' },
    { id: 'tov100', label: 'TOV/100', group: 'Ball', digits: 1, pct: true, tip: 'Turnovers per 100 possessions' },
    { id: 'astTo', label: 'AST/TO', group: 'Ball', digits: 2, pct: true, tip: 'Assists for every turnover' },
    { id: 'unastPts100', label: 'UNAST PTS/100', group: 'Ball', digits: 1, pct: true, tip: 'Points on unassisted field goals per 100 possessions' },
    { id: 'oreb100', label: 'ORB/100', group: 'Glass and defence', digits: 1, pct: true, tip: 'Offensive rebounds per 100 possessions' },
    { id: 'dreb100', label: 'DRB/100', group: 'Glass and defence', digits: 1, pct: true, tip: 'Defensive rebounds per 100 possessions' },
    { id: 'stl100', label: 'STL/100', group: 'Glass and defence', digits: 1, pct: true, tip: 'Steals per 100 possessions' },
    { id: 'blk100', label: 'BLK/100', group: 'Glass and defence', digits: 1, pct: true, tip: 'Blocks per 100 possessions' },
    { id: 'astPct', label: 'AST%', group: 'Rates', digits: 1, pct: true, tip: "Assists on his teammates' made field goals while he was on the floor" },
    { id: 'tovPct', label: 'TOV%', group: 'Rates', digits: 1, pct: true, tip: 'Turnovers per 100 plays he used' },
    { id: 'orbPct', label: 'ORB%', group: 'Rates', digits: 1, pct: true, tip: 'Share of the available offensive rebounds he got while on the floor' },
    { id: 'drbPct', label: 'DRB%', group: 'Rates', digits: 1, pct: true, tip: 'Share of the available defensive rebounds he got while on the floor' },
    { id: 'trbPct', label: 'TRB%', group: 'Rates', digits: 1, pct: true, tip: 'Share of all available rebounds he got while on the floor' },
    { id: 'stlPct', label: 'STL%', group: 'Rates', digits: 1, pct: true, tip: "Steals per 100 of the opponents' possessions while he was on the floor" },
    { id: 'blkPct', label: 'BLK%', group: 'Rates', digits: 1, pct: true, tip: "Blocks per 100 of the opponents' two-point attempts while he was on the floor" },
    { id: 'netRtg', label: 'NET ON', group: 'Impact', digits: 1, pct: true, signed: true, tip: "The team's points per 100 possessions, scored minus allowed, with him on the floor" },
    { id: 'onOff', label: 'ON/OFF', group: 'Impact', digits: 1, pct: true, signed: true, tip: 'That number with him on the floor minus the same number with him off it' },
    { id: 'poss', label: 'POSS', group: 'Impact', digits: 0, tip: 'Possessions he was on the floor for' },
  ];
  const STAFF_ID = /^staff_[a-z0-9_]+$/;       // the only names a staff column may go by
  const POSITION_NAMES = { PG: 'point guards', SG: 'shooting guards', SF: 'small forwards', PF: 'power forwards', C: 'centers' };
  const CLASS_NAMES = { Fr: 'Freshman', So: 'Sophomore', Jr: 'Junior', Sr: 'Senior' };
  const COMPARE_MAX = 5;
  const COMPARE_KEY = 'hiltonhub_portal_compare';

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  const feet = inches => inches == null ? '' : Math.floor(inches / 12) + '-' + (Math.round(inches) % 12);
  const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');

  function fmt(value, col) {
    if (value == null) return '—';
    const text = Number(value).toFixed(col.digits == null ? 1 : col.digits);
    return col.signed && value > 0 ? '+' + text : text;
  }

  // One object per player: the file's fields by name, .t his team, .p his percentiles by field.
  function build(pool) {
    const F = pool.fields, P = pool.pctFields;
    return pool.players.map((row, i) => {
      const p = {};
      F.forEach((name, at) => { p[name] = row[at]; });
      p.t = pool.teams[p.team];
      p.p = {};
      P.forEach((name, at) => { p.p[name] = pool.pct[i][at]; });
      return p;
    });
  }

  // Lay the staff's own columns (data/staff_columns_<season>.json, optional and kept out of
  // the repository) over the players. Returns the columns added, which now lead COLS.
  function overlay(pool, players, extra) {
    if (!extra || extra.season !== pool.season || !Array.isArray(extra.columns) || !extra.players) return [];
    const known = new Set(COLS.map(c => c.id));
    const added = extra.columns.map((c, at) => ({
      id: String(c.id), label: String(c.label), group: String(extra.title || 'Staff'),
      digits: Math.min(4, Math.max(0, Math.round(Number(c.digits) || 0))),
      pct: true, signed: !!c.signed, lower: !!c.lowerIsBetter, tip: String(c.tip || ''), staff: true, main: !!c.main, at,
    })).filter(c => STAFF_ID.test(c.id) && !known.has(c.id));
    if (!added.length) return [];
    const number = v => (typeof v === 'number' && Number.isFinite(v) ? v : null);
    players.forEach(p => {
      const values = extra.players[p.id], ranks = extra.pct ? extra.pct[p.id] : null;
      added.forEach(c => {
        p[c.id] = values ? number(values[c.at]) : null;
        p.p[c.id] = ranks ? number(ranks[c.at]) : null;
      });
    });
    COLS.unshift(...added);
    return added;
  }

  // The numbers of a player's last season that the board can show as columns of their own.
  const LAST_SEASON_COLS = ['bpm', 'minPct', 'usg', 'pts100', 'tsPct', 'fg3Pct'];
  const LAST = 'ly_';                         // what those columns' names start with

  // Lay each player's earlier seasons (data/portal_careers_<season>.json, optional) on him as
  // .prev: a list of lines, newest first. A line reads like a player (line.bpm, line.p.bpm,
  // line.t for the team he was on) and adds line.season and a per-game line (ppg, rpg, apg).
  // The newest of those seasons also becomes columns ("25-26 BPM"), added after the others.
  // Returns { seasons, cols }; both are empty without the file.
  function history(pool, players, file) {
    players.forEach(p => { p.prev = []; });
    const seasons = file && file.meta && Array.isArray(file.meta.seasons) ? file.meta.seasons : [];
    if (!file || file.season !== pool.season || !seasons.length || !file.players) return { seasons: [], cols: [] };
    const F = file.fields, P = file.pctFields;
    players.forEach(p => {
      const rows = file.players[p.id], ranks = (file.pct && file.pct[p.id]) || [];
      if (!rows) return;
      p.prev = rows.map((row, n) => {
        const line = { p: {} };
        F.forEach((name, at) => { line[name] = row[at]; });
        line.season = seasons[line.season];
        line.t = file.teams[line.team] || {};
        P.forEach((name, at) => { line.p[name] = ranks[n] && ranks[n][at] != null ? ranks[n][at] : null; });
        return line;
      });
    });
    const last = seasons[0], short = last.slice(2);
    const known = new Set(COLS.map(c => c.id));
    const cols = LAST_SEASON_COLS.map(id => COLS.find(c => c.id === id)).filter(Boolean).map(c => ({
      ...c, id: LAST + c.id, label: short + ' ' + c.label, group: 'Last season (' + last + ')', of: c.id, last,
      sub: c.sub ? c.sub.map(name => LAST + name) : undefined, main: false, staff: false,
      tip: 'In ' + last + ', with the team he played for then' + (c.id === 'minPct' ? '' : "; blank when he played under a fifth of that team's minutes") + '. ' + (c.tip || ''),
    })).filter(c => !known.has(c.id));
    // A column is left blank for a season he spent outside his team's rotation: a rating on a few
    // minutes would lead every sort. His share of the minutes is always shown, and the card and
    // .prev still hold the whole line.
    players.forEach(p => {
      const line = p.prev[0] && p.prev[0].season === last ? p.prev[0] : null;
      cols.forEach(c => {
        const shown = line && (line.q || c.of === 'minPct');
        p[c.id] = shown ? line[c.of] : null;
        p.p[c.id] = shown ? line.p[c.of] : null;
        (c.sub || []).forEach(name => { p[name] = shown ? line[name.slice(LAST.length)] : null; });
      });
    });
    // A percentage on too few attempts has no percentile in that season either.
    cols.forEach(c => {
      const floor = pool.meta.floors && pool.meta.floors[c.of];
      if (floor) pool.meta.floors[c.id] = { field: LAST + floor.field, min: floor.min };
    });
    COLS.push(...cols);
    return { seasons, cols };
  }

  // What the staff's own columns are and how many players they reach, for the foot of a page.
  function staffNote(staff) {
    if (!staff) return '';
    const m = staff.match || {};
    const day = /^\d{4}-\d{2}-\d{2}/.test(staff.asOf || '') ? new Date(staff.asOf.slice(0, 10) + 'T12:00:00') : null;
    return '<p><b>' + esc(staff.title || 'Staff columns') + '.</b> ' + esc(staff.footnote || '')
      + (m.rotation ? ' Matched to ' + Number(m.rotationWithValue).toLocaleString() + ' of the ' + Number(m.rotation).toLocaleString() + ' Division I rotation players.' : '')
      + (day ? ' Numbers as of ' + day.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) + '.' : '') + '</p>';
  }

  const json = name => fetch(name).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  // The staff's file is optional: a site without one answers 404, and the page goes on without it.
  const optional = name => fetch(name).then(r => (r.ok ? r.json() : null)).catch(() => null);

  // The pool for a season, ready to draw. { pool, players, byId, staff, staffCols, main, past }
  // staff is the staff file when its columns were laid on, main the column it marks as the
  // main rating (or null), past the earlier seasons laid on the players ({ seasons, cols }).
  function load(season) {
    return Promise.all([json('data/portal_pool_' + season + '.json'), optional('data/staff_columns_' + season + '.json'),
      optional('data/portal_careers_' + season + '.json')])
      .then(([pool, extra, careers]) => {
        const players = build(pool);
        const staffCols = overlay(pool, players, extra);
        const past = history(pool, players, careers);
        const byId = new Map(players.map(p => [String(p.id), p]));
        if (SITE.learnTeams) SITE.learnTeams(pool.teams);
        return { pool, players, byId, staff: staffCols.length ? extra : null, staffCols, main: staffCols.find(c => c.main) || null, past };
      });
  }

  // ------------------------------------------------------------ game logs
  // data/league_games_<season>.json holds every player's line in every game between two
  // Division I teams. It is fetched the first time a card or the compare page asks.
  const gameFiles = {};
  function games(season) {
    if (!gameFiles[season]) {
      gameFiles[season] = json('data/league_games_' + season + '.json').then(file => {
        const PF = file.playerFields, TF = file.teamFields;
        const at = Object.fromEntries(PF.map((name, i) => [name, i]));
        const tAt = Object.fromEntries(TF.map((name, i) => [name, i]));
        const teamGame = new Map();
        file.teamGames.forEach(row => teamGame.set(row[tAt.game] + ':' + row[tAt.team], row));
        const byPlayer = new Map();
        file.playerGames.forEach(row => {
          const id = String(file.players[row[at.player]][0]);
          if (!byPlayer.has(id)) byPlayer.set(id, []);
          byPlayer.get(id).push(row);
        });
        let last = '';
        file.games.forEach(g => { if (g[1] > last) last = g[1]; });
        return { file, at, tAt, teamGame, byPlayer, last };
      }).catch(err => { delete gameFiles[season]; throw err; });
    }
    return gameFiles[season];
  }

  const sum = (rows, key) => rows.reduce((total, r) => total + (r[key] || 0), 0);
  // A set of game lines as one per-game line.
  function line(rows) {
    const n = rows.length;
    if (!n) return { g: 0 };
    const pts = sum(rows, 'pts'), fga = sum(rows, 'fga'), fta = sum(rows, 'fta');
    const chances = 2 * (fga + 0.44 * fta);
    return {
      g: n, mpg: sum(rows, 'min') / n, ppg: pts / n, rpg: sum(rows, 'reb') / n, apg: sum(rows, 'ast') / n,
      ts: chances > 0 ? 100 * pts / chances : null, fg3m: sum(rows, 'fg3m'), fg3a: sum(rows, 'fg3a'),
    };
  }

  // One player's games, oldest first, each with its opponent and that opponent's place in
  // the site's ratings, and his line for the season, against the top 150 and top 50, and over
  // his last five games.
  function gameLog(log, pool, id) {
    const rows = log.byPlayer.get(String(id)) || [];
    const rank = new Map(pool.teams.map(t => [String(t.id), t]));
    const locations = (log.file.meta && log.file.meta.locations) || ['Home', 'Away', 'Neutral'];
    const { at, tAt, file } = log;
    const out = rows.map(r => {
      const mine = log.teamGame.get(r[at.game] + ':' + r[at.team]);
      const oppAt = mine ? mine[tAt.opp] : null;
      const theirs = oppAt == null ? null : log.teamGame.get(r[at.game] + ':' + oppAt);
      const opp = oppAt == null ? null : file.teams[oppAt];
      const rated = opp ? rank.get(String(opp[0])) : null;
      return {
        date: file.games[r[at.game]][1],
        opp: opp ? opp[1] : '', oppName: rated ? rated.name : (opp ? opp[1] : ''), oppRank: rated ? rated.rank : null,
        loc: mine ? locations[mine[tAt.loc]] : '', win: mine ? !!mine[tAt.win] : null,
        teamPts: mine ? mine[tAt.pts] : null, oppPts: theirs ? theirs[tAt.pts] : null,
        min: r[at.min], pts: r[at.pts], fgm: r[at.fgm], fga: r[at.fga], fg3m: r[at.fg3m], fg3a: r[at.fg3a],
        ftm: r[at.ftm], fta: r[at.fta], reb: r[at.oreb] + r[at.dreb], ast: r[at.ast], stl: r[at.stl], blk: r[at.blk], tov: r[at.tov],
      };
    }).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
    const against = top => out.filter(g => g.oppRank != null && g.oppRank <= top);
    return { rows: out, season: line(out), top150: line(against(150)), top50: line(against(50)), last5: line(out.slice(-5)) };
  }

  // ---------------------------------------------------------------- shots
  // data/league_lite_shots_<season>.json holds every player's makes and attempts by zone
  // and Division I's totals. Also fetched on first use.
  const shotFiles = {};
  function shots(season) {
    if (!shotFiles[season]) {
      shotFiles[season] = json('data/league_lite_shots_' + season + '.json').then(file => ({
        league: file.leagueZones || {},
        byId: new Map((file.players || []).map(p => [String(p.id), p.zones || {}])),
      })).catch(err => { delete shotFiles[season]; throw err; });
    }
    return shotFiles[season];
  }

  // The zone map for one player against Division I's average, as HTML, or '' when he has
  // no shot with a recorded location. Needs js/zone-chart.js on the page.
  function zoneChart(shotData, player) {
    const zones = shotData.byId.get(String(player.id)) || {};
    let made = 0, tried = 0;
    Object.values(zones).forEach(([m, a]) => { made += m; tried += a; });
    if (!tried || !SITE.zoneChart) return '';
    const list = SITE.zoneChart.leagueZones.map(cfg => {
      const [m, a] = zones[cfg.name] || [0, 0];
      const [lm, la] = shotData.league[cfg.name] || [0, 0];
      const bench = la > 0 ? 100 * lm / la : null;
      return {
        name: cfg.name, d: cfg.d, lx: cfg.lx, ly: cfg.ly, edge: cfg.edge, made: m, att: a,
        share: 100 * a / tried, bench, rel: a > 0 && bench != null ? 100 * m / a - bench : null,
      };
    });
    return SITE.zoneChart.render({
      zones: list, cuts: { near: 2, far: 5 }, decimals: 0, basis: SITE.league.short + ' average',
      title: player.name + ' shots by zone',
    });
  }

  // --------------------------------------------------------- compare list
  // Up to five player ids, kept in this browser so a list built on the board is still
  // there on the compare page.
  const compare = {
    MAX: COMPARE_MAX,
    list() {
      try {
        const raw = JSON.parse(localStorage.getItem(COMPARE_KEY) || '[]');
        return Array.isArray(raw) ? raw.map(String).filter((id, i, all) => /^\d+$/.test(id) && all.indexOf(id) === i).slice(0, COMPARE_MAX) : [];
      } catch (e) { return []; }
    },
    set(ids) {
      const clean = ids.map(String).filter((id, i, all) => /^\d+$/.test(id) && all.indexOf(id) === i).slice(0, COMPARE_MAX);
      try { localStorage.setItem(COMPARE_KEY, JSON.stringify(clean)); } catch (e) { /* private window: nothing kept */ }
      return clean;
    },
    has(id) { return compare.list().includes(String(id)); },
    // Returns false when the list is already full.
    add(id) {
      const ids = compare.list();
      if (ids.includes(String(id))) return true;
      if (ids.length >= COMPARE_MAX) return false;
      compare.set([...ids, String(id)]);
      return true;
    },
    remove(id) { compare.set(compare.list().filter(x => x !== String(id))); },
    link(ids) { return 'compare.html' + (ids && ids.length ? '?ids=' + ids.map(encodeURIComponent).join(',') : ''); },
  };

  SITE.portal = {
    COLS, STAFF_ID, POSITION_NAMES, CLASS_NAMES,
    esc, feet, ordinal, fmt, build, overlay, history, staffNote, load, games, gameLog, shots, zoneChart, compare,
  };
})();
