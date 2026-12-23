"""Write the transfer portal pool: portal_pool_<season>.json.

One line for every Division I player who has played, with what the portal
board sorts and filters on: who he is (position, class, size, hometown), his
role, scoring, playmaking, rebounding and defence per 100 possessions and as
rates, his team's numbers with him on the floor, a box plus-minus estimate,
and where each number stands among Division I rotation players at his position.

Teams are in three groups. ``mid`` is every team outside the power conferences
(teams.POWER_CONFERENCES: the power five as Iowa State's staff use the term,
which includes the Big East). ``power`` is those conferences' teams. ``own`` is
Iowa State, whose players are in the file so that a candidate can be compared
with them, and are not candidates themselves.

The season lines come from the league file (build_league), so a number here
equals the same number on the team and player stats pages. This step adds:

- sizes and classes from ESPN's rosters (bios.py);
- the rates counted from who was on the floor (rates.py);
- position, offensive role and box plus-minus (bpm.py). The rating is left
  blank under MIN_RATED_POSS possessions on the floor. A team's row carries
  what its players' ratings add up to (``bpmTotal``) and the part of that
  which sits on the players left blank (``bpmUnrated``);
- percentiles. A player is ranked against the rotation players (at least 20%
  of their team's minutes) at his own position, across all of Division I, not
  against the pool. A shooting percentage on too few attempts gets no
  percentile (FLOORS). For turnovers, where less is better, 100 is the fewest.

Rows are arrays, not objects: ``fields`` names the columns of ``players`` and
``pctFields`` those of ``pct``, whose rows line up with ``players``.
"""
from __future__ import annotations

import argparse
import bisect
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import bios, bpm, build_league, config, rates, season as season_mod, source

GROUP_LABELS = {"mid": "Mid-major", "power": "Power conference", "own": config.TEAM_NAME}
RATING_DIGITS = 2
# Possessions on the floor before a box plus-minus is given. Under this, about a game and a
# half of playing time, the formula returns numbers in the hundreds.
MIN_RATED_POSS = 50

# The columns of a player row, in order.
FIELDS = [
    "id", "name", "team", "pos", "posNum", "role", "listed", "cls", "ht", "wt", "home", "photo",
    "gp", "gs", "min", "mpg", "minPct", "q", "poss", "usg",
    "pts100", "tsPct", "fg2m", "fg2a", "fg2Pct", "fg3m", "fg3a", "fg3Pct", "fg3a100", "ftm", "fta", "ftPct", "ftr",
    "ast100", "tov100", "astTo", "unastPts100", "astdPct",
    "oreb100", "dreb100", "reb100", "stl100", "blk100",
    "astPct", "orbPct", "drbPct", "trbPct", "stlPct", "blkPct", "tovPct",
    "ortg", "drtg", "netRtg", "onOff",
    "bpm", "obpm", "dbpm",
]
# The numbers that get a percentile. Those in LOWER_IS_BETTER are turned over, so 100 is always the best.
PCT_FIELDS = [
    "ht", "wt", "minPct", "usg",
    "pts100", "tsPct", "fg2Pct", "fg3Pct", "fg3a100", "ftPct", "ftr",
    "ast100", "tov100", "astTo", "unastPts100",
    "oreb100", "dreb100", "reb100", "stl100", "blk100",
    "astPct", "orbPct", "drbPct", "trbPct", "stlPct", "blkPct", "tovPct",
    "netRtg", "onOff", "bpm", "obpm", "dbpm",
]
LOWER_IS_BETTER = ["tov100", "tovPct"]
# A percentage needs this many attempts before it is ranked: field -> (the attempts it is counted on, how many).
FLOORS = {"fg2Pct": ("fg2a", 25), "fg3Pct": ("fg3a", 25), "ftPct": ("fta", 15)}


def group_of(team_id: int, power: bool) -> str:
    if team_id == config.TEAM_ID:
        return "own"
    return "power" if power else "mid"


def average_leads(games: pd.DataFrame) -> dict:
    """{team_id: average lead in points}, taken as half the team's average margin."""
    margin = (games["pts"] - games["opp_pts"]).groupby(games["team_id"]).mean()
    return (margin / 2).to_dict()


