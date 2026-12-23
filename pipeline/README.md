# Pipeline

Python that builds the JSON in `site/data/` from ESPN's play-by-play and box scores.

## Where the data comes from

ESPN's men's college basketball feed, through the public daily release that the hoopR project
(sportsdataverse) keeps on GitHub. Five season files are downloaded into `data_raw/hoopr/`, which
is never committed: play-by-play, player box scores, team box scores, the schedule and the rosters
(heights, weights, classes and hometowns). hoopR refreshes them each morning, about 7 AM Eastern,
so a game shows up the morning after it is played.

One season is different. 2024-25 takes its play-by-play from the NCAA's own, which hoopR
publishes in the same place (two more files: the plays and the shot locations), because ESPN's
had no substitutions and no shot locations before February 12, 2025. Everything else about that
season is ESPN's. See "2024-25: the NCAA's play-by-play" below.

## Run it

```
pip install -r pipeline/requirements.txt
python -m pipeline.run_all                # download what changed, then rebuild every file
python -m pipeline.run_all --offline      # rebuild from the files already downloaded
python -m pipeline.run_all --season 2026  # build an earlier season, here 2025-26
python -m pipeline.run_all --season 2025  # 2024-25, from the NCAA's play-by-play
python -m pipeline.run_all --earlier      # rebuild every earlier season the site has
python tools/check_data.py                # check the files it wrote against each other
python tools/check_data.py --season all   # the same for every season
```

GitHub runs the same steps every morning and commits what changed: see "The nightly run" in the
top-level README.

