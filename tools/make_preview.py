#!/usr/bin/env python3
"""Make single-file copies of site pages that open with a double click.

A page on the site loads its styles, scripts and data from the folders beside
it, so it only works when the ``site`` folder is served by a web server. This
tool writes one self-contained ``.html`` file per page: the local styles and
scripts are pasted in and the files under ``site/data`` are embedded, so the
copy opens straight from a folder or an email attachment.

Fonts, Chart.js and player photos are still loaded from the internet, exactly
as on the site, so the copy needs a connection to look right.

    python tools/make_preview.py inseason.html index.html --out preview

Each copy embeds the files under ``site/data`` that its page names, so a copy
of the team page carries every team's file and a copy of the shot chart page
does not carry the league's game log. A copy of the portal board or the compare
page carries the staff's own columns when their file is there. Do not send a copy
to anyone who should not see what those files hold.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

SEASON_SUFFIX = re.compile(r"_\d{4}-\d{2}$")

# Friendlier file names for the pages people are most likely to pass around.
OUTPUT_NAMES = {
    "index.html": "hilton-hub-offseason-board.html",
    "inseason.html": "hilton-hub-inseason.html",
    "shotcharts.html": "hilton-hub-shot-charts.html",
    "portal.html": "hilton-hub-portal-board.html",
    "compare.html": "hilton-hub-compare.html",
}

STYLESHEET = re.compile(r"<link\b[^>]*>", re.I)
SCRIPT_SRC = re.compile(r"<script\b([^>]*?)\bsrc=([\"'])(.*?)\2([^>]*)>\s*</script>", re.I | re.S)
ATTR = r"\b{name}=([\"'])(.*?)\1"
REMOTE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)

# Runs before the page's own scripts. Requests for data/<name>.json and
# data/<folder>/<name>.json are answered from the embedded copies. A link to a
# page that has a copy in the same preview is pointed at that copy, and a link
# to a page that has none is stopped with a short notice in place of a browser
# error.
SHIM = r"""
(function () {
  var files = {};
  document.querySelectorAll('script[data-preview-file]').forEach(function (el) {
    files[el.getAttribute('data-preview-file')] = el;
  });
  var pages = __PAGES__;
  var copies = {};
  Object.keys(pages).forEach(function (page) { copies[pages[page].toLowerCase()] = true; });
  var realFetch = window.fetch ? window.fetch.bind(window) : null;
  function isLocal(url) {
    if (!/^[a-z][a-z0-9+.-]*:/i.test(url) && url.slice(0, 2) !== '//') return true;
    if (url.slice(0, 5).toLowerCase() === 'file:') return true;
    return location.origin !== 'null' && url.indexOf(location.origin + '/') === 0;
  }
  window.fetch = function (input, init) {
    var url = typeof input === 'string' ? input : (input && input.url) || String(input);
    var m = /(?:^|\/)data\/((?:[^\/?#]+\/)?[^\/?#]+\.json)(?:[?#].*)?$/.exec(url);
    if (m && isLocal(url)) {
      var el = files[m[1]];
      if (!el) return Promise.resolve(new Response('', { status: 404, statusText: 'Not Found' }));
      return Promise.resolve(new Response(el.textContent, {
        status: 200, headers: { 'Content-Type': 'application/json' }
      }));
    }
    if (!realFetch) return Promise.reject(new TypeError('fetch is not available'));
    return realFetch(input, init);
  };

  function notice(text) {
    var box = document.getElementById('previewNotice');
    if (!box) {
      box = document.createElement('div');
      box.id = 'previewNotice';
      box.setAttribute('role', 'status');
      box.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:99999;max-width:300px;' +
        'padding:10px 14px;background:#1F3A5F;color:#fff;font:13px/1.4 Arial,sans-serif;' +
        'border-radius:6px;box-shadow:0 4px 14px rgba(0,0,0,.35);';
      document.body.appendChild(box);
    }
    box.textContent = text;
    box.style.display = 'block';
    clearTimeout(notice.timer);
    notice.timer = setTimeout(function () { box.style.display = 'none'; }, 4000);
  }
  document.addEventListener('click', function (event) {
    var link = event.target && event.target.closest ? event.target.closest('a[href]') : null;
    if (!link) return;
    var href = link.getAttribute('href') || '';
    if (!isLocal(href)) return;
    var m = /^(?:\.\/)?([^\/?#]+\.html)([?#].*)?$/i.exec(href);
    if (!m) return;
    var name = m[1].toLowerCase();
    if (copies[name]) return;                    // already points at a copy
    var target = pages[name];
    if (target) {
      // Point the link at the copy and let the click go on. A page that handles a link
      // itself (a board row that opens a card) still gets the click, and the browser
      // follows every other one to the copy.
      link.setAttribute('href', target + (m[2] || ''));
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    notice('That page is not part of this preview file. It opens on the full site.');
  }, true);
})();
"""


def local_file(url: str) -> Path | None:
    """The file under ``site`` that a relative address names, if there is one."""
    if not url or REMOTE.match(url) or url.startswith("#"):
        return None
    path = (SITE / re.split(r"[?#]", url, maxsplit=1)[0]).resolve()
    if SITE.resolve() not in path.parents or not path.is_file():
        return None
    return path


def attribute(tag: str, name: str) -> str | None:
    found = re.search(ATTR.format(name=name), tag, re.I | re.S)
    return found.group(2) if found else None


def inline_styles(html: str) -> str:
    def swap(match: re.Match) -> str:
        tag = match.group(0)
        rel = (attribute(tag, "rel") or "").lower()
        href = attribute(tag, "href") or ""
        path = local_file(href)
        if path is None:
            return tag
        if "icon" in rel.split():
            # The tab icon is a file beside the page, so carry it inside the copy.
            kind = "image/png" if path.suffix.lower() == ".png" else "image/x-icon"
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            return tag.replace(href, f"data:{kind};base64,{encoded}")
        if rel != "stylesheet":
            return tag
        css = path.read_text(encoding="utf-8").replace("</style", "<\\/style")
        return f"<style>\n/* {path.relative_to(SITE).as_posix()} */\n{css}\n</style>"

    return STYLESHEET.sub(swap, html)


def inline_scripts(html: str) -> str:
    def swap(match: re.Match) -> str:
        path = local_file(match.group(3))
        if path is None:
            return match.group(0)
        code = path.read_text(encoding="utf-8")
        if "<!--" in code:
            raise SystemExit(f"{path.name} contains '<!--', which cannot be pasted into a page safely")
        code = re.sub(r"</script", r"<\\/script", code, flags=re.I)
        other = (match.group(1) + match.group(4)).strip()
        return f"<script{' ' + other if other else ''}>\n// {path.relative_to(SITE).as_posix()}\n{code}\n</script>"

    return SCRIPT_SRC.sub(swap, html)


def stem(name: str) -> str:
    """A data file's or folder's name without its extension and season: team_data_2026-27.json -> team_data."""
    return SEASON_SUFFIX.sub("", name.removesuffix(".json"))


def data_blocks(html: str) -> str:
    """The data files the page names, as inert script blocks keyed by their path under ``site/data``.

    A page builds most file names from a season (``'data/team_stats_' + season +
    '.json'``), so a file is wanted when its name without the season appears
    anywhere in the page or its scripts. A folder of files (one per team) is
    judged by the folder's name and embedded whole.
    """
    data = SITE / "data"
    wanted = [path for path in sorted(data.glob("*.json")) if stem(path.name) in html]
    for folder in sorted(path for path in data.iterdir() if path.is_dir()):
        if stem(folder.name) in html:
            wanted.extend(sorted(folder.glob("*.json")))
    blocks = []
    for path in wanted:
        text = path.read_text(encoding="utf-8")
        json.loads(text)  # stop here if a data file is not valid JSON
        # "<" only occurs inside JSON strings, where \u003c means the same.
        text = text.replace("<", "\\u003c")
        key = path.relative_to(data).as_posix()
        blocks.append(f'<script type="application/json" data-preview-file="{key}">{text}</script>')
    return "\n".join(blocks)


def build(page: str, names: dict[str, str]) -> str:
    source = SITE / page
    if not source.is_file():
        raise SystemExit(f"No such page: site/{page}")
    html = source.read_text(encoding="utf-8")
    html = inline_scripts(inline_styles(html))
    shim = SHIM.replace("__PAGES__", json.dumps(names))
    head = re.search(r"<head\b[^>]*>", html, re.I)
    if not head:
        raise SystemExit(f"site/{page} has no <head>")
    # A browser only looks for the character set in the first 1,024 bytes, and the data
    # goes in ahead of the page's own declaration, so state it again before anything else.
    insert = (f'\n<meta charset="utf-8">\n<!-- Single-file preview of site/{page}, made by tools/make_preview.py -->\n'
              f"{data_blocks(html)}\n<script>{shim}</script>\n")
    return html[: head.end()] + insert + html[head.end():]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("pages", nargs="+", help="page files under site/, for example inseason.html")
    parser.add_argument("--out", type=Path, default=ROOT / "preview", help="folder for the copies")
    args = parser.parse_args()

    names = {page.lower(): OUTPUT_NAMES.get(page, f"hilton-hub-{page}") for page in args.pages}
    args.out.mkdir(parents=True, exist_ok=True)
    for page in args.pages:
        target = args.out / names[page.lower()]
        target.write_text(build(page, names), encoding="utf-8")
        print(f"{target}  {target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
