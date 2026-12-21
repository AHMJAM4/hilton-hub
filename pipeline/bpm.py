"""Box plus-minus for every player, with the position and offensive role it estimates on the way.

Box plus-minus (BPM) is Daniel Myers' published estimate of a player's impact
per 100 possessions from box score numbers alone. This module follows the
2.0 version as Basketball Reference describes it
(https://www.basketball-reference.com/about/bpm2.html), in four steps:

1. Position, on a scale from 1 (point guard) to 5 (center), from the player's
   share of his team's rebounds, steals, fouls, assists and blocks while he was
   in the game. The listed position counts as 50 more minutes, and each team's
   minutes are made to average 3.
2. Offensive role, from 1 (creator) to 5 (receiver), from his share of the
   team's assists and of its points above a low efficiency bar. Every player
   starts with 50 minutes at 4, and the team again averages 3.
3. A weighted sum of his numbers per 100 possessions. The weights slide with
   position (a rebound is worth more from a guard) and with role (a shot costs
   a creator less than a receiver).
4. One number added to everyone on a team, so that the team's players, weighted
   by minutes, add up to the team's rating.

What differs here from a pro table, and why the pages call it an estimate:

- The weights were fitted on NBA seasons. Nothing in them was refitted to
  college basketball.
- The team's rating is this site's schedule-adjusted net rating (ratings.py),
  measured against an average Division I team. So zero is an average Division I
  player, and a big line on a weak team is marked down by the team's rating.
- ESPN lists most college players as G, F or C only. Those start the position
  estimate at 1.5, 3.5 and 5.
- Possessions are the ones counted with the player on the floor, not an
  estimate from minutes.

A handful of minutes can produce any number. The pool file says how much a
player has played, and the pages hold small samples apart.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Position: intercept, then the weight on each share of the team's numbers.
POSITION = {"intercept": 2.130, "reb": 8.668, "stl": -2.486, "pf": 0.992, "ast": -3.536, "blk": 1.667}
ROLE = {"intercept": 6.000, "ast": -6.642, "threshold": -8.544}
PRIOR_MINUTES = 50.0          # minutes of listed position, and of role 4, added to every player
ROLE_PRIOR = 4.0
THRESHOLD_GAP = 0.33          # the bar for "threshold points": this far under the team's points per shot
LISTED = {"PG": 1.0, "SG": 2.0, "SF": 3.0, "PF": 4.0, "C": 5.0, "G": 1.5, "F": 3.5}
UNLISTED = 3.0
LOW, HIGH, MIDDLE = 1.0, 5.0, 3.0

# Weights at position 1 and position 5; a player in between gets the value in between.
BY_POSITION = {
    "bpm": {"pts": (0.860, 0.860), "fg3m": (0.389, 0.389), "ast": (0.580, 1.034), "tov": (-0.964, -0.964),
            "oreb": (0.613, 0.181), "dreb": (0.116, 0.181), "stl": (1.369, 1.008), "blk": (1.327, 0.703),
            "pf": (-0.367, -0.367)},
    "obpm": {"pts": (0.605, 0.605), "fg3m": (0.477, 0.477), "ast": (0.476, 0.476), "tov": (-0.579, -0.882),
             "oreb": (0.606, 0.422), "dreb": (-0.112, 0.103), "stl": (0.177, 0.294), "blk": (0.725, 0.097),
             "pf": (-0.439, -0.439)},
}
# Weights at role 1 (creator) and role 5 (receiver).
BY_ROLE = {
    "bpm": {"fga": (-0.560, -0.780), "fta": (-0.246, -0.343)},
    "obpm": {"fga": (-0.330, -0.472), "fta": (-0.145, -0.208)},
}
# A constant that is zero from position 3 up and falls in a line to this value at position 1.
POSITION_CONSTANT = {"bpm": -0.818, "obpm": -1.698}
# A constant that runs in a line from minus this at role 1 to plus this at role 5.
ROLE_CONSTANT = {"bpm": 2.774, "obpm": 0.860}
# A team that leads eases off: about 0.35 points per 100 possessions for each point of the
# lead, half of it charged to each side. The team's rating is raised by that much.
LEAD_EFFECT = 0.35 / 2

LABELS = ["PG", "SG", "SF", "PF", "C"]
LABEL_CUTS = [1.5, 2.5, 3.5, 4.5]       # under 1.5 is a point guard, 4.5 and up a center


def label(position) -> str | None:
    """The nearest position's name for a place on the 1 to 5 scale."""
    if position is None or pd.isna(position):
        return None
    return LABELS[int(np.searchsorted(LABEL_CUTS, float(position), side="right"))]


def _balance(values: np.ndarray, minutes: np.ndarray) -> np.ndarray:
    """Shift a team's values by one constant so their minutes-weighted mean is 3, inside 1 to 5.

    Clipping moves the mean again, so the shift is repeated until it settles.
    """
    if minutes.sum() <= 0:
        return np.clip(values, LOW, HIGH)
    shift = 0.0
    for _ in range(100):
        gap = MIDDLE - np.average(np.clip(values + shift, LOW, HIGH), weights=minutes)
        if abs(gap) < 1e-9:
            break
        shift += gap
    return np.clip(values + shift, LOW, HIGH)


