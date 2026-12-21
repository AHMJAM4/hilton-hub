"""Player sizes, classes and hometowns from ESPN's rosters.

hoopR publishes every team's ESPN roster in one file per season, under the
same athlete ids as the play-by-play and the box scores. The file lists a
height, a weight, a class and a birthplace for nearly every player; birth
dates are almost never filled in, so age is not read.

A player's class is ESPN's word for it (Freshman to Senior). It is the
academic class a school lists, not a count of seasons played, and it says
nothing about a redshirt year or the eligibility a player has left.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from . import config

COLUMNS = ["athlete_id", "team_id", "height", "weight", "experience_display_value",
           "birth_place_city", "birth_place_state", "birth_place_country", "position_abbreviation"]
CLASSES = {"Freshman": "Fr", "Sophomore": "So", "Junior": "Jr", "Senior": "Sr"}
CLASS_ORDER = ["Fr", "So", "Jr", "Sr"]
# ESPN writes the country out for a player born outside the United States and "USA" for one born in it.
HOME_COUNTRIES = {"USA", "United States", "US"}
_HEIGHT = re.compile(r"^\s*(\d)'\s*(\d{1,2}(?:\.\d+)?)?")


def height_inches(text) -> float | None:
    """ESPN's height text (6' 4") in inches, or None when it is blank or not a height."""
    if not isinstance(text, str):
        return None
    match = _HEIGHT.match(text)
    if not match:
        return None
    inches = 12 * int(match.group(1)) + float(match.group(2) or 0)
    return inches if 60 <= inches <= 96 else None          # five feet to eight feet


def _text(value) -> str:
    return value.strip() if isinstance(value, str) and value.strip() not in ("", "NA") else ""


def hometown(city, state, country) -> str:
    """"Ames, IA" for a player born in the United States, "Vilnius, Lithuania" for one born abroad."""
    city, state, country = _text(city), _text(state), _text(country)
    region = country if country and country not in HOME_COUNTRIES else state
    return ", ".join(part for part in (city, region) if part)


def read(raw_dir: Path = config.RAW_DIR) -> pd.DataFrame:
    """One row per athlete id: height (inches), weight (pounds), cls ("Fr" to "Sr") and hometown.

    A value ESPN leaves out is None (an empty string for the hometown). A player
    listed on two rosters keeps the row with the most filled in. The frame is
    empty when the roster file has not been downloaded.
    """
    path = config.raw_path("rosters", raw_dir)
    if not path.exists():
        return pd.DataFrame(columns=["height", "weight", "cls", "hometown"])
    rows = pd.read_parquet(path, columns=COLUMNS).dropna(subset=["athlete_id"])
    weight = pd.to_numeric(rows["weight"].astype(str).str.extract(r"(\d+(?:\.\d+)?)")[0], errors="coerce")   # "185 lbs"
    table = pd.DataFrame({
        "athlete_id": rows["athlete_id"].astype(int),
        "height": rows["height"].map(height_inches),
        "weight": weight.where((weight >= 120) & (weight <= 400)),
        "cls": rows["experience_display_value"].map(CLASSES),
        "hometown": [hometown(*place) for place in zip(
            rows["birth_place_city"], rows["birth_place_state"], rows["birth_place_country"])],
    })
    table["filled"] = (table[["height", "weight", "cls"]].notna().sum(axis=1) + (table["hometown"] != ""))
    table = table.sort_values("filled").drop_duplicates("athlete_id", keep="last")
    return table.drop(columns="filled").set_index("athlete_id")
