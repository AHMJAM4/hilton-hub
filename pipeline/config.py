"""Settings shared by the pipeline steps."""
from pathlib import Path

TEAM_ID = 66                 # ESPN team id for Iowa State
TEAM_ABBR = "ISU"
TEAM_NAME = "Iowa State"
CONFERENCE = "Big 12"
SEASON_YEAR = 2027           # ESPN and hoopR name a season by the year it ends in
SEASON_LABEL = "2026-27"     # the label used in the site's file names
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


def raw_path(kind: str, raw_dir: Path = RAW_DIR, year: int = SEASON_YEAR) -> Path:
    """Where the downloaded file of this kind lives."""
    return raw_dir / RELEASE_FILES[kind][1].format(year=year)
