"""Check the files in site/data against each other.

    python tools/check_data.py            # from the repo root, after a pipeline run

The pipeline writes the same season several ways: Iowa State's play-by-play
records, every team's splits, every team's five-man units, and a game log.
They are built by different steps, so they can be held against each other:

1. Iowa State's rows in team_stats equal the same splits added up from its own
   shot chart records, and every shot in those records has a spot: the pages
   draw each one and sort it into a zone, and cannot yet show one without.
2. For a team whose every game has clean lineups, its five-man units add up to
   its possessions and its points.
3. Every game in the game log has two team rows and one winner, and Iowa
   State's results there equal its schedule.
4. The league file, the per-team files and the game log name the same teams,
   and a player's season line equals the sum of his game lines.
5. No team's shot zones hold more three-point attempts than its box scores
   (the sign of plays counted twice or twos filed as threes).
6. A player's per-possession numbers are per 100 possessions, the base the
   pages print, and each one equals his count over his possessions.
7. The portal pool holds every player of the league file once, in the right
   group; its rates equal a recount from the team's own five-man units; Iowa
   State's rates equal the ones its own records give; every team's positions
   average 3 and its box plus-minus adds up to its rating; and the percentiles
   run from 0 to 100 and average 50 over the players they rank.
8. When the staff's own columns are there (staff_columns_<season>.json, which
   is optional and not in the repository), every row belongs to a pool player,
   the column names are ones the board accepts, and the percentiles equal a
   recount among rotation players at the same position.

9. The careers file (portal_careers_<season>.json) holds a line for every player
   of this season's pool who is in an earlier season's pool and for nobody else;
   each line equals that pool's row and percentiles, names the team he played
   for, and its per-game numbers equal a recount from that season's game log.
10. The site folder is one the host accepts: Cloudflare's free plan takes at
    most 20,000 files and 25 MiB a file, and turns down the whole site when one
    file is over. Counted once, over the pages and every season's data.

Exits with an error when a check fails, so it can guard a scheduled run.
``--detail`` lists every count of check 2 next to the box score.
"""
from __future__ import annotations

import argparse
import bisect
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import config  # noqa: E402

# ESPN's box score and its play-by-play are entered separately and can differ
# by a play. Whole-game rows in team_stats come from the box score, so a split
# is allowed to sit this far from the play-by-play count before it is a failure.
RATING_SLACK = 0.5      # points per 100 possessions
RATE_SLACK = 0.005      # a rate written as a fraction

# What the host takes (Cloudflare's free plan). One file over the size turns the whole site down,
# and the hosted site would then stay on its old data with nothing here saying why.
HOST_MAX_FILES = 20_000
HOST_MAX_FILE_BYTES = 25 * 2**20

SPLIT_STATS = ["GP", "OFF_RATING", "DEF_RATING", "NET_RATING", "EFG_PCT", "TM_TOV_PCT", "OPP_EFG_PCT", "OPP_TOV_PCT"]
UNIT_TO_LOG = {          # five-man unit column -> (game log column, whose row)
    "offPoss": ("poss", "own"), "defPoss": ("poss", "opp"), "ptsFor": ("pts", "own"), "ptsAgainst": ("pts", "opp"),
    "fga": ("fga", "own"), "fta": ("fta", "own"), "tov": ("tov", "own"), "orb": ("oreb", "own"), "drb": ("dreb", "own"),
    "fg3a": ("fg3a", "own"), "fg3m": ("fg3m", "own"),
    "oppFga": ("fga", "opp"), "oppFta": ("fta", "opp"), "oppTov": ("tov", "opp"), "oppOrb": ("oreb", "opp"),
    "oppDrb": ("dreb", "opp"), "oppFg3a": ("fg3a", "opp"), "oppFg3m": ("fg3m", "opp"),
    "fgm": ("fgm", "own"), "oppFgm": ("fgm", "opp"),
}
MUST_MATCH = ("offPoss", "defPoss")
EXTRA_THREES = 8        # zone threes over box threes before it is a failure; the two are entered separately
PLAYER_SUMS = {"pts": "pts", "fgm": "fgm", "fga": "fga", "fg3m": "fg3m", "fg3a": "fg3a", "ftm": "ftm", "fta": "fta",
               "oreb": "oreb", "dreb": "dreb", "ast": "ast", "stl": "stl", "blk": "blk", "tov": "tov"}
RATE_BASE = 100         # the pages read pts100, reb100 and so on, and label them per 100 possessions
RATE_ROUNDING = 0.0005  # rates keep three decimals, so that ranking players on them is not decided by rounding
RATE_COUNTS = ("pts", "reb", "oreb", "dreb", "ast", "tov", "stl", "blk")
RATE_FIELD = re.compile(r"^(%s|unastPts)(\d+)$" % "|".join(RATE_COUNTS))
POOL_RATE_SLACK = 0.011     # the pool keeps rates to two decimals
OWN_RATE_SLACK = {"astPct": 1.0}    # Iowa State's own records place a made shot by the lineup at the shot,
OWN_RATE_DEFAULT = 0.25             # the league count by the lineup at the end of the possession
OWN_RATE_MINUTES = 100
TEAM_RATES = {"AST_PCT": "astPct", "OREB_PCT": "orbPct", "DREB_PCT": "drbPct", "REB_PCT": "trbPct",
              "STL_PCT": "stlPct", "BLK_PCT": "blkPct", "TM_TOV_PCT": "tovPct"}
