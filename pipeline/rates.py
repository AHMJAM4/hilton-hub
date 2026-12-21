"""Assist, rebound, steal, block and turnover rates, counted from who was on the floor.

Each rate is a player's count over the chances that came while he was playing:

    AST%   assists over his teammates' made field goals
    ORB%   offensive rebounds over the offensive rebounds there were to get
           (his team's offensive rebounds plus the opponents' defensive ones)
    DRB%   the same at the other end
    TRB%   all rebounds over both
    STL%   steals over the opponents' possessions
    BLK%   blocks over the opponents' two-point attempts
    TOV%   turnovers over the plays he used (shots, 0.44 x free throws, turnovers)

Public sites estimate the chances from a player's share of his team's minutes.
Here they are counted: floor.py keeps what happened while each five-man unit
was on the floor, and a player's chances are the sum over the units he was in.
So a number here can sit a little off the same rate elsewhere.

A game whose rebuilt lineups do not hold up against the box score (about 2% of
team-games; floor.py explains the test) has no units. For that game alone the
chances are the team's box score totals shared out by minutes, the way the
public sites do it for every game.
"""
from __future__ import annotations

from collections import defaultdict

import pandas as pd

from . import floor

CHANCES = ["team_fgm", "orb_chances", "drb_chances", "def_poss", "opp_fg2a"]
_AT = {name: i for i, name in enumerate(floor.UNIT_COUNTS)}


def _empty() -> dict:
    return dict.fromkeys(CHANCES, 0.0)


def counted(team_floor: floor.TeamFloor) -> dict:
    """{athlete: chances} over the team's clean games, from its five-man units."""
    out: dict = defaultdict(_empty)
    for five, counts in team_floor.lineup_counts.items():
        made = counts[_AT["fgm"]]
        orb = counts[_AT["orb"]] + counts[_AT["opp_drb"]]
        drb = counts[_AT["drb"]] + counts[_AT["opp_orb"]]
        twos = counts[_AT["opp_fga"]] - counts[_AT["opp_fg3a"]]
        for athlete in five:
            chances = out[athlete]
            chances["team_fgm"] += made
            chances["orb_chances"] += orb
            chances["drb_chances"] += drb
            chances["opp_fg2a"] += twos
    for athlete, tally in team_floor.players.items():
        out[athlete]["def_poss"] += tally[1]
    return out


def estimated(team_id: int, team_floor: floor.TeamFloor, games: pd.DataFrame, minutes: pd.DataFrame) -> dict:
    """{athlete: chances} for the team's games that are not clean, shared out by box score minutes.

    games: the season's team-game rows (league.division_one_games), indexed by (game_id, team_id).
    minutes: player box rows indexed by (game_id, team_id) with athlete_id and minutes.
    """
    out: dict = defaultdict(_empty)
    for game in team_floor.games:
        key = (game.game_id, team_id)
        if game.clean or key not in games.index or key not in minutes.index:
            continue
        row = games.loc[key]
        played = minutes.loc[[key]]
        played = played[played["minutes"] > 0]
        team_minutes = float(played["minutes"].sum())
        if team_minutes <= 0:
            continue
        totals = {
            "team_fgm": float(row["fgm"]),
            "orb_chances": float(row["orb"] + row["opp_drb"]),
            "drb_chances": float(row["drb"] + row["opp_orb"]),
            "def_poss": float(row["opp_poss"]),
            "opp_fg2a": float(row["opp_fga"] - row["opp_fg3a"]),
        }
        for athlete, minutes_played in zip(played["athlete_id"], played["minutes"]):
            share = float(minutes_played) / (team_minutes / 5)
            chances = out[int(athlete)]
            for name, total in totals.items():
                chances[name] += total * share
    return out


# Two decimals are kept and the pages print one, so that players are not ranked on a
# rounded figure: to a tenth, hundreds of guards sit level on one block rate.
DIGITS = 2


def _pct(count, chances):
    return round(100 * float(count) / float(chances), DIGITS) if chances and chances > 0 else None


def player_rates(line, chances: dict | None) -> dict:
    """The seven rates for one season line (pts, fgm, fga, fta, ast, tov, oreb, dreb, stl, blk)."""
    chances = chances or _empty()
    used = float(line["fga"]) + 0.44 * float(line["fta"]) + float(line["tov"])
    return {
        "astPct": _pct(line["ast"], chances["team_fgm"] - float(line["fgm"])),
        "orbPct": _pct(line["oreb"], chances["orb_chances"]),
        "drbPct": _pct(line["dreb"], chances["drb_chances"]),
        "trbPct": _pct(float(line["oreb"]) + float(line["dreb"]), chances["orb_chances"] + chances["drb_chances"]),
        "stlPct": _pct(line["stl"], chances["def_poss"]),
        "blkPct": _pct(line["blk"], chances["opp_fg2a"]),
        "tovPct": _pct(line["tov"], used),
    }


def merged(*parts: dict) -> dict:
    """Add several {athlete: chances} tables together."""
    out: dict = defaultdict(_empty)
    for part in parts:
        for athlete, chances in part.items():
            for name, amount in chances.items():
                out[athlete][name] += amount
    return out
