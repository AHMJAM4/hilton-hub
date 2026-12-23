"""Earlier seasons of the players in this season's portal pool.

    python -m pipeline.build_careers          # from the repo root

A player keeps his ESPN id from school to school, so his line in an earlier season's
pool is found under the same id. This step reads this season's pool and, for every
earlier season built into the site's data folder (``run_all --season 2026`` builds
2025-26), that season's pool and game log. It writes
``site/data/portal_careers_<season>.json``: for each player of this season's pool who
played in an earlier one, his line in each of those seasons, newest first, with the
team he played for, the same per-possession numbers, counted rates and ratings the
board shows, his per-game line, and his percentiles among that season's rotation
players at his position.

The file is small, so the player card, the compare page and the board can carry last
season without loading a second pool. It is rebuilt with the pool, since a player's
first game this season is what brings his earlier seasons in.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import config

# What a career line leaves out of the pool's row: who he is, which this season's pool says.
DROP = {"id", "name", "team", "listed", "ht", "wt", "home", "photo"}
# Per-game numbers, counted from the season's game log.
PER_GAME = {"ppg": ("pts",), "rpg": ("oreb", "dreb"), "apg": ("ast",), "spg": ("stl",), "bpg": ("blk",), "topg": ("tov",)}
# The percentiles the pages draw for an earlier season: the ratings and the card's bars.
PCT_FIELDS = ["bpm", "obpm", "dbpm", "onOff", "minPct", "usg", "pts100", "tsPct", "fg3Pct", "fg3a100", "ftPct",
              "astPct", "tovPct", "trbPct", "stlPct", "blkPct"]
TEAM_FIELDS = ("id", "abbrev", "name", "conf", "group", "rank", "adjNet", "gp")
POOL_NAME = re.compile(r"^portal_pool_(\d{4}-\d{2})\.json$")


def earlier_seasons(data_dir: Path, current: str) -> list[str]:
    """The seasons before the current one that have a pool file here, newest first."""
    labels = (POOL_NAME.match(path.name) for path in data_dir.glob("portal_pool_*.json"))
    return sorted((m.group(1) for m in labels if m and m.group(1) < current), reverse=True)


def per_game(data_dir: Path, label: str) -> dict[str, dict[str, float]]:
    """Every player's per-game numbers in one season, from its game log. Empty without the file."""
    path = data_dir / f"league_games_{label}.json"
    if not path.is_file():
        return {}
    log = json.loads(path.read_text(encoding="utf-8"))
    at = {name: i for i, name in enumerate(log["playerFields"])}
    totals: dict[int, list] = {}
    keys = sorted({key for parts in PER_GAME.values() for key in parts})
    for row in log["playerGames"]:
        total = totals.setdefault(row[at["player"]], [0] * (len(keys) + 1))
        total[0] += 1
        for i, key in enumerate(keys, start=1):
            total[i] += row[at[key]]
    out = {}
    for index, total in totals.items():
        counts = dict(zip(keys, total[1:]))
        out[str(log["players"][index][0])] = {
            name: round(sum(counts[key] for key in parts) / total[0], 1) for name, parts in PER_GAME.items()}
    return out


def build(data_dir: Path = config.SITE_DATA, current: str | None = None) -> dict:
    current = current or config.season_label(config.CURRENT_SEASON)
    pool_path = data_dir / f"portal_pool_{current}.json"
    if not pool_path.is_file():
        raise SystemExit(f"No {pool_path.name} in {data_dir}. Run the pipeline first.")
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    wanted = {str(row[pool["fields"].index("id")]) for row in pool["players"]}
    stats = [name for name in pool["fields"] if name not in DROP]
    fields = ["season", "team", *stats, *PER_GAME]

    seasons = earlier_seasons(data_dir, current)
    teams: list[dict] = []
    team_at: dict[tuple, int] = {}
    players: dict[str, list] = {}
    ranks: dict[str, list] = {}
    for season_at, label in enumerate(seasons):
        past = json.loads((data_dir / f"portal_pool_{label}.json").read_text(encoding="utf-8"))
        games = per_game(data_dir, label)
        at = {name: i for i, name in enumerate(past["fields"])}
        pct_at = {name: i for i, name in enumerate(past["pctFields"])}
        for row, pct in zip(past["players"], past["pct"]):
            athlete = str(row[at["id"]])
            if athlete not in wanted:
                continue
            team = past["teams"][row[at["team"]]]
            key = (label, str(team["id"]))
            if key not in team_at:
                team_at[key] = len(teams)
                teams.append({"season": label, **{name: team.get(name) for name in TEAM_FIELDS}})
            per = games.get(athlete, {})
            players.setdefault(athlete, []).append(
                [season_at, team_at[key], *(row[at[name]] if name in at else None for name in stats),
                 *(per.get(name) for name in PER_GAME)])
            ranks.setdefault(athlete, []).append([pct[pct_at[name]] if name in pct_at else None for name in PCT_FIELDS])

    payload = {
        "season": current,
        "meta": {
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "The portal pool and game log of each earlier season, built by the same pipeline",
            "scope": "Games between two Division I teams",
            "seasons": seasons,
            "players": len(players),
            "lines": sum(len(lines) for lines in players.values()),
            "poolPlayers": len(wanted),
        },
        "teams": teams,
        "fields": fields,
        "pctFields": PCT_FIELDS,
        "players": players,
        "pct": ranks,
    }
    path = data_dir / f"portal_careers_{current}.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return {"path": str(path), "payload": payload}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", type=Path, default=config.SITE_DATA, help="the site's data folder")
    args = parser.parse_args()
    result = build(args.data)
    meta = result["payload"]["meta"]
    print(f'{result["path"]}: {meta["players"]} of {meta["poolPlayers"]} pool players have an earlier season '
          f'({", ".join(meta["seasons"]) or "none built"}), {meta["lines"]} lines')


if __name__ == "__main__":
    main()
