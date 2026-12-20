"""Write the roster into the files the pages read, with ESPN headshots.

- players_index.json: one row per current player, marked onRoster (offseason board).
- lineup_data_<season>.json: playerXref, keyed by short name (in-season page).
- team_data_<season>.json and team_data.json: nameLookup, short name to full name
  (build_team_data adds the season tables to the same two files).

The roster is everyone listed in the team's box scores this season. Headshot
links are the ones ESPN publishes in its box scores, so a player ESPN has no
photo for keeps a blank tile.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config, source


def slugify(name: str) -> str:
    """Same rule the pages use to turn a name into a player id."""
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", name.lower().strip()))


def roster(raw_dir: Path = config.RAW_DIR) -> list[dict]:
    """Current players, most minutes first."""
    games = [g.id for g in source.team_games(source.read("schedule", raw_dir)) if g.final]
    box = source.game_rows("player_box", games, raw_dir)
    box = box[box["team_id"].astype(int) == config.TEAM_ID].sort_values("game_date")
    minutes = pd.to_numeric(box["minutes"], errors="coerce").fillna(0)
    box = box.assign(_min=minutes, _played=(minutes > 0).astype(int))
    players = []
    for athlete_id, rows in box.groupby("athlete_id"):
        last = rows.iloc[-1]
        photo = next((h for h in reversed(rows["athlete_headshot_href"].tolist()) if isinstance(h, str) and h), None)
        players.append({
            "id": slugify(last["athlete_display_name"]),
            "espnId": int(athlete_id),
            "name": last["athlete_display_name"],
            "shortName": last["athlete_short_name"],
            "jersey": str(last["athlete_jersey"]) if pd.notna(last["athlete_jersey"]) else "",
            "position": last["athlete_position_name"] if pd.notna(last["athlete_position_name"]) else "",
            "photoUrl": photo,
            "gp": int(rows["_played"].sum()),
            "gs": int(rows["starter"].fillna(False).astype(bool).sum()),
            "min": int(rows["_min"].sum()),
        })
    return sorted(players, key=lambda p: (-p["min"], p["name"]))


def _load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default


def _save(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def build(raw_dir: Path = config.RAW_DIR, out_dir: Path = config.SITE_DATA) -> dict:
    players = roster(raw_dir)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Offseason board. Rows for other players (the portal pool, once it exists) are kept.
    index_path = out_dir / "players_index.json"
    current = {p["id"] for p in players}
    index = [row for row in _load(index_path, []) if row.get("id") not in current and not row.get("onRoster")]
    for p in players:
        index.append({
            "id": p["id"], "espnId": p["espnId"], "name": p["name"], "jersey": p["jersey"],
            "position": p["position"], "team": config.TEAM_NAME, "conf": config.CONFERENCE,
            "class": None, "heightIn": None, "heightDisplay": None,
            "overallRank": None, "positionalRank": None, "tier": None, "tierLabel": None, "rankWithinTier": None,
            "availabilitySimple": "unknown", "availabilityNote": "",
            "onRoster": True, "photoUrl": p["photoUrl"], "photoAttempted": True,
        })
    _save(index_path, index)

    lineup_path = out_dir / f"lineup_data_{config.SEASON_LABEL}.json"
    lineup = _load(lineup_path, {})
    lineup["meta"] = {**lineup.get("meta", {}), "season": config.SEASON_LABEL, "focusTeam": config.TEAM_ABBR,
                      "focusTeamId": config.TEAM_ID, "fetched_at": now}
    lineup["playerXref"] = {
        p["shortName"]: {"id": p["id"], "espnId": p["espnId"], "name": p["name"], "photoUrl": p["photoUrl"],
                         "position": p["position"], "overallRank": None}
        for p in players
    }
    for key in ("duos", "trios", "quads", "fiveman"):
        lineup.setdefault(key, [])
    _save(lineup_path, lineup)

    # The pages look a name up as typed and in lower case, by full and by short name.
    lookup = {}
    for p in players:
        for key in (p["name"], p["shortName"]):
            lookup[key] = p["name"]
            lookup[key.lower()] = p["name"]
    for name in (f"team_data_{config.SEASON_LABEL}.json", "team_data.json"):
        path = out_dir / name
        team = _load(path, {})
        team["nameLookup"] = lookup
        _save(path, team)

    return {"players": players, "without_photo": [p["name"] for p in players if not p["photoUrl"]]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR)
    parser.add_argument("--out", type=Path, default=config.SITE_DATA)
    args = parser.parse_args()
    result = build(args.raw, args.out)
    for p in result["players"]:
        print(f'{p["jersey"]:>2}  {p["name"]:<24} {p["position"]:<8} {p["gp"]:>2} gp {p["min"]:>4} min  photo: {"yes" if p["photoUrl"] else "no"}')
    print("no ESPN photo:", result["without_photo"] or "none")


if __name__ == "__main__":
    main()
