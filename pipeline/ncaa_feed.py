"""The NCAA's own play-by-play, put into the shape the steps read.

ESPN's college play-by-play carried no substitutions and no shot locations
before February 12, 2025, so the first three months of 2024-25 cannot be built
from it: no lineups, no on/off numbers, no shot maps. The NCAA's play-by-play
(stats.ncaa.org) has both for every game of that season, and hoopR publishes it
beside the ESPN files, one file per season, with a file of shot locations.

convert() reads those two files and writes one play-by-play file with the
columns the steps read from ESPN's, so every step runs unchanged:

- Teams and players get ESPN's ids. A game is tied to ESPN's by hoopR's own
  game id column; its two sides are told apart by whose box score carries their
  players' names (the final score when there are none); a player is found by
  name, read from the play's own words, in that team's ESPN box scores. The box
  scores, schedule and rosters stay ESPN's, so ids, photos and season lines are
  the same as in every other season.
- Rows that share a clock reading are put in the order they happened. The file
  does not keep that order (a rebound can sit above the miss it follows) and
  has no sequence number, but every row carries the score at its moment. So
  the rows are sorted by that score, and among the orders the score allows the
  one that reads as basketball wins: free throws by their number, a rebound
  after a miss, the team with the ball shooting or losing it. The file's own
  order is kept whenever it reads as well as any other.
- "Enters Game" and "Leaves Game" rows become substitution rows, which the
  stint tracker (stints.py) applies to the box score's starters as it does for
  an ESPN game. A game whose rebuilt minutes do not match the box score is
  still caught there.
- Possessions are numbered by the rule hoopR uses on ESPN's rows: a field goal
  attempt, a free throw, a turnover or a rebound names the team with the ball,
  and a possession runs until such a play is the other team's or the period
  ends. How a possession started, the seconds into it, transition, clutch and
  garbage time follow the rules of the sportsdataverse project (the makers of
  hoopR), which are the ones behind those columns in ESPN's files.
- Each shot takes its spot from the shot file: the same game, period, clock,
  result and value, and failing that the same shooter in game order. The file
  gives a spot to the nearest hundredth of the floor's length and width, which
  is coarser than a foot one way and finer the other. Rounding that straight
  to ESPN's whole feet would move shots across zone lines one way more than
  the other (too many at the rim), so each shot is first placed at a fixed
  point inside its own grid cell, the same in every run, and then rounded as
  ESPN rounds. Zone shares then agree with ESPN's on the games both feeds
  cover. A shot the file has no row for is left without a spot.

The scorer's words on a shot (driving, pullup, step back, floating, turnaround,
alley oop, hook) are carried as they are. As in ESPN's feed they are there only
where a scorer chose to add them.
"""
from __future__ import annotations

import argparse
import difflib
import itertools
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

PBP_COLUMNS = [
    "contest_id", "espn_game_id", "home", "away", "period", "clock", "game_seconds", "home_score", "away_score",
    "event_team", "event_description", "event_type", "event_result", "shot_value", "player_1", "player_2",
    "player_1_id",
]
SHOT_COLUMNS = ["contest_id", "period", "sec_left", "made", "point_value", "shooter_player_id", "shot_x", "shot_y"]

FIELD_GOAL_TYPES = ("Two Point Jumper", "Three Point Jumper", "Layup", "Dunk", "Hook", "Tip In")
REBOUND_TYPES = ("Offensive Rebound", "Defensive Rebound", "Deadball Rebound")
SHOT_FAMILY = {"Two Point Jumper": "jump_shot", "Three Point Jumper": "jump_shot", "Layup": "layup",
               "Dunk": "dunk", "Hook": "hook", "Tip In": "tip"}
# The play type ESPN's file would carry for each kind of row. The steps read a
# handful of these by name (possessions.py, stints.py, build_shot_charts.py).
TYPE_TEXT = {
    "Two Point Jumper": "JumpShot", "Three Point Jumper": "JumpShot", "Layup": "LayUpShot", "Dunk": "DunkShot",
    "Hook": "HookShot", "Tip In": "TipShot", "Free Throw": "MadeFreeThrow",
    "Offensive Rebound": "Offensive Rebound", "Defensive Rebound": "Defensive Rebound",
    "Deadball Rebound": "Dead Ball Rebound", "Turnover": "Lost Ball Turnover", "Steal": "Steal",
    "Blocked Shot": "Block Shot", "Commits Foul": "PersonalFoul", "Draw Foul": "Foul Drawn",
    "Enters Game": "Substitution", "Leaves Game": "Substitution",
    "End Period": "End Period", "End Game": "End Game",
}
# A scorer's word on a shot -> the column ESPN's file keeps it in.
SHOT_WORDS = {"is_driving": "driving", "is_pullup": "pullup", "is_step_back": "stepback", "is_floater": "floating",
              "is_turnaround": "turnaround", "is_alley_oop": "alleyoop", "is_tip": "tipin"}
SHOT_WORDS_NEVER = ("is_fadeaway", "is_running", "is_cutting", "is_putback_type", "is_bank", "is_reverse",
                    "is_finger_roll")
FOUL_CLASSES = (                         # the first that matches wins
    (r"\bflagrant2\b", "flagrant_2"), (r"\bflagrant1\b", "flagrant_1"),
    (r"(?i)technical\b|\bunsportsmanlike\b", "technical"), (r"\bshooting\b", "shooting"),
    (r"\blooseball\b", "loose_ball"), (r"\bdouble\b", "double_personal"), (r"\bintentional\b", "intentional"),
    (r"^foul offensive\b", "offensive"), (r"^foul personal\b", "personal"),
)
TURNOVER_TYPES = {
    "badpass": "bad_pass", "lostball": "lost_ball", "offensive": "offensive_foul", "travel": "traveling",
    "outofbounds": "out_of_bounds", "shotclock": "shot_clock", "dribbling": "dribbling", "10sec": "ten_seconds",
    "5sec": "five_seconds", "3sec": "three_seconds", "offensivegoaltending": "offensive_goaltending",
    "laneviolation": "lane_violation", "other": "unspecified",
}
NON_SHOOTING_FOULS = ("personal", "take", "transition_take", "loose_ball", "blocking", "clear_path", "inbound")
LIVE_STARTS = ("after_made_fg", "after_made_ft", "after_def_rebound", "after_live_ball_turnover")
STEAL_LINK_SECONDS = 24         # a steal belongs to a turnover at most this far from it
FREE_THROW_GAP = 5.0            # free throws this close together are one trip
TRANSITION_SECONDS = 10.0       # first shot this soon after the ball changed hands
SPOT_GRID = (0.5, 0.94)         # the shot file's grid in feet: across the floor and along it
CLUTCH_SECONDS, CLUTCH_MARGIN = 300.0, 5
GARBAGE_BANDS = ((600.0, 25), (300.0, 20), (120.0, 15))     # (seconds left at most, margin at least)
HALF_SECONDS, OVERTIME_SECONDS, REGULATION_PERIODS = 1200.0, 300.0, 2
NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
MIN_NAME_MATCH = 0.72           # how alike two names must be when they are not the same


# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------

