"""Settings shared by the pipeline steps."""
from __future__ import annotations

from pathlib import Path

TEAM_ID = 66                 # ESPN team id for Iowa State
TEAM_ABBR = "ISU"
TEAM_NAME = "Iowa State"
CONFERENCE = "Big 12"
CURRENT_SEASON = 2027        # ESPN and hoopR name a season by the year it ends in
SEASON_YEAR = CURRENT_SEASON # the season a run builds; use_season() points it at an earlier one
SEASON_LABEL = "2026-27"     # that season's label in the site's file names
TIME_ZONE = "America/Chicago"            # game dates and tip times are shown in Ames time
TIME_ZONE_LABEL = "CT"

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data_raw" / "hoopr"     # downloaded source files, never committed
SITE_DATA = ROOT / "site" / "data"

# hoopR (sportsdataverse) publishes ESPN's men's college basketball feed as
# season files on GitHub and refreshes them once a day during the season.
RELEASE_BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
RELEASE_FILES = {
    "pbp": ("espn_mens_college_basketball_pbp", "play_by_play_{year}.parquet"),
    "player_box": ("espn_mens_college_basketball_player_boxscores", "player_box_{year}.parquet"),
    "team_box": ("espn_mens_college_basketball_team_boxscores", "team_box_{year}.parquet"),
    "schedule": ("espn_mens_college_basketball_schedules", "mbb_schedule_{year}.parquet"),
    "rosters": ("espn_mens_college_basketball_rosters", "rosters_{year}.parquet"),
}
# ESPN's play-by-play had no substitutions and no shot locations before February 12, 2025,
# so that season's plays are read from the NCAA's own play-by-play, which hoopR publishes
# beside the ESPN files. ncaa_feed.py turns it into a file of the shape ESPN's has.
NCAA_SEASONS = frozenset({2025})
NCAA_FILES = {
    "ncaa_pbp": ("ncaa_mbb_pbp", "ncaa_mbb_pbp_{year}.parquet"),
    "ncaa_shots": ("ncaa_mbb_shots", "ncaa_mbb_shots_{year}.parquet"),
}
CONVERTED_PBP = "play_by_play_ncaa_{year}.parquet"


def season_label(year: int) -> str:
    """The label of the season that ends in this year: 2027 -> "2026-27"."""
    return f"{year - 1}-{year % 100:02d}"


def use_season(year: int) -> None:
    """Point every step at another season. Call it before any step runs.

    The steps read SEASON_YEAR and SEASON_LABEL when they are called, so an earlier
    season is built by the same code: ``run_all --season 2026`` builds 2025-26.
    """
    global SEASON_YEAR, SEASON_LABEL
    SEASON_YEAR = int(year)
    SEASON_LABEL = season_label(SEASON_YEAR)


def source_note(espn: str, ncaa: str) -> str:
    """The note a data file carries on where its numbers come from: ``espn`` for a season whose plays
    are ESPN's, ``ncaa`` for one whose plays are the NCAA's."""
    return ncaa if SEASON_YEAR in NCAA_SEASONS else espn


def season_files(year: int | None = None) -> dict:
    """The files a season is built from, by kind: (release tag, file name)."""
    year = year or SEASON_YEAR
    if year not in NCAA_SEASONS:
        return dict(RELEASE_FILES)
    return {**{kind: entry for kind, entry in RELEASE_FILES.items() if kind != "pbp"}, **NCAA_FILES}


def raw_path(kind: str, raw_dir: Path = RAW_DIR, year: int | None = None) -> Path:
    """Where the file of this kind lives, for the season being built unless a year is given.

    The play-by-play of a season in NCAA_SEASONS is the file ncaa_feed.py writes.
    """
    year = year or SEASON_YEAR
    if kind == "pbp" and year in NCAA_SEASONS:
        return raw_dir / CONVERTED_PBP.format(year=year)
    return raw_dir / {**RELEASE_FILES, **NCAA_FILES}[kind][1].format(year=year)