def team_total(team_net: float, average_lead: float = 0.0) -> float:
    """What a team's box plus-minus adds up to: its rating, raised for the time it spent ahead."""
    return team_net + LEAD_EFFECT * average_lead


def _between(pair: tuple, place: np.ndarray) -> np.ndarray:
    """The weight for each player: pair[0] at 1, pair[1] at 5, a straight line between."""
    return pair[0] + (pair[1] - pair[0]) * (place - LOW) / (HIGH - LOW)


def estimate(lines: pd.DataFrame, team_net: float, team_off: float, average_lead: float = 0.0) -> pd.DataFrame:
    """Position, role, BPM, OBPM and DBPM for one team's players.

    lines: one row per player with min, poss (possessions on the floor), pts, fga, fta, fg3m,
        ast, tov, oreb, dreb, stl, blk, pf and pos (the listed position, or None).
    team_net: the team's schedule-adjusted net rating per 100 possessions.
    team_off: its adjusted offense per 100, measured from the Division I average.
    average_lead: its average lead over a game, in points (about half its average margin).

    A player with no minutes or no possessions gets a position from the listing
    alone and no rating.
    """
    stats = ["pts", "fga", "fta", "fg3m", "ast", "tov", "oreb", "dreb", "stl", "blk", "pf"]
    data = lines[["min", "poss", *stats]].astype(float)
    minutes = data["min"].to_numpy()
    team_minutes = minutes.sum()
    share = np.divide(minutes, team_minutes / 5, out=np.zeros_like(minutes), where=team_minutes > 0)
    team = data[stats].sum()

    def team_share(values: np.ndarray, total: float) -> np.ndarray:
        """A player's share of a team total, for the time he played: 0.2 is an even share."""
        if total <= 0:
            return np.zeros_like(share)
        return np.divide(values / total, share, out=np.zeros_like(share), where=share > 0)

    rebounds = (data["oreb"] + data["dreb"]).to_numpy()
    listed = lines["pos"].map(LISTED).fillna(UNLISTED).to_numpy(dtype=float)
    position = (POSITION["intercept"]
                + POSITION["reb"] * team_share(rebounds, team["oreb"] + team["dreb"])
                + POSITION["stl"] * team_share(data["stl"].to_numpy(), team["stl"])
                + POSITION["pf"] * team_share(data["pf"].to_numpy(), team["pf"])
                + POSITION["ast"] * team_share(data["ast"].to_numpy(), team["ast"])
                + POSITION["blk"] * team_share(data["blk"].to_numpy(), team["blk"]))
    position = (position * minutes + listed * PRIOR_MINUTES) / (minutes + PRIOR_MINUTES)
    position = _balance(position, minutes)

    shots = (data["fga"] + 0.44 * data["fta"]).to_numpy()
    team_shots = float(shots.sum())
    team_per_shot = float(team["pts"]) / team_shots if team_shots > 0 else 0.0
    threshold = data["pts"].to_numpy() - shots * (team_per_shot - THRESHOLD_GAP)
    role = (ROLE["intercept"]
            + ROLE["ast"] * team_share(data["ast"].to_numpy(), team["ast"])
            + ROLE["threshold"] * team_share(threshold, float(threshold.sum())))
    role = (role * minutes + ROLE_PRIOR * PRIOR_MINUTES) / (minutes + PRIOR_MINUTES)
    role = _balance(role, minutes)

    possessions = data["poss"].to_numpy()
    rated = (minutes > 0) & (possessions > 0)
    scale = np.divide(100.0, possessions, out=np.zeros_like(possessions), where=rated)
    per100 = {name: data[name].to_numpy() * scale for name in stats}
    # Points are moved by the team's shooting: what the player scored over what an average
    # shooter on his team would have, on a base of one point per shot.
    per100["pts"] = (data["pts"].to_numpy() - shots * team_per_shot + shots) * scale

    out = pd.DataFrame({"pos": position, "role": role}, index=lines.index)
    targets = {"bpm": team_total(team_net, average_lead), "obpm": team_off + LEAD_EFFECT * average_lead / 2}
    for name in ("bpm", "obpm"):
        raw = sum(_between(pair, position) * per100[stat] for stat, pair in BY_POSITION[name].items())
        raw = raw + sum(_between(pair, role) * per100[stat] for stat, pair in BY_ROLE[name].items())
        raw = raw + POSITION_CONSTANT[name] * np.clip((MIDDLE - position) / (MIDDLE - LOW), 0.0, None)
        raw = raw + ROLE_CONSTANT[name] * (role - MIDDLE) / (HIGH - MIDDLE)
        rated_share = np.where(rated, share, 0.0)
        # One constant for the team: its players, weighted by their share of the minutes, add up to its rating.
        constant = (targets[name] - float((raw * rated_share).sum())) / rated_share.sum() if rated_share.sum() > 0 else 0.0
        out[name] = np.where(rated, raw + constant, np.nan)
    out["dbpm"] = out["bpm"] - out["obpm"]
    return out
