"""Schedule-adjusted team ratings, and the opponent tiers built on them.

A team's raw points per 100 possessions depend on who it has played. The
adjusted ratings answer "how would this team score, and defend, against an
average Division I team on a neutral floor". Every team-game is one
observation of an offense against a defense:

    points per 100 = Division I average + offense - defense + home court

and all the offenses and defenses are solved together by weighted least
squares, each game weighted by its possessions. Every rating is pulled toward
average as if the team had also played PRIOR_GAMES average games, which keeps
a team with a handful of games from landing at the top or the bottom on a hot
or cold week.

The home court edge is measured first, in a fit with almost no pull toward
average, and then held fixed. Solving it together with the pulled ratings
overstates it: strong teams play most of their early games at home against
weak ones, and whatever strength the pull hides gets credited to the floor.

These are this site's own numbers. They are not the NET and not KenPom, and
the ranks will differ from both.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Games of exactly average play added to every team. Values from 2 to 3 predict
# held-out games equally well, and better than less or more: tools/rating_check.py.
PRIOR_GAMES = 2.5
# The pull used while measuring the home court edge: just enough to keep the
# fit solvable in the first days of a season.
LOOSE_PRIOR = 0.01
# Points per 100 possessions the home edge is allowed to be, each way. It has
# measured about 2 with a full schedule; the limits only matter in week one.
HOME_EDGE_LIMITS = (0.0, 4.0)

# Opponent tiers by rank in adjusted net rating: key, label, first rank, last rank.
TIERS = (
    ("vs_elite", "Top 50", 1, 50),
    ("vs_mid", "51-150", 51, 150),
    ("vs_weak", "151+", 151, None),
)


def tier_of(rank: int) -> str:
    for key, _, first, last in TIERS:
        if rank >= first and (last is None or rank <= last):
            return key
    return TIERS[-1][0]


def tier_table() -> list[dict]:
    """The tiers as the pages read them."""
    return [{"key": key, "label": label, "from": first, "to": last} for key, label, first, last in TIERS]


def fit(games: pd.DataFrame, prior_games: float = PRIOR_GAMES, home_edge: float | None = None) -> dict:
    """Solve the model on team-game rows and return its pieces.

    ``games`` needs team_id, opponent_team_id, pts, poss and loc ("Home",
    "Away" or "Neutral", from the team's side). The home edge is solved with
    everything else unless ``home_edge`` gives it.
    """
    rows = games[games["poss"] > 0]
    teams = sorted(set(rows["team_id"]) | set(rows["opponent_team_id"]))
    index = {team: i for i, team in enumerate(teams)}
    n = len(teams)
    offense = rows["team_id"].map(index).to_numpy()
    defense = rows["opponent_team_id"].map(index).to_numpy()
    home = rows["loc"].map({"Home": 1.0, "Away": -1.0}).fillna(0.0).to_numpy()
    weight = rows["poss"].to_numpy(dtype=float)
    rate = 100 * rows["pts"].to_numpy(dtype=float) / weight

    # Columns: one per offense, one per defense, the average and, when it is solved, the home edge.
    solve_edge = home_edge is None
    design = np.zeros((len(rows), 2 * n + (2 if solve_edge else 1)))
    at = np.arange(len(rows))
    design[at, offense] = 1.0
    design[at, n + defense] = -1.0
    design[:, 2 * n] = 1.0
    if solve_edge:
        design[:, 2 * n + 1] = home
    else:
        rate = rate - home_edge * home

    weighted = design * weight[:, None]
    penalty = np.zeros(design.shape[1])
    penalty[:2 * n] = prior_games * weight.mean()          # the average and the home edge are not pulled anywhere
    solution = np.linalg.solve(design.T @ weighted + np.diag(penalty), weighted.T @ rate)
    return {
        "teams": teams, "offense": solution[:n], "defense": solution[n:2 * n],
        "average": float(solution[2 * n]),
        "home_edge": float(solution[2 * n + 1]) if solve_edge else float(home_edge),
    }


def home_court(games: pd.DataFrame) -> float:
    """Points per 100 possessions a team gains at home, and loses on the road."""
    low, high = HOME_EDGE_LIMITS
    return float(min(high, max(low, fit(games, LOOSE_PRIOR)["home_edge"])))


def predict(model: dict, games: pd.DataFrame) -> np.ndarray:
    """The model's points per 100 for each team-game row; NaN where it has not seen a team."""
    index = {team: i for i, team in enumerate(model["teams"])}
    offense = games["team_id"].map(index)
    defense = games["opponent_team_id"].map(index)
    home = games["loc"].map({"Home": 1.0, "Away": -1.0}).fillna(0.0).to_numpy()
    known = (offense.notna() & defense.notna()).to_numpy()
    predicted = np.full(len(games), np.nan)
    predicted[known] = (model["average"] + model["offense"][offense[known].astype(int)]
                        - model["defense"][defense[known].astype(int)] + model["home_edge"] * home[known])
    return predicted


def adjusted(games: pd.DataFrame, prior_games: float = PRIOR_GAMES) -> pd.DataFrame:
    """One row per team, indexed by team id, best adjusted net rating first.

    adj_off: points scored per 100 possessions against an average defense.
    adj_def: points allowed per 100 against an average offense (lower is better).
    adj_net: the difference. rank: 1 is the best. tier: the key in TIERS a team
    falls in as an opponent.
    """
    model = fit(games, prior_games, home_court(games))
    table = pd.DataFrame({
        "adj_off": model["average"] + model["offense"],
        "adj_def": model["average"] - model["defense"],
        "adj_net": model["offense"] + model["defense"],
    }, index=pd.Index(model["teams"], name="team_id"))
    table = table.sort_values("adj_net", ascending=False)
    table["rank"] = np.arange(1, len(table) + 1)
    table["tier"] = [tier_of(rank) for rank in table["rank"]]
    table.attrs["average"] = model["average"]
    table.attrs["home_edge"] = model["home_edge"]
    return table
