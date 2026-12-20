// Hilton Hub site config: the one place for who this site is for.
// Every page loads this file before its own scripts.
window.SITE = {
  name: 'Hilton Hub',
  tagline: "Iowa State Men's Basketball",

  team: {
    id: 66,                 // ESPN team id; the pipeline keys teams by ESPN id
    abbr: 'ISU',
    school: 'Iowa State',
    nickname: 'Cyclones',
    full: 'Iowa State Cyclones',
    conference: 'Big 12'
  },

  league: { short: 'D-I', name: 'NCAA Division I' },

  // Men's Division I plays two 20-minute halves; period 3 and up are overtimes.
  periods: {
    regulation: 2,
    name: 'Half',
    minutes: 20,      // length of a regulation period
    otMinutes: 5,
    // Length of period p in minutes.
    length(p) { return Number(p) <= this.regulation ? this.minutes : this.otMinutes; },
    // Minutes played before period p starts.
    startMinute(p) {
      p = Number(p);
      if (p <= this.regulation) return (p - 1) * this.minutes;
      return this.regulation * this.minutes + (p - this.regulation - 1) * this.otMinutes;
    },
    // Length in minutes of a game that reached period maxP.
    gameMinutes(maxP) {
      return this.regulation * this.minutes + Math.max(0, Number(maxP) - this.regulation) * this.otMinutes;
    },
    // Short tag for tight spaces: H1, H2, OT, OT2 (Q1 to Q4 when there are four periods).
    short(p) {
      p = Number(p);
      if (p > this.regulation) return 'OT' + (p - this.regulation > 1 ? (p - this.regulation) : '');
      return (this.regulation === 2 ? 'H' : 'Q') + p;
    },
    // True for the first half of regulation.
    firstHalf(p) { return Number(p) <= this.regulation / 2; },
    label(p) {
      p = Number(p);
      if (p > this.regulation) return 'OT' + (p - this.regulation > 1 ? (p - this.regulation) : '');
      return p === 1 ? '1st' : '2nd';
    },
    // Does period p pass a period filter ('H1', 'H2', 'OT' or a period number)?
    matches(filter, p) {
      p = Number(p);
      const half = this.regulation / 2;
      if (filter === 'H1') return p <= half;
      if (filter === 'H2') return p > half && p <= this.regulation;
      if (filter === 'OT') return p > this.regulation;
      if (/^\d+$/.test(String(filter))) return p === Number(filter);
      return true;
    }
  },

  // Percentile (1 to 99) of one game's rate against this season's Division I single-game spread.
  // norms is shot_charts.gameNorms and value is a fraction (0.414, not 41.4). Null without a norm.
  gamePercentile(norms, key, value, higherIsBetter = true) {
    const n = norms && norms[key];
    if (!n || !(n.sd > 0) || value == null || Number.isNaN(Number(value))) return null;
    let z = (Number(value) - n.mean) / n.sd;
    if (!higherIsBetter) z = -z;
    const t = 1 / (1 + 0.2316419 * Math.abs(z));
    const d = 0.3989423 * Math.exp(-z * z / 2);
    const tail = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
    return Math.max(1, Math.min(99, Math.round((z > 0 ? 1 - tail : tail) * 100)));
  },

  seasons: ['2026-27', '2025-26'],
  currentSeason: '2026-27',

  // Mirrors css/theme.css for the few canvas drawings that need raw values.
  colors: { primary: '#C8102E', accent: '#F1BE48', ink: '#1F3A5F' },

  // Where the site's files live on GitHub.
  repo: { owner: 'AHMJAM4', name: 'hilton-hub', branch: 'main', sitePrefix: 'site/' },

  // Saving from the browser (add player, availability, rankings users) is off
  // until the signed-in save service exists. Pages call requestEditToken()
  // where the Capitanes site asked for a GitHub token.
  editing: { enabled: false },
  requestEditToken() { return null; },

  // Staff notes used Giscus on the Capitanes site, which needs a public repo.
  staffNotes: {
    giscus: false,
    offMessage: 'Staff notes are not connected yet.'
  },

  // Where the blind-ranking page addresses its "email my rankings" draft.
  contactEmail: '',

  // Player ids from last season's roster, for the "Last Season" comparison group.
  priorRosterIds: [],

  // ESPN ids by team code. A page that loads the Division I file hands its
  // team list to learnTeams(), and every opponent's logo resolves from then on.
  teamIds: { ISU: 66 },
  teamLogo(code) {
    const id = this.teamIds[String(code || '').toUpperCase()];
    return id ? 'https://a.espncdn.com/i/teamlogos/ncaa/500/' + id + '.png' : '';
  },
  learnTeams(teams) {
    (teams || []).forEach(t => {
      if (t && t.abbrev && t.id) this.teamIds[String(t.abbrev).toUpperCase()] = Number(t.id);
    });
  },
  // ESPN's headshot for a player id. The data files say which players have one.
  headshot(id) {
    return id ? 'https://a.espncdn.com/i/headshots/mens-college-basketball/players/full/' + id + '.png' : '';
  },

  // The zone a shot record falls in. x and y are tenths of a foot from the basket
  // (x across the floor, y out toward half court), dist is the feed's distance in
  // feet and val is 2 or 3. pipeline/zones.py sorts shots the same way for the
  // Division I benchmarks, so change the two together. The boundaries are still
  // the NBA-shaped ones the pages were built with (docs/port_notes.md).
  shotZone(s) {
    const { x, y, dist, val } = s;
    if (dist <= 4) return 'Restricted Area';
    if (val === 2 && Math.abs(x) <= 80 && y <= 142.5) return 'Paint (Non-RA)';
    if (val === 2) {
      if (x < -75 && y <= 115) return 'Left Baseline Mid';
      if (x > 75 && y <= 115) return 'Right Baseline Mid';
      if (x < -55) return 'Left Elbow / Wing Mid';
      if (x > 55) return 'Right Elbow / Wing Mid';
      return 'Top of Key Mid';
    }
    if (y <= 92.5 && x <= -220) return 'Left Corner 3';
    if (y <= 92.5 && x >= 220) return 'Right Corner 3';
    if (x < -85) return 'Left Wing 3';
    if (x > 85) return 'Right Wing 3';
    return 'Top of Key 3';
  },
  // The five groups the stat tables use: rim, paint, mid-range, corner three and
  // above-the-break three. The league file calls the two middle zones
  // "Center Mid-Range" and "Center / Top 3"; both spellings are listed.
  zoneGroups: {
    rim: ['Restricted Area'],
    pnt: ['Paint (Non-RA)'],
    mid: ['Left Baseline Mid', 'Right Baseline Mid', 'Left Elbow / Wing Mid', 'Right Elbow / Wing Mid', 'Top of Key Mid', 'Center Mid-Range'],
    c3: ['Left Corner 3', 'Right Corner 3'],
    ab3: ['Left Wing 3', 'Right Wing 3', 'Top of Key 3', 'Center / Top 3']
  },
  zoneGroup(zone) {
    for (const key in this.zoneGroups) if (this.zoneGroups[key].includes(zone)) return key;
    return null;
  }
};

