"""Division I numbers to compare Iowa State with.

The game recap places one Iowa State game against the field: "a 41% effective
field goal game is a 15th percentile shooting night". That needs the mean and
the spread of each rate over single team-games across Division I. The on/off
tool compares a lineup's numbers with the Division I average. Both are
measured this season, from the same feed the rest of the pipeline reads, and
both count only games between two Division I teams (see teams.py), so a
blowout of a lower-division opponent does not move the baseline.

Possessions are counted from the play-by-play (possessions.py), the same count
the Iowa State pages use, so a rate here and a rate there mean the same thing.
The box score estimate is only the fallback for a game with no play-by-play.
"""
from __future__ import annotations

import pandas as pd

# A game needs this many field goal attempts for its rim share to count.
MIN_SHOTS = 30
RIM_FEET = 4
# Share of free throw attempts that end a possession, for the box score
# estimate. 0.44 is the usual figure; this season's counted possessions put it at 0.43.
FREE_THROW_WEIGHT = 0.44

BOX_COLUMNS = {
    "field_goals_attempted": "fga", "field_goals_made": "fgm",
    "three_point_field_goals_attempted": "fg3a", "three_point_field_goals_made": "fg3m",
    "free_throws_attempted": "fta", "free_throws_made": "ftm",
    "offensive_rebounds": "orb", "defensive_rebounds": "drb", "total_turnovers": "tov",
    "assists": "ast", "steals": "stl", "blocks": "blk", "fouls": "pf", "team_score": "pts",
}
STATS = list(BOX_COLUMNS.values())


def _summary(values: pd.Series) -> dict:
    values = values.dropna()
    return {"mean": round(float(values.mean()), 4), "sd": round(float(values.std()), 4)}


def division_one_games(team_box: pd.DataFrame, division_one: set) -> pd.DataFrame:
    """One row per team-game between two Division I teams.

    Each row has the team's box score totals, the opponent's as ``opp_<stat>``,
    ``poss`` (the team's own possessions, estimated from the box score until
    with_counted_possessions replaces them) and ``game_poss`` (the mean of the
    two teams' possessions, used for points per 100 possessions).
    """
    keep = ["game_id", "game_date", "team_id", "opponent_team_id", "team_home_away", "team_winner", *BOX_COLUMNS]
    box = team_box[keep].rename(columns=BOX_COLUMNS).copy()
    box[STATS] = box[STATS].apply(pd.to_numeric, errors="coerce")
    box = box.dropna(subset=STATS)
    box = box[box["fga"] > 0]
    box = box.assign(team_id=box["team_id"].astype(int), opponent_team_id=box["opponent_team_id"].astype(int))
    box = box[box["team_id"].isin(division_one) & box["opponent_team_id"].isin(division_one)]
    box["poss"] = box["fga"] - box["orb"] + box["tov"] + FREE_THROW_WEIGHT * box["fta"]

    other = box[["game_id", "team_id", *STATS, "poss"]].rename(
        columns={"team_id": "opponent_team_id", **{name: f"opp_{name}" for name in [*STATS, "poss"]}})
    box = box.merge(other, on=["game_id", "opponent_team_id"], how="inner")
    box["game_poss"] = (box["poss"] + box["opp_poss"]) / 2
    return box


def with_counted_possessions(games: pd.DataFrame, counted: pd.DataFrame) -> pd.DataFrame:
    """Swap the box score estimate for the possessions counted in the play-by-play.

    ``counted`` has game_id, team_id and counted (that team's possessions in
    that game). A team-game missing from it keeps its estimate.
    """
    games = games.merge(counted, on=["game_id", "team_id"], how="left")
    games = games.merge(counted.rename(columns={"team_id": "opponent_team_id", "counted": "opp_counted"}),
                        on=["game_id", "opponent_team_id"], how="left")
    games["poss"] = games["counted"].fillna(games["poss"])
    games["opp_poss"] = games["opp_counted"].fillna(games["opp_poss"])
    games["game_poss"] = (games["poss"] + games["opp_poss"]) / 2
    return games.drop(columns=["opp_counted"])


def league_averages(games: pd.DataFrame) -> dict:
    """Division I averages, pooled over every team-game, in the pages' field names."""
    total = games[[*STATS, "opp_drb", "poss"]].sum()
    rating = 100 * total["pts"] / total["poss"]
    orb = total["orb"] / (total["orb"] + total["opp_drb"])
    averages = {
        "OFF_RATING": rating, "DEF_RATING": rating, "NET_RATING": 0.0,
        "PACE": total["poss"] / len(games),
        "EFG_PCT": (total["fgm"] + 0.5 * total["fg3m"]) / total["fga"],
        "TS_PCT": total["pts"] / (2 * (total["fga"] + 0.44 * total["fta"])),
        "TM_TOV_PCT": total["tov"] / total["poss"],
        "OREB_PCT": orb, "DREB_PCT": 1 - orb,
        "FTA_RATE": total["fta"] / total["fga"],
        "FG3A_RATE": total["fg3a"] / total["fga"],
        "FG3_PCT": total["fg3m"] / total["fg3a"],
    }
    return {name: round(float(value), 4) for name, value in averages.items()}


def game_norms(games: pd.DataFrame, shots: pd.DataFrame | None = None) -> dict:
    """Mean and standard deviation of single-game team rates across Division I.

    ``shots`` is every field goal attempt in those games with ``game_id``,
    ``team_id`` and ``shot_distance``; it adds the rim share.
    """
    rates = {
        "efg": (games["fgm"] + 0.5 * games["fg3m"]) / games["fga"],
        "tov": games["tov"] / games["poss"],
        "orb": games["orb"] / (games["orb"] + games["opp_drb"]),
        "ftr": games["fta"] / games["fga"],
        "fg3": (games["fg3m"] / games["fg3a"]).where(games["fg3a"] > 0),
        "fg3r": games["fg3a"] / games["fga"],
    }
    norms = {"teamGames": int(len(games)), "teams": int(games["team_id"].nunique())}
    norms.update({name: _summary(values) for name, values in rates.items()})

    if shots is not None and len(shots):
        located = shots.dropna(subset=["team_id", "shot_distance"])
        at_rim = located["shot_distance"].round() <= RIM_FEET
        by_game = at_rim.groupby([located["game_id"], located["team_id"]]).agg(["mean", "size"])
        norms["rim"] = _summary(by_game.loc[by_game["size"] >= MIN_SHOTS, "mean"])
    return norms
