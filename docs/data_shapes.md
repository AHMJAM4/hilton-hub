# Data files the pages read

Every page loads JSON from `site/data/`. The files there now are empty placeholders with the right structure.
The shapes below were read from the Capitanesverse files the pages were built against (with team and file names already switched to this site).
Field names still follow the NBA stats feed the Capitanes pipeline used. The Hilton Hub pipeline either writes these names or the page is changed to match.

## `team_data_<season>.json`

Read by: inseason, boxscore, report, lineupstudies, compare.

- `meta`:
  - fields: `season`, `fetched_at`, `source`
- `players`: list, each item:
  - fields: `PLAYER_ID`, `Player`, `TEAM_ABBREVIATION`, `PLAYER_NAME`, `NICKNAME`, `TEAM_ID`, `AGE`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `FGM`, `FGA`, `FG_PCT`, `FG3M`, `FG3A`, `FG3_PCT`, `FTM`, `FTA`, `FT_PCT`, `OREB`, `DREB`, `REB`, `AST`, `TOV`, `STL`, `BLK`, `BLKA`, `PF`, `PFD`, `PTS`, `PLUS_MINUS`, `NBA_FANTASY_PTS`, `DD2`, `TD3`, `WNBA_FANTASY_PTS`, `FP_HIGH_SCORE`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `FGM_RANK`, `FGA_RANK`, and 108 more
- `lineups`: list, each item:
  - fields: `lineup`, `MIN`, `POSS`, `NetRtg`, `OffRtg`, `DefRtg`, `eFG%`, `TOV%`, `OREB%`, `DREB%`, `AST%`, `PACE`, `TS%`, `Opp eFG%`, `Opp 2PT%`, `Opp 3P%`, `Opp FT%`, `Opp TOV%`, `Opp FTA Rate`
- `wowy`: list, each item:
  - fields: `player`, `abbrev`, `rating_source`
  - `with`:
    - fields: `POSS`, `NetRtg`, `OffRtg`, `DefRtg`, `eFG%`, `TOV%`, `OREB%`, `OppeFG%`, `combos`
  - `without`:
    - fields: `POSS`, `NetRtg`, `OffRtg`, `DefRtg`, `eFG%`, `TOV%`, `OREB%`, `OppeFG%`, `combos`
- `onOff`: list (empty in the source file)
- `nameLookup`:
  - map keyed by a name or code, each value a text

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

Read by: inseason (league lineup baselines).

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

Read by: inseason (season splits, ranks).

- `meta`:
  - fields: `season`, `fetched_at`
- `slices`:
  - map keyed by a name or code, each entry:
    - list, each item:
      - fields: `TEAM_ID`, `TEAM_NAME`, `TEAM_ABBREVIATION`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `FGM`, `FGA`, `FG_PCT`, `FG3M`, `FG3A`, `FG3_PCT`, `FTM`, `FTA`, `FT_PCT`, `OREB`, `DREB`, `REB`, `AST`, `TOV`, `STL`, `BLK`, `BLKA`, `PF`, `PFD`, `PTS`, `PLUS_MINUS`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `FGM_RANK`, `FGA_RANK`, `FG_PCT_RANK`, `FG3M_RANK`, `FG3A_RANK`, `FG3_PCT_RANK`, `FTM_RANK`, `FTA_RANK`, `FT_PCT_RANK`, `OREB_RANK`, `DREB_RANK`, and 54 more

## `shot_charts_<season>.json`

Read by: shotcharts, inseason, boxscore, report, lineupstudies, playerstats.

Added by the Hilton Hub pipeline, beyond the Capitanes fields listed below:

- top level: `zoneBench`, `zoneBenchAttempts` (maps of zone name to Division I field goal
  percentage and attempts), `zoneBenchGames`, `gameNorms` (map of `efg`, `tov`, `orb`, `ftr`,
  `fg3`, `fg3r`, `rim` to `{mean, sd}` over single Division I team-games, plus `teamGames` and
  `teams`), `leagueAvg` (Division I averages keyed by the `team_stats` field names)
- `meta`: `source`, `updated`
- every record: `lev` (`low` for garbage time, `high` for clutch, otherwise `med`)
- `poss`: `start` (how the possession began), `trans` (1 for transition); `loc` can be `Neutral`,
  and `st` is `Non-Conference`, `Conference` or `Postseason`
- `shots`: `trans`; `x` and `y` are tenths of a foot from the basket, `x` negative on the left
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

Read by: team, playerstats, player, report, boxscore, lineupstudies, index, transactions.

- fields: `season`
- `leagueZones`:
  - map keyed by a name or code, each entry:
    - list of number values
