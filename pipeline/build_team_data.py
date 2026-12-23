"""Write Iowa State's season tables into team_data_<season>.json (and team_data.json).

- players: a season line for every player, box score totals plus the rates
  that need to know who was on the floor (usage, rebound and assist shares,
  on-floor ratings, on/off).
- lineups: the five-man units, in the older column names some panels read.
- wowy and onOff: the team's numbers with each player on the floor and off it.

Everything is added up from the records build_shot_charts made, so it covers
every Iowa State game and agrees with the rest of the site. The player rows
keep the column names the Capitanes pages read (PLAYER_NAME, OFF_RATING, "TS%"
and so on). Every rate is a fraction: 0.52, not 52.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from . import config

BOX_STATS = ("min", "pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "orb", "drb", "ast", "stl", "blk", "tov", "pf", "pm")
# What the pages call each box score stat.
BOX_NAMES = {
    "pts": "PTS", "fgm": "FGM", "fga": "FGA", "fg3m": "FG3M", "fg3a": "FG3A", "ftm": "FTM", "fta": "FTA",
    "orb": "OREB", "drb": "DREB", "ast": "AST", "stl": "STL", "blk": "BLK", "tov": "TOV", "pf": "PF",
    "pm": "PLUS_MINUS",
}
MIN_SPLIT_POSS = 15      # possessions at each end before a with or without number is given


def _rate(top: float, bottom: float, digits: int = 4):
    return round(top / bottom, digits) if bottom else None


def _pie_parts(t: dict) -> float:
    """The numerator of player impact estimate for one box score line."""
    return (t["pts"] + t["fgm"] + t["ftm"] - t["fga"] - t["fta"] + t["drb"] + 0.5 * t["orb"]
            + t["ast"] + t["stl"] + 0.5 * t["blk"] - t["pf"] - t["tov"])


def _floor_totals(totals: dict) -> tuple[dict, dict]:
    """Team totals with each player on the floor, and for the team overall."""
    on: dict = defaultdict(lambda: defaultdict(float))
    team: dict = defaultdict(float)
    for (five, _gid), stats in totals.items():
        for key, value in stats.items():
            team[key] += value
            for athlete in five:
                on[athlete][key] += value
    return on, team


def split(t: dict) -> dict:
    """Ratings and the four factors for a set of possessions, in the with/without layout."""
    if t["off_poss"] < MIN_SPLIT_POSS or t["def_poss"] < MIN_SPLIT_POSS:
        return {"POSS": int(t["off_poss"])}
    off_rating, def_rating = 100 * t["pts"] / t["off_poss"], 100 * t["opp_pts"] / t["def_poss"]
    return {
        "net": off_rating - def_rating,        # exact, for the on/off difference; dropped before writing
        "POSS": int(t["off_poss"]), "DEF_POSS": int(t["def_poss"]),
        "OffRtg": round(off_rating, 1), "DefRtg": round(def_rating, 1), "NetRtg": round(off_rating - def_rating, 1),
        "OFF_EFG_PCT": _rate(t["fgm"] + 0.5 * t["fg3m"], t["fga"]),
        "DEF_EFG_PCT": _rate(t["opp_fgm"] + 0.5 * t["opp_fg3m"], t["opp_fga"]),
        "OFF_TOV_PCT": _rate(t["tov"], t["off_poss"]),
        "DEF_TOV_PCT": _rate(t["opp_tov"], t["def_poss"]),
        "OFF_ORB_PCT": _rate(t["orb"], t["orb"] + t["opp_drb"]),
        "DEF_ORB_PCT": _rate(t["drb"], t["drb"] + t["opp_orb"]),
    }


def player_rows(payload: dict, totals: dict) -> list[dict]:
    """One season line per Iowa State player, most minutes first."""
    results = {str(g["id"]): g.get("wl") for g in payload["games"]}
    box: dict = defaultdict(lambda: defaultdict(float))
    names: dict = {}
    played: dict = defaultdict(set)
    game_pie: dict = defaultdict(float)             # both teams' PIE parts, by game
    for line in payload["boxPlayers"]:
        game_pie[line["gid"]] += _pie_parts(line)
        if line["side"] != "off":
            continue
        athlete = int(line["pid"])
        names[athlete] = line["name"]
        played[athlete].add(line["gid"])
        for key in BOX_STATS:
            box[athlete][key] += line[key]

    on, team = _floor_totals(totals)
    rows = []
    for athlete, b in box.items():
        games = played[athlete]
        wins = sum(1 for gid in games if results.get(gid) == "W")
        o = on.get(athlete, defaultdict(float))
        off = {key: team[key] - o[key] for key in team}
        fg2m, fg2a = b["fgm"] - b["fg3m"], b["fga"] - b["fg3a"]
        used = b["fga"] + 0.44 * b["fta"] + b["tov"]
        off_rating = _rate(100 * o["pts"], o["off_poss"], 1)
        def_rating = _rate(100 * o["opp_pts"], o["def_poss"], 1)
        # Net and on/off are rounded from the exact values, as the pages do when they
        # work these out themselves, so they can sit 0.1 off the rounded parts.
        net = 100 * o["pts"] / o["off_poss"] - 100 * o["opp_pts"] / o["def_poss"] if o["off_poss"] and o["def_poss"] else None
        without = None
        if off["off_poss"] >= MIN_SPLIT_POSS and off["def_poss"] >= MIN_SPLIT_POSS:
            without = 100 * off["pts"] / off["off_poss"] - 100 * off["opp_pts"] / off["def_poss"]
        minutes_on = o["sec"] / 60
        row = {
            "PLAYER_ID": athlete, "Player": names[athlete], "PLAYER_NAME": names[athlete],
            "TEAM_ID": config.TEAM_ID, "TEAM_ABBREVIATION": config.TEAM_ABBR,
            "GP": len(games), "W": wins, "L": len(games) - wins, "W_PCT": _rate(wins, len(games), 3),
            "MIN": int(b["min"]), "MPG": _rate(b["min"], len(games), 1),
            **{BOX_NAMES[key]: int(b[key]) for key in BOX_NAMES},
            "REB": int(b["orb"] + b["drb"]),
            "FG_PCT": _rate(b["fgm"], b["fga"]), "FG3_PCT": _rate(b["fg3m"], b["fg3a"]), "FT_PCT": _rate(b["ftm"], b["fta"]),
            "POSS": int(o["off_poss"]), "off_p": int(o["off_poss"]), "def_p": int(o["def_poss"]),
            "OFF_RATING": off_rating, "DEF_RATING": def_rating, "NET_RATING": round(net, 1) if net is not None else None,
            "ON_OFF": round(net - without, 1) if net is not None and without is not None else None,
            "PACE": round(40 * (o["off_poss"] + o["def_poss"]) / 2 / minutes_on, 1) if minutes_on else None,
            "PIE": _rate(_pie_parts(b), sum(game_pie[gid] for gid in games)),
            "EFG_PCT": _rate(b["fgm"] + 0.5 * b["fg3m"], b["fga"]),
            "TS_PCT": _rate(b["pts"], 2 * (b["fga"] + 0.44 * b["fta"])),
            "USG_PCT": _rate(used, o["off_poss"]),
            "TM_TOV_PCT": _rate(b["tov"], used),
            "AST_PCT": _rate(b["ast"], o["fgm"] - b["fgm"]),
            "AST_TO": _rate(b["ast"], b["tov"], 2),
            "OREB_PCT": _rate(b["orb"], o["orb"] + o["opp_drb"]),
            "DREB_PCT": _rate(b["drb"], o["drb"] + o["opp_orb"]),
            "REB_PCT": _rate(b["orb"] + b["drb"], o["orb"] + o["opp_drb"] + o["drb"] + o["opp_orb"]),
            "STL_PCT": _rate(b["stl"], o["def_poss"]),
            "BLK_PCT": _rate(b["blk"], o["opp_fga"] - o["opp_fg3a"]),
        }
        # The same numbers under the names the player page's stat groups use.
        row.update({
            "2PTM": int(fg2m), "2PA": int(fg2a), "2PT%": _rate(fg2m, fg2a),
            "3PTM": row["FG3M"], "3PA": row["FG3A"], "3P%": row["FG3_PCT"], "FT%": row["FT_PCT"],
            "3PAr": _rate(b["fg3a"], b["fga"]), "FTR": _rate(b["fta"], b["fga"]),
            "eFG%": row["EFG_PCT"], "TS%": row["TS_PCT"],
            "ORB": row["OREB"], "DRB": row["DREB"], "ORB%": row["OREB_PCT"], "DRB%": row["DREB_PCT"], "TRB%": row["REB_PCT"],
            "AST%": row["AST_PCT"], "TOV%": row["TM_TOV_PCT"], "AST/TO": row["AST_TO"],
            "STL%": row["STL_PCT"], "BLK%": row["BLK_PCT"],
            "Stl+Blk": int(b["stl"] + b["blk"]), "Stl+Blk/min": _rate(b["stl"] + b["blk"], b["min"]),
            "USG%": row["USG_PCT"], "ORtg": off_rating, "DRtg": def_rating,
            "NetRtg": row["NET_RATING"], "On/Off": row["ON_OFF"],
        })
        rows.append(row)
    rows.sort(key=lambda r: (-r["MIN"], r["Player"]))
    return rows


def with_without(payload: dict, totals: dict, short_names: dict) -> tuple[list, list]:
    """The team's numbers with each player on the floor and off it."""
    on, team = _floor_totals(totals)
    names = {int(p["id"]): p["name"] for p in payload["players"]}
    wowy, on_off = [], []
    for athlete in sorted(on, key=lambda a: -on[a]["off_poss"]):
        with_him = split(on[athlete])
        without = split({key: team[key] - on[athlete][key] for key in team})
        wowy.append({"player": names.get(athlete, str(athlete)), "abbrev": short_names.get(athlete, ""),
                     "playerId": athlete, "rating_source": "play_by_play",
                     "with": {k: v for k, v in with_him.items() if k != "net"},
                     "without": {k: v for k, v in without.items() if k != "net"}})
        if "NetRtg" in with_him and "NetRtg" in without:
            on_off.append({"name": names.get(athlete, str(athlete)), "playerId": athlete,
                           "onNetRtg": with_him["NetRtg"], "offNetRtg": without["NetRtg"],
                           "onOff": round(with_him["net"] - without["net"], 1), "poss": with_him["POSS"]})
    return wowy, on_off