// Each panel on a page fetches the data files it needs for itself, so a page
// asks for the same file several times as it loads (the in-season page asked
// for 34 MB to show 9). The files change once a day, so one download is shared
// by every caller for the next few minutes, each getting its own copy of the
// reply. Only this site's own data folder is covered, and only plain reads.
(function () {
  if (!window.fetch || window.__siteDataFetches) return;
  var SHARE_FOR_MS = 5 * 60 * 1000;
  var download = window.fetch.bind(window);
  var shared = window.__siteDataFetches = {};
  window.fetch = function (input, init) {
    var url = typeof input === 'string' ? input : '';
    var path = url.split('?')[0];
    var plainRead = !init || !init.method || String(init.method).toUpperCase() === 'GET';
    if (!plainRead || !/^(\.\/)?data\/[^\/]+\.json$/.test(path)) return download(input, init);
    var entry = shared[path];
    if (!entry || Date.now() - entry.at > SHARE_FOR_MS) {
      entry = shared[path] = { at: Date.now(), reply: null };
      entry.reply = download(input, init).then(function (reply) {
        if (!reply.ok && shared[path] === entry) delete shared[path];
        return reply;
      }, function (error) {
        if (shared[path] === entry) delete shared[path];
        throw error;
      });
    }
    return entry.reply.then(function (reply) { return reply.clone(); });
  };
})();