- `teams`: list, each item:
  - fields: `id`, `abbrev`, `name`, `netRtg`, `avgAge`, `avgHeightIn`, `avgHeight`, `avgWeight`, `agePctile`, `heightPctile`, `weightPctile`
  - `zones`:
    - map keyed by a name or code, each entry:
      - list of number values
  - `defZones`:
    - map keyed by a name or code, each entry:
      - list of number values
  - `offStats`:
    - map keyed by a name or code, each value a number
  - `defStats`:
    - map keyed by a name or code, each value a number
  - `last5Rotations`: list, each item:
    - fields: `gid`, `date`, `matchup`, `wl`
    - `stints`: list (empty in the source file)
  - `lineups`:
    - `duos`: list, each item:
      - fields: `players`, `min`, `poss`, `ortg`, `drtg`, `netRtg`
    - `trios`: list, each item:
      - fields: `players`, `min`, `poss`, `ortg`, `drtg`, `netRtg`
    - `quads`: list, each item:
      - fields: `players`, `min`, `poss`, `ortg`, `drtg`, `netRtg`
    - `fiveman`: list, each item:
      - fields: `players`, `min`, `poss`, `ortg`, `drtg`, `netRtg`
  - `rosterStats`: list, each item:
    - fields: `id`, `name`, `team`, `gp`, `min`, `pts`, `reb`, `oreb`, `dreb`, `ast`, `tov`, `stl`, `blk`, `fgm`, `fga`, `fg3m`, `fg3a`, `ftm`, `fta`, `poss`, `ortg_w`, `drtg_w`, `usg_w`, `astd_w`, `uast_w`, `fg2_astd_w`, `fg3_astd_w`, `oreb_pct_w`, `dreb_pct_w`, `mpg`, `pts75`, `reb75`, `oreb75`, `dreb75`, `ast75`, `tov75`, `stl75`, `blk75`, `fg2Pct`, `fg3Pct`, `tsPct`, `threePar`, `ftr`, `ortg`, `drtg`, and 14 more
- `players`: list, each item:
  - fields: `id`, `name`, `team`, `abbrev`
  - `zones`:
    - map keyed by a name or code, each entry:
      - list of number values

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

Read by: boxscore, report, playerstats.

- fields: `teamCount`, `playerCount`
- `seasons`: list of text values
- `teamGames`: list, each item:
  - fields: `szn`, `gid`, `date`, `tm`, `mu`, `wl`, `pts`, `tov`, `ast`, `stl`, `blk`, `oreb`, `dreb`, `poss`, `fga`, `fgm`, `fta`, `fg2m`, `fg2a`, `fg2Pct`, `fg3m`, `fg3a`, `fg3Pct`, `fg3ar`, `efg`, `tovPct`, `ftr`, `w`, `l`, `orebPct`, `drebPct`, `ortg`, `drtg`, `net`
- `playerGames`: list, each item:
  - fields: `szn`, `gid`, `date`, `pid`, `name`, `tm`, `pts`, `reb`, `oreb`, `ast`, `stl`, `blk`, `tov`, `fgm`, `fga`, `fg3m`, `fg3a`, `ftm`, `fta`, `ts`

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

Read by: inseason (game recap and preview).

- fields: `season`
- `games`: list, each item:
  - fields: `id`, `date`, `opp`, `loc`, `label`, `time`, `future`

## `team_data.json`

Read by: player (season-less copy of the current team_data file).

- `meta`:
  - fields: `season`, `fetched_at`, `source`
- `players`: list, each item:
  - fields: `PLAYER_ID`, `Player`, `TEAM_ABBREVIATION`, `PLAYER_NAME`, `NICKNAME`, `TEAM_ID`, `AGE`, `GP`, `W`, `L`, `W_PCT`, `MIN`, `FGM`, `FGA`, `FG_PCT`, `FG3M`, `FG3A`, `FG3_PCT`, `FTM`, `FTA`, `FT_PCT`, `OREB`, `DREB`, `REB`, `AST`, `TOV`, `STL`, `BLK`, `BLKA`, `PF`, `PFD`, `PTS`, `PLUS_MINUS`, `NBA_FANTASY_PTS`, `DD2`, `TD3`, `WNBA_FANTASY_PTS`, `FP_HIGH_SCORE`, `GP_RANK`, `W_RANK`, `L_RANK`, `W_PCT_RANK`, `MIN_RANK`, `FGM_RANK`, `FGA_RANK`, and 108 more
- `lineups`: list, each item:
  - fields: `lineup`, `MIN`, `POSS`, `NetRtg`, `OffRtg`, `DefRtg`, `eFG%`, `TOV%`, `OREB%`, `DREB%`, `AST%`, `PACE`, `TS%`, `Opp eFG%`, `Opp 2PT%`, `Opp 3P%`, `Opp FT%`, `Opp TOV%`, `Opp FTA Rate`
- `wowy`: list, each item:
  - fields: `player`, `abbrev`, `rating_source`
  - `with`:
    - fields: `POSS`, `NetRtg`, `OffRtg`, `DefRtg`, `eFG%`, `TOV%`, `OREB%`, `OppeFG%`, `combos`
  - `without`:
    - fields: `POSS`, `NetRtg`, `OffRtg`, `DefRtg`, `eFG%`, `TOV%`, `OREB%`, `OppeFG%`, `combos`
- `onOff`: list (empty in the source file)
- `nameLookup`:
  - map keyed by a name or code, each value a text

## `blindrank_users.json`

Read by: blindrank.

- fields: `EX1`, `FD1`, `ntest1`, `finntest`, `duyd`, `1laz`, `testn`, `testnile`, `eyreb`

## `stats_schema.json`

Read by: player. Stat groups and derived-stat formulas. Copied as is; it holds no team data.
