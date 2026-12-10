#!/usr/bin/env python3
"""Build /reading from content/books/*.md.

One file per book. The front matter is the shelf (title, author, the year I read
it, the verdict) and the body, when there is one, is the write-up. Books with no
body are still listed: most of what I read never got written up. (The old /writing
list of write-ups is now part of /thinking, built by tools/build_thinking.py.)

The verdict scale is loved / good / fine / dropped, and it measures enjoyment.

The same pages used to live under /notes, so this also writes the small moved-page
files that send old links to the new addresses.

Standard library only. Run:

  python3 tools/build_books.py            # write the pages
  python3 tools/build_books.py --check    # fail if any output would change
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from sitegen import (  # noqa: E402
    SITE, ContentError, blocks, emit, esc, foot, head, parse_front_matter, slugify, stub,
)

CONTENT = SITE / "content" / "books"
OUT = SITE / "reading"

VERDICTS = ["loved", "good", "fine", "dropped"]


def load_book(path: pathlib.Path) -> dict:
    where = path.relative_to(SITE).as_posix()
    front, body = parse_front_matter(path.read_text(encoding="utf-8"), where)

    # A book on the shelf carries a year and a verdict. One that is bought but
    # unread carries neither, because there is nothing yet to record.
    # read | reading | unread. The middle one is a fact worth stating: it is
    # neither a verdict nor a queue position.
    status = str(front.get("status", "read")).strip().lower()
    if status not in ("read", "reading", "unread"):
        raise ContentError(f"{where}: status must be read, reading or unread")

    required = ("title", "author") + (("read", "verdict") if status == "read" else ())
    for field in required:
        if field not in front:
            raise ContentError(f"{where}: missing required field {field}")

    verdict = str(front.get("verdict", "")).strip().lower()
    if status == "read" and verdict not in VERDICTS:
        raise ContentError(f"{where}: verdict must be one of {', '.join(VERDICTS)}")
    if status != "read" and (front.get("verdict") or front.get("read")):
        raise ContentError(f"{where}: a book not yet finished carries no verdict and no year")

    sections = parse_body(body, where)
    # The filename is authoritative, so content/books/x.md, books/x/ and
    # assets/covers/x.jpg always line up. Deriving it from the title instead
    # silently detached five covers from their books.
    slug = str(front.get("slug") or path.stem or slugify(front["title"]))
    cover = SITE / "assets" / "covers" / f"{slug}.jpg"
    return {
        "cover": f"{slug}.jpg" if cover.exists() else None,
        "file": where,
        "title": str(front["title"]).strip(),
        "author": str(front["author"]).strip(),
        "status": status,
        "read": str(front.get("read", "")).strip(),   # a year, or a span, as recorded
        # `or` would discard a falsy-but-valid key such as 0, silently
        # falling back to the display string and misordering the shelf.
        "sort": str(front["sortKey"] if "sortKey" in front
                    else front.get("read", "")).strip(),
        "verdict": verdict,
        "shelf": str(front.get("shelf", "")).strip(),
        "summary": str(front.get("summary", "")).strip(),
        "slug": slug,
        "sections": sections,
        "written": bool(sections),
    }


def parse_body(body: str, where: str) -> list[dict]:
    """`##` sections, free wording. No book needs more structure than that."""
    sections: list[dict] = []
    for chunk in re.split(r"^(##\s+.*)$", body, flags=re.M):
        chunk = chunk.strip("\n")
        if chunk.startswith("## "):
            sections.append({"title": chunk[3:].strip(), "md": ""})
        elif chunk.strip():
            if not sections:
                raise ContentError(f"{where}: prose before the first ## heading")
            sections[-1]["md"] = (sections[-1]["md"] + "\n\n" + chunk).strip()
    return sections


# ===================================================================== shelf

def item(b: dict) -> str:
    """One book on the shelf. A link only when there is something to link to."""
    if b["status"] == "read":
        label = b["verdict"] + (f', {b["read"]}' if b["read"] != "\u2014" else "")
    else:
        label = ""   # the section it sits in says whether it is being read
    cover = (f'<img src="../assets/covers/{b["cover"]}" alt="" width="200" height="300" '
             'loading="lazy" decoding="async">' if b["cover"] else "")
    title = f'<h3 class="work-title">{esc(b["title"])}</h3>'
    inner = f'{cover}<p class="shelf__v">{esc(label)}</p>{title}' if label else f'{cover}{title}'
    if b["written"]:
        inner = f'<a href="{esc(b["slug"])}/index.html">{inner}</a>'
    inner += f'<p class="shelf__by">{esc(b["author"])}</p>'
    if b["summary"] and not b["written"]:
        inner += f'<p class="shelf__s">{esc(b["summary"])}</p>'
    return f"        <li>{inner}</li>\n"


def section(label: str, books: list[dict]) -> str:
    if not books:
        return ""
    return f"""
