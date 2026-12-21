"""Lay columns from a staff file over the portal board.

    python -m pipeline.staff_columns                 # reads data_raw/staff/columns.json
    python -m pipeline.staff_columns path/to/columns.json --show 20

The portal pool (site/data/portal_pool_<season>.json) is built from public
data. Staff keep numbers of their own for the same players: an in-house
rating, a model's projection, a scout's grade. This step reads such numbers
from a CSV, finds each row's player in the pool, and writes
site/data/staff_columns_<season>.json, which the board shows as extra columns
when the file is there. That file is listed in .gitignore, and the settings
and the CSV live under data_raw/, which is too: staff numbers do not belong in
the repository, and neither does the file that names them.

``python -m pipeline.run_all`` runs this step after the pool whenever
data_raw/staff/columns.json exists, so the columns follow every rebuild.

The settings file is JSON and sits beside the CSV it describes:

    {
      "title": "Model",                      what the group of columns is called
      "source": "ratings.csv",               the CSV, relative to this file
      "asOf": "2026-12-20",                  optional: the day the numbers are from
      "name": "player", "team": "school",    its player name and team name columns
      "minutes": "min_pct",                  optional: share of team minutes, 0 to 100,
                                             used only to double-check a match by near name
      "espnId": "espn_id",                   optional: a column that already holds ESPN athlete ids
      "idMap": {                             optional: another CSV that links the source's own
        "file": "ids.csv",                   player key to ESPN athlete ids
        "key": "player_key",                 the key column in the source
        "from": "player_key", "to": "espn_id",   the same key and the ESPN id in the other CSV
        "where": {"season": 2027}            optional: keep only its rows with these values
      },
      "columns": [
        {"field": "rating", "label": "RATING", "digits": 1, "main": true,
         "tip": "What the number is, for the column's tooltip"}
      ],
      "footnote": "A sentence or two for the foot of the board."
    }

The column marked "main" becomes the board's first column and its opening sort.
A column can also carry "signed": true (a plus sign in front of positive
numbers) and "lowerIsBetter": true (its percentile is turned over).

How a row finds its player
--------------------------
1. By ESPN athlete id, when the source or the id map gives one that is in the
   pool. It is accepted when the names agree, or when the pool player is on the
   team the source row names (a nickname in one place and a full name in the other).
2. Teams are named differently everywhere ("Iowa St." and "Iowa State"), so no
   list of spellings is kept. A source team is paired with the pool team that
   most of its already-identified players are on: players matched by id, and
   players whose full name occurs once in the source and once in the pool.
3. Within a paired team, by full name; then by last name and first initial;
   then by last name alone; then by a near spelling. Each step only takes a
   pair that is the only candidate on both sides.
4. A row whose team could not be paired is matched only on a full name that
   occurs once in each file.

Names are compared without case, accents, punctuation, nicknames in brackets or
quotes, and suffixes (Jr., III). With a minutes column, a match by anything
looser than the full name is dropped when the two files disagree by more than
MINUTES_GAP points on the player's share of minutes.

A percentile is worked out for each column the way the pool does it: among
Division I rotation players at the same position, players level with each
other sharing a place.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

from . import config

SETTINGS = config.ROOT / "data_raw" / "staff" / "columns.json"     # where run_all looks for the settings
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v", "lll", "2nd", "3rd"}
NEAR_NAME = 0.85        # how alike two full names must be to count as one spelt two ways
MINUTES_GAP = 25.0      # points of minutes share before a loose match is not believed
TEAM_SHARE = 0.6        # share of a source team's identified players that must sit on one pool team


def clean(name) -> str:
    """A name without case, accents, punctuation, bracketed or quoted nicknames, or suffixes."""
    text = unicodedata.normalize("NFD", str(name or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn").lower()
    text = re.sub(r"\([^)]*\)|\"[^\"]*\"|“[^”]*”", " ", text)
    text = re.sub(r"['’`.]", "", text)
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    return " ".join(word for word in words if word not in SUFFIXES)


def number(text):
    try:
        value = float(str(text).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return value if value == value and abs(value) != float("inf") else None


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def column(rows: list[dict], wanted: str) -> str:
    """The CSV's own spelling of a column name. Spreadsheets leave stray characters in front of some."""
    if not rows:
        raise SystemExit("The source file has no rows")
    names = list(rows[0].keys())
    if wanted in names:
        return wanted
    tidy = lambda text: re.sub(r"[^a-z0-9/%+]+", "", str(text).lower())      # noqa: E731
    found = [name for name in names if tidy(name) == tidy(wanted)]
    if len(found) != 1:
        raise SystemExit(f'No column "{wanted}" in the source file')
    return found[0]


