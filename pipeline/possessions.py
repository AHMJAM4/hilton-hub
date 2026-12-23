"""Possessions in one game, read from the play-by-play rows.

hoopR numbers every possession and names the team with the ball. A possession
is kept when that team took a shot, a free throw or turned the ball over, the
same rule as the box score estimate of possessions. The lineup charged with a
possession, or with a free throw, is the one on the floor at the last live
action, because substitutions are entered during the stoppage that follows.

Both the Iowa State files and the Division I files are built from this module,
so a possession means the same thing everywhere on the site.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import pandas as pd

# Rows that happen during a stoppage. The lineup for a free throw trip or a
# possession is the one on the floor at the last row that is not one of these.
STOPPAGE_ROWS = {
    "Substitution", "MadeFreeThrow", "OfficialTVTimeOut", "ShortTimeOut", "RegularTimeOut",
    "End Period", "End Game", "Dead Ball Rebound",
}


def is_true(value) -> bool:
    return bool(value) if pd.notna(value) else False


def as_int(value, default: int = 0) -> int:
    return int(value) if pd.notna(value) else default


def is_stoppage(type_text: str) -> bool:
    return type_text in STOPPAGE_ROWS or type_text.startswith("Coach's Challenge")


def leverage(row) -> str:
    """low = garbage time, high = clutch, med = everything else (hoopR's flags)."""
    if is_true(row.is_garbage_time):
        return "low"
    return "high" if is_true(row.is_clutch) else "med"


def live_lineups(rows: list, on_now: list) -> list:
    """For each row, the lineup at the last live action up to that row."""
    live, last = [], None
    for i, row in enumerate(rows):
        if last is None or not is_stoppage(row.type_text):
            last = on_now[i]
        live.append(last)
    return live


@dataclass
class Possession:
    offense: int        # team id of the team with the ball
    period: int
    pts: int            # points the offense scored
    oreb: int           # offensive rebounds during the possession
    dreb: int           # 1 when the possession ended on a defensive rebound (a team rebound counts)
    start: str          # how it began: "def_rebound", "made_shot", "turnover" and so on
    trans: int          # 1 when any of its plays is tagged as transition
    lev: str            # low, med or high leverage
    first: int          # index of its first row
    last: int           # index of its last row
    fga: int = 0        # the offense's field goal attempts, free throw attempts and turnovers
    fta: int = 0
    tov: int = 0
    fg3a: int = 0       # its three-point attempts and makes
    fg3m: int = 0
    fgm: int = 0        # its made field goals, twos and threes


def index_by_possession(rows: list) -> dict:
    """Row indexes for each possession number, skipping rows with no team."""
    by_possession: dict = defaultdict(list)
    for i, row in enumerate(rows):
        if pd.isna(row.team_id):
            continue
        number = as_int(row.possession_number, -1)
        if number >= 0:
            by_possession[number].append(i)
    return by_possession


def from_rows(rows: list, by_possession: dict | None = None) -> tuple[list[Possession], int]:
    """Every kept possession in a game, in order, and the points that fell outside them.

    ``rows`` are the game's plays in order, as named tuples. The second value
    counts points scored by the team that did not have the ball; it is zero
    when the feed's possession numbers are sound.
    """
    if by_possession is None:
        by_possession = index_by_possession(rows)
    possessions: list[Possession] = []
    stray_points = 0
    numbers = sorted(by_possession)
    for n, number in enumerate(numbers):
        idx = by_possession[number]
        offense = next((int(rows[i].offense_team_id) for i in idx if pd.notna(rows[i].offense_team_id)), None)
        if offense is None:
            continue
        own = [rows[i] for i in idx if int(rows[i].team_id) == offense]
        shots = sum(1 for r in own if is_true(r.is_field_goal))
        makes = sum(1 for r in own if is_true(r.is_field_goal) and is_true(r.scoring_play))
        threes = [r for r in own if is_true(r.is_field_goal) and as_int(r.points_attempted) == 3]
        free_throws = sum(1 for r in own if r.type_text == "MadeFreeThrow")
        turnovers = sum(1 for r in own if is_true(r.is_turnover))
        stray_points += sum(as_int(rows[i].score_value) for i in idx
                            if int(rows[i].team_id) != offense and is_true(rows[i].scoring_play))
        if not shots + free_throws + turnovers:
            continue
        # The defense's rebound of the miss that ended this possession. The feed
        # files that row under the possession it starts, and a team rebound (no
        # player credited) does not show in that possession's start type, so
        # look for the row itself.
        following = by_possession[numbers[n + 1]] if n + 1 < len(numbers) else []
        ended_on_rebound = any(
            rows[i].type_text == "Defensive Rebound" and int(rows[i].team_id) != offense for i in (*idx, *following))
        possessions.append(Possession(
            offense=offense,
            period=int(rows[idx[-1]].period_number),
            pts=sum(as_int(r.score_value) for r in own if is_true(r.scoring_play)),
            oreb=sum(1 for r in own if r.type_text == "Offensive Rebound"),
            dreb=1 if ended_on_rebound else 0,
            start=str(rows[idx[0]].possession_start_type or "").replace("after_", ""),
            trans=1 if any(is_true(r.is_transition) for r in own) else 0,
            lev=leverage(rows[idx[-1]]),
            first=idx[0],
            last=idx[-1],
            fga=shots, fta=free_throws, tov=turnovers,
            fg3a=len(threes), fg3m=sum(1 for r in threes if is_true(r.scoring_play)), fgm=makes,
        ))
    return possessions, stray_points
