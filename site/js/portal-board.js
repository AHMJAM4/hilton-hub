// The transfer portal board: one row per player from data/portal_pool_<season>.json,
// sorted by any column and cut down by group, need, position, size, class, team and
// any stat, by its value or by its percentile.
//
// A percentile is where a number stands among Division I rotation players at the
// same position. The pipeline works them out (pipeline/build_pool.py); this page
// only draws them, as the bar under each number.
//
// Staff can lay columns of their own over the pool (pipeline/staff_columns.py writes
// data/staff_columns_<season>.json, which is kept out of the repository). When that
// file is there its columns lead the board, and the one it marks as the main rating
// is the first column and the opening sort. Without the file the board is unchanged.
(function () {
  'use strict';

  const SEASON = new URLSearchParams(location.search).get('season') || SITE.currentSeason;
  const ROW_LIMIT = 100;                       // rows drawn before "Show all"
  const STORE = 'hiltonhub_portal_';
  const POSITION_NAMES = { PG: 'point guards', SG: 'shooting guards', SF: 'small forwards', PF: 'power forwards', C: 'centers' };
  const CLASSES = ['Fr', 'So', 'Jr', 'Sr'];
  const HEIGHTS = [];                          // 5-8 to 7-4, in inches
  for (let inches = 68; inches <= 88; inches++) HEIGHTS.push(inches);

  // Every stat column the board can show. digits: decimals printed. sub: the makes and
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
  const COL = Object.fromEntries(COLS.map(c => [c.id, c]));
  const DEFAULT_COLS = ['bpm', 'minPct', 'usg', 'pts100', 'tsPct', 'fg3Pct', 'fg3a100', 'astPct', 'tovPct', 'orbPct', 'drbPct', 'stlPct', 'blkPct', 'onOff'];
  const STAFF_ID = /^staff_[a-z0-9_]+$/;       // the only names a staff column may go by
  // Columns about who the player is, sorted like any other. Hometown can be switched off.
  const WHO = [
    { id: 'posNum', label: 'POS', tip: 'Estimated position: 1.0 is a point guard, 5.0 a center' },
    { id: 'cls', label: 'CLASS', tip: "The class ESPN lists. It does not say how much eligibility is left" },
    { id: 'ht', label: 'HT', tip: 'Listed height' },
    { id: 'wt', label: 'WT', tip: 'Listed weight' },
  ];

  // The needs that come with the board. Each is a set of the filters below; its rule is printed when it is on.
  const NEEDS = [
    { id: 'shooting-wing', label: 'Shooting wing',
      set: { pos: ['SG', 'SF'], htMin: 76, stats: [['fg3Pct', 'value', '>=', 36], ['fg3a', 'value', '>=', 25], ['fg3a100', 'value', '>=', 8]] } },
    { id: 'lead-guard', label: 'Lead guard',
      set: { pos: ['PG', 'SG'], stats: [['astPct', 'value', '>=', 22], ['astTo', 'value', '>=', 1.5]] } },
    { id: 'rim-protector', label: 'Rim protector',
      set: { pos: ['PF', 'C'], htMin: 80, stats: [['blkPct', 'value', '>=', 5], ['drbPct', 'value', '>=', 15]] } },
    { id: 'rebounder', label: 'Rebounder',
      set: { stats: [['trbPct', 'pct', '>=', 80], ['orbPct', 'pct', '>=', 60]] } },
    { id: 'ball-pressure', label: 'Ball pressure',
      set: { pos: ['PG', 'SG', 'SF'], stats: [['stlPct', 'pct', '>=', 80]] } },
  ];
  // Fields a stat filter can use beyond the stat columns.
  const EXTRA_FILTER_FIELDS = [
    { id: 'fg3a', label: '3PA', digits: 0 }, { id: 'fg2a', label: '2PA', digits: 0 }, { id: 'fta', label: 'FTA', digits: 0 },
    { id: 'ht', label: 'Height (inches)', digits: 0, pct: true }, { id: 'wt', label: 'Weight', digits: 0, pct: true },
  ];
  const FILTER_FIELDS = [...COLS, ...EXTRA_FILTER_FIELDS];
  const FILTER_FIELD = Object.fromEntries(FILTER_FIELDS.map(f => [f.id, f]));

  let pool = null;            // the file
  let staff = null;           // the staff's own columns, when their file is there
  let players = [];           // one object per player, with .t (his team) and .p (his percentiles by field)
  let shown = [];             // the players that pass the filters, in sorted order
  let showAll = false;

  const blank = () => ({
    group: 'mid', small: false, search: '', pos: [], posMin: null, posMax: null, htMin: null, htMax: null,
    cls: [], conf: '', rankMax: null, minMin: null, stats: [], need: null,
  });
  let state = blank();
  let sort = { key: 'bpm', dir: -1 };
  let firstCols = DEFAULT_COLS;                // the first set, with the staff's main rating in front when there is one
  let cols = load('cols', null);               // settled in start(), once every column is known
  let showHome = load('home', false);
  let customNeeds = load('needs', []);

  function load(key, fallback) {
    try {
      const raw = localStorage.getItem(STORE + key);
      return raw == null ? fallback : JSON.parse(raw);
    } catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(STORE + key, JSON.stringify(value)); } catch (e) { /* private window: nothing kept */ }
  }

  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  const feet = inches => inches == null ? '' : Math.floor(inches / 12) + '-' + (Math.round(inches) % 12);
  const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');

  function fmt(value, col) {
    if (value == null) return '—';
    const text = Number(value).toFixed(col.digits == null ? 1 : col.digits);
    return col.signed && value > 0 ? '+' + text : text;
  }

  // ---------------------------------------------------------------- filters

  function passes(p) {
    const s = state;
    if (p.t.group === 'own') return false;
    if (s.group !== 'all' && p.t.group !== s.group) return false;
    if (!s.small && !p.q) return false;
    if (s.pos.length && !s.pos.includes(p.pos)) return false;
    if (s.posMin != null && !(p.posNum >= s.posMin)) return false;
    if (s.posMax != null && !(p.posNum <= s.posMax)) return false;
    if (s.htMin != null && !(p.ht >= s.htMin)) return false;
    if (s.htMax != null && !(p.ht <= s.htMax)) return false;
    if (s.cls.length && !s.cls.includes(p.cls)) return false;
    if (s.conf && p.t.conf !== s.conf) return false;
    if (s.rankMax != null && !(p.t.rank <= s.rankMax)) return false;
    if (s.minMin != null && !(p.min >= s.minMin)) return false;
    for (const [field, mode, op, value] of s.stats) {
      if (value == null || value === '') continue;
      const have = mode === 'pct' ? p.p[field] : p[field];
      if (have == null) return false;
      if (op === '>=' ? have < value : have > value) return false;
    }
    if (s.search) {
      const text = (p.name + ' ' + p.t.name + ' ' + p.t.abbrev + ' ' + p.t.conf).toLowerCase();
      if (!s.search.toLowerCase().split(/\s+/).every(word => text.includes(word))) return false;
    }
    return true;
  }

  // The filters in force, in words: the rule behind the list on screen.
  function ruleParts() {
    const s = state, parts = [];
    if (s.pos.length) parts.push(s.pos.join(' or '));
    if (s.posMin != null || s.posMax != null) {
      parts.push('position scale ' + (s.posMin != null ? s.posMin.toFixed(1) : '1.0') + ' to ' + (s.posMax != null ? s.posMax.toFixed(1) : '5.0'));
    }
    if (s.htMin != null && s.htMax != null) parts.push(feet(s.htMin) + ' to ' + feet(s.htMax));
    else if (s.htMin != null) parts.push(feet(s.htMin) + ' or taller');
    else if (s.htMax != null) parts.push(feet(s.htMax) + ' or shorter');
    if (s.cls.length) parts.push('class ' + s.cls.join(', '));
    if (s.conf) parts.push(s.conf);
    if (s.rankMax != null) parts.push('team ranked ' + s.rankMax + ' or better');
    if (s.minMin != null) parts.push('at least ' + s.minMin + ' minutes');
    s.stats.forEach(([field, mode, op, value]) => {
      if (value == null || value === '' || !FILTER_FIELD[field]) return;
      const name = FILTER_FIELD[field].label;
      parts.push(mode === 'pct'
        ? name + ' in the ' + ordinal(value) + ' percentile or ' + (op === '>=' ? 'better' : 'worse')
        : name + (op === '>=' ? ' at least ' : ' at most ') + value);
    });
    if (s.search) parts.push('matching "' + s.search + '"');
    return parts;
  }

  function applyNeed(need) {
    const keep = { group: state.group, small: state.small };
    state = Object.assign(blank(), keep, JSON.parse(JSON.stringify(need.set)), { need: need.id });
    state.pos = state.pos || [];
    state.stats = state.stats || [];
    syncControls();
    refresh();
  }

  function clearFilters() {
    state = Object.assign(blank(), { group: state.group, small: state.small });
    syncControls();
    refresh();
  }

  // ------------------------------------------------------------------ sort

  function sortValue(p, key) {
    if (key === 'name') return p.name.toLowerCase();
    if (key === 'team') return p.t.name.toLowerCase();
    if (key === 'cls') return p.cls == null ? null : CLASSES.indexOf(p.cls);
    if (key === 'rank') return p.t.rank;
    if (key === 'home') return p.home ? p.home.toLowerCase() : null;
    return p[key];
  }

  function sortRows(rows) {
    const { key, dir } = sort;
    return rows.sort((a, b) => {
      const x = sortValue(a, key), y = sortValue(b, key);
      if (x == null && y == null) return a.name < b.name ? -1 : 1;
      if (x == null) return 1;                    // blanks last, whichever way the column runs
      if (y == null) return -1;
      if (x < y) return -dir;
      if (x > y) return dir;
      return (b.min - a.min) || (a.name < b.name ? -1 : 1);
    });
  }

  function setSort(key) {
    const text = ['name', 'team', 'home'].includes(key);
    const lowFirst = text || key === 'rank' || key === 'posNum' || key === 'cls';
    if (sort.key === key) sort.dir = -sort.dir;
    else sort = { key, dir: lowFirst ? 1 : -1 };
    refresh();
  }

  // ---------------------------------------------------------------- render

  function statCell(p, col) {
    const value = p[col.id];
    let tip = col.label + ' ' + fmt(value, col);
    let sub = '';
    if (col.sub) {
      const [made, tried] = col.sub;
      sub = '<span class="pb-sub">' + p[made] + '-' + p[tried] + '</span>';
    }
    let meter = '';
    if (col.pct) {
      const pct = p.p[col.id];
      const floor = pool.meta.floors[col.id];
      if (pct != null) {
        meter = '<span class="pb-meter"><i style="width:' + pct + '%"></i></span>';
        tip += ' · ' + ordinal(pct) + ' percentile among Division I rotation ' + (POSITION_NAMES[p.pos] || 'players')
          + (col.lower || pool.meta.lowerIsBetter.includes(col.id) ? ' (fewer is better, so a longer bar is fewer)' : '');
      } else {
        meter = '<span class="pb-meter empty"></span>';
        if (value != null && floor && p[floor.field] < floor.min) {
          tip += ' · on ' + p[floor.field] + ' attempts, too few for a percentile (' + floor.min + ' needed)';
        }
      }
    }
    return '<td' + (col.main ? ' class="main"' : '') + ' title="' + esc(tip) + '"><span class="pb-val' + (value == null ? ' none' : '') + '">' + fmt(value, col) + '</span>' + sub + meter + '</td>';
  }

  function headCell(key, label, tip, left, main) {
    const active = sort.key === key;
    const arrow = active ? (sort.dir === 1 ? ' ▲' : ' ▼') : '';
    const cls = [left ? 'l' : '', main ? 'main' : ''].filter(Boolean).join(' ');
    return '<th' + (cls ? ' class="' + cls + '"' : '') + (active ? ' aria-sort="' + (sort.dir === 1 ? 'ascending' : 'descending') + '"' : '')
      + ' scope="col"><button type="button" data-sort="' + esc(key) + '" title="' + esc(tip || '') + '">' + esc(label) + arrow + '</button></th>';
  }

  function renderTable() {
    const visible = cols.map(id => COL[id]);
    const rows = showAll ? shown : shown.slice(0, ROW_LIMIT);
    let html = '<table class="pb-table"><thead><tr><th scope="col" style="text-align:right;padding:6px 7px;">#</th>'
      + headCell('name', 'PLAYER', 'Sort by name', true)
      + headCell('rank', 'TEAM RANK', "The team's place in the site's schedule-adjusted ratings", false)
      + WHO.map(w => headCell(w.id, w.label, w.tip, w.id === 'posNum' || w.id === 'cls')).join('')
      + (showHome ? headCell('home', 'HOMETOWN', 'Where ESPN lists the player as from', true) : '')
      + visible.map(c => headCell(c.id, c.label, c.tip, false, c.main)).join('')
      + '<th class="l" scope="col" style="padding:6px 7px;" title="Everyone is on the watch list until the portal window opens on April 6">STATUS</th></tr></thead><tbody>';
    rows.forEach((p, i) => {
      const t = p.t;
      html += '<tr' + (p.q ? '' : ' class="small"') + '><td class="rank">' + (i + 1) + '</td>'
        + '<td class="l"><a class="pb-name" href="player.html?pid=' + encodeURIComponent(p.id) + '&amp;name=' + encodeURIComponent(p.name) + '">' + esc(p.name) + '</a>'
        + (p.q ? '' : '<span class="pb-tag" title="Under a fifth of his team\'s minutes">small sample</span>')
        + '<span class="pb-sub"><a href="team.html?team=' + encodeURIComponent(t.abbrev) + '">' + esc(t.name) + '</a> · ' + esc(t.conf) + '</span></td>'
        + '<td title="' + esc(t.name) + ' is ranked ' + t.rank + ' of ' + pool.teams.length + ' in schedule-adjusted net rating"><span class="pb-val">' + (t.rank == null ? '—' : t.rank) + '</span></td>'
        + '<td class="l" title="Estimated position ' + (p.posNum == null ? 'not available' : p.posNum.toFixed(1) + ' on a scale from 1, a point guard, to 5, a center') + (p.listed ? '. ESPN lists him as ' + esc(p.listed) : '') + '">'
        + '<span class="pb-pos">' + esc(p.pos || '—') + '</span>' + (p.posNum == null ? '' : ' <span class="pb-sub" style="display:inline">' + p.posNum.toFixed(1) + '</span>') + '</td>'
        + '<td class="l">' + esc(p.cls || '—') + '</td>'
        + '<td>' + (p.ht == null ? '—' : feet(p.ht)) + '</td>'
        + '<td>' + (p.wt == null ? '—' : p.wt) + '</td>'
        + (showHome ? '<td class="l">' + esc(p.home || '—') + '</td>' : '')
        + visible.map(c => statCell(p, c)).join('')
        + '<td class="l"><span class="pb-status">Watch list</span></td></tr>';
    });
    if (!rows.length) {
      html += '<tr><td class="l" colspan="' + (8 + visible.length + (showHome ? 1 : 0)) + '" style="padding:18px 7px;color:var(--muted);">No player passes these filters. Loosen one, or press Clear filters.</td></tr>';
    }
    $('pbTable').innerHTML = html + '</tbody></table>';
    $('pbMore').innerHTML = shown.length > ROW_LIMIT
      ? '<button class="pb-pill" id="pbMoreBtn" type="button">' + (showAll ? 'Show the first ' + ROW_LIMIT + ' only' : 'Show all ' + shown.length.toLocaleString() + ' players') + '</button>'
      : '';
  }

  function renderRule() {
    const parts = ruleParts();
    const need = [...NEEDS, ...customNeeds].find(n => n.id === state.need);
    $('pbRule').innerHTML = parts.length
      ? (need ? '<b>' + esc(need.label) + ':</b> ' : '<b>Filters:</b> ') + esc(parts.join(' · '))
      : '';
  }

  function renderCount() {
    const groups = pool.meta.groups;
    const label = state.group === 'all' ? 'mid-major and power-conference' : groups[state.group].label.toLowerCase();
    const sortCol = COL[sort.key] || WHO.find(w => w.id === sort.key);
    const by = sort.key === 'name' ? 'name' : sort.key === 'rank' ? 'team rank' : sort.key === 'home' ? 'hometown' : (sortCol ? sortCol.label : sort.key);
    $('pbCount').innerHTML = '<b>' + shown.length.toLocaleString() + '</b> ' + label + ' player' + (shown.length === 1 ? '' : 's')
      + (state.small ? '' : ' in a rotation') + ', sorted by ' + esc(by) + (sort.dir === 1 ? ', low to high' : ', high to low') + '.';
  }

  function refresh() {
    shown = sortRows(players.filter(passes));
    renderRule();
    renderCount();
    renderTable();
    renderGroups();
    renderNeeds();
  }

  // -------------------------------------------------------------- controls

  function pill(label, pressed, attrs, extra) {
    return '<button type="button" class="pb-pill' + (extra || '') + '" aria-pressed="' + (pressed ? 'true' : 'false') + '" ' + attrs + '>' + label + '</button>';
  }

  function renderGroups() {
    const g = pool.meta.groups;
    const count = key => state.small ? g[key].players : g[key].rotation;
    const options = [['mid', g.mid.label, count('mid')], ['power', g.power.label, count('power')], ['all', 'Both', count('mid') + count('power')]];
    $('pbGroups').innerHTML = options.map(([key, label, n]) =>
      pill(esc(label) + '<span class="n">' + n.toLocaleString() + '</span>', state.group === key, 'data-group="' + key + '"')).join('');
  }

  function renderNeeds() {
    const active = ruleParts().length > 0;
    $('pbNeeds').innerHTML = NEEDS.map(n => pill(esc(n.label), state.need === n.id, 'data-need="' + n.id + '"')).join('')
      + customNeeds.map(n => pill(esc(n.label), state.need === n.id, 'data-need="' + esc(n.id) + '" title="Saved in this browser"')
        + '<button type="button" class="pb-x" data-drop-need="' + esc(n.id) + '" aria-label="Remove the need ' + esc(n.label) + '" title="Remove this need">×</button>').join('')
      + (active && !state.need
        ? '<span class="pb-field" style="margin-left:6px;"><input type="text" id="pbNeedName" placeholder="Name these filters" aria-label="Name for a new need" style="width:150px;">'
          + '<button type="button" class="pb-pill small" id="pbNeedSave" title="Keeps this set of filters as a need, in this browser only">Save as a need</button></span>'
        : '');
  }

  function renderPositions() {
    $('pbPos').innerHTML = pool.meta.positions.labels.map(label =>
      pill(label, state.pos.includes(label), 'data-pos="' + label + '" title="' + esc(POSITION_NAMES[label]) + '"')).join('');
    $('pbCls').innerHTML = CLASSES.map(c => pill(c, state.cls.includes(c), 'data-cls="' + c + '"')).join('');
  }

  function renderColumnPicker() {
    const groups = [];
    COLS.forEach(c => { if (!groups.includes(c.group)) groups.push(c.group); });
    $('pbColsBox').innerHTML = '<div class="pb-cols">' + groups.map(group =>
      '<div><h4>' + esc(group) + '</h4>' + COLS.filter(c => c.group === group).map(c =>
        '<label title="' + esc(c.tip) + '"><input type="checkbox" data-col="' + esc(c.id) + '"' + (cols.includes(c.id) ? ' checked' : '') + '> ' + esc(c.label) + '</label>').join('') + '</div>').join('')
      + '<div><h4>Who</h4><label><input type="checkbox" id="pbHomeCol"' + (showHome ? ' checked' : '') + '> HOMETOWN</label>'
      + '<button type="button" class="pb-pill small" id="pbColsReset" style="margin-top:8px;">Back to the first set</button></div></div>';
  }

  function renderStatFilters() {
    const box = $('pbStatBox');
    box.hidden = !state.stats.length;
    box.innerHTML = state.stats.map(([field, mode, op, value], i) =>
      '<div class="pb-statrow" data-row="' + i + '">'
      + '<select data-part="field" aria-label="Stat">' + FILTER_FIELDS.map(f => '<option value="' + esc(f.id) + '"' + (f.id === field ? ' selected' : '') + '>' + esc(f.label) + '</option>').join('') + '</select>'
      + '<select data-part="mode" aria-label="Filter by its value or its percentile">'
      + '<option value="value"' + (mode === 'value' ? ' selected' : '') + '>value</option>'
      + (FILTER_FIELD[field] && FILTER_FIELD[field].pct ? '<option value="pct"' + (mode === 'pct' ? ' selected' : '') + '>percentile</option>' : '') + '</select>'
      + '<select data-part="op" aria-label="At least or at most"><option value=">="' + (op === '>=' ? ' selected' : '') + '>at least</option><option value="<="' + (op === '<=' ? ' selected' : '') + '>at most</option></select>'
      + '<input type="number" data-part="value" step="any" value="' + (value == null ? '' : value) + '" aria-label="Number">'
      + '<button type="button" class="pb-x" data-part="drop" aria-label="Remove this filter" title="Remove this filter">×</button></div>').join('');
  }

  function fillSelects() {
    const options = HEIGHTS.map(h => '<option value="' + h + '">' + feet(h) + '</option>').join('');
    $('pbHtMin').innerHTML = '<option value="">any</option>' + options;
    $('pbHtMax').innerHTML = '<option value="">any</option>' + options;
  }

  function renderConferences() {
    const wanted = state.group === 'all' ? ['mid', 'power'] : [state.group];
    const confs = [...new Set(pool.teams.filter(t => wanted.includes(t.group)).map(t => t.conf))].sort();
    if (state.conf && !confs.includes(state.conf)) state.conf = '';
    $('pbConf').innerHTML = '<option value="">all</option>' + confs.map(c => '<option' + (c === state.conf ? ' selected' : '') + '>' + esc(c) + '</option>').join('');
  }

  // Put the controls in line with `state` (after a need, a clear, or the first load).
  function syncControls() {
    $('pbSmall').checked = state.small;
    $('pbSearch').value = state.search;
    $('pbPosMin').value = state.posMin == null ? '' : state.posMin;
    $('pbPosMax').value = state.posMax == null ? '' : state.posMax;
    $('pbHtMin').value = state.htMin == null ? '' : state.htMin;
    $('pbHtMax').value = state.htMax == null ? '' : state.htMax;
    $('pbRankMax').value = state.rankMax == null ? '' : state.rankMax;
    $('pbMinMin').value = state.minMin == null ? '' : state.minMin;
    renderConferences();
    renderPositions();
    renderStatFilters();
  }

  const numberOrNull = text => (text === '' || text == null || Number.isNaN(Number(text)) ? null : Number(text));
  function edited() { state.need = null; showAll = false; refresh(); }

  function wire() {
    $('pbGroups').addEventListener('click', e => {
      const b = e.target.closest('[data-group]');
      if (!b) return;
      state.group = b.dataset.group; showAll = false;
      renderConferences(); refresh();
    });
    $('pbSmall').addEventListener('change', e => { state.small = e.target.checked; showAll = false; refresh(); });
    $('pbSearch').addEventListener('input', e => { state.search = e.target.value.trim(); showAll = false; refresh(); });
    $('pbNeeds').addEventListener('click', e => {
      const drop = e.target.closest('[data-drop-need]');
      if (drop) {
        customNeeds = customNeeds.filter(n => n.id !== drop.dataset.dropNeed);
        save('needs', customNeeds);
        if (state.need === drop.dataset.dropNeed) state.need = null;
        return refresh();
      }
      if (e.target.id === 'pbNeedSave') {
        const name = ($('pbNeedName').value || '').trim();
        if (!name) return $('pbNeedName').focus();
        const { pos, posMin, posMax, htMin, htMax, cls, conf, rankMax, minMin, stats } = state;
        const need = { id: 'my-' + Date.now(), label: name, set: { pos, posMin, posMax, htMin, htMax, cls, conf, rankMax, minMin, stats } };
        customNeeds.push(need);
        save('needs', customNeeds);
        state.need = need.id;
        return refresh();
      }
      const b = e.target.closest('[data-need]');
      if (!b) return;
      if (state.need === b.dataset.need) return clearFilters();
      const need = [...NEEDS, ...customNeeds].find(n => n.id === b.dataset.need);
      if (need) applyNeed(need);
    });
    $('pbPos').addEventListener('click', e => {
      const b = e.target.closest('[data-pos]');
      if (!b) return;
      const label = b.dataset.pos;
      state.pos = state.pos.includes(label) ? state.pos.filter(x => x !== label) : pool.meta.positions.labels.filter(x => x === label || state.pos.includes(x));
      renderPositions(); edited();
    });
    $('pbCls').addEventListener('click', e => {
      const b = e.target.closest('[data-cls]');
      if (!b) return;
      const c = b.dataset.cls;
      state.cls = state.cls.includes(c) ? state.cls.filter(x => x !== c) : CLASSES.filter(x => x === c || state.cls.includes(x));
      renderPositions(); edited();
    });
    [['pbPosMin', 'posMin'], ['pbPosMax', 'posMax'], ['pbHtMin', 'htMin'], ['pbHtMax', 'htMax'], ['pbRankMax', 'rankMax'], ['pbMinMin', 'minMin']]
      .forEach(([id, key]) => $(id).addEventListener('input', e => { state[key] = numberOrNull(e.target.value); edited(); }));
    $('pbConf').addEventListener('change', e => { state.conf = e.target.value; edited(); });
    $('pbClear').addEventListener('click', clearFilters);
    $('pbStatBtn').addEventListener('click', () => {
      state.stats.push(['tsPct', 'value', '>=', null]);
      state.need = null;
      renderStatFilters(); renderNeeds();
      const rows = $('pbStatBox').querySelectorAll('[data-part="field"]');
      if (rows.length) rows[rows.length - 1].focus();
    });
    $('pbStatBox').addEventListener('input', statEdited);
    $('pbStatBox').addEventListener('change', statEdited);
    $('pbStatBox').addEventListener('click', e => {
      if (e.target.dataset.part !== 'drop') return;
      state.stats.splice(Number(e.target.closest('[data-row]').dataset.row), 1);
      renderStatFilters(); edited();
    });
    $('pbColsBtn').addEventListener('click', () => {
      const box = $('pbColsBox');
      box.hidden = !box.hidden;
      $('pbColsBtn').setAttribute('aria-pressed', String(!box.hidden));
      if (!box.hidden) renderColumnPicker();
    });
    $('pbColsBox').addEventListener('change', e => {
      if (e.target.id === 'pbHomeCol') { showHome = e.target.checked; save('home', showHome); return renderTable(); }
      const id = e.target.dataset.col;
      if (!id) return;
      cols = COLS.map(c => c.id).filter(c => (c === id ? e.target.checked : cols.includes(c)));
      save('cols', cols);
      renderTable();
    });
    $('pbColsBox').addEventListener('click', e => {
      if (e.target.id !== 'pbColsReset') return;
      cols = firstCols.slice(); showHome = false;
      save('cols', cols); save('home', showHome);
      renderColumnPicker(); renderTable();
    });
    $('pbTable').addEventListener('click', e => {
      const b = e.target.closest('[data-sort]');
      if (b) setSort(b.dataset.sort);
    });
    $('pbMore').addEventListener('click', e => {
      if (e.target.id !== 'pbMoreBtn') return;
      showAll = !showAll;
      renderTable();
    });
    $('pbExport').addEventListener('click', exportCsv);
  }

  function statEdited(e) {
    const row = e.target.closest('[data-row]');
    const part = e.target.dataset.part;
    if (!row || !part || part === 'drop') return;
    const filter = state.stats[Number(row.dataset.row)];
    if (part === 'field') {
      filter[0] = e.target.value;
      if (!FILTER_FIELD[filter[0]].pct) filter[1] = 'value';
      renderStatFilters();
    } else if (part === 'mode') filter[1] = e.target.value;
    else if (part === 'op') filter[2] = e.target.value;
    else if (part === 'value') filter[3] = numberOrNull(e.target.value);
    edited();
  }

  // ---------------------------------------------------------------- export

  function exportCsv() {
    // Names come from ESPN's feed. A spreadsheet runs a cell that starts with = + - or @ as a formula,
    // so a text cell that starts that way gets a quote mark in front; numbers are left alone.
    const plain = v => (typeof v === 'string' && /^[=+\-@\t\r]/.test(v) ? "'" + v : String(v));
    const quote = v => (v == null ? '' : /[",\n]/.test(plain(v)) ? '"' + plain(v).replace(/"/g, '""') + '"' : plain(v));
    const fields = pool.fields.filter(f => !['team', 'photo', 'id', 'name'].includes(f));
    const own = COLS.filter(c => c.staff);         // the staff's columns go first, as on the board
    const head = ['player', 'team', 'conference', 'group', 'team_rank', 'height', ...own.map(c => c.label), ...fields,
      ...own.map(c => c.label + ' percentile'), ...pool.pctFields.map(f => f + '_percentile'), 'espn_id'];
    const lines = [head.map(quote).join(',')];
    shown.forEach(p => {
      lines.push([p.name, p.t.name, p.t.conf, pool.meta.groups[p.t.group].label, p.t.rank, feet(p.ht),
        ...own.map(c => p[c.id]), ...fields.map(f => p[f]), ...own.map(c => p.p[c.id]), ...pool.pctFields.map(f => p.p[f]), p.id].map(quote).join(','));
    });
    const blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'portal_board_' + (pool.meta.updated || '').slice(0, 10) + '.csv';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  // ------------------------------------------------------------------ load

  function footnote() {
    const m = pool.meta, pos = m.positions.pool, g = m.groups;
    const share = Math.round(100 * m.qualifiedShare);
    $('pbFoot').innerHTML =
      '<p><b>Who is here.</b> Every Division I player outside ' + esc(SITE.team.school) + ' who has played this season: '
      + g.mid.players.toLocaleString() + ' on ' + g.mid.teams + ' mid-major teams and ' + g.power.players.toLocaleString() + ' on ' + g.power.teams
      + ' power-conference teams (' + esc(m.powerConferences.join(', ')) + '). The board opens on players with at least ' + share
      + "% of their team's minutes. Before the portal window opens on April 6 this is a scouting list of players on other rosters, not a list of available players, so everyone's status is Watch list.</p>"
      + staffNote()
      + '<p><b>The bar under a number</b> is its percentile among Division I rotation players at the same position ('
      + m.positions.labels.map(l => pos[l].toLocaleString() + ' ' + l).join(', ') + '). A longer bar is always better: for turnovers it means fewer. A percentage on fewer than '
      + m.floors.fg3Pct.min + ' threes, ' + m.floors.fg2Pct.min + ' twos or ' + m.floors.ftPct.min + ' free throws shows its makes and attempts and gets no bar.</p>'
      + '<p><b>Position</b> is estimated from what a player does, on a scale from 1.0 (point guard) to 5.0 (center), and named for the nearest position. '
      + "Each team's minutes average out to 3, so it describes a player's job on his own team; height is its own filter. ESPN's own listing (G, F or C) shows when you point at it.</p>"
      + '<p><b>BPM</b> is box plus-minus, an estimate: a published formula that turns box score numbers per 100 possessions into points better or worse than an average Division I player, '
      + "tied to the team's schedule-adjusted rating. Its weights were fitted on NBA seasons and it has not yet been tested on transfers who moved up, so read it as a first sort, not a ranking. It is blank under "
      + m.minRatedPoss + ' possessions.</p>'
      + '<p><b>Rates</b> (AST%, ORB%, DRB%, TRB%, STL%, BLK%) are counted from who was on the floor, in ' + m.cleanTeamGames.toLocaleString() + ' of ' + m.teamGames.toLocaleString()
      + ' team-games; the rest are estimated from minutes. Only games between two Division I teams count. Numbers run through the last game in the data, and early in a season they still move a lot.</p>';
  }

  // What the staff's own columns are and how many players they reach, for the foot of the page.
  function staffNote() {
    if (!staff) return '';
    const m = staff.match || {};
    const day = /^\d{4}-\d{2}-\d{2}/.test(staff.asOf || '') ? new Date(staff.asOf.slice(0, 10) + 'T12:00:00') : null;
    return '<p><b>' + esc(staff.title || 'Staff columns') + '.</b> ' + esc(staff.footnote || '')
      + (m.rotation ? ' Matched to ' + Number(m.rotationWithValue).toLocaleString() + ' of the ' + Number(m.rotation).toLocaleString() + ' Division I rotation players.' : '')
      + (day ? ' Numbers as of ' + day.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) + '.' : '') + '</p>';
  }

  // Lay the staff's columns over the pool: in front of the public ones in the picker, the
  // filters and the export, with the main rating as the first column and the opening sort.
  function addStaffColumns(extra) {
    if (!extra || extra.season !== pool.season || !Array.isArray(extra.columns) || !extra.players) return;
    const added = extra.columns.map((c, at) => ({
      id: String(c.id), label: String(c.label), group: String(extra.title || 'Staff'),
      digits: Math.min(4, Math.max(0, Math.round(Number(c.digits) || 0))),
      pct: true, signed: !!c.signed, lower: !!c.lowerIsBetter, tip: String(c.tip || ''), staff: true, main: !!c.main, at,
    })).filter(c => STAFF_ID.test(c.id) && !COL[c.id]);
    if (!added.length) return;
    staff = extra;
    const number = v => (typeof v === 'number' && Number.isFinite(v) ? v : null);
    players.forEach(p => {
      const values = extra.players[p.id], ranks = extra.pct ? extra.pct[p.id] : null;
      added.forEach(c => {
        p[c.id] = values ? number(values[c.at]) : null;
        p.p[c.id] = ranks ? number(ranks[c.at]) : null;
      });
    });
    COLS.unshift(...added);
    FILTER_FIELDS.unshift(...added);
    added.forEach(c => { COL[c.id] = c; FILTER_FIELD[c.id] = c; });
    const main = added.find(c => c.main);
    if (!main) return;
    firstCols = [main.id, ...DEFAULT_COLS];
    sort = { key: main.id, dir: -1 };
    // A browser that chose its columns before the rating arrived gets it added once; after that the choice is the user's.
    const seen = load('staff', []);
    if (Array.isArray(cols) && !(Array.isArray(seen) && seen.includes(main.id))) {
      cols = [main.id, ...cols.filter(id => id !== main.id)];
      save('cols', cols);
    }
    save('staff', added.map(c => c.id));
  }

  function start(file, extra) {
    pool = file;
    const F = pool.fields, P = pool.pctFields;
    players = pool.players.map((row, i) => {
      const p = {};
      F.forEach((name, at) => { p[name] = row[at]; });
      p.t = pool.teams[p.team];
      p.p = {};
      P.forEach((name, at) => { p.p[name] = pool.pct[i][at]; });
      return p;
    });
    addStaffColumns(extra);
    cols = (Array.isArray(cols) ? cols : firstCols).filter(id => COL[id]);
    SITE.learnTeams(pool.teams);
    $('pbSeason').textContent = pool.season;
    fillSelects();
    wire();
    syncControls();
    footnote();
    refresh();
  }

  // The staff's file is optional: a site without one answers 404, and the board goes on without it.
  const optional = name => fetch(name).then(r => (r.ok ? r.json() : null)).catch(() => null);
  Promise.all([
    fetch('data/portal_pool_' + SEASON + '.json').then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }),
    optional('data/staff_columns_' + SEASON + '.json'),
  ])
    .then(([file, extra]) => start(file, extra))
    .catch(err => {
      $('pbCount').textContent = 'The pool file for ' + SEASON + ' could not be loaded (' + err.message + '). Run the pipeline, then reload.';
    });
})();