def name_key(name: str) -> str:
    """A player's name in one plain spelling: "C.J. Walker Jr." and "CJ.WALKER.JR" both give "cj walker jr"."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower().strip()
    # Where the file writes FIRST.LAST a dot stands for a space; in a name with spaces it is an initial's.
    text = text.replace(".", "") if " " in text else text.replace(".", " ")
    text = re.sub(r"['`]", "", text)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())


def bare(key: str) -> str:
    """A name key without its Jr., II or III. Two teammates can differ in nothing else, so it is the second thing tried."""
    words = key.split()
    while len(words) > 1 and words[-1] in NAME_SUFFIXES:
        words.pop()
    return " ".join(words)


def _alike(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def _same_person(a: str, b: str) -> bool:
    """Do two spellings look like one player: the same surname, one name inside the other, or nearly the same letters?"""
    a, b = bare(a), bare(b)
    first, second = a.split(), b.split()
    if not first or not second:
        return False
    return (first[-1] == second[-1] or set(first) <= set(second) or set(second) <= set(first)
            or _alike(a, b) >= MIN_NAME_MATCH)


def player_ids(named: pd.DataFrame, box: pd.DataFrame) -> tuple[dict, list]:
    """ESPN's athlete id for every name a team's play-by-play uses, and the names it could not place.

    named: one row for each (game_id, team_id, name_key) in the play-by-play, with the points it gives that name.
    box: ESPN's player box scores with a ``key`` column (name_key of the display name).

    A name is first looked for among the names in that team's box scores: as written, then without
    a Jr. or III, then with its spaces closed up or its words in another order. A name that is still
    not there (a nickname in one source, a misspelling in one game's roster) is placed by the games
    themselves: the box score player of that team who has no name of their own in the games where
    it appears, played in them, and scored what the play-by-play gives the name.
    """
    box = box.dropna(subset=["team_id", "athlete_id"])
    box = box.assign(minutes=box["minutes"].fillna(0))
    appearances = box.groupby(["team_id", "key", "athlete_id"])["minutes"].agg(["sum", "size"]).reset_index()
    # Where one spelling fits two box score entries of a team, the one who played more comes first.
    appearances = appearances.sort_values(["sum", "size"], ascending=False)
    by_team = {team: part for team, part in appearances.groupby("team_id")}

    ids = {}
    for team, part in named.groupby("team_id"):
        known = by_team.get(team)
        if known is None:
            continue
        exact, plain, squeezed, shuffled = {}, {}, {}, {}
        for key, athlete in zip(known["key"], known["athlete_id"]):
            exact.setdefault(key, athlete)
            plain.setdefault(bare(key), athlete)
            squeezed.setdefault(bare(key).replace(" ", ""), athlete)
            shuffled.setdefault(frozenset(bare(key).split()), athlete)
        for key in part["name_key"].unique():
            short = bare(key)
            athlete = (exact.get(key) or plain.get(short) or squeezed.get(short.replace(" ", ""))
                       or shuffled.get(frozenset(short.split())))
            if athlete is not None:
                ids[(team, key)] = int(athlete)

    pairs = pd.MultiIndex.from_arrays([named["team_id"], named["name_key"]])
    named = named.assign(athlete_id=pd.Series(ids, dtype="float64").reindex(pairs).to_numpy() if ids else np.nan)
    left = named[named["athlete_id"].isna()]
    if left.empty:
        return ids, []
    games_of = left.groupby(["team_id", "name_key"])["game_id"].nunique()
    # Who else is in that team's box score for those games, without a name of their own there?
    others = box[["game_id", "team_id", "athlete_id", "key", "points", "minutes"]]
    placed = named.dropna(subset=["athlete_id"])[["game_id", "team_id", "athlete_id"]].assign(placed=True)
    others = others.merge(placed, on=["game_id", "team_id", "athlete_id"], how="left")
    others = others[others["placed"].isna()].rename(columns={"key": "box_key", "points": "box_points"})
    both = left.drop(columns="athlete_id").merge(others, on=["game_id", "team_id"])
    both["played"] = both["minutes"] > 0
    both["same"] = both["played"] & both["points"].eq(both["box_points"])
    both["scored"] = both["same"] & both["points"].gt(0)
    scores = both.groupby(["team_id", "name_key", "athlete_id", "box_key"]).agg(
        games=("game_id", "nunique"), played=("played", "sum"), same=("same", "sum"),
        scored=("scored", "sum")).reset_index()
    scores["alike"] = [_alike(a, b) for a, b in zip(scores["name_key"], scores["box_key"])]
    scores = scores.sort_values(["scored", "same", "alike"], ascending=False)
    in_games = {pair: set(games) for pair, games in left.groupby(["team_id", "name_key"])["game_id"]}
    claimed = {}                    # (team, athlete) -> games in which a name has taken them
    for row in scores.itertuples(index=False):
        pair = (row.team_id, row.name_key)
        if pair in ids:
            continue
        by_name = _same_person(row.name_key, row.box_key)
        by_games = row.played >= 3 and row.same >= 0.75 * row.played and row.scored >= 2
        if row.games < 0.8 * games_of[pair] or not (by_name or by_games):
            continue
        if claimed.get((row.team_id, row.athlete_id), set()) & in_games[pair]:
            continue                # two names in one game cannot be one player
        ids[pair] = int(row.athlete_id)
        claimed.setdefault((row.team_id, row.athlete_id), set()).update(in_games[pair])
    rows = left.groupby(["team_id", "name_key"])["rows"].sum()
    missing = [(int(team), key, int(count)) for (team, key), count in rows.items() if (team, key) not in ids]
    return ids, sorted(missing, key=lambda item: -item[2])


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------

def _score_columns_swapped(f: pd.DataFrame) -> pd.Series:
    """The games whose two score columns sit under the wrong team.

    In a few dozen games of a season the file's home score counts the away team's
    baskets and the other way round. A made shot tells which column is whose: it
    raises its own team's score.
    """
    made = f["event_result"].eq("made")
    by_home = f["event_team"].eq(f["home"])
    home_up = f.groupby("game_id")["home_score"].diff().fillna(f["home_score"]) > 0
    away_up = f.groupby("game_id")["away_score"].diff().fillna(f["away_score"]) > 0
    straight = made & ((by_home & home_up) | (~by_home & away_up))
    crossed = made & ((by_home & away_up) | (~by_home & home_up))
    return crossed.groupby(f["game_id"]).sum() > straight.groupby(f["game_id"]).sum()


def _sides(f: pd.DataFrame, schedule: pd.DataFrame, box: pd.DataFrame) -> pd.DataFrame:
    """ESPN's team ids for the file's home and away sides of every game.

    The two sources do not always agree on which team is "home" at a neutral
    site, and the file has no ESPN id for a few teams, so a side is known by its
    players: the team whose box score for that game carries their names. A game
    with no names to go by falls back on the final score.
    """
    games = f.groupby("game_id").agg(home=("home", "first"), away=("away", "first"),
                                     n_home=("home_score", "last"), n_away=("away_score", "last"))
    espn = schedule.assign(game_id=schedule["game_id"].astype(int)).drop_duplicates("game_id").set_index("game_id")
    games = games.join(espn[["home_id", "away_id", "home_score", "away_score"]].astype(float), how="inner")

    named = f.loc[f["name_key"].notna() & f["name_key"].ne("team"), ["game_id", "event_team", "home", "name_key"]]
    named = named.drop_duplicates(["game_id", "event_team", "name_key"])
    named = named.assign(file_home=named["event_team"].eq(named["home"]), key=named["name_key"].map(bare))
    in_box = box[["game_id", "team_id"]].assign(key=box["key"].map(bare)).drop_duplicates()
    found = named.merge(in_box, on=["game_id", "key"])
    found = found.merge(games[["home_id"]], left_on="game_id", right_index=True)
    agrees = found["file_home"].eq(found["team_id"].eq(found["home_id"]))
    same_names = agrees.groupby(found["game_id"]).sum().reindex(games.index, fill_value=0)
    other_names = (~agrees).groupby(found["game_id"]).sum().reindex(games.index, fill_value=0)

    same_score = (games["n_home"] - games["home_score"]).abs() + (games["n_away"] - games["away_score"]).abs()
    other_score = (games["n_home"] - games["away_score"]).abs() + (games["n_away"] - games["home_score"]).abs()
    flipped = np.where(same_names != other_names, other_names > same_names, other_score < same_score)
    games["flipped"] = flipped
    games["by_names"] = same_names != other_names
    games["home_team_id"] = np.where(flipped, games["away_id"], games["home_id"]).astype(int)
    games["away_team_id"] = np.where(flipped, games["home_id"], games["away_id"]).astype(int)
    games["score_gap"] = np.where(flipped, other_score, same_score)
    return games[["home_team_id", "away_team_id", "flipped", "by_names", "score_gap"]]


def _with_period_ends(f: pd.DataFrame) -> pd.DataFrame:
    """Add a row at 0:00 for the end of every period and one for the end of the game.

    ESPN's file has them and the NCAA's does not. Without them the clock stops at a
    period's last play, and the seconds after it would be nobody's minutes.
    """
    blank = {"event_team": None, "event_result": None, "player_1": None, "player_2": None, "player_1_id": None,
             "name_1": None, "name_2": None, "name_key": None, "name_key_2": None, "shot_value": np.nan,
             "clock": "00:00"}
    f = f.assign(_order=f.groupby("game_id").cumcount().astype(float))
    last_of_period = f.groupby(["game_id", "period"], sort=False).tail(1)
    last_of_game = f.groupby("game_id", sort=False).tail(1)
    ends = pd.concat([
        last_of_period.assign(**blank, event_type="End Period", event_description="End of period",
                              _order=last_of_period["_order"] + 0.25),
        last_of_game.assign(**blank, event_type="End Game", event_description="End of game",
                            _order=last_of_game["_order"] + 0.5),
    ])
    f = pd.concat([f, ends]).sort_values(["game_id", "_order"], kind="stable")
    return f.drop(columns="_order").reset_index(drop=True)


def _tokens(description: pd.Series) -> pd.Series:
    """What the scorer keyed for the play: the words after the player's name, without the assist."""
    return description.str.replace(r" - .*, assist;?\s*$", "", regex=True).str.replace(r"^.*, ", "", regex=True)


def _first_match(text: pd.Series, table: tuple) -> pd.Series:
    out = pd.Series(pd.NA, index=text.index, dtype="object")
    for pattern, label in reversed(table):
        out = out.mask(text.str.contains(pattern, regex=True), label)
    return out


def _neighbour(frame: pd.DataFrame, mask: pd.Series, columns: list, step: int) -> pd.DataFrame:
    """For every row, ``columns`` of the nearest row before it (step 1) or after it (step -1) where ``mask`` holds."""
    marked = frame[columns].where(mask)
    by_game = frame["game_id"]
    if step > 0:
        return marked.groupby(by_game).ffill().groupby(by_game).shift(1)
    return marked.groupby(by_game).bfill().groupby(by_game).shift(-1)


def _linked(f: pd.DataFrame, kind: str, among: str, step: int, max_gap: float = STEAL_LINK_SECONDS) -> pd.Series:
    """Is the nearest ``kind``-or-``among`` row the other team's ``kind``, in the period and close enough?"""
    near = _neighbour(f, f[kind] | f[among], [kind, "team_key", "period_number", "game_seconds"], step)
    gap = (near["game_seconds"] - f["game_seconds"]) * -step
    return (near[kind].eq(True) & near["team_key"].ne(f["team_key"]) & near["team_key"].notna()
            & near["period_number"].eq(f["period_number"]) & gap.between(0, max_gap))


def describe(f: pd.DataFrame) -> pd.DataFrame:
    """Add what each row is: shot, free throw, rebound, turnover, foul and so on, with their details."""
    kind, result = f["event_type"].fillna(""), f["event_result"].fillna("")
    description = f["event_description"].fillna("")
    words = _tokens(description)
    keyed = description.str.contains(r", [a-z0-9]", regex=True)       # the scorer's words are there
    f["is_free_throw"] = kind.eq("Free Throw")
    f["is_field_goal"] = result.isin(["made", "missed"]) & ~f["is_free_throw"]
    f["is_made_shot"] = f["is_field_goal"] & result.eq("made")
    f["is_missed_shot"] = f["is_field_goal"] & result.eq("missed")
    f["scoring_play"] = result.eq("made") & (f["is_field_goal"] | f["is_free_throw"])
    f["is_rebound"] = kind.isin(REBOUND_TYPES)
    f["is_turnover"] = kind.eq("Turnover")
    f["is_foul"] = kind.eq("Commits Foul") & ~words.str.contains("headcoachchallenge")
    f["is_substitution"] = kind.isin(["Enters Game", "Leaves Game"])
    f["is_jump_ball"] = kind.str.contains("jumpball", case=False) | words.str.contains("blocktieup")
    f["is_timeout"] = kind.str.endswith("Timeout")
    f["is_steal"] = kind.eq("Steal")
    f["is_block"] = kind.eq("Blocked Shot") & ~words.str.contains("blocktieup")

    three = f["shot_value"].eq(3) | (f["shot_value"].isna() & (kind.eq("Three Point Jumper") | words.str.startswith("3pt")))
    f["points_attempted"] = np.where(f["is_field_goal"], np.where(three, 3, 2), 0)
    f["score_value"] = np.where(f["is_field_goal"], f["points_attempted"], np.where(f["is_free_throw"], 1, 0))

    family = kind.map(SHOT_FAMILY).mask(words.str.contains("tipinlayup"), "tip")
    f["shot_family"] = family.where(f["is_field_goal"])
    for column, word in SHOT_WORDS.items():
        f[column] = f["is_field_goal"] & words.str.contains(word, regex=False)
    for column in SHOT_WORDS_NEVER:
        f[column] = False
    f["is_assisted"] = f["is_made_shot"] & f["player_2"].notna()

    foul_words = words.str.replace(r"^.*?\bfoul ", "foul ", regex=True)
    f["foul_class"] = _first_match(foul_words, FOUL_CLASSES).where(f["is_foul"] & keyed)
    f["is_shooting_foul"] = f["foul_class"].eq("shooting")
    f["ft_number"] = pd.to_numeric(words.str.extract(r"\b(\d)of\d\b")[0], errors="coerce").where(f["is_free_throw"])
    f["ft_attempts"] = pd.to_numeric(words.str.extract(r"\b\dof(\d)\b")[0], errors="coerce").where(f["is_free_throw"])
    turnover_word = words.str.extract(r"\bturnover ([a-z0-9]+)")[0].map(TURNOVER_TYPES)
    f["turnover_type_std"] = turnover_word.fillna("unspecified").where(f["is_turnover"] & keyed)
    by_team = f["player_1"].fillna("").str.strip().str.startswith("TEAM") | words.str.contains(r"\bteam\b", regex=True)
    f["is_team_play"] = (f["is_rebound"] | f["is_turnover"] | f["is_field_goal"] | f["is_free_throw"]) & by_team
    f["is_offensive_rebound"] = np.where(kind.eq("Deadball Rebound"), words.str.contains("offensivedeadball"),
                                         kind.eq("Offensive Rebound"))
    f["is_deadball_rebound"] = kind.eq("Deadball Rebound")
    timeout = words.str.extract(r"\btimeout (short|full)\b")[0]
    timeout = timeout.mask(timeout.isna() & kind.str.contains("^media", case=False), "official")
    timeout = timeout.mask(timeout.isna() & words.str.contains(r"\d+ Second Timeout"), "short")
    f["timeout_type"] = timeout.where(f["is_timeout"])

    # A free throw is a technical's or a flagrant's when such a foul shares its clock reading.
    clock = [f["game_id"], f["game_seconds"]]
    flagrant = f["foul_class"].isin(["flagrant_1", "flagrant_2"]).groupby(clock).transform("any")
    technical = f["foul_class"].eq("technical").groupby(clock).transform("any")
    ft_kind = np.select([flagrant, technical, keyed], ["flagrant", "technical", "regular"], default=None)
    f["ft_kind"] = pd.Series(ft_kind, index=f.index, dtype="object").where(f["is_free_throw"])
    # Whose foul put a team on the line, by the clock reading they share. A technical's or a
    # flagrant's free throw leaves the ball where it was.
    f["_shoot_by_other"] = _other_team_at_clock(f, f["is_foul"] & f["is_shooting_foul"])
    f["_bonus_by_other"] = _other_team_at_clock(f, f["is_foul"] & f["foul_class"].isin(NON_SHOOTING_FOULS))
    f["_ball_stays"] = (f["is_free_throw"] & f["ft_kind"].isin(["technical", "flagrant"])
                        & ~(f["_shoot_by_other"] | f["_bonus_by_other"]))

    type_text = kind.map(TYPE_TEXT)
    type_text = type_text.mask(f["is_field_goal"] & type_text.isna(), "JumpShot")
    type_text = type_text.mask(words.str.contains("tipin") & f["is_field_goal"] & kind.eq("Layup"), "TipShot")
    type_text = type_text.mask(f["is_foul"] & f["foul_class"].eq("technical"), "Technical Foul")
    type_text = type_text.mask(f["is_jump_ball"], "Jumpball")
    type_text = type_text.mask(f["is_timeout"], np.where(f["timeout_type"].eq("full"), "RegularTimeOut", "ShortTimeOut"))
    f["type_text"] = type_text.fillna("Other")
    return f


def live_turnovers(f: pd.DataFrame) -> pd.DataFrame:
    """Mark the turnovers that stayed live: the other team's steal sits beside them."""
    taken = f["is_steal"] & _linked(f, "is_turnover", "is_steal", 1)
    either = f["is_steal"] | f["is_turnover"]
    steal_taken = taken.where(either).groupby(f["game_id"]).shift(1).groupby(f["game_id"]).ffill().eq(True)
    f["is_live_ball_turnover"] = f["is_turnover"] & (
        _linked(f, "is_steal", "is_turnover", -1) | (_linked(f, "is_steal", "is_turnover", 1, max_gap=3) & ~steal_taken))
    return f


# ---------------------------------------------------------------------------
# Row order
# ---------------------------------------------------------------------------
# The file does not list the rows of one clock reading in the order they
# happened: a rebound can stand before the free throw it follows, the second
# free throw before the first, a basket after the rows that already show its
# score. Possessions are counted from the order of the rows, so it is repaired
# first. Two things in the file say what the order was. Every row carries the
# running score, so a row cannot come before a row with a lower score, and the
# basket that made a score comes first among the rows that show it. And the game
# has an order of its own: free throws go by their number and nothing is played
# between them, a rebound follows a miss, a team shoots or loses the ball while
# it has it. Among the orders the score allows, the rows take the one that
# breaks the fewest of those; the file's own order stays whenever no other
# order is better. Substitutions, fouls and timeouts keep their places.

SHOT, FREE_THROW, TURNOVER, OFF_REBOUND, DEF_REBOUND, DEAD_REBOUND, STEAL, BLOCK = range(1, 9)
MAX_ORDERS = 5040                   # a clock reading with more possible orders than this is left as it is
# The state between two plays: who has the ball, whose miss is in the air, who just scored (and may be
# on the line for one more), the free throw trip in progress (side, shooter, next number) and whose
# missed free throw waits for its dead-ball rebound. -1 stands for nobody or not known.
NO_STATE = (-1, -1, -1, -1, -1, 0, -1)


def _follow(state: tuple, play: tuple) -> tuple[int, tuple]:
    """How badly ``play`` fits after ``state`` (0 when it follows from it) and the state it leaves.

    ``play`` is (kind, side, made, number, of, shooter, ball stays): the side is 0 or 1, the two numbers
    are the free throw's "1 of 2", and the ball stays where it was after a technical's free throws.
    """
    ball, loose, scored, trip, shooter, due, dead = state
    kind, side, made, number, of, who, stays = play
    other = 1 - side
    cost = 0
    if kind == FREE_THROW:
        if not (trip == side and who == shooter and number == due):
            if trip != -1:
                cost += 2                                # another trip was left unfinished
            if number > 1:
                cost += 2                                # its earlier free throws do not come before it
            elif not stays and not (ball in (side, -1) or scored == side or loose != -1):
                cost += 1                                # the team without the ball is on the line
        waits = -1 if made else side
        if stays:
            return cost, ((ball, loose, scored, -1, -1, 0, waits) if number >= of
                          else (ball, loose, scored, side, who, number + 1, waits))
        if number < of:
            return cost, (side, -1, -1, side, who, number + 1, waits)
        return cost, ((other, -1, -1, -1, -1, 0, -1) if made else (side, side, -1, -1, -1, 0, -1))
    if kind == DEAD_REBOUND and dead == side:            # the rebound of a missed free throw that was not live
        return 0, (ball, loose, scored, trip, shooter, due, -1)
    if trip != -1:
        if kind == DEAD_REBOUND:
            return 1, (ball, loose, scored, trip, shooter, due, -1)
        cost += 2                                        # a play in the middle of a free throw trip
    if kind == SHOT:
        cost += (ball == other) + (loose != -1)
        return cost, ((other, -1, side, -1, -1, 0, -1) if made else (side, side, -1, -1, -1, 0, -1))
    if kind == TURNOVER:
        return cost + (ball == other) + (loose != -1), (other, -1, -1, -1, -1, 0, -1)
    if kind == OFF_REBOUND:
        return cost + (loose != side), (side, -1, -1, -1, -1, 0, -1)
    if kind == DEF_REBOUND:
        return cost + (loose != other), (side, -1, -1, -1, -1, 0, -1)
    return cost + (loose == -1), (side, -1, -1, -1, -1, 0, -1)       # a dead-ball rebound: a miss went out of play


def _misfit(state: tuple, plays: list, ahead: tuple | None) -> int:
    """How badly ``plays`` fit in this order after ``state``, the next play after them included."""
    total = 0
    for play in plays:
        cost, state = _follow(state, play)
        total += cost
    return total + (_follow(state, ahead)[0] if ahead is not None else 0)


def _best_order(state: tuple, plays: list, levels: list, pinned: list, ahead: tuple | None) -> list | None:
    """A better order for one clock reading's plays, or None when the file's own is as good as any.

    ``levels`` is the running score each play shows. Plays never move from one level to another, and
    a ``pinned`` play, the basket that made its level, stays first in it.
    """
    at_first = _misfit(state, plays, ahead)
    if at_first == 0:
        return None
    blocks, orders, start = [], 1, 0
    while start < len(plays):
        end = start
        while end + 1 < len(plays) and levels[end + 1] == levels[start]:
            end += 1
        free = [i for i in range(start, end + 1) if not pinned[i]]
        for k in range(2, len(free) + 1):
            orders *= k
        if orders > MAX_ORDERS:
            return None
        blocks.append(([i for i in range(start, end + 1) if pinned[i]], free))
        start = end + 1
    best, best_score = None, (at_first, 0)
    for choice in itertools.product(*(itertools.permutations(free) for _, free in blocks)):
        order = [i for (fixed, _), picked in zip(blocks, choice) for i in (*fixed, *picked)]
        moved = sum(1 for a in range(len(order)) for b in range(a + 1, len(order)) if order[a] > order[b])
        if not moved:
            continue
        score = (_misfit(state, [plays[i] for i in order], ahead), moved)
        if score < best_score:
            best, best_score = order, score
    return best if best_score[0] < at_first else None


def _order_game(period, sec, total, side, kind, made, number, of, who, stays) -> tuple[np.ndarray, int]:
    """One game's rows (arrays in file order): their positions in the order they happened, and how many
    clock readings changed."""
    count = len(period)
    new_run = np.ones(count, dtype=bool)
    new_run[1:] = (period[1:] != period[:-1]) | (sec[1:] != sec[:-1])
    run = np.cumsum(new_run)
    scoring = made & ((kind == SHOT) | (kind == FREE_THROW))
    # by the running score, and the play that made a score first among the rows that show it
    position = np.lexsort((np.arange(count), ~scoring, total, run))
    period, total, side, kind, made, number, of, who, stays, scoring = (
        a[position] for a in (period, total, side, kind, made, number, of, who, stays, scoring))
    is_play = (kind >= SHOT) & (kind <= DEAD_REBOUND) & (side >= 0)
    plays_at = np.flatnonzero(is_play)

    def play(j: int) -> tuple:
        return (int(kind[j]), int(side[j]), bool(made[j]), int(number[j]), int(of[j]), int(who[j]), bool(stays[j]))

    final = position.copy()
    state, in_period = NO_STATE, None
    edges = np.flatnonzero(np.r_[True, run[plays_at][1:] != run[plays_at][:-1], True]) if len(plays_at) else []
    for a, b in zip(edges[:-1], edges[1:]):
        at = [int(j) for j in plays_at[a:b]]
        if period[at[0]] != in_period:
            state, in_period = NO_STATE, period[at[0]]
        plays = [play(j) for j in at]
        if len(at) > 1:
            following = int(plays_at[b]) if b < len(plays_at) else None
            ahead = play(following) if following is not None and period[following] == in_period else None
            levels = [int(total[j]) for j in at]
            pinned = [bool(scoring[j]) and (m == 0 or levels[m - 1] != levels[m]) for m, j in enumerate(at)]
            order = _best_order(state, plays, levels, pinned, ahead)
            if order is not None:
                # A steal goes where its turnover goes, a block where its missed shot goes.
                riders: dict = {}
                first_row, last_row = int(np.searchsorted(run, run[at[0]])), int(np.searchsorted(run, run[at[0]], "right"))
                for j in range(first_row, last_row):
                    if kind[j] in (STEAL, BLOCK) and side[j] >= 0:
                        wanted = TURNOVER if kind[j] == STEAL else SHOT
                        near = [m for m, h in enumerate(at) if kind[h] == wanted and side[h] == 1 - side[j]
                                and total[h] == total[j] and not (wanted == SHOT and made[h])]
                        if near:
                            host = min(near, key=lambda m: (abs(at[m] - j), at[m] > j))
                            riders.setdefault(host, []).append(j)
                slots = sorted(at + [j for rows in riders.values() for j in rows])
                final[slots] = position[[j for m in order for j in (at[m], *riders.get(m, []))]]
                plays = [plays[m] for m in order]
        for one in plays:
            _, state = _follow(state, one)
    return final, len(np.unique(run[final != np.arange(count)]))


def put_in_order(f: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """The rows with those of each clock reading in the order they happened, and how many readings changed."""
    side = np.where(f["event_team"].eq(f["home"]), 0, np.where(f["event_team"].eq(f["away"]), 1, -1))
    live_rebound = f["is_rebound"] & ~f["is_deadball_rebound"]
    offensive = f["is_offensive_rebound"].astype(bool)
    kind = np.select(
        [f["is_field_goal"], f["is_free_throw"], f["is_turnover"], live_rebound & offensive, live_rebound,
         f["is_deadball_rebound"], f["is_steal"], f["is_block"]],
        [SHOT, FREE_THROW, TURNOVER, OFF_REBOUND, DEF_REBOUND, DEAD_REBOUND, STEAL, BLOCK], default=0)
    # A free throw without a number (the older wording) takes its place among its side's at that clock.
    free_throw = f["is_free_throw"]
    at_clock = [f["game_id"], f["period_number"], f["sec"], side]
    place = free_throw.astype(int).groupby(at_clock).cumsum()
    number = f["ft_number"].fillna(place.where(free_throw)).fillna(0).astype(int).to_numpy()
    of = f["ft_attempts"].fillna(free_throw.astype(int).groupby(at_clock).transform("sum").where(free_throw))
    columns = [f["period_number"].to_numpy(), f["sec"].to_numpy(),
               (f["home_score"] + f["away_score"]).to_numpy(), side, kind, f["scoring_play"].to_numpy(dtype=bool),
               number, of.fillna(0).astype(int).to_numpy(), pd.factorize(f["name_key"])[0],
               f["_ball_stays"].to_numpy(dtype=bool)]
    starts = np.flatnonzero(np.r_[True, f["game_id"].to_numpy()[1:] != f["game_id"].to_numpy()[:-1], True])
    order, changed = np.empty(len(f), dtype=np.int64), 0
    for a, b in zip(starts[:-1], starts[1:]):
        within, moved = _order_game(*(column[a:b] for column in columns))
        order[a:b] = a + within
        changed += moved
    return f.iloc[order].reset_index(drop=True), changed


# ---------------------------------------------------------------------------
# Possessions
# ---------------------------------------------------------------------------

def number_possessions(f: pd.DataFrame) -> pd.DataFrame:
    """Give every row its possession and the team with the ball, by the rule hoopR uses on ESPN's rows.

    A field goal attempt, a free throw, a turnover or a rebound by one of the two
    teams names the offense. A possession starts when such a play is the other
    team's or the period is a new one. Every other row belongs to the possession
    in progress in its period; a row before its period's first such play has none.
    """
    names = (f["is_field_goal"] | f["is_free_throw"] | f["is_turnover"] | f["is_rebound"]) & f["team_id"].notna()
    plays = f.loc[names, ["game_id", "team_id", "period_number"]]
    before = plays.groupby("game_id").shift(1)
    starts = before["team_id"].ne(plays["team_id"]) | before["period_number"].ne(plays["period_number"])
    number = starts.groupby(plays["game_id"]).cumsum()

    held = pd.DataFrame({"possession_number": number, "offense_team_id": plays["team_id"],
                         "period_of": plays["period_number"]}).reindex(f.index)
    held = held.groupby(f["game_id"]).ffill()
    in_period = names | held["period_of"].eq(f["period_number"])
    f["possession_number"] = held["possession_number"].where(in_period)
    f["offense_team_id"] = held["offense_team_id"].where(in_period)
    return f


def _other_team_at_clock(f: pd.DataFrame, flag: pd.Series) -> pd.Series:
    """Did the other team have a row with ``flag`` at this row's clock reading?"""
    count = flag.astype(int)
    at_clock = count.groupby([f["game_id"], f["period_number"], f["sec"]]).transform("sum")
    own = count.groupby([f["game_id"], f["period_number"], f["sec"], f["team_key"]]).transform("sum")
    return (at_clock - own) > 0


def context(f: pd.DataFrame) -> pd.DataFrame:
    """How each possession started, the seconds into it, and the transition, clutch and garbage time flags.

    These follow the rules of the sportsdataverse project's possession context
    (its release 0.2.0), which are the ones behind the same columns in the ESPN
    files, so a transition possession means the same thing in every season.
    """
    game, period, sec, order = f["game_id"], f["period_number"], f["sec"], f["game_play_number"]
    possession = f["possession_number"]
    period_length = np.where(period <= REGULATION_PERIODS, HALF_SECONDS, OVERTIME_SECONDS)
    made_ft = f["is_free_throw"] & f["scoring_play"]

    # The play that hands the ball over, on its own row. A technical's or a flagrant's
    # free throw leaves the ball where it was.
    free_throw = f["is_free_throw"] & ~f["_ball_stays"]
    code = np.select(
        [f["is_made_shot"], free_throw & made_ft, f["is_live_ball_turnover"], f["is_turnover"], f["is_jump_ball"],
         f["is_missed_shot"] | (free_throw & ~made_ft)],
        ["after_made_fg", "after_made_ft", "after_live_ball_turnover", "after_dead_ball_turnover", "after_jump_ball",
         "after_def_rebound"], default=None)
    code = pd.Series(code, index=f.index, dtype="object")
    team_timeout = f["is_timeout"] & f["timeout_type"].fillna("").ne("official")
    timeouts = team_timeout.astype(int).groupby(game).cumsum()

    handed = pd.DataFrame({"code": code, "order": order, "sec": sec, "period": period, "timeouts": timeouts})
    last = _neighbour(handed.assign(game_id=game), code.notna(), ["code", "order", "sec", "period", "timeouts"], 1)
    timeouts_before = timeouts.groupby(game).shift(1).fillna(0)
    rebounds = pd.DataFrame({"game_id": game, "sec": sec, "order": order})
    last_rebound = _neighbour(rebounds, f["is_rebound"], ["sec", "order"], 1)
    last_player_rebound = _neighbour(rebounds, f["is_rebound"] & ~f["is_team_play"], ["order"], 1)

    first = pd.DataFrame({
        "game_id": game, "possession": possession, "order": order, "period": period, "sec": sec,
        "period_length": period_length, "timeouts": timeouts, "timeouts_before": timeouts_before,
        "rebound": f["is_rebound"], "team_play": f["is_team_play"], "jump_ball": f["is_jump_ball"],
        "last_rebound_order": last_rebound["order"], "last_rebound_sec": last_rebound["sec"],
        "last_player_rebound_order": last_player_rebound["order"],
        "last_code": last["code"], "last_order": last["order"], "last_sec": last["sec"],
        "last_period": last["period"], "last_timeouts": last["timeouts"],
    })
    in_possession = possession.notna()
    first = first[in_possession].drop_duplicates(["game_id", "possession"])
    by_game = first.groupby("game_id")
    previous_start, previous_period = by_game["order"].shift(1), by_game["period"].shift(1)
    new_period = previous_period.isna() | previous_period.ne(first["period"])
    seen = (first["last_order"].ge(previous_start) & first["last_period"].eq(first["period"])).fillna(False)
    rebound = first["rebound"]
    won_miss = rebound & (~seen | first["last_code"].eq("after_def_rebound"))
    after_miss = seen & first["last_code"].eq("after_def_rebound")
    rebound_after_miss = after_miss & first["last_rebound_order"].gt(first["last_order"]).fillna(False)
    player_won = after_miss & first["last_player_rebound_order"].gt(first["last_order"]).fillna(False)
    team_rebound = ~player_won & ((won_miss & first["team_play"]) | (~rebound & rebound_after_miss))
    tie_up = team_rebound & first["sec"].eq(first["last_rebound_sec"]).fillna(False)
    jump = first["jump_ball"] & ~new_period & (tie_up | ~seen)
    start = np.select(
        [new_period, jump, team_rebound, seen, rebound],
        ["period_start", "after_jump_ball", "after_other_dead_ball", first["last_code"], "after_def_rebound"],
        default="after_other_dead_ball")
    start_sec = np.select([new_period, won_miss | jump, seen],
                          [first["period_length"], first["sec"], first["last_sec"]], default=first["sec"])
    timeouts_base = np.select([won_miss, jump, seen & ~new_period],
                              [first["timeouts"], first["timeouts_before"], first["last_timeouts"]],
                              default=first["timeouts_before"])
    starts = first[["game_id", "possession"]].assign(
        possession_start_type=start, start_sec=start_sec.astype(float), timeouts_base=timeouts_base.astype(float))

    # When the ball changed hands, for the transition clock: the last row of the possession before,
    # in the same period; a period's first possession counts from its own first row.
    ends = pd.DataFrame({"game_id": game, "possession": possession, "sec": sec, "period": period})[in_possession]
    ends = ends.groupby(["game_id", "possession"], sort=False).agg(
        period=("period", "first"), end=("sec", "last"), own=("sec", "first")).reset_index()
    before = ends.groupby("game_id")[["period", "end"]].shift(1)
    ends["change"] = np.where(before["period"].eq(ends["period"]), before["end"], ends["own"])
    starts = starts.merge(ends[["game_id", "possession", "change"]], on=["game_id", "possession"], how="left")

    keys = pd.DataFrame({"game_id": game, "possession": possession})
    joined = keys.merge(starts, on=["game_id", "possession"], how="left")
    joined.index = f.index
    group = [game, possession]
    action = f["is_field_goal"] | f["is_free_throw"] | f["is_turnover"]
    first_action = timeouts.where(action).groupby(group).transform("first")
    after_timeout = first_action.fillna(timeouts.groupby(group).transform("max")) > joined["timeouts_base"]
    first_shot = sec.where(f["is_field_goal"]).groupby(group).transform("first")
    live = joined["possession_start_type"].isin(LIVE_STARTS) & ~after_timeout
    transition = live & ((joined["change"] - first_shot) <= TRANSITION_SECONDS)

    margin = (f["home_score"] - f["away_score"]).abs()
    last_half = period.eq(REGULATION_PERIODS)
    band = pd.Series(False, index=f.index)
    for left, least in GARBAGE_BANDS:
        band |= last_half & sec.le(left) & margin.ge(least)
    band |= period.gt(REGULATION_PERIODS) & margin.ge(min(least for _, least in GARBAGE_BANDS))
    garbage = band.groupby(group).transform("any")

    margin_before = (f["home_score"] - f["away_score"]).groupby(game).shift(1).fillna(0)
    f["possession_start_type"] = joined["possession_start_type"].where(in_possession)
    f["seconds_into_possession"] = (joined["start_sec"] - sec).clip(lower=0).where(in_possession)
    f["is_ato"] = after_timeout.where(in_possession)
    f["is_transition"] = transition.where(in_possession)
    f["is_garbage_time"] = garbage.where(in_possession)
    f["is_clutch"] = period.ge(REGULATION_PERIODS) & sec.le(CLUTCH_SECONDS) & margin_before.abs().le(CLUTCH_MARGIN)
    return f


def free_throw_trips(f: pd.DataFrame) -> pd.DataFrame:
    """Sort every free throw into its trip and say what kind of trip it is.

    and_one: the lone free throw after a made basket on which the shooter was
    fouled. shooting: the other team's foul at that clock was a shooting foul.
    bonus: it was another personal foul. technical and flagrant: the foul says so.
    """
    game, period, sec, order, team = f["game_id"], f["period_number"], f["sec"], f["game_play_number"], f["team_key"]
    free_throw, made_shot = f["is_free_throw"], f["is_made_shot"]
    base = pd.DataFrame({"game_id": game, "team": team, "period": period, "sec": sec, "order": order,
                         "attempts": f["ft_attempts"], "kind": f["ft_kind"]})

    # The lone free throw that follows a fouled make is that basket's.
    last_make = _neighbour(base, made_shot, ["team", "period", "sec"], 1)
    after_make = (last_make["team"].eq(team) & last_make["period"].eq(period) & last_make["sec"].eq(sec)).fillna(False)
    fouls_at_clock = f["is_foul"].astype(int).groupby([game, period, sec]).transform("sum")
    own_fouls = f["is_foul"].astype(int).groupby([game, period, sec, team]).transform("sum")
    fouled_make = made_shot & (fouls_at_clock > own_fouls)
    # the next free throw at or after the row, this row included
    nxt = base[["team", "period", "sec", "attempts", "kind", "order"]].where(free_throw).groupby(game).bfill()
    near = nxt["team"].eq(team) & nxt["period"].eq(period) & ((sec - nxt["sec"]) <= FREE_THROW_GAP)
    one_shot = nxt["attempts"].eq(1) & nxt["kind"].eq("regular")
    after = pd.Series(np.select(
        [~(fouled_make & near), nxt["kind"].isin(["technical", "flagrant"]), nxt["attempts"].isna()],
        [0.0, 0.0, np.nan], default=one_shot.astype(float)), index=f.index)
    # A source can list the free throw before its basket, at the same clock.
    previous = _neighbour(base.assign(after_make=after_make), free_throw,
                          ["team", "period", "sec", "attempts", "kind", "order", "after_make"], 1)
    played = f["is_field_goal"] | f["is_rebound"] | f["is_turnover"]
    last_play = _neighbour(base, played, ["order"], 1)["order"]
    before = (fouled_make & (last_play.isna() | (last_play < previous["order"])) & previous["after_make"].eq(False)
              & previous["team"].eq(team) & previous["period"].eq(period) & previous["sec"].eq(sec)
              & previous["attempts"].eq(1) & previous["kind"].eq("regular"))
    and_one = np.where(before & after.ne(1.0), 1.0, after)
    and_one_ft = np.where(after.eq(1.0), nxt["order"], np.where(and_one == 1.0, previous["order"], np.nan))
    f["is_and_one"] = pd.Series(and_one, index=f.index).eq(1.0)
    and_one_fts = set(zip(game[~np.isnan(and_one_ft)], and_one_ft[~np.isnan(and_one_ft)].astype(int)))

    # The last foul before each row, for a trip whose clock ran on from its foul's.
    last_foul = base.assign(foul_class=f["foul_class"])[["team", "period", "sec", "foul_class"]].where(f["is_foul"])
    last_foul = last_foul.groupby(game).ffill()
    near_foul = (last_foul["team"].ne(team) & last_foul["team"].notna() & last_foul["period"].eq(period)
                 & ((last_foul["sec"] - sec) <= FREE_THROW_GAP))
    foul_class = last_foul["foul_class"].where(near_foul)

    ft = base[free_throw].assign(
        kind=base.loc[free_throw, "kind"].fillna(""), number=f.loc[free_throw, "ft_number"],
        shooting=f.loc[free_throw, "_shoot_by_other"], bonus=f.loc[free_throw, "_bonus_by_other"],
        foul_class=foul_class[free_throw])
    earlier = ft.groupby("game_id")[["team", "period", "sec"]].shift(1)
    new_run = earlier["team"].ne(ft["team"]) | earlier["period"].ne(ft["period"]) | ((earlier["sec"] - ft["sec"]) > FREE_THROW_GAP)
    ft["run"] = new_run.groupby(ft["game_id"]).cumsum()
    slot = ["game_id", "run", "kind", "attempts", "number"]
    ft["nth"] = np.where(ft["number"].isna(), 0, ft.groupby(slot, dropna=False).cumcount())
    trip = ["game_id", "run", "kind", "attempts", "nth"]
    grouped = ft.groupby(trip, dropna=False)
    ft["trip_first"] = grouped["order"].transform("min")
    ft["ft_trip_id"] = ft.groupby("game_id")["trip_first"].rank(method="dense").astype(int)
    is_and_one = pd.Series([pair in and_one_fts for pair in zip(ft["game_id"], ft["order"])], index=ft.index)
    by_trip = ft.groupby(["game_id", "ft_trip_id"])
    first_class = by_trip["foul_class"].transform("first")
    kind = np.select(
        [ft["kind"].isin(["technical", "flagrant"]), is_and_one.groupby([ft["game_id"], ft["ft_trip_id"]]).transform("any"),
         by_trip["shooting"].transform("any"), by_trip["bonus"].transform("any"),
         first_class.isin(["technical", "double_technical"]), first_class.isin(["flagrant_1", "flagrant_2"]),
         first_class.isin(["shooting", "shooting_block"]), first_class.isin(NON_SHOOTING_FOULS)],
        [ft["kind"], "and_one", "shooting", "bonus", "technical", "flagrant", "shooting", "bonus"], default=None)
    ft["ft_trip_kind"] = pd.Series(kind, index=ft.index, dtype="object")
    ft["ft_trip_kind"] = ft.groupby(["game_id", "ft_trip_id"])["ft_trip_kind"].transform("first")
    f["ft_trip_id"] = ft["ft_trip_id"].reindex(f.index)
    f["ft_trip_kind"] = ft["ft_trip_kind"].reindex(f.index)
    return f


# ---------------------------------------------------------------------------
# Shot locations
# ---------------------------------------------------------------------------

def _nth_pairs(left: pd.DataFrame, right: pd.DataFrame, keys: list) -> pd.DataFrame:
    """Pair the n-th left row of each key with the n-th right row of that key, each side in its own order."""
    left = left.assign(n=left.groupby(keys, dropna=False).cumcount())
    right = right.assign(n=right.groupby(keys, dropna=False).cumcount())
    return left.merge(right, on=[*keys, "n"], how="inner")[["row", "shot"]]


def _fixed_fraction(keys: pd.DataFrame, salt: int) -> np.ndarray:
    """A number from 0 to 1 for each row of ``keys`` (whole numbers): the same in every run, and with
    no pattern from one row to the next."""
    mixed = np.full(len(keys), salt, dtype=np.uint64)
    with np.errstate(over="ignore"):
        for column in keys.columns:
            mixed = mixed + keys[column].to_numpy(dtype=np.int64).astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)
            mixed = (mixed ^ (mixed >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
            mixed = (mixed ^ (mixed >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
            mixed = mixed ^ (mixed >> np.uint64(31))
    return (mixed >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def shot_locations(f: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """Give each field goal attempt its spot from the shot file.

    First by time: the same game, period, seconds left, result and value, the
    n-th such attempt with the n-th such shot, kept only when the two files
    name the same shooter. What is left is paired by shooter, result and value
    in game order, and then by time again without the value, because the two
    files can disagree on whether a shot was a three. A shot no pass finds has
    no spot.
    """
    attempts = f.loc[f["is_field_goal"] & f["shot_value"].isin([2, 3]), ["contest_id", "period_number", "sec"]].assign(
        made=f["scoring_play"], value=f["shot_value"], shooter=f["player_1_id"]).rename(columns={"period_number": "period"})
    attempts = attempts.assign(row=attempts.index, value=attempts["value"].astype(int))
    chart = shots.assign(contest_id=shots["contest_id"].astype(str), value=shots["point_value"].astype(int),
                         shooter=shots["shooter_player_id"], made=shots["made"].astype(bool))
    # Game order: by period, then by the clock running down; shots at one reading keep the file's order.
    chart = chart.sort_values(["contest_id", "period", "sec_left"], ascending=[True, True, False], kind="stable",
                              na_position="last")
    # Under a minute the shot file keeps tenths of a second and the play-by-play whole seconds.
    chart = chart.assign(sec=np.floor(chart["sec_left"]), shot=np.arange(len(chart)))
    attempts["contest_id"] = attempts["contest_id"].astype(str)
    attempts["sec"] = np.floor(attempts["sec"])

    def by_time(left: pd.DataFrame, right: pd.DataFrame, keys: list) -> pd.DataFrame:
        pairs = _nth_pairs(left, right[right["sec"].notna()], keys)
        pairs = pairs.merge(attempts[["row", "shooter"]], on="row").merge(
            chart[["shot", "shooter"]].rename(columns={"shooter": "chart_shooter"}), on="shot")
        agree = pairs["shooter"].isna() | pairs["chart_shooter"].isna() | pairs["shooter"].eq(pairs["chart_shooter"])
        return pairs.loc[agree, ["row", "shot"]]

    timed = by_time(attempts, chart, ["contest_id", "period", "sec", "made", "value"])
    rest = attempts[~attempts["row"].isin(timed["row"])]
    spare = chart[~chart["shot"].isin(timed["shot"])]
    in_order = _nth_pairs(rest[rest["shooter"].notna()], spare, ["contest_id", "shooter", "made", "value"])
    rest = rest[~rest["row"].isin(in_order["row"])]
    spare = spare[~spare["shot"].isin(in_order["shot"])]
    other_value = by_time(rest, spare, ["contest_id", "period", "sec", "made"])
    pairs = pd.concat([timed.assign(shot_match="time"), in_order.assign(shot_match="sequence"),
                       other_value.assign(shot_match="time, other value")])
    pairs = pairs.merge(chart[["shot", "contest_id", "period", "sec_left", "shot_x", "shot_y"]], on="shot")

    # ESPN gives a spot in whole feet: across the floor from the left sideline (25 is the basket)
    # and out from the basket. Its distance is the whole feet from the basket to that spot.
    # The shot file's spots lie on a grid of hundredths of the floor, half a foot across it and
    # 0.94 ft along it, so the spot itself is somewhere in a cell of that size. Rounding a grid
    # line straight to the whole foot would put all of its shots on one side of a zone's edge: the
    # line 4.4 ft out would always read 4, and the zone at the rim would hold one shot in a
    # hundred more than it does in ESPN's seasons. Each shot is therefore put at a place of its
    # own inside its cell, the same in every run, and that place is rounded as ESPN rounds.
    cell = pd.DataFrame({
        "contest": pd.to_numeric(pairs["contest_id"], errors="coerce").fillna(0).astype("int64"),
        "period": pairs["period"].astype("int64"), "tenths": (pairs["sec_left"].fillna(0) * 10).round().astype("int64"),
        "x": (pairs["shot_x"] * 100).round().astype("int64"), "y": (pairs["shot_y"] * 100).round().astype("int64")})
    cell["nth"] = cell.groupby(list(cell.columns)).cumcount()
    across = pairs["shot_x"] + (_fixed_fraction(cell, 1) - 0.5) * SPOT_GRID[0]
    out = pairs["shot_y"] + (_fixed_fraction(cell, 2) - 0.5) * SPOT_GRID[1]
    pairs = pairs.assign(x=np.floor(across + 25 + 0.5), y=np.floor(out + 0.5)).set_index("row")
    f["coordinate_x_raw"] = pairs["x"].reindex(f.index)
    f["coordinate_y_raw"] = pairs["y"].reindex(f.index)
    f["shot_distance"] = np.floor(np.hypot(pairs["x"] - 25, pairs["y"])).reindex(f.index)
    f["shot_match"] = pairs["shot_match"].reindex(f.index)
    return f


# ---------------------------------------------------------------------------
# The whole conversion
# ---------------------------------------------------------------------------

OUTPUT_COLUMNS = [
    "id", "game_id", "sequence_number", "game_play_number", "home_team_id", "away_team_id", "team_id",
    "type_text", "text", "period_number", "clock_minutes", "clock_seconds", "home_score", "away_score",
    "scoring_play", "score_value", "points_attempted", "is_field_goal", "is_free_throw", "is_turnover",
    "athlete_id_1", "shooter_player_id", "shooter_player_name", "assist_player_id", "is_assisted",
    "turnover_player_id", "turnover_player_name", "sub_in_player_id", "sub_out_player_id",
    "shot_family", *SHOT_WORDS, *SHOT_WORDS_NEVER, "shot_distance", "coordinate_x_raw", "coordinate_y_raw",
    "shot_match", "ft_number", "ft_attempts", "ft_kind", "ft_trip_id", "ft_trip_kind", "is_and_one",
    "foul_class", "turnover_type_std", "is_live_ball_turnover", "timeout_type",
    "possession_number", "offense_team_id", "possession_start_type", "seconds_into_possession", "is_ato",
    "is_transition", "is_garbage_time", "is_clutch",
]


def build(pbp: pd.DataFrame, shots: pd.DataFrame, schedule: pd.DataFrame, box: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """The converted rows and a short account of how the conversion went."""
    pbp = pbp[pbp["espn_game_id"].notna()].copy()
    pbp["game_id"] = pbp["espn_game_id"].astype(int)
    pbp["contest_id"] = pbp["contest_id"].astype(str)
    final = schedule.loc[schedule["status_type_completed"].eq(True), "game_id"].astype(int)
    pbp = pbp[pbp["game_id"].isin(set(final))]
    # The file's row order is game order.
    f = pbp.assign(_row=np.arange(len(pbp))).sort_values(["game_id", "_row"], kind="stable").drop(columns="_row")
    f = f.reset_index(drop=True)
    f["home_score"] = f.groupby("game_id")["home_score"].ffill().fillna(0).astype(int)
    f["away_score"] = f.groupby("game_id")["away_score"].ffill().fillna(0).astype(int)
    swapped_games = _score_columns_swapped(f)
    swapped = f["game_id"].map(swapped_games)
    f["home_score"], f["away_score"] = (np.where(swapped, f["away_score"], f["home_score"]),
                                        np.where(swapped, f["home_score"], f["away_score"]))
    # A player's name as the scorer wrote it opens the play's text ("Marvin McGhee III, 3pt jumpshot made");
    # the file's own name columns drop hyphens and a Jr. or III, which is all that tells some teammates apart.
    text = f["event_description"].fillna("")
    f["name_1"] = text.str.extract(r"^(.*?), ")[0].fillna(f["player_1"].str.replace(".", " ", regex=False))
    f["name_2"] = text.str.extract(r" - (.*?), assist")[0].fillna(f["player_2"].str.replace(".", " ", regex=False))
    f["name_key"] = f["name_1"].map(name_key, na_action="ignore")
    f["name_key_2"] = f["name_2"].map(name_key, na_action="ignore")

    box = box.dropna(subset=["game_id", "team_id", "athlete_id", "athlete_display_name"])
    box = box.assign(game_id=box["game_id"].astype(int), team_id=box["team_id"].astype(int),
                     athlete_id=box["athlete_id"].astype(int), key=box["athlete_display_name"].map(name_key))
    sides = _sides(f, schedule, box)
    f = _with_period_ends(f[f["game_id"].isin(sides.index)])
    f["home_team_id"] = f["game_id"].map(sides["home_team_id"])
    f["away_team_id"] = f["game_id"].map(sides["away_team_id"])
    f["team_id"] = np.where(f["event_team"].eq(f["home"]), f["home_team_id"],
                            np.where(f["event_team"].eq(f["away"]), f["away_team_id"], np.nan))
    f["team_key"] = f["event_team"]
    f["period_number"] = f["period"].astype(int)
    clock = f["clock"].fillna("0:00").str.extract(r"^(\d+):(\d+(?:\.\d+)?)").astype(float)
    f["sec"] = (clock[0] * 60 + clock[1]).fillna(0.0)
    f["clock_minutes"] = clock[0].fillna(0).astype(int)
    f["clock_seconds"] = np.floor(clock[1].fillna(0)).astype(int)
    f["shot_value"] = pd.to_numeric(f["shot_value"], errors="coerce")

    f = describe(f)
    f, reordered = put_in_order(f)
    f["game_play_number"] = f.groupby("game_id").cumcount() + 1
    f = live_turnovers(f)
    f = number_possessions(f)
    f = context(f)
    f = free_throw_trips(f)
    f = shot_locations(f, shots)

    # Players: ESPN's athlete ids, found by name in that team's box scores.
    is_player = f["name_key"].notna() & f["name_key"].ne("team") & f["team_id"].notna()
    scored = f["score_value"].where(f["scoring_play"], 0)
    first_names = f[is_player].assign(points=scored[is_player]).groupby(["game_id", "team_id", "name_key"]).agg(
        points=("points", "sum"), rows=("points", "size")).reset_index()
    second_names = f.loc[f["name_key_2"].notna() & f["team_id"].notna(), ["game_id", "team_id", "name_key_2"]]
    second_names = second_names.drop_duplicates().rename(columns={"name_key_2": "name_key"}).assign(points=0, rows=0)
    named = pd.concat([first_names, second_names]).groupby(["game_id", "team_id", "name_key"], as_index=False).sum()
    named["team_id"] = named["team_id"].astype(int)
    ids, missing = player_ids(named, box)
    # A player the box scores do not know still holds a place on the floor: a negative id of their own.
    for n, (team, key, _) in enumerate(sorted(missing)):
        ids[(team, key)] = -(n + 1)
    lookup = pd.Series(ids, dtype="float64")
    lookup.index = pd.MultiIndex.from_tuples(lookup.index)

    def athlete(keys: pd.Series) -> pd.Series:
        pairs = pd.MultiIndex.from_arrays([f["team_id"].fillna(-1).astype(int), keys.fillna("")])
        return pd.Series(lookup.reindex(pairs).to_numpy(), index=f.index)

    first, second = athlete(f["name_key"]), athlete(f["name_key_2"])
    box_name = box.drop_duplicates("athlete_id").set_index("athlete_id")["athlete_display_name"]
    display = first.map(box_name).fillna(f["name_1"])
    f["athlete_id_1"] = first
    f["shooter_player_id"] = first.where(f["is_field_goal"])
    f["shooter_player_name"] = display.where(f["is_field_goal"])
    f["assist_player_id"] = second.where(f["is_assisted"])
    f["turnover_player_id"] = first.where(f["is_turnover"])
    f["turnover_player_name"] = display.where(f["is_turnover"] & ~f["is_team_play"])
    f["sub_in_player_id"] = first.where(f["event_type"].eq("Enters Game"))
    f["sub_out_player_id"] = first.where(f["event_type"].eq("Leaves Game"))
    f["text"] = f["event_description"]
    f["sequence_number"] = f["game_play_number"]
    f["id"] = f["game_id"].astype("int64") * 10000 + f["game_play_number"]

    shots_taken = f["is_field_goal"]
    report = {
        "games": int(f["game_id"].nunique()),
        "plays": int(len(f)),
        "sides_flipped": int(sides["flipped"].sum()),
        "sides_by_score": int((~sides["by_names"]).sum()),
        "score_columns_swapped": int(swapped_games.reindex(sides.index).sum()),
        "finals_off": int((sides["score_gap"] > 0).sum()),
        "clock_readings_reordered": int(reordered),
        "players": sum(1 for athlete_id in ids.values() if athlete_id > 0),
        "players_not_in_box": missing,
        "shots": int(shots_taken.sum()),
        "shots_located": int((shots_taken & f["coordinate_x_raw"].notna()).sum()),
        "shots_located_by_time": int(f["shot_match"].eq("time").sum()),
    }
    return f[OUTPUT_COLUMNS], report


def convert(raw_dir: Path = config.RAW_DIR, year: int | None = None, force: bool = False) -> dict:
    """Write the converted play-by-play of a season whose plays come from the NCAA files.

    Returns the account build() gives, which is also kept beside the file. A converted
    file newer than everything it is made from is left as it is unless ``force`` is set.
    """
    year = year or config.SEASON_YEAR
    target = config.raw_path("pbp", raw_dir, year)
    account = target.with_suffix(".json")
    made_from = [config.raw_path(kind, raw_dir, year) for kind in ("ncaa_pbp", "ncaa_shots", "schedule", "player_box")]
    made_from.append(Path(__file__))
    if (not force and target.exists() and account.exists()
            and target.stat().st_mtime > max(path.stat().st_mtime for path in made_from)):
        return {**json.loads(account.read_text()), "status": "unchanged"}

    pbp = pd.read_parquet(made_from[0], columns=PBP_COLUMNS)
    shots = pd.read_parquet(made_from[1], columns=SHOT_COLUMNS)
    schedule = pd.read_parquet(made_from[2])
    box = pd.read_parquet(made_from[3], columns=["game_id", "team_id", "athlete_id", "athlete_display_name", "minutes", "points"])
    rows, report = build(pbp, shots, schedule, box)
    partial = target.with_name(target.name + ".part")
    rows.to_parquet(partial, index=False)
    partial.replace(target)
    report = {**report, "path": str(target)}
    account.write_text(json.dumps(report, indent=1) + "\n")
    return {**report, "status": "converted"}


def summary(report: dict) -> str:
    """One line for the run log."""
    return (f'{report["games"]} games from the NCAA files ({report["status"]}), '
            f'{report["shots_located"]} of {report["shots"]} shots located, '
            f'{report["players"]} player names matched to ESPN ids, {len(report["players_not_in_box"])} not in a box score')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the downloaded files")
    parser.add_argument("--season", type=int, required=True, metavar="YEAR", help="the season, by the year it ends in")
    parser.add_argument("--force", action="store_true", help="convert even when the converted file looks up to date")
    args = parser.parse_args()
    config.use_season(args.season)
    report = convert(args.raw, args.season, force=args.force)
    missing = report.pop("players_not_in_box")
    for key, value in report.items():
        print(f"{key}: {value}")
    print(f"players not found in the box scores: {len(missing)}")
    for team, key, rows in missing[:20]:
        print(f"  team {team}: {key} ({rows} rows)")


if __name__ == "__main__":
    main()
