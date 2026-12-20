"""Run the whole pipeline: download the source files, then rebuild the page files.

    python -m pipeline.run_all            # from the repo root
    python -m pipeline.run_all --offline  # rebuild from the files already downloaded
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from . import build_lineups, build_roster, build_schedule, build_shot_charts, config, hoopr_fetch, source

# Parts of the site this pipeline does not fill yet. The pages show this list
# in their data note; take an entry out when its step is added below.
PENDING = ["season stat tables", "league baselines", "portal pool"]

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
        if problems:
            warnings.append(f'{r["game"]}: ' + "; ".join(problems))
    return warnings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the hoopR files")
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="the site's data folder")
    parser.add_argument("--offline", action="store_true", help="skip the download step")
    args = parser.parse_args()

    if args.offline:
        manifest_path = args.raw / "manifest.json"
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    else:
        manifest = hoopr_fetch.fetch(args.raw)
        for filename, info in manifest.items():
            print(f'{info["status"]:<10} {filename}  source updated {info["last_modified"]}')
    source_updated = max((info.get("source_updated", "") for info in manifest.values()), default="")

    roster = build_roster.build(args.raw, args.out)
    print(f'roster: {len(roster["players"])} players, {len(roster["without_photo"])} without an ESPN photo')
    schedule = build_schedule.build(args.raw, args.out)
    print(f'schedule: {schedule["played"]} played, {schedule["upcoming"]} upcoming')
    shots = build_shot_charts.build(args.raw, args.out)
    warnings = game_warnings(shots["games"])
    print(f'games: {len(shots["games"])} built, {len(warnings)} flagged')
    for line in warnings:
        print("  CHECK", line)

    lineups = build_lineups.build(shots["payload"], shots["stints"], args.out)
    print("lineups: " + ", ".join(f'{lineups[key]} {key}' for key in build_lineups.SIZES))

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
        "source": "ESPN play-by-play and box scores via hoopR",
        "source_updated": source_updated,
        "through": through,
        "games": len(shots["games"]),
        "pending": PENDING,
        "warnings": warnings,
    }
    (args.out / "status.json").write_text(json.dumps(status, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