def lineup_rows(fiveman: list[dict]) -> list[dict]:
    """Five-man units in the older column names. Rates here are out of 100, as those panels print them."""
    def out_of_100(value):
        return round(100 * value, 1) if value is not None else None
    return [{
        "lineup": row["GROUP_NAME"], "MIN": row["MIN"], "POSS": row["POSS"],
        "NetRtg": row["NET_RATING"], "OffRtg": row["OFF_RATING"], "DefRtg": row["DEF_RATING"],
        "eFG%": out_of_100(row["EFG_PCT"]), "TOV%": out_of_100(row["TM_TOV_PCT"]),
        "OREB%": out_of_100(row["OREB_PCT"]), "DREB%": out_of_100(row["DREB_PCT"]),
        "AST%": out_of_100(row["AST_PCT"]), "PACE": row["PACE"], "TS%": out_of_100(row["TS_PCT"]),
        "Opp eFG%": out_of_100(row["OPP_EFG_PCT"]), "Opp TOV%": out_of_100(row["OPP_TOV_PCT"]),
    } for row in fiveman]


def build(payload: dict, totals: dict, out_dir: Path = config.SITE_DATA) -> dict:
    """``payload`` is what build_shot_charts.build returns; ``totals`` comes from build_lineups.build."""
    lineup_path = out_dir / f"lineup_data_{config.SEASON_LABEL}.json"
    lineup_data = json.loads(lineup_path.read_text(encoding="utf-8")) if lineup_path.exists() else {}
    short_names = {int(info["espnId"]): short for short, info in lineup_data.get("playerXref", {}).items()
                   if info.get("espnId")}

    players = player_rows(payload, totals)
    wowy, on_off = with_without(payload, totals, short_names)
    lineups = lineup_rows(lineup_data.get("fiveman", []))
    for name in (f"team_data_{config.SEASON_LABEL}.json", "team_data.json"):
        path = out_dir / name
        data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        data["meta"] = {"season": config.SEASON_LABEL, "fetched_at": payload["meta"]["updated"],
                        "source": config.source_note("ESPN play-by-play and box scores via hoopR",
                                                     "NCAA play-by-play and ESPN box scores via hoopR"), "placeholder": False}
        data.update(players=players, lineups=lineups, wowy=wowy, onOff=on_off)
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"players": players, "wowy": wowy, "lineups": len(lineups)}
