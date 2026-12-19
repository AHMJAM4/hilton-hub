"""Write schedule_<season>.json: every game on the team's schedule, newest first."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import config, source


def build(raw_dir: Path = config.RAW_DIR, out_dir: Path = config.SITE_DATA) -> dict:
    games = source.team_games(source.read("schedule", raw_dir))
    rows = [{
        "id": str(g.id), "date": g.date, "opp": g.opp_abbr, "oppName": g.opp_name, "loc": g.loc,
        "label": g.label, "time": g.time, "future": not g.final, "venue": g.venue,
        **({"wl": g.wl, "score": f"{g.team_score}-{g.opp_score}"} if g.final else {}),
    } for g in reversed(games)]
    path = out_dir / f"schedule_{config.SEASON_LABEL}.json"
    path.write_text(json.dumps({"season": config.SEASON_LABEL, "games": rows}, indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return {"path": str(path), "played": sum(1 for g in games if g.final), "upcoming": sum(1 for g in games if not g.final)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR)
    parser.add_argument("--out", type=Path, default=config.SITE_DATA)
    args = parser.parse_args()
    print(build(args.raw, args.out))


if __name__ == "__main__":
    main()
