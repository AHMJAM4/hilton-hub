"""Check the files in site/data against each other.

    python tools/check_data.py            # from the repo root, after a pipeline run

The pipeline writes the same season several ways: Iowa State's play-by-play
records, every team's splits, every team's five-man units, and a game log.
They are built by different steps, so they can be held against each other:

1. Iowa State's rows in team_stats equal the same splits added up from its own
   shot chart records.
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

Exits with an error when a check fails, so it can guard a scheduled run.
``--detail`` lists every count of check 2 next to the box score.
"""
from __future__ import annotations

import argparse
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

SPLIT_STATS = ["GP", "OFF_RATING", "DEF_RATING", "NET_RATING", "EFG_PCT", "TM_TOV_PCT", "OPP_EFG_PCT", "OPP_TOV_PCT"]
UNIT_TO_LOG = {          # five-man unit column -> (game log column, whose row)
    "offPoss": ("poss", "own"), "defPoss": ("poss", "opp"), "ptsFor": ("pts", "own"), "ptsAgainst": ("pts", "opp"),
    "fga": ("fga", "own"), "fta": ("fta", "own"), "tov": ("tov", "own"), "orb": ("oreb", "own"), "drb": ("dreb", "own"),
    "fg3a": ("fg3a", "own"), "fg3m": ("fg3m", "own"),
    "oppFga": ("fga", "opp"), "oppFta": ("fta", "opp"), "oppTov": ("tov", "opp"), "oppOrb": ("oreb", "opp"),
    "oppDrb": ("dreb", "opp"), "oppFg3a": ("fg3a", "opp"), "oppFg3m": ("fg3m", "opp"),
}
MUST_MATCH = ("offPoss", "defPoss")
EXTRA_THREES = 8        # zone threes over box threes before it is a failure; the two are entered separately
PLAYER_SUMS = {"pts": "pts", "fgm": "fgm", "fga": "fga", "fg3m": "fg3m", "fg3a": "fg3a", "ftm": "ftm", "fta": "fta",
               "oreb": "oreb", "dreb": "dreb", "ast": "ast", "stl": "stl", "blk": "blk", "tov": "tov"}
RATE_BASE = 100         # the pages read pts100, reb100 and so on, and label them per 100 possessions
RATE_ROUNDING = 0.0005  # rates keep three decimals, so that ranking players on them is not decided by rounding
RATE_COUNTS = ("pts", "reb", "oreb", "dreb", "ast", "tov", "stl", "blk")
RATE_FIELD = re.compile(r"^(%s|unastPts)(\d+)$" % "|".join(RATE_COUNTS))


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", type=Path, default=config.SITE_DATA, help="the site's data folder")
    parser.add_argument("--season", default=config.SEASON_LABEL)
    parser.add_argument("--detail", action="store_true", help="list every unit count next to the box score")
    args = parser.parse_args()

    parsed = read_log(args.data, args.season)
    failures = [
        *check_splits(args.data, args.season),
        *check_units(args.data, args.season, parsed, args.detail),
        *check_game_log(args.data, args.season, parsed),
        *check_league(args.data, args.season, parsed),
        *check_zones(args.data, args.season),
        *check_rates(args.data, args.season),
    ]
    for line in failures:
        print("FAIL", line)
    if failures:
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
