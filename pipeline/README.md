# Pipeline

Python that builds the JSON in `site/data/` from ESPN's play-by-play.

## Where the data comes from

ESPN's men's college basketball feed, through the public daily release that the hoopR project
(sportsdataverse) keeps on GitHub. Four season files are downloaded into `data_raw/hoopr/`, which
is never committed: play-by-play, player box scores, team box scores and the schedule. hoopR
refreshes them each morning, about 7 AM Eastern, so a game shows up the morning after it is played.

## Run it

```
pip install -r pipeline/requirements.txt
python -m pipeline.run_all            # download what changed, then rebuild every file
python -m pipeline.run_all --offline  # rebuild from the files already downloaded
```

The run prints one line per step and ends with the number of games built and flagged. A game is
flagged when a team's minutes do not total 200 (plus 25 per overtime), when a player's rebuilt
minutes are more than 2.5 from the box score, or when the possession points do not equal the
final score. Flags are also written to `site/data/status.json`.

## Steps

| Module | Writes |
| --- | --- |
| `hoopr_fetch.py` | `data_raw/hoopr/*.parquet` and a manifest of what was downloaded and when |
| `build_roster.py` | Roster rows with ESPN headshot links in `players_index.json`, the player lookup in `lineup_data_<season>.json`, and the name lookup in `team_data*.json` |
| `build_schedule.py` | `schedule_<season>.json`, played and upcoming games, times in Central |
| `build_shot_charts.py` | `shot_charts_<season>.json`: possessions, shots, free throws, turnovers, events and box rows, each with the five players on the floor, plus Division I comparison numbers |
| `build_lineups.py` | The `duos`, `trios`, `quads` and `fiveman` lists in `lineup_data_<season>.json`: possessions, minutes and rates for every group that shared the floor |
| `run_all.py` | Runs the steps above and updates `status.json` |

Supporting modules: `config.py` (team, season, paths), `source.py` (reads the raw files),
`stints.py` (who is on the floor), `zones.py` (shot zones), `league.py` (Division I averages).

## How lineups are rebuilt

Starters come from the box score. Substitution rows are applied in order, and every substitution
a team makes in one stoppage is applied together, so there are always five on the floor through a
set of free throws. Free throws are credited to the lineup that was on the floor for the last
live play.

Checked on the 12 games through Dec 18, 2026: each team totals 200 minutes, no player is more than
1.3 minutes from the box score (ESPN rounds minutes to whole numbers), possession points equal the
final score in every game, and field goals, threes, free throws, turnovers and offensive rebounds
match the official team box for both teams.

The lineup combinations are added up from the same records. The five-man units' possessions sum
to the team's possessions, their minutes to 479 of the 480 played, and their plus-minus to the
season scoring margin.

## Division I comparison numbers

`shot_charts_<season>.json` carries three league-wide blocks, all measured on this season's games
between Division I teams:

- `zoneBench`: field goal percentage by shot zone, for the "vs LG" columns and zone colours.
- `gameNorms`: mean and standard deviation of single-game team rates (effective field goal
  percentage, turnover rate, offensive rebound rate, free throw rate, three-point percentage,
  three-point rate, rim share), for the recap's percentiles.
- `leagueAvg`: pooled Division I averages, for the on/off tool.

A team with fewer than six games in the feed is treated as outside Division I.

## Not built yet

- Season player and team tables (`team_data` players, lineups and on/off; `team_stats`).
- League files for opponents (`league_lite_shots`, `league_roster`), which the upcoming-game
  scouting panel and the opponent strength split need.
- The portal pool.
- Licensed refresh on the PC. KenPom, Synergy exports and Evan Miya files are read from the PC and
  never committed in raw form.
- A schedule. Nothing runs on its own yet.
