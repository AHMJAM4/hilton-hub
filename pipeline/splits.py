"""Team totals by half and by leverage, counted from the play-by-play.

A box score covers a whole game. To split a season into first and second
halves, or to leave garbage time out, the same totals have to be counted from
the play-by-play. One row here is one team's side of one part of a game: a
half (or overtime) crossed with competitive or garbage time, with the
opponent's totals alongside as ``opp_<stat>``.

Possessions and points come from the shared possession rule (a possession's
leverage is that of its last play); shots, free throws, turnovers and rebounds
are counted row by row. That is how the Iowa State records are tagged too, so
a split built from this table and one built in a page from Iowa State's
records agree.
"""
from __future__ import annotations

import pandas as pd

from .floor import OVERTIME

COUNTS = ["fga", "fgm", "fg3a", "fg3m", "fta", "ftm", "tov", "orb", "drb"]
TOTALS = ["poss", "pts", *COUNTS]
KEYS = ["game_id", "team_id", "half", "competitive"]


def play_counts(plays: pd.DataFrame) -> pd.DataFrame:
    """Shots, free throws, turnovers and rebounds for each team in each part of each game."""
    rows = plays.dropna(subset=["team_id"])
    kind = rows["type_text"]
    shot = rows["is_field_goal"].eq(True)
    made = rows["scoring_play"].eq(True)
    three = rows["points_attempted"].eq(3)
    free = kind.eq("MadeFreeThrow")             # ESPN files every free throw, made or missed, under this type
    counts = pd.DataFrame({
        "game_id": rows["game_id"].astype(int),
        "team_id": rows["team_id"].astype(int),
        "half": rows["period_number"].clip(upper=OVERTIME).astype(int),
        "competitive": ~rows["is_garbage_time"].eq(True),
        "fga": shot, "fgm": shot & made, "fg3a": shot & three, "fg3m": shot & three & made,
        "fta": free, "ftm": free & made,
        "tov": rows["is_turnover"].eq(True),
        "orb": kind.eq("Offensive Rebound"), "drb": kind.eq("Defensive Rebound"),
    })
    return counts.groupby(KEYS, as_index=False)[COUNTS].sum()


def possession_counts(floors: dict) -> pd.DataFrame:
    """Possessions and points for each team in each part of each game, from the lineup pass."""
    rows = [(g.game_id, team_id, half, competitive, tally[0], tally[2])
            for team_id, team_floor in floors.items() for g in team_floor.games
            for (half, competitive), tally in g.parts.items()]
    return pd.DataFrame(rows, columns=[*KEYS, "poss", "pts"])


def game_parts(plays: pd.DataFrame, floors: dict, games: pd.DataFrame) -> pd.DataFrame:
    """One row per team per part of each game, with the opponent's totals as ``opp_<stat>``.

    ``games`` supplies the two sides of every game (team_id, opponent_team_id)
    and the columns carried onto each row: loc and game_date.
    """
    counted = possession_counts(floors).merge(play_counts(plays), on=KEYS, how="outer")
    sides = games[["game_id", "team_id", "opponent_team_id", "loc", "game_date"]]
    sides = sides.assign(game_id=sides["game_id"].astype(int))
    # Give both teams a row for every part that either of them has.
    parts = counted[["game_id", "half", "competitive"]].drop_duplicates().merge(sides, on="game_id")
    parts = parts.merge(counted, on=KEYS, how="left")
    parts[TOTALS] = parts[TOTALS].fillna(0).astype(int)
    other = parts[[*KEYS, *TOTALS]].rename(
        columns={"team_id": "opponent_team_id", **{name: f"opp_{name}" for name in TOTALS}})
    return parts.merge(other, on=["game_id", "opponent_team_id", "half", "competitive"], how="left")
