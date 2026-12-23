"""Write league_games_<season>.json: every Division I team-game and player-game.

The game and streak finder on the player stats page reads it to answer
questions such as "which teams won with 20 turnovers" or "who has scored 20 in
three straight games". Like the other league files it counts games between two
Division I teams only, and a team's possessions are the ones counted from the
play-by-play.

The file is fetched only when someone opens the finder and it holds about
40,000 player lines, so rows are arrays, not objects: ``teamFields`` and
``playerFields`` name the columns. A row points at its game, team and player
by position in ``games``, ``teams`` and ``players``. Both teams of a game are
always present, so the page reads an opponent's numbers from the other row.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config, season as season_mod, source

LOCATIONS = {"Home": 0, "Away": 1, "Neutral": 2}
# Column of a row -> column of the season's team-game table.
TEAM_STATS = {
    "pts": "pts", "poss": "poss", "fgm": "fgm", "fga": "fga", "fg3m": "fg3m", "fg3a": "fg3a",
    "ftm": "ftm", "fta": "fta", "oreb": "orb", "dreb": "drb", "ast": "ast", "stl": "stl", "blk": "blk",
    "tov": "tov", "pf": "pf",
}
TEAM_FIELDS = ["game", "team", "opp", "loc", "win", *TEAM_STATS]
# Column of a row -> column of the player box score.
PLAYER_STATS = {
    "min": "minutes", "pts": "points", "fgm": "field_goals_made", "fga": "field_goals_attempted",
    "fg3m": "three_point_field_goals_made", "fg3a": "three_point_field_goals_attempted",
    "ftm": "free_throws_made", "fta": "free_throws_attempted", "oreb": "offensive_rebounds",
    "dreb": "defensive_rebounds", "ast": "assists", "stl": "steals", "blk": "blocks", "tov": "turnovers",
}
PLAYER_FIELDS = ["game", "team", "player", *PLAYER_STATS]
PLAYER_COLUMNS = ["game_id", "team_id", "athlete_id", "athlete_display_name", "did_not_play", *PLAYER_STATS.values()]


def _number(value):
    """Whole numbers as ints; a possession count estimated from the box score keeps one decimal."""
    value = round(float(value), 1)
    return int(value) if value.is_integer() else value


def team_rows(games: pd.DataFrame, game_at: dict, team_at: dict) -> list:
    games = games.sort_values(["game_date", "game_id", "team_id"])
    rows = []
    for g in games.itertuples(index=False):
        rows.append([
            game_at[int(g.game_id)], team_at[int(g.team_id)], team_at[int(g.opponent_team_id)],
            LOCATIONS[g.loc], int(g.pts > g.opp_pts),
            *(_number(getattr(g, column)) for column in TEAM_STATS.values()),
        ])
    return rows


def player_rows(box: pd.DataFrame, game_at: dict, team_at: dict) -> tuple[list, list]:
    """Every line of a player who got into the game, and the list of players they point at."""
    stats = list(PLAYER_STATS.values())
    box = box[~box["did_not_play"].fillna(True).astype(bool)].copy()
    box[stats] = box[stats].apply(pd.to_numeric, errors="coerce").fillna(0)
    box = box.assign(game_id=box["game_id"].astype(int), team_id=box["team_id"].astype(int),
                     athlete_id=box["athlete_id"].astype(int))
    box = box[box["game_id"].isin(game_at) & box["team_id"].isin(team_at)]
    box = box.assign(game=box["game_id"].map(game_at), team=box["team_id"].map(team_at))
    box = box.sort_values(["game", "team", "minutes", "athlete_id"], ascending=[True, True, False, True])

    names = box.groupby("athlete_id")["athlete_display_name"].last()
    players = [[int(athlete), name] for athlete, name in sorted(names.items(), key=lambda item: (item[1], item[0]))]
    player_at = {athlete: i for i, (athlete, _) in enumerate(players)}
    rows = [
        [int(line.game), int(line.team), player_at[int(line.athlete_id)],
         *(_number(getattr(line, column)) for column in stats)]
        for line in box.itertuples(index=False)]
    return players, rows


def build(raw_dir: Path = config.RAW_DIR, out_dir: Path = config.SITE_DATA,
          season: season_mod.Season | None = None) -> dict:
    season = season or season_mod.load(raw_dir)
    games, directory = season.games, season.directory

    dates = games.groupby("game_id")["game_date"].first().astype(str).str[:10]
    game_list = [[int(game_id), day] for game_id, day in sorted(dates.items(), key=lambda item: (item[1], item[0]))]
    game_at = {game_id: i for i, (game_id, _) in enumerate(game_list)}
    team_ids = sorted(set(games["team_id"].astype(int)), key=lambda team_id: directory.at[team_id, "abbr"])
    team_list = [[team_id, directory.at[team_id, "abbr"]] for team_id in team_ids]
    team_at = {team_id: i for i, team_id in enumerate(team_ids)}

    box = source.read("player_box", raw_dir, columns=PLAYER_COLUMNS,
                      filters=[("game_id", "in", season.game_ids)])
    players, player_lines = player_rows(box, game_at, team_at)
    payload = {
        "season": config.SEASON_LABEL,
        "meta": {
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "ESPN box scores via hoopR",
            "scope": "Games between two Division I teams",
            "locations": list(LOCATIONS),
        },
        "teams": team_list,
        "games": game_list,
        "players": players,
        "teamFields": TEAM_FIELDS,
        "teamGames": team_rows(games, game_at, team_at),
        "playerFields": PLAYER_FIELDS,
        "playerGames": player_lines,
    }
    path = out_dir / f"league_games_{config.SEASON_LABEL}.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return {"path": str(path), "payload": payload}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the hoopR files")
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="folder to write the page file into")
    args = parser.parse_args()
    result = build(args.raw, args.out)
    payload = result["payload"]
    print(f'{len(payload["games"])} games, {len(payload["teamGames"])} team lines, '
          f'{len(payload["playerGames"])} player lines')
    print("wrote", result["path"])


if __name__ == "__main__":
    main()