POSITION_SLACK = 0.02       # a team's minutes-weighted position against 3
POOL_SUM_SLACK = 0.05       # a team's box plus-minus total against its rating; ratings keep two decimals
LEAD_EFFECT = 0.175         # pipeline/bpm.py LEAD_EFFECT
MEAN_SLACK = 0.5            # the mean percentile of the players a number is ranked among against 50;
                            # a percentile is a whole number, so each one is within a half of its place


def load(folder: Path, name: str):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def own_splits(charts: dict, competitive: bool) -> dict:
    """Iowa State's splits added up from its possession, shot and turnover records."""
    games = {g["id"]: g for g in charts["games"]}

    def keys(record):
        game = games[record["gid"]]
        found = ["all", game["loc"].lower()]
        if game.get("oppTier"):
            found.append(game["oppTier"])
        if record["p"] in (1, 2):
            found.append("first_half" if record["p"] == 1 else "second_half")
        return found

    sums = defaultdict(lambda: defaultdict(float))
    played = defaultdict(set)
    for kind in ("poss", "shots", "turnovers"):
        for record in charts[kind]:
            if competitive and record["lev"] == "low":
                continue
            mine = record["side"] == "off"
            for key in keys(record):
                s = sums[key]
                if kind == "poss":
                    played[key].add(record["gid"])
                    s["poss" if mine else "opp_poss"] += 1
                    s["pts" if mine else "opp_pts"] += record["pts"]
                elif kind == "shots":
                    s["fga" if mine else "opp_fga"] += 1
                    s["made" if mine else "opp_made"] += record["made"] * (1.5 if record["val"] == 3 else 1)
                else:
                    s["tov" if mine else "opp_tov"] += 1
    out = {}
    for key, s in sums.items():
        if not (s["poss"] and s["opp_poss"] and s["fga"] and s["opp_fga"]):
            continue
        off, dfn = 100 * s["pts"] / s["poss"], 100 * s["opp_pts"] / s["opp_poss"]
        out[key] = {
            "GP": len(played[key]), "OFF_RATING": round(off, 1), "DEF_RATING": round(dfn, 1),
            "NET_RATING": round(off - dfn, 1), "EFG_PCT": round(s["made"] / s["fga"], 4),
            "TM_TOV_PCT": round(s["tov"] / s["poss"], 4), "OPP_EFG_PCT": round(s["opp_made"] / s["opp_fga"], 4),
            "OPP_TOV_PCT": round(s["opp_tov"] / s["opp_poss"], 4)}
    return out


def check_splits(folder: Path, season: str) -> list[str]:
    charts = load(folder, f"shot_charts_{season}.json")
    stats = load(folder, f"team_stats_{season}.json")
    failures, compared, largest = [], 0, 0.0
    no_spot = sum(1 for shot in charts["shots"] if any(shot.get(key) is None for key in ("x", "y", "dist")))
    if no_spot:
        failures.append(f"splits: {no_spot} of {len(charts['shots'])} shots have no spot in the source, "
                        "and the pages cannot show such a shot yet")
    for table, competitive in (("slices", False), ("competitive", True)):
        mine = own_splits(charts, competitive)
        for key, rows in stats[table].items():
            row = next((r for r in rows if int(r["TEAM_ID"]) == config.TEAM_ID), None)
            if row is None and key not in mine:
                continue
            if row is None or key not in mine:
                failures.append(f"splits: {table}/{key} is in one file and not the other")
                continue
            compared += 1
            for stat in SPLIT_STATS:
                if row.get(stat) is None:
                    continue
                gap = abs(row[stat] - mine[key][stat])
                slack = 0 if stat == "GP" else RATING_SLACK if stat.endswith("RATING") else RATE_SLACK
                largest = max(largest, gap if stat != "GP" else 0)
                if gap > slack + 1e-9:
                    failures.append(f"splits: {table}/{key} {stat} is {row[stat]} in team_stats, "
                                    f"{mine[key][stat]} from the records")
    print(f"splits: {compared} {config.TEAM_NAME} rows compared with its own records, largest difference {largest:g}")
    return failures


def read_log(folder: Path, season: str) -> dict:
    log = load(folder, f"league_games_{season}.json")
    team_rows = [dict(zip(log["teamFields"], row)) for row in log["teamGames"]]
    player_rows = [dict(zip(log["playerFields"], row)) for row in log["playerGames"]]
    return {"log": log, "team_rows": team_rows, "player_rows": player_rows}


