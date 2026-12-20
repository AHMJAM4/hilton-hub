"""Division I numbers to compare Iowa State with.

The game recap places one Iowa State game against the field: "a 41% effective
field goal game is a 15th percentile shooting night". That needs the mean and
the spread of each rate over single team-games across Division I. The on/off
tool compares a lineup's numbers with the Division I average. Both are
measured this season, from the same feed the rest of the pipeline reads.
"""
from __future__ import annotations

import pandas as pd

# A team with fewer games than this in the feed is taken to be outside
# Division I (an NAIA or Division II opponent), and its games are left out.
MIN_TEAM_GAMES = 6
# A game needs this many field goal attempts for its rim share to count.
MIN_SHOTS = 30
RIM_FEET = 4

BOX_COLUMNS = {
    "field_goals_attempted": "fga", "field_goals_made": "fgm",
    "three_point_field_goals_attempted": "fg3a", "three_point_field_goals_made": "fg3m",
    "free_throws_attempted": "fta", "offensive_rebounds": "orb",
    "defensive_rebounds": "drb", "total_turnovers": "tov", "team_score": "pts",
}


def _summary(values: pd.Series) -> dict:
    values = values.dropna()
    return {"mean": round(float(values.mean()), 4), "sd": round(float(values.std()), 4)}


def division_one_games(team_box: pd.DataFrame) -> pd.DataFrame:
    """One row per team-game between two Division I teams, with estimated possessions."""
    box = team_box[["game_id", "team_id", "opponent_team_id", *BOX_COLUMNS]].rename(columns=BOX_COLUMNS).copy()
    stats = list(BOX_COLUMNS.values())
    box[stats] = box[stats].apply(pd.to_numeric, errors="coerce")
    box = box.dropna(subset=stats)
    box = box[box["fga"] > 0]

    games_played = box["team_id"].value_counts()
    division_one = set(games_played[games_played >= MIN_TEAM_GAMES].index)
    box = box[box["team_id"].isin(division_one) & box["opponent_team_id"].isin(division_one)]

    opponent = box[["game_id", "team_id", "drb"]].rename(columns={"team_id": "opponent_team_id", "drb": "opp_drb"})
    box = box.merge(opponent, on=["game_id", "opponent_team_id"], how="inner")
    box["poss"] = box["fga"] - box["orb"] + box["tov"] + 0.475 * box["fta"]
    return box


def league_averages(team_box: pd.DataFrame) -> dict:
    """Division I averages, pooled over every team-game, in the pages' field names."""
    box = division_one_games(team_box)
    total = box[[*BOX_COLUMNS.values(), "opp_drb", "poss"]].sum()
    rating = 100 * total["pts"] / total["poss"]
    orb = total["orb"] / (total["orb"] + total["opp_drb"])
    averages = {
        "OFF_RATING": rating, "DEF_RATING": rating, "NET_RATING": 0.0,
        "PACE": total["poss"] / len(box),
        "EFG_PCT": (total["fgm"] + 0.5 * total["fg3m"]) / total["fga"],
        "TS_PCT": total["pts"] / (2 * (total["fga"] + 0.44 * total["fta"])),
        "TM_TOV_PCT": total["tov"] / total["poss"],
        "OREB_PCT": orb, "DREB_PCT": 1 - orb,
        "FTA_RATE": total["fta"] / total["fga"],
        "FG3A_RATE": total["fg3a"] / total["fga"],
        "FG3_PCT": total["fg3m"] / total["fg3a"],
    }
    return {name: round(float(value), 4) for name, value in averages.items()}


def game_norms(team_box: pd.DataFrame, shots: pd.DataFrame | None = None) -> dict:
    """Mean and standard deviation of single-game team rates across Division I.

    ``shots`` is every field goal attempt in the season's play-by-play with
    ``game_id``, ``team_id`` and ``shot_distance``; it adds the rim share.
    """
    box = division_one_games(team_box)
    division_one = set(box["team_id"])
    rates = {
        "efg": (box["fgm"] + 0.5 * box["fg3m"]) / box["fga"],
        "tov": box["tov"] / box["poss"],
        "orb": box["orb"] / (box["orb"] + box["opp_drb"]),
        "ftr": box["fta"] / box["fga"],
        "fg3": (box["fg3m"] / box["fg3a"]).where(box["fg3a"] > 0),
        "fg3r": box["fg3a"] / box["fga"],
    }
    norms = {"teamGames": int(len(box)), "teams": int(box["team_id"].nunique())}
    norms.update({name: _summary(values) for name, values in rates.items()})

    if shots is not None and len(shots):
        located = shots.dropna(subset=["team_id", "shot_distance"])
        located = located[located["team_id"].isin(division_one)]
        at_rim = located["shot_distance"].round() <= RIM_FEET
        by_game = at_rim.groupby([located["game_id"], located["team_id"]]).agg(["mean", "size"])
        norms["rim"] = _summary(by_game.loc[by_game["size"] >= MIN_SHOTS, "mean"])
    return norms
