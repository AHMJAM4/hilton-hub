"""Write the Division I files: league_lite_shots_<season>.json and one small file per team.

league_lite_shots has a profile of every Division I team: its record,
shooting, turnover and rebounding rates at both ends, shot zones at both ends,
a season line for every player and its most used lineups. The team page, the
player stats page, the opponent panel on the in-season page and the search box
read it.

team_floor_<season>/<team id>.json has what only the team page needs, for the
one team it is showing: every five-man unit the team has used, with what
happened while it was on the floor (so the page can work out any with-or-
without combination exactly), and the substitution pattern of its latest games.

Everything here counts games between two Division I teams only, the way
college ratings are usually kept, so a team's numbers are not padded by a
lower-division opponent. Box score numbers (shooting, rebounds, turnovers)
cover every one of those games. Lineup numbers (on-floor ratings, on/off,
lineups, rotations) cover the games whose rebuilt lineups hold up against the
box score; floor.py explains the test, and each team row says how many of its
games passed (``floorGames`` of ``gp``).

Percentages are written as numbers out of 100 with one decimal, the way the
pages print them. Possessions are counted from the play-by-play, and counting
stats per 100 possessions use the possessions a player was on the floor for.
Each of those fields carries the base in its name (``pts100``), so a page can
never print a number against the wrong label. They keep three decimals: the
pages print one and rank players on the rest. Rounded to a tenth, blocks put
more than two hundred rotation players level on one figure, and a percentile
taken from that sat as much as four points from the player's true rank.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import pandas as pd

from . import config, floor, league, ratings, season as season_mod, source, zones

PER = 100                # counting stats are shown per 100 possessions on the floor
RATE_DIGITS = 3          # decimals kept on those rates; see the note above
TOP_LINEUPS = 12         # most used combinations kept for each group size
ROTATION_GAMES = 5       # latest clean games whose substitution pattern is kept
MIN_OFF_FLOOR = 15       # possessions at each end without a player before his on/off is given
QUALIFIED_SHARE = 0.2    # share of his team's minutes a player needs to count in percentile pools
SIZES = {"duos": 2, "trios": 3, "quads": 4, "fiveman": 5}

# The team and player pages name two zones differently from the shot chart page.
LITE_ZONE = {"Top of Key Mid": "Center Mid-Range", "Top of Key 3": "Center / Top 3"}
LITE_ZONES = [LITE_ZONE.get(z, z) for z in zones.ZONES]

SHOT_COLUMNS = [
    "game_id", "team_id", "home_team_id", "away_team_id", "scoring_play", "points_attempted",
    "shot_distance", "coordinate_x_raw", "coordinate_y_raw", "shooter_player_id", "athlete_id_1", "is_assisted",
]
PLAYER_BOX = {
    "minutes": "min", "points": "pts", "rebounds": "reb", "offensive_rebounds": "oreb",
    "defensive_rebounds": "dreb", "assists": "ast", "turnovers": "tov", "steals": "stl", "blocks": "blk",
    "field_goals_made": "fgm", "field_goals_attempted": "fga", "three_point_field_goals_made": "fg3m",
    "three_point_field_goals_attempted": "fg3a", "free_throws_made": "ftm", "free_throws_attempted": "fta",
    "fouls": "pf",
}
PLAYER_COLUMNS = [
    "game_id", "team_id", "athlete_id", "athlete_display_name", "athlete_short_name", "athlete_jersey",
    "athlete_position_abbreviation", "athlete_headshot_href", "starter", "did_not_play", *PLAYER_BOX,
]


def pct(part, whole, digits: int = 1):
    """part as a percentage of whole, or None when there is nothing to divide by."""
    return round(100 * float(part) / float(whole), digits) if whole and whole > 0 else None


def per(amount, possessions):
    return round(PER * float(amount) / float(possessions), RATE_DIGITS) if possessions and possessions > 0 else None


def percentile(value, pool: list, higher_is_better: bool = True):
    """Where a team stands among the pool, 0 to 100, 100 being best."""
    if value is None or len(pool) < 2:
        return None
    worse = sum(1 for other in pool if (other < value if higher_is_better else other > value))
    return round(100 * worse / (len(pool) - 1))


# ---------------------------------------------------------------- team lines

def side_stats(row, mine: str, theirs: str) -> dict:
    """Shooting, turnover and rebounding rates for one side of a team's games.

    ``mine`` is the prefix of the side being described ("" for the team itself,
    "opp_" for its opponents) and ``theirs`` is the other side's prefix.
    """
    fga, fgm, fg3a, fg3m = (row[mine + k] for k in ("fga", "fgm", "fg3a", "fg3m"))
    fta, pts, tov, orb = (row[mine + k] for k in ("fta", "pts", "tov", "orb"))
    return {
        "gp": int(row["gp"]), "w": int(row["w"]), "l": int(row["gp"] - row["w"]),
        "fg2Pct": pct(fgm - fg3m, fga - fg3a), "fg3Pct": pct(fg3m, fg3a),
        "efg": pct(fgm + 0.5 * fg3m, fga), "tsPct": pct(pts, 2 * (fga + 0.44 * fta)),
        "threePar": pct(fg3a, fga), "ftr": pct(fta, fga),
        "tovPct": pct(tov, row[mine + "poss"]),
        "orebPct": pct(orb, orb + row[theirs + "drb"]),
        "rtg": round(100 * float(pts) / float(row[mine + "poss"]), 1),
    }


# Season counts a page needs as denominators for a player's steal, block and
# rebound rates: what the opponents shot, missed and had the ball for.
TEAM_TOTALS = {
    "poss": "poss", "oppPoss": "opp_poss", "fgm": "fgm", "fga": "fga", "fg3a": "fg3a", "orb": "orb", "drb": "drb",
    "oppFga": "opp_fga", "oppFg3a": "opp_fg3a", "oppOrb": "opp_orb", "oppDrb": "opp_drb",
}


def team_totals(row) -> dict:
    return {name: _trim(round(float(row[column]), 1)) for name, column in TEAM_TOTALS.items()}


def team_lines(games: pd.DataFrame) -> pd.DataFrame:
    """Season sums of every box score stat for each team, both sides."""
    stats = [*league.STATS, "poss"]
    columns = [*stats, *(f"opp_{name}" for name in stats), "game_poss"]
    sums = games.groupby("team_id")[columns].sum()
    sums["gp"] = games.groupby("team_id").size()
    sums["w"] = games.groupby("team_id")["team_winner"].sum().astype(int)
    return sums


# -------------------------------------------------------------- player lines

def player_lines(box: pd.DataFrame) -> pd.DataFrame:
    """Season sums for every player, one row per (team, athlete)."""
    box = box.rename(columns=PLAYER_BOX)
    stats = list(PLAYER_BOX.values())
    box[stats] = box[stats].apply(pd.to_numeric, errors="coerce").fillna(0)
    box = box.assign(
        team_id=box["team_id"].astype(int), athlete_id=box["athlete_id"].astype(int),
        played=~box["did_not_play"].fillna(True).astype(bool),
        started=box["starter"].fillna(False).astype(bool))
    box = box[box["played"]]
    keys = ["team_id", "athlete_id"]
    lines = box.groupby(keys)[stats].sum()
    lines["gp"] = box.groupby(keys).size()
    lines["gs"] = box.groupby(keys)["started"].sum().astype(int)
    last = box.groupby(keys).last()
    lines["name"] = last["athlete_display_name"]
    lines["short"] = last["athlete_short_name"].fillna(last["athlete_display_name"])
    lines["num"] = last["athlete_jersey"]
    lines["pos"] = last["athlete_position_abbreviation"]
    lines["photo"] = box.groupby(keys)["athlete_headshot_href"].agg(lambda urls: urls.notna().any())
    return lines


# --------------------------------------------------------------------- shots

def shot_tables(shots: pd.DataFrame) -> dict:
    """Makes and attempts by zone for teams (both ends) and players, and assisted shares."""
    shots = shots.dropna(subset=["team_id"])
    team = shots["team_id"].astype(int)
    home, away = shots["home_team_id"].astype(int), shots["away_team_id"].astype(int)
    shots = shots.assign(
        team_id=team, opp_id=home.where(team != home, away),
        shooter=shots["shooter_player_id"].fillna(shots["athlete_id_1"]).fillna(0).astype(int))

    spots = zones.located(shots)
    spots = spots.assign(zone=spots["zone"].replace(LITE_ZONE))

    def nested(keys: list) -> dict:
        table = spots.groupby([*keys, "zone"])["made"].agg(["sum", "count"])
        out: dict = defaultdict(dict)
        for index, made, attempts in zip(table.index, table["sum"], table["count"]):
            *owner, zone = index
            out[owner[0] if len(owner) == 1 else tuple(owner)][zone] = [int(made), int(attempts)]
        return out

    league_table = spots.groupby("zone")["made"].agg(["sum", "count"])
    made = shots[shots["scoring_play"].fillna(False).astype(bool)]
    made = made.assign(
        three=made["points_attempted"] == 3,
        assisted=made["is_assisted"].fillna(False).astype(bool))
    made = made.assign(
        two_assisted=made["assisted"] & ~made["three"], three_assisted=made["assisted"] & made["three"],
        unassisted_points=(~made["assisted"]) * made["three"].map({True: 3, False: 2}))
    assisted = made.groupby(["team_id", "shooter"]).agg(
        fgm=("assisted", "size"), astd=("assisted", "sum"), fg3m=("three", "sum"),
        fg2_astd=("two_assisted", "sum"), fg3_astd=("three_assisted", "sum"),
        unast_pts=("unassisted_points", "sum"))
    return {
        "team": nested(["team_id"]), "defense": nested(["opp_id"]), "player": nested(["team_id", "shooter"]),
        "league": {z: [int(league_table.loc[z, "sum"]), int(league_table.loc[z, "count"])]
                   for z in LITE_ZONES if z in league_table.index},
        "assisted": assisted,
    }


def rim_share(zone_counts: dict):
    attempts = sum(pair[1] for pair in zone_counts.values())
    return pct(zone_counts.get("Restricted Area", [0, 0])[1], attempts)


# ----------------------------------------------------------- lineups, floors

def rating(points, possessions):
    return round(100 * points / possessions, 1) if possessions else None


def lineup_rows(team_floor: floor.TeamFloor, short: dict, minutes: dict) -> dict:
    """The most used duos, trios, quads and five-man units, by possessions."""
    out = {}
    for key, size in SIZES.items():
        groups: dict = defaultdict(lambda: [0, 0, 0, 0, 0.0])
        for five, tally in team_floor.lineups.items():
            for combo in combinations(five, size):
                group = groups[combo]
                for i, amount in enumerate(tally):
                    group[i] += amount
        both_ends = [(combo, t) for combo, t in groups.items() if t[0] and t[1]]
        both_ends.sort(key=lambda item: (-item[1][0], -item[1][4], item[0]))
        rows = []
        for combo, (off_poss, def_poss, pts_for, pts_against, seconds) in both_ends[:TOP_LINEUPS]:
            rows.append({
                "players": " - ".join(short.get(a, str(a)) for a in sorted(combo, key=lambda a: (-minutes.get(a, 0), a))),
                "min": round(seconds / 60, 1), "poss": off_poss,
                "ortg": rating(pts_for, off_poss), "drtg": rating(pts_against, def_poss),
                "netRtg": round(100 * pts_for / off_poss - 100 * pts_against / def_poss, 1),
            })
        out[key] = rows
    return out


def _trim(number: float):
    return int(number) if float(number).is_integer() else number


# The columns of a unit row in a team's floor file, after the five player
# positions. Everything after ptsAgainst is floor.UNIT_COUNTS, in that order.
UNIT_FIELDS = ["sec", "offPoss", "defPoss", "ptsFor", "ptsAgainst",
               "fga", "fta", "tov", "orb", "drb", "fg3a", "fg3m",
               "oppFga", "oppFta", "oppTov", "oppOrb", "oppDrb", "oppFg3a", "oppFg3m",
               "fgm", "oppFgm"]
assert len(UNIT_FIELDS) == 5 + len(floor.UNIT_COUNTS)


def unit_rows(team_floor: floor.TeamFloor, lines: pd.DataFrame) -> dict:
    """Every five-man unit a team has used in its clean games, most used first.

    ``players`` lists everyone who appears in a unit; a unit row starts with
    five positions in that list and continues with UNIT_FIELDS.
    """
    names = lines["name"].to_dict()
    minutes = lines["min"].to_dict()
    athletes = sorted({a for five in team_floor.lineups for a in five}, key=lambda a: (-minutes.get(a, 0), a))
    position = {athlete: i for i, athlete in enumerate(athletes)}
    units = []
    for five, (off_poss, def_poss, pts_for, pts_against, seconds) in team_floor.lineups.items():
        if not off_poss and not def_poss:
            continue
        units.append([*sorted(position[a] for a in five), int(round(seconds)), off_poss, def_poss, pts_for,
                      pts_against, *team_floor.lineup_counts[five]])
    units.sort(key=lambda unit: (-(unit[6] + unit[7]), unit[:5]))
    return {
        "players": [{"id": str(a), "name": names.get(a, str(a))} for a in athletes],
        "unitFields": UNIT_FIELDS,
        "units": units,
    }


def rotation_rows(team_floor: floor.TeamFloor, meta: dict, short: dict) -> list:
    """Player stints in the team's latest clean games, newest game first.

    Each game lists its players as [name, [minute in, minute out, plus-minus, ...]],
    three numbers for every stretch the player stayed on the floor.
    """
    games = sorted((gid for gid in team_floor.stints if gid in meta), key=lambda gid: meta[gid]["when"], reverse=True)
    out = []
    for gid in games[:ROTATION_GAMES]:
        by_player: dict = defaultdict(list)
        for athlete, t_in, t_out, plus_minus in team_floor.stints[gid]:
            by_player[athlete].append((t_in, t_out, plus_minus))

        def order(item):                     # starters first, by minutes; then the bench as it came in
            athlete, spells = item
            first = min(spell[0] for spell in spells)
            played = sum(spell[1] - spell[0] for spell in spells)
            return (0, -played, athlete) if first == 0 else (1, first, athlete)

        players = [[short.get(athlete, str(athlete)), [_trim(n) for spell in sorted(spells) for n in spell]]
                   for athlete, spells in sorted(by_player.items(), key=order)]
        out.append({"gid": str(gid), "date": meta[gid]["date"], "matchup": meta[gid]["matchup"],
                    "wl": meta[gid]["wl"], "players": players})
    return out


def roster_rows(team_id: int, abbr: str, lines: pd.DataFrame, team_floor: floor.TeamFloor | None,
                assisted: pd.DataFrame) -> list:
    """A season line for every player who has played, most minutes first."""
    team_minutes = float(lines["min"].sum())
    totals = team_floor.totals if team_floor else [0, 0, 0, 0, 0.0]
    rows = []
    for athlete, r in lines.sort_values("min", ascending=False).iterrows():
        athlete = int(athlete)
        on = team_floor.players.get(athlete) if team_floor else None
        on = on or [0, 0, 0, 0, 0.0]
        estimated = team_floor.estimated_poss.get(athlete, 0.0) if team_floor else 0.0
        poss = on[0] + estimated
        fga, fgm, fg3a, fg3m, fta, ftm = (float(r[k]) for k in ("fga", "fgm", "fg3a", "fg3m", "fta", "ftm"))
        row = {
            "id": str(athlete), "name": r["name"], "team": abbr,
            "pos": r["pos"] if isinstance(r["pos"], str) and r["pos"] != "NA" else None,
            "num": str(r["num"]) if pd.notna(r["num"]) else None,
            "photo": 1 if r["photo"] else 0,
            "gp": int(r["gp"]), "gs": int(r["gs"]), "min": int(r["min"]),
            "mpg": round(float(r["min"]) / r["gp"], 1) if r["gp"] else 0.0,
            "q": 1 if team_minutes and r["min"] >= QUALIFIED_SHARE * team_minutes / 5 else 0,
            **{k: int(r[k]) for k in ("pts", "reb", "oreb", "dreb", "ast", "tov", "stl", "blk", "pf",
                                      "fgm", "fga", "fg3m", "fg3a", "ftm", "fta")},
            "poss": int(round(poss)),
            **{f"{k}{PER}": per(r[k], poss)
               for k in ("pts", "reb", "oreb", "dreb", "ast", "tov", "stl", "blk")},
            "fg2Pct": pct(fgm - fg3m, fga - fg3a), "fg3Pct": pct(fg3m, fg3a), "ftPct": pct(ftm, fta),
            "tsPct": pct(r["pts"], 2 * (fga + 0.44 * fta)),
            "threePar": pct(fg3a, fga), "ftr": pct(fta, fga),
            "usg": pct(fga + 0.44 * fta + float(r["tov"]), poss),
        }
        if on[0] and on[1]:
            # Net and on/off are rounded from the exact values, as the pages do when
            # they work these out themselves, so they can sit 0.1 off the rounded parts.
            net = 100 * on[2] / on[0] - 100 * on[3] / on[1]
            row.update(ortg=rating(on[2], on[0]), drtg=rating(on[3], on[1]), netRtg=round(net, 1))
            off_poss, def_poss = totals[0] - on[0], totals[1] - on[1]
            if off_poss >= MIN_OFF_FLOOR and def_poss >= MIN_OFF_FLOOR:
                without = 100 * (totals[2] - on[2]) / off_poss - 100 * (totals[3] - on[3]) / def_poss
                row["onOff"] = round(net - without, 1)
        if (team_id, athlete) in assisted.index:
            a = assisted.loc[(team_id, athlete)]
            made, made3 = int(a["fgm"]), int(a["fg3m"])
            row.update(
                astdPct=pct(a["astd"], made), unastdPct=pct(made - a["astd"], made),
                fg2AstdPct=pct(a["fg2_astd"], made - made3), fg3AstdPct=pct(a["fg3_astd"], made3))
            row[f"unastPts{PER}"] = per(a["unast_pts"], poss)
        rows.append({k: v for k, v in row.items() if v is not None})
    return rows


# --------------------------------------------------------------------- build

def team_rating(rated: pd.DataFrame, team_id: int) -> dict:
    """A team's schedule-adjusted ratings, its rank and its tier as an opponent (ratings.py)."""
    if team_id not in rated.index:
        return {}
    row = rated.loc[team_id]
    return {"adjOff": round(float(row["adj_off"]), 1), "adjDef": round(float(row["adj_def"]), 1),
            "adjNet": round(float(row["adj_net"]), 1), "rank": int(row["rank"]), "tier": row["tier"]}


