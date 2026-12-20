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

  // ESPN ids by team code, filled by the pipeline's team lookup when it exists.
  teamIds: { ISU: 66 },
  teamLogo(code) {
    const id = this.teamIds[String(code || '').toUpperCase()];
    return id ? 'https://a.espncdn.com/i/teamlogos/ncaa/500/' + id + '.png' : '';
  }
};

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

// Every page shows a small note while data is missing, so nobody reads an empty
// table or a zero as a real number. site/data/status.json is written by the
// pipeline: "placeholder" is true before its first run, and "pending" lists the
// parts of the site it does not fill yet.
SITE.showDataStatus = function () {
  fetch('data/status.json?v=' + Date.now())
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (st) {
      if (!st || !document.body) return;
      var text = '';
      if (st.placeholder) {
        text = 'No data loaded yet. Anything shown on this page is empty until the pipeline runs.';
      } else if (st.pending && st.pending.length) {
        text = 'Data through ' + (st.through || 'the last update') + '. Not built yet: ' + st.pending.join(', ') + '.';
      }
      if (!text) return;
      var el = document.createElement('div');
      el.className = 'data-status-note';
      el.textContent = text;
      document.body.appendChild(el);
    })
    .catch(function () {});
};
document.addEventListener('DOMContentLoaded', SITE.showDataStatus);
