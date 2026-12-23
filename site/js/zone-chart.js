// Hilton Hub shot zone map.
//
// The team page, the player page, the shot charts page and the in-season
// dashboard each show a half court split into zones. They all draw it through
// this file, so a colour means the same thing on every page and a number is as
// easy to read on one page as on the next. A page hands over its zone shapes
// and each zone's counts. This file picks the fill, sets the labels, draws the
// key under the court and answers the mouse and the keyboard.
//
// The numbers are HTML laid over the drawing, sized in screen pixels by
// css/zone-chart.css, so they stay readable when the court is drawn small.
(function () {
  'use strict';
  var SITE = window.SITE || (window.SITE = {});

  // Five steps from worse for the team, through grey, to better. The two ends
  // were picked so that every pair of steps stays apart for readers with
  // red-green colour blindness, which the old green and red did not, and so
  // that near-black numbers read on all of them. Change them together.
  var FILL = { worse2: '#E26C3B', worse1: '#FCAF91', even: '#E9EBEE', better1: '#71D9CB', better2: '#00AB9C' };
  // Share of shots: one hue, light to dark.
  var SHARE_FILL = ['#E7F0FA', '#B6D5F8', '#84B9F3', '#519CED'];
  var SHARE_CUTS = [6, 12, 22];
  // A zone with fewer shots than this is hatched, not coloured: three misses
  // would otherwise be the loudest thing on the court.
  var MIN_SHOTS = 5;

  // The half court every page but the dashboard draws on: tenths of a foot,
  // basket at 0,0, baseline along the top. Still the NBA-shaped lines the pages
  // were built with (docs/port_notes.md).
  var COURT_BOX = [-250, -47.5, 500, 470];
  var COURT = '<rect class="zc-edge" x="-250" y="-47.5" width="500" height="470"/>' +
    '<rect x="-80" y="-47.5" width="160" height="190"/>' +
    '<circle cx="0" cy="142.5" r="60"/>' +
    '<path d="M -220 -47.5 L -220 92.5 A 237.5 237.5 0 0 0 220 92.5 L 220 -47.5"/>' +
    '<path d="M -40 0 A 40 40 0 0 0 40 0"/>' +
    '<line class="zc-rim" x1="-30" y1="-7.5" x2="30" y2="-7.5"/>' +
    '<circle class="zc-rim" cx="0" cy="0" r="7.5"/>';

  // The twelve zones of the league file (team and player pages). lx and ly are
  // where the label is centred; a corner's label sits on the sideline, half in
  // the margin, because the corner is too narrow to hold a number.
  var LEAGUE_ZONES = [
    { name: 'Restricted Area',        lx: 0,    ly: -26.5, d: 'M -40 -47.5 L -40 0 A 40 40 0 0 0 40 0 L 40 -47.5 Z' },
    { name: 'Paint (Non-RA)',         lx: 0,    ly: 112,  d: 'M -80 -47.5 L -80 142.5 L 80 142.5 L 80 -47.5 L 40 -47.5 L 40 0 A 40 40 0 0 1 -40 0 L -40 -47.5 Z' },
    { name: 'Left Baseline Mid',      lx: -150, ly: 19,   d: 'M -220 -47.5 L -80 -47.5 L -80 85 L -220 85 Z' },
    { name: 'Right Baseline Mid',     lx: 150,  ly: 19,   d: 'M 80 -47.5 L 220 -47.5 L 220 85 L 80 85 Z' },
    { name: 'Left Elbow / Wing Mid',  lx: -142, ly: 134,  d: 'M -220 85 L -80 85 L -80 142.5 L -75 225 L -165 170 A 237.5 237.5 0 0 1 -220 92.5 Z' },
    { name: 'Right Elbow / Wing Mid', lx: 142,  ly: 134,  d: 'M 80 85 L 220 85 L 220 92.5 A 237.5 237.5 0 0 1 165 170 L 75 225 L 80 142.5 Z' },
    { name: 'Center Mid-Range',       lx: 0,    ly: 180,  d: 'M -80 142.5 L 80 142.5 L 75 225 A 237.5 237.5 0 0 1 -75 225 Z' },
    { name: 'Left Corner 3',          edge: 'left',  ly: 22.5, d: 'M -250 -47.5 L -220 -47.5 L -220 92.5 L -250 92.5 Z' },
    { name: 'Right Corner 3',         edge: 'right', ly: 22.5, d: 'M 220 -47.5 L 250 -47.5 L 250 92.5 L 220 92.5 Z' },
    { name: 'Left Wing 3',            lx: -182, ly: 292,  d: 'M -250 92.5 L -220 92.5 A 237.5 237.5 0 0 0 -165 170 L -85 222 L -115 422.5 L -250 422.5 Z' },
    { name: 'Right Wing 3',           lx: 182,  ly: 292,  d: 'M 220 92.5 L 250 92.5 L 250 422.5 L 115 422.5 L 85 222 L 165 170 A 237.5 237.5 0 0 0 220 92.5 Z' },
    { name: 'Center / Top 3',         lx: 0,    ly: 328,  d: 'M -85 222 A 237.5 237.5 0 0 0 85 222 L 115 422.5 L -115 422.5 Z' }
  ];

  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(v) { return Math.round(v * 100) / 100; }
  // "+2", "-6.5" with a real minus sign.
  function signed(v) { return (v > 0 ? '+' : v < 0 ? '\u2212' : '') + String(Math.round(Math.abs(v) * 10) / 10); }
  // A gap in points, always to one decimal: "+3.6", "-4.0", and "0.0" for a gap that rounds away.
  function gap(v) {
    var r = Math.round(v * 10) / 10;
    return (r > 0 ? '+' : r < 0 ? '\u2212' : '') + Math.abs(r).toFixed(1);
  }

  // Which of the five steps a zone gets. rel is how far the zone sits from its
  // benchmark in the direction that is good for the team, in the page's own
  // units, so each page's cut-offs apply exactly as that page wrote them.
  function fgStep(rel, cuts) {
    var farBad = cuts.farBad == null ? cuts.far : cuts.farBad;
    var nearBad = cuts.nearBad == null ? cuts.near : cuts.nearBad;
    if (rel >= cuts.far) return 'better2';
    if (rel >= cuts.near) return 'better1';
    if (rel <= -farBad) return 'worse2';
    if (rel <= -nearBad) return 'worse1';
    return 'even';
  }
  function shareStep(share, cuts) {
    var i = 0;
    while (i < cuts.length && share >= cuts[i]) i += 1;
    return i;
  }

  var drawn = 0;

  // Returns the chart as an HTML string.
  //
  //   box       [x, y, width, height] of the court in the zones' own units
  //   court     the court's lines as SVG shapes with no colours of their own
  //   zones     [{ name, d, lx, ly, edge, made, att, share, bench, rel }]
  //             share and bench are out of 100; bench may be null
  //   marks     SVG drawn over the zones and under the numbers (shot dots)
  //   colorBy   'fg' (default) or 'share'
  //   cuts      { near, far, nearBad, farBad } in rel's units; cutScale turns
  //             them into percentage points for the key (100 for fractions)
  //   isDef     the numbers are the opponents', so a low one is the good one
  //   decimals  places on the percentage printed in a zone (default 0)
  //   basis     what the zones are compared with, e.g. "D-I average"
  //   title     read out by a screen reader
  //   marksKey  HTML added to the key, for the marks
  function render(o) {
    var box = o.box || COURT_BOX;
    var gutter = o.gutter == null ? 30 : o.gutter;
    var pad = 4;
    var vb = [box[0] - gutter, box[1] - pad, box[2] + 2 * gutter, box[3] + 2 * pad];
    var byShare = o.colorBy === 'share';
    var floor = o.minShots == null ? MIN_SHOTS : o.minShots;
    var shareCuts = o.shareCuts || SHARE_CUTS;
    var cuts = o.cuts || { near: 3, far: 8 };
    var dec = o.decimals || 0;
    var hatch = 'zcHatch' + (++drawn);
    var who = o.isDef ? 'Opponents' : '';
    var paths = '', labels = '', hatched = false;

    (o.zones || []).forEach(function (z) {
      var att = Number(z.att) || 0, made = Number(z.made) || 0;
      var share = Number(z.share) || 0;
      var pct = att ? (made / att) * 100 : null;
      var quiet = !byShare && (att < floor || att === 0 || z.rel == null);
      var fill;
      if (byShare) fill = SHARE_FILL[shareStep(share, shareCuts)];
      else if (quiet) { fill = 'url(#' + hatch + ')'; hatched = true; }
      else fill = FILL[fgStep(z.rel, cuts)];

      var said = z.name + (who ? ', opponents' : '') + ': ' +
        (att ? made + ' of ' + att + ', ' + pct.toFixed(1) + ' percent' : 'no shots') +
        (z.bench != null && att ? ', ' + (o.basis || 'average') + ' ' + Number(z.bench).toFixed(1) + ' percent' : '') +
        ', ' + share.toFixed(1) + ' percent of shots';
      paths += '<path class="zc-zone" d="' + esc(z.d) + '" fill="' + fill + '" tabindex="0" role="img"' +
        ' aria-label="' + esc(said) + '" data-zc-name="' + esc(z.name) + '" data-zc-who="' + esc(who) + '"' +
        ' data-zc-made="' + made + '" data-zc-att="' + att + '" data-zc-share="' + num(share) + '"' +
        (z.bench != null ? ' data-zc-bench="' + num(Number(z.bench)) + '" data-zc-basis="' + esc(o.basis || 'Average') + '"' : '') +
        (quiet && att > 0 && att < floor ? ' data-zc-floor="' + floor + '"' : '') + '/>';

      var main = byShare ? share.toFixed(0) + '%' : (att ? pct.toFixed(dec) + '%' : '\u2014');
      var text = '<b>' + main + '</b>' + (att ? '<span>' + made + '-' + att + '</span>' : '');
      var cls = 'zc-lbl' + (quiet ? ' zc-lbl--quiet' : '') + (z.edge ? ' zc-lbl--edge' : '');
      var top = num((z.ly - vb[1]) / vb[3] * 100);
      if (z.edge) {
        // A corner's label is centred on the sideline. Its holder runs from the
        // edge of the drawing to as far again past the sideline, so a label too
        // wide for that ("100.0%") grows towards the court, not out of the drawing.
        labels += '<div class="zc-corner zc-corner--' + z.edge + '" style="top:' + top + '%;width:' +
          num(2 * gutter / vb[2] * 100) + '%"><div class="' + cls + '">' + text + '</div></div>';
      } else {
        labels += '<div class="' + cls + '" style="left:' + num((z.lx - vb[0]) / vb[2] * 100) + '%;top:' + top + '%">' + text + '</div>';
      }
    });

    return '<div class="zc">' +
      '<div class="zc-plot">' +
        '<svg class="zc-svg" viewBox="' + vb.join(' ') + '" role="group" aria-label="' + esc(o.title || 'Shot chart by zone') + '">' +
          '<defs><pattern id="' + hatch + '" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
            '<rect width="9" height="9" fill="#F7F8F9"/><line x1="0" y1="0" x2="0" y2="9" stroke="#D5D9DE" stroke-width="2.4"/></pattern></defs>' +
          '<g class="zc-zones">' + paths + '</g>' +
          '<g class="zc-court">' + (o.court == null ? COURT : o.court) + '</g>' +
          (o.marks ? '<g class="zc-marks">' + o.marks + '</g>' : '') +
          '<path class="zc-hi" d=""/>' +
        '</svg>' +
        '<div class="zc-labels" aria-hidden="true">' + labels + '</div>' +
      '</div>' +
      key(o, { byShare: byShare, cuts: cuts, shareCuts: shareCuts, floor: floor, hatched: hatched, zones: (o.zones || []).length }) +
    '</div>';
  }

  // The key under the court: the steps on a number line, lowest on the left.
  function key(o, s) {
    var parts = '';
    if (s.zones) {
      var fills, ticks, caption;
      if (s.byShare) {
        fills = SHARE_FILL;
        ticks = s.shareCuts.map(String);
        caption = 'Share of ' + (o.isDef ? 'opponent ' : '') + 'shots, %';
      } else {
        var scale = o.cutScale || 1, c = s.cuts;
        var good = [c.near * scale, c.far * scale];
        var bad = [(c.nearBad == null ? c.near : c.nearBad) * scale, (c.farBad == null ? c.far : c.farBad) * scale];
        // A defence is better where the number is lower, so its good end is on the left.
        var low = o.isDef ? good : bad, high = o.isDef ? bad : good;
        var lowFill = o.isDef ? ['better2', 'better1'] : ['worse2', 'worse1'];
        var highFill = o.isDef ? ['worse1', 'worse2'] : ['better1', 'better2'];
        fills = lowFill.concat(['even'], highFill).map(function (k) { return FILL[k]; });
        ticks = [signed(-low[1]), signed(-low[0]), signed(high[0]), signed(high[1])];
        caption = (o.isDef ? 'Opp. FG%' : 'FG%') + ' vs ' + (o.basis || 'average') + ', in points';
      }
      parts += '<span class="zc-scale"><span class="zc-steps">' +
        fills.map(function (f) { return '<i style="background:' + f + '"></i>'; }).join('') + '</span>' +
        '<span class="zc-ticks">' + ticks.map(function (t, i) {
          return '<b style="left:' + num((i + 1) / fills.length * 100) + '%">' + esc(t) + '</b>';
        }).join('') + '</span></span>' +
        '<span class="zc-cap">' + esc(caption) + '</span>';
      if (!s.byShare && s.hatched) {
        parts += '<span class="zc-cap"><i class="zc-hatch"></i>' + (s.floor > 1 ? 'Under ' + s.floor + ' shots' : 'No shots') + '</span>';
      }
    }
    if (o.marksKey) parts += o.marksKey;
    return parts ? '<div class="zc-key">' + parts + '</div>' : '';
  }

  // One tooltip for the page, filled in from the zone under the pointer or the
  // zone that has the keyboard focus.
  var tip = null, lit = null;
  function line(cls, text) {
    var el = document.createElement('div');
    el.className = cls;
    el.textContent = text;
    return el;
  }
  function fill(zone) {
    if (!tip) {
      tip = document.createElement('div');
      tip.className = 'zc-tip';
      tip.setAttribute('role', 'tooltip');
      document.body.appendChild(tip);
    }
    var d = zone.dataset;
    var made = Number(d.zcMade), att = Number(d.zcAtt), pct = att ? (made / att) * 100 : null;
    tip.replaceChildren();
    tip.appendChild(line('zc-tip-name', d.zcName + (d.zcWho ? ' \u00b7 ' + d.zcWho : '')));
    tip.appendChild(line('zc-tip-value', att ? pct.toFixed(1) + '%' : 'No shots'));
    if (att) tip.appendChild(line('zc-tip-row', made + ' of ' + att + ' made'));
    if (att && d.zcBench != null) {
      var bench = Number(d.zcBench);
      tip.appendChild(line('zc-tip-row', d.zcBasis + ' ' + bench.toFixed(1) + '% (' + gap(pct - bench) + ' pts)'));
    }
    tip.appendChild(line('zc-tip-row', Number(d.zcShare).toFixed(1) + '% of shots'));
    if (d.zcFloor) tip.appendChild(line('zc-tip-note', 'Under ' + d.zcFloor + ' shots, so not coloured'));
  }
  function show(zone, x, y) {
    if (zone !== lit) {
      hide();
      lit = zone;
      fill(zone);
      var hi = zone.ownerSVGElement && zone.ownerSVGElement.querySelector('.zc-hi');
      if (hi) hi.setAttribute('d', zone.getAttribute('d'));
    }
    tip.style.display = 'block';
    var w = tip.offsetWidth, h = tip.offsetHeight;
    var left = x + 14, top = y + 16;
    if (left + w > window.innerWidth - 6) left = x - w - 12;
    if (top + h > window.innerHeight - 6) top = y - h - 12;
    tip.style.left = Math.max(6, left) + 'px';
    tip.style.top = Math.max(6, top) + 'px';
  }
  function hide() {
    if (!lit) return;
    var hi = lit.ownerSVGElement && lit.ownerSVGElement.querySelector('.zc-hi');
    if (hi) hi.setAttribute('d', '');
    lit = null;
    if (tip) tip.style.display = 'none';
  }
  function zoneAt(target) {
    return target && target.closest ? target.closest('.zc-zone') : null;
  }
  function point(e) {
    var zone = zoneAt(e.target);
    if (zone) show(zone, e.clientX, e.clientY); else hide();
  }
  if (typeof document !== 'undefined' && document.addEventListener) {
    document.addEventListener('pointermove', point, { passive: true });
    document.addEventListener('pointerdown', point, { passive: true });
    document.addEventListener('focusin', function (e) {
      var zone = zoneAt(e.target);
      if (!zone) return;
      var r = zone.getBoundingClientRect();
      show(zone, r.left + r.width / 2, r.top + r.height / 2);
    });
    document.addEventListener('focusout', function (e) { if (zoneAt(e.target)) hide(); });
    document.addEventListener('scroll', hide, { passive: true, capture: true });
  }

  SITE.zoneChart = {
    render: render,
    minShots: MIN_SHOTS,
    COURT: COURT,
    COURT_BOX: COURT_BOX,
    leagueZones: LEAGUE_ZONES
  };
})();
