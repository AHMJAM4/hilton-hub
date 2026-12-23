// The compare page: up to five players from the portal pool side by side, so a candidate
// can be read against the Iowa State player he would replace.
//
// Every number and percentile is the pool's (data/portal_pool_<season>.json through
// js/portal-data.js), so a cell here matches the same cell on the board and on the card.
// The per-game lines and the zone maps come from the two league files, fetched once, and
// last season's rows from the careers file.
//
// The players are kept in the address (compare.html?ids=<ESPN id>,<ESPN id>) and in this
// browser, so a list built from cards on the board is here when the page opens, and the
// address can be sent to someone else. compare.html?add=<ESPN id> adds one to the list.
(function () {
  'use strict';
  const SEASON = new URLSearchParams(location.search).get('season') || SITE.currentSeason;
  const { COLS, POSITION_NAMES, CLASS_NAMES, esc, feet, ordinal, fmt, compare } = SITE.portal;
  const LIST_LIMIT = 80;                        // rows drawn in the picker
  // Numbers that describe a role or a style. Nobody "wins" them, so no cell is marked.
  const NO_BEST = new Set(['gp', 'gs', 'min', 'mpg', 'minPct', 'usg', 'poss', 'fg3a100', 'ftr']);
  const SECTIONS = ['Rating', 'Role', 'Scoring', 'Ball', 'Glass and defence', 'Rates', 'Impact'];
  const GAME_ROWS = [
    ['g', 'Games', l => String(l.g)],
    ['mpg', 'Minutes', l => l.mpg.toFixed(1)],
    ['ppg', 'Points', l => l.ppg.toFixed(1)],
    ['rpg', 'Rebounds', l => l.rpg.toFixed(1)],
    ['apg', 'Assists', l => l.apg.toFixed(1)],
    ['ts', 'TS%', l => (l.ts == null ? '—' : l.ts.toFixed(1))],
    ['fg3', '3P', l => l.fg3m + '-' + l.fg3a],
  ];
  const GAME_SECTIONS = [
    ['season', 'Per game, season', ''],
    ['top150', 'Per game, against the top 150', "opponents by the site's ratings"],
    ['top50', 'Per game, against the top 50', ''],
    ['last5', 'Per game, last five', ''],
  ];

  let data = null;                              // SITE.portal.load()
  let ids = [];                                 // the players compared, in column order
  let logs = null, shotData = null;             // the league files, once they are in
  const state = { group: 'mid', pos: null, search: '' };   // the picker opens on the group the board opens on

  const $ = id => document.getElementById(id);
  const chosen = () => ids.map(id => data.byId.get(id)).filter(Boolean);
  const rateKey = () => (data.main ? data.main.id : 'bpm');
  const lower = c => !!c.lower || data.pool.meta.lowerIsBetter.includes(c.id);

  // -------------------------------------------------------------- the list

  function keep() {
    ids = compare.set(ids);
    try {
      const url = new URL(location.href);
      url.searchParams.delete('add');
      if (ids.length) url.searchParams.set('ids', ids.join(',')); else url.searchParams.delete('ids');
      history.replaceState(null, '', url.pathname + url.search.replace(/%2C/gi, ',') + url.hash);
    } catch (e) { /* a page opened from a file keeps its address */ }
  }

  function toggle(id) {
    id = String(id);
    if (ids.includes(id)) ids = ids.filter(x => x !== id);
    else if (ids.length < compare.MAX && data.byId.has(id)) ids = [...ids, id];
    keep();
    render();
  }

  // ------------------------------------------------------------ the picker

  function listed() {
    const q = state.search.toLowerCase();
    const key = rateKey();
    const worth = p => (p[key] == null ? -Infinity : p[key]);
    return data.players.filter(p => {
      if (state.group !== 'all' && p.t.group !== state.group) return false;
      if (state.pos && p.pos !== state.pos) return false;
      if (q) return (p.name + ' ' + p.t.name + ' ' + p.t.abbrev + ' ' + p.t.conf).toLowerCase().includes(q);
      return !!p.q;                              // without a search, rotation players only
    }).sort((a, b) => worth(b) - worth(a) || a.name.localeCompare(b.name));
  }

  function pill(label, pressed, attrs) {
    return '<button type="button" class="cmp-pill" aria-pressed="' + pressed + '" ' + attrs + '>' + label + '</button>';
  }

  function renderPicker() {
    const full = ids.length >= compare.MAX;
    const own = data.players.filter(p => p.t.group === 'own').sort((a, b) => (b.min || 0) - (a.min || 0));
    $('cmpOwn').innerHTML = own.map(p => {
      const on = ids.includes(String(p.id));
      return '<button type="button" class="cmp-pill" data-id="' + esc(p.id) + '" aria-pressed="' + on + '"' + (full && !on ? ' disabled' : '')
        + ' title="' + esc((p.pos || '') + (p.posNum == null ? '' : ' ' + p.posNum.toFixed(1)) + ', ' + (p.mpg == null ? '' : p.mpg.toFixed(1) + ' minutes a game')) + '">' + esc(p.name) + '</button>';
    }).join('') || '<span class="cmp-more" style="padding:0">No Iowa State player in the pool file.</span>';

    const groups = data.pool.meta.groups;
    $('cmpGroups').innerHTML = pill('All', state.group === 'all', 'data-group="all"')
      + ['mid', 'power', 'own'].filter(g => groups[g]).map(g => pill(esc(groups[g].label), state.group === g, 'data-group="' + g + '"')).join('');
    $('cmpPos').innerHTML = pill('Any', !state.pos, 'data-pos=""')
      + data.pool.meta.positions.labels.map(l => pill(l, state.pos === l, 'data-pos="' + l + '" title="' + esc(POSITION_NAMES[l] || l) + '"')).join('');

    const rows = listed(), key = rateKey(), rate = COLS.find(c => c.id === key);
    $('cmpList').innerHTML = rows.slice(0, LIST_LIMIT).map(p => {
      const on = ids.includes(String(p.id));
      return '<button type="button" class="cmp-row" data-id="' + esc(p.id) + '" aria-pressed="' + on + '"' + (full && !on ? ' disabled' : '') + '>'
        + '<span class="cmp-row-mark" aria-hidden="true">' + (on ? '✓' : '+') + '</span>'
        + '<span class="cmp-row-who"><span class="cmp-row-name">' + esc(p.name) + '</span>'
        + '<span class="cmp-row-sub">' + esc(p.t.name) + ' · ' + esc([p.pos, p.cls, p.ht == null ? '' : feet(p.ht)].filter(Boolean).join(' · ')) + '</span></span>'
        + '<span class="cmp-row-val" title="' + esc(rate.label) + '">' + fmt(p[key], rate) + '</span></button>';
    }).join('')
      + '<div class="cmp-more">' + (rows.length
        ? (rows.length > LIST_LIMIT ? 'The first ' + LIST_LIMIT + ' of ' + rows.length.toLocaleString() + ', by ' + esc(rate.label) + '. Type a name to narrow it.' : rows.length.toLocaleString() + (rows.length === 1 ? ' player' : ' players') + ', by ' + esc(rate.label) + '.')
          + (state.search ? '' : ' Players under 20% of their team\'s minutes show when you search.')
        : 'Nobody matches. Try a shorter name, or another group or position.') + '</div>';
  }

  // -------------------------------------------------------- the comparison

  function headCell(p) {
    const t = p.t, own = t.group === 'own';
    const initials = p.name.split(/\s+/).filter(Boolean).map(w => w[0]).slice(0, 2).join('').toUpperCase();
    const size = [p.cls ? CLASS_NAMES[p.cls] || p.cls : '', p.ht == null ? '' : feet(p.ht), p.wt == null ? '' : p.wt + ' lb'].filter(Boolean).join(' · ');
    return '<th scope="col" data-id="' + esc(p.id) + '">'
      + '<button type="button" class="cmp-drop" data-drop="' + esc(p.id) + '" aria-label="Remove ' + esc(p.name) + '">×</button>'
      + '<div class="cmp-head"><div class="cmp-photo"><span>' + esc(initials) + '</span>'
      + (p.photo && SITE.headshot ? '<img alt="" src="' + esc(SITE.headshot(p.id)) + '">' : '') + '</div>'
      + '<div style="min-width:0"><a class="cmp-name" href="portal.html?card=' + encodeURIComponent(p.id) + '" title="Open his card on the portal board">' + esc(p.name) + '</a>'
      + '<div class="cmp-who">' + esc(t.name) + '<br>'
      + (p.pos ? '<b>' + esc(p.pos) + '</b>' + (p.posNum == null ? '' : ' ' + p.posNum.toFixed(1)) : '') + (size ? ' · ' + esc(size) : '') + '</div>'
      + (own ? '<span class="cmp-tag own">Iowa State</span>' : '')
      + (p.q ? '' : '<span class="cmp-tag" title="Under a fifth of his team\'s minutes">small sample</span>')
      + '<div class="cmp-links"><a href="player.html?pid=' + encodeURIComponent(p.id) + '&amp;name=' + encodeURIComponent(p.name) + '">Profile</a></div>'
      + '</div></div></th>';
  }

  function sectionRow(title, note, span) {
    return '<tr class="cmp-section"><th scope="colgroup" colspan="' + span + '">' + esc(title) + (note ? '<span>' + esc(note) + '</span>' : '') + '</th></tr>';
  }

  function textRow(label, tip, players, text) {
    return '<tr><th scope="row"' + (tip ? ' title="' + esc(tip) + '"' : '') + '>' + esc(label) + '</th>'
      + players.map(p => '<td><span class="cmp-val text">' + text(p) + '</span></td>').join('') + '</tr>';
  }

  // The player with the best number in a row, when one stands alone. A percentage on too
  // few attempts for a percentile is left out, so two makes in two tries cannot take it.
  function bestOf(players, c) {
    if (players.length < 2 || NO_BEST.has(c.of || c.id) || !c.pct) return null;
    const floor = data.pool.meta.floors[c.id];
    const fewer = lower(c);
    let best = null, alone = true, counted = 0;
    players.forEach(p => {
      const v = p[c.id];
      if (v == null || (floor && p[floor.field] < floor.min)) return;
      counted++;
      if (best == null || (fewer ? v < best[c.id] : v > best[c.id])) { best = p; alone = true; }
      else if (v === best[c.id]) alone = false;
    });
    return best && alone && counted >= 2 ? best : null;
  }

  // One stat as a row. label: what to call it when the section already says the rest.
  function statRow(c, players, label) {
    const best = bestOf(players, c);
    const fewer = lower(c);
    return '<tr data-stat="' + esc(c.id) + '"><th scope="row" title="' + esc(c.tip || c.label) + (fewer ? ' (fewer is better)' : '') + '">' + esc(label || c.label) + '</th>'
      + players.map(p => {
        const value = p[c.id], pct = c.pct ? p.p[c.id] : null;
        const floor = data.pool.meta.floors[c.id];
        // A column of last season is ranked among that season's players at the position he had then.
        const pos = c.last && p.prev[0] ? p.prev[0].pos : p.pos;
        let tip = p.name + ': ' + c.label + ' ' + fmt(value, c);
        if (pct != null) tip += ', ' + ordinal(pct) + ' percentile among ' + (c.last ? c.last + ' ' : '') + 'Division I rotation ' + (POSITION_NAMES[pos] || 'players') + (fewer ? ' (a longer bar is fewer)' : '');
        else if (value != null && floor && p[floor.field] < floor.min) tip += ', on ' + p[floor.field] + ' attempts, too few for a percentile';
        const sub = c.sub && p[c.sub[1]] != null ? '<span class="cmp-sub">' + p[c.sub[0]] + '-' + p[c.sub[1]] + '</span>' : '';
        return '<td' + (best === p ? ' class="best"' : '') + ' title="' + esc(tip) + '"><div class="cmp-cell"><span><span class="cmp-val' + (value == null ? ' none' : '') + '">' + fmt(value, c) + '</span>' + sub + '</span>'
          + (pct == null ? '' : '<span class="cmp-pct">' + ordinal(pct) + '</span>') + '</div>'
          + (c.pct ? '<span class="cmp-meter' + (pct == null ? ' empty' : '') + '">' + (pct == null ? '' : '<i style="width:' + pct + '%"></i>') + '</span>' : '') + '</td>';
      }).join('') + '</tr>';
  }

  // Last season, from the careers file: the team each player was on, his per-game line there,
  // and the numbers of that season the board can also show. A player with no game against a
  // Division I team that season gets dashes.
  function lastSeasonRows(players, span) {
    const season = data.past.seasons[0];
    if (!season) return '';
    const line = p => (p.prev || []).find(l => l.season === season) || null;
    const number = (label, id, digits) => '<tr data-last="' + id + '"><th scope="row">' + esc(label) + '</th>' + players.map(p => {
      const l = line(p), has = l && l[id] != null;
      return '<td><span class="cmp-val' + (has ? '' : ' none') + '">' + (has ? Number(l[id]).toFixed(digits) : '—') + '</span></td>';
    }).join('') + '</tr>';
    return sectionRow('Last season, ' + season, "with the team he was on then; bars are among that season's players", span)
      + '<tr data-last="team"><th scope="row">Team</th>' + players.map(p => {
        const l = line(p);
        return '<td><span class="cmp-val text">' + (l ? esc(l.t.name || '') + ' <span class="cmp-sub">' + esc(l.t.conf || '') + (l.t.rank == null ? '' : ' · ' + ordinal(l.t.rank)) + '</span>'
          : '<span class="cmp-sub">no Division I games</span>') + '</span></td>';
      }).join('') + '</tr>'
      + number('Games', 'gp', 0) + number('Minutes', 'mpg', 1) + number('Points', 'ppg', 1) + number('Rebounds', 'rpg', 1) + number('Assists', 'apg', 1)
      + data.past.cols.map(c => statRow(c, players, (COLS.find(x => x.id === c.of) || c).label)).join('');
  }

  function gameRows(players, span) {
    if (!logs) return sectionRow('Per game', 'loading the game file…', span);
    const each = players.map(p => SITE.portal.gameLog(logs, data.pool, p.id));
    return GAME_SECTIONS.map(([key, title, note]) => sectionRow(title, note, span)
      + GAME_ROWS.filter(r => !(key === 'last5' && r[0] === 'g')).map(([id, label, show]) =>
        '<tr data-line="' + key + '.' + id + '"><th scope="row">' + esc(label) + '</th>'
        + each.map(log => {
          const l = log[key];
          return '<td><span class="cmp-val' + (l.g ? '' : ' none') + '">' + (l.g ? show(l) : (id === 'g' ? '0' : '—')) + '</span></td>';
        }).join('') + '</tr>').join('')).join('');
  }

  // The zone maps sit under the table, each at a width its numbers can be read at, however
  // many players are compared.
  function zoneBlock(players) {
    return '<div class="cmp-zones-head"><h3>Shot zones</h3><span>FG% against the Division I average</span></div>'
      + '<div class="cmp-zones" id="cmpZones">' + players.map(p => {
        const chart = shotData ? SITE.portal.zoneChart(shotData, p) : '';
        return '<div class="cmp-zone" data-id="' + esc(p.id) + '"><div class="cmp-zone-name">' + esc(p.name)
          + (p.astdPct == null ? '' : ' <span class="cmp-sub">' + Math.round(p.astdPct) + '% of makes assisted</span>') + '</div>'
          + (shotData ? (chart || '<div class="cmp-zone-note">No shot with a recorded location.</div>') : '<div class="cmp-zone-note">Loading shots…</div>')
          + '</div>';
      }).join('') + '</div>';
  }

  function renderTable() {
    const players = chosen(), span = players.length + 1;
    $('cmpCount').innerHTML = '<b>' + players.length + '</b> of ' + compare.MAX + ' players'
      + (players.length >= compare.MAX ? '. Remove one to add another.' : players.length ? '. Add more from the list.' : '');
    $('cmpClear').disabled = !players.length;
    $('cmpPrint').disabled = !players.length;
    if (!players.length) {
      $('cmpTable').innerHTML = '<div class="cmp-empty">Pick up to ' + compare.MAX + ' players to set side by side. Start with an Iowa State player at the top of the list, '
        + 'then add candidates by name, or open a card on the <a href="portal.html" style="color:var(--ink)">portal board</a> and press Add to compare list.</div>';
      $('cmpFoot').innerHTML = '';
      return;
    }
    const teams = data.pool.teams.length, groups = data.pool.meta.groups;
    let html = '<div class="cmp-scroll"><table class="cmp-table"><colgroup><col class="stat">' + players.map(() => '<col class="player">').join('') + '</colgroup>'
      + '<thead><tr><th scope="col"><span class="cmp-label">' + esc(data.pool.season) + '</span></th>' + players.map(headCell).join('') + '</tr></thead><tbody>';

    html += sectionRow('Level', 'where the numbers were put up', span)
      + textRow('Conference', '', players, p => esc(p.t.conf) + ' <span class="cmp-sub">' + esc((groups[p.t.group] || {}).label || '') + '</span>')
      + textRow('Team rating', "The team's place in the site's schedule-adjusted net rating", players,
        p => (p.t.rank == null ? '—' : ordinal(p.t.rank) + ' of ' + teams) + (p.t.adjNet == null ? '' : ' <span class="cmp-sub">' + (p.t.adjNet > 0 ? '+' : '') + p.t.adjNet.toFixed(1) + ' net</span>'));

    const staffGroups = [...new Set(COLS.filter(c => c.staff).map(c => c.group))];
    SECTIONS.forEach(section => {
      const cols = COLS.filter(c => c.group === section || (section === 'Rating' && c.staff));
      if (!cols.length) return;
      const note = section === 'Rating' ? (staffGroups.length ? staffGroups.join(', ') + ' and box plus-minus, an estimate' : 'box plus-minus, an estimate')
        : section === 'Scoring' || section === 'Ball' || section === 'Glass and defence' ? 'per 100 possessions on the floor' : '';
      html += sectionRow(section, note, span) + cols.map(c => statRow(c, players)).join('');
    });
    html += gameRows(players, span) + lastSeasonRows(players, span) + '</tbody></table></div>' + zoneBlock(players);
    $('cmpTable').innerHTML = html;
    $('cmpTable').querySelectorAll('.cmp-photo img').forEach(img => img.addEventListener('error', () => img.remove()));

    const positions = [...new Set(players.map(p => p.pos).filter(Boolean))];
    $('cmpFoot').innerHTML =
      '<p><b>The bar under a number</b> is its percentile among Division I rotation players at that player\'s own position, and the small number beside it is the percentile. '
      + (positions.length > 1 ? 'These players are measured against different groups (' + esc(positions.map(l => POSITION_NAMES[l] || l).join(', ')) + '), so read the numbers across a row and the bars within a column. ' : '')
      + 'A longer bar is always better: for turnovers it means fewer. The gold dot marks the best number in a row when one player stands alone; role and volume rows have no dot.</p>'
      + '<p><b>Level.</b> The numbers are what each player did against his own schedule. The team rating and the lines against the top 150 and top 50 say how hard that schedule was; nothing here adjusts a mid-major line to the Big 12.</p>'
      + (data.past.seasons.length ? '<p><b>Last season</b> is ' + esc(data.past.seasons[0]) + ', built the same way from that season\'s games, with the team each player was on then. '
        + 'Its per-game line is over the whole season, so it rests on far more games than this season\'s so far.</p>' : '')
      + SITE.portal.staffNote(data.staff)
      + '<p><b>BPM</b> is box plus-minus, an estimate from box score numbers, blank under ' + data.pool.meta.minRatedPoss + ' possessions. Only games between two Division I teams count'
      + (logs && logs.last ? ', through ' + new Date(logs.last + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : '') + '.</p>';
  }

  function render() {
    renderPicker();
    renderTable();
  }

  // ------------------------------------------------------------------ load

  function wire() {
    const pick = e => {
      const b = e.target.closest('[data-id]');
      if (b && !b.disabled) toggle(b.dataset.id);
    };
    $('cmpOwn').addEventListener('click', pick);
    $('cmpList').addEventListener('click', pick);
    $('cmpSearch').addEventListener('input', e => { state.search = e.target.value.trim(); renderPicker(); });
    $('cmpGroups').addEventListener('click', e => {
      const b = e.target.closest('[data-group]');
      if (b) { state.group = b.dataset.group; renderPicker(); }
    });
    $('cmpPos').addEventListener('click', e => {
      const b = e.target.closest('[data-pos]');
      if (b) { state.pos = b.dataset.pos || null; renderPicker(); }
    });
    $('cmpTable').addEventListener('click', e => {
      const b = e.target.closest('[data-drop]');
      if (b) toggle(b.dataset.drop);
    });
    $('cmpClear').addEventListener('click', () => { ids = []; keep(); render(); });
    $('cmpPrint').addEventListener('click', () => window.print());
  }

  SITE.portal.load(SEASON).then(loaded => {
    data = loaded;
    $('cmpSeason').textContent = data.pool.season;
    const asked = new URLSearchParams(location.search);
    const fromAddress = (asked.get('ids') || '').split(',').map(s => s.trim()).filter(Boolean);
    ids = (fromAddress.length ? fromAddress : compare.list()).filter((id, i, all) => data.byId.has(id) && all.indexOf(id) === i).slice(0, compare.MAX);
    const add = asked.get('add');
    if (add && data.byId.has(add) && !ids.includes(add) && ids.length < compare.MAX) ids.push(add);
    keep();
    wire();
    render();
    SITE.portal.games(SEASON).then(file => { logs = file; renderTable(); }).catch(() => {});
    SITE.portal.shots(SEASON).then(file => { shotData = file; renderTable(); }).catch(() => {});
  }).catch(err => {
    $('cmpCount').textContent = 'The pool file for ' + SEASON + ' could not be loaded (' + err.message + '). Run the pipeline, then reload.';
  });
})();