def check_game_log(folder: Path, season: str, parsed: dict) -> list[str]:
    log, team_rows = parsed["log"], parsed["team_rows"]
    failures = []
    by_game = defaultdict(list)
    for row in team_rows:
        by_game[row["game"]].append(row)
    for game, rows in by_game.items():
        game_id = log["games"][game][0]
        if len(rows) != 2:
            failures.append(f"game log: game {game_id} has {len(rows)} team rows")
            continue
        a, b = rows
        if a["opp"] != b["team"] or b["opp"] != a["team"]:
            failures.append(f"game log: game {game_id} rows do not point at each other")
        if a["win"] + b["win"] != 1 or (a["pts"] > b["pts"]) != bool(a["win"]):
            failures.append(f"game log: game {game_id} winner does not follow the score")
    if len(by_game) != len(log["games"]):
        failures.append(f'game log: {len(log["games"])} games listed, {len(by_game)} with rows')

    team_at = {int(team_id): at for at, (team_id, _) in enumerate(log["teams"])}
    game_at = {int(game_id): at for at, (game_id, _) in enumerate(log["games"])}
    schedule = load(folder, f"schedule_{season}.json")
    own = team_at.get(config.TEAM_ID)
    own_rows = {row["game"]: row for row in team_rows if row["team"] == own}
    checked = 0
    for game in schedule["games"]:
        at = game_at.get(int(game["id"]))
        if game.get("future") or at is None:
            continue                                    # not played yet, or not against a Division I team
        row = own_rows.get(at)
        other = next((r for r in by_game[at] if r is not row), None)
        if row is None or other is None:
            failures.append(f'game log: no {config.TEAM_ABBR} row for {game["label"]}')
            continue
        checked += 1
        if f'{row["pts"]}-{other["pts"]}' != game.get("score") or ("W" if row["win"] else "L") != game.get("wl"):
            failures.append(f'game log: {game["label"]} is {row["pts"]}-{other["pts"]} here, '
                            f'{game.get("score")} on the schedule')
    wins = sum(row["win"] for row in own_rows.values())
    print(f'game log: {len(by_game)} games, two rows and one winner each; {config.TEAM_NAME} '
          f'{wins}-{len(own_rows) - wins}, {checked} results equal to the schedule')
    return failures


def check_units(folder: Path, season: str, parsed: dict, detail: bool = False) -> list[str]:
    log, team_rows = parsed["log"], parsed["team_rows"]
    by_game = defaultdict(list)
    for row in team_rows:
        by_game[row["game"]].append(row)
    totals = defaultdict(lambda: defaultdict(float))
    games_played = defaultdict(int)
    counted = defaultdict(lambda: True)      # False when a game's possessions are a box score estimate
    for rows in by_game.values():
        if len(rows) != 2:
            continue
        for row, other in (rows, rows[::-1]):
            team_id = int(log["teams"][row["team"]][0])
            games_played[team_id] += 1
            if row["poss"] != int(row["poss"]) or other["poss"] != int(other["poss"]):
                counted[team_id] = False
            for unit_stat, (log_stat, whose) in UNIT_TO_LOG.items():
                totals[team_id][unit_stat] += (row if whose == "own" else other)[log_stat]

    failures = []
    teams = exact_all = 0
    exact = defaultdict(int)
    worst = {}
    for path in sorted((folder / f"team_floor_{season}").glob("*.json")):
        team = json.loads(path.read_text(encoding="utf-8"))
        team_id = int(team["id"])
        if team["floorGames"] != team["gp"] or team["gp"] != games_played[team_id] or not counted[team_id]:
            continue
        teams += 1
        first = len(team["units"][0]) - len(team["unitFields"])      # the five players come first
        column = {name: first + at for at, name in enumerate(team["unitFields"])}
        clean = True
        for unit_stat in UNIT_TO_LOG:
            gap = sum(unit[column[unit_stat]] for unit in team["units"]) - totals[team_id][unit_stat]
            exact[unit_stat] += gap == 0
            clean = clean and gap == 0
            if abs(gap) > abs(worst.get(unit_stat, (0, ""))[0]):
                worst[unit_stat] = (gap, team["abbrev"])
            if gap and unit_stat in MUST_MATCH:
                failures.append(f'units: {team["abbrev"]} {unit_stat} adds up to {gap:+g} against its games')
        exact_all += clean
    print(f"units: {teams} teams with every game clean; possessions add up for "
          f'{min(exact[s] for s in MUST_MATCH)}, every other count equals the box score for {exact_all}')
    if detail:
        for stat in UNIT_TO_LOG:
            gap, team = worst.get(stat, (0, ""))
            print(f"       {stat:<11} equal for {exact[stat]:>3} teams" + (f", largest gap {gap:+g} ({team})" if gap else ""))
    return failures


