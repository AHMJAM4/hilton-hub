# Pipeline

Python that builds the JSON in `site/data/`. Nothing is written yet.

Plan:

1. **Nightly public feed.** Pull the current season's ESPN play-by-play, box scores and schedule.
2. **Stint builder.** Rebuild lineups from substitutions and check minutes against the box score.
3. **Page files.** Write the files listed in `docs/data_shapes.md`, then set `placeholder` to false
   in `site/data/status.json` with the run time.
4. **Licensed refresh on the PC.** KenPom, Synergy exports and Evan Miya files are read from the PC
   and never committed in raw form.

Each step should write a short check report (games found, minutes reconciled, players unmatched)
so a bad night does not publish wrong numbers.