// Player names. "Leon Bond III" has the last name "Bond III" and the short
// form "L. Bond III", so a suffix is never mistaken for the last name.
SITE.nameParts = function (full) {
  var parts = String(full || '').trim().split(/\s+/).filter(Boolean);
  var suffix = '';
  if (parts.length > 2 && /^(jr|sr|ii|iii|iv|v)\.?$/i.test(parts[parts.length - 1])) suffix = parts.pop();
  return {
    first: parts.length > 1 ? parts[0] : '',
    last: parts.length ? parts[parts.length - 1] : '',
    suffix: suffix
  };
};
SITE.lastName = function (full) {
  var n = SITE.nameParts(full);
  return n.suffix ? n.last + ' ' + n.suffix : n.last;
};
SITE.shortName = function (full) {
  var n = SITE.nameParts(full);
  return n.first ? n.first.charAt(0) + '. ' + SITE.lastName(full) : SITE.lastName(full);
};

// site/data/status.json is written by the pipeline. Every page shows how fresh
// the data is in a small tag that never blocks a click. A page whose tables
// would be empty also gets a note saying so, so nobody reads an empty table or
// a zero as a real number: "placeholder" is true before the pipeline's first
// run, and "pending" lists the parts of the site it does not fill yet, each
// with the pages it leaves blank.
SITE.showDataStatus = function () {
  fetch('data/status.json?v=' + Date.now())
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (st) {
      if (!st || !document.body) return;
      var here = (location.pathname.split('/').pop() || 'index.html').toLowerCase();
      var gaps = (st.pending || []).filter(function (item) {
        return typeof item === 'string' || !item.pages || item.pages.indexOf(here) >= 0;
      }).map(function (item) { return typeof item === 'string' ? item : item.what; });

      if (!st.placeholder && st.through) {
        var tag = document.createElement('div');
        tag.className = 'data-fresh-tag';
        tag.textContent = 'Data through ' + st.through;
        document.body.appendChild(tag);
      }

      var text = '';
      if (st.placeholder) {
        text = 'No data loaded yet. Anything shown on this page is empty until the pipeline runs.';
      } else if (gaps.length) {
        text = 'Not built yet on this page: ' + gaps.join(', ') + '.';
      }
      if (!text) return;
      // Hiding the note keeps it hidden on this page until the data is next updated.
      var hiddenKey = 'hiltonhub_note_hidden_' + here + '_' + (st.updated || '');
      try { if (sessionStorage.getItem(hiddenKey)) return; } catch (e) {}
      var el = document.createElement('div');
      el.className = 'data-status-note';
      var words = document.createElement('span');
      words.textContent = text;
      var close = document.createElement('button');
      close.type = 'button';
      close.className = 'data-status-close';
      close.setAttribute('aria-label', 'Hide this note');
      close.title = 'Hide this note';
      close.textContent = '\u00d7';
      close.addEventListener('click', function () {
        el.remove();
        try { sessionStorage.setItem(hiddenKey, '1'); } catch (e) {}
      });
      el.appendChild(words);
      el.appendChild(close);
      document.body.appendChild(el);
    })
    .catch(function () {});
};
document.addEventListener('DOMContentLoaded', SITE.showDataStatus);
