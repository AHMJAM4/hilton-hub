# Port notes: Capitanesverse to Hilton Hub

Ported 2026-12-19 from `nilehoops/capitanesverse` at commit `45d13ea` ("1219 daily").

## What was copied

- The 13 pages in `site/` and their scripts and stylesheets (`site/js/`, `site/css/`).
- `mex_schema.json`, renamed `site/data/stats_schema.json`. It only defines stat groups and formulas.

## What was left behind

- `data/` (all G League and Capitanes data), `pipeline/`, the fetch scripts, `api/proxy.js`,
  the GitHub Actions workflows and `Team_Trait_Comp_Database.xlsx`.
- Root-level duplicates of files that also live in `js/` and `css/`, and `player_compare.js`,
  which no page loads.

## What changed in the pages

**Names.** Capitanesverse is Hilton Hub. Capitanes and Mexico City are Cyclones and Iowa State.
The team code `MXC` is `ISU` everywhere, including script variable names and element ids.
The NBA team id is replaced by `SITE.team.id` (ESPN id 66).

**League wording.** League baselines say D-I. Talent tiers say All-Big 12+, Big 12 Starter,
Big 12 Rotation and Sub Big 12. These are relabels only. Staff still need to define the tiers.

**Data file names.** `mex_data_*` is `team_data_*`. `gleague_roster_*`, `gleague_player_index`
and `gleague_game_extremes` are `league_roster_*`, `league_player_index` and `league_game_extremes`.

**Colours.** Capitanes blue did three jobs and is now three variables in `site/css/theme.css`:

| Variable | Colour | Used for |
|---|---|---|
| `--primary` | Cardinal `#C8102E` | Buttons, tabs, borders, large headings |
| `--accent` | Gold `#F1BE48` | Highlights and secondary buttons |
| `--ink` | Dark blue-grey `#1F3A5F` | Emphasised text and data values |

Data values use ink, not cardinal, because these pages already use red for negatives and
below-average numbers. A cardinal number next to a red one would read as bad.
The shot zone maps do not use the theme either, because their colours encode data, not brand.
They have one scale of their own in `site/js/zone-chart.js` (see "One zone chart" below).

**Config.** `site/js/site-config.js` holds the team, seasons, repo and feature switches.
Page text such as "ISU" and "Cyclones" is written into the pages directly.

## Source bugs fixed on the way

- Nine pages linked fonts from `https://googleapis.com`, so Oswald and Lora never loaded. They now use the real Google Fonts address.
- `transactions.html` loaded a script from `https://cloudflare.com`, which is not a script. Removed.
- `team.html` pointed at `inseason.css` in the root. It now points at `css/inseason.css`.
- `player.html` had `const [m, a] = pObj.zones[z] ||;`, a syntax error that stopped its shot chart script. The fallback is restored as `[0, 0]`.
- `index.html` built a blob URL as `https://github.com{REPO_OWNER}/...`. Fixed to the GitHub API address.
- `report.html` built a headshot URL as `https://nba.com{id}.png`. Removed.

## Switched off

| Feature | Why | Switch |
|---|---|---|
| Saving from the browser | It asked for a GitHub token in a prompt and wrote to the Capitanes repo | `SITE.requestEditToken()` returns nothing |
| Giscus staff notes and player requests | Giscus needs a public repo | `SITE.staffNotes.giscus` |
| Live stats.nba.com pulls | No college equivalent | `nbaFetch()` in `js/app.js` rejects |
| Blind-rank email draft | It addressed the Capitanes site owner | `SITE.contactEmail` is blank |

When browser saving comes back through a signed-in service, repo paths need the `site/` prefix
(`SITE.repo.sitePrefix`). The old code assumed the site sat at the repo root.

## Rebuilt for college data

Done since the port. `pipeline/README.md` has the method and the checks.

- **In-season page.** Recap, season splits (home, away, neutral, by opponent tier, by half, with or
  without garbage time) ranked against all 365 Division I teams, the next-opponent preview, shot
  charts, lineups and the on/off tool all read this season's files.