def non_clean_minutes(season: season_mod.Season, raw_dir: Path) -> pd.DataFrame:
    """Box score minutes for the team-games whose lineups did not hold up, indexed by (game_id, team_id)."""
    wanted = sorted({g.game_id for team_floor in season.floors.values() for g in team_floor.games if not g.clean})
    columns = ["game_id", "team_id", "athlete_id", "minutes"]
    if not wanted:
        return pd.DataFrame(columns=columns).set_index(["game_id", "team_id"])
    box = source.read("player_box", raw_dir, columns=columns, filters=[("game_id", "in", wanted)])
    box = box.dropna(subset=["team_id", "athlete_id"])
    box = box.assign(game_id=box["game_id"].astype(int), team_id=box["team_id"].astype(int),
                     athlete_id=box["athlete_id"].astype(int),
                     minutes=pd.to_numeric(box["minutes"], errors="coerce").fillna(0.0))
    return box.set_index(["game_id", "team_id"]).sort_index()


def _number(value, digits: int | None = None):
    """A JSON-ready number: None for a blank, an int when it is whole."""
    if value is None or pd.isna(value):
        return None
    value = float(value)
    if digits is not None:
        value = round(value, digits)
    return int(value) if value.is_integer() else value


def player_row(line: dict, team_index: int, team_minutes: float, rate: dict, rating, bio) -> dict:
    """One player's row as a dict keyed by FIELDS."""
    fg2m, fg2a = line["fgm"] - line["fg3m"], line["fga"] - line["fg3a"]
    position = _number(rating["pos"], 2) if rating is not None else None
    row = {
        "id": line["id"], "name": line["name"], "team": team_index,
        "pos": bpm.label(position), "posNum": position,
        "role": _number(rating["role"], 2) if rating is not None else None,
        "listed": line.get("pos"),
        "cls": bio["cls"] if bio is not None and isinstance(bio["cls"], str) else None,
        "ht": _number(bio["height"], 1) if bio is not None else None,
        "wt": _number(bio["weight"], 0) if bio is not None else None,
        "home": (bio["hometown"] or None) if bio is not None else None,
        "photo": line.get("photo", 0),
        "minPct": round(100 * line["min"] / (team_minutes / 5), 1) if team_minutes else None,
        "fg2m": fg2m, "fg2a": fg2a,
        "fg3a100": build_league.per(line["fg3a"], line.get("poss")),
        "astTo": round(line["ast"] / line["tov"], 2) if line["tov"] else None,
        **rate,
    }
    rated = rating is not None and (line.get("poss") or 0) >= MIN_RATED_POSS
    for name in ("bpm", "obpm", "dbpm"):
        row[name] = _number(rating[name], RATING_DIGITS) if rated else None
    for name in FIELDS:
        row.setdefault(name, line.get(name))
    return row


def percentiles(rows: list[dict]) -> tuple[list, dict]:
    """A row of percentiles for each player, and how many rotation players each position's pool holds."""
    pools: dict = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if not row["q"] or row["pos"] is None:
            continue
        for name in PCT_FIELDS:
            floor_field, floor = FLOORS.get(name, (None, 0))
            if row[name] is not None and (floor_field is None or row[floor_field] >= floor):
                pools[row["pos"]][name].append(row[name])
    for by_field in pools.values():
        for values in by_field.values():
            values.sort()

    out = []
    for row in rows:
        ranks = []
        for name in PCT_FIELDS:
            floor_field, floor = FLOORS.get(name, (None, 0))
            pool = pools.get(row["pos"], {}).get(name, [])
            value = row[name]
            if value is None or len(pool) < 2 or (floor_field is not None and row[floor_field] < floor):
                ranks.append(None)
                continue
            below = bisect.bisect_left(pool, value)
            level = bisect.bisect_right(pool, value) - below
            rank = 100 * (below + 0.5 * level) / len(pool)        # players level with him count half
            ranks.append(int(round(100 - rank if name in LOWER_IS_BETTER else rank)))
        out.append(ranks)
    sizes = {position: sum(1 for row in rows if row["q"] and row["pos"] == position) for position in bpm.LABELS}
    return out, sizes