def check_zones(folder: Path, season: str) -> list[str]:
    league = load(folder, f"league_lite_shots_{season}.json")
    failures, equal = [], 0
    for team in league["teams"]:
        for zones, box_threes, side in ((team["zones"], team["totals"]["fg3a"], "its"),
                                        (team["defZones"], team["totals"]["oppFg3a"], "its opponents'")):
            threes = sum(pair[1] for zone, pair in zones.items() if zone.endswith("3"))
            equal += threes == box_threes
            if threes > box_threes + EXTRA_THREES:
                failures.append(f'zones: {team["abbrev"]} has {threes} of {side} three-point attempts in the zones, '
                                f"{box_threes} in the box scores")
    sides = 2 * len(league["teams"])
    print(f"zones: three-point attempts in the zones equal the box scores for {equal} of {sides} team sides; "
          f"the rest differ by a shot or lack shots the feed gave no spot for")
    return failures


def check_league(folder: Path, season: str, parsed: dict) -> list[str]:
    log, team_rows, player_rows = parsed["log"], parsed["team_rows"], parsed["player_rows"]
    league = load(folder, f"league_lite_shots_{season}.json")
    failures = []
    league_teams = {int(t["id"]): t for t in league["teams"]}
    log_teams = {int(team_id) for team_id, _ in log["teams"]}
    file_teams = {int(p.stem) for p in (folder / f"team_floor_{season}").glob("*.json")}
    if not (set(league_teams) == log_teams == file_teams):
        failures.append(f"league: {len(league_teams)} teams in the league file, {len(log_teams)} in the game log, "
                        f"{len(file_teams)} team files")
    games_played = defaultdict(int)
    for row in team_rows:
        games_played[int(log["teams"][row["team"]][0])] += 1
    for team_id, team in league_teams.items():
        if team["gp"] != games_played[team_id]:
            failures.append(f'league: {team["abbrev"]} has {team["gp"]} games in the league file, '
                            f"{games_played[team_id]} in the game log")

    sums = defaultdict(lambda: defaultdict(float))
    for row in player_rows:
        key = (int(log["teams"][row["team"]][0]), int(log["players"][row["player"]][0]))
        sums[key]["gp"] += 1
        for name in PLAYER_SUMS.values():
            sums[key][name] += row[name]
    lines = off = 0
    for team_id, team in league_teams.items():
        for player in team["rosterStats"]:
            lines += 1
            mine = sums.get((team_id, int(player["id"])))
            if mine is None or mine["gp"] != player["gp"] or any(
                    mine[log_stat] != player[stat] for stat, log_stat in PLAYER_SUMS.items()):
                off += 1
                if off <= 5:
                    failures.append(f'league: {player["name"]} ({team["abbrev"]}) season line differs from his game lines')
    if off > 5:
        failures.append(f"league: {off} season lines differ from their game lines in all")
    if lines != len(sums):
        failures.append(f"league: {lines} season lines, {len(sums)} players in the game log")
    print(f"league: {len(league_teams)} teams in all three files; {lines - off} of {lines} season lines "
          f"equal the sum of their game lines")
    return failures


def check_rates(folder: Path, season: str) -> list[str]:
    league = load(folder, f"league_lite_shots_{season}.json")
    base = league["meta"].get("per")
    if base != RATE_BASE:
        return [f"rates: the league file is per {base} possessions, the pages print per {RATE_BASE}"]
    failures, values, off = [], 0, 0
    for team in league["teams"]:
        for player in team["rosterStats"]:
            other = sorted(k for k in player if (m := RATE_FIELD.match(k)) and int(m.group(2)) != base)
            if other:
                off += 1
                if off <= 5:
                    failures.append(f'rates: {player["name"]} ({team["abbrev"]}) carries {", ".join(other)}')
                continue
            poss = player.get("poss")
            if not poss:
                continue        # too few possessions to round to one; nothing to hold the rate against
            for stat in RATE_COUNTS:
                rate = player.get(f"{stat}{base}")
                # The file keeps possessions as a whole number, so the rate may sit
                # anywhere the half possession either way allows, plus its own rounding.
                low, high = base * player[stat] / (poss + 0.5), base * player[stat] / (poss - 0.5)
                values += 1
                if rate is None or not low - RATE_ROUNDING - 1e-9 <= rate <= high + RATE_ROUNDING + 1e-9:
                    off += 1
                    if off <= 5:
                        failures.append(f'rates: {player["name"]} ({team["abbrev"]}) {stat} per {base} is {rate}, '
                                        f"with {player[stat]} in {poss} possessions")
    if off > 5:
        failures.append(f"rates: {off} player lines are off in all")
    print(f"rates: per {base} possessions; {values} player rates equal the count over the possessions on the floor")
    return failures


def unit_chances(team_file: dict) -> dict:
    """{athlete id: chances} added up from a team's five-man units, the way pipeline/rates.py counts them."""
    names = team_file["unitFields"]
    first = len(team_file["units"][0]) - len(names) if team_file["units"] else 5
    column = {name: first + at for at, name in enumerate(names)}
    chances = defaultdict(lambda: defaultdict(float))
    for unit in team_file["units"]:
        made = unit[column["fgm"]]
        orb = unit[column["orb"]] + unit[column["oppDrb"]]
        drb = unit[column["drb"]] + unit[column["oppOrb"]]
        twos = unit[column["oppFga"]] - unit[column["oppFg3a"]]
        for at in unit[:first]:
            mine = chances[int(team_file["players"][at]["id"])]
            mine["fgm"] += made
            mine["orb"] += orb
            mine["drb"] += drb
            mine["twos"] += twos
            mine["def"] += unit[column["defPoss"]]
    return chances


