"""Write the lineup combinations into lineup_data_<season>.json.

Every pair, trio, quad and five-man unit that shared the floor gets one row:
possessions, minutes, points per 100 possessions each way, and the shooting,
turnover and rebounding rates while that group was on. The rows are added up
from the records build_shot_charts already made, each of which names the five
Iowa State players on the floor, so they agree with the rest of the site.

The field names are the ones the Capitanes pages read (GROUP_NAME, OFF_RATING,
POSS and so on). Rates are fractions: 0.52, not 52.
"""
from __future__ import annotations

import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from . import config

SIZES = {"duos": 2, "trios": 3, "quads": 4, "fiveman": 5}

# What is counted from each kind of record, by side ("off" is Iowa State with the ball).
SHOT_KEYS = {"off": ("fga", "fgm", "fg3a", "fg3m"), "def": ("opp_fga", "opp_fgm", "opp_fg3a", "opp_fg3m")}
FT_KEYS = {"off": ("fta", "ftm"), "def": ("opp_fta", "opp_ftm")}


def by_five(payload: dict, stints: list[dict]) -> dict:
    """Totals for each (five players, game). Every lineup stat starts here."""
    totals: dict = defaultdict(lambda: defaultdict(float))

    def bucket(record: dict):
        on = record.get("on") or []
        return totals[(tuple(sorted(int(a) for a in on)), str(record["gid"]))] if len(on) == 5 else None

    for p in payload["poss"]:
        b = bucket(p)
        if b is None:
            continue
        if p["side"] == "off":
            b["off_poss"] += 1
            b["pts"] += p["pts"]
            b["orb"] += p["oreb"]            # Iowa State offensive rebounds
            b["opp_drb"] += p["dreb"]        # trips the opponent ended with a defensive rebound
        else:
            b["def_poss"] += 1
            b["opp_pts"] += p["pts"]
            b["opp_orb"] += p["oreb"]
            b["drb"] += p["dreb"]
    for s in payload["shots"]:
        b = bucket(s)
        if b is None:
            continue
        fga, fgm, fg3a, fg3m = SHOT_KEYS[s["side"]]
        b[fga] += 1
        b[fgm] += s["made"]
        if s["val"] == 3:
            b[fg3a] += 1
            b[fg3m] += s["made"]
    for f in payload["fts"]:
        b = bucket(f)
        if b is None:
            continue
        fta, ftm = FT_KEYS[f["side"]]
        b[fta] += 1
        b[ftm] += f["made"]
    for t in payload["turnovers"]:
        b = bucket(t)
        if b is not None:
            b["tov" if t["side"] == "off" else "opp_tov"] += 1
    for e in payload["events"]:
        b = bucket(e)
        if b is not None and e["type"] == "AST":
            b["ast"] += 1
    for stint in stints:
        b = bucket(stint)
        if b is not None:
            b["sec"] += stint["sec"]
    return totals


def _rate(top: float, bottom: float, digits: int = 4):
    return round(top / bottom, digits) if bottom else None


def combination_rows(totals: dict, size: int, names: dict, results: dict, order: dict) -> list[dict]:
    """One row per group of ``size`` players, most possessions first."""
    groups: dict = defaultdict(lambda: defaultdict(float))
    games: dict = defaultdict(set)
    for (five, gid), stats in totals.items():
        for group in combinations(five, size):
            for key, value in stats.items():
                groups[group][key] += value
            games[group].add(gid)

    rows = []
    for group, t in groups.items():
        if not t["off_poss"] or not t["def_poss"]:
            continue                       # a rating needs possessions at both ends
        members = sorted(group, key=lambda a: order.get(a, 1e9))
        played = games[group]
        wins = sum(1 for gid in played if results.get(gid) == "W")
        minutes = t["sec"] / 60
        off_rating = 100 * t["pts"] / t["off_poss"]
        def_rating = 100 * t["opp_pts"] / t["def_poss"]
        rows.append({
            "GROUP_SET": "Lineups",
            "GROUP_ID": "-" + "-".join(str(a) for a in sorted(group)) + "-",
            "GROUP_NAME": " - ".join(names.get(a, str(a)) for a in members),
            "TEAM_ID": config.TEAM_ID, "TEAM_ABBREVIATION": config.TEAM_ABBR,
            "GP": len(played), "W": wins, "L": len(played) - wins, "W_PCT": _rate(wins, len(played), 3),
            "MIN": round(minutes, 1), "MIN_ACTUAL": round(minutes, 1),
            "POSS": int(t["off_poss"]), "DEF_POSS": int(t["def_poss"]),
            "OFF_RATING": round(off_rating, 1), "DEF_RATING": round(def_rating, 1),
            "NET_RATING": round(off_rating - def_rating, 1),
            "PLUS_MINUS": int(t["pts"] - t["opp_pts"]),
            "PACE": round(40 * (t["off_poss"] + t["def_poss"]) / 2 / minutes, 1) if minutes else None,
            "EFG_PCT": _rate(t["fgm"] + 0.5 * t["fg3m"], t["fga"]),
            "TS_PCT": _rate(t["pts"], 2 * (t["fga"] + 0.44 * t["fta"])),
            "TM_TOV_PCT": _rate(t["tov"], t["off_poss"]),
            "OREB_PCT": _rate(t["orb"], t["orb"] + t["opp_drb"]),
            "DREB_PCT": _rate(t["drb"], t["drb"] + t["opp_orb"]),
            "AST_PCT": _rate(t["ast"], t["fgm"]),
            "AST_TO": _rate(t["ast"], t["tov"], 2) if t["tov"] else round(t["ast"], 2),
            "FG3A_RATE": _rate(t["fg3a"], t["fga"]),
            "FTA_RATE": _rate(t["fta"], t["fga"]),
            "OPP_EFG_PCT": _rate(t["opp_fgm"] + 0.5 * t["opp_fg3m"], t["opp_fga"]),
            "OPP_TOV_PCT": _rate(t["opp_tov"], t["def_poss"]),
        })
    rows.sort(key=lambda r: (-r["POSS"], r["GROUP_NAME"]))
    return rows


def build(payload: dict, stints: list[dict], out_dir: Path = config.SITE_DATA) -> dict:
    """``payload`` and ``stints`` are what build_shot_charts.build returns."""
    path = out_dir / f"lineup_data_{config.SEASON_LABEL}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    # Short names are the keys of playerXref, which build_roster writes first.
    names = {int(info["espnId"]): short for short, info in data.get("playerXref", {}).items() if info.get("espnId")}
    for player in payload["players"]:
        names.setdefault(int(player["id"]), player["name"])
    results = {str(g["id"]): g.get("wl") for g in payload["games"]}

    totals = by_five(payload, stints)
    seconds: dict = defaultdict(float)
    for (five, _gid), stats in totals.items():
        for athlete in five:
            seconds[athlete] -= stats["sec"]         # negative, so the most minutes sort first
    order = {athlete: rank for rank, athlete in enumerate(sorted(seconds, key=seconds.get))}

    for key, size in SIZES.items():
        data[key] = combination_rows(totals, size, names, results, order)
    meta = data.setdefault("meta", {})
    meta.update({"season": config.SEASON_LABEL, "focusTeam": config.TEAM_ABBR, "focusTeamId": config.TEAM_ID,
                 "fetched_at": payload["meta"]["updated"], "placeholder": False,
                 "source": config.source_note("ESPN play-by-play via hoopR", "NCAA play-by-play via hoopR")})
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"path": str(path), **{key: len(data[key]) for key in SIZES}, "totals": totals}
