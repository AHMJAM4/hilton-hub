"""Who was on the floor in every Division I game, added up by team.

The stint tracker (stints.py) rebuilds both lineups for one game. This module
runs it over a whole season and keeps, for every team: possessions and points
with each player on the floor, the same for each five-man lineup, and each
player's stints in the team's latest games.

A team's game only counts toward those lineup numbers when its rebuilt lineups
hold up: five players on the floor all game, team minutes that add up, and no
player more than a couple of minutes off the box score. A game that fails is
"not clean" for that team. Its possessions and points still count toward the
team's totals, and its players' time on the floor is estimated from their box
score minutes, so per-possession rates cover every game.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import pandas as pd

from . import possessions
from .stints import GameLineups, minutes_check, track_game

# Play-by-play columns the tracker and the possession rule read.
PLAY_COLUMNS = [
    "game_id", "game_play_number", "home_team_id", "away_team_id", "type_text", "team_id",
    "period_number", "clock_minutes", "clock_seconds", "home_score", "away_score",
    "sub_in_player_id", "sub_out_player_id", "possession_number", "offense_team_id",
    "possession_start_type", "is_field_goal", "scoring_play", "score_value", "is_turnover",
    "is_transition", "is_garbage_time", "is_clutch", "points_attempted",
]
BOX_COLUMNS = ["game_id", "team_id", "athlete_id", "athlete_display_name", "starter", "minutes"]

MAX_TEAM_GAP = 1.0       # minutes a team's rebuilt total may differ from 200 (plus overtime)
MAX_PLAYER_GAP = 2.0     # minutes one player may differ from the box score
OVERTIME = 3             # every overtime period is filed under this "half"


@dataclass
class TeamGame:
    """One team's side of one game."""
    game_id: int
    opp_id: int
    clean: bool
    reason: str = ""            # why it is not clean
    off_poss: int = 0
    def_poss: int = 0
    pts_for: int = 0
    pts_against: int = 0
    points_match: bool = True   # possession points equal the final score, both ways
    # (half, competitive) -> [off_poss, def_poss, pts_for, pts_against]. half is 1, 2
    # or OVERTIME; competitive is False for possessions the feed marks as garbage time.
    parts: dict = field(default_factory=dict)


def _tally() -> list:
    return [0, 0, 0, 0, 0.0]        # off_poss, def_poss, pts_for, pts_against, seconds


def _tallies() -> defaultdict:
    return defaultdict(_tally)


def _amounts() -> defaultdict:
    return defaultdict(float)


# What a lineup's shooting, turnover and rebounding rates are counted from, for
# the team and then for its opponents while that lineup was on the floor. Made
# field goals come last because they were added last: a file written from these
# keeps its earlier columns where they were.
UNIT_COUNTS = ["fga", "fta", "tov", "orb", "drb", "fg3a", "fg3m",
               "opp_fga", "opp_fta", "opp_tov", "opp_orb", "opp_drb", "opp_fg3a", "opp_fg3m",
               "fgm", "opp_fgm"]


def _counts() -> list:
    return [0] * len(UNIT_COUNTS)


def _unit_counts() -> defaultdict:
    return defaultdict(_counts)


@dataclass
class TeamFloor:
    """A team's season on the floor. Each tally is [off_poss, def_poss, pts_for, pts_against, seconds]."""
    games: list = field(default_factory=list)             # TeamGame, in the order read
    totals: list = field(default_factory=_tally)          # the team, over its clean games
    players: dict = field(default_factory=_tallies)       # athlete id -> tally while on the floor, clean games
    lineups: dict = field(default_factory=_tallies)       # five sorted athlete ids -> tally, clean games
    lineup_counts: dict = field(default_factory=_unit_counts)     # five sorted athlete ids -> UNIT_COUNTS
    estimated_poss: dict = field(default_factory=_amounts)    # athlete id -> on-floor possessions, games not clean
    stints: dict = field(default_factory=dict)            # game_id -> [(athlete, minute in, minute out, +/-)]

    @property
    def clean_games(self) -> int:
        return sum(1 for g in self.games if g.clean)


def player_stints(lineups: GameLineups, team_id: int) -> list[tuple]:
    """(athlete, minute in, minute out, plus-minus) for each stretch a player stayed on the floor."""
    plays = lineups.plays
    on = plays["on_home" if team_id == lineups.home_id else "on_away"].tolist()
    elapsed = plays["elapsed"].tolist()
    sign = 1 if team_id == lineups.home_id else -1
    margin = [sign * (int(h) - int(a)) for h, a in zip(plays["home_score"], plays["away_score"])]

    stints, entered = [], {}
    for i, five in enumerate(on):
        now = set(five)
        for athlete in list(entered):
            if athlete not in now:
                t_in, margin_in = entered.pop(athlete)
                stints.append((athlete, t_in, elapsed[i], margin[i] - margin_in))
        for athlete in now:
            if athlete not in entered:
                entered[athlete] = (0.0, 0) if i == 0 else (elapsed[i], margin[i])
    for athlete, (t_in, margin_in) in entered.items():
        stints.append((athlete, t_in, elapsed[-1], margin[-1] - margin_in))
    return [(a, round(t_in / 60, 1), round(t_out / 60, 1), pm) for a, t_in, t_out, pm in stints if t_out > t_in]