def average_margins(parsed: dict) -> dict:
    """{team id: average margin in points} from the game log."""
    log, by_game = parsed["log"], defaultdict(list)
    for row in parsed["team_rows"]:
        by_game[row["game"]].append(row)
    margins = defaultdict(list)
    for rows in by_game.values():
        if len(rows) != 2:
            continue
        for row, other in (rows, rows[::-1]):
            margins[str(log["teams"][row["team"]][0])].append(row["pts"] - other["pts"])
    return {team: sum(values) / len(values) for team, values in margins.items()}


def check_pool(folder: Path, season: str, parsed: dict) -> list[str]:
    path = folder / f"portal_pool_{season}.json"
    if not path.exists():
        return [f"pool: {path.name} is missing"]
    pool = load(folder, path.name)
    league = load(folder, f"league_lite_shots_{season}.json")
    fields, pct_fields = pool["fields"], pool["pctFields"]
    rows = [dict(zip(fields, row)) for row in pool["players"]]
    ranks = [dict(zip(pct_fields, row)) for row in pool["pct"]]
    teams = pool["teams"]
    failures = []

    # Every league player once, and the groups follow the conferences.
    lines = {(team["id"], player["id"]): player for team in league["teams"] for player in team["rosterStats"]}
    mine = [(teams[row["team"]]["id"], row["id"]) for row in rows]
    if len(mine) != len(set(mine)) or set(mine) != set(lines) or len(ranks) != len(rows):
        failures.append(f"pool: {len(rows)} rows for {len(set(mine))} players, the league file has {len(lines)}")
    power = set(pool["meta"]["powerConferences"])
    for team in teams:
        expect = "own" if int(team["id"]) == config.TEAM_ID else ("power" if team["conf"] in power else "mid")
        if team["group"] != expect:
            failures.append(f'pool: {team["abbrev"]} ({team["conf"]}) is in the {team["group"]} group')
    counted = defaultdict(lambda: [0, 0])
    for row in rows:
        counted[teams[row["team"]]["group"]][0] += 1
        counted[teams[row["team"]]["group"]][1] += 1 if row["q"] else 0
    for key, group in pool["meta"]["groups"].items():
        if [group["players"], group["rotation"]] != counted[key]:
            failures.append(f'pool: the {key} group says {group["players"]} players, {group["rotation"]} in a rotation; '
                            f"its rows hold {counted[key][0]} and {counted[key][1]}")
    carried = ("gp", "min", "poss", "pts100", "tsPct", "usg", "netRtg", "onOff")
    moved = sum(1 for key, row in zip(mine, rows)
                if key in lines and any(row[name] != lines[key].get(name) for name in carried))
    if moved:
        failures.append(f"pool: {moved} rows differ from the league file on a number carried over from it")

    # Rates against a recount from the team's own units, for teams whose every game has clean lineups.
    by_team = defaultdict(list)
    for row in rows:
        by_team[teams[row["team"]]["id"]].append(row)
    recounted = off = 0
    for team in league["teams"]:
        if not team["gp"] or team["floorGames"] != team["gp"]:
            continue
        chances = unit_chances(load(folder / f"team_floor_{season}", f'{team["id"]}.json'))
        for row in by_team[team["id"]]:
            line, c = lines[(team["id"], row["id"])], chances.get(int(row["id"]), defaultdict(float))
            expect = {
                "astPct": (line["ast"], c["fgm"] - line["fgm"]), "orbPct": (line["oreb"], c["orb"]),
                "drbPct": (line["dreb"], c["drb"]), "trbPct": (line["oreb"] + line["dreb"], c["orb"] + c["drb"]),
                "stlPct": (line["stl"], c["def"]), "blkPct": (line["blk"], c["twos"]),
                "tovPct": (line["tov"], line["fga"] + 0.44 * line["fta"] + line["tov"]),
            }
            for name, (count, base) in expect.items():
                recounted += 1
                want = 100 * count / base if base > 0 else None
                have = row[name]
                if (want is None) != (have is None) or (want is not None and abs(want - have) > POOL_RATE_SLACK):
                    off += 1
                    if off <= 5:
                        failures.append(f'pool: {row["name"]} ({team["abbrev"]}) {name} is {have}, his units give '
                                        f'{None if want is None else round(want, 2)}')
    if off > 5:
        failures.append(f"pool: {off} rates differ from the recount in all")

    # Iowa State's rates against the ones its own play-by-play records give.
    own = {str(p["PLAYER_ID"]): p for p in load(folder, f"team_data_{season}.json")["players"]}
    own_compared, own_gap = 0, 0.0
    for row in rows:
        exact = own.get(row["id"]) if teams[row["team"]]["group"] == "own" else None
        if exact is None or exact["MIN"] < OWN_RATE_MINUTES:
            continue
        for theirs, name in TEAM_RATES.items():
            if exact.get(theirs) is None or row[name] is None:
                continue
            gap = abs(100 * exact[theirs] - row[name])
            own_compared += 1
            own_gap = max(own_gap, gap)
            if gap > OWN_RATE_SLACK.get(name, OWN_RATE_DEFAULT):
                failures.append(f'pool: {row["name"]} {name} is {row[name]}, {config.TEAM_NAME}\'s own records '
                                f"give {round(100 * exact[theirs], 1)}")

    # Positions average 3 on every team, carry the right name, and the rating adds up to the team's:
    # its schedule-adjusted net rating plus the lead adjustment. The players whose rating is blank
    # count toward that total too, and the team's row says how much of it they hold.
    cuts, labels = pool["meta"]["positions"]["cuts"], pool["meta"]["positions"]["labels"]
    league_team = {team["id"]: team for team in league["teams"]}
    margins = average_margins(parsed)
    rating_gap, rated_teams = 0.0, 0
    for team in teams:
        squad = [row for row in by_team[team["id"]] if row["min"] > 0 and row["posNum"] is not None]
        minutes = sum(row["min"] for row in squad)
        if not minutes:
            continue
        mean = sum(row["posNum"] * row["min"] for row in squad) / minutes
        if abs(mean - 3) > POSITION_SLACK:
            failures.append(f'pool: {team["abbrev"]} positions average {mean:.2f} by minutes, not 3')
        for row in squad:
            if row["pos"] != labels[sum(1 for cut in cuts if row["posNum"] >= cut)]:
                failures.append(f'pool: {row["name"]} ({team["abbrev"]}) is at {row["posNum"]} and named {row["pos"]}')
        rated = [row for row in squad if row["bpm"] is not None]
        if any(row["bpm"] is not None and row["poss"] < pool["meta"]["minRatedPoss"] for row in by_team[team["id"]]):
            failures.append(f'pool: {team["abbrev"]} has a rating on a player under the possession floor')
        if team["adjNet"] != league_team[team["id"]].get("adjNet"):
            failures.append(f'pool: {team["abbrev"]} rating is {team["adjNet"]}, the league file says '
                            f'{league_team[team["id"]].get("adjNet")}')
        if team["adjNet"] is None or not rated:
            continue
        target = team["adjNet"] + LEAD_EFFECT * margins.get(str(team["id"]), 0.0) / 2
        total = sum(row["bpm"] * row["min"] for row in rated) / (minutes / 5) + team["bpmUnrated"]
        rated_teams += 1
        gap = max(abs(total - target), abs(team["bpmTotal"] - target))
        rating_gap = max(rating_gap, gap)
        if gap > POOL_SUM_SLACK:
            failures.append(f'pool: {team["abbrev"]} box plus-minus adds up to {total:+.2f} and its row says '
                            f'{team["bpmTotal"]:+.2f}; its rating with the lead adjustment is {target:+.2f}')
        for row in rated:
            if abs(row["bpm"] - row["obpm"] - row["dbpm"]) > 0.011:
                failures.append(f'pool: {row["name"]} ({team["abbrev"]}) offence and defence do not add up to his rating')

    # Percentiles: 0 to 100, blank under a floor, and averaging 50 over the players they are ranked among
    # (players level with each other share a place, so the mean is 50 however many are tied).
    floors = pool["meta"]["floors"]
    middles = defaultdict(list)
    for row, rank in zip(rows, ranks):
        for name, value in rank.items():
            floor = floors.get(name)
            under = floor is not None and row[floor["field"]] < floor["min"]
            if value is not None and (not 0 <= value <= 100 or under or row[name] is None):
                failures.append(f'pool: {row["name"]} has a {name} percentile of {value} it should not have')
            if value is not None and row["q"]:
                middles[(row["pos"], name)].append(value)
    worst_middle = 0.0
    for (position, name), values in middles.items():
        middle = sum(values) / len(values)
        worst_middle = max(worst_middle, abs(middle - 50))
        if abs(middle - 50) > MEAN_SLACK:
            failures.append(f"pool: {position} percentiles for {name} average {middle:.1f} over the "
                            f"{len(values)} players ranked, not 50")
    print(f"pool: {len(rows)} players in {len(teams)} teams; {recounted - off} of {recounted} rates equal a recount "
          f"from the team's units; {own_compared} {config.TEAM_NAME} rates within {own_gap:.2f} of its own records; "
          f"box plus-minus adds up to the team rating within {rating_gap:.2f} on {rated_teams} teams; "
          f"percentiles average within {worst_middle:.2f} of 50 at every position")
    return failures


