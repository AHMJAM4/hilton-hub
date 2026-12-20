"""The season's Division I games, read and tracked once for every build step.

Several steps need the same things: the list of Division I teams, one row per
team-game between two of them, the lineups rebuilt for every one of those
games, each game's totals by half and by leverage, and the schedule-adjusted
ratings. Rebuilding the lineups takes about half a minute, so run_all loads a
Season once and hands it to each step.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import config, floor, league, ratings, source, splits, teams

# Latest games per team whose player stints are kept, so that the five most
# recent clean ones can usually be shown.
STINT_GAMES = 8


@dataclass
class Season:
    schedule: pd.DataFrame
    directory: pd.DataFrame      # Division I teams, indexed by team id (teams.directory)
    games: pd.DataFrame          # one row per team-game between two Division I teams (league.division_one_games)
    floors: dict                 # team id -> floor.TeamFloor
    parts: pd.DataFrame          # one row per team per half and leverage of each game (splits.game_parts)
    ratings: pd.DataFrame        # schedule-adjusted ratings, rank and tier by team id (ratings.adjusted)

    @property
    def game_ids(self) -> list:
        return sorted(set(int(g) for g in self.games["game_id"]))

    @property
    def team_games(self) -> list:
        return [g for team_floor in self.floors.values() for g in team_floor.games]


def load(raw_dir: Path = config.RAW_DIR) -> Season:
    schedule = source.read("schedule", raw_dir)
    directory = teams.directory(schedule)
    games = league.division_one_games(source.read("team_box", raw_dir), set(directory.index))
    game_ids = sorted(set(int(g) for g in games["game_id"]))
    # Where the game was played, from this team's side. ESPN names a home team even at a neutral site.
    neutral = set(schedule.loc[schedule["neutral_site"].eq(True), "game_id"].astype(int))
    games["loc"] = [
        "Neutral" if int(game_id) in neutral else side.title()
        for game_id, side in zip(games["game_id"], games["team_home_away"])]

    latest = games.sort_values("game_date").groupby("team_id")["game_id"].apply(
        lambda ids: set(int(g) for g in ids.tail(STINT_GAMES)))
    plays = source.read("pbp", raw_dir, columns=floor.PLAY_COLUMNS, filters=[("game_id", "in", game_ids)])
    box = source.read("player_box", raw_dir, columns=floor.BOX_COLUMNS, filters=[("game_id", "in", game_ids)])
    floors = floor.track_season(plays, box, keep_stints=latest.to_dict())

    counted = pd.DataFrame(
        [(g.game_id, team_id, g.off_poss) for team_id, team_floor in floors.items() for g in team_floor.games
         if g.off_poss > 0],
        columns=["game_id", "team_id", "counted"])
    games = league.with_counted_possessions(games, counted)
    return Season(schedule, directory, games, floors,
                  parts=splits.game_parts(plays, floors, games), ratings=ratings.adjusted(games))
