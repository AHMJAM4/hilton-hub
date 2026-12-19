"""Read the downloaded hoopR files and describe the focus team's games."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import config


def read(kind: str, raw_dir: Path = config.RAW_DIR, **kwargs) -> pd.DataFrame:
    return pd.read_parquet(config.raw_path(kind, raw_dir), **kwargs)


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
    """Rows of a season file for these games only."""
    return read(kind, raw_dir, filters=[("game_id", "in", [int(g) for g in game_ids])])
