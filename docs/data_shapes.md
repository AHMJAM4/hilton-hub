# Data files the pages read

Every page loads JSON from `site/data/`. The pipeline (`pipeline/README.md`) writes the files marked
**Built** below, for 2026-27 every morning and for 2025-26 once (`--season 2026`). The rest are still empty
placeholders with the right structure, and their shapes were read
from the Capitanesverse files the pages were built against (with team and file names already switched to
this site). Field names mostly follow the NBA stats feed the Capitanes pipeline used, because the pages read
those names.

Units differ by file, as the pages expect: `team_data`, `lineup_data` and `team_stats` write rates as
fractions (0.512); `league_lite_shots` writes percentages out of 100 with one decimal (51.2). Ratings are
points per 100 possessions everywhere. Player and team ids are ESPN's.

| File | State |
|---|---|
| `shot_charts_<season>.json`, `lineup_data_<season>.json`, `team_data_<season>.json`, `team_data.json` | Built, Iowa State, every game |
| `league_lite_shots_<season>.json`, `team_floor_<season>/<team id>.json`, `team_stats_<season>.json`, `league_games_<season>.json`, `portal_pool_<season>.json` | Built, all 365 Division I teams, games between two Division I teams |
| `portal_careers_<season>.json` | Built for the current season, from the earlier seasons' pools and game logs |
| `schedule_<season>.json`, `status.json`, roster rows of `players_index.json` | Built |
| Everything else, in either season | Placeholder |

## `team_data_<season>.json`
Read by: inseason, boxscore, report, lineupstudies, compare. **Built** by `pipeline/build_team_data.py`
from Iowa State's play-by-play records, so it covers every Iowa State game. Rates are fractions.

- `meta`: `season`, `fetched_at`, `source`, `placeholder`
- `players`: one season line per player, most minutes first. Box totals (`GP`, `MIN`, `MPG`, `PTS`, `FGM`,
  `FGA`, `FG3M`, `FG3A`, `FTM`, `FTA`, `OREB`, `DREB`, `REB`, `AST`, `STL`, `BLK`, `TOV`, `PF`, `PLUS_MINUS`),
  percentages (`FG_PCT`, `FG3_PCT`, `FT_PCT`, `EFG_PCT`, `TS_PCT`), on-floor numbers (`POSS`, `off_p`,
  `def_p`, `OFF_RATING`, `DEF_RATING`, `NET_RATING`, `ON_OFF`, `PACE`, `PIE`) and shares counted while the
  player was on the floor (`USG_PCT`, `AST_PCT`, `OREB_PCT`, `DREB_PCT`, `REB_PCT`, `STL_PCT`, `BLK_PCT`,
  `TM_TOV_PCT`, `AST_TO`). The same numbers are repeated under the names the player page reads (`2PTM`,
  `2PA`, `2PT%`, `3PTM`, `3PA`, `3P%`, `FT%`, `3PAr`, `FTR`, `eFG%`, `TS%`, `ORB`, `DRB`, `ORB%`, `DRB%`,
  `TRB%`, `AST%`, `TOV%`, `AST/TO`, `STL%`, `BLK%`, `Stl+Blk`, `Stl+Blk/min`, `USG%`, `ORtg`, `DRtg`,
  `NetRtg`, `On/Off`). `PLAYER_ID` is the ESPN athlete id. `AGE`, height and weight are not in the feed.
- `lineups`: five-man units in the older column names: `lineup`, `MIN`, `POSS`, `NetRtg`, `OffRtg`, `DefRtg`,
  `eFG%`, `TOV%`, `OREB%`, `DREB%`, `AST%`, `PACE`, `TS%`, `Opp eFG%`, `Opp TOV%`. Percentages here are out
  of 100, as those panels print them.
- `wowy`: per player, `player`, `abbrev`, `playerId`, `rating_source`, and `with` and `without`, each with
  `POSS`, `DEF_POSS`, `OffRtg`, `DefRtg`, `NetRtg`, `OFF_EFG_PCT`, `DEF_EFG_PCT`, `OFF_TOV_PCT`,
  `DEF_TOV_PCT`, `OFF_ORB_PCT`, `DEF_ORB_PCT`
- `onOff`: per player, `name`, `playerId`, `onNetRtg`, `offNetRtg`, `onOff`, `poss`
- `nameLookup`: full and short names, in both cases, to the short name the lineup lists use

