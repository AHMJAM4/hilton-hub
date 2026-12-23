"""Put back the data files that a rebuild changed in time stamps only.

    python tools/keep_real_changes.py             # from the repo root, after a pipeline run
    python tools/keep_real_changes.py --dry-run   # list the files, restore nothing

A rebuild writes the time it ran into a handful of the files in site/data, so the same
games built twice differ in those stamps and in nothing else. Before the scheduled run
commits, this holds every changed file against the committed copy with the stamps left
out, and restores the committed copy when the rest is equal. A commit then holds only the
files whose numbers moved, and a morning without new games commits nothing.

status.json describes the run as a whole, so it is kept whenever any other file changed
and put back only when none did. Its dates then always describe the data beside it.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = "site/data"
STATUS = f"{DATA}/status.json"
# The keys a run fills with a time: its own clock (updated, fetched_at) or the day the feed
# last changed (source_updated, rostersUpdated). They sit at the top of a file or in its
# meta block, and nowhere else.
STAMPS = frozenset({"updated", "fetched_at", "source_updated", "rostersUpdated"})


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def names(output: bytes) -> list[str]:
    return [name for name in output.decode("utf-8").split("\0") if name]


def without_stamps(raw: bytes):
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        return data
    data = {key: value for key, value in data.items() if key not in STAMPS}
    if isinstance(data.get("meta"), dict):
        data["meta"] = {key: value for key, value in data["meta"].items() if key not in STAMPS}
    return data


def stamps_only(name: str) -> bool:
    """True when the file on disk equals the committed one once the stamps are left out."""
    path = ROOT / name
    if path.suffix != ".json" or not path.is_file():
        return False  # deleted, or not a file this can read: a real change
    try:
        return without_stamps(git("show", f"HEAD:{name}")) == without_stamps(path.read_bytes())
    except (ValueError, subprocess.CalledProcessError):
        return False


def sort(changed: list[str], new: list[str], same: set[str]) -> tuple[list[str], list[str]]:
    """Split the changed files into the ones to keep and the ones to put back."""
    real = [name for name in changed if name not in same] + new
    restore = [name for name in changed if name in same and (name != STATUS or not real)]
    keep = real + [name for name in changed if name in same and name not in restore]
    return keep, restore


def main() -> int:
    parser = argparse.ArgumentParser(description="Put back the data files that a rebuild changed in time stamps only.")
    parser.add_argument("--dry-run", action="store_true", help="list the files, restore nothing")
    args = parser.parse_args()

    changed = names(git("diff", "--name-only", "-z", "HEAD", "--", DATA))
    new = names(git("ls-files", "-z", "--others", "--exclude-standard", "--", DATA))
    keep, restore = sort(changed, new, {name for name in changed if stamps_only(name)})

    if restore and not args.dry_run:
        git("checkout", "HEAD", "--", *restore)
    verb = "would be put back" if args.dry_run else "put back"
    if not keep:
        print(f"No data file changed beyond its time stamps ({len(restore)} {verb}): nothing to commit.")
        return 0
    print(f"{len(keep)} data file{'' if len(keep) == 1 else 's'} to commit ({len(new)} new), "
          f"{len(restore)} changed in time stamps only and {verb}.")
    for name in keep[:20]:
        print("  keep", name)
    if len(keep) > 20:
        print(f"  and {len(keep) - 20} more")
    for name in restore:
        print("  same", name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
