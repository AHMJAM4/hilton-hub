# Hilton Hub

In-season team analysis and roster-building site for Iowa State men's basketball.

The page designs come from Capitanesverse, the site built for the Mexico City Capitanes
(`nilehoops/capitanesverse`). This repo starts from those pages with the G League data and
pipeline left behind, and its own pipeline fills them from ESPN's play-by-play: Iowa State's games
possession by possession, and season tables for all 365 Division I teams. The in-season pages are
live. The portal pages read the portal pool: the board, the player card that opens from a row,
the compare page and the header on a player's profile. The other offseason pages do not read it
yet.

## Layout

| Folder | What it holds |
|---|---|
| `site/` | The website. This folder is what gets deployed. |
| `site/data/` | JSON the pages read. The pipeline writes the 2026-27 files every morning and wrote the 2025-26 ones once; the rest are placeholders. |
| `site/js/site-config.js` | Team name, ids, seasons, repo and feature switches. |
| `site/css/theme.css` | Cardinal, gold and ink colours. |
| `site/js/zone-chart.js`, `site/css/zone-chart.css` | The shot zone map four pages share: colours, numbers, key and hover details. |
| `pipeline/` | Python that builds `site/data/`. See `pipeline/README.md`. |
| `docs/data_shapes.md` | The structure each page expects from each data file. |
| `docs/port_notes.md` | What changed from Capitanesverse and what is still G League-shaped. |
| `tools/check_pages.mjs` | Loads every page, and the in-season pages again on each earlier season, and reports script errors and missing files. |
| `tools/check_zone_charts.mjs` | Checks that no number on a shot zone map is clipped, overlapping or outside its zone. |
| `tools/check_data.py` | Holds the built data files against each other. |
| `tools/check_portal_board.mjs` | Works the portal board in a browser and holds what it lists against the pool file. |
| `tools/check_four_factors.mjs` | Opens every Iowa State game on the in-season recap, the box score and the game report and checks that the three show the same four factors and percentiles as a recount from the game's records. |
| `tools/check_portal_card.mjs` | Opens player cards, the compare page and the profile header and holds their numbers against the pool file, the league's game file and last season's lines. |
| `tools/make_preview.py` | Makes single-file copies of pages that open with a double click. |
| `tools/rating_check.py` | Tests the schedule-adjusted ratings on games they have not seen. |
| `tools/keep_real_changes.py` | Puts back the data files a rebuild changed in time stamps only, before the nightly run commits. |
| `.github/workflows/nightly.yml` | The nightly run: rebuilds `site/data/` every morning and commits what changed. |
| `wrangler.jsonc` | What Cloudflare serves and how: the folder `site/`, with no build step. See "Hosting on Cloudflare". |

## Run it locally

```
python -m http.server 8000 --directory site
```

Then open http://localhost:8000/inseason.html.

To look at a page without a server, or to send one page to someone, make a single-file copy:

```
python tools/make_preview.py inseason.html index.html shotcharts.html --out preview
```

Each copy has its scripts and styles pasted in, carries the data files its page reads, and opens
with a double click. Fonts, charts and player photos still load from the internet. A copy of the
team or player stats page holds every Division I team, so it runs to about 10 MB. A copy of the
portal board carries the staff's own columns when their file is there (see below), so it is for
staff only.

A copy carries the current season only, and its season switch is greyed out for the others: a
second season about doubles the file. `--seasons 2026-27,2025-26` or `--seasons all` makes
copies that carry more.

## Refreshing the data

```
pip install -r pipeline/requirements.txt
python -m pipeline.run_all
```

This downloads the current season from hoopR's public copy of ESPN's feed and rebuilds the files
in `site/data/`, in about a minute. hoopR refreshes its copy each morning, so a game shows up the
day after it is played. See `pipeline/README.md` for what is built and how it is checked. GitHub
does the same every morning: see "The nightly run" below.

The two seasons before it are in the site too, each built once by the same steps:

```
python -m pipeline.run_all --season 2026   # 2025-26, about two minutes
python -m pipeline.run_all --season 2025   # 2024-25, about three and a half minutes
python -m pipeline.run_all --earlier       # every earlier season the site already has
```

