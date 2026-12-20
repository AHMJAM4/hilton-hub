"""Shot zones: the rule the shot chart page uses, for league benchmarks.

This mirrors classifyCbbZone in site/js/shot-charts.js. A benchmark is only
comparable when both sides sort shots the same way, so change the two together.
Distances are tenths of a foot from the basket: x across the floor, y out
toward half court. The boundaries are still the NBA-shaped ones the pages were
built with (see docs/port_notes.md).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ZONES = [
    "Restricted Area", "Paint (Non-RA)", "Left Baseline Mid", "Right Baseline Mid",
    "Left Elbow / Wing Mid", "Right Elbow / Wing Mid", "Top of Key Mid",
    "Left Corner 3", "Right Corner 3", "Left Wing 3", "Right Wing 3", "Top of Key 3",
]


def classify(x: pd.Series, y: pd.Series, dist: pd.Series, val: pd.Series) -> pd.Series:
    two = val == 2
    conditions = [
        dist <= 4,
        two & (x.abs() <= 80) & (y <= 142.5),
        two & (x < -75) & (y <= 115),
        two & (x > 75) & (y <= 115),
        two & (x < -55),
        two & (x > 55),
        two,
        (y <= 92.5) & (x <= -220),
        (y <= 92.5) & (x >= 220),
        x < -85,
        x > 85,
    ]
    return pd.Series(np.select(conditions, ZONES[:-1], default=ZONES[-1]), index=x.index)


def located(shots: pd.DataFrame) -> pd.DataFrame:
    """The shots the feed has a spot for, with their ``zone`` and ``made``.

    ``shots`` needs coordinate_x_raw, coordinate_y_raw, points_attempted,
    shot_distance and scoring_play. Other columns are carried through.
    """
    x = ((shots["coordinate_x_raw"].astype(float) - 25) * 10).round()
    y = (shots["coordinate_y_raw"].astype(float) * 10).round()
    keep = x.abs().le(250) & y.between(-60, 940)        # drops rows the feed has no spot for
    val = shots["points_attempted"].where(shots["points_attempted"] == 3, 2)
    zone = classify(x[keep], y[keep], shots.loc[keep, "shot_distance"].fillna(99).round(), val[keep])
    return shots[keep].assign(zone=zone, made=shots.loc[keep, "scoring_play"].astype(bool))


def league_benchmarks(shots: pd.DataFrame) -> dict:
    """Field goal percentage by zone over every shot in ``shots``."""
    spots = located(shots)
    table = spots.groupby("zone")["made"].agg(["sum", "count"])
    return {
        "pct": {z: round(float(table.loc[z, "sum"] / table.loc[z, "count"]), 4) for z in ZONES if z in table.index},
        "attempts": {z: int(table.loc[z, "count"]) for z in ZONES if z in table.index},
        "games": int(spots["game_id"].nunique()),
    }
