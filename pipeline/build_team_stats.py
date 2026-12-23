"""Write team_stats_<season>.json: every Division I team's numbers, split several ways.

The in-season page ranks Iowa State's splits against the same split for every
other team (home, away, neutral, each half, and by the strength of the
opponent), reads the Division I averages from the ``all`` slice, and shows an
upcoming opponent's four factors from its row there.

``slices`` counts every possession. ``competitive`` is the same table with
garbage time left out (the plays the feed marks as garbage time), for the
page's "Low-Lev: Dropped" view. Whole-game slices in ``slices`` are built from
the official box scores; the half slices and everything in ``competitive``
have to be counted from the play-by-play (splits.py), so a team's two halves
can differ from its whole-game row by a play or two.

Rates are fractions (0.512), ratings are points per 100 possessions, and
possessions are counted from the play-by-play.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, ratings, season as season_mod

TOTALS = ["poss", "pts", "fga", "fgm", "fg3a", "fg3m", "fta", "tov", "orb", "drb"]
SUMMED = [*TOTALS, *(f"opp_{name}" for name in TOTALS)]

# Columns kept in every slice but ``all``: what the splits panel shows.
LEAN = ["NET_RATING", "OFF_RATING", "DEF_RATING", "EFG_PCT", "TM_TOV_PCT", "OREB_PCT", "OPP_EFG_PCT", "OPP_TOV_PCT"]
# Ranked in the ``all`` slice; True where a higher number is better.
RANKED = {
    "OFF_RATING": True, "DEF_RATING": False, "NET_RATING": True, "EFG_PCT": True, "TM_TOV_PCT": False,
    "OREB_PCT": True, "DREB_PCT": True, "OPP_EFG_PCT": False, "OPP_TOV_PCT": True,
}
RATINGS = {"OFF_RATING", "DEF_RATING", "NET_RATING", "PACE"}
HALVES = {"first_half": 1, "second_half": 2}
LOCATIONS = {"home": "Home", "away": "Away", "neutral": "Neutral"}


def totals(rows: pd.DataFrame, by_game: bool) -> pd.DataFrame:
    """Sums for each team over ``rows``, with gp and, for whole games, wins."""
    summed = rows.groupby("team_id")[SUMMED].sum()
    summed["gp"] = rows.groupby("team_id")["game_id"].nunique()
    if by_game:
        summed["w"] = rows.groupby("team_id")["team_winner"].sum().astype(int)
    return summed


def rates(t: pd.DataFrame) -> pd.DataFrame:
    """The pages' rate columns from a table of sums. A rate with nothing to divide by is left empty."""
    def over(part, whole):
        return (part / whole).where(whole > 0)

    out = pd.DataFrame(index=t.index)
    out["OFF_RATING"] = 100 * over(t["pts"], t["poss"])
    out["DEF_RATING"] = 100 * over(t["opp_pts"], t["opp_poss"])
    out["NET_RATING"] = out["OFF_RATING"] - out["DEF_RATING"]
    out["PACE"] = over((t["poss"] + t["opp_poss"]) / 2, t["gp"])
    for prefix, mine, theirs in (("", "", "opp_"), ("OPP_", "opp_", "")):
        fga = t[mine + "fga"]
        out[prefix + "EFG_PCT"] = over(t[mine + "fgm"] + 0.5 * t[mine + "fg3m"], fga)
        out[prefix + "TS_PCT"] = over(t[mine + "pts"], 2 * (fga + 0.44 * t[mine + "fta"]))
        out[("TM_" if not prefix else prefix) + "TOV_PCT"] = over(t[mine + "tov"], t[mine + "poss"])
        out[prefix + "OREB_PCT"] = over(t[mine + "orb"], t[mine + "orb"] + t[theirs + "drb"])
        out[prefix + "FTA_RATE"] = over(t[mine + "fta"], fga)
        out[prefix + "FG3A_RATE"] = over(t[mine + "fg3a"], fga)
        out[prefix + "FG3_PCT"] = over(t[mine + "fg3m"], t[mine + "fg3a"])
    out["DREB_PCT"] = 1 - out["OPP_OREB_PCT"]
    return out


