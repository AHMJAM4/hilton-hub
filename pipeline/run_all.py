"""Run the whole pipeline: download the source files, then rebuild the page files.

    python -m pipeline.run_all                # from the repo root
    python -m pipeline.run_all --offline      # rebuild from the files already downloaded
    python -m pipeline.run_all --season 2026  # build an earlier season: 2025-26
    python -m pipeline.run_all --earlier      # rebuild every earlier season the site has

An earlier season is built by the same steps in a folder of its own
(data_raw/past/<season>/), and the files that carry its name are then copied into the
site's data folder. The files without a season in their name (status.json, the roster
board's players_index.json) always describe the current season and are left alone.

An earlier season's files do not change with the feed, so the nightly run leaves them
alone. They do change with the method: after a change to how a number is made, rebuild
them with --earlier so last season's numbers are still made the same way as this
season's. The run on GitHub does that itself when a change to the pipeline lands.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import (build_careers, build_game_log, build_league, build_lineups, build_pool, build_roster, build_schedule,
               build_shot_charts, build_team_data, build_team_stats, config, hoopr_fetch, ncaa_feed,
               season as season_mod, source, staff_columns)

# Parts of the site this pipeline does not fill yet, each with the pages it
# leaves empty. Those pages say so in a note; take an entry out when its step
# is added below.
PENDING = [
    {"what": "the transfer portal pool (see the Portal Board page)",
     "pages": ["index.html", "blindrank.html", "rankings.html", "transactions.html", "player.html"]},
    {"what": "player heights, weights and classes", "pages": ["index.html", "player.html"]},
]

# A game is flagged when its rebuilt lineups stop matching the box score.
MAX_MINUTES_GAP = 2.5


def game_warnings(reports: list[dict]) -> list[str]:
    warnings = []
    for r in reports:
        problems = []
        if r["lineup_issues"]:
            problems.append(f'{r["lineup_issues"]} substitution rows that do not add up')
        expected_minutes = 200 + 25 * max(0, r["periods"] - 2)      # 25 more for each overtime
        if abs(r["team_minutes"] - expected_minutes) > 1:
            problems.append(f'rebuilt team minutes {r["team_minutes"]}, expected {expected_minutes}')
        if r["worst_minutes_gap"] > MAX_MINUTES_GAP:
            problems.append(f'a player {r["worst_minutes_gap"]} minutes off the box score')
        if f'{r["pts_off"]}-{r["pts_def"]}' != r["score"] or r["stray_points"]:
            problems.append(f'possession points {r["pts_off"]}-{r["pts_def"]} against a final of {r["score"]}')
        if r.get("unlocated"):
            problems.append(f'{r["unlocated"]} of {r["shots"]} shots have no location in the source')
        if problems:
            warnings.append(f'{r["game"]}: ' + "; ".join(problems))
    return warnings


def copy_season(built: Path, site_data: Path, label: str) -> int:
    """Copy one season's files (the ones with its name in theirs) into the site's data folder."""
    copied = 0
    for path in sorted(built.glob(f"*_{label}.json")):
        shutil.copyfile(path, site_data / path.name)
        copied += 1
    for folder in sorted(path for path in built.glob(f"*_{label}") if path.is_dir()):
        target = site_data / folder.name
        if target.exists():
            shutil.rmtree(target)       # a team that left Division I should not keep an old file
        shutil.copytree(folder, target)
        copied += sum(1 for _ in target.glob("*.json"))
    return copied


def earlier_years(data_dir: Path) -> list[int]:
    """The earlier seasons with a pool file in the site's data folder, oldest first, each as the year it ends in."""
    labels = build_careers.earlier_seasons(data_dir, config.season_label(config.CURRENT_SEASON))
    return sorted(int(label[:4]) + 1 for label in labels)