def _why_not_clean(lineups: GameLineups, check: pd.DataFrame, team_id: int, expected_minutes: float) -> str:
    if lineups.team_issues.get(team_id, 0):
        return "substitution rows do not add up"
    mine = check[check["team_id"] == team_id]
    if mine["box_min"].sum() <= 0:
        return "no minutes in the box score"
    if abs(mine["rebuilt_min"].sum() - expected_minutes) > MAX_TEAM_GAP:
        return "team minutes do not add up"
    if mine["diff"].abs().max() > MAX_PLAYER_GAP:
        return "a player's minutes are off the box score"
    return ""


def track_season(plays: pd.DataFrame, box: pd.DataFrame, keep_stints: dict | None = None) -> dict:
    """Run every game in ``plays`` and return {team_id: TeamFloor}.

    plays: play-by-play rows (PLAY_COLUMNS) for the games to run.
    box: player box rows (BOX_COLUMNS) for the same games.
    keep_stints: {team_id: set of game ids} whose player stints should be kept.
    """
    keep_stints = keep_stints or {}
    floors: dict = defaultdict(TeamFloor)
    box = box.dropna(subset=["team_id", "athlete_id"])
    box = box.assign(team_id=box["team_id"].astype(int), athlete_id=box["athlete_id"].astype(int))
    box_by_game = {int(game_id): rows for game_id, rows in box.groupby("game_id", sort=False)}

    for game_id, game_plays in plays.groupby("game_id", sort=False):
        game_id = int(game_id)
        home_id, away_id = int(game_plays["home_team_id"].iloc[0]), int(game_plays["away_team_id"].iloc[0])
        sides = ((home_id, away_id), (away_id, home_id))
        game_box = box_by_game.get(game_id)
        lineups = None
        if game_box is not None:
            try:
                lineups = track_game(game_plays, game_box)
            except (ValueError, TypeError):        # a score or a clock the feed left blank
                lineups = None
        if lineups is None:
            reason = "no box score" if game_box is None else "play-by-play has blank scores or clocks"
            for team_id, opp_id in sides:
                floors[team_id].games.append(TeamGame(game_id, opp_id, clean=False, reason=reason, points_match=False))
            continue

        rows = list(lineups.plays.itertuples(index=False))
        kept, stray_points = possessions.from_rows(rows)
        check = minutes_check(lineups, game_box)
        expected_minutes = 200 + 25 * max(0, int(lineups.plays["period_number"].max()) - 2)
        final = {home_id: int(rows[-1].home_score), away_id: int(rows[-1].away_score)}
        scored = defaultdict(int)
        count = defaultdict(int)
        by_part = defaultdict(lambda: [0, 0])          # (offense, half, competitive) -> [possessions, points]
        for p in kept:
            scored[p.offense] += p.pts
            count[p.offense] += 1
            part = by_part[(p.offense, min(p.period, OVERTIME), p.lev != "low")]
            part[0] += 1
            part[1] += p.pts
        points_match = not stray_points and all(scored[t] == final[t] for t in final)

        for team_id, opp_id in sides:
            floor = floors[team_id]
            reason = _why_not_clean(lineups, check, team_id, expected_minutes)
            parts = {}
            for (offense, half, competitive), (n, pts) in by_part.items():
                tally = parts.setdefault((half, competitive), [0, 0, 0, 0])
                if offense == team_id:
                    tally[0] += n
                    tally[2] += pts
                elif offense == opp_id:
                    tally[1] += n
                    tally[3] += pts
            floor.games.append(TeamGame(
                game_id, opp_id, clean=not reason, reason=reason,
                off_poss=count[team_id], def_poss=count[opp_id],
                pts_for=scored[team_id], pts_against=scored[opp_id], points_match=points_match, parts=parts))

            if reason:
                # Share the game's possessions out by box score minutes instead.
                mine = check[check["team_id"] == team_id]
                team_minutes = mine["box_min"].sum()
                if team_minutes > 0:
                    for athlete, minutes in zip(mine["athlete_id"], mine["box_min"]):
                        if minutes > 0:
                            floor.estimated_poss[int(athlete)] += count[team_id] * minutes / (team_minutes / 5)
                continue

            live = possessions.live_lineups(rows, list(lineups.on_court(team_id)))
            for p in kept:
                if p.offense == team_id:
                    add = (1, 0, p.pts, 0)
                    counts = (p.fga, p.fta, p.tov, p.oreb, 0, p.fg3a, p.fg3m, 0, 0, 0, 0, p.dreb, 0, 0, p.fgm, 0)
                elif p.offense == opp_id:
                    add = (0, 1, 0, p.pts)
                    counts = (0, 0, 0, 0, p.dreb, 0, 0, p.fga, p.fta, p.tov, p.oreb, 0, p.fg3a, p.fg3m, 0, p.fgm)
                else:
                    continue
                five = live[p.last]
                for bucket in (floor.totals, floor.lineups[five], *(floor.players[a] for a in five)):
                    bucket[0] += add[0]
                    bucket[1] += add[1]
                    bucket[2] += add[2]
                    bucket[3] += add[3]
                unit = floor.lineup_counts[five]
                for i, amount in enumerate(counts):
                    unit[i] += amount
            for (t, athlete), seconds in lineups.seconds.items():
                if t == team_id:
                    floor.players[athlete][4] += seconds
            for (t, five), seconds in lineups.lineup_seconds.items():
                if t == team_id:
                    floor.lineups[five][4] += seconds
                    floor.totals[4] += seconds
            if game_id in keep_stints.get(team_id, ()):
                floor.stints[game_id] = player_stints(lineups, team_id)
    return dict(floors)
