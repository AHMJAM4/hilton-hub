# Hilton Hub

In-season team analysis and roster-building site for Iowa State men's basketball.

The page designs come from Capitanesverse, the site built for the Mexico City Capitanes
(`nilehoops/capitanesverse`). This repo starts from those pages with the G League data and
pipeline left behind. The pages load, carry Iowa State branding, and wait for college data.

## Layout

| Folder | What it holds |
|---|---|
| `site/` | The website. This folder is what gets deployed. |
| `site/data/` | JSON the pages read. Empty placeholders until the pipeline writes real files. |
| `site/js/site-config.js` | Team name, ids, seasons, repo and feature switches. |
| `site/css/theme.css` | Cardinal, gold and ink colours. |
| `pipeline/` | Python that builds `site/data/`. Not written yet. |
| `docs/data_shapes.md` | The structure each page expects from each data file. |
| `docs/port_notes.md` | What changed from Capitanesverse and what is still G League-shaped. |
| `tools/check_pages.mjs` | Loads every page and reports script errors and missing files. |

## Run it locally

```
python -m http.server 8000 --directory site
```

Then open http://localhost:8000/inseason.html.

## Pages

| Page | Purpose |
|---|---|
| `inseason.html` | In-season cockpit: last game, season splits, shot charts, lineups, WOWY, staff notes |
| `lineupstudies.html` | Lineup studies and team trajectory |
| `boxscore.html` | Advanced box score |
| `report.html` | Single-game report, printable |
| `shotcharts.html` | Team and player shot charts |
| `team.html` | Team scouting profile |
| `playerstats.html` | League-wide and Iowa State player stats |
| `index.html` | Offseason board: rankings, mock roster builder, team trait comparison |
| `player.html` | Player page |
| `compare.html` | Player comparison |
| `rankings.html` | Full rankings table |
| `blindrank.html` | Blind ranking tool for staff |
| `transactions.html` | Roster baseline and available-player pool |

## Data status

`site/data/status.json` says whether the data is still placeholder. While it is, every page
shows a small "No data loaded yet" note. The pipeline sets `placeholder` to false and records
its last run time.

## Switched off for now

- **Saving from the browser.** The Capitanes site asked for a GitHub token in a prompt. Here
  `SITE.requestEditToken()` returns nothing, so no page asks for a token or writes anywhere.
- **Staff notes through Giscus.** Giscus needs a public repo. `SITE.staffNotes.giscus` is false.
- **Live pulls from stats.nba.com.** There is no college equivalent. Pages read the data files only.

## Checking the pages

```
cd tools
npm install puppeteer-core
python -m http.server 8000 --directory ../site &
node check_pages.mjs http://127.0.0.1:8000
```

It needs Chrome installed. Set `CHROME_PATH` if Chrome is not in the usual place.