## `lineup_data_<season>.json`

Read by: inseason (lineups, WOWY).

Written by `pipeline/build_roster.py` (`playerXref`, keyed by ESPN's short name, with `espnId`)
and `pipeline/build_lineups.py` (the four lists). Beyond the Capitanes fields listed below, each
combination also has `DEF_POSS`, `PLUS_MINUS`, `PACE`, `AST_TO`, `FG3A_RATE` and `FTA_RATE`. `POSS`
is offensive possessions, `MIN` is minutes together, and every rate is a fraction. `GROUP_ID` is
the ESPN athlete ids in ascending order, and `GROUP_NAME` lists short names by season minutes.

- `meta`:
  - fields: `season`, `focusTeam`, `focusTeamId`, `fetched_at`
- `playerXref`:
  - map keyed by a name or code, each entry:
    - fields: `id`, `name`, `photoUrl`, `position`, `overallRank`
- `duos`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `MIN_ACTUAL`, `OFF_RATING`, `DEF_RATING`, `NET_RATING`, `AST_PCT`, `OREB_PCT`, `DREB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `OPP_EFG_PCT`, `OPP_TOV_PCT`, `POSS`
- `trios`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `MIN_ACTUAL`, `OFF_RATING`, `DEF_RATING`, `NET_RATING`, `AST_PCT`, `OREB_PCT`, `DREB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `OPP_EFG_PCT`, `OPP_TOV_PCT`, `POSS`
- `quads`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `MIN_ACTUAL`, `OFF_RATING`, `DEF_RATING`, `NET_RATING`, `AST_PCT`, `OREB_PCT`, `DREB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `OPP_EFG_PCT`, `OPP_TOV_PCT`, `POSS`
- `fiveman`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `MIN_ACTUAL`, `OFF_RATING`, `DEF_RATING`, `NET_RATING`, `AST_PCT`, `OREB_PCT`, `DREB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `OPP_EFG_PCT`, `OPP_TOV_PCT`, `POSS`

## `lineup_league_<season>.json`

Read by: inseason (league lineup baselines), through `js/app.js` and `js/wowy-profile.js`. Placeholder.
Each team's most used lineups are in `league_lite_shots`; the league-wide distribution these panels
want is not built.

- `meta`:
  - fields: `season`, `focusTeam`, `focusTeamId`, `fetched_at`
- `duos`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `E_OFF_RATING`, `OFF_RATING`, `E_DEF_RATING`, `DEF_RATING`, `E_NET_RATING`, `NET_RATING`, `AST_PCT`, `AST_TO`, `AST_RATIO`, `OREB_PCT`, `DREB_PCT`, `REB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `E_PACE`, `PACE`, `PACE_PER40`, `POSS`, `PIE`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `OFF_RATING_RANK`, `DEF_RATING_RANK`, `NET_RATING_RANK`, `AST_PCT_RANK`, `AST_TO_RANK`, `AST_RATIO_RANK`, `OREB_PCT_RANK`, `DREB_PCT_RANK`, `REB_PCT_RANK`, `TM_TOV_PCT_RANK`, and 6 more
- `trios`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `E_OFF_RATING`, `OFF_RATING`, `E_DEF_RATING`, `DEF_RATING`, `E_NET_RATING`, `NET_RATING`, `AST_PCT`, `AST_TO`, `AST_RATIO`, `OREB_PCT`, `DREB_PCT`, `REB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `E_PACE`, `PACE`, `PACE_PER40`, `POSS`, `PIE`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `OFF_RATING_RANK`, `DEF_RATING_RANK`, `NET_RATING_RANK`, `AST_PCT_RANK`, `AST_TO_RANK`, `AST_RATIO_RANK`, `OREB_PCT_RANK`, `DREB_PCT_RANK`, `REB_PCT_RANK`, `TM_TOV_PCT_RANK`, and 6 more
- `quads`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `E_OFF_RATING`, `OFF_RATING`, `E_DEF_RATING`, `DEF_RATING`, `E_NET_RATING`, `NET_RATING`, `AST_PCT`, `AST_TO`, `AST_RATIO`, `OREB_PCT`, `DREB_PCT`, `REB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `E_PACE`, `PACE`, `PACE_PER40`, `POSS`, `PIE`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `OFF_RATING_RANK`, `DEF_RATING_RANK`, `NET_RATING_RANK`, `AST_PCT_RANK`, `AST_TO_RANK`, `AST_RATIO_RANK`, `OREB_PCT_RANK`, `DREB_PCT_RANK`, `REB_PCT_RANK`, `TM_TOV_PCT_RANK`, and 6 more
- `fiveman`: list, each item:
  - fields: `GROUP_SET`, `GROUP_ID`, `GROUP_NAME`, `TEAM_ID`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `E_OFF_RATING`, `OFF_RATING`, `E_DEF_RATING`, `DEF_RATING`, `E_NET_RATING`, `NET_RATING`, `AST_PCT`, `AST_TO`, `AST_RATIO`, `OREB_PCT`, `DREB_PCT`, `REB_PCT`, `TM_TOV_PCT`, `EFG_PCT`, `TS_PCT`, `E_PACE`, `PACE`, `PACE_PER40`, `POSS`, `PIE`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `OFF_RATING_RANK`, `DEF_RATING_RANK`, `NET_RATING_RANK`, `AST_PCT_RANK`, `AST_TO_RANK`, `AST_RATIO_RANK`, `OREB_PCT_RANK`, `DREB_PCT_RANK`, `REB_PCT_RANK`, `TM_TOV_PCT_RANK`, and 6 more

## `team_stats_<season>.json`
Read by: inseason (season splits, ranks, opponent preview). **Built** by `pipeline/build_team_stats.py`.
Rates are fractions.

- `season`
- `meta`: `updated`, `source`, `scope`, `teams`, `games`, `garbageTimeShare`, `tiers` (list of `key`,
  `label`, `from`, `to`: the opponent tiers by rank), `ratings` (`note`, `priorGames`, `homeEdge`, `average`)
- `slices`: every possession. A map of split name to a list with one row per team that has a game in it:
  `all`, `home`, `away`, `neutral`, `vs_elite`, `vs_mid`, `vs_weak` (opponent ranked 1-50, 51-150, 151
  and up), `first_half`, `second_half`
  - `all` rows: `TEAM_ID`, `TEAM_ABBREVIATION`, `TEAM_NAME`, `CONF`, `GP`, `W`, `L`, `OFF_RATING`,
    `DEF_RATING`, `NET_RATING`, `PACE`, `EFG_PCT`, `TS_PCT`, `TM_TOV_PCT`, `OREB_PCT`, `DREB_PCT`,
    `FTA_RATE`, `FG3A_RATE`, `FG3_PCT`, the same with an `OPP_` prefix, `ADJ_OFF`, `ADJ_DEF`, `ADJ_NET`,
    `ADJ_RANK`, `TIER` (schedule-adjusted, see `pipeline/ratings.py`), and `<stat>_RANK` for the ratings
    and the four factors
  - every other split: `TEAM_ID`, `GP`, `W`, `L` (whole games only), `NET_RATING`, `OFF_RATING`,
    `DEF_RATING`, `EFG_PCT`, `TM_TOV_PCT`, `OREB_PCT`, `OPP_EFG_PCT`, `OPP_TOV_PCT`. The page ranks a
    split itself, among the teams in the list.
- `competitive`: the same nine splits with garbage time left out, for the "Low-Lev: Dropped" view

Whole-game rows in `slices` come from the box scores; the halves and all of `competitive` are counted
from the play-by-play.

## `shot_charts_<season>.json`

Read by: shotcharts, inseason, boxscore, report, lineupstudies, playerstats. **Built** by
`pipeline/build_shot_charts.py`: every Iowa State game, one record per possession, shot, free throw,
turnover and event, each with the five Iowa State players on the floor.

Added by the Hilton Hub pipeline, beyond the Capitanes fields listed below:

- `games`: also `date`, `opp`, `oppName`, `loc`, `wl`, and `oppRank` and `oppTier` for a Division I
  opponent

- top level: `zoneBench`, `zoneBenchAttempts` (maps of zone name to Division I field goal
  percentage and attempts), `zoneBenchGames`, `gameNorms` (map of `efg`, `tov`, `orb`, `ftr`,
  `fg3`, `fg3r`, `rim` to `{mean, sd}` over single Division I team-games, plus `teamGames` and
  `teams`), `leagueAvg` (Division I averages keyed by the `team_stats` field names)
- `meta`: `source` (which play-by-play the season was built from: ESPN's, or the NCAA's for
  2024-25), `updated`
- every record: `lev` (`low` for garbage time, `high` for clutch, otherwise `med`)
- `poss`: `start` (how the possession began), `trans` (1 for transition); `loc` can be `Neutral`,
  and `st` is `Non-Conference`, `Conference` or `Postseason`
- `shots`: `trans`; `x` and `y` are tenths of a foot from the basket, `x` negative on the left.
  A shot the source gave no spot would have `x`, `y` and `dist` null; the pages draw every shot
  they are given, so `tools/check_data.py` fails on one, and no season built so far has any
- `fts`: `sub` reads "Free Throw 2 of 2" (the pages find the last free throw of a trip by this
  text) or "Technical Free Throw"
- `p` is 1 or 2 for the halves and 3 and up for overtime
- player ids are ESPN athlete ids, also in `players_index.json` as `espnId`

- `meta`:
  - fields: `season`, `team`, `total_games`, `total_poss`, `total_shots`, `total_fts`, `total_turnovers`
- `games`: list, each item:
  - fields: `id`, `label`
- `players`: list, each item:
  - fields: `id`, `name`
- `leagueZones`: list, each item:
  - fields: `SHOT_ZONE_BASIC`, `SHOT_ZONE_AREA`, `SHOT_ZONE_RANGE`, `FGA`, `FGM`, `LG_FG_PCT`
- `poss`: list, each item:
  - fields: `gid`, `gord`, `loc`, `wl`, `st`, `p`, `side`, `pts`, `oreb`, `dreb`
  - `on`: list of number values
- `shots`: list, each item:
  - fields: `gid`, `gord`, `loc`, `wl`, `st`, `p`, `side`, `pid`, `shooter`, `made`, `astd`, `val`, `dist`, `sub`, `x`, `y`, `clk`, `oreb`, `offTov`
  - `on`: list of number values
- `fts`: list, each item:
  - fields: `gid`, `gord`, `loc`, `wl`, `st`, `p`, `side`, `pid`, `made`, `val`, `and1`
  - `on`: list of number values
- `turnovers`: list, each item:
  - fields: `gid`, `gord`, `loc`, `wl`, `st`, `p`, `side`, `pid`, `player`, `sub`, `live`, `spid`, `stealer`
  - `on`: list of number values
- `events`: list, each item:
  - fields: `gid`, `gord`, `loc`, `wl`, `st`, `p`, `pid`, `type`
  - `on`: list of number values
- `boxPlayers`: list, each item:
  - fields: `gid`, `side`, `pid`, `name`, `min`, `pts`, `fgm`, `fga`, `fg3m`, `fg3a`, `ftm`, `fta`, `orb`, `drb`, `ast`, `stl`, `blk`, `tov`, `pf`, `pm`

## `league_lite_shots_<season>.json`
Read by: team, playerstats, player, report, boxscore, lineupstudies, index, transactions, and the search
box and opponent panel on inseason. **Built** by `pipeline/build_league.py`. Percentages are out of 100.

- `season`
- `meta`: `updated`, `source`, `scope`, `teams`, `games`, `teamGames`, `cleanTeamGames`, `per` (100, the
  possessions the player rates are scaled to), `qualifiedShare` (0.2), `tiers`
- `leagueZones`: zone name to `[makes, attempts]` over Division I. The zone names are the twelve the team
  page draws; two differ from the shot chart page's (`Center Mid-Range` for `Top of Key Mid`,
  `Center / Top 3` for `Top of Key 3`). `SITE.zoneGroups` in `js/site-config.js` knows both.
- `teams`: one per Division I team
  - `id`, `abbrev`, `name`, `conf`, `gp`, `floorGames` (games whose lineups could be rebuilt), `netRtg`,
    `pace`, `adjOff`, `adjDef`, `adjNet`, `rank`, `tier`
  - `zones`, `defZones`: zone name to `[makes, attempts]`, for the team and against it
  - `offStats`, `defStats`: `gp`, `w`, `l`, `fg2Pct`, `fg3Pct`, `efg`, `tsPct`, `threePar`, `ftr`, `tovPct`,
    `orebPct`, `rtg`, `rimFreq`; `offStats` also has `drebPct`, `tovPctile`, `threeParPctile`, and
    `defStats` has `forcedTovPctile`
  - `totals`: season counts the player stats page needs for rebound, steal and block rates: `poss`,
    `oppPoss`, `fgm`, `fga`, `fg3a`, `orb`, `drb`, `oppFga`, `oppFg3a`, `oppOrb`, `oppDrb`
  - `rosterStats`: a season line per player: `id`, `name`, `team`, `pos`, `num`, `photo` (1 when ESPN has
    a headshot), `gp`, `gs`, `min`, `mpg`, `q` (1 for a rotation player, at least 20% of team minutes),
    `pts`, `reb`, `oreb`, `dreb`, `ast`, `tov`, `stl`, `blk`, `pf`, `fgm`, `fga`, `fg3m`, `fg3a`, `ftm`,
    `fta`, `poss` (possessions on the floor), `pts100`, `reb100`, `oreb100`, `dreb100`, `ast100`,
    `tov100`, `stl100`, `blk100`, `fg2Pct`, `fg3Pct`, `ftPct`, `tsPct`, `threePar`, `ftr`, `usg`, `ortg`,
    `drtg`, `netRtg`, `onOff`, `astdPct`, `unastdPct`, `fg2AstdPct`, `fg3AstdPct`, `unastPts100`. The
    `...100` fields are per 100 possessions on the floor and keep three decimals: the pages print
    one and rank players on the rest (see "Rates" in `pipeline/README.md`).
  - `lineups`: `duos`, `trios`, `quads`, `fiveman`, the twelve most used of each: `players`, `min`,
    `poss`, `ortg`, `drtg`, `netRtg`
- `players`: one per player with a located shot: `id`, `name`, `team`, `abbrev`, `zones`

The Capitanes file also had `avgAge`, heights, weights and `last5Rotations` on each team. Ages and sizes
are not in the feed; rotations moved to the per-team file below.

## `team_floor_<season>/<team id>.json`

Read by: team (with-or-without tool, rotation cards), one file for the team on screen. **Built** by
`pipeline/build_league.py`.

- `season`, `id`, `abbrev`, `gp`, `floorGames`
- `players`: `id`, `name` (short name). Units point at players by position in this list.
- `unitFields`: the names of the counts in each unit row: `sec`, `offPoss`, `defPoss`, `ptsFor`,
  `ptsAgainst`, `fga`, `fta`, `tov`, `orb`, `drb`, `fg3a`, `fg3m`, the opponent's `oppFga`, `oppFta`,
  `oppTov`, `oppOrb`, `oppDrb`, `oppFg3a`, `oppFg3m`, and made field goals at each end, `fgm` and
  `oppFgm`. Read a count by its name in this list, not by its place: new counts are added at the end.
- `units`: every five-man unit used in the team's clean games, most used first. A row is five player
  positions followed by the counts in `unitFields`. Adding up the rows that hold (or lack) any set of
  players gives that with-or-without split exactly.
- `rotations`: the latest five clean games, newest first: `gid`, `date`, `matchup`, `wl`, and `players`,
  a list of `[short name, [minute in, minute out, plus-minus, ...]]` with three numbers per stint

## `portal_pool_<season>.json`

Read by: portal (the board). **Built** by `pipeline/build_pool.py`. One row per Division I player who
has played. `pipeline/README.md` ("The portal pool") has the method behind each number.

- `season`
- `meta`: `updated`, `source`, `scope`, `rostersUpdated`, `per` (100), `qualifiedShare` (0.2),
  `groups` (`mid`, `power`, `own`, each with `label`, `teams`, `players`, `rotation`),
  `powerConferences`, `positions` (`labels`, `cuts`, and `pool`, the rotation players at each
  position that percentiles are ranked among), `floors` (the attempts a percentage needs before it
  gets a percentile: field -> `field`, `min`), `minRatedPoss`, `lowerIsBetter`, `teamGames`,
  `cleanTeamGames`
- `teams`: `id`, `abbrev`, `name`, `conf`, `group` (`mid`, `power` or `own`), `rank` and `adjNet`
  (the site's schedule-adjusted ratings), `gp`, `bpmTotal` (what the team's box plus-minus adds up
  to) and `bpmUnrated` (the part of it on players under `minRatedPoss`, whose ratings are blank)
- `fields`: the names of the columns of a player row, in order
- `players`: one array per player, lined up with `fields`:
  - who: `id` (ESPN's), `name`, `team` (a position in `teams`), `pos` (PG to C, from `posNum`),
    `posNum` (estimated position, 1.0 to 5.0), `role` (offensive role, 1 creator to 5 receiver),
    `listed` (ESPN's G, F or C), `cls` (Fr, So, Jr, Sr), `ht` (inches), `wt` (pounds), `home`,
    `photo` (1 when ESPN has a headshot)
  - playing time: `gp`, `gs`, `min`, `mpg`, `minPct` (the share of his team's game time he has
    played: 100 is every minute), `q` (1 for a rotation player, at least 20 on `minPct`), `poss`
    (possessions on the floor), `usg`
  - scoring: `pts100`, `tsPct`, `fg2m`, `fg2a`, `fg2Pct`, `fg3m`, `fg3a`, `fg3Pct`, `fg3a100`, `ftm`,
    `fta`, `ftPct`, `ftr`
  - the ball: `ast100`, `tov100`, `astTo`, `unastPts100`, `astdPct`
  - glass and defence: `oreb100`, `dreb100`, `reb100`, `stl100`, `blk100`
  - rates counted from who was on the floor: `astPct`, `orbPct`, `drbPct`, `trbPct`, `stlPct`,
    `blkPct`, and `tovPct`
  - the team with him on the floor: `ortg`, `drtg`, `netRtg`, `onOff`
  - box plus-minus: `bpm`, `obpm`, `dbpm`, blank under `minRatedPoss` possessions
- `pctFields`: the names of the numbers that carry a percentile
- `pct`: one array per player, lined up with `players` and `pctFields`: 0 to 100 among Division I
  rotation players at the same `pos`, 100 always the best (turnovers are turned over), blank where
  the number is blank or under its floor

Percentages are out of 100, like the league file. A blank is `null`.

## `portal_careers_<season>.json`

Read by: portal (the board and the card), compare, player (the portal header), when it is there.
**Built** by `pipeline/build_careers.py` whenever an earlier season's pool file is in the folder.
`<season>` is the current season: the file holds the earlier seasons of the players in that
season's pool, keyed by the same ESPN id.

- `season`: the pool it belongs to. The pages ignore a file for another season.
- `meta`: `updated`, `source`, `scope`, `seasons` (the earlier seasons in the file, newest first),
  `players` (pool players with at least one line), `lines`, `poolPlayers`
- `teams`: the teams of those seasons, one row per team and season: `season`, `id`, `abbrev`,
  `name`, `conf`, `group`, `rank`, `adjNet`, `gp`, as that season's pool has them
- `fields`: the names of the columns of a line, in order: `season` (a position in `meta.seasons`),
  `team` (a position in `teams`), then the pool's player columns for that season without the ones
  that describe the person (`id`, `name`, `listed`, `ht`, `wt`, `home`, `photo`), then a per-game
  line from that season's game log: `ppg`, `rpg`, `apg`, `spg`, `bpg`, `topg`
- `players`: pool player id -> his lines, newest season first
- `pctFields`, `pct`: pool player id -> one row of percentiles per line, as that season's pool
  ranked him (among that season's rotation players at the position he had then)

A player with no entry has no line in any earlier season. Units are the pool's.

## `staff_columns_<season>.json`

Read by: portal (the board), when it is there. **Built** by `pipeline/staff_columns.py` from a CSV the
staff keep; optional, and listed in `.gitignore`, so a clone of the repository does not have it.
The board lays its columns over the pool's players.

- `season`: the pool it was matched to. The board ignores a file for another season.
- `updated`, and `asOf`, the day the staff's numbers are from when the settings give one
- `title`: the name of the group of columns; `footnote`: a note for the foot of the board
- `columns`: one per column, in order: `id` (`staff_` and the label in lower case, the only form
  the board accepts), `label`, `digits`, `main` (true on the one column the board opens on),
  `signed`, `lowerIsBetter`, `tip`
- `players`: pool player id -> one number per column, `null` where the CSV had none
- `pct`: pool player id -> one percentile per column, ranked like the pool's own (among Division I
  rotation players at the same position)
- `match`: how the rows found their players: `rows`, `matched`, `byId`, `byName`, `byNearName`,
  and `rotation` and `rotationWithValue`, the pool's rotation players and how many have a number

## `league_roster_<season>.json`

Read by: inseason, index, transactions.

- `players`: list, each item:
  - fields: `name`, `team`
- `nameToTeam`:
  - map keyed by a name or code, each value a text
- `nbaReleased`: list (empty in the source file)
- `transactions`: list, each item:
  - fields: `date`, `team`, `player`, `pid`, `type`, `desc`
- `glWaivedPool`: list, each item:
  - fields: `date`, `team`, `player`, `pid`, `type`, `desc`

## `league_game_extremes.json`
Read by: boxscore, report. Placeholder, so the "rare game" notes on those pages stay off; their
thresholds were tuned on G League games. The player stats page no longer reads it (see
`league_games_<season>.json`).

- fields: `teamCount`, `playerCount`
- `seasons`: list of text values
- `teamGames`: list, each item:
  - fields: `szn`, `gid`, `date`, `tm`, `mu`, `wl`, `pts`, `tov`, `ast`, `stl`, `blk`, `oreb`, `dreb`, `poss`, `fga`, `fgm`, `fta`, `fg2m`, `fg2a`, `fg2Pct`, `fg3m`, `fg3a`, `fg3Pct`, `fg3ar`, `efg`, `tovPct`, `ftr`, `w`, `l`, `orebPct`, `drebPct`, `ortg`, `drtg`, `net`
- `playerGames`: list, each item:
  - fields: `szn`, `gid`, `date`, `pid`, `name`, `tm`, `pts`, `reb`, `oreb`, `ast`, `stl`, `blk`, `tov`, `fgm`, `fga`, `fg3m`, `fg3a`, `ftm`, `fta`, `ts`

## `league_games_<season>.json`

Read by: playerstats (the game and streak finder), fetched when the finder is opened. **Built** by
`pipeline/build_game_log.py`. About 2.3 MB for 1,985 games, so rows are arrays.

- `season`
- `meta`: `updated`, `source`, `scope`, `locations` (`Home`, `Away`, `Neutral`)
- `teams`: `[team id, abbreviation]`; `games`: `[game id, date]`; `players`: `[athlete id, name]`
- `teamFields` and `teamGames`: one row per team per game: `game`, `team`, `opp` (positions in the lists
  above), `loc` (position in `meta.locations`), `win` (1 or 0), `pts`, `poss`, `fgm`, `fga`, `fg3m`,
  `fg3a`, `ftm`, `fta`, `oreb`, `dreb`, `ast`, `stl`, `blk`, `tov`, `pf`. Both teams of a game are always
  present, so the opponent's numbers are read from the other row.
- `playerFields` and `playerGames`: one row per player who got into a game: `game`, `team`, `player`,
  `min`, `pts`, `fgm`, `fga`, `fg3m`, `fg3a`, `ftm`, `fta`, `oreb`, `dreb`, `ast`, `stl`, `blk`, `tov`

## `league_player_index.json`

Read by: compare, report, transactions.

- map keyed by a numeric id, each entry:
  - fields: `id`, `name`, `height`, `weight`
  - `stats`:
    - map keyed by a name or code, each value a text

## `league_qtr_baselines.json`

Read by: lineupstudies.

- `2025-26`:
  - `5`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
  - `4`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
  - `3`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
  - `2`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
- `2026-27`:
  - `5`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
  - `4`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
  - `3`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`
  - `2`: list, each item:
    - fields: `q`, `lgShare`, `lgNet`

## `league_strength.json`

Read by: index, compare.

- map keyed by a name or code, each value a number

## `team_conf_lookup.json`

Read by: index, compare.

- map keyed by a name or code, each value a text

## `team_trait_profiles.json`

Read by: index (team trait comparison), compare.

- `profiles`: list, each item:
  - fields: `year`, `team`, `playersIncluded`, `totalMinutes`, `avgHeightIn`, `avgWeight`
  - `swProfile`:
    - map keyed by a name or code, each value a number
  - `positionMixPct`:
    - fields: `Guard`, `Wing`, `Big`
  - `teamStatsReference`:
    - map keyed by a name or code, each value a number
  - `roster`: list, each item:
    - fields: `name`, `position`, `heightIn`, `minutes`
    - `stats`:
  - `playtypes`:
    - map keyed by a name or code, each entry:
      - fields: `poss`, `pctTime`, `pctTimeRank`, `ppp`, `pppRank`
- `percentilePools`:
  - map keyed by a name or code, each entry:
    - map keyed by a name or code, each entry:
      - list of number values
- `importedPlayerNames`: list of text values

## `players_index.json`

Read by: index, player, rankings, blindrank, compare, team, playerstats, report, transactions.

- list, each item:
  - fields: `id`, `name`, `position`, `team`, `conf`, `class`, `heightIn`, `heightDisplay`, `overallRank`, `positionalRank`, `tier`, `tierLabel`, `rankWithinTier`, `latino`, `availabilitySimple`, `availabilityNote`, `onRoster`, `photoUrl`, `photoAttempted`

## `players_detail.json`

Read by: index, player, compare, transactions.

- list, each item:
  - fields: `id`, `dataGapNote`, `name`
  - `stats`:
    - map keyed by a name or code, each value a number
  - `advanced`:
    - map keyed by a name or code, each value a number
  - `biography`:
    - fields: `weight`, `hometown`, `highSchool`, `age`, `born`, `found`, `source`
  - `proStints`: list, each item:
    - fields: `league`, `leagueStrengthPctile`, `pts40`, `orb40`, `drb40`, `ast40`, `tov40`, `stl40`, `blk40`, `3p_pct`, `ft_pct`, `2p_pct`, `asttov`, `3par`, `fta_rate`, `mins`, `per`
  - `videos`: list, each item:
    - fields: `id`, `title`, `thumbnail`

## `players.json`

Read by: transactions.

- list, each item:
  - fields: `id`, `name`, `position`, `team`, `conf`, `class`, `heightIn`, `heightDisplay`, `overallRank`, `positionalRank`, `tier`, `tierLabel`, `rankWithinTier`, `availability`, `availabilityLabel`, `latino`, `rk`, `availabilitySimple`, `availabilityNote`, `onRoster`
  - `stats`:
    - map keyed by a name or code, each value a number
  - `advanced`:
    - map keyed by a name or code, each value a number
  - `biography`:
    - fields: `weight`, `hometown`, `highSchool`, `age`, `born`, `found`, `source`
  - `proStints`: list, each item:
    - fields: `league`, `leagueStrengthPctile`, `pts40`, `orb40`, `drb40`, `ast40`, `tov40`, `stl40`, `blk40`, `3p_pct`, `ft_pct`, `2p_pct`, `asttov`, `3par`, `fta_rate`, `mins`, `per`
  - `videos`: list, each item:
    - fields: `id`, `title`, `thumbnail`

## `manual_overrides.json`

Read by: transactions.

- map keyed by a name or code, each entry:
  - fields: `name`, `heightStr`, `heightIn`, `age`
  - `manualStats`:
    - map keyed by a name or code, each value a text

## `fa_pdf_pool.json`

Read by: transactions (free agent pool).

- list, each item:
  - fields: `id`, `name`, `yos`, `age`, `height`, `weight`, `position`, `school`

## `staff_notes.json`

Read by: inseason, index.

- list, each item:
  - fields: `playerId`, `playerUrl`, `author`, `body`, `createdAt`

## `schedule_<season>.json`
Read by: inseason (game recap and preview). **Built** by `pipeline/build_schedule.py`.

- `season`
- `games`: newest first, each with `id`, `date`, `opp`, `oppName`, `loc` (`Home`, `Away`, `Neutral`),
  `label`, `time` (Central), `future`, `venue`, `oppRank` and `oppTier` (the opponent's place in the
  site's schedule-adjusted ratings; absent for a team outside Division I), and for a played game `wl`
  and `score`

## `team_data.json`
Read by: player. A copy of the current season's `team_data_<season>.json`, written in the same step.

## `blindrank_users.json`

Read by: blindrank.

- fields: `EX1`, `FD1`, `ntest1`, `finntest`, `duyd`, `1laz`, `testn`, `testnile`, `eyreb`

## `stats_schema.json`
Read by: player. Stat groups and derived-stat formulas, copied from the Capitanes site; it holds no team
data. The Impact group was changed to the numbers the pipeline writes (`USG%`, `ORtg`, `DRtg`, `NetRtg`,
`On/Off`, `PIE`).

## `status.json`

Read by: every page, through `SITE.showDataStatus` in `js/site-config.js`. **Built** by
`pipeline/run_all.py`.

- `placeholder`, `updated`, `source`, `source_updated`, `through` (the last game included), `games`
- `pending`: list of `what` and `pages`: the parts not built yet and the pages that say so
- `warnings`: Iowa State games whose rebuilt lineups do not hold up, or that the feed has no usable
  play-by-play for
- `feed_repairs`: what was put right in the feed on this run (see `pipeline/README.md`)