<section class="sec">
  <div class="wrap"><div class="row">
    <h2>{label}</h2>
    <ul class="shelf">
{"".join(item(b) for b in books)}    </ul>
  </div></div>
</section>
"""


def build_index(books: list[dict]) -> str:
    by = {s: [b for b in books if b["status"] == s] for s in ("reading", "read", "unread")}
    for s in ("reading", "unread"):
        by[s].sort(key=lambda b: b["title"])
    written = [b for b in by["read"] if b["written"]]
    rest = [b for b in by["read"] if not b["written"]]
    return (head("Reading \u2014 Juan Mediavilla",
                 "What I have read, with a verdict beside each.", "reading/index.html")
            + """
<header class="head">
  <div class="wrap">
    <h1>What I have read</h1>
    <p class="standfirst">A log of what I have read, with a verdict beside each: loved, good, fine or dropped.</p>
  </div>
</header>
"""
            + section("Reading now", by["reading"])
            + section("Written up", written)
            + section("The rest of<br>the shelf", rest)
            + section("Bought, not<br>yet read", by["unread"])
            + foot("reading/index.html"))


# ================================================================= book page

def build_book(b: dict, prev: dict | None, nxt: dict | None) -> str:
    page = f'reading/{b["slug"]}/index.html'
    cover = (f'\n    <img class="book__cover" src="../../assets/covers/{b["cover"]}" '
             f'alt="Cover of {esc(b["title"])}" width="200" height="300">' if b["cover"] else "")
    doc = [head(f'{b["title"]} \u2014 Juan Mediavilla',
                b["summary"] or f'{b["title"]} by {b["author"]}', page)]
    doc.append(f"""
<header class="head">
  <div class="wrap">
    <p class="eyebrow"><a href="../index.html">Reading</a></p>
    <h1 class="work-title">{esc(b['title'])}</h1>
    <p class="meta">{esc(b['author'])}<br>{esc(b['shelf'] or 'Read ' + b['read'])}, {b['verdict']}</p>
    <p class="standfirst">{esc(b['summary'])}</p>{cover}
  </div>
</header>

<section class="section">
  <div class="wrap">
    <div class="rail">
      <div class="rail__label"><p class="eyebrow">Write-up</p></div>
      <div class="rail__body">
""")
    for s in b["sections"]:
        doc.append(f"        <h2>{esc(s['title'])}</h2>\n{blocks(s['md'])}\n")
    doc.append("""      </div>
    </div>
  </div>
</section>

<div class="wrap"><nav class="pager" aria-label="Book write-ups">
""")
    for label, other in (("Previous", prev), ("Next", nxt)):
        doc.append(f'  <p><span>{label}</span><a class="work-title" href="../{esc(other["slug"])}/index.html">'
                   f'{esc(other["title"])}</a></p>\n' if other else "  <p></p>\n")
    doc.append("</nav></div>\n")
    doc.append(foot(page))
    return "".join(doc)


# ==================================================================== runner

def render_all() -> dict[pathlib.Path, str]:
    files = sorted(CONTENT.glob("*.md"))
    if not files:
        raise ContentError(f"no book files in {CONTENT}")
    books = [load_book(p) for p in files]

    seen: dict[str, str] = {}
    for b in books:
        if b["slug"] in seen:
            raise ContentError(f'{b["file"]}: slug {b["slug"]} already used by {seen[b["slug"]]}')
        seen[b["slug"]] = b["file"]

    # Most recent first. `sortKey` exists because several of these are remembered
    # as "~2021-22" rather than as a date, and a made-up date would read as a
    # precision the record does not have.
    books.sort(key=lambda b: (b["sort"], b["title"]), reverse=True)

    pages = {OUT / "index.html": build_index(books)}
    written = [b for b in books if b["written"]]
    for i, b in enumerate(written):
        pages[OUT / b["slug"] / "index.html"] = build_book(
            b, written[i - 1] if i else None,
            written[i + 1] if i + 1 < len(written) else None)
        pages[SITE / "notes" / "books" / b["slug"] / "index.html"] = stub(
            f'notes/books/{b["slug"]}/index.html', f'reading/{b["slug"]}/index.html')
    pages[SITE / "notes" / "index.html"] = stub("notes/index.html", "thinking/index.html")
    pages[SITE / "notes" / "books" / "index.html"] = stub("notes/books/index.html", "reading/index.html")
    return pages


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="fail if any generated page would change")
    args = ap.parse_args()
    try:
        pages = render_all()
    except ContentError as exc:
        print(f"  content error: {exc}", file=sys.stderr)
        return 2
    return emit(pages, OUT, args.check, "books")


if __name__ == "__main__":
    sys.exit(main())