def game_meta(games: pd.DataFrame, directory: pd.DataFrame) -> dict:
    """{team_id: {game_id: date, matchup and result}} for the rotation cards."""
    abbr = directory["abbr"].to_dict()
    meta: dict = defaultdict(dict)
    for g in games.itertuples(index=False):
        day = datetime.strptime(str(g.game_date)[:10], "%Y-%m-%d")
        where = "@" if g.loc == "Away" else "vs"
        meta[int(g.team_id)][int(g.game_id)] = {
            "when": str(g.game_date), "date": f"{day:%b} {day.day}",
            "matchup": f"{abbr.get(g.team_id, '')} {where} {abbr.get(g.opponent_team_id, '')}",
            "wl": f"{'W' if g.pts > g.opp_pts else 'L'} {int(g.pts)}-{int(g.opp_pts)}",
        }
    return meta


def build(raw_dir: Path = config.RAW_DIR, out_dir: Path = config.SITE_DATA,
          season: season_mod.Season | None = None) -> dict:
    season = season or season_mod.load(raw_dir)
    directory, games, floors, game_ids = season.directory, season.games, season.floors, season.game_ids

    box = source.read("player_box", raw_dir, columns=PLAYER_COLUMNS, filters=[("game_id", "in", game_ids)])
    players = player_lines(box)
    shots = source.plays(raw_dir, columns=SHOT_COLUMNS, game_ids=game_ids, field_goals=True)
    shot = shot_tables(shots)
    sums = team_lines(games)
    meta = game_meta(games, directory)

    floor_dir = out_dir / f"team_floor_{config.SEASON_LABEL}"
    floor_dir.mkdir(parents=True, exist_ok=True)
    team_rows, zone_players, floor_files = [], [], set()
    for team_id, info in directory.iterrows():
        if team_id not in sums.index:
            continue                                  # no game against a Division I team yet
        total = sums.loc[team_id]
        offense, defense = side_stats(total, "", "opp_"), side_stats(total, "opp_", "")
        team_floor = floors.get(team_id)
        lines = players.loc[team_id] if team_id in players.index.get_level_values(0) else players.iloc[0:0]
        short = lines["short"].to_dict()
        minutes = lines["min"].to_dict()
        team_zones = shot["team"].get(team_id, {})
        offense["drebPct"] = round(100 - defense["orebPct"], 1) if defense["orebPct"] is not None else None
        offense["rimFreq"] = rim_share(team_zones)
        defense["rimFreq"] = rim_share(shot["defense"].get(team_id, {}))
        if team_floor:
            # No timestamp inside: the file only changes on a day the team's numbers do.
            floor_file = {
                "season": config.SEASON_LABEL, "id": str(team_id), "abbrev": info["abbr"],
                "gp": offense["gp"], "floorGames": team_floor.clean_games,
                **unit_rows(team_floor, lines),
                "rotations": rotation_rows(team_floor, meta.get(team_id, {}), short),
            }
            (floor_dir / f"{team_id}.json").write_text(
                json.dumps(floor_file, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            floor_files.add(f"{team_id}.json")
        team_rows.append({
            "id": str(team_id), "abbrev": info["abbr"], "name": info["name"], "conf": info["conf"],
            "zones": {z: team_zones[z] for z in LITE_ZONES if z in team_zones},
            "defZones": {z: shot["defense"][team_id][z] for z in LITE_ZONES if z in shot["defense"].get(team_id, {})},
            "offStats": offense, "defStats": defense, "totals": team_totals(total),
            "netRtg": round(100 * float(total["pts"]) / float(total["poss"])
                            - 100 * float(total["opp_pts"]) / float(total["opp_poss"]), 1),
            "pace": round(float(total["game_poss"]) / float(total["gp"]), 1),
            **team_rating(season.ratings, team_id),
            "gp": offense["gp"],
            "floorGames": team_floor.clean_games if team_floor else 0,
            "rosterStats": roster_rows(team_id, info["abbr"], lines, team_floor, shot["assisted"]),
            "lineups": lineup_rows(team_floor, short, minutes) if team_floor else {key: [] for key in SIZES},
        })
        for athlete, name in lines["name"].items():
            player_zones = shot["player"].get((team_id, int(athlete)))
            if player_zones:
                zone_players.append({"id": str(int(athlete)), "name": name, "team": info["name"],
                                     "abbrev": info["abbr"],
                                     "zones": {z: player_zones[z] for z in LITE_ZONES if z in player_zones}})

    # Where each team stands in Division I on the three rates the team page calls out.
    pools = {
        "tov": [t["offStats"]["tovPct"] for t in team_rows if t["offStats"]["tovPct"] is not None],
        "three": [t["offStats"]["threePar"] for t in team_rows if t["offStats"]["threePar"] is not None],
        "forced": [t["defStats"]["tovPct"] for t in team_rows if t["defStats"]["tovPct"] is not None],
    }
    for t in team_rows:
        t["offStats"]["tovPctile"] = percentile(t["offStats"]["tovPct"], pools["tov"], higher_is_better=False)
        t["offStats"]["threeParPctile"] = percentile(t["offStats"]["threePar"], pools["three"])
        t["defStats"]["forcedTovPctile"] = percentile(t["defStats"]["tovPct"], pools["forced"])

    team_games = season.team_games
    stamp = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": config.source_note("ESPN play-by-play and box scores via hoopR",
                                     "NCAA play-by-play and ESPN box scores via hoopR"),
        "scope": "Games between two Division I teams",
    }
    payload = {
        "season": config.SEASON_LABEL,
        "meta": {
            **stamp,
            "teams": len(team_rows), "games": len(game_ids),
            "teamGames": len(team_games), "cleanTeamGames": sum(1 for g in team_games if g.clean),
            "per": PER, "qualifiedShare": QUALIFIED_SHARE,
            "tiers": ratings.tier_table(),
        },
        "leagueZones": shot["league"],
        "teams": team_rows,
        "players": zone_players,
    }
    path = out_dir / f"league_lite_shots_{config.SEASON_LABEL}.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    for stale in floor_dir.glob("*.json"):          # a team that dropped out of the feed
        if stale.name not in floor_files:
            stale.unlink()
    return {"path": str(path), "floor_dir": str(floor_dir), "floor_files": len(floor_files), "payload": payload,
            "season": season}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the hoopR files")
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="folder to write the page file into")
    args = parser.parse_args()
    result = build(args.raw, args.out)
    meta = result["payload"]["meta"]
    print(f'{meta["teams"]} teams, {meta["games"]} games, '
          f'{meta["cleanTeamGames"]} of {meta["teamGames"]} team-games with clean lineups')
    print("wrote", result["path"])
    print("wrote", result["floor_files"], "team files in", result["floor_dir"])


if __name__ == "__main__":
    main()
