#!/usr/bin/env python3
"""Write the menu, footer, tab icon and asset versions (?v=) from sitegen.py into the hand-edited pages.

  python3 tools/sync_shell.py            # write them
  python3 tools/sync_shell.py --check    # fail if any page is out of step

Generated pages come out right on their own, so on those this changes nothing.
Moved-page stubs have no menu and are skipped. Standard library only.
"""

from __future__ import annotations

import re
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from sitegen import ICON, SITE, VERSIONED, footer, nav, ver  # noqa: E402

CONTACT = {"index.html", "about/index.html"}

# Any link to a versioned file, at any depth, with or without an old ?v=.
VERSION_RX = re.compile(r'((?:href|src)=")((?:\.\./)*|/)('
                        + "|".join(map(re.escape, VERSIONED)) + r')(?:\?v=[0-9a-f]*)?"')


def shell(text: str, page: str) -> str:
    # 404.html is served at any depth, so its links have to be absolute.
    up = "/" if page == "404.html" else "../" * page.count("/")
    for pattern, new in (
        (r'<nav class="nav".*?</nav>', nav(up, page)),
        (r'<footer class="foot.*?</footer>', footer(up, contact=page in CONTACT)),
        (r'<link rel="icon" href="[^"]*">', f'<link rel="icon" href="{ICON}">'),
    ):
        text, n = re.subn(pattern, lambda _m, new=new: new, text, flags=re.S)
        if n != 1:
            raise SystemExit(f"  {page}: expected one match for {pattern}, found {n}")
    # Stylesheets, script and logos carry the hash of the current file.
    return VERSION_RX.sub(lambda m: f'{m[1]}{m[2]}{m[3]}{ver(m[3])}"', text)


def main() -> int:
    stale = []
    for path in sorted([SITE / "404.html", *SITE.glob("**/index.html")]):
        page = path.relative_to(SITE).as_posix()
        text = path.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in text:
            continue
        new = shell(text, page)
        if new != text:
            stale.append(page)
            if "--check" not in sys.argv:
                path.write_text(new, encoding="utf-8", newline="\n")
    word = "out of step" if "--check" in sys.argv else "updated"
    for page in stale:
        print(f"  {word}: {page}")
    if not stale:
        print("  every page matches sitegen.py")
    return 1 if stale and "--check" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