def espn_ids(settings: dict, folder: Path, rows: list[dict]) -> list[str | None]:
    """An ESPN athlete id for each source row, where the settings give a way to find one."""
    def as_id(value):
        found = number(value)
        return str(int(found)) if found is not None and found > 0 else None

    if settings.get("espnId"):
        name = column(rows, settings["espnId"])
        return [as_id(row[name]) for row in rows]
    link = settings.get("idMap")
    if not link:
        return [None] * len(rows)
    table = read_csv(folder / link["file"])
    wanted = link.get("where") or {}

    def kept(row: dict) -> bool:
        """True when the row has every value the settings ask for (2027 and "2027.0" are the same number)."""
        for name, value in wanted.items():
            have, a, b = row.get(name, ""), number(row.get(name, "")), number(value)
            if (a != b) if (a is not None and b is not None) else (str(have).strip() != str(value)):
                return False
        return True

    lookup = {}
    for row in table:
        athlete = as_id(row.get(link["to"])) if kept(row) else None
        if athlete:
            lookup[str(row.get(link["from"], "")).strip()] = athlete
    key = column(rows, link["key"])
    return [lookup.get(str(row[key]).strip()) for row in rows]


class Matcher:
    """Pairs source rows with pool players. `found[i]` is the pool id for source row i."""

    def __init__(self, pool_players: list[dict], rows: list[dict], ids: list, minutes: list):
        self.players = pool_players
        self.by_id = {player["id"]: player for player in pool_players}
        self.rows, self.ids, self.minutes = rows, ids, minutes
        self.found: dict[int, str] = {}
        self.how: dict[int, str] = {}
        self.taken: set[str] = set()
        self.dropped: list[str] = []

    def take(self, at: int, player: dict, how: str) -> None:
        self.found[at], self.how[at] = player["id"], how
        self.taken.add(player["id"])

    def believable(self, at: int, player: dict) -> bool:
        """False when both files give a minutes share and they are far apart."""
        mine, theirs = self.minutes[at], player.get("minPct")
        return mine is None or theirs is None or abs(mine - theirs) <= MINUTES_GAP

    def pair_teams(self) -> dict:
        """{source team: pool team index}, from players already identified."""
        votes: dict = defaultdict(Counter)
        for at, row in enumerate(self.rows):
            player = self.by_id.get(self.ids[at]) if self.ids[at] else None
            if player is not None and clean(player["name"]) == row["_name"]:
                votes[row["_team"]][player["team"]] += 1
        source_names = Counter(row["_name"] for row in self.rows)
        pool_names = defaultdict(list)
        for player in self.players:
            pool_names[clean(player["name"])].append(player)
        for row in self.rows:
            same = pool_names.get(row["_name"], [])
            if row["_name"] and source_names[row["_name"]] == 1 and len(same) == 1:
                votes[row["_team"]][same[0]["team"]] += 1
        pairs, claimed = {}, Counter()
        for team, counts in votes.items():
            (winner, most), total = counts.most_common(1)[0], sum(counts.values())
            if most >= 2 and most / total >= TEAM_SHARE:
                pairs[team] = winner
                claimed[winner] += 1
        # Two source teams on one pool team means one of them is wrong: keep neither.
        return {team: winner for team, winner in pairs.items() if claimed[winner] == 1}

    def run(self) -> dict:
        teams = self.pair_teams()
        # 1. ESPN ids.
        for at, row in enumerate(self.rows):
            player = self.by_id.get(self.ids[at]) if self.ids[at] else None
            if player is None or player["id"] in self.taken:
                continue
            same_name = clean(player["name"]) == row["_name"]
            if same_name or teams.get(row["_team"]) == player["team"]:
                self.take(at, player, "id")
            else:
                self.dropped.append(f'{row["_shown"]}: the id given is {player["name"]}, on another team')

        # 2 and 3. Inside each paired team, tightest rule first.
        roster = defaultdict(list)
        for player in self.players:
            roster[player["team"]].append(player)

        def last(name):
            return name.split()[-1] if name else ""

        def nested(a, b):
            one, two = a.split(), b.split()
            return len(set(one) & set(two)) >= 2 and one[:1] == two[:1] and (set(one) <= set(two) or set(two) <= set(one))

        rules = [
            ("name", lambda a, b: a == b),
            ("initial", lambda a, b: last(a) == last(b) and a[:1] == b[:1]),
            ("last name", lambda a, b: last(a) == last(b)),
            ("near name", lambda a, b: nested(a, b) or SequenceMatcher(None, a, b).ratio() >= NEAR_NAME),
        ]
        by_team = defaultdict(list)
        for at, row in enumerate(self.rows):
            if at not in self.found and row["_team"] in teams and row["_name"]:
                by_team[teams[row["_team"]]].append(at)
        for team, waiting in by_team.items():
            for how, alike in rules:
                open_rows = [at for at in waiting if at not in self.found]
                open_players = [p for p in roster[team] if p["id"] not in self.taken]
                names = {p["id"]: clean(p["name"]) for p in open_players}
                for at in open_rows:
                    mine = self.rows[at]["_name"]
                    fits = [p for p in open_players if p["id"] not in self.taken and alike(mine, names[p["id"]])]
                    if len(fits) != 1:
                        continue
                    rivals = [other for other in open_rows
                              if other not in self.found and alike(self.rows[other]["_name"], names[fits[0]["id"]])]
                    if len(rivals) != 1:
                        continue
                    if how != "name" and not self.believable(at, fits[0]):
                        self.dropped.append(f'{self.rows[at]["_shown"]}: {fits[0]["name"]} fits by {how}, '
                                            f"but the minutes are far apart")
                        continue
                    self.take(at, fits[0], how)

        # 4. Rows on a team that could not be paired: a full name that occurs once in each file.
        source_names = Counter(row["_name"] for row in self.rows)
        pool_names = defaultdict(list)
        for player in self.players:
            pool_names[clean(player["name"])].append(player)
        for at, row in enumerate(self.rows):
            same = pool_names.get(row["_name"], [])
            if (at not in self.found and row["_team"] not in teams and row["_name"]
                    and source_names[row["_name"]] == 1 and len(same) == 1 and same[0]["id"] not in self.taken):
                self.take(at, same[0], "name")
        return teams


