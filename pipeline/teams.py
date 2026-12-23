"""Division I teams and their conferences, read from the season schedule.

ESPN's schedule gives a conference id to every Division I team and to nobody
else, so a team with a conference id is a Division I team. The conference
names come from the same file (the header ESPN puts on conference games).
"""
from __future__ import annotations

import pandas as pd

# The conferences Iowa State's staff treat as the power leagues: the power five
# as the term is used in the building, which includes the Big East.
POWER_CONFERENCES = ("ACC", "Big 12", "Big Ten", "SEC", "Big East")

TEAM_FIELDS = {
    "id": "id", "abbreviation": "abbr", "location": "name", "display_name": "display",
    "short_display_name": "short", "conference_id": "conf_id", "color": "color", "logo": "logo",
}


def directory(schedule: pd.DataFrame) -> pd.DataFrame:
    """One row per Division I team, indexed by ESPN team id.

    Columns: abbr ("ISU"), name ("Iowa State"), display ("Iowa State Cyclones"),
    short, conf_id, conf ("Big 12"), conf_name ("Big 12 Conference"), power,
    color and logo.
    """
    sides = []
    for side in ("home", "away"):
        columns = {f"{side}_{source}": name for source, name in TEAM_FIELDS.items()}
        sides.append(schedule[list(columns)].rename(columns=columns))
    teams = pd.concat(sides).dropna(subset=["conf_id"]).drop_duplicates("id")
    teams = teams.assign(id=teams["id"].astype(int), conf_id=teams["conf_id"].astype(int))

    named = schedule.dropna(subset=["groups_id"]).drop_duplicates("groups_id")
    short = dict(zip(named["groups_id"].astype(int), named["groups_short_name"]))
    full = dict(zip(named["groups_id"].astype(int), named["groups_name"]))
    teams["conf"] = teams["conf_id"].map(short).fillna("")
    teams["conf_name"] = teams["conf_id"].map(full).fillna("")
    teams["power"] = teams["conf"].isin(POWER_CONFERENCES)
    return teams.set_index("id").sort_values("name")