def check_staff(folder: Path, season: str) -> list[str]:
    """The staff's own columns are optional. When the file is there it has to fit the pool it lies over."""
    path = folder / f"staff_columns_{season}.json"
    if not path.exists():
        print("staff columns: no file, so the board shows the public columns alone")
        return []
    staff = load(folder, path.name)
    pool = load(folder, f"portal_pool_{season}.json")
    rows = {row["id"]: row for row in (dict(zip(pool["fields"], line)) for line in pool["players"])}
    columns, values, ranks = staff["columns"], staff["players"], staff["pct"]
    failures = []
    if staff["season"] != pool["season"]:
        failures.append(f'staff columns: the file is for {staff["season"]} and the pool for {pool["season"]}')
    names = [column["id"] for column in columns]
    if (len(set(names)) != len(names) or sum(1 for column in columns if column["main"]) > 1
            or not all(re.fullmatch(r"staff_[a-z0-9_]+", name) and name not in pool["fields"] for name in names)):
        failures.append("staff columns: the column names must differ, start with staff_ and mark one main column at most")
    strangers = [player for player in values if player not in rows]
    if strangers or set(ranks) != set(values):
        failures.append(f"staff columns: {len(strangers)} rows are for players the pool does not hold, "
                        f"and {len(set(ranks) ^ set(values))} rows have numbers or percentiles but not both")
    if any(len(line) != len(columns) for line in list(values.values()) + list(ranks.values())):
        failures.append("staff columns: a row does not have one number for every column")
        return failures

    compared = off = 0
    for at, column in enumerate(columns):
        pools = defaultdict(list)
        for player, line in values.items():
            row = rows.get(player)
            if row and row["q"] and row["pos"] and line[at] is not None:
                pools[row["pos"]].append(line[at])
        for ranked in pools.values():
            ranked.sort()
        for player, line in values.items():
            row, have = rows.get(player), ranks.get(player, [None] * len(columns))[at]
            ranked = pools.get(row["pos"], []) if row else []
            want = None
            if line[at] is not None and len(ranked) >= 2:
                below = bisect.bisect_left(ranked, line[at])
                level = bisect.bisect_right(ranked, line[at]) - below
                place = 100 * (below + 0.5 * level) / len(ranked)
                want = int(round(100 - place if column.get("lowerIsBetter") else place))
            compared += 1
            off += have != want
    if off:
        failures.append(f"staff columns: {off} of {compared} percentiles differ from a recount. "
                        "Run python -m pipeline.staff_columns again: the pool has changed since the file was written")
    rotation = [row for row in rows.values() if row["q"]]
    covered = sum(1 for row in rotation if row["id"] in values)
    if staff["match"]["rotation"] != len(rotation) or staff["match"]["rotationWithValue"] != covered:
        failures.append(f'staff columns: the file says {staff["match"]["rotationWithValue"]} of {staff["match"]["rotation"]} '
                        f"rotation players have a number, a recount gives {covered} of {len(rotation)}")
    print(f"staff columns: {len(columns)} columns for {len(values)} pool players; {compared - off} of {compared} percentiles "
          f"equal a recount; {covered} of {len(rotation)} rotation players have a number")
    return failures