def careers_line(data_dir: Path) -> str:
    meta = build_careers.build(data_dir)["payload"]["meta"]
    return (f'careers: {meta["players"]} of {meta["poolPlayers"]} pool players have an earlier season '
            f'({", ".join(meta["seasons"]) or "none built yet"}), {meta["lines"]} lines')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the hoopR files")
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="the site's data folder")
    parser.add_argument("--offline", action="store_true", help="skip the download step")
    parser.add_argument("--season", type=int, default=config.CURRENT_SEASON, metavar="YEAR",
                        help="the season to build, by the year it ends in (2026 for 2025-26); "
                             f"the current one, {config.CURRENT_SEASON}, when left out")
    parser.add_argument("--earlier", action="store_true",
                        help="rebuild every earlier season that has a pool file in the data folder, then stop")
    args = parser.parse_args()

    if args.earlier:
        # One run per season, each in a process of its own: a step may keep what it read.
        years = earlier_years(args.out)
        for year in years:
            command = [sys.executable, "-m", "pipeline.run_all", "--season", str(year), "--raw", str(args.raw), "--out", str(args.out)]
            subprocess.run(command + (["--offline"] if args.offline else []), check=True)
        print(f"earlier seasons rebuilt: {', '.join(config.season_label(year) for year in years) or 'none in ' + str(args.out)}")
        return

    past = args.season != config.CURRENT_SEASON
    site_data = args.out
    if past:
        config.use_season(args.season)
        args.out = args.raw.parent / "past" / config.SEASON_LABEL
        args.out.mkdir(parents=True, exist_ok=True)
        print(f"{config.SEASON_LABEL}: building in {args.out}")

    if args.offline:
        manifest_path = args.raw / "manifest.json"
        manifest = hoopr_fetch.of_season(json.loads(manifest_path.read_text()) if manifest_path.exists() else {})
    else:
        manifest = hoopr_fetch.fetch(args.raw)
        for filename, info in manifest.items():
            print(f'{info["status"]:<10} {filename}  source updated {info["last_modified"]}')
    # When the game files last changed at the source. The rosters are refreshed on their own
    # clock, and the pool file carries their date itself.
    source_updated = max((info.get("source_updated", "") for info in manifest.values()
                          if info.get("kind") != "rosters"), default="")

    if config.SEASON_YEAR in config.NCAA_SEASONS:
        # This season's plays are read from the NCAA's play-by-play, put into the shape ESPN's has.
        print("play-by-play: " + ncaa_feed.summary(ncaa_feed.convert(args.raw)))

    roster = build_roster.build(args.raw, args.out)
    print(f'roster: {len(roster["players"])} players, {len(roster["without_photo"])} without an ESPN photo')
    season = season_mod.load(args.raw)
    tracked = season.team_games
    print(f'Division I: {len(season.directory)} teams, {len(season.game_ids)} games, '
          f'{sum(1 for g in tracked if g.clean)} of {len(tracked)} team-games with clean lineups')
    repairs = source.feed_repairs(args.raw).lines(season.game_ids)
    for line in repairs:
        print("feed: " + line)
    schedule = build_schedule.build(args.raw, args.out, season.ratings)
    print(f'schedule: {schedule["played"]} played, {schedule["upcoming"]} upcoming')
    shots = build_shot_charts.build(args.raw, args.out, season)
    warnings = game_warnings(shots["games"])
    warnings += [f"{label}: no usable play-by-play in the feed, so the game is left out" for label in shots["missing"]]
    print(f'games: {len(shots["games"])} built, {len(warnings)} flagged')
    for line in warnings:
        print("  CHECK", line)

    lineups = build_lineups.build(shots["payload"], shots["stints"], args.out)
    print("lineups: " + ", ".join(f'{lineups[key]} {key}' for key in build_lineups.SIZES))
    team_data = build_team_data.build(shots["payload"], lineups["totals"], args.out)
    print(f'season tables: {len(team_data["players"])} players, {team_data["lineups"]} five-man units')
    league_file = build_league.build(args.raw, args.out, season)
    print(f'league file: {league_file["payload"]["meta"]["teams"]} teams, '
          f'{sum(len(t["rosterStats"]) for t in league_file["payload"]["teams"])} player lines')
    pool = build_pool.build(args.raw, args.out, season, league_file["payload"])
    print("portal pool: " + ", ".join(
        f'{group["players"]} {group["label"].lower()} players on {group["teams"]} teams'
        for key, group in pool["payload"]["meta"]["groups"].items() if key != "own"))
    # The staff's own columns lie over the pool, so they are matched to it again after every rebuild.
    # An earlier season has settings of its own (columns_<season>.json) or none.
    settings = (staff_columns.SETTINGS.with_name(f"columns_{config.SEASON_LABEL}.json") if past
                else staff_columns.SETTINGS)
    if settings.is_file():
        print("staff columns: " + staff_columns.build(settings, args.out, config.SEASON_LABEL)["lines"][0])
    if not past:
        print(careers_line(args.out))
    team_stats = build_team_stats.build(args.out, season)
    own = season.ratings.loc[config.TEAM_ID] if config.TEAM_ID in season.ratings.index else None
    print(f'team splits: {team_stats["payload"]["meta"]["teams"]} teams'
          + (f', {config.TEAM_NAME} ranked {int(own["rank"])} in adjusted net rating' if own is not None else ""))
    game_log = build_game_log.build(args.raw, args.out, season)
    print(f'game log: {len(game_log["payload"]["teamGames"])} team lines, '
          f'{len(game_log["payload"]["playerGames"])} player lines')

    if past:
        copied = copy_season(args.out, site_data, config.SEASON_LABEL)
        print(f"{config.SEASON_LABEL}: {copied} files copied to {site_data}")
        current_pool = site_data / f"portal_pool_{config.season_label(config.CURRENT_SEASON)}.json"
        if current_pool.is_file():
            print(careers_line(site_data))
        return

    played = [g for g in source.team_games(source.read("schedule", args.raw)) if g.final]
    through = ""
    if played:
        last = played[-1]
        day = datetime.strptime(last.date, "%Y-%m-%d")
        where = {"Home": "vs.", "Away": "at", "Neutral": "vs."}[last.loc]
        through = f"{day:%b} {day.day} {where} {last.opp_name}"
    status = {
        "placeholder": False,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": config.source_note("ESPN play-by-play and box scores via hoopR",
                                     "NCAA play-by-play and ESPN box scores via hoopR"),
        "source_updated": source_updated,
        "through": through,
        "games": len(shots["games"]),
        "pending": PENDING,
        "warnings": warnings,
        "feed_repairs": repairs,
    }
    (args.out / "status.json").write_text(json.dumps(status, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
