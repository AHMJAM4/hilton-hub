"""Write shot_charts_<season>.json.

One record for every possession, shot, free throw and turnover in the focus
team's finished games, each tagged with the focus team's five on the floor.
The in-season, shot chart, box score, report, lineup study and player stat
pages all read this file. The record layout follows docs/data_shapes.md.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config, league, source, zones
from .stints import minutes_check, track_game

SHOT_LABEL = {"jump_shot": "Jump Shot", "layup": "Layup", "dunk": "Dunk", "tip": "Tip Shot", "hook": "Hook Shot"}
# Descriptors the scorer attached to a shot, in the order they read in a label
# such as "Driving Layup" or "Pullup Jump Shot". The pages sort shots into
# types by these words. Scorers tag only some jumpers, so a jumper with no
# descriptor is not known to be a catch-and-shoot attempt.
SHOT_DESCRIPTORS = [
    ("is_alley_oop", "Alley Oop"), ("is_putback_type", "Putback"), ("is_driving", "Driving"),
    ("is_running", "Running"), ("is_cutting", "Cutting"), ("is_reverse", "Reverse"),
    ("is_finger_roll", "Finger Roll"), ("is_pullup", "Pullup"), ("is_step_back", "Step Back"),
    ("is_turnaround", "Turnaround"), ("is_fadeaway", "Fadeaway"), ("is_floater", "Floating"),
    ("is_bank", "Bank"),
]
TURNOVER_LABEL = {
    "bad_pass": "Bad Pass",
    "out_of_bounds_bad_pass": "Bad Pass (Out of Bounds)",
    "traveling": "Traveling",
    "shot_clock": "Shot Clock",
    "five_seconds": "5 Seconds",
    "lane_violation": "Lane Violation",
}
# Rows that happen during a stoppage. The lineup for a free throw trip or a
# possession is the one on the floor at the last row that is not one of these.
STOPPAGE_ROWS = {
    "Substitution", "MadeFreeThrow", "OfficialTVTimeOut", "ShortTimeOut", "RegularTimeOut",
    "End Period", "End Game", "Dead Ball Rebound",
}

SHOT_CLOCK = 30          # seconds at the start of a possession
RESET_CLOCK = 20         # seconds after an offensive rebound
EARLY_SECONDS = 8        # a shot this soon after the possession starts is "early"
LATE_WINDOW = 7          # a shot with this little shot clock left is "late"


def _true(value) -> bool:
    return bool(value) if pd.notna(value) else False


def _int(value, default: int = 0) -> int:
    return int(value) if pd.notna(value) else default


def _shot_label(row) -> str:
    words = [word for flag, word in SHOT_DESCRIPTORS if _true(getattr(row, flag, None))]
    return " ".join(words + [SHOT_LABEL.get(row.shot_family if pd.notna(row.shot_family) else "", "Shot")])


def _leverage(row) -> str:
    """low = garbage time, high = clutch, med = everything else (hoopR's flags)."""
    if _true(row.is_garbage_time):
        return "low"
    return "high" if _true(row.is_clutch) else "med"


def _is_stoppage(type_text: str) -> bool:
    return type_text in STOPPAGE_ROWS or type_text.startswith("Coach's Challenge")


def _turnover_label(row, previous, stolen: bool) -> str:
    label = TURNOVER_LABEL.get(row.turnover_type_std if pd.notna(row.turnover_type_std) else "")
    if label:
        return label
    # The feed files an offensive foul as a foul row followed by a plain turnover.
    if (previous is not None and previous.type_text == "PersonalFoul" and previous.foul_class == "offensive"
            and _int(previous.athlete_id_1) == _int(row.athlete_id_1)):
        return "Offensive Foul"
    return "Lost Ball" if stolen else "Turnover"


def game_records(game: source.Game, plays: pd.DataFrame, box: pd.DataFrame, names: dict) -> dict:
    """Every record for one game, plus the checks that say whether to trust it."""
    team = config.TEAM_ID
    lineups = track_game(plays, box)
    rows = list(lineups.plays.itertuples(index=False))
    on_now = list(lineups.on_court(team))

    # Lineup at the last live action up to each row (see STOPPAGE_ROWS).
    on_live, last = [], None
    for i, row in enumerate(rows):
        if last is None or not _is_stoppage(row.type_text):
            last = on_now[i]
        on_live.append(last)

    tag = {"gid": str(game.id), "gord": game.order, "loc": game.loc, "wl": game.wl, "st": game.st}
    shots, fts, turnovers, events = [], [], [], []
    by_possession: dict = defaultdict(list)
    chance_start: dict = {}          # possession number -> elapsed time of its latest offensive rebound
    last_made_value: dict = {}       # possession number -> value of its latest made basket

    for i, row in enumerate(rows):
        if pd.isna(row.team_id):
            continue
        row_team = int(row.team_id)
        side = "off" if row_team == team else "def"
        period = int(row.period_number)
        possession = _int(row.possession_number, -1)
        if possession >= 0:
            by_possession[possession].append(i)
        kind = row.type_text

        if _true(row.is_field_goal):
            shooter = _int(row.shooter_player_id) or _int(row.athlete_id_1)
            made = 1 if _true(row.scoring_play) else 0
            value = 3 if _int(row.points_attempted) == 3 else 2
            second_chance = possession in chance_start
            if second_chance:
                since, limit = lineups.plays["elapsed"].iloc[i] - chance_start[possession], RESET_CLOCK
            else:
                since = float(row.seconds_into_possession) if pd.notna(row.seconds_into_possession) else None
                limit = SHOT_CLOCK
            if since is None:
                clock = "mid"
            elif since <= EARLY_SECONDS:
                clock = "early"
            else:
                clock = "late" if since >= limit - LATE_WINDOW else "mid"
            if made:
                last_made_value[possession] = value
            shots.append({
                **tag, "p": period, "side": side, "pid": shooter,
                "shooter": names.get(shooter, row.shooter_player_name if pd.notna(row.shooter_player_name) else ""),
                "made": made,
                "astd": 1 if made and _true(row.is_assisted) else 0,
                "val": value,
                "dist": _int(round(row.shot_distance)) if pd.notna(row.shot_distance) else 0,
                "sub": _shot_label(row),
                # Tenths of a foot from the basket: x across the floor (negative is the
                # shooter's left when facing the basket), y out toward half court.
                "x": int(round((float(row.coordinate_x_raw) - 25) * 10)),
                "y": int(round(float(row.coordinate_y_raw) * 10)),
                "clk": clock,
                "oreb": 1 if second_chance else 0,
                "offTov": 1 if "turnover" in str(row.possession_start_type) else 0,
                "trans": 1 if _true(row.is_transition) else 0,
                "lev": _leverage(row),
                "on": list(on_now[i]),
            })
            if made and side == "off" and pd.notna(row.assist_player_id):
                events.append({**tag, "p": period, "pid": int(row.assist_player_id), "type": "AST",
                               "lev": _leverage(row), "on": list(on_now[i])})

        elif kind == "MadeFreeThrow":
            trip = row.ft_trip_kind if pd.notna(row.ft_trip_kind) else ""
            and_one = 1 if trip == "and_one" else 0
            if and_one:
                value = last_made_value.get(possession, 2)
            elif trip == "shooting":
                value = 3 if _int(row.ft_attempts) == 3 else 2
            else:
                value = 0                     # bonus and technical free throws
            # The pages count a missed last free throw as a rebound chance and
            # find it by this text. A technical free throw is never rebounded.
            if trip == "technical" or pd.isna(row.ft_number) or pd.isna(row.ft_attempts):
                label = "Technical Free Throw" if trip == "technical" else "Free Throw"
            else:
                label = f"Free Throw {_int(row.ft_number)} of {_int(row.ft_attempts)}"
            fts.append({
                **tag, "p": period, "side": side, "pid": _int(row.athlete_id_1), "sub": label,
                "made": 1 if _true(row.scoring_play) else 0, "val": value, "and1": and_one,
                "lev": _leverage(row), "on": list(on_live[i]),
            })

        elif _true(row.is_turnover):
            steal = None
            for nxt in rows[i + 1:i + 3]:
                if nxt.type_text == "Steal" and _int(nxt.possession_number, -2) == possession:
                    steal = nxt
                    break
            player = _int(row.turnover_player_id)
            stealer = _int(steal.athlete_id_1) if steal is not None else 0
            turnovers.append({
                **tag, "p": period, "side": side, "pid": player,
                "player": names.get(player, row.turnover_player_name if pd.notna(row.turnover_player_name) else "Team") if player else "Team",
                "sub": _turnover_label(row, rows[i - 1] if i else None, steal is not None),
                "live": 1 if steal is not None or _true(row.is_live_ball_turnover) else 0,
                "spid": stealer,
                "stealer": names.get(stealer, "") if stealer else "",
                "lev": _leverage(row), "on": list(on_now[i]),
            })

        elif kind == "Offensive Rebound":
            if possession >= 0:
                chance_start[possession] = lineups.plays["elapsed"].iloc[i]
            if side == "off" and pd.notna(row.athlete_id_1):
                events.append({**tag, "p": period, "pid": int(row.athlete_id_1), "type": "OREB",
                               "lev": _leverage(row), "on": list(on_now[i])})

        elif kind in ("Defensive Rebound", "Steal", "Block Shot"):
            if side == "off" and pd.notna(row.athlete_id_1):
                event = {"Defensive Rebound": "DREB", "Steal": "STL", "Block Shot": "BLK"}[kind]
                events.append({**tag, "p": period, "pid": int(row.athlete_id_1), "type": event,
                               "lev": _leverage(row), "on": list(on_now[i])})

    # Possessions. hoopR numbers them; one is kept when the offense took a shot,
    # a free throw or turned it over, the same rule as the box score estimate.
    possessions, stray_points = [], 0
    numbers = sorted(by_possession)
    for n, possession in enumerate(numbers):
        idx = by_possession[possession]
        offense = next((int(rows[i].offense_team_id) for i in idx if pd.notna(rows[i].offense_team_id)), None)
        if offense is None:
            continue
        own = [rows[i] for i in idx if int(rows[i].team_id) == offense]
        attempts = sum(1 for r in own if _true(r.is_field_goal) or r.type_text == "MadeFreeThrow" or _true(r.is_turnover))
        stray_points += sum(_int(rows[i].score_value) for i in idx
                            if int(rows[i].team_id) != offense and _true(rows[i].scoring_play))
        if not attempts:
            continue
        following = by_possession[numbers[n + 1]] if n + 1 < len(numbers) else []
        ended_on_rebound = any(rows[i].possession_start_type == "after_def_rebound" for i in following[:1])
        possessions.append({
            **tag, "p": int(rows[idx[-1]].period_number),
            "side": "off" if offense == team else "def",
            "pts": sum(_int(r.score_value) for r in own if _true(r.scoring_play)),
            "oreb": sum(1 for r in own if r.type_text == "Offensive Rebound"),
            "dreb": 1 if ended_on_rebound else 0,
            "start": str(rows[idx[0]].possession_start_type or "").replace("after_", ""),
            "trans": 1 if any(_true(r.is_transition) for r in own) else 0,
            "lev": _leverage(rows[idx[-1]]),
            "on": list(on_live[idx[-1]]),
        })

    check = minutes_check(lineups, box)
    plus_minus = {(r.team_id, r.athlete_id): r.plus_minus for r in check.itertuples(index=False)}
    box_players = []
    for r in box.itertuples(index=False):
        minutes = pd.to_numeric(r.minutes, errors="coerce")
        minutes = 0 if pd.isna(minutes) else int(round(float(minutes)))
        if minutes <= 0 and _int(r.points) == 0 and _int(r.field_goals_attempted) == 0:
            continue
        box_players.append({
            "gid": str(game.id), "side": "off" if int(r.team_id) == team else "def",
            "pid": int(r.athlete_id), "name": r.athlete_display_name, "min": minutes,
            "pts": _int(r.points), "fgm": _int(r.field_goals_made), "fga": _int(r.field_goals_attempted),
            "fg3m": _int(r.three_point_field_goals_made), "fg3a": _int(r.three_point_field_goals_attempted),
            "ftm": _int(r.free_throws_made), "fta": _int(r.free_throws_attempted),
            "orb": _int(r.offensive_rebounds), "drb": _int(r.defensive_rebounds), "ast": _int(r.assists),
            "stl": _int(r.steals), "blk": _int(r.blocks), "tov": _int(r.turnovers), "pf": _int(r.fouls),
            "pm": int(plus_minus.get((int(r.team_id), int(r.athlete_id)), 0)),
        })

    team_minutes = check.groupby("team_id")["rebuilt_min"].sum()
    report = {
        "game": game.label,
        "lineup_issues": len(lineups.issues),
        "periods": int(plays["period_number"].max()),
        "team_minutes": round(float(team_minutes.get(team, 0)), 1),
        "worst_minutes_gap": float(check.loc[check["team_id"] == team, "diff"].abs().max()),
        "poss_off": sum(1 for p in possessions if p["side"] == "off"),
        "poss_def": sum(1 for p in possessions if p["side"] == "def"),
        "pts_off": sum(p["pts"] for p in possessions if p["side"] == "off"),
        "pts_def": sum(p["pts"] for p in possessions if p["side"] == "def"),
        "score": f"{game.team_score}-{game.opp_score}",
        "stray_points": stray_points,
        "shots": len(shots),
    }
    # Seconds each Iowa State five spent on the floor together, for lineup minutes.
    stints = [{"gid": str(game.id), "wl": game.wl, "on": list(five), "sec": round(seconds, 1)}
              for (team_id, five), seconds in lineups.lineup_seconds.items() if team_id == team]
    return {"stints": stints,
            "poss": possessions, "shots": shots, "fts": fts, "turnovers": turnovers, "events": events,
            "boxPlayers": box_players, "report": report}


def build(raw_dir: Path = config.RAW_DIR, out_dir: Path = config.SITE_DATA) -> dict:
    games = [g for g in source.team_games(source.read("schedule", raw_dir)) if g.final]
    ids = [g.id for g in games]
    plays = source.game_rows("pbp", ids, raw_dir)
    box = source.game_rows("player_box", ids, raw_dir)
    box = box.assign(team_id=box["team_id"].astype(int), athlete_id=box["athlete_id"].astype(int))
    names = dict(zip(box["athlete_id"], box["athlete_display_name"]))

    out = {key: [] for key in ("poss", "shots", "fts", "turnovers", "events", "boxPlayers")}
    stints: list = []
    reports = []
    for game in games:
        records = game_records(game, plays[plays["game_id"] == game.id], box[box["game_id"] == game.id], names)
        reports.append(records.pop("report"))
        stints.extend(records.pop("stints"))
        for key, value in records.items():
            out[key].extend(value)

    league_shots = source.read(
        "pbp", raw_dir, filters=[("is_field_goal", "==", True)],
        columns=["game_id", "team_id", "scoring_play", "points_attempted", "shot_distance",
                 "coordinate_x_raw", "coordinate_y_raw"])
    bench = zones.league_benchmarks(league_shots)
    team_box = source.read("team_box", raw_dir)
    norms = league.game_norms(team_box, league_shots)

    on_floor = {athlete for p in out["poss"] for athlete in p["on"]}
    with_photo = box.dropna(subset=["athlete_id", "athlete_headshot_href"])
    photos = {int(a): str(url) for a, url in zip(with_photo["athlete_id"], with_photo["athlete_headshot_href"])}
    payload = {
        "meta": {
            "season": config.SEASON_LABEL, "team": config.TEAM_ABBR,
            "total_games": len(games), "total_poss": len(out["poss"]), "total_shots": len(out["shots"]),
            "total_fts": len(out["fts"]), "total_turnovers": len(out["turnovers"]),
            "source": "ESPN play-by-play via hoopR",
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "games": [{"id": str(g.id), "label": g.label, "date": g.date, "opp": g.opp_abbr,
                   "oppName": g.opp_name, "loc": g.loc, "wl": g.wl} for g in reversed(games)],
        # photoUrl is ESPN's headshot link from the box score, when ESPN has one.
        "players": sorted(({"id": a, "name": names[a], **({"photoUrl": photos[a]} if a in photos else {})}
                           for a in on_floor), key=lambda p: p["name"]),
        "leagueZones": [],
        # Division I field goal percentage by zone this season, for the "vs LG" columns.
        "zoneBench": bench["pct"],
        "zoneBenchAttempts": bench["attempts"],
        "zoneBenchGames": bench["games"],
        # Division I single-game means and spreads, for the recap's percentiles.
        "gameNorms": norms,
        # Division I averages, for the on/off tool's comparisons.
        "leagueAvg": league.league_averages(team_box),
        **out,
    }
    path = out_dir / f"shot_charts_{config.SEASON_LABEL}.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return {"path": str(path), "games": reports, "bench": bench, "payload": payload, "stints": stints}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder holding the hoopR files")
    parser.add_argument("--out", type=Path, default=config.SITE_DATA, help="folder to write the page file into")
    args = parser.parse_args()
    result = build(args.raw, args.out)
    for r in result["games"]:
        print(r)
    print("wrote", result["path"])


if __name__ == "__main__":
    main()
