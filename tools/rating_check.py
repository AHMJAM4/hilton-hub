"""How well do the adjusted ratings predict games they have not seen?

    python tools/rating_check.py            # from the repo root, after a pipeline run

Holds out a tenth of the games at a time, fits the ratings on the rest and
predicts each held-out team's points per 100 possessions. Prints the typical
miss for several settings of ratings.PRIOR_GAMES, so the setting can be
re-checked as the season fills in. A lower number is better; differences under
0.05 are noise.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import ratings, season as season_mod  # noqa: E402

FOLDS = 10
PRIORS = (0.5, 1, 2, 2.5, 3, 4, 6, 8)


def typical_miss(games, prior_games: float, home_edge: float) -> float:
    squared = weight = 0.0
    for fold in range(FOLDS):
        held_out = games["fold"] == fold
        model = ratings.fit(games[~held_out], prior_games, home_edge)
        test = games[held_out]
        predicted = ratings.predict(model, test)
        seen = ~np.isnan(predicted)
        possessions = test["poss"].to_numpy(dtype=float)[seen]
        actual = 100 * test["pts"].to_numpy(dtype=float)[seen] / possessions
        squared += float((possessions * (actual - predicted[seen]) ** 2).sum())
        weight += float(possessions.sum())
    return (squared / weight) ** 0.5


def main() -> None:
    games = season_mod.load().games
    games = games[games["poss"] > 0].copy()
    game_ids = np.array(sorted(games["game_id"].unique()))
    fold_of = dict(zip(game_ids, np.random.default_rng(7).integers(0, FOLDS, size=len(game_ids))))
    games["fold"] = games["game_id"].map(fold_of)       # both sides of a game are held out together

    home_edge = ratings.home_court(games)
    print(f"{len(game_ids)} games, home edge {home_edge:.2f} points per 100 possessions each way")
    print(f"in use: PRIOR_GAMES = {ratings.PRIOR_GAMES}")
    for prior_games in PRIORS:
        print(f"  prior of {prior_games:>4} games: typical miss {typical_miss(games, prior_games, home_edge):.3f}")


if __name__ == "__main__":
    main()