def _value(name: str, value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    return round(float(value), 1 if name in RATINGS else 4)


def slice_rows(rows: pd.DataFrame, columns: list | None = None, by_game: bool = True) -> list[dict]:
    """One record per team with a game in ``rows``. ``columns`` trims the rate columns kept."""
    if rows.empty:
        return []
    summed = totals(rows, by_game)
    table = rates(summed)
    keep = columns or list(table.columns)
    records = []
    for team_id in summed.index:
        record = {"TEAM_ID": int(team_id), "GP": int(summed.at[team_id, "gp"])}
        if by_game:
            record["W"] = int(summed.at[team_id, "w"])
            record["L"] = record["GP"] - record["W"]
        for name in keep:
            value = _value(name, table.at[team_id, name])
            if value is not None:
                record[name] = value
        records.append(record)
    return records


def add_ranks(records: list[dict]) -> None:
    for name, higher_is_better in RANKED.items():
        have = [r for r in records if r.get(name) is not None]
        have.sort(key=lambda r: r[name], reverse=higher_is_better)
        for place, record in enumerate(have, start=1):
            record[f"{name}_RANK"] = place


def build(out_dir: Path = config.SITE_DATA, season: season_mod.Season | None = None) -> dict:
    season = season or season_mod.load()
    directory, rated = season.directory, season.ratings
    tier_of = rated["tier"].to_dict()

    games = season.games.assign(tier=season.games["opponent_team_id"].map(tier_of))
    parts = season.parts.assign(tier=season.parts["opponent_team_id"].map(tier_of))
    competitive = parts[parts["competitive"]]

    def split(rows: pd.DataFrame, by_game: bool) -> dict:
        """Every slice but the halves and ``all``, from whole games or from game parts."""
        out = {key: slice_rows(rows[rows["loc"] == where], LEAN, by_game) for key, where in LOCATIONS.items()}
        out.update({key: slice_rows(rows[rows["tier"] == key], LEAN, by_game) for key, *_ in ratings.TIERS})
        return out

    everything = slice_rows(games)
    for record in everything:
        team = directory.loc[record["TEAM_ID"]]
        rating = rated.loc[record["TEAM_ID"]]
        record.update({
            "TEAM_ABBREVIATION": team["abbr"], "TEAM_NAME": team["name"], "CONF": team["conf"],
            "ADJ_OFF": round(float(rating["adj_off"]), 1), "ADJ_DEF": round(float(rating["adj_def"]), 1),
            "ADJ_NET": round(float(rating["adj_net"]), 1), "ADJ_RANK": int(rating["rank"]),
            "TIER": rating["tier"],
        })
    add_ranks(everything)

    slices = {"all": everything, **split(games, by_game=True)}
    slices.update({key: slice_rows(parts[parts["half"] == half], LEAN, by_game=False) for key, half in HALVES.items()})
    garbage_free = {"all": slice_rows(competitive, LEAN, by_game=False), **split(competitive, by_game=False)}
    garbage_free.update({key: slice_rows(competitive[competitive["half"] == half], LEAN, by_game=False)
                         for key, half in HALVES.items()})

    low = int(parts.loc[~parts["competitive"], "poss"].sum())
    payload = {
        "season": config.SEASON_LABEL,
        "meta": {
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": config.source_note("ESPN box scores and play-by-play via hoopR",
                                         "ESPN box scores and NCAA play-by-play via hoopR"),
            "scope": "Games between two Division I teams",
            "teams": int(len(everything)),
            "games": int(games["game_id"].nunique()),
            "garbageTimeShare": round(low / max(1, int(parts["poss"].sum())), 4),
            "tiers": ratings.tier_table(),
            "ratings": {
                "note": "Opponent tiers use this site's own schedule-adjusted net rating, not the NET or KenPom.",
                "priorGames": ratings.PRIOR_GAMES,
                "homeEdge": round(float(rated.attrs["home_edge"]), 2),
                "average": round(float(rated.attrs["average"]), 1),
            },
        },
        "slices": slices,
        "competitive": garbage_free,
    }
    path = out_dir / f"team_stats_{config.SEASON_LABEL}.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return {"path": str(path), "payload": payload}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="folder to write the page file into")
    args = parser.parse_args()
    result = build(args.out)
    print("wrote", result["path"], "with", result["payload"]["meta"]["teams"], "teams")


if __name__ == "__main__":
    main()