- **Team page.** Works for any Division I team (`team.html?team=KU`): rates and shot zones at both
  ends, roster, most used lineups, rotation cards, and an exact with-or-without tool from the team's
  own file in `data/team_floor_<season>/`.
- **Player stats page.** Iowa State or all of Division I. Percentiles rank against rotation players
  (at least 20% of team minutes). Rebound, steal and block rates use each team's own totals. Iowa
  State rows are recounted from play-by-play and follow the "Low-Lev" switch; other teams' rows are
  full-season box score lines. The game and streak finder reads `league_games_<season>.json`.
- **Player page.** `player.html?pid=<ESPN id>` shows a season line and shot zones for any Division I
  player. `player.html?id=<roster id>` is the fuller Iowa State profile, still with Capitanes
  offseason fields (see below).
- **Player card, compare and profile header.** `js/portal-card.js` is new: a panel that opens
  from a board row (or `portal.html?card=<ESPN id>`) with the player's size and class, his
  percentiles at his position, his zone map, his per-game line against the top 150 and top 50 and
  his last five games. `compare.html` is rebuilt on the pool: the Capitanes page read
  `players_index.json` and `players_detail.json` and compared college, pro and career scopes that
  have no meaning here. It now sets up to five pool players side by side, Iowa State's among
  them, with the best number in a row marked. `js/portal-header.js` puts the pool's status,
  class, size, level and ratings on a profile opened by ESPN id. All three share
  `js/portal-data.js` with the board, so a number is the same wherever it shows. The card's third
  button from the plan, the mock roster, waits for the roster builder.
- **Portal board.** `portal.html` is new, not a port: the Capitanes pool pages were built around
  G League transaction lists and hand-kept rankings. It lists every other Division I team's
  players from `data/portal_pool_<season>.json`, mid-major or power conference, and sorts and
  filters them by estimated position, height, class, team and any stat, by value or by percentile
  among rotation players at the same position. Needs are saved sets of filters whose rule is
  printed above the list. Staff tags, notes and rankings are not on it: they need somewhere to be
  saved, which waits on hosting.
- **Seasons.** `SITE.seasons` in `js/site-config.js` lists the seasons the site has, newest
  first. The hub's switch, the player stats page and the season menu on a player's page read it.
  The box score, the game report, the shot charts, the lineup study and the team page still carry
  their own list of options, so a new season is added there too (`tools/check_pages.mjs` loads
  each of them on every season in `SITE.seasons` and fails when a menu lacks one). The season
  picked on the hub is kept in the browser, and the box score, the game report, the shot charts,
  the lineup study and the player stats page open on it when their address names none
  (`SITE.openingSeason`), so a click from the hub stays in the season. The team page and a
  player's page do not follow it: they are also reached from the portal pages, which are always
  this season. The hub's lineup panel lists only groups of players still on the roster, which is
  a Capitanes habit that makes sense for the season being played; on an earlier season it lists
  every group.
- **One zone rule.** `SITE.shotZone` in `js/site-config.js` sorts a shot into its zone for every
  page, and `pipeline/zones.py` mirrors it. `SITE.zoneGroups` maps the two spellings of the zone
  names (shot chart page and league file) onto rim, paint, mid-range, corner three and above the
  break.