def check_careers(folder: Path, season: str) -> list[str]:
    """Earlier seasons of this season's pool players, held against the pools and game logs they come from."""
    if season != config.season_label(config.CURRENT_SEASON):
        return []       # the file belongs to the current season's pool
    earlier = sorted((path.stem.removeprefix("portal_pool_") for path in folder.glob("portal_pool_*.json")
                      if path.stem.removeprefix("portal_pool_") < season), reverse=True)
    path = folder / f"portal_careers_{season}.json"
    if not path.exists():
        if earlier:
            return [f"careers: {path.name} is missing though {', '.join(earlier)} is built. Run the pipeline."]
        print("careers: no earlier season is built, so there is no file")
        return []
    careers = load(folder, path.name)
    pool = load(folder, f"portal_pool_{season}.json")
    current = {str(line[pool["fields"].index("id")]) for line in pool["players"]}
    fields, pct_fields, seasons = careers["fields"], careers["pctFields"], careers["meta"]["seasons"]
    failures = []
    if careers["season"] != season or seasons != earlier:
        failures.append(f'careers: the file is for {careers["season"]} with {seasons}, the folder holds {season} with {earlier}')
        return failures
    if set(careers["players"]) - current or set(careers["pct"]) != set(careers["players"]):
        failures.append(f'careers: {len(set(careers["players"]) - current)} players are not in this season\'s pool, '
                        f'and {len(set(careers["pct"]) ^ set(careers["players"]))} have lines or percentiles but not both')

    expected = compared = off = per_game_off = 0
    for at, label in enumerate(seasons):
        past = load(folder, f"portal_pool_{label}.json")
        log = load(folder, f"league_games_{label}.json")
        where = {name: i for i, name in enumerate(log["playerFields"])}
        counts = defaultdict(lambda: defaultdict(int))
        for row in log["playerGames"]:
            mine = counts[str(log["players"][row[where["player"]]][0])]
            mine["g"] += 1
            for key in ("pts", "oreb", "dreb", "ast", "stl", "blk", "tov"):
                mine[key] += row[where[key]]
        for row, ranks in zip(past["players"], past["pct"]):
            before = dict(zip(past["fields"], row))
            player = str(before["id"])
            if player not in current:
                continue
            expected += 1
            lines = [(dict(zip(fields, line)), dict(zip(pct_fields, pct)))
                     for line, pct in zip(careers["players"].get(player, []), careers["pct"].get(player, []))]
            mine = next(((line, pct) for line, pct in lines if line["season"] == at), None)
            if mine is None:
                failures.append(f'careers: {before["name"]} is in the {label} pool and has no {label} line')
                continue
            line, pct = mine
            team, was = careers["teams"][line["team"]], past["teams"][before["team"]]
            if (team["season"], team["id"], team["group"], team["rank"]) != (label, was["id"], was["group"], was.get("rank")):
                failures.append(f'careers: {before["name"]} {label} names {team["name"]}, the pool has him at {was["name"]}')
            for name in fields:
                if name in before and name != "team":
                    compared += 1
                    off += line[name] != before[name]
            for name in pct_fields:
                compared += 1
                off += pct[name] != dict(zip(past["pctFields"], ranks)).get(name)
            c = counts.get(player)
            want = None if not c else {
                "ppg": round(c["pts"] / c["g"], 1), "rpg": round((c["oreb"] + c["dreb"]) / c["g"], 1),
                "apg": round(c["ast"] / c["g"], 1), "spg": round(c["stl"] / c["g"], 1),
                "bpg": round(c["blk"] / c["g"], 1), "topg": round(c["tov"] / c["g"], 1)}
            if want is None or c["g"] != before["gp"] or any(line[name] != value for name, value in want.items()):
                per_game_off += 1
    lines_held = sum(len(lines) for lines in careers["players"].values())
    newest_first = all([line[0] for line in lines] == sorted(line[0] for line in lines) for lines in careers["players"].values())
    if lines_held != expected or careers["meta"]["lines"] != lines_held or careers["meta"]["players"] != len(careers["players"]):
        failures.append(f'careers: {lines_held} lines held, {expected} expected from the earlier pools, '
                        f'{careers["meta"]["lines"]} lines and {careers["meta"]["players"]} players counted by the file')
    if not newest_first:
        failures.append("careers: a player's lines are not in order, newest season first")
    if off:
        failures.append(f"careers: {off} of {compared} numbers differ from the earlier pools")
    if per_game_off:
        failures.append(f"careers: {per_game_off} per-game lines differ from a recount of the game log")
    print(f'careers: {len(careers["players"])} of {len(current)} pool players have an earlier season ({", ".join(seasons)}); '
          f"{lines_held} lines, {compared - off} of {compared} numbers equal the earlier pools, "
          f"{expected - per_game_off} of {expected} per-game lines equal a recount of the game log")
    return failures