A run takes about 45 seconds, most of it rebuilding the lineups of every Division I game. It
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
portal pool: 4018 mid-major players on 286 teams, 1129 power conference players on 78 teams
team splits: 365 teams, Iowa State ranked 25 in adjusted net rating
game log: 3970 team lines, 42676 player lines
```

A `staff columns:` line follows the portal pool when `data_raw/staff/columns.json` exists (see
"Staff columns" below), and a `careers:` line when an earlier season has been built (see "Earlier
seasons and careers").

An Iowa State game is flagged when a team's minutes do not total 200 (plus 25 per overtime), when
a player's rebuilt minutes are more than 2.5 from the box score, when the possession points do
not equal the final score, or when the feed has no usable play-by-play for it (the game is then
left out until it does). Flags are also written to `site/data/status.json`.

## Steps

| Module | Writes |
| --- | --- |
| `hoopr_fetch.py` | `data_raw/hoopr/*.parquet` and a manifest of what was downloaded and when |
| `ncaa_feed.py` | Only for a season whose plays are the NCAA's (2024-25): `data_raw/hoopr/play_by_play_ncaa_<year>.parquet`, the NCAA play-by-play in the columns of ESPN's, and a short report beside it |
| `build_roster.py` | Roster rows with ESPN headshot links in `players_index.json`, the player lookup in `lineup_data_<season>.json`, and the name lookup in `team_data*.json` |
| `season.py` | Nothing. Reads the season once for the steps below: the Division I teams, every game between two of them, both lineups of each game, each game's totals by half and leverage, and the ratings |
| `build_schedule.py` | `schedule_<season>.json`, played and upcoming games, times in Central, each opponent's rank and tier |
| `build_shot_charts.py` | `shot_charts_<season>.json`: Iowa State's possessions, shots, free throws, turnovers, events and box rows, each with the five players on the floor, plus Division I comparison numbers |
| `build_lineups.py` | The `duos`, `trios`, `quads` and `fiveman` lists in `lineup_data_<season>.json`: possessions, minutes and rates for every Iowa State group that shared the floor |
| `build_team_data.py` | `team_data_<season>.json` and `team_data.json`: Iowa State's player season lines, five-man units, and the team with each player on and off the floor |
| `build_league.py` | `league_lite_shots_<season>.json` (every Division I team: rates and shot zones at both ends, a season line per player, most used lineups) and `team_floor_<season>/<team id>.json` (every five-man unit a team has used, and its latest rotations) |
| `build_pool.py` | `portal_pool_<season>.json`: one line for every Division I player with his size and class, estimated position, counted rates, box plus-minus and percentiles by position, in a mid-major and a power-conference group, for the portal board |
| `staff_columns.py` | `staff_columns_<season>.json`, only when `data_raw/staff/columns.json` exists: columns from a staff CSV, matched to the pool's players, for the portal board. Never committed |
| `build_careers.py` | `portal_careers_<season>.json`, only when an earlier season's pool is there: for every player of this season's pool, his line in each earlier season and the team he played for |
| `build_team_stats.py` | `team_stats_<season>.json`: every team's numbers at home, away, at neutral sites, by opponent tier and by half, with and without garbage time |
| `build_game_log.py` | `league_games_<season>.json`: every team-game and player-game, for the game and streak finder |
| `run_all.py` | Runs the steps above and updates `status.json` |

Supporting modules: `config.py` (team, season, paths), `source.py` (reads the raw files and
puts right what the feed gets wrong),
`teams.py` (who is Division I, conferences), `stints.py` (who is on the floor in one game),
`possessions.py` (what a possession is), `floor.py` (lineups for a whole season, by team),
`splits.py` (totals by half and leverage), `ratings.py` (schedule-adjusted ratings and opponent
tiers), `zones.py` (shot zones), `league.py` (Division I averages and single-game norms),
`bios.py` (heights, weights, classes and hometowns from the roster file), `rates.py` (the chances
behind assist, rebound, steal and block rates, counted from who was on the floor), `bpm.py`
(estimated position, offensive role and box plus-minus).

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

## The portal pool

`build_pool.py` writes one line for every Division I player who has played, 5,160 so far, for the
portal board (`site/portal.html`). The numbers a player already has in the league file are carried
over unchanged, so the board, the team page and the player stats page agree. This step adds the
rest.

**Groups.** A team is `mid` (outside the ACC, Big 12, Big Ten, SEC and Big East: 286 teams, 4,018
players, 2,581 of them in a rotation), `power` (those five conferences without Iowa State: 78
teams, 1,129 players, 703 in a rotation) or `own` (Iowa State, 13 players, kept in the file so a
candidate can be set beside them and never listed as candidates). The conferences are
`POWER_CONFERENCES` in `teams.py`. Nobody is in the portal before the window opens, so until then
this is every player on another roster, not a list of available players.

**Sizes and classes.** From ESPN's rosters (`bios.py`): height for 99.8% of rotation players,
class for 99.6%, hometown for 99.7%, weight for 95.1%. The class is the one ESPN lists, Freshman
to Senior, and says nothing about eligibility left. Birth dates are missing for nearly everyone.

**Counted rates.** AST%, ORB%, DRB%, TRB%, STL% and BLK% divide what a player did by what was
there to be done while he was on the floor, counted from his team's five-man units (`rates.py`):

- AST% = assists / (his team's made field goals with him on the floor - his own)
- ORB% = offensive rebounds / (his team's offensive rebounds + the opponents' defensive rebounds on the floor), DRB% the mirror image, TRB% both together
- STL% = steals / the opponents' possessions on the floor
- BLK% = blocks / the opponents' two-point attempts on the floor
- TOV% = turnovers / (field goal attempts + 0.44 x free throw attempts + turnovers), which needs no lineups

Lineups hold up in 3,879 of 3,958 team-games. In the other 79 a player is given his share of the
team's box score totals by minutes played, the estimate public sites use for every game. Iowa
State's rebound, steal and turnover rates here equal the ones counted from its own play-by-play
records; BLK% is within 0.05 and AST% within 0.6 (one count places a shot by the lineup on the
floor at the shot, the other by the lineup at the end of the possession). The player stats page
still estimates these from minutes for other teams, so its numbers can sit a little off the
board's.

**Estimated position.** A place on a scale from 1.0 (point guard) to 5.0 (center), the position
estimate of box plus-minus 2.0 (`bpm.py`): 2.130 + 8.668 x %TRB - 2.486 x %STL + 0.992 x %PF -
3.536 x %AST + 1.667 x %BLK, where each % is the player's share of his team's total for the time
he played (0.2 is an even share). The listed position counts as 50 more minutes (ESPN's G, F and C
start a player at 1.5, 3.5 and 5), and one number is added to everyone on a team so its minutes
average 3. So it describes a player's job on his own team, not his size: two teammates cannot
both be the point guard. The name is the nearest position (`LABEL_CUTS`: under 1.5 PG, under 2.5
SG, under 3.5 SF, under 4.5 PF, the rest C). Among rotation players that gives 243 PG, 926 SG,
917 SF, 691 PF and 516 C, with median listed heights of 6-1, 6-3, 6-6, 6-8 and 6-10; the scale
and listed height correlate at 0.82. About one rotation player in five sits within a tenth of a
cut-off, which is why the pages print the number beside the name.

**Box plus-minus.** Daniel Myers' published estimate of a player's impact per 100 possessions from
box score numbers, in its 2.0 form (https://www.basketball-reference.com/about/bpm2.html): a
weighted sum of his numbers per 100 possessions, with weights that slide with position and with
offensive role, plus one number per team so that its players, weighted by minutes, add up to the
team's rating. Read the top of `bpm.py` before leaning on it:

- The weights were fitted on NBA seasons and are not refitted here.
- The team rating is this site's schedule-adjusted net rating, so zero is an average Division I
  player and a big line on a weak team is marked down.
- It is blank under 50 possessions on the floor (`MIN_RATED_POSS`), where the formula returns
  numbers in the hundreds: 4,051 of 5,160 players have one, and every rotation player does. The
  players left blank still count toward their team's total, as the method has it, and each team's
  row says how much of the total they hold (`bpmUnrated`).
- It has not been set against a published college table or tested on transfers who moved up.
  Treat it as a first sort.

With a team rating of zero, the number added per team averages -7.7 across Division I. The
method's own notes put it around -8 for NBA teams, which is the check that the weights and the
per-100 base were read correctly.

**Percentiles.** Each number is ranked against the rotation players at the same named position
across all of Division I, not against the pool: 50 is the middle point guard, not the middle
mid-major point guard. Players level with each other share a place. A shooting percentage gets
no percentile under 25 threes, 25 twos or 15 free throws (`FLOORS`). For turnovers 100 is the
fewest, so a higher percentile is always better.

## Earlier seasons and careers

`python -m pipeline.run_all --season 2026` builds 2025-26 with the same steps and the same code
as the current season. It downloads that season's five files (about 110 MB), builds in a folder
of its own (`data_raw/past/2025-26/`), and copies the files that carry the season's name into
`site/data/`: 373 files, about 26 MB. The files without a season in their name (`status.json`,
`players_index.json`, `team_data.json`) describe the current season and are left alone. The
staff's columns are for the current season, so an earlier season gets them only from a settings
file of its own (`data_raw/staff/columns_2025-26.json`).

2025-26 as built: 365 teams, 5,752 games between two of them, 11,289 of 11,464 team-games with
clean lineups, 4,982 player lines. Iowa State is 29-8 and rated 7th. Its record, its 3,033
points and its leaders' season totals equal the ones the school published, which is a check from
outside the feed. One Iowa State game is flagged (a player 3.3 minutes off the box score on
2025-11-26).

`python -m pipeline.run_all --season 2025` builds 2024-25 the same way, after turning the NCAA's
play-by-play into ESPN's shape (see "2024-25: the NCAA's play-by-play" below). As built: 364 teams, 5,759 games,
11,339 of 11,512 team-games with clean lineups, 5,063 player lines, 372 files. Iowa State is
25-10 and rated 12th. One Iowa State game is flagged (a player 2.9 minutes off the box score on
2025-03-21).

**Careers.** ESPN's athlete id stays with a player when he changes schools, so last season's line
is found by id, with no name matching. `build_careers.py` writes `portal_careers_<season>.json`
after the pool: for each player of this season's pool, his row from each earlier pool as it was
built (same fields, same percentiles among that season's rotation players at the position he had
then), the team he was on, and a per-game line recounted from that season's game log. 2,952 of
this season's 5,193 players have a 2025-26 line. 1,551 of them were on another team, 241 moved
from a mid-major to a power conference or to Iowa State, and 212 went the other way. With
2024-25 in the file, 3,131 players have at least one earlier season and 1,618 have both. A
player with no line played no game against a Division I team that season: a freshman, a transfer
from a lower division or a junior college, or a player who sat out.

On the portal board the newest earlier season becomes six columns (`25-26 BPM`, `MIN%`, `USG%`,
`PTS/100`, `TS%`, `3P%`), off until someone ticks them. They are blank for a season a player
spent outside his team's rotation, apart from his share of the minutes, because a rating on a
few minutes would lead every sort. The card and the compare page still print that season's line
and say it is a small sample.

An earlier season's files do not change with the feed. They do change with the method, so after
a change to how a number is made run `--earlier`; the run on GitHub does it itself when a change
to the pipeline lands (see "The nightly run" in the top-level README).

## Staff columns

The pool is built from public data. Staff keep numbers of their own for the same players: an
in-house rating, a model's projection, a scout's grade. `staff_columns.py` lays them over the
board without putting them in the repository.

```
python -m pipeline.staff_columns              # reads data_raw/staff/columns.json
python -m pipeline.staff_columns --show 20    # and lists who was not matched
```

It reads a CSV and a settings file that names its columns (the layout is at the top of
`staff_columns.py`), finds each row's player in the pool, and writes
`site/data/staff_columns_<season>.json`. `run_all` runs it after the pool whenever the settings
file exists, because the percentiles are ranked against the pool as it stands. Both the folder
`data_raw/` and the file it writes are in `.gitignore`: the numbers, their names and the file
that describes them stay on the machine that holds them.

**Matching.** The pool is keyed by ESPN athlete id. A staff file usually is not, so a row finds its
player in steps, tightest first:

1. By ESPN id, when the CSV has one or the settings point at a table that links the CSV's own
   player key to ESPN ids. It is accepted when the names agree or the player is on the team the
   row names.
2. Team names are spelt differently everywhere, so no list of spellings is kept. A team in the CSV
   is paired with the pool team most of its already-identified players are on.
3. Inside a paired team: by full name, then last name and first initial, then last name, then a
   near spelling. A step only takes a pair that is the one candidate on both sides.
4. A row whose team could not be paired is matched only on a full name that occurs once in each
   file.

Names are compared without case, accents, punctuation, nicknames and suffixes. When the CSV has
a share-of-minutes column, a match looser than the full name is dropped if the two files are
more than 25 points apart on it. The step prints how many rows were found each way and how many
rotation players in the pool ended up with a number; `--show N` lists the misses.

**On the board.** The columns get their own group in the column picker, sort and filter by value
or percentile like any other, and are in the export. Percentiles follow the pool's rule: among
Division I rotation players at the same position. The column marked `main` is the first column
and the opening sort, with box plus-minus beside it. Without the file the board opens on box
plus-minus, as it does for anyone who clones this repository.

## How lineups are rebuilt

Starters come from the box score. Substitution rows are applied in order, and every substitution
a team makes in one stoppage is applied together, so there are always five on the floor through a
set of free throws. What is applied is the stoppage's net change: a player who is listed going
out and coming back in the same stoppage stays where he was, and the rows of one stoppage can
come in any order. (Scorers sometimes key a change and then undo it, and the NCAA's file does not
keep the order of rows that share a clock reading.) Free throws are credited to the lineup that
was on the floor for the last live play.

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
  In Iowa State's own game file such a shot would have no `x`, `y` or `dist`, and the pages draw
  every shot they are given, so `tools/check_data.py` fails on one. None exists in any season
  built so far.

## 2024-25: the NCAA's play-by-play

ESPN's play-by-play changed on February 12, 2025. Before that day it has no substitution rows and
no shot coordinates: of Iowa State's 35 games in 2024-25, 11 have substitutions and 14 have shot
locations. The NCAA's own play-by-play has both in every game, and hoopR publishes it as one
file per season with a second file of shot locations (`ncaa_mbb_pbp` and `ncaa_mbb_shots` in the
same GitHub releases as the ESPN files). `ncaa_feed.py` reads the two and writes one file with
the columns the steps read from ESPN's, so nothing after it knows the difference. Each data file
of that season says so in its `source` note.

What it has to put right, because the file is not the feed the scorer keyed:

- **Sides and scores.** The file's two score columns sit under the wrong team in 46 games, and
  its home and away are the other way round from ESPN's in 7. A side is known by whose box score
  carries its players' names, a score column by whose baskets raise it.
- **Names.** Players are matched by name, per team, to ESPN's box scores. The name is read from
  the play's own words, because the file's name columns drop hyphens and suffixes. 9,832 names
  are matched; the 95 that are not all belong to opponents from outside Division I.
- **Order.** Rows that share a clock reading are not in the order they happened: a rebound can
  sit above the miss it follows, the second free throw above the first. The file has no sequence
  number, but each row carries the score at its moment. Rows are sorted by that score, and among
  the orders the score allows, the one that reads as basketball is kept (free throws by number, a
  rebound after a miss, the team with the ball shooting or losing it), with the file's own order
  winning every tie. 44,476 clock readings in the season are reordered.
- **Period ends.** The file has no row for the end of a period, so one is added at 0:00; without
  it the seconds after a period's last play would be nobody's minutes.
- **Shot spots.** A shot takes its spot from the shot file by game, period, clock, result and
  value, then by shooter in game order, then by clock without the value (the two files disagree
  on whether about 900 shots were threes). The file's spots lie on a grid of hundredths of the
  floor, coarser than a foot one way. Rounded straight to ESPN's whole feet, 31.4% of shots
  would land at the rim where ESPN has 30.5% of the same shots, so each shot is first placed at
  a fixed point inside its grid cell (the same in every run) and then rounded as ESPN rounds.
  735,653 of 735,980 shots get a spot; 109 of the 327 without one are in one game against an
  opponent from outside Division I.

Possessions are numbered by the rule behind ESPN's own column (a field goal attempt, a free
throw, a turnover or a rebound names the team with the ball; a possession ends when such a play
is the other team's or the period ends). That rule gives ESPN's own numbers back on 99.998% of
ESPN's rows.

**Checked against ESPN.** From February 12, 2025 both feeds cover the same 1,586 games, so the
converted file can be held against ESPN's own rows there:

- lineups pass the box score minutes check in 98.5% of team-games (over the whole season 11,339
  of 11,512, also 98.5%, which is the rate ESPN's rows give in 2025-26);
- box score totals rebuilt from the plays equal ESPN's box score in 99.9% of player lines;
- in the 2,900 team-games where both feeds hold the same plays, the possession count equals
  ESPN's in 96.3% and is within one in 99.8% (76% before rows were put in order). In the other
  272 ESPN's rows are short of plays (500 field goal attempts in all);
- on shots found in both: the same zone for 96.2%, every zone's share of shots within 0.1 point,
  how the possession started the same for 99.3%, transition for 99.7%.

**Checked against the school.** Iowa State's 35 games add up to its published season statistics:
25-10, 2,812 points, 982 of 2,034 from the field, 268 of 748 on threes, 580 of 770 at the line,
and every rotation player's points, shots, rebounds, assists, steals and blocks. The plays hold
the same 4,035 shots, 1,350 free throws and 953 turnovers as the two teams' totals there.

Three Division I games have no usable play-by-play in either source and are left to the box
score: Houston vs. Notre Dame (Nov 28, 2024), Murray State vs. Charlotte (Dec 24, 2024) and
Longwood vs. McNeese (Nov 24, 2024). None is an Iowa State game.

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
- The portal pool holds every player of the league file once, in the right group. For the 288
  teams with every game clean, each counted rate equals a recount from the team's own five-man
  units (28,539 rates). Iowa State's rates equal the ones its own records give. Every team's
  positions average 3 by minutes, and its box plus-minus adds up to its adjusted net rating plus
  the lead adjustment. Percentiles average 50 over the players they rank.
- When the staff's columns are there, every row is a pool player, the column names are ones the
  board accepts, and each percentile equals a recount. A failure here after a rebuild means the
  staff step has not been run since.
- When an earlier season is there, the careers file holds a line for exactly the players of this
  pool who are in that season's pool, each number and percentile equals that pool's, the team is
  the one he was on, and the per-game line equals a recount of that season's game log.

`--season 2025-26` runs the same checks on an earlier season, and `--season all` on every one.

Nine of the files carry the time of the run that wrote them (`updated`, `fetched_at`) or the day
the feed last changed (`source_updated`, `rostersUpdated`), at the top of the file or in its
`meta` block. Two runs on the same games give the same files apart from those stamps, which is
what lets `tools/keep_real_changes.py` put a file back when nothing else in it moved.

`node tools/check_pages.mjs` (see the top-level README) loads every page and reports script errors.
`node tools/check_portal_board.mjs` works the portal board in a browser and holds what it lists
against a recount of the pool file: the group counts, sorting both ways, filters by position,
height, value and percentile, the needs, the column picker, the export and the phone layout.
With the staff's columns there it also checks that the board opens on their main rating, shows
the file's numbers, and sorts, filters and exports them; without them, that it opens on box
plus-minus. With the careers file there it checks that last season's columns are in the menu
and off, show that file's numbers, sort, filter and export, and that a transfer's row names the
school he came from. Both checks treat the staff file and the careers file as optional.

`node tools/check_portal_card.mjs` does the same for the pages that open from the board. It opens
player cards (from a row, by the arrows and by address), the compare page and the header on the
profile, and holds what they show against the pool file and a recount of the league's game file:
the ratings and the ten bars, the per-game lines for the season, against the top 150 and the top
50, the last five games, the best-number mark on the compare page, the compare list across
pages, the five-player limit and the phone layout. With the careers file there it also opens the
cards of a player who changed schools, one who stayed, one with no earlier line and one whose
last season was outside the rotation, and holds the mark on each bar, the words under it, the
season-by-season rows, the compare page's last-season section and the profile header against
that file.

## Not built yet

- The offseason pages still read their empty Capitanes-shaped files, not the portal pool: the
  roster board, rankings, blind rank, the portal tracker and the fuller player profile. The pool,
  its board (`portal.html`), the player card, the compare page and the profile's portal header
  are built, with last season's line and school on each.
- Portal statuses. There is no free official list of entrants, so the board shows everyone as on
  the watch list until the window opens.
- Heights, weights and classes outside the pool file. The Iowa State roster rows and the pages
  above do not carry them yet.
- Seasons before 2024-25. The careers file and the card's season-by-season table take as many
  seasons as there are; the board's columns show the newest one. hoopR's NCAA play-by-play
  carries ESPN's game ids, substitutions and shot locations for nearly every game of 2022-23 and
  2023-24 too, so those two could be built the way 2024-25 is: add them to `NCAA_SEASONS` in
  `config.py`, then check each as 2024-25 was checked. Only 2024-25 has been tested.
- The ratings are not yet tested on the players who moved up a level between the two seasons.
- Files the pages still ask for and find empty: `league_game_extremes.json` (the report's and box
  score's "rare game" notes, which stay off), `lineup_league_<season>.json` (league lineup
  baselines), `league_qtr_baselines.json` (the lineup study's half-by-half league bars),
  `league_roster_<season>.json` and `league_player_index.json`.
- Licensed refresh on the PC. KenPom, Synergy exports and Evan Miya files are read from the PC and
  never committed in raw form.