- **One zone chart.** The team page, the player page, the shot charts page and the in-season
  dashboard draw their zone maps through `SITE.zoneChart.render` in `js/zone-chart.js`, styled by
  `css/zone-chart.css`. The Capitanes pages each drew their own, with labels of 6 to 9 pixels on a
  laptop and three colour schemes (red for a good zone and blue for a bad one on the team and
  player pages, green and red on the other two).
  - Colour: teal is better for the team than the benchmark, orange is worse, grey is close to it,
    at either end of the floor. The five steps were measured, not picked by eye: every pair stays
    apart for red-green colour-blind readers (the old strong green and strong red did not), and
    near-black numbers read on all of them. Share of shots uses one blue, light to dark.
  - Cut-offs: unchanged and still each page's own (team and player 2 and 5 points, shot charts 3
    and 8, dashboard +2 and +6 against -2.5 and -6.5). The key under each court prints them.
  - Small samples: a zone with fewer than five shots is hatched, not coloured (`MIN_SHOTS`), so
    0 for 3 is no longer the loudest zone on the court. Its numbers still show, in grey.
  - Numbers: HTML over the drawing, sized in screen pixels, so they stay readable when the court
    is small. A zone shows FG% over makes-attempts; the second line drops out under 400 pixels
    of court. Share of shots moved to the table and to the box that opens on hover or keyboard
    focus. A corner's numbers sit on a plate across the sideline.
  - Not changed: the zone shapes, the court lines and every number. `tools/check_zone_charts.mjs`
    checks that no label is clipped, overlapping or outside its zone.

## Still G League-shaped

These were not changed. Each needs a decision or a rebuild.

**Data field names.** The pages read field names from the NBA stats feed (`TEAM_ABBREVIATION`,
`GROUP_NAME`, `OFF_RATING` and so on). See `data_shapes.md`. The pipeline writes these names.

**Periods.** Men's Division I plays two halves. `SITE.periods` in `js/site-config.js` holds the
period count, lengths, labels and filters, and the in-season page, the shot chart page, the box
score, the game report and the lineup study all read it. Set `regulation` to 4 and `minutes` to 10
for a team that plays quarters. The box score's rotation timeline and the game flow charts place
possessions evenly inside a period, as the Capitanes pages did, so their minutes and stint
plus-minus are estimates. The box score table's plus-minus comes from the pipeline and is exact
to the play.

**Four factors are one calculation.** `SITE.fourFactors` in `js/site-config.js` works out a team's
four factors from a game's possession, shot, free throw and turnover records. The in-season recap,
the box score and the game report all call it, so a game reads the same on the three pages and the
same as the season tables: eFG% is (FGM + 0.5 x 3PM) / FGA, TOV% is turnovers over possessions,
ORB% is offensive rebounds over offensive rebounds plus the other team's defensive rebounds, and
FT rate is FTA / FGA. Team rebounds and team turnovers count, as they do in a team box score. Sums
of the player lines leave them out, which is how the box score and the report once showed an
offensive rebound rate as much as ten points away from the team box score's (2.7 on average in
2026-27, usually low). Percentiles place the game in the spread of Division I single games
(`gameNorms` in the game file) and are read from Iowa State's side on every page through
`SITE.fourFactorPercentile`: a high one is good for Iowa State on both teams' rows.
`tools/check_four_factors.mjs` opens every game on the three pages and holds what they print
against its own recount.

**Court and zones.** Shot charts draw the NBA court and NBA zones. ESPN's shot coordinates are
converted to the pages' units by the pipeline, but the college three-point line (22 feet 1.75
inches, 21 feet 8 in the corners) and the 12-foot lane still need their own drawing and zone
boundaries. `pipeline/zones.py` mirrors the page's zone rules and must change with them.

**Shot clock.** The pipeline tags early, middle and late clock with the college 30-second clock
(20 after an offensive rebound). Page text that mentions 24 seconds has not been reviewed.

**League comparisons.** Converted to this season's Division I numbers from the pipeline: zone
field goal percentages on the shot chart page and the in-season zone maps, the recap's four
factor percentiles, the recap's outlier notes (now against Iowa State's own season), the on/off
tool's league averages, every rank on the splits panel and the team page, and the player stats
percentiles. Still waiting: the "rare game" notes on the box score and the game report
(`league_game_extremes.json`, with thresholds tuned on G League games), the league lineup
distribution behind the lineup profile card (`lineup_league_<season>.json`), and the lineup
study's half-by-half league bars (`league_qtr_baselines.json`). 2025-26 is built by the same
pipeline, so the 2025-26 switch shows that season against its own Division I numbers. On the hub
the switch loads the page again, because most of its panels are drawn once.