def check_host_limits(site: Path) -> list[str]:
    """The folder the host serves: how many files it holds and how large the largest is."""
    sizes = sorted(((path.stat().st_size, path) for path in site.rglob("*") if path.is_file()), reverse=True)
    failures = [f"host limits: {path.relative_to(site).as_posix()} is {size / 2**20:.1f} MiB, and the host takes "
                f"at most {HOST_MAX_FILE_BYTES // 2**20} MiB a file"
                for size, path in sizes if size > HOST_MAX_FILE_BYTES]
    if len(sizes) > HOST_MAX_FILES:
        failures.append(f"host limits: {site.name}/ holds {len(sizes):,} files, and the host takes at most {HOST_MAX_FILES:,}")
    if sizes:
        size, path = sizes[0]
        print(f"host limits: {len(sizes):,} files of {HOST_MAX_FILES:,} allowed; the largest is "
              f"{path.relative_to(site).as_posix()} at {size / 2**20:.1f} MiB of {HOST_MAX_FILE_BYTES // 2**20} allowed")
    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", type=Path, default=config.SITE_DATA, help="the site's data folder")
    parser.add_argument("--season", default=config.SEASON_LABEL,
                        help=f"the season to check ({config.SEASON_LABEL} when left out), or 'all' for it and every "
                             "earlier season that has a pool file")
    parser.add_argument("--detail", action="store_true", help="list every unit count next to the box score")
    args = parser.parse_args()

    seasons = [args.season]
    if args.season.strip().lower() == "all":
        earlier = sorted(path.stem.removeprefix("portal_pool_") for path in args.data.glob("portal_pool_*.json"))
        seasons = [config.SEASON_LABEL] + [label for label in reversed(earlier) if label < config.SEASON_LABEL]
    failures = []
    for season in seasons:
        if len(seasons) > 1:
            print(f"== {season}")
        parsed = read_log(args.data, season)
        found = [
            *check_splits(args.data, season),
            *check_units(args.data, season, parsed, args.detail),
            *check_game_log(args.data, season, parsed),
            *check_league(args.data, season, parsed),
            *check_zones(args.data, season),
            *check_rates(args.data, season),
            *check_pool(args.data, season, parsed),
            *check_staff(args.data, season),
            *check_careers(args.data, season),
        ]
        failures += [f"{season}: {line}" if len(seasons) > 1 else line for line in found]
    if len(seasons) > 1:
        print("== every season")
    failures += check_host_limits(args.data.parent)
    for line in failures:
        print("FAIL", line)
    if failures:
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
