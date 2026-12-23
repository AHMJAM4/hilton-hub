"""Who was on the floor for every play, rebuilt from the substitution rows.

ESPN's college play-by-play lists each substitution as two rows ("X subbing out",
"Y subbing in"). Starting from the five starters in the box score and applying
those rows gives both teams' lineups at every play. A team's rows of one
stoppage are applied together and only their net change counts, because they
are not always listed in the order things happened: "B in for A" and "A back in
for C" can come either way round, and a player listed both in and out stays
where they were. The rebuilt minutes are then compared with the box score so a
game with missing substitution rows is caught instead of quietly producing
wrong lineups.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import pandas as pd

REGULATION_PERIODS = 2            # men's Division I plays two halves
PERIOD_SECONDS = 20 * 60
OVERTIME_SECONDS = 5 * 60


def period_seconds(period: int) -> int:
    return PERIOD_SECONDS if period <= REGULATION_PERIODS else OVERTIME_SECONDS


def elapsed_seconds(period: int, clock_minutes: float, clock_seconds: float) -> float:
    """Seconds since the opening tip for a play at this period and clock."""
    before = sum(period_seconds(p) for p in range(1, period))
    remaining = float(clock_minutes) * 60 + float(clock_seconds)
    return before + period_seconds(period) - remaining


@dataclass
class GameLineups:
    game_id: int
    home_id: int
    away_id: int
    plays: pd.DataFrame                    # the game's plays plus on_home / on_away / elapsed
    seconds: dict = field(default_factory=dict)      # (team_id, athlete_id) -> seconds played
    plus_minus: dict = field(default_factory=dict)   # (team_id, athlete_id) -> points for minus against
    lineup_seconds: dict = field(default_factory=dict)   # (team_id, five sorted athlete ids) -> seconds together
    issues: list = field(default_factory=list)       # anything that did not add up
    team_issues: dict = field(default_factory=dict)  # team_id -> how many of those issues are that team's

    def on_court(self, team_id: int) -> pd.Series:
        return self.plays["on_home" if team_id == self.home_id else "on_away"]


def _starters(box: pd.DataFrame, team_id: int) -> set:
    rows = box[(box["team_id"] == team_id) & (box["starter"] == True)]  # noqa: E712
    return set(int(a) for a in rows["athlete_id"])


def track_game(plays: pd.DataFrame, box: pd.DataFrame) -> GameLineups:
    """Rebuild both lineups for one game.

    plays: the game's play-by-play rows. box: the game's player box rows.
    """
    plays = plays.sort_values("game_play_number").reset_index(drop=True)
    game_id = int(plays["game_id"].iloc[0])
    home_id = int(plays["home_team_id"].iloc[0])
    away_id = int(plays["away_team_id"].iloc[0])
    box = box.assign(team_id=box["team_id"].astype(int))
    issues: list = []
    team_issues: dict = defaultdict(int)

    def flag(team_id: int, message: str) -> None:
        issues.append(message)
        team_issues[team_id] += 1

    on = {home_id: _starters(box, home_id), away_id: _starters(box, away_id)}
    for team_id, five in on.items():
        if len(five) != 5:
            flag(team_id, f"team {team_id}: box score lists {len(five)} starters")

    # Substitutions made during one stoppage can be split around a free throw
    # ("B in", free throw, "A out"), which would leave six on the floor for that
    # free throw. Each team's changes in a stoppage are therefore applied
    # together, at the first of its substitution rows.
    batches: dict = defaultdict(list)
    for row in plays.itertuples(index=False):
        if row.type_text == "Substitution" and pd.notna(row.team_id):
            key = (int(row.team_id), int(row.period_number), row.clock_minutes, row.clock_seconds)
            out_id = int(row.sub_out_player_id) if pd.notna(row.sub_out_player_id) else None
            in_id = int(row.sub_in_player_id) if pd.notna(row.sub_in_player_id) else None
            batches[key].append((int(row.game_play_number), out_id, in_id))
    applied: set = set()

    seconds: dict = defaultdict(float)
    lineup_seconds: dict = defaultdict(float)
    plus_minus: dict = defaultdict(int)
    on_home, on_away, elapsed = [], [], []
    t_prev = 0.0
    home_prev = away_prev = 0

    for row in plays.itertuples(index=False):
        t = elapsed_seconds(int(row.period_number), row.clock_minutes, row.clock_seconds)
        t = max(t, t_prev)                 # the feed's clock occasionally steps backwards
        for team_id, five in on.items():
            for athlete in five:
                seconds[(team_id, athlete)] += t - t_prev
            if t > t_prev:
                lineup_seconds[(team_id, tuple(sorted(five)))] += t - t_prev
        t_prev = t

        d_home = int(row.home_score) - home_prev
        d_away = int(row.away_score) - away_prev
        if d_home or d_away:
            for athlete in on[home_id]:
                plus_minus[(home_id, athlete)] += d_home - d_away
            for athlete in on[away_id]:
                plus_minus[(away_id, athlete)] += d_away - d_home
            home_prev, away_prev = int(row.home_score), int(row.away_score)

        if row.type_text == "Substitution" and pd.notna(row.team_id):
            key = (int(row.team_id), int(row.period_number), row.clock_minutes, row.clock_seconds)
            five = on.get(key[0])
            if five is not None and key not in applied:
                applied.add(key)
                # The rows of one stoppage do not always come in the order things happened
                # ("B in for A" and "A in for C" can be listed either way round), so only the
                # net change is applied: a player listed both in and out stays where they were.
                change: dict = defaultdict(int)
                for _, out_id, in_id in batches[key]:
                    if out_id is not None:
                        change[out_id] -= 1
                    if in_id is not None:
                        change[in_id] += 1
                play_number = batches[key][0][0]
                for athlete, net in change.items():
                    if net < 0:
                        if athlete not in five:
                            flag(key[0], f"play {play_number}: {athlete} subbed out but was not on")
                        five.discard(athlete)
                    elif net > 0:
                        if athlete in five:
                            flag(key[0], f"play {play_number}: {athlete} subbed in but was already on")
                        five.add(athlete)
                if len(five) != 5:
                    flag(key[0], f"play {row.game_play_number}: team {key[0]} has {len(five)} on after substitutions")
        else:
            for team_id in (home_id, away_id):
                if len(on[team_id]) != 5:
                    flag(team_id, f"play {row.game_play_number}: team {team_id} has {len(on[team_id])} players on")

        on_home.append(tuple(sorted(on[home_id])))
        on_away.append(tuple(sorted(on[away_id])))
        elapsed.append(t)

    plays = plays.assign(on_home=on_home, on_away=on_away, elapsed=elapsed)
    return GameLineups(game_id, home_id, away_id, plays, seconds=dict(seconds), plus_minus=dict(plus_minus),
                       lineup_seconds=dict(lineup_seconds), issues=issues, team_issues=dict(team_issues))


def minutes_check(game: GameLineups, box: pd.DataFrame) -> pd.DataFrame:
    """Rebuilt minutes next to box score minutes, one row per player."""
    rows = []
    for r in box.itertuples(index=False):
        key = (int(r.team_id), int(r.athlete_id))
        box_min = pd.to_numeric(r.minutes, errors="coerce")
        box_min = 0.0 if pd.isna(box_min) else float(box_min)
        rebuilt = game.seconds.get(key, 0.0) / 60
        rows.append({
            "game_id": game.game_id, "team_id": key[0], "athlete_id": key[1],
            "name": r.athlete_display_name, "box_min": box_min,
            "rebuilt_min": round(rebuilt, 1), "diff": round(rebuilt - box_min, 1),
            "plus_minus": game.plus_minus.get(key, 0),
        })
    return pd.DataFrame(rows)
