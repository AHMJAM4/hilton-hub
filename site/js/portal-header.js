// The portal header on a player's profile (player.html?pid=<ESPN id>): his status, class,
// size, the level he plays at, the school he came from and his ratings next to last
// season's, read from the portal pool and the careers file, with links to his card on the
// board and to the compare page. A player who is not in the pool file gets no header and
// the profile is unchanged.
//
// Styled by css/portal-card.css, the same chips and tiles as the card.
(function () {
  'use strict';
  const SITE = window.SITE || (window.SITE = {});
  const { esc, feet, ordinal, fmt, POSITION_NAMES, CLASS_NAMES } = SITE.portal;
  const RATINGS = ['bpm', 'obpm', 'dbpm', 'onOff'];

  // A rating as a tile. The tick on its bar and the line under it are last season's, when he has one.
  function tile(data, p, c) {
    const pct = p.p[c.id], was = (p.prev || [])[0] || null;
    const fewer = c.lower || data.pool.meta.lowerIsBetter.includes(c.id);
    const note = pct == null ? (p[c.id] == null ? 'no number yet' : 'no percentile')
      : ordinal(pct) + ' percentile' + (fewer ? ', fewer is better' : '');
    return '<div class="pc-tile' + (c.main ? ' is-main' : '') + '" data-stat="' + esc(c.id) + '" title="' + esc(c.tip || c.label) + '">'
      + '<div class="pc-tile-label">' + esc(c.label) + (c.id === 'bpm' ? ' <span class="pc-sub">estimate</span>' : '') + '</div>'
      + '<div class="pc-tile-val' + (p[c.id] == null ? ' none' : '') + '">' + fmt(p[c.id], c) + '</div>'
      + '<span class="pc-bar' + (pct == null ? ' empty' : '') + '">' + (pct == null ? '' : '<i style="width:' + pct + '%"></i>')
      + (was && was.q && was.p[c.id] != null ? '<b class="pc-was" style="left:' + was.p[c.id] + '%"></b>' : '') + '</span>'
      + '<div class="pc-note">' + esc(note) + '</div>'
      + (was && was[c.id] != null ? '<div class="pc-note pc-was-note" title="' + esc(was.season + (was.t.name ? ' at ' + was.t.name : '') + ': ' + fmt(was[c.id], c)
        + (!was.q ? ", on under a fifth of his team's minutes" : was.p[c.id] == null ? ''
          : ', ' + ordinal(was.p[c.id]) + ' percentile among that season\'s rotation ' + (POSITION_NAMES[was.pos] || 'players'))) + '">'
        + esc(was.season.slice(2) + ' ' + fmt(was[c.id], c)) + '</div>' : '')
      + '</div>';
  }

  function draw(data, p) {
    const t = p.t, own = t.group === 'own';
    const chip = (text, tip) => '<span class="pc-chip"' + (tip ? ' title="' + esc(tip) + '"' : '') + '>' + text + '</span>';
    const chips = [];
    if (p.pos) {
      chips.push(chip('<b>' + esc(p.pos) + '</b>' + (p.posNum == null ? '' : ' ' + p.posNum.toFixed(1)),
        'Estimated position on a scale from 1, a point guard, to 5, a center' + (p.listed ? '. ESPN lists him as ' + p.listed : '')));
    }
    if (p.cls) chips.push(chip(esc(CLASS_NAMES[p.cls] || p.cls)));
    if (p.ht != null) chips.push(chip(esc(feet(p.ht))));
    if (p.wt != null) chips.push(chip(p.wt + ' lb'));
    if (p.home) chips.push(chip(esc(p.home)));
    const was = (p.prev || [])[0];
    if (was && was.t.id != null && String(was.t.id) !== String(t.id)) {
      chips.push(chip('from <b>' + esc(was.t.name) + '</b>', 'Played ' + was.season + ' at ' + was.t.name + ' (' + was.t.conf
        + (was.t.rank == null ? '' : ', team rated ' + ordinal(was.t.rank)) + ')'));
    }
    chips.push(chip(esc(t.conf) + ' · ' + esc((data.pool.meta.groups[t.group] || {}).label || ''), 'His conference'));
    if (t.rank != null) chips.push(chip('Team rated ' + ordinal(t.rank) + ' of ' + data.pool.teams.length, "The team's place in the site's schedule-adjusted net rating"));
    if (!p.q) chips.push('<span class="pc-chip warn" title="Under a fifth of his team\'s minutes, so his numbers rest on little playing time">small sample</span>');
    const cols = (data.main ? [data.main] : []).concat(RATINGS.map(id => SITE.portal.COLS.find(c => c.id === id))).filter(Boolean);
    return '<div class="ph-strip" id="portalHeaderStrip">'
      + '<div class="ph-row">' + (own ? '<span class="pc-status own">On the roster</span>'
        : '<span class="pc-status" title="Everyone is on the watch list until the portal window opens on April 6">Watch list</span>')
      + '<div class="pc-chips" style="margin-top:0">' + chips.join('') + '</div></div>'
      + '<div class="ph-row"><div class="pc-tiles ph-tiles">' + cols.map(c => tile(data, p, c)).join('') + '</div>'
      + '<div class="ph-actions"><a class="pc-btn solid" href="portal.html?card=' + encodeURIComponent(p.id) + '">Card on the portal board</a>'
      + '<a class="pc-btn" href="compare.html?add=' + encodeURIComponent(p.id) + '">Compare</a></div></div>'
      + '<div class="pc-note">Percentiles are among Division I rotation ' + esc(POSITION_NAMES[p.pos] || 'players') + '. Games between two Division I teams only.'
      + ((p.prev || [])[0] ? ' The tick on a bar is where he stood in ' + esc(p.prev[0].season) + '.' : '') + '</div>'
      + '</div>';
  }

  // Fill host with the header for the player with this ESPN id, if the pool has him.
  function fill(id, host, season) {
    if (!id || !host) return Promise.resolve(false);
    return SITE.portal.load(season || SITE.currentSeason).then(data => {
      const p = data.byId.get(String(id));
      if (!p || !document.contains(host)) return false;
      host.innerHTML = draw(data, p);
      // The page's "not built yet" note is about the offseason profile, not this one.
      document.documentElement.classList.add('has-portal-header');
      return true;
    }).catch(() => false);
  }

  SITE.portalHeader = { fill };
})();
