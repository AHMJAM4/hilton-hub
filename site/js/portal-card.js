// The player card: one screen on one player from the portal pool. It answers six
// questions: who he is, where he stands among Division I players at his position, what he
// did in earlier seasons and where, where his shots come from, what he did against better
// teams, and how his last five games went.
//
// The board opens it from a row (js/portal-board.js) and any page can link to it with
// portal.html?card=<ESPN id>. Everything on it comes from files the site already builds:
// the pool for the numbers and percentiles, the careers file for earlier seasons (laid on
// the player as .prev by js/portal-data.js), data/league_lite_shots_<season>.json for the
// zones and data/league_games_<season>.json for the game log. The last two are fetched the
// first time a card opens.
(function () {
  'use strict';
  const SITE = window.SITE || (window.SITE = {});
  const { esc, feet, ordinal, fmt, POSITION_NAMES, CLASS_NAMES, compare } = SITE.portal;

  // The bars under "Against Division I ...", in reading order.
  const BARS = ['pts100', 'tsPct', 'fg3Pct', 'fg3a100', 'ftPct', 'astPct', 'tovPct', 'trbPct', 'stlPct', 'blkPct'];
  const RATINGS = ['bpm', 'obpm', 'dbpm', 'onOff'];
  const LAST = 5;

  let panel = null, backdrop = null, ctx = null, player = null, opener = null, ticket = 0;

  const col = id => SITE.portal.COLS.find(c => c.id === id);
  const one = n => (n == null ? '—' : n.toFixed(1));
  const day = iso => {
    const d = new Date(iso + 'T12:00:00');
    return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  // What a percentile means for this player, in words: "82nd percentile".
  function standing(p, c) {
    const pct = p.p[c.id];
    if (pct != null) {
      const fewer = c.lower || ctx.pool.meta.lowerIsBetter.includes(c.id);
      return ordinal(pct) + ' percentile' + (fewer ? ', fewer is better' : '');
    }
    const floor = ctx.pool.meta.floors[c.id];
    if (p[c.id] != null && floor && p[floor.field] < floor.min) return 'on ' + p[floor.field] + ' attempts, ' + floor.min + ' needed for a percentile';
    return p[c.id] == null ? 'no number yet' : 'no percentile';
  }

  // His most recent earlier season, or null. The careers file lists them newest first.
  const lastSeason = p => (p.prev && p.prev[0]) || null;

  // The bar is this season's percentile; the tick on it is last season's. A season outside
  // his team's rotation gets no tick: a percentile on a few minutes says little.
  function bar(p, c) {
    const pct = p.p[c.id], was = lastSeason(p), before = was && was.q ? was.p[c.id] : null;
    return '<span class="pc-bar' + (pct == null ? ' empty' : '') + '">' + (pct == null ? '' : '<i style="width:' + pct + '%"></i>')
      + (before == null ? '' : '<b class="pc-was" style="left:' + before + '%"></b>') + '</span>';
  }

  // The same number a season earlier, in words: "2025-26: 34.1 (71st)". Empty when he has none.
  // A rating tile is narrow, so there it is the short form, "25-26 +4.2"; the tick carries the rest.
  function wasNote(p, c, short) {
    const was = lastSeason(p);
    if (!was || was[c.id] == null) return '';
    const pct = was.p[c.id], floor = ctx.pool.meta.floors[c.id];
    let text = (short ? was.season.slice(2) + ' ' : was.season + ': ') + fmt(was[c.id], c);
    if (!short && !was.q) text += ', small sample';
    else if (!short && pct != null) text += ' (' + ordinal(pct) + ')';
    else if (!short && floor && was[floor.field] != null && was[floor.field] < floor.min) text += ' on ' + was[floor.field] + ' attempts';
    const tip = was.season + (was.t.name ? ' at ' + was.t.name : '') + ': ' + fmt(was[c.id], c)
      + (!was.q ? ", on under a fifth of his team's minutes" : pct == null ? '' : ', ' + ordinal(pct) + ' percentile among that season\'s rotation ' + (POSITION_NAMES[was.pos] || 'players'));
    return '<div class="pc-note pc-was-note" title="' + esc(tip) + '">' + esc(text) + '</div>';
  }

  function statBlock(p, c) {
    const sub = c.sub ? ' <span class="pc-sub">(' + p[c.sub[0]] + '-' + p[c.sub[1]] + ')</span>' : '';
    return '<div class="pc-stat" data-stat="' + esc(c.id) + '" title="' + esc(c.tip || c.label) + '">'
      + '<div class="pc-stat-top"><span class="pc-stat-label">' + esc(c.label) + sub + '</span>'
      + '<span class="pc-stat-val' + (p[c.id] == null ? ' none' : '') + '">' + fmt(p[c.id], c) + '</span></div>'
      + bar(p, c) + '<div class="pc-note">' + esc(standing(p, c)) + '</div>' + wasNote(p, c) + '</div>';
  }

  function ratingTile(p, c, extra) {
    return '<div class="pc-tile' + (c.main ? ' is-main' : '') + '" data-stat="' + esc(c.id) + '" title="' + esc(c.tip || c.label) + '">'
      + '<div class="pc-tile-label">' + esc(c.label) + (extra ? ' <span class="pc-sub">' + esc(extra) + '</span>' : '') + '</div>'
      + '<div class="pc-tile-val' + (p[c.id] == null ? ' none' : '') + '">' + fmt(p[c.id], c) + '</div>'
      + bar(p, c) + '<div class="pc-note">' + esc(standing(p, c)) + '</div>' + wasNote(p, c, true) + '</div>';
  }

  function chips(p) {
    const out = [];
    const chip = (text, tip) => out.push('<span class="pc-chip"' + (tip ? ' title="' + esc(tip) + '"' : '') + '>' + text + '</span>');
    if (p.pos) {
      chip('<b>' + esc(p.pos) + '</b>' + (p.posNum == null ? '' : ' ' + p.posNum.toFixed(1)),
        'Estimated position ' + (p.posNum == null ? '' : p.posNum.toFixed(1) + ' ') + 'on a scale from 1, a point guard, to 5, a center'
        + (p.listed ? '. ESPN lists him as ' + p.listed : ''));
    }
    if (p.cls) chip(esc(CLASS_NAMES[p.cls] || p.cls));
    if (p.ht != null) chip(esc(feet(p.ht)));
    if (p.wt != null) chip(p.wt + ' lb');
    if (p.home) chip(esc(p.home));
    const was = lastSeason(p);
    if (was && was.t.id != null && String(was.t.id) !== String(p.t.id)) {
      chip('from <b>' + esc(was.t.name) + '</b>', 'Played ' + was.season + ' at ' + was.t.name + ' (' + was.t.conf
        + (was.t.rank == null ? '' : ', team rated ' + ordinal(was.t.rank)) + ')');
    }
    const role = [];
    const tag = (text, tip) => role.push('<span class="pc-chip"' + (tip ? ' title="' + esc(tip) + '"' : '') + '>' + text + '</span>');
    tag(p.gp + (p.gp === 1 ? ' game' : ' games') + ', ' + p.gs + (p.gs === 1 ? ' start' : ' starts'), 'Games against Division I teams');
    if (p.mpg != null) tag(p.mpg.toFixed(1) + ' min');
    if (p.minPct != null) tag(Math.round(p.minPct) + "% of team minutes");
    if (p.usg != null) tag(p.usg.toFixed(1) + '% usage', "Share of the team's possessions he used while on the floor");
    if (!p.q) role.push('<span class="pc-chip warn" title="Under a fifth of his team\'s minutes, so his numbers rest on little playing time">small sample</span>');
    return '<div class="pc-chips">' + out.join('') + '</div><div class="pc-chips">' + role.join('') + '</div>';
  }

  function head(p) {
    const t = p.t, teams = ctx.pool.teams.length;
    const initials = p.name.split(/\s+/).filter(Boolean).map(w => w[0]).slice(0, 2).join('').toUpperCase();
    const own = t.group === 'own';
    const level = t.rank == null ? '' : 'Team rated ' + ordinal(t.rank) + ' of ' + teams;
    const group = (ctx.pool.meta.groups[t.group] || {}).label || '';
    return '<div class="pc-head">'
      + '<div class="pc-photo"><span>' + esc(initials) + '</span>'
      + (p.photo && SITE.headshot ? '<img alt="" src="' + esc(SITE.headshot(p.id)) + '">' : '') + '</div>'
      + '<div class="pc-who"><h2 id="pcName">' + esc(p.name) + '</h2>'
      + '<div class="pc-team"><a href="team.html?team=' + encodeURIComponent(t.abbrev) + '">' + esc(t.name) + '</a> · ' + esc(t.conf) + '</div>'
      + '<div class="pc-level" title="The site\'s schedule-adjusted net rating">' + esc([level, group].filter(Boolean).join(' · ')) + '</div></div>'
      + (own ? '<span class="pc-status own">On the roster</span>'
        : '<span class="pc-status" title="Everyone is on the watch list until the portal window opens on April 6">Watch list</span>')
      + '</div>';
  }

  function lineRow(label, l) {
    if (!l.g) return '<tr><th scope="row">' + esc(label) + '</th><td>0</td><td colspan="6" class="pc-none">no games yet</td></tr>';
    return '<tr><th scope="row">' + esc(label) + '</th><td>' + l.g + '</td><td>' + one(l.mpg) + '</td><td>' + one(l.ppg) + '</td><td>' + one(l.rpg)
      + '</td><td>' + one(l.apg) + '</td><td>' + one(l.ts) + '</td><td>' + l.fg3m + '-' + l.fg3a + '</td></tr>';
  }

  // One row per season, this one first: where he played and his per-game line, with box
  // plus-minus as the one rating that is built the same way in every season.
  function seasonsHtml(p, now) {
    const bpm = col('bpm');
    const cell = v => '<td>' + v + '</td>';
    const row = (season, team, note, cells) => '<tr><th scope="row"><span class="pc-date">' + esc(season) + '</span> <span class="pc-opp">' + esc(team) + '</span>'
      + (note ? ' <i>' + esc(note) + '</i>' : '') + '</th>' + cells + '</tr>';
    const rows = [row(ctx.pool.season, p.t.name, p.t.rank == null ? '' : '#' + p.t.rank, now && now.g
      ? cell(now.g) + cell(one(now.mpg)) + cell(one(now.ppg)) + cell(one(now.rpg)) + cell(one(now.apg)) + cell(one(now.ts)) + cell(now.fg3m + '-' + now.fg3a) + cell(fmt(p.bpm, bpm))
      : '<td>' + p.gp + '</td><td colspan="7" class="pc-none">game lines not loaded</td>')];
    ((ctx.past && ctx.past.seasons) || []).forEach(season => {
      const line = (p.prev || []).find(l => l.season === season);
      rows.push(line
        ? row(season, line.t.name || '', line.t.rank == null ? '' : '#' + line.t.rank,
          cell(line.gp) + cell(one(line.mpg)) + cell(one(line.ppg)) + cell(one(line.rpg)) + cell(one(line.apg)) + cell(one(line.tsPct))
          + cell(line.fg3m + '-' + line.fg3a) + cell(fmt(line.bpm, bpm)))
        : '<tr class="pc-absent"><th scope="row"><span class="pc-date">' + esc(season) + '</span></th><td colspan="8" class="pc-none">no Division I games</td></tr>');
    });
    return '<table class="pc-table" id="pcSeasons"><thead><tr><th scope="col"></th><th scope="col">G</th><th scope="col">MIN</th><th scope="col">PTS</th>'
      + '<th scope="col">REB</th><th scope="col">AST</th><th scope="col">TS%</th><th scope="col">3P</th><th scope="col">BPM</th></tr></thead><tbody>' + rows.join('') + '</tbody></table>';
  }

  function gamesHtml(log) {
    const where = { Home: 'vs', Away: '@', Neutral: 'n' };
    const recent = log.rows.slice(-LAST).reverse();
    const splits = '<table class="pc-table" id="pcSplits"><thead><tr><th scope="col"></th><th scope="col">G</th><th scope="col">MIN</th><th scope="col">PTS</th>'
      + '<th scope="col">REB</th><th scope="col">AST</th><th scope="col">TS%</th><th scope="col">3P</th></tr></thead><tbody>'
      + lineRow('Season', log.season) + lineRow('vs Top 150', log.top150) + lineRow('vs Top 50', log.top50) + '</tbody></table>';
    const games = recent.length
      ? '<table class="pc-table" id="pcGames"><thead><tr><th scope="col"></th><th scope="col"></th><th scope="col">MIN</th><th scope="col">PTS</th>'
        + '<th scope="col">FG</th><th scope="col">3P</th><th scope="col">REB</th><th scope="col">AST</th></tr></thead><tbody>'
        + recent.map(g => '<tr><th scope="row" title="' + esc((g.loc === 'Away' ? 'at ' : g.loc === 'Neutral' ? 'neutral floor, against ' : 'home against ') + g.oppName
          + (g.oppRank == null ? '' : ', rated ' + ordinal(g.oppRank))) + '">'
          + '<span class="pc-date">' + esc(day(g.date)) + '</span> <span class="pc-opp">' + (where[g.loc] || '') + ' ' + esc(g.oppName || g.opp) + '</span>' + (g.oppRank == null ? '' : ' <i>#' + g.oppRank + '</i>') + '</th>'
          + '<td class="pc-res">' + (g.win == null ? '' : (g.win ? 'W' : 'L') + (g.teamPts == null || g.oppPts == null ? '' : ' ' + g.teamPts + '-' + g.oppPts)) + '</td>'
          + '<td>' + g.min + '</td><td>' + g.pts + '</td><td>' + g.fgm + '-' + g.fga + '</td><td>' + g.fg3m + '-' + g.fg3a + '</td><td>' + g.reb + '</td><td>' + g.ast + '</td></tr>').join('')
        + '</tbody></table>'
      : '<div class="pc-none">No game against a Division I team yet.</div>';
    return { splits, games };
  }

  function actions(p) {
    const on = compare.has(p.id), full = !on && compare.list().length >= compare.MAX;
    return '<a class="pc-btn solid" id="pcProfile" href="player.html?pid=' + encodeURIComponent(p.id) + '&amp;name=' + encodeURIComponent(p.name) + '">Full profile</a>'
      // A plain link, so it also works in a single-file preview: the address carries the list with him on it.
      + (full ? '<button class="pc-btn" id="pcCompareGo" type="button" disabled title="The compare list already holds ' + compare.MAX + ' players. Remove one on the compare page.">Compare</button>'
        : '<a class="pc-btn" id="pcCompareGo" href="' + esc(compare.link(on ? compare.list() : [...compare.list(), String(p.id)])) + '">Compare</a>')
      + '<button class="pc-btn" id="pcCompareAdd" type="button" aria-pressed="' + on + '"' + (full ? ' disabled title="The compare list already holds ' + compare.MAX + ' players."' : '')
      + '>' + (on ? 'On the compare list' : 'Add to compare list') + '</button>';
  }

  function draw() {
    const p = player, pos = POSITION_NAMES[p.pos];
    const list = ctx.list || [];
    const at = list.indexOf(p);
    const main = ctx.main && p[ctx.main.id] !== undefined ? ctx.main : null;
    const tiles = (main ? [main] : []).concat(RATINGS.map(col)).filter(Boolean);
    const past = (ctx.past && ctx.past.seasons) || [];
    panel.innerHTML = '<div class="pc-top">'
      + (at >= 0 ? '<button class="pc-step" type="button" data-step="-1" aria-label="Previous player on the board"' + (at === 0 ? ' disabled' : '') + '>‹</button>'
        + '<span class="pc-at">' + (at + 1).toLocaleString() + ' of ' + list.length.toLocaleString() + ' on the board</span>'
        + '<button class="pc-step" type="button" data-step="1" aria-label="Next player on the board"' + (at === list.length - 1 ? ' disabled' : '') + '>›</button>' : '<span class="pc-at"></span>')
      + '<button class="pc-close" type="button" aria-label="Close the player card">×</button></div>'
      + '<div class="pc-body">' + head(p) + chips(p)
      + '<div class="pc-tiles">' + tiles.map(c => ratingTile(p, c, c.id === 'bpm' ? 'estimate' : '')).join('') + '</div>'
      + '<div class="pc-h"><h3>Against Division I ' + esc(pos || 'players') + '</h3><span>bar = percentile among rotation players'
      + (lastSeason(p) ? ' · <b class="pc-was key"></b> = ' + esc(lastSeason(p).season) : '') + '</span></div>'
      + '<div class="pc-stats">' + BARS.map(col).filter(Boolean).map(c => statBlock(p, c)).join('') + '</div>'
      + (past.length ? '<div class="pc-h"><h3>Season by season</h3><span>per game</span></div>'
        + '<div id="pcSeasonsBox"><div class="pc-none">Loading games…</div></div>' : '')
      + '<div class="pc-h"><h3>Shot zones</h3><span>' + (p.astdPct == null ? '' : Math.round(p.astdPct) + '% of makes assisted') + '</span></div>'
      + '<div id="pcZones" class="pc-zones"><div class="pc-none">Loading shots…</div></div>'
      + '<div class="pc-h"><h3>Against better teams</h3><span>per game, opponents by the site\'s ratings</span></div>'
      + '<div id="pcSplitsBox"><div class="pc-none">Loading games…</div></div>'
      + '<div class="pc-h"><h3>Last five games</h3><span id="pcThrough"></span></div>'
      + '<div id="pcGamesBox"><div class="pc-none">Loading games…</div></div>'
      + '<p class="pc-foot">Games between two Division I teams only. Numbers after a # are places in the site\'s schedule-adjusted ratings.'
      + (p.poss != null ? ' ' + Number(p.poss).toLocaleString() + ' possessions on the floor this season.' : '')
      + (past.length ? ' Earlier seasons are built the same way from that season\'s games, and their percentiles are among that season\'s players.' : '') + '</p>'
      + '</div><div class="pc-actions">' + actions(p) + '</div>';
    const img = panel.querySelector('.pc-photo img');
    if (img) img.addEventListener('error', () => img.remove());
    panel.querySelector('.pc-body').scrollTop = 0;

    const mine = ++ticket;
    SITE.portal.shots(ctx.pool.season).then(data => {
      if (mine !== ticket) return;
      const html = SITE.portal.zoneChart(data, p);
      document.getElementById('pcZones').innerHTML = html || '<div class="pc-none">No shot with a recorded location this season.</div>';
    }).catch(() => {
      if (mine === ticket) document.getElementById('pcZones').innerHTML = '<div class="pc-none">The shot file could not be loaded.</div>';
    });
    SITE.portal.games(ctx.pool.season).then(log => {
      if (mine !== ticket) return;
      const mineLog = SITE.portal.gameLog(log, ctx.pool, p.id);
      const html = gamesHtml(mineLog);
      document.getElementById('pcSplitsBox').innerHTML = html.splits;
      document.getElementById('pcGamesBox').innerHTML = html.games;
      document.getElementById('pcThrough').textContent = log.last ? 'data through ' + day(log.last) : '';
      if (past.length) document.getElementById('pcSeasonsBox').innerHTML = seasonsHtml(p, mineLog.season);
    }).catch(() => {
      if (mine !== ticket) return;
      document.getElementById('pcSplitsBox').innerHTML = '<div class="pc-none">The game file could not be loaded.</div>';
      document.getElementById('pcGamesBox').innerHTML = '';
      if (past.length) document.getElementById('pcSeasonsBox').innerHTML = seasonsHtml(p, null);
    });
  }

  function setAddress(id) {
    try {
      const url = new URL(location.href);
      if (id) url.searchParams.set('card', id); else url.searchParams.delete('card');
      history.replaceState(null, '', url);
    } catch (e) { /* a page opened from a file keeps its address */ }
  }

  function step(by) {
    const list = ctx.list || [], at = list.indexOf(player);
    const next = list[at + by];
    if (at < 0 || !next) return;
    player = next;
    setAddress(player.id);
    draw();
    const button = panel.querySelector('.pc-step[data-step="' + by + '"]:not([disabled])') || panel.querySelector('.pc-close');
    button.focus();
  }

  function changed() {
    panel.querySelector('.pc-actions').innerHTML = actions(player);
    if (ctx.onCompare) ctx.onCompare();
  }

  function onClick(e) {
    const target = e.target.closest('button, a');
    if (!target) return;
    if (target.classList.contains('pc-close')) return close();
    if (target.dataset.step) return step(Number(target.dataset.step));
    if (target.id === 'pcCompareAdd') {
      if (compare.has(player.id)) compare.remove(player.id); else compare.add(player.id);
      changed();
      panel.querySelector('#pcCompareAdd').focus();
    }
    if (target.id === 'pcCompareGo' && target.href) compare.add(player.id);
  }

  function onKey(e) {
    if (!panel || panel.hidden) return;
    if (e.key === 'Escape') { e.preventDefault(); return close(); }
    const typing = /^(INPUT|SELECT|TEXTAREA)$/.test((e.target.tagName || ''));
    if (!typing && !e.altKey && !e.ctrlKey && !e.metaKey) {
      if (e.key === 'ArrowLeft') { e.preventDefault(); return step(-1); }
      if (e.key === 'ArrowRight') { e.preventDefault(); return step(1); }
    }
    if (e.key !== 'Tab') return;
    // Keep the Tab key inside the card while it is open.
    const stops = [...panel.querySelectorAll('a[href], button:not([disabled]), [tabindex="0"]')].filter(el => el.offsetParent !== null);
    if (!stops.length) return;
    const first = stops[0], last = stops[stops.length - 1];
    if (e.shiftKey && (document.activeElement === first || document.activeElement === panel)) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  function make() {
    backdrop = document.createElement('div');
    backdrop.className = 'pc-backdrop';
    backdrop.hidden = true;
    backdrop.addEventListener('click', close);
    panel = document.createElement('aside');
    panel.className = 'pc-panel';
    panel.id = 'pcPanel';
    panel.hidden = true;
    panel.tabIndex = -1;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-labelledby', 'pcName');
    panel.addEventListener('click', onClick);
    document.addEventListener('keydown', onKey);
    document.body.append(backdrop, panel);
  }

  // open(player, { pool, main, past, list, onCompare }, opener)
  //   pool       the pool file the player came from
  //   main       the staff's main rating column, when there is one
  //   past       what SITE.portal.history returned: the earlier seasons laid on the players
  //   list       the players in the order the page shows them, for the previous and next buttons
  //   onCompare  called after the compare list changes
  function open(p, context, from) {
    if (!panel) make();
    ctx = context;
    player = p;
    opener = from || document.activeElement;
    backdrop.hidden = false;
    panel.hidden = false;
    document.documentElement.classList.add('pc-open');
    setAddress(p.id);
    draw();
    panel.focus();
  }

  function close() {
    if (!panel || panel.hidden) return;
    ticket++;
    panel.hidden = true;
    backdrop.hidden = true;
    document.documentElement.classList.remove('pc-open');
    setAddress(null);
    if (opener && document.contains(opener) && opener.focus) opener.focus();
    opener = null;
  }

  SITE.portalCard = { open, close, isOpen: () => !!panel && !panel.hidden, current: () => (panel && !panel.hidden ? player : null) };
})();