def build(raw_dir: Path = config.RAW_DIR, out_dir: Path = config.SITE_DATA,
          season: season_mod.Season | None = None, league_payload: dict | None = None) -> dict:
    season = season or season_mod.load(raw_dir)
    if league_payload is None:
        league_payload = json.loads(
            (out_dir / f"league_lite_shots_{config.SEASON_LABEL}.json").read_text(encoding="utf-8"))
    directory, floors = season.directory, season.floors
    games = season.games.set_index(["game_id", "team_id"]).sort_index()
    minutes = non_clean_minutes(season, raw_dir)
    leads = average_leads(season.games)
    average = float(season.ratings.attrs.get("average", 0.0))
    people = bios.read(raw_dir)

    teams, rows = [], []
    counts = {key: {"teams": 0, "players": 0, "rotation": 0} for key in GROUP_LABELS}
    for team in league_payload["teams"]:
        team_id = int(team["id"])
        group = group_of(team_id, bool(directory.loc[team_id, "power"]))
        lines = team["rosterStats"]
        teams.append({"id": team["id"], "abbrev": team["abbrev"], "name": team["name"], "conf": team["conf"],
                      "group": group, "rank": team.get("rank"), "adjNet": team.get("adjNet"), "gp": team["gp"]})
        counts[group]["teams"] += 1
        if not lines:
            continue
        team_floor = floors.get(team_id)
        chances = (rates.merged(rates.counted(team_floor), rates.estimated(team_id, team_floor, games, minutes))
                   if team_floor else {})
        table = pd.DataFrame(lines).set_index("id")
        table["pos"] = table["pos"] if "pos" in table else None
        team_minutes = float(table["min"].sum())
        ratings = None
        if "adjNet" in team:
            lead = float(leads.get(team_id, 0.0))
            ratings = bpm.estimate(table, float(team["adjNet"]), float(team["adjOff"]) - average, lead)
            # Every player with a possession counts toward the team's total, also the ones whose
            # rating the file leaves blank. Their part is kept on the team's row, so the rest can be checked.
            share = table["min"].astype(float) / (team_minutes / 5) if team_minutes else 0.0
            blank = table["poss"].fillna(0).astype(float) < MIN_RATED_POSS
            teams[-1]["bpmTotal"] = round(bpm.team_total(float(team["adjNet"]), lead), RATING_DIGITS)
            teams[-1]["bpmUnrated"] = round(float((ratings["bpm"] * share)[blank].sum()), RATING_DIGITS)
        for line in lines:
            athlete = int(line["id"])
            rows.append(player_row(
                line, len(teams) - 1, team_minutes, rates.player_rates(line, chances.get(athlete)),
                ratings.loc[line["id"]] if ratings is not None else None,
                people.loc[athlete] if athlete in people.index else None))
            counts[group]["players"] += 1
            counts[group]["rotation"] += 1 if line["q"] else 0

    ranks, pool_sizes = percentiles(rows)
    team_games = season.team_games
    rosters = config.raw_path("rosters", raw_dir)
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    payload = {
        "season": config.SEASON_LABEL,
        "meta": {
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": config.source_note("ESPN play-by-play, box scores and rosters via hoopR",
                                         "NCAA play-by-play, ESPN box scores and rosters via hoopR"),
            "scope": "Games between two Division I teams",
            "rostersUpdated": manifest.get(rosters.name, {}).get("source_updated", ""),
            "per": build_league.PER, "qualifiedShare": build_league.QUALIFIED_SHARE,
            "groups": {key: {"label": GROUP_LABELS[key], **counts[key]} for key in GROUP_LABELS},
            "powerConferences": sorted(set(directory.loc[directory["power"], "conf"])),
            "positions": {"labels": bpm.LABELS, "cuts": bpm.LABEL_CUTS, "pool": pool_sizes},
            "floors": {name: {"field": field, "min": least} for name, (field, least) in FLOORS.items()},
            "minRatedPoss": MIN_RATED_POSS,
            "lowerIsBetter": LOWER_IS_BETTER,
            "teamGames": len(team_games), "cleanTeamGames": sum(1 for g in team_games if g.clean),
        },
        "teams": teams,
        "fields": FIELDS,
        "players": [[row[name] for name in FIELDS] for row in rows],
        "pctFields": PCT_FIELDS,
        "pct": ranks,
    }
    path = out_dir / f"portal_pool_{config.SEASON_LABEL}.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return {"path": str(path), "payload": payload}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the hoopR files")
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="the site's data folder")
    args = parser.parse_args()
    result = build(args.raw, args.out)
    groups = result["payload"]["meta"]["groups"]
    print(f'wrote {result["path"]}: ' + ", ".join(f'{g["players"]} {g["label"]}' for g in groups.values()))


if __name__ == "__main__":
    main()
