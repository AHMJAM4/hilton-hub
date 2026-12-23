"""Download hoopR's season files of ESPN's men's college basketball feed.

hoopR (the sportsdataverse project) republishes ESPN's play-by-play, box scores,
schedule and rosters as one file per season on GitHub and refreshes them once a
day during the season. A file that has not changed since the last run is skipped.

For a season in config.NCAA_SEASONS the play-by-play comes from hoopR's files of
the NCAA's own play-by-play instead (see ncaa_feed.py). They sit in the same
place and are fetched the same way.
"""
from __future__ import annotations

import argparse
import json
import shutil
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from . import config

USER_AGENT = "hilton-hub-pipeline"


def _open(url: str, method: str = "GET", timeout: int = 300):
    request = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)


def fetch(raw_dir: Path = config.RAW_DIR, year: int | None = None, force: bool = False,
          only: list | None = None) -> dict:
    """Bring the season files up to date. Returns what was found for each file of that season.

    year: the season, by the year it ends in; the season being built when left out.
    only: the kinds to look at (keys of config.season_files()), or None for all of
    them. The files are meant to move together, so leave it out for a real run.
    """
    year = year or config.SEASON_YEAR
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for kind, (tag, name) in config.season_files(year).items():
        if only is not None and kind not in only:
            continue
        filename = name.format(year=year)
        url = f"{config.RELEASE_BASE}/{tag}/{filename}"
        target = raw_dir / filename
        with _open(url, "HEAD", timeout=60) as head:
            modified = head.headers.get("Last-Modified", "")
            size = int(head.headers.get("Content-Length", 0) or 0)
        known = manifest.get(filename, {})
        unchanged = (not force and target.exists() and modified and known.get("last_modified") == modified
                     and target.stat().st_size == size)
        if not unchanged:
            partial = target.with_name(target.name + ".part")
            with _open(url) as response, open(partial, "wb") as out:
                shutil.copyfileobj(response, out)
            partial.replace(target)
        source_time = parsedate_to_datetime(modified).astimezone(timezone.utc) if modified else None
        manifest[filename] = {
            "kind": kind, "url": url, "last_modified": modified,
            "source_updated": source_time.strftime("%Y-%m-%dT%H:%M:%SZ") if source_time else "",
            "bytes": target.stat().st_size,
            "checked": now, "status": "unchanged" if unchanged else "downloaded",
        }

    manifest_path.write_text(json.dumps(manifest, indent=1) + "\n")
    return of_season(manifest, year)


def of_season(manifest: dict, year: int | None = None) -> dict:
    """The manifest's entries for one season's files. The folder can hold several seasons."""
    year = year or config.SEASON_YEAR
    names = {name.format(year=year) for _, name in config.season_files(year).values()}
    return {filename: info for filename, info in manifest.items() if filename in names}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder to keep the files in")
    parser.add_argument("--force", action="store_true", help="download even when a file looks unchanged")
    kinds = sorted({**config.RELEASE_FILES, **config.NCAA_FILES})
    parser.add_argument("--only", nargs="+", choices=kinds, metavar="KIND",
                        help="look at these files only: " + ", ".join(kinds))
    parser.add_argument("--season", type=int, default=None, metavar="YEAR",
                        help="the season, by the year it ends in; the current one when left out")
    args = parser.parse_args()
    for filename, info in fetch(args.raw, year=args.season, force=args.force, only=args.only).items():
        print(f'{info["status"]:<10} {filename}  {info["bytes"]:,} bytes  source updated {info["last_modified"]}')


if __name__ == "__main__":
    main()
