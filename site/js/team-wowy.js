(function () {
  const norm = s => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[.,'’\-]/g, ' ').replace(/\b(jr|sr|ii|iii|iv|v)\b/g, ' ').replace(/\s+/g, ' ').trim();
  const shortInit = s => {
    const parts = norm(s).split(' ').filter(Boolean);
    return parts.length >= 2 ? (parts[0][0] + ' ' + parts.slice(1).join(' ')) : (parts[0] || '');
  };
  const calcDre = p => {
    if (!p || typeof p !== 'object') return null;
    if (p.dre != null && !isNaN(Number(p.dre))) return Number(p.dre);
    const poss = Number(p.poss ?? p.POSS ?? 0);
    if (poss <= 0) return null;
    const pts = Number(p.pts ?? p.PTS ?? 0), fga = Number(p.fga ?? p.FGA ?? 0), fta = Number(p.fta ?? p.FTA ?? 0);
    const reb = Number(p.reb ?? p.REB ?? (Number(p.oreb || 0) + Number(p.dreb || 0))), ast = Number(p.ast ?? p.AST ?? 0);
    const stl = Number(p.stl ?? p.STL ?? 0), blk = Number(p.blk ?? p.BLK ?? 0), tov = Number(p.tov ?? p.TOV ?? 0);
    return (100 / poss) * (0.792 * pts - 0.719 * fga - 0.299 * fta + 0.145 * reb + 0.369 * ast + 1.662 * stl + 0.696 * blk - 0.844 * tov);
  };

  window.initTeamWowy = async function (active, allTeams, szn, idxJson, floorFile) {
    const host = document.getElementById('tmWowyHost');
    if (!host || !active) return;

    // Every five-man unit this team has used, with what happened while it was
    // on the floor. Any with-or-without combination is a sum over those units,
    // so the numbers below are counted, not estimated.
    const floorJson = floorFile || await fetch('data/team_floor_' + szn + '/' + encodeURIComponent(active.id) + '.json?v=' + Date.now())
      .then(r => r.ok ? r.json() : null).catch(() => null);

    const photoMap = {}, jerseyMap = {};
    (Array.isArray(idxJson) ? idxJson : Object.values(idxJson || {})).forEach(p => {
      if (p && p.name) {
        if (p.photoUrl && !String(p.photoUrl).includes('nba.com')) {
          photoMap[norm(p.name)] = p.photoUrl;
          photoMap[shortInit(p.name)] = p.photoUrl;
        }
        const j = p.jersey || p.num || p.number;
        if (j != null && String(j).trim() !== '') {
          jerseyMap[norm(p.name)] = '#' + String(j).replace(/^#/, '').trim();
          jerseyMap[shortInit(p.name)] = '#' + String(j).replace(/^#/, '').trim();
        }
      }
    });
    // Faces for this team's players: the team file says who has an ESPN headshot.
    (active.rosterStats || []).forEach(p => {
      if (p && p.name && p.id && p.photo && !photoMap[norm(p.name)]) {
        photoMap[norm(p.name)] = SITE.headshot(p.id);
        photoMap[shortInit(p.name)] = SITE.headshot(p.id);
      }
    });
    (active.rosterStats || []).forEach(p => {
      if (p && p.name && (p.num || p.jersey)) {
        const j = '#' + String(p.num || p.jersey).replace(/^#/, '').trim();
        jerseyMap[norm(p.name)] = j;
        jerseyMap[shortInit(p.name)] = j;
      }
    });

    const allDre = [], teamDreByKey = {};
    (allTeams || []).forEach(tm => {
      (tm.rosterStats || []).forEach(p => {
        const d = calcDre(p);
        if (d == null || isNaN(d)) return;
        allDre.push(d);
        if (tm.abbrev === active.abbrev) {
          const rec = { name: p.name, dre: d };
          teamDreByKey[norm(p.name)] = rec;
          teamDreByKey[shortInit(p.name)] = rec;
        }
      });
    });

    const avgField = (arr, fn) => {
      const vals = arr.map(fn).filter(x => x != null && !isNaN(x));
      return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    };
    const lg = {
      offRtg: avgField(allTeams || [], t => Number(t.offStats?.rtg)),
      defRtg: avgField(allTeams || [], t => Number(t.defStats?.rtg)),
      oTs: avgField(allTeams || [], t => Number(t.offStats?.tsPct)),
      dTs: avgField(allTeams || [], t => Number(t.defStats?.tsPct)),
      oTov: avgField(allTeams || [], t => Number(t.offStats?.tovPct)),
      dTov: avgField(allTeams || [], t => Number(t.defStats?.tovPct)),
      oOrb: avgField(allTeams || [], t => Number(t.offStats?.orebPct)),
      dOrb: avgField(allTeams || [], t => t.defStats?.orebPct != null ? Number(t.defStats.orebPct) : (t.offStats?.drebPct != null ? 100 - Number(t.offStats.drebPct) : null)),
      o3p: avgField(allTeams || [], t => Number(t.offStats?.fg3Pct)),
      d3p: avgField(allTeams || [], t => Number(t.defStats?.fg3Pct)),
    };
    const F = {};
    (floorJson?.unitFields || []).forEach((name, i) => { F[name] = 5 + i; });
    const units = floorJson?.units || [];
    const width = 5 + (floorJson?.unitFields || []).length;
    const seat = {};          // player id -> position in the floor file's player list
    (floorJson?.players || []).forEach((p, i) => { seat[String(p.id)] = i; });
    // Only players who appear in a unit can be switched on or off.
    const roster = (active.rosterStats || []).filter(p => seat[String(p.id)] != null)
      .sort((a, b) => (b.poss || 0) - (a.poss || 0));
    const seatOf = nm => { const r = roster.find(x => x.name === nm); return r ? seat[String(r.id)] : null; };
    const selected = roster.slice(0, Math.min(2, roster.length)).map(r => r.name);

    // Totals over the units that fit an on/off pattern, and how many of those
    // possessions (both ends) each player in them was on the floor for.
    const sumUnits = mask => {
      const on = [], off = [];
      selected.forEach((nm, i) => (((mask >> i) & 1) ? on : off).push(seatOf(nm)));
      const tot = new Array(width).fill(0), shared = {};
      units.forEach(u => {
        const five = u.slice(0, 5);
        if (!on.every(p => five.includes(p)) || off.some(p => five.includes(p))) return;
        for (let k = 5; k < width; k++) tot[k] += Number(u[k] || 0);
        const both = Number(u[F.offPoss] || 0) + Number(u[F.defPoss] || 0);
        five.forEach(p => { shared[p] = (shared[p] || 0) + both; });
      });
      return { tot, shared };
    };
    const pctOf = (part, whole) => (whole > 0 ? (100 * part) / whole : null);
    const computePermutations = () => {
      const n = selected.length;
      if (!n || !units.length) return [];
      const rows = [];
      for (let mask = (1 << n) - 1; mask >= 0; mask--) {
        const { tot, shared } = sumUnits(mask);
        const g = name => tot[F[name]] || 0;
        const offPoss = g('offPoss'), defPoss = g('defPoss');
        if (!offPoss || !defPoss) { rows.push({ mask, poss: offPoss, ortg: null, drtg: null, netRtg: null, extra: {}, shared }); continue; }
        const ortg = (100 * g('ptsFor')) / offPoss, drtg = (100 * g('ptsAgainst')) / defPoss;
        rows.push({
          mask, poss: offPoss, both: offPoss + defPoss, min: g('sec') / 60, ortg, drtg, netRtg: ortg - drtg, shared,
          extra: {
            tsPct: pctOf(g('ptsFor'), 2 * (g('fga') + 0.44 * g('fta'))),
            tovPct: pctOf(g('tov'), offPoss),
            orebPct: pctOf(g('orb'), g('orb') + g('oppDrb')),
            fg3Pct: pctOf(g('fg3m'), g('fg3a')),
            dTsPct: pctOf(g('ptsAgainst'), 2 * (g('oppFga') + 0.44 * g('oppFta'))),
            dTovPct: pctOf(g('oppTov'), defPoss),
            dOrbPct: pctOf(g('oppOrb'), g('oppOrb') + g('drb')),
            d3pPct: pctOf(g('oppFg3m'), g('oppFg3a'))
          }
        });
      }
      return rows;
    };

    window._openTeamWowyProfile = function (mask) {
      const row = computePermutations().find(r => r.mask === mask);
      if (!row) return;
      let modal = document.getElementById('teamWowyProfileModal');
      if (!modal) {
        modal = document.createElement('div');
        modal.id = 'teamWowyProfileModal';
        modal.style.cssText = 'position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,0.78);display:flex;align-items:center;justify-content:center;padding:12px;overflow-y:auto;';
        modal.onclick = e => { if (e.target === modal) modal.style.display = 'none'; };
        document.body.appendChild(modal);
      }
      modal.style.display = 'flex';
      const onNames = selected.filter((_, i) => (mask >> i) & 1), offNames = selected.filter((_, i) => !((mask >> i) & 1));
      const onSet = new Set(onNames.flatMap(nm => [norm(nm), shortInit(nm)])), offSet = new Set(offNames.flatMap(nm => [norm(nm), shortInit(nm)]));
      const coMates = [];
      let wDre = 0, wSlots = 0;
      const rowBoth = row.both || 0;
      roster.forEach(mate => {
        const mk = norm(mate.name), mSi = shortInit(mate.name);
        if (onSet.has(mk) || offSet.has(mk)) return;
        const together = (row.shared || {})[seat[String(mate.id)]] || 0;
        if (!together || !rowBoth) return;
        const dRec = teamDreByKey[mk] || teamDreByKey[mSi];
        coMates.push({ fullName: mate.name, share: Math.min(100, Math.round((together / rowBoth) * 100)), poss: together, dre: dRec ? dRec.dre : null, photo: photoMap[mk] || photoMap[mSi] || '' });
        if (dRec) { wDre += dRec.dre * together; wSlots += together; }
      });
      coMates.sort((a, b) => b.share - a.share);
      const topMates = coMates.slice(0, 7), supNet = wSlots > 0 ? (wDre / wSlots) : null;
      const supPctile = (supNet != null && allDre.length > 1) ? Math.round((allDre.filter(v => v <= supNet).length / allDre.length) * 100) : null;
      const fmtD = (v, b, lb) => {
        if (v == null || b == null || isNaN(v) || isNaN(b)) return '<div style="font-size:10px;color:#64748b;">-</div>';
        const diff = v - b, col = Math.abs(diff) < 0.05 ? '#94a3b8' : ((lb ? diff < 0 : diff > 0) ? '#38bdf8' : '#f87171');
        return `<div style="font-size:10.5px;font-weight:700;color:${col};margin-top:1px;">${diff >= 0 ? '+' : ''}${diff.toFixed(1)}</div>`;
      };
      const avatars = selected.map((nm, idx) => {
        const isOn = Boolean((mask >> idx) & 1), u = photoMap[norm(nm)] || photoMap[shortInit(nm)] || '';
        const lbl = jerseyMap[norm(nm)] || jerseyMap[shortInit(nm)] || nm.split(' ').map(w => w.at(0)).join('').slice(0, 2).toUpperCase();
        const ring = isOn ? '3px solid #22d3ee;box-shadow:0 0 12px rgba(34,211,238,0.45);' : '2px solid #475569;filter:grayscale(1);opacity:0.45;';
        const img = u ? `<img src="${u}" referrerpolicy="no-referrer" onerror="this.style.display='none';this.nextElementSibling.style.display='flex';" style="width:54px;height:54px;border-radius:50%;object-fit:cover;object-position:top;border:${ring}"><div style="display:none;width:54px;height:54px;border-radius:50%;background:#1e293b;border:${ring}align-items:center;justify-content:center;font-family:Oswald,sans-serif;font-weight:700;font-size:15px;color:#f8fafc;">${lbl}</div>` : `<div style="width:54px;height:54px;border-radius:50%;background:#1e293b;border:${ring}display:flex;align-items:center;justify-content:center;font-family:Oswald,sans-serif;font-weight:700;font-size:15px;color:#f8fafc;">${lbl}</div>`;
        const badge = isOn ? '' : '<div style="position:absolute;inset:0;border-radius:50%;background:rgba(15,23,42,0.55);display:flex;align-items:center;justify-content:center;"><span style="background:#334155;color:#cbd5e1;font-size:9px;font-weight:700;padding:1px 5px;border-radius:3px;">OFF</span></div>';
        return `<div style="text-align:center;"><div style="position:relative;display:inline-block;">${img}${badge}</div><div style="font-size:11px;font-weight:600;color:#f1f5f9;margin-top:4px;">${nm}</div></div>`;
      }).join('');
      const supCol = supNet == null ? '#94a3b8' : (supNet >= 0 ? '#22d3ee' : '#f87171');
      const supRing = `<div style="text-align:center;"><div style="width:54px;height:54px;border-radius:50%;background:#1e293b;border:3px solid ${supCol};display:flex;flex-direction:column;align-items:center;justify-content:center;margin:0 auto;"><div style="font-size:13.5px;font-weight:700;color:${supCol};line-height:1;">${supNet == null ? '-' : ((supNet >= 0 ? '+' : '') + supNet.toFixed(1))}</div><div style="font-size:8px;font-weight:700;color:#94a3b8;margin-top:2px;">${supPctile != null ? supPctile + 'th %ile' : '-'}</div></div><div style="font-size:11px;font-weight:600;color:#cbd5e1;margin-top:4px;">Lineup Support</div></div>`;
      const matesHtml = topMates.map(cm => {
        const dCol = cm.dre == null ? '#94a3b8' : (cm.dre >= 0 ? '#38bdf8' : '#f87171'), dTxt = cm.dre == null ? '' : ` <span style="color:${dCol};">${cm.dre >= 0 ? '+' : ''}${cm.dre.toFixed(1)}</span>`;
        const mLbl = jerseyMap[norm(cm.fullName)] || jerseyMap[shortInit(cm.fullName)] || cm.fullName.split(' ').map(w => w.at(0)).join('').slice(0, 2).toUpperCase();
        const av = cm.photo ? `<img src="${cm.photo}" referrerpolicy="no-referrer" onerror="this.style.display='none';this.nextElementSibling.style.display='flex';" style="width:40px;height:40px;border-radius:50%;object-fit:cover;object-position:top;border:2px solid #38bdf8;"><div style="display:none;width:40px;height:40px;border-radius:50%;background:#1e293b;border:2px solid #38bdf8;align-items:center;justify-content:center;font-family:Oswald,sans-serif;font-size:12px;font-weight:700;color:#f8fafc;">${mLbl}</div>` : `<div style="width:40px;height:40px;border-radius:50%;background:#1e293b;border:2px solid #38bdf8;display:flex;align-items:center;justify-content:center;font-family:Oswald,sans-serif;font-size:12px;font-weight:700;color:#f8fafc;">${mLbl}</div>`;
        return `<div style="text-align:center;min-width:56px;"><div style="font-size:10.5px;font-weight:700;color:#e2e8f0;margin-bottom:3px;">${cm.share}%${dTxt}</div>${av}<div style="font-size:10px;color:#cbd5e1;margin-top:3px;line-height:1.15;">${cm.fullName.split(' ').slice(0, 2).join('<br>')}</div></div>`;
      }).join('');
      const ex = row.extra || {}, otherSlots = Math.max(1, 5 - onNames.length);
      const b1 = `<div style="background:#141b29;border-radius:10px;border:1px solid #283548;padding:14px 18px;width:100%;display:block;color:#f8fafc;"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;"><div style="font-family:Oswald,sans-serif;font-size:12px;font-weight:700;color:#94a3b8;">${active.abbrev} &middot; LINEUPS <span style="color:#38bdf8;margin-left:6px;">${szn}</span></div><button type="button" onclick="document.getElementById('teamWowyProfileModal').style.display='none'" style="background:#1e293b;border:1px solid #334155;color:#cbd5e1;font-size:11px;padding:2px 8px;border-radius:4px;cursor:pointer;">✕</button></div><div style="display:flex;justify-content:center;align-items:flex-start;gap:20px;flex-wrap:wrap;margin-bottom:14px;">${avatars}${supRing}</div><div style="display:grid;grid-template-columns:repeat(6,1fr);text-align:center;padding-top:10px;border-top:1px solid #263244;"><div><div style="font-size:9.5px;color:#94a3b8;">POSS</div><div style="font-size:16px;font-weight:700;">${row.poss}</div></div><div><div style="font-size:9.5px;color:#94a3b8;">NET</div><div style="font-size:16px;font-weight:700;color:${(row.netRtg ?? 0) >= 0 ? '#38bdf8' : '#f87171'};">${row.netRtg != null ? ((row.netRtg >= 0 ? '+' : '') + row.netRtg.toFixed(1)) : '-'}</div></div><div><div style="font-size:9.5px;color:#94a3b8;">OFF</div><div style="font-size:16px;font-weight:700;">${row.ortg != null ? row.ortg.toFixed(1) : '-'}</div>${fmtD(row.ortg, lg.offRtg, false)}</div><div><div style="font-size:9.5px;color:#94a3b8;">DEF</div><div style="font-size:16px;font-weight:700;">${row.drtg != null ? row.drtg.toFixed(1) : '-'}</div>${fmtD(row.drtg, lg.defRtg, true)}</div><div><div style="font-size:9.5px;color:#94a3b8;">O-3P%</div><div style="font-size:16px;font-weight:700;">${ex.fg3Pct != null ? ex.fg3Pct.toFixed(1) + '%' : '-'}</div>${fmtD(ex.fg3Pct, lg.o3p, false)}</div><div><div style="font-size:9.5px;color:#94a3b8;">D-3P%</div><div style="font-size:16px;font-weight:700;">${ex.d3pPct != null ? ex.d3pPct.toFixed(1) + '%' : '-'}</div>${fmtD(ex.d3pPct, lg.d3p, true)}</div></div><div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px;padding-top:10px;border-top:1px solid #263244;text-align:center;"><div><div style="font-family:Oswald,sans-serif;font-size:10px;font-weight:700;color:#94a3b8;margin-bottom:6px;">OFFENSIVE</div><div style="display:grid;grid-template-columns:repeat(3,1fr);"><div><div style="font-size:9px;color:#94a3b8;">TS%</div><div style="font-size:14px;font-weight:700;">${ex.tsPct != null ? ex.tsPct.toFixed(1) : '-'}</div>${fmtD(ex.tsPct, lg.oTs, false)}</div><div><div style="font-size:9px;color:#94a3b8;">TOV%</div><div style="font-size:14px;font-weight:700;">${ex.tovPct != null ? ex.tovPct.toFixed(1) : '-'}</div>${fmtD(ex.tovPct, lg.oTov, true)}</div><div><div style="font-size:9px;color:#94a3b8;">ORB%</div><div style="font-size:14px;font-weight:700;">${ex.orebPct != null ? ex.orebPct.toFixed(1) : '-'}</div>${fmtD(ex.orebPct, lg.oOrb, false)}</div></div></div><div style="border-left:1px solid #263244;padding-left:12px;"><div style="font-family:Oswald,sans-serif;font-size:10px;font-weight:700;color:#94a3b8;margin-bottom:6px;">DEFENSIVE</div><div style="display:grid;grid-template-columns:repeat(3,1fr);"><div><div style="font-size:9px;color:#94a3b8;">D-TS%</div><div style="font-size:14px;font-weight:700;">${ex.dTsPct != null ? ex.dTsPct.toFixed(1) : '-'}</div>${fmtD(ex.dTsPct, lg.dTs, true)}</div><div><div style="font-size:9px;color:#94a3b8;">D-TOV%</div><div style="font-size:14px;font-weight:700;">${ex.dTovPct != null ? ex.dTovPct.toFixed(1) : '-'}</div>${fmtD(ex.dTovPct, lg.dTov, false)}</div><div><div style="font-size:9px;color:#94a3b8;">D-ORB%</div><div style="font-size:14px;font-weight:700;">${ex.dOrbPct != null ? ex.dOrbPct.toFixed(1) : '-'}</div>${fmtD(ex.dOrbPct, lg.dOrb, true)}</div></div></div></div></div>`;
            const calcZ = zObj => {
        const z = zObj || {};
        const sumZ = keys => keys.reduce((acc, k) => {
          const pair = z[k] || {};
          const m = Number(pair.at ? pair.at(0) : 0), a = Number(pair.at ? pair.at(1) : 0);
          return { m: acc.m + m, a: acc.a + a };
        }, { m: 0, a: 0 });
        const rim = sumZ(['Restricted Area']);
        const mid = sumZ(['Paint (Non-RA)', 'Left Baseline Mid', 'Left Elbow / Wing Mid', 'Center Mid-Range', 'Right Elbow / Wing Mid', 'Right Baseline Mid']);
        const c3 = sumZ(['Left Corner 3', 'Right Corner 3']);
        const p3 = sumZ(['Left Corner 3', 'Left Wing 3', 'Center / Top 3', 'Right Wing 3', 'Right Corner 3']);
        const totA = Math.max(1, rim.a + mid.a + p3.a);
        const pack = o => ({ freq: (o.a / totA) * 100, fg: o.a > 0 ? (o.m / o.a) * 100 : null });
        return { RIM: pack(rim), MID: pack(mid), '3P': pack(p3), C3: pack(c3) };
      };
      const oZ = calcZ(active.zones), dZ = calcZ(active.defZones);
      const lgOz = { RIM:{freq:0,fg:0,n:0}, MID:{freq:0,fg:0,n:0}, '3P':{freq:0,fg:0,n:0}, C3:{freq:0,fg:0,n:0} };
      const lgDz = { RIM:{freq:0,fg:0,n:0}, MID:{freq:0,fg:0,n:0}, '3P':{freq:0,fg:0,n:0}, C3:{freq:0,fg:0,n:0} };
      (allTeams || []).forEach(tm => {
        const oz = calcZ(tm.zones), dz = calcZ(tm.defZones);
        ['RIM','MID','3P','C3'].forEach(k => {
          if (oz[k].fg != null) { lgOz[k].freq += oz[k].freq; lgOz[k].fg += oz[k].fg; lgOz[k].n++; }
          if (dz[k].fg != null) { lgDz[k].freq += dz[k].freq; lgDz[k].fg += dz[k].fg; lgDz[k].n++; }
        });
      });
      const zBlock = (title, cur, lgMap, isDef, borderL) => {
        const cols = ['RIM','MID','3P','C3'];
        const hdrs = cols.map(k => `<div style="font-size:8.5px;color:#94a3b8;font-weight:700;">${k}</div>`).join('');
        const freqs = cols.map(k => { const b = lgMap[k].n ? lgMap[k].freq / lgMap[k].n : null; return `<div><div style="font-size:12px;font-weight:700;">${cur[k].freq.toFixed(1)}</div>${fmtD(cur[k].freq, b, false)}</div>`; }).join('');
        const fgs = cols.map(k => { const b = lgMap[k].n ? lgMap[k].fg / lgMap[k].n : null; return `<div><div style="font-size:12px;font-weight:700;">${cur[k].fg != null ? cur[k].fg.toFixed(1) : '-'}</div>${fmtD(cur[k].fg, b, isDef)}</div>`; }).join('');
        return `<div style="${borderL ? 'border-left:1px solid #263244;padding-left:12px;' : ''}"><div style="font-family:Oswald,sans-serif;font-size:10px;font-weight:700;color:#94a3b8;margin-bottom:6px;text-align:center;">${title}</div><div style="display:grid;grid-template-columns:34px repeat(4,1fr);align-items:center;text-align:center;gap:2px;"><div></div>${hdrs}<div style="font-size:8.5px;color:#94a3b8;text-align:left;">FREQ</div>${freqs}<div style="font-size:8.5px;color:#94a3b8;text-align:left;margin-top:4px;">FG%</div>${fgs}</div></div>`;
      };
      const bShot = `<div style="background:#141b29;border-radius:10px;border:1px solid #283548;padding:12px 16px;width:100%;display:grid;grid-template-columns:1fr 1fr;gap:12px;color:#f8fafc;">${zBlock('TEAM SHOT LOCATION (OFF)', oZ, lgOz, false, false)}${zBlock('TEAM SHOT LOCATION (DEF)', dZ, lgDz, true, true)}<div style="grid-column:1 / -1;font-size:9px;color:#94a3b8;text-align:center;">Season totals for the whole team, not for this combination.</div></div>`;
      const b2 = `<div style="background:#1c2536;border-radius:10px;border:1.5px solid #94a3b8;padding:11px 16px;text-align:center;width:100%;display:block;color:#f8fafc;"><div style="font-family:Oswald,sans-serif;font-size:11.5px;font-weight:700;color:#e2e8f0;">LINEUP SUPPORT (${otherSlots}) &middot; <span style="color:#22d3ee;">${supPctile != null ? supPctile + 'th %ile' : '-'}</span></div><div style="font-size:10px;color:#94a3b8;margin:3px 0 5px;">Possession-weighted average DRE of other teammates on floor (vs. D-I)</div><div style="font-size:13.5px;font-weight:700;color:#38bdf8;">${supNet == null ? '-' : ((supNet >= 0 ? '+' : '') + supNet.toFixed(1) + ' DRE')}</div></div>`;
      const b3 = `<div style="background:#141b29;border-radius:10px;border:1px solid #283548;padding:12px 16px;text-align:center;width:100%;display:block;color:#f8fafc;"><div style="font-family:Oswald,sans-serif;font-size:9.5px;font-weight:700;color:#94a3b8;margin-bottom:8px;">SHARED FLOOR WITH LINEUP % | DRE</div><div style="display:flex;justify-content:center;align-items:flex-start;gap:12px;flex-wrap:wrap;">${matesHtml || '<span style="font-size:11px;color:#64748b;">No duo/lineup overlap logged for this split</span>'}</div></div>`;
      modal.innerHTML = `<style>#teamWowyProfileModal *{box-sizing:border-box}#teamWowyProfileModal .twm-wrap{width:560px;max-width:95vw;max-height:92vh;overflow-y:auto;display:flex;flex-direction:column;gap:8px;font-family:Lora,serif;color:#f8fafc}</style><div class="twm-wrap">${b1}${bShot}${b2}${b3}</div>`;
    };

    const renderWowy = () => {
      const chips = roster.slice(0, 14).map(r => {
        const activeSel = selected.includes(r.name);
        return `<button type="button" data-nm="${r.name.replace(/"/g, '&quot;')}" style="padding:3px 8px;font-size:10.5px;font-family:'Lora',serif;font-weight:${activeSel ? '700' : '500'};border-radius:4px;cursor:pointer;border:1px solid ${activeSel ? 'var(--primary)' : 'var(--border)'};background:${activeSel ? 'var(--primary)' : '#fff'};color:${activeSel ? '#fff' : 'var(--ink)'};">${r.name}</button>`;
      }).join('');
const perms = computePermutations(), fmtCell = v => v != null && !isNaN(v) ? v.toFixed(1) + '%' : '—';
      const games = Number(floorJson?.gp || 0), clean = Number(floorJson?.floorGames || 0);
      const coverage = !units.length
        ? 'No lineup data for this team yet.'
        : 'Counted from every five-man unit in ' + (clean === games ? 'all ' + games : clean + ' of ' + games) + ' games against Division I teams'
          + (clean === games ? '.' : ' (the others had substitution records that do not add up).') + ' POSS is offensive possessions.';
const rowsHtml = !perms.length
? '<tr><td colspan="11" style="padding:8px 6px;color:var(--muted);">' + (units.length ? 'Select 1–4 players above to view WOWY combinations.' : 'No lineup data for this team yet.') + '</td></tr>'
: perms.map(r => {
const tags = selected.map((nm, i) => {
const isOn = Boolean((r.mask >> i) & 1);
return `<span style="display:inline-block;padding:2px 6px;margin-right:4px;border-radius:3px;font-size:10.5px;font-weight:700;background:${isOn ? '#dcfce7' : '#fee2e2'};color:${isOn ? '#166534' : '#991b1b'};">${isOn ? 'ON' : 'OFF'} ${nm.split(' ').pop()}</span>`;
}).join('');
const netCol = r.netRtg == null ? 'var(--muted)' : (r.netRtg >= 0 ? 'var(--green)' : 'var(--red)'), ex = r.extra || {};
return `<tr onclick="window._openTeamWowyProfile(${r.mask})" style="cursor:pointer;border-bottom:1px solid var(--border);"><td style="padding:5px 6px;white-space:nowrap;">${tags}<button type="button" onclick="event.stopPropagation();window._openTeamWowyProfile(${r.mask})" style="margin-left:4px;padding:2px 6px;font-family:Oswald,sans-serif;font-size:9.5px;font-weight:700;background:var(--primary);color:#fff;border:none;border-radius:3px;cursor:pointer;">Profile ↗</button></td><td style="padding:5px 5px;text-align:right;font-weight:700;">${r.poss}</td><td style="padding:5px 5px;text-align:right;">${r.ortg != null ? r.ortg.toFixed(1) : '—'}</td><td style="padding:5px 5px;text-align:right;">${r.drtg != null ? r.drtg.toFixed(1) : '—'}</td><td style="padding:5px 5px;text-align:right;font-weight:700;color:${netCol};">${r.netRtg != null ? ((r.netRtg >= 0 ? '+' : '') + r.netRtg.toFixed(1)) : '—'}</td><td style="padding:5px 5px;text-align:right;">${fmtCell(ex.tsPct)}</td><td style="padding:5px 5px;text-align:right;">${fmtCell(ex.tovPct)}</td><td style="padding:5px 5px;text-align:right;">${fmtCell(ex.orebPct)}</td><td style="padding:5px 5px;text-align:right;">${fmtCell(ex.dTsPct)}</td><td style="padding:5px 5px;text-align:right;">${fmtCell(ex.dTovPct)}</td><td style="padding:5px 5px;text-align:right;">${fmtCell(ex.dOrbPct)}</td></tr>`;
}).join('') + (() => {
        if (perms.length === 2 && perms.at(0).poss > 0 && perms.at(1).poss > 0) {
          const a = perms.at(0), b = perms.at(1), ea = a.extra || {}, eb = b.extra || {};
          const dNet = (a.netRtg != null && b.netRtg != null) ? a.netRtg - b.netRtg : null;
          const dOff = (a.ortg != null && b.ortg != null) ? a.ortg - b.ortg : null;
          const dDef = (a.drtg != null && b.drtg != null) ? a.drtg - b.drtg : null;
          const dP = (x, y, lb) => {
            if (x == null || y == null || isNaN(x) || isNaN(y)) return '?';
            const df = x - y, col = Math.abs(df) < 0.05 ? 'var(--muted)' : ((lb ? df < 0 : df > 0) ? 'var(--green)' : 'var(--red)');
            return `<span style="color:${col};font-weight:700;">${df >= 0 ? '+' : ''}${df.toFixed(1)}%</span>`;
          };
          const dR = (x, lb) => x == null ? '?' : `<span style="color:${(lb ? x < 0 : x > 0) ? 'var(--green)' : 'var(--red)'};font-weight:700;">${x >= 0 ? '+' : ''}${x.toFixed(1)}</span>`;
          return `<tr style="background:var(--surface);border-top:1px solid var(--border);font-size:10.5px;"><td style="padding:5px 6px;font-family:Oswald,sans-serif;font-weight:700;color:var(--muted);">ON - OFF</td><td style="padding:5px 5px;text-align:right;color:var(--muted);">diff</td><td style="padding:5px 5px;text-align:right;">${dR(dOff, false)}</td><td style="padding:5px 5px;text-align:right;">${dR(dDef, true)}</td><td style="padding:5px 5px;text-align:right;">${dR(dNet, false)}</td><td style="padding:5px 5px;text-align:right;">${dP(ea.tsPct, eb.tsPct, false)}</td><td style="padding:5px 5px;text-align:right;">${dP(ea.tovPct, eb.tovPct, true)}</td><td style="padding:5px 5px;text-align:right;">${dP(ea.orebPct, eb.orebPct, false)}</td><td style="padding:5px 5px;text-align:right;">${dP(ea.dTsPct, eb.dTsPct, true)}</td><td style="padding:5px 5px;text-align:right;">${dP(ea.dTovPct, eb.dTovPct, false)}</td><td style="padding:5px 5px;text-align:right;">${dP(ea.dOrbPct, eb.dOrbPct, true)}</td></tr>`;
        }
        return '';
      })();
host.innerHTML = `<div class="tm-card"  style="margin-bottom:8px;"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;"><div class="tm-card-title" style="margin:0;">Lineup WOWY Builder &amp; On/Off Combinations (Select up to 4 Players)</div><span style="font-size:10px;color:var(--muted);">Click any row or Profile ↗ for Lineup Support</span></div><div id="tmWowyChips" style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px;">${chips}</div><div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:11px;"><thead><tr style="background:var(--surface);color:var(--muted);font-family:'Oswald',sans-serif;"><th style="padding:3px 6px;text-align:left;border-bottom:1px solid var(--border);">LINEUP</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">POSS</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">OFF</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">DEF</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">NET</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">OFF TS%</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">OFF TOV%</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">OFF ORB%</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">DEF TS%</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">DEF TOV%</th><th style="padding:3px 5px;text-align:right;border-bottom:1px solid var(--border);">DEF ORB%</th></tr></thead><tbody>${rowsHtml}</tbody></table></div><div style="font-size:9.5px;color:var(--muted);margin-top:5px;">${coverage}</div></div>`;
host.querySelectorAll('#tmWowyChips button').forEach(btn => {
btn.onclick = () => {
const nm = btn.dataset.nm, idx = selected.indexOf(nm);
if (idx >= 0) selected.splice(idx, 1);
else if (selected.length < 4) selected.push(nm);
renderWowy();
};
});
};
renderWowy();
};
})();