**Opponent strength.** Opponent tiers (Top 50, 51-150, 151+) come from the site's own
schedule-adjusted net rating, not the NET or KenPom. The cut points are a first choice.

**Per-100 rates.** Player counting stats are per 100 possessions on the floor. The Capitanes site
used per 75. The switch was a change of scale and nothing else: every rate is 4/3 of what it was.
Three things on the pages follow the scale and are worth knowing:

- AST/USG on the player stats page is assists per 100 possessions over usage, so it is also 4/3
  of what it was. It now reads as assists for each possession the player uses himself.
- DRE and OFF-SCRIPTS in the game report's season table were per 75 possessions and are now per
  100, the base the box score and the player stats page already used for DRE. The report still
  rates a player with fewer than 75 possessions as if he had 75 (`RATE_FLOOR_POSS`).
- The shot chart page's teammate notes and coloured gaps kept their size: a scoring swing of 3.5
  points per 75 possessions is `3.5 * 100 / 75` per 100 (`PTS_SWING`, `RATE_SWING` in
  `js/shot-charts.js`), so the same notes and colours show.

The inherited free-agent block of `transactions.html` reads `pts100` and scales totals to per 100
with G League pace (2.08 possessions a minute); it is rebuilt with the portal tracker.

**Jumper labels.** ESPN's play-by-play tags a dribble move on about one jumper in seven, so the
shot chart page's "Catch & Shoot" label was changed to "Jumpers (no dribble tag)".

**Numbers fitted on G League data.** These are constants in the scripts, not read from data files:

- Lineup stabilization floors in `lineupstudies.html` (1.5, 3.5, 6.5 and 7.5 possessions a game).
  The league-wide paragraph that quoted G League results was replaced with a note that says so,
  and the generated notes no longer call a positive net rating "damage".
- The minute-share-by-rotation-rank curve in the mock roster builder (`index.html`), from 93 G League team-seasons.
- Passing and scoring turnover shares in `js/shot-charts.js`, from 558 G League games.
- "5-season" extremes wording in `boxscore.html` and `report.html`, which says "since 2022-23".
- The DRE player rating weights on the in-season page, the box score and the game report.
- The lineup panel's minimum-possession floors (`dynamicFloor` in `js/app.js`), sized for a
  50-game season. The panel also lists every combination when sorted by a rating, so a
  one-possession unit can top the list. Sort by possessions, or raise the floors.

The "Low-Lev" toggle now follows hoopR's garbage-time and clutch flags (`lev` on every record).

**Available-player pool.** The Best Available Players filters (Two-Way/E10, Latino, LNBP, league
tiers), the Latino Ranks column, availability labels and pro-stint league strength are Capitanes
concepts. The portal board replaces them.

**Transactions page.** It lists free agents, released NBA players and G League moves. It becomes
the portal tracker.

**Team trait comparison.** It compares a mock roster to historical G League team-seasons. It needs
college team-season profiles.

**Player page profile.** The Iowa State profile on `player.html` still shows Capitanes offseason
fields (a Latino rank, agency, video embeds, pro and other-league stints). It becomes the portal
profile.

**Player sizes and classes.** Height, weight, age and class are not in hoopR's files, so those
columns are hidden on the player stats page and blank elsewhere.

**Team names, colours and logos.** The G League lookup tables are gone. `SITE.learnTeams` fills the
team lookup from the league file, and the box score and report use full opponent names. Game menus
and lists on the in-season page, the shot chart page, the box score, the report and the lineup
study name the opponent in full through `SITE.gameLabel` ("Dec 21 · vs. Northern Arizona (W)"), and
so do the recap's half scores and sentences. ESPN's abbreviation ("MOST" for Missouri State) is
left where there is no room for a name: beside the recap's score when no logo loads, and in the box
score's shot filters and column heads. There are no opponent colours.

**Code condition.** `js/app.js` repeats some blocks three times and most styling is inline.
Clean each page as it is rewired, not all at once.