Their files (`site/data/*_2025-26.json`, `*_2024-25.json` and the two `team_floor_<season>/`
folders) are what the season switch on the in-season pages reads. They also feed
`portal_careers_2026-27.json`, the file that lets the portal board, the player card and the
compare page show a player's earlier seasons, and the schools he played for, next to this one.
Rebuild them after any change to how a number is made, so every season is still made the same way.

2024-25 takes its play-by-play from another place. ESPN's college play-by-play carried no
substitutions and no shot locations before February 12, 2025, so more than three months of that
season have no lineups and no shot maps in it. The NCAA's own play-by-play has both for the whole season, and
hoopR publishes it on GitHub next to its ESPN files. The run downloads those two files and turns
them into the same shape (`pipeline/ncaa_feed.py`), so every later step is the one the other
seasons use. Box scores, the schedule, rosters, ids and photos are ESPN's in every season. See
"2024-25: the NCAA's play-by-play" in `pipeline/README.md` for how it is checked.

Numbers the staff keep themselves (an in-house rating, a model's projection) can be laid over the
portal board without going into this repository. Put the CSV and a short settings file in
`data_raw/staff/`, which git ignores, and the run above adds them to the board as extra columns;
the one marked as the main rating becomes the board's first column and its opening sort. The file
the board reads, `site/data/staff_columns_<season>.json`, is ignored by git as well. See "Staff
columns" in `pipeline/README.md`.

## The nightly run

`.github/workflows/nightly.yml` refreshes the data on GitHub with nobody at a keyboard. It runs
every day at 13:10 UTC (8:10 AM Eastern in winter, 9:10 in summer time), which is after hoopR's
morning update, and again at 17:10 UTC in case that update ran late. It also runs when a change
under `pipeline/` lands on `main`, and by hand from the Actions tab ("Nightly data", then "Run
workflow"). Each run:

1. downloads the season's files and rebuilds `site/data/`;
2. runs `tools/check_data.py --season all` and stops if a check fails;
3. puts back the files that differ from the committed ones in time stamps only
   (`tools/keep_real_changes.py`), so a morning without new games commits nothing;
4. commits the rest to `main` as `github-actions[bot]`.

A run that fails commits nothing, so the site keeps the last good data. It opens an issue named
"The nightly data run failed" with a link to its log, and the next run that passes closes it.

What the run does not do:

- It never sees the staff's own columns, which are not in the repository. Refresh those from the
  machine that holds the files.
- It does not make the single-file copies of `tools/make_preview.py`.
- It cannot switch itself back on. GitHub stops a schedule in a public repository after 60 days
  without activity; the Actions tab then shows a button to enable it again.

The run owns the current season's files in `site/data/`, so a pull request should leave them
alone: change the pipeline, and the run rebuilds the data once the change is merged.

Only one run works at a time. A run that had to wait builds from `main` as it stands when the
run starts, not from the commit that started it, so two merges in a row end in one consistent
set of data.

An earlier season's files do not change with the feed, so a scheduled run does not touch them.
A run started by a change to the pipeline, or by hand, rebuilds them first
(`python -m pipeline.run_all --earlier`, about two minutes a season) and commits them only if a
number moved.

## Hosting on Cloudflare

The site is static: the host serves the folder `site/` as it stands in the repository. It is set
up for Cloudflare (Workers with static assets, on the free plan), where a staff login sits in
front of every address. The repository holds the site's side of that:

| File | What it is for |
|---|---|
| `wrangler.jsonc` | Tells Cloudflare to serve `site/`, with no build step and no server code, and to answer an address the site does not have with a real "not found". |
| `site/404.html` | The page shown for such an address. |
| `site/_headers` | Headers on every answer: they keep the site out of search engines and keep its address out of the requests the pages make to other hosts (fonts, the chart library, ESPN's pictures). |
| `site/robots.txt` | Tells crawlers to stay out. |
| `site/.assetsignore` | Files in `site/` that are never uploaded: the staff's own columns. |

Once the repository is connected in the Cloudflare account (Workers & Pages, import the
repository, no build command, deploy command `npx wrangler deploy`):

- Every commit on `main` is deployed, so a nightly data commit reaches the site by itself a
  minute or two later.
- Pages are served without `.html`: `/inseason.html` is sent on to `/inseason`, and what follows
  the `?` is kept. Links inside the pages keep their `.html` and work either way.
- Nothing is kept by the browser without asking: every load checks for a newer file
  (`max-age=0, must-revalidate`), so new data shows on the next load.
- The staff login is Cloudflare Access, switched on for the whole site in the Cloudflare account
  (the Worker's Access setting, "All traffic"). It is not in this repository: nothing here grants
  or checks access, so the site is only as private as that setting.

The free plan takes at most 20,000 files and 25 MiB a file, and turns down the whole site when
one file is over. The site holds about 1,200 files, the largest 6.8 MiB. `tools/check_data.py`
counts both, so a nightly run stops before it commits a file the host would refuse.

To see the site exactly as Cloudflare serves it, with no account and nothing put online:

```
npx wrangler dev                                         # Cloudflare's local server, from the repo root
node tools/check_pages.mjs http://127.0.0.1:8787         # the page check against it
```

Deploys come from Cloudflare's own copy of the repository. Do not run `wrangler deploy` from a
working folder: it uploads what is in `site/` on that machine, not what is in the repository.

Not on the hosted site: the staff's own columns. `site/data/staff_columns_<season>.json` is not
in the repository, so a site deployed from it shows the portal board without them.

## Pages

| Page | Purpose |
|---|---|
| `inseason.html` | In-season cockpit: last game, season splits, shot charts, lineups, WOWY, staff notes |
| `lineupstudies.html` | Lineup studies and team trajectory |
| `boxscore.html` | Advanced box score |
| `report.html` | Single-game report, printable |
| `shotcharts.html` | Team and player shot charts |
| `team.html` | Scouting profile for any Division I team (`team.html?team=KU`) |
| `playerstats.html` | Player stats for Iowa State or all of Division I, and a game and streak finder |
| `portal.html` | Portal board: every other Division I team's players, mid-major or power conference, sorted and filtered by position, size, class and any stat. A name opens the player's card (`portal.html?card=<ESPN id>`): who he is, his percentiles at his position, his shot zones, his line against better teams and his last five games, with last season's numbers and school beside this season's |
| `index.html` | Offseason board: rankings, mock roster builder, team trait comparison |
| `player.html` | Player page: an Iowa State profile, or any Division I player's season with his portal header (`player.html?pid=<ESPN id>`) |
| `compare.html` | Up to five players from the pool side by side, Iowa State's own among them, this season and last (`compare.html?ids=<ESPN id>,<ESPN id>`) |
| `rankings.html` | Full rankings table |
| `blindrank.html` | Blind ranking tool for staff |
| `transactions.html` | Roster baseline and available-player pool |

## Data status

`site/data/status.json` says what the data covers. Every page shows a small note with the last
game included and the parts that are not built yet. The pipeline rewrites it on every run.

## Switched off for now

- **Saving from the browser.** The Capitanes site asked for a GitHub token in a prompt. Here
  `SITE.requestEditToken()` returns nothing, so no page asks for a token or writes anywhere.
- **Staff notes through Giscus.** Giscus needs a public repo. `SITE.staffNotes.giscus` is false.
- **Live pulls from stats.nba.com.** There is no college equivalent. Pages read the data files only.

## Checking the pages and the data

```
python tools/check_data.py

cd tools
npm install puppeteer-core
python -m http.server 8000 --directory ../site &
node check_pages.mjs http://127.0.0.1:8000
node check_zone_charts.mjs http://127.0.0.1:8000
node check_four_factors.mjs http://127.0.0.1:8000
```

The first holds the data files against each other and against the box scores (`--season all`
does the same for the earlier seasons), and counts the site's files against the host's limits.
The second loads every page, and the in-season pages once more on each earlier season, and
reports script errors and a page that leaves out its note about parts not built yet. The third loads the four pages with a shot zone map at
several window sizes and reports any number that is clipped, sits on another or leaves its zone;
add `--stress` to try the longest numbers a zone can show. The fourth opens every Iowa State game on
the in-season recap, the box score and the game report and reports any four factor or percentile
that differs from a recount of the game's records (add a season such as `2025-26`, and
`--games 3` for a quick run). The last three need Chrome installed.
Set `CHROME_PATH` if Chrome is not in the usual place.
