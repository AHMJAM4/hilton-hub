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

// While site/data/status.json still says "placeholder", every page shows a small
// note so nobody reads an empty table or a zero as a real number. The pipeline
// rewrites status.json with placeholder false and the time of its last run.
SITE.showDataStatus = function () {
  fetch('data/status.json?v=' + Date.now())
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (st) {
      if (!st || !st.placeholder || !document.body) return;
      var el = document.createElement('div');
      el.className = 'data-status-note';
      el.textContent = 'No data loaded yet. Anything shown on this page is empty until the pipeline runs.';
      document.body.appendChild(el);
    })
    .catch(function () {});
};
document.addEventListener('DOMContentLoaded', SITE.showDataStatus);
