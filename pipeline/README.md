# Pipeline

Python that builds the JSON in `site/data/` from ESPN's play-by-play and box scores.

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
python tools/check_data.py            # check the files it wrote against each other
```

A run takes about 40 seconds, most of it rebuilding the lineups of every Division I game. It
prints one line per step:

```
roster: 15 players, 0 without an ESPN photo
Division I: 365 teams, 1985 games, 3879 of 3958 team-games with clean lineups
feed: 1 game entered twice in the feed, 467 extra plays dropped
feed: 941 shots in 20 games given their value from score_value
schedule: 12 played, 20 upcoming
games: 12 built, 0 flagged
lineups: 59 duos, 132 trios, 157 quads, 77 fiveman
season tables: 13 players, 77 five-man units
league file: 365 teams, 5160 player lines
team splits: 365 teams, Iowa State ranked 25 in adjusted net rating
game log: 3970 team lines, 42676 player lines
```

An Iowa State game is flagged when a team's minutes do not total 200 (plus 25 per overtime), when
a player's rebuilt minutes are more than 2.5 from the box score, when the possession points do
not equal the final score, or when the feed has no usable play-by-play for it (the game is then
left out until it does). Flags are also written to `site/data/status.json`.

## Steps

| Module | Writes |
| --- | --- |
| `hoopr_fetch.py` | `data_raw/hoopr/*.parquet` and a manifest of what was downloaded and when |
| `build_roster.py` | Roster rows with ESPN headshot links in `players_index.json`, the player lookup in `lineup_data_<season>.json`, and the name lookup in `team_data*.json` |
| `season.py` | Nothing. Reads the season once for the steps below: the Division I teams, every game between two of them, both lineups of each game, each game's totals by half and leverage, and the ratings |
| `build_schedule.py` | `schedule_<season>.json`, played and upcoming games, times in Central, each opponent's rank and tier |
| `build_shot_charts.py` | `shot_charts_<season>.json`: Iowa State's possessions, shots, free throws, turnovers, events and box rows, each with the five players on the floor, plus Division I comparison numbers |
| `build_lineups.py` | The `duos`, `trios`, `quads` and `fiveman` lists in `lineup_data_<season>.json`: possessions, minutes and rates for every Iowa State group that shared the floor |
| `build_team_data.py` | `team_data_<season>.json` and `team_data.json`: Iowa State's player season lines, five-man units, and the team with each player on and off the floor |
| `build_league.py` | `league_lite_shots_<season>.json` (every Division I team: rates and shot zones at both ends, a season line per player, most used lineups) and `team_floor_<season>/<team id>.json` (every five-man unit a team has used, and its latest rotations) |
| `build_team_stats.py` | `team_stats_<season>.json`: every team's numbers at home, away, at neutral sites, by opponent tier and by half, with and without garbage time |
| `build_game_log.py` | `league_games_<season>.json`: every team-game and player-game, for the game and streak finder |
| `run_all.py` | Runs the steps above and updates `status.json` |

Supporting modules: `config.py` (team, season, paths), `source.py` (reads the raw files and
puts right what the feed gets wrong),
`teams.py` (who is Division I, conferences), `stints.py` (who is on the floor in one game),
`possessions.py` (what a possession is), `floor.py` (lineups for a whole season, by team),
`splits.py` (totals by half and leverage), `ratings.py` (schedule-adjusted ratings and opponent
tiers), `zones.py` (shot zones), `league.py` (Division I averages and single-game norms).

The shapes of the files are in `docs/data_shapes.md`.

## What counts

**Division I.** ESPN's schedule gives a conference id to every Division I team and to nobody
else, so a team with a conference id is a Division I team: 365 this season. Every league number
on the site counts games between two Division I teams only, the way college ratings are usually
kept, so a win over a lower-division opponent does not pad anyone's numbers. Iowa State's own
pages (shot charts, box scores, lineups) cover every Iowa State game.

**Possessions.** Counted from the play-by-play, not estimated from the box score. hoopR numbers
every possession; one is kept when the team with the ball took a shot, a free throw or turned it
over. The same count is used for Iowa State and for every other team, so a rate on one page means
the same thing on another. A game with no play-by-play falls back on the box score estimate
(about a dozen team-games so far).

**Rates.** Player counting stats are per 100 possessions the player was on the floor for (`PER`
in `build_league.py`), and each field carries that base in its name (`pts100`), so a page cannot
print a number against the wrong label. The file keeps three decimals on them and the pages print
one. The extra decimals are for ranking: rounded to a tenth, blocks put more than two hundred
rotation players level on one figure, and a percentile taken from that sat as much as four
points from the player's true rank. True shooting and usage weigh a free throw attempt at 0.44.

**Rotation players.** A player with at least 20% of his team's minutes (`q` in the league file,
3,293 of 5,160 players). The player stats page ranks percentiles against this group.

**Garbage time and clutch.** hoopR's own flags, carried as `lev` on every Iowa State record and
used for the `competitive` tables in `team_stats`.

## How lineups are rebuilt

Starters come from the box score. Substitution rows are applied in order, and every substitution
a team makes in one stoppage is applied together, so there are always five on the floor through a
set of free throws. Free throws are credited to the lineup that was on the floor for the last
live play.

Checked on Iowa State's 12 games through Dec 18, 2026: each team totals 200 minutes, no player is
more than 1.3 minutes from the box score (ESPN rounds minutes to whole numbers), possession points
equal the final score in every game, and field goals, threes, free throws, turnovers and offensive
rebounds match the official team box for both teams. The five-man units' possessions sum to the
team's possessions, their minutes to 479 of the 480 played, and their plus-minus to the season
scoring margin.

**Every other team.** The same tracker runs over all 1,985 Division I games. A team's game is
"clean" when five players are on the floor all game, the team's minutes add up to within a minute
and no player is more than two minutes from the box score: 3,879 of 3,958 team-games (98%). Lineup
numbers (on-floor ratings, on/off, units, rotations) count clean games only, and each team's row
says how many of its games passed (`floorGames` of `gp`). Box score numbers cover every game. For
the 288 teams with every game clean, the units' possessions add up to the team's possessions
exactly. Shots, turnovers and rebounds equal the box score for most of those teams and are a few
plays off for the rest, for the reason below.

## What the feed gets wrong

`source.py` reads the play-by-play through one function, `plays()`, which deals with the first two
of these before any step counts from the feed. The run log says what it did.

- **A shot's value.** `points_attempted` is left at 0 on every shot of eight Division I games so
  far, and on a shot here and there in a dozen more, so a three there used to count as a two.
  `score_value` is 2 or 3 on every field goal attempt, made or missed, and equals
  `points_attempted` on each of the 231,000 shots where that is filled in, so the value is taken
  from it.
- **A game entered twice.** A game's play-by-play is used only when its scoring plays add up to the
  final score, give or take six points. One Division I game does not (Northwestern State at
  Little Rock, Nov 14): the feed carries a first entry that stops at 70-70 and a complete second one.
  The two are numbered far apart, so the copy that adds up to the final score exactly is kept
  (84-83, and its shots, free throws, rebounds and turnovers equal the box score). When no copy
  stands out, none of the game's plays are used and it is treated as a game with no play-by-play.
- **Two sets of books.** ESPN's play-by-play and its box score are entered separately and now and
  then disagree by a play: an assist credited in one and not the other in four Iowa State
  player-games so far, an offensive rebound the box score gives to the team, and one LSU game whose
  box score is nine field goal attempts short of its play-by-play. Nothing is changed for these.
  On the player stats page Iowa State's rows are counted from the play-by-play and every other
  team's from the box score.
- **Shots with no spot.** A few games carry no shot coordinates. Their shots count everywhere
  except the shot zones, so a team's zones can hold fewer shots than its box scores (never more).

## Schedule-adjusted ratings

`ratings.py` rates every team's offense and defense for who it has played. Each team-game is one
observation, points per 100 possessions = Division I average + offense - defense + home court,
and all the offenses and defenses are solved together, weighted by possessions. Every rating is
pulled toward average as if the team had also played 2.5 average games (`PRIOR_GAMES`), and the
home court edge is measured first and held fixed (1.88 points per 100 each way this season).

Opponent tiers are built on the adjusted net rating: Top 50, 51-150 and 151+ (`TIERS`). The cut
points are a first choice and easy to move.

These are the site's own numbers. They are not the NET and not KenPom, and the ranks differ from
both. `python tools/rating_check.py` holds out a tenth of the games at a time and prints how far
off the ratings are on games they have not seen, for several settings of the pull toward average.

## Division I comparison numbers

`shot_charts_<season>.json` carries three league-wide blocks, all measured on this season's games
between Division I teams:

- `zoneBench`: field goal percentage by shot zone, for the "vs LG" columns and zone colours.
- `gameNorms`: mean and standard deviation of single-game team rates (effective field goal
  percentage, turnover rate, offensive rebound rate, free throw rate, three-point percentage,
  three-point rate, rim share), for the recap's percentiles.
- `leagueAvg`: pooled Division I averages, for the on/off tool.

## Checks

`python tools/check_data.py` reads the files in `site/data` and fails if any of these stop being
true:

- Iowa State's 18 rows in `team_stats` (nine splits, with and without garbage time) equal the same
  splits added up from its own shot chart records.
- For every team whose games are all clean, its five-man units add up to its possessions
  (`--detail` lists every other count next to the box score).
- Every game in the game log has two team rows and one winner, and Iowa State's results there
  equal its schedule.
- The league file, the team files and the game log name the same teams, and every player's season
  line equals the sum of his game lines.
- No team's shot zones hold more three-point attempts than its box scores, the sign of plays
  counted twice.
- The league file's player rates are per 100 possessions, the base the pages print, and each one
  equals the player's count over his possessions on the floor.

`node tools/check_pages.mjs` (see the top-level README) loads every page and reports script errors.

## Not built yet

- The portal pool (players outside the ACC, Big 12, Big Ten, SEC and Big East) and the offseason
  pages that read it: the board, compare, rankings, blind rank and the portal tracker.
- Player heights, weights and classes. They are not in hoopR's files.
- Earlier seasons. The 2025-26 files are empty placeholders.
- Files the pages still ask for and find empty: `league_game_extremes.json` (the report's and box
  score's "rare game" notes, which stay off), `lineup_league_<season>.json` (league lineup
  baselines), `league_qtr_baselines.json` (the lineup study's half-by-half league bars),
  `league_roster_<season>.json` and `league_player_index.json`.
- Licensed refresh on the PC. KenPom, Synergy exports and Evan Miya files are read from the PC and
  never committed in raw form.
- A schedule. Nothing runs on its own yet. Every run also stamps the files with the time it ran,
  so a nightly job would change every data file each night whether or not a game was played.
