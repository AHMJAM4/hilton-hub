"""Read the downloaded hoopR files and describe the focus team's games.

The play-by-play is read through plays(), which makes the feed safe to count
from before any step does:

- A shot's value. ``points_attempted`` is left at 0 on every shot of a few
  games (eight Division I games through Dec 18, 2026, and a shot here and
  there in a dozen more). ``score_value`` is 2 or 3 on every field goal
  attempt, made or missed, and equals ``points_attempted`` on every shot where
  that is filled in, so ``points_attempted`` is set from it.
- A game's play-by-play is used only when its scoring plays add up to the
  final score, give or take SCORE_SLACK points. One Division I game through
  Dec 18, 2026 does not: the feed carries it twice. See feed_repairs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import config

# How far a team's scoring plays may be from its final score before the game's
# play-by-play is not trusted. Ordinary games are within three: the box score
# and the play-by-play are entered separately and now and then differ by a shot.
SCORE_SLACK = 6

_REPAIR_COLUMNS = ["id", "game_id", "is_field_goal", "score_value", "points_attempted"]
_CHECK_COLUMNS = ["game_id", "id", "sequence_number", "team_id", "scoring_play", "score_value",
                  "is_field_goal", "points_attempted"]


def read(kind: str, raw_dir: Path = config.RAW_DIR, **kwargs) -> pd.DataFrame:
    return pd.read_parquet(config.raw_path(kind, raw_dir), **kwargs)


@dataclass(frozen=True)
class FeedRepairs:
    dropped: frozenset = frozenset()                  # ids of the plays that are an extra copy
    repaired: dict = field(default_factory=dict)      # game id -> extra plays dropped from it
    unusable: tuple = ()                              # games whose play-by-play is not used at all
    revalued: dict = field(default_factory=dict)      # game id -> shots whose value came from score_value

    def lines(self, game_ids=None) -> list[str]:
        """What was done to the feed, for the run log. ``game_ids`` narrows it to those games."""
        wanted = None if game_ids is None else {int(g) for g in game_ids}
        repaired = {g: n for g, n in self.repaired.items() if wanted is None or g in wanted}
        unusable = [g for g in self.unusable if wanted is None or g in wanted]
        out = []
        if repaired:
            out.append(f"{len(repaired)} game{'s' if len(repaired) != 1 else ''} entered twice in the feed, "
                       f"{sum(repaired.values())} extra plays dropped")
        if unusable:
            out.append(f"{len(unusable)} game{'s' if len(unusable) != 1 else ''} left to the box score, the "
                       f"play-by-play does not add up to the final ({', '.join(str(g) for g in unusable)})")
        revalued = {g: n for g, n in self.revalued.items() if wanted is None or g in wanted}
        if revalued:
            out.append(f"{sum(revalued.values())} shots in {len(revalued)} games given their value from score_value")
        return out


def _adds_up(game: pd.DataFrame, finals: dict, slack: float) -> bool:
    """Do each team's scoring plays in these rows come to its final score, give or take ``slack``?"""
    scoring = game[game["scoring_play"].eq(True)].dropna(subset=["team_id"])
    scored = scoring.groupby(scoring["team_id"].astype(int))["score_value"].sum()
    return all(abs(float(scored.get(team, 0)) - final) <= slack for team, final in finals.items())


def _complete_copy(game: pd.DataFrame, finals: dict) -> pd.Series | None:
    """The plays to keep when a game was entered twice, or None when no such copy stands out.

    The feed numbers plays as they are entered (sequence_number). The game seen
    so far holds a first entry that stops short and a complete second one,
    numbered far apart, so the largest jump in those numbers separates them.
    A side is only taken when its scoring equals the final score exactly.
    """
    order = pd.to_numeric(game["sequence_number"], errors="coerce")
    if len(order) < 2 or order.isna().any():
        return None
    numbers = np.sort(order.to_numpy())
    cut = numbers[int(np.argmax(np.diff(numbers))) + 1]
    sides = [side for side in (order < cut, order >= cut) if _adds_up(game[side], finals, slack=0)]
    return sides[0] if len(sides) == 1 else None


@lru_cache(maxsize=None)
def _feed_repairs(pbp_path: str, box_path: str) -> FeedRepairs:
    rows = pd.read_parquet(pbp_path, columns=_CHECK_COLUMNS)
    box = pd.read_parquet(box_path, columns=["game_id", "team_id", "team_score"]).dropna()
    finals = box.set_index([box["game_id"].astype(int), box["team_id"].astype(int)])["team_score"].astype(float)
    finals = finals[~finals.index.duplicated()]
    finals = finals[finals.index.get_level_values(0).isin(rows["game_id"].unique())]

    scoring = rows[rows["scoring_play"].eq(True)].dropna(subset=["team_id"])
    scored = scoring.groupby([scoring["game_id"].astype(int), scoring["team_id"].astype(int)])["score_value"].sum()
    gap = (scored.reindex(finals.index).fillna(0) - finals).abs()
    suspect = sorted(set(gap.index.get_level_values(0)[gap > SCORE_SLACK]))

    dropped, repaired, unusable = set(), {}, []
    for game_id in suspect:
        game = rows[rows["game_id"] == game_id]
        keep = _complete_copy(game, finals.xs(game_id, level=0).to_dict())
        if keep is None:
            unusable.append(int(game_id))
        else:
            extra = game.loc[~keep, "id"]
            dropped.update(extra)
            repaired[int(game_id)] = len(extra)

    used = rows[~rows["id"].isin(dropped) & ~rows["game_id"].isin(unusable)]
    unvalued = used[used["is_field_goal"].eq(True) & used["points_attempted"].ne(used["score_value"])]
    revalued = {int(game_id): int(n) for game_id, n in unvalued.groupby("game_id").size().items()}
    return FeedRepairs(frozenset(dropped), repaired, tuple(unusable), revalued)