def percentiles(values: dict, players: list[dict], lower_is_better: bool = False) -> dict:
    """{pool id: percentile} among rotation players at the same position, as build_pool.percentiles does it."""
    pools = defaultdict(list)
    for player in players:
        if player["q"] and player["pos"] and values.get(player["id"]) is not None:
            pools[player["pos"]].append(values[player["id"]])
    for pool in pools.values():
        pool.sort()
    out = {}
    for player in players:
        value, pool = values.get(player["id"]), pools.get(player["pos"], [])
        if value is None or len(pool) < 2:
            continue
        below = bisect.bisect_left(pool, value)
        level = bisect.bisect_right(pool, value) - below
        rank = 100 * (below + 0.5 * level) / len(pool)             # players level with him count half
        out[player["id"]] = int(round(100 - rank if lower_is_better else rank))
    return out


def column_id(label: str) -> str:
    """The name the board keeps a column under. It follows the label, so saved filters survive a reordering."""
    return "staff_" + (re.sub(r"[^a-z0-9]+", "_", clean(label)).strip("_") or "column")


def build(settings_path: Path = SETTINGS, data_dir: Path = config.SITE_DATA,
          season: str | None = config.SEASON_LABEL, show: int = 0) -> dict:
    """Write staff_columns_<season>.json. Returns its path, what it holds and a report in lines."""
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    folder = settings_path.parent
    pool_files = sorted(data_dir.glob("portal_pool_*.json"))
    if season:
        pool_files = [path for path in pool_files if path.stem.endswith(season)]
    if not pool_files:
        raise SystemExit(f"No portal pool file in {data_dir}. Run the pipeline first.")
    pool = json.loads(pool_files[-1].read_text(encoding="utf-8"))
    players = [dict(zip(pool["fields"], row)) for row in pool["players"]]

    rows = read_csv(folder / settings["source"])
    name_col, team_col = column(rows, settings["name"]), column(rows, settings["team"])
    minutes_col = column(rows, settings["minutes"]) if settings.get("minutes") else None
    fields = [(column(rows, spec["field"]), spec) for spec in settings["columns"]]
    if sum(1 for _, spec in fields if spec.get("main")) > 1:
        raise SystemExit('Only one column can be marked "main"')
    names = [column_id(str(spec["label"])) for _, spec in fields]
    if len(set(names)) != len(names):
        raise SystemExit("Two columns have the same label")
    for row in rows:
        row["_name"], row["_team"] = clean(row[name_col]), str(row[team_col]).strip()
        row["_shown"] = f"{row[name_col]} ({row[team_col]})"
    ids = espn_ids(settings, folder, rows)
    minutes = [number(row[minutes_col]) if minutes_col else None for row in rows]

    matcher = Matcher(players, rows, ids, minutes)
    teams = matcher.run()

    columns, values_by_column = [], []
    for name, (source, spec) in zip(names, fields):
        digits = int(spec.get("digits", 1))
        values = {}
        for row_at, pool_id in matcher.found.items():
            value = number(rows[row_at][source])
            if value is not None:
                values[pool_id] = round(value, max(digits, 2))
        values_by_column.append(values)
        columns.append({"id": name, "label": str(spec["label"]), "digits": digits,
                        "main": bool(spec.get("main")), "signed": bool(spec.get("signed")),
                        "lowerIsBetter": bool(spec.get("lowerIsBetter")), "tip": str(spec.get("tip", ""))})
    ranks = [percentiles(values, players, col["lowerIsBetter"]) for values, col in zip(values_by_column, columns)]
    listed = sorted({pool_id for values in values_by_column for pool_id in values})
    have = set(listed)
    rotation = [player for player in players if player["q"]]
    covered = sum(1 for player in rotation if player["id"] in have)
    how = Counter(matcher.how.values())
    payload = {
        "season": pool["season"],
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "asOf": str(settings.get("asOf", "")),
        "title": str(settings.get("title", "Staff")),
        "footnote": str(settings.get("footnote", "")),
        "columns": columns,
        "players": {pool_id: [values.get(pool_id) for values in values_by_column] for pool_id in listed},
        "pct": {pool_id: [rank.get(pool_id) for rank in ranks] for pool_id in listed},
        "match": {"rows": len(rows), "matched": len(matcher.found), "byId": how.get("id", 0),
                  "byName": how.get("name", 0), "byNearName": len(matcher.found) - how.get("id", 0) - how.get("name", 0),
                  "rotation": len(rotation), "rotationWithValue": covered},
    }
    out = data_dir / f'staff_columns_{pool["season"]}.json'
    out.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    match = payload["match"]
    lines = [f'{len(columns)} columns for {match["matched"]:,} of {match["rows"]:,} rows '
             f'({match["byId"]:,} found by ESPN id, {match["byName"]:,} by name, {match["byNearName"]:,} by a near name; '
             f'{len(teams)} of {len({row["_team"] for row in rows})} teams paired); '
             f'{match["rotationWithValue"]:,} of {match["rotation"]:,} rotation players in the pool have a value']
    if minutes_col:
        by_id = {player["id"]: player for player in players}
        gaps = sorted(((abs(minutes[at] - by_id[pool_id]["minPct"]), at, pool_id) for at, pool_id in matcher.found.items()
                       if minutes[at] is not None and by_id[pool_id].get("minPct") is not None), reverse=True)
        far = [gap for gap in gaps if gap[0] > MINUTES_GAP]
        lines.append(f"minutes share: {len(gaps):,} matched pairs compared, {len(far)} more than {MINUTES_GAP:g} points apart"
                     + (f", median gap {gaps[len(gaps) // 2][0]:.1f}" if gaps else ""))
        lines += [f'    {rows[at]["_shown"]} -> {by_id[pool_id]["name"]}: {gap:.0f} points apart ({matcher.how[at]})'
                  for gap, at, pool_id in far[:show]]
    if matcher.dropped:
        lines.append(f"{len(matcher.dropped)} possible matches not taken")
        lines += ["    " + line for line in matcher.dropped[:show]]
    if show:
        missing = sorted((player for player in rotation if player["id"] not in have), key=lambda p: -p["min"])
        lines.append(f"rotation players without a value: {len(missing)}")
        lines += [f'    {player["name"]} ({pool["teams"][player["team"]]["name"]}), {player["min"]} minutes'
                  for player in missing[:show]]
        loose = sorted((at for at in range(len(rows)) if at not in matcher.found), key=lambda at: -(minutes[at] or 0))
        lines.append(f"source rows without a player: {len(loose)}")
        lines += [f'    {rows[at]["_shown"]}' + (f", {minutes[at]:g}% of minutes" if minutes[at] is not None else "")
                  for at in loose[:show]]
    return {"path": out, "payload": payload, "lines": lines, "how": dict(matcher.how), "found": dict(matcher.found)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("settings", type=Path, nargs="?", default=SETTINGS,
                        help="the JSON file that describes the staff CSV (default: data_raw/staff/columns.json)")
    parser.add_argument("--data", type=Path, default=config.SITE_DATA, help="the site's data folder")
    parser.add_argument("--season", default=config.SEASON_LABEL, help="the pool to match against, for example 2026-27")
    parser.add_argument("--show", type=int, default=0, metavar="N",
                        help="list up to N of each kind of miss: players without a value, rows without a player")
    args = parser.parse_args()
    if not args.settings.is_file():
        sys.exit(f"No such file: {args.settings}")
    result = build(args.settings, args.data, args.season, args.show)
    print("staff columns: " + result["lines"][0])
    for line in result["lines"][1:]:
        print(line)
    print(f'wrote {result["path"]}')


if __name__ == "__main__":
    main()