def feed_repairs(raw_dir: Path = config.RAW_DIR) -> FeedRepairs:
    """Which plays are an extra copy and which games cannot be counted from, found once per run.

    A game whose scoring plays do not come to its final score was either
    entered twice or cut short. When one complete copy can be told apart the
    other is dropped (_complete_copy). Otherwise none of the game's plays are
    used, and every step treats it as a game with no play-by-play: its box
    score still counts, its possessions are estimated, and it stays out of the
    lineup, half and garbage-time tables. Either way the run log says so.
    """
    return _feed_repairs(str(config.raw_path("pbp", raw_dir)), str(config.raw_path("team_box", raw_dir)))


def plays(raw_dir: Path = config.RAW_DIR, columns: list | None = None, game_ids: list | None = None,
          field_goals: bool = False) -> pd.DataFrame:
    """Play-by-play rows that are safe to count from (see the top of this file).

    columns: the columns wanted, or None for all of them.
    game_ids: only these games. field_goals: only field goal attempts.
    """
    filters = []
    if field_goals:
        filters.append(("is_field_goal", "==", True))
    if game_ids is not None:
        filters.append(("game_id", "in", [int(g) for g in game_ids]))
    wanted = None if columns is None else list(dict.fromkeys([*columns, *_REPAIR_COLUMNS]))
    rows = read("pbp", raw_dir, columns=wanted, filters=filters or None)
    repairs = feed_repairs(raw_dir)
    rows = rows[~rows["id"].isin(repairs.dropped) & ~rows["game_id"].isin(repairs.unusable)]
    valued = rows["is_field_goal"].eq(True) & rows["score_value"].isin([2, 3])
    rows = rows.assign(points_attempted=rows["points_attempted"].where(~valued, rows["score_value"]))
    return rows if columns is None else rows[list(columns)]


@dataclass(frozen=True)
class Game:
    id: int
    order: int          # 1 = first finished game of the season, 0 = not played yet
    date: str           # calendar date in the team's time zone, YYYY-MM-DD
    time: str           # tip time in the team's time zone, such as "7:00 pm CT"; "TBD" when not set
    tip_utc: str        # tip time, ISO, UTC
    opp_id: int
    opp_abbr: str
    opp_name: str
    loc: str            # Home, Away or Neutral
    final: bool
    wl: str             # W or L, empty until the game is final
    team_score: int
    opp_score: int
    st: str             # Non-Conference, Conference or Postseason
    venue: str

    @property
    def matchup(self) -> str:
        return f"{config.TEAM_ABBR} {'@' if self.loc == 'Away' else 'vs.'} {self.opp_abbr}"

    @property
    def label(self) -> str:
        return f"{self.date} \u00b7 {self.matchup} ({self.wl})" if self.final else f"{self.date} \u00b7 {self.matchup}"


def team_games(schedule: pd.DataFrame, team_id: int = config.TEAM_ID) -> list[Game]:
    """The team's games in the order they are played."""
    s = schedule.assign(home_id=schedule["home_id"].astype(int), away_id=schedule["away_id"].astype(int))
    s = s[(s["home_id"] == team_id) | (s["away_id"] == team_id)].sort_values("date")
    games, played = [], 0
    for r in s.itertuples(index=False):
        home = r.home_id == team_id
        final = bool(r.status_type_completed)
        team_score = int(r.home_score if home else r.away_score)
        opp_score = int(r.away_score if home else r.home_score)
        if final:
            played += 1
        if int(r.season_type) == 3:
            st = "Postseason"
        else:
            st = "Conference" if bool(r.conference_competition) else "Non-Conference"
        tip = datetime.fromisoformat(str(r.date).replace("Z", "+00:00")).astimezone(ZoneInfo(config.TIME_ZONE))
        clock = tip.strftime("%I:%M %p").lstrip("0").lower() + " " + config.TIME_ZONE_LABEL
        games.append(Game(
            id=int(r.game_id),
            order=played if final else 0,
            date=tip.strftime("%Y-%m-%d"),
            time=clock if bool(r.time_valid) else "TBD",
            tip_utc=str(r.date),
            opp_id=int(r.away_id if home else r.home_id),
            opp_abbr=str(r.away_abbreviation if home else r.home_abbreviation),
            opp_name=str(r.away_location if home else r.home_location),
            loc="Neutral" if bool(r.neutral_site) else ("Home" if home else "Away"),
            final=final,
            wl=("W" if team_score > opp_score else "L") if final else "",
            team_score=team_score,
            opp_score=opp_score,
            st=st,
            venue=str(r.venue_full_name or ""),
        ))
    return games


def game_rows(kind: str, game_ids: list[int], raw_dir: Path = config.RAW_DIR) -> pd.DataFrame:
    """Rows of a box score or schedule file for these games only. The play-by-play goes through plays()."""
    return read(kind, raw_dir, filters=[("game_id", "in", [int(g) for g in game_ids])])
