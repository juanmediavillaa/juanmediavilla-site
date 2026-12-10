#!/usr/bin/env python3
"""Build /thinking from content/essays/*.md.

/thinking lists the essays (title, date, reading time, a one-line summary), and
nothing else but one line pointing to the book write-ups. Each essay gets its own
page at /thinking/<slug>/.

An essay uses its own plain ## headings (content/essays/_template.md shows the
shape). The build insists on only a few things: a title, a date, a Sources section
with at least one entry, and a Disclaimer section when the essay is on politics or
current events (`current_affairs: true`). Reading time is worked out from the
words. Files whose names start with "_" are never built, and `draft: true` keeps
an essay off the site.

Figures are SVG files in content/essays/<slug>/, placed from the front matter
(`figures:` with file, after = "top" or a section heading, para = after which
paragraph, caption, and optionally narrow = a second file shown on phones). They
are inlined, so they take the site's colours and type from sections.css. Every
essay ends with one reply line (an email link with the title as the subject)
above its Disclaimer.

The old /curious and /writing pages became /thinking, so this also writes the
small moved-page files that send old links here.

Standard library only. Run:

  python3 tools/build_thinking.py            # write the pages
  python3 tools/build_thinking.py --check    # fail if any output would change
"""

from __future__ import annotations

import argparse
import math
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from sitegen import (  # noqa: E402
    EMAIL, SITE, ContentError, blocks, emit, esc, foot, head, inline, parse_front_matter, stub,
)

ESSAYS = SITE / "content" / "essays"
OUT = SITE / "thinking"

SOURCES, DISCLAIMER = "Sources", "Disclaimer"
WORDS_PER_MINUTE = 220
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DATE = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?$")   # a day is optional: "2026-12" is a month

INTRO = ("A place where I think through questions properly: dig into the facts, look at them "
         "from several angles, and say what I think.")


def nice(value: str) -> str:
    y, m, d = DATE.match(value).groups()
    return (f"{int(d)} " if d else "") + f"{MONTHS[int(m) - 1]} {y}"


def truthy(value: object) -> bool:
    return str(value).strip().lower() == "true"


# ==================================================================== essays

def sources(md: str, where: str) -> list[dict]:
    """One bullet per source: 'what it is: https://…', or just 'what it is' for a book."""
    items: list[str] = []
    for line in md.split("\n"):
        line = line.strip()
        if line.startswith("- "):
            items.append(line[2:].strip())
        elif line and items:
            items[-1] += " " + line
        elif line:
            raise ContentError(f"{where}: Sources must be a bullet list")
    if not items:
        raise ContentError(f"{where}: Sources needs at least one entry")
    out = []
    for text in items:
        m = re.match(r"^(.*?):\s+(https?://\S+)$", text)
        if m:
            host = urllib.parse.urlsplit(m[2]).hostname or ""
            out.append({"text": m[1], "url": m[2], "host": host.removeprefix("www.")})
        else:
            out.append({"text": text, "url": "", "host": ""})
    return out


def load_essay(path: pathlib.Path) -> dict:
    where = path.relative_to(SITE).as_posix()
    front, body = parse_front_matter(path.read_text(encoding="utf-8"), where)
    for field in ("title", "date"):
        if not str(front.get(field, "")).strip():
            raise ContentError(f"{where}: missing required field {field}")
    when = str(front["date"]).strip()
    if not DATE.match(when):
        raise ContentError(f"{where}: date must be YYYY-MM or YYYY-MM-DD, got {when!r}")

    lead, sections = "", []
    for chunk in re.split(r"^(##\s+.*)$", body, flags=re.M):
        chunk = chunk.strip("\n")
        if re.match(r"##\s", chunk):
            sections.append({"title": chunk[2:].strip(), "md": ""})
        elif chunk.strip():
            if sections:
                sections[-1]["md"] = (sections[-1]["md"] + "\n\n" + chunk).strip()
            else:
                lead = chunk.strip()
    titles = [s["title"] for s in sections]
    if titles.count(SOURCES) != 1:
        raise ContentError(f"{where}: needs one ## {SOURCES} section")
    current = truthy(front.get("current_affairs", ""))
    if current and DISCLAIMER not in titles:
        raise ContentError(f"{where}: an essay on politics or current events needs a ## {DISCLAIMER} section")
    for s in sections:
        if not s["md"]:
            raise ContentError(f'{where}: section "{s["title"]}" is empty')

    src = sources(next(s["md"] for s in sections if s["title"] == SOURCES), where)
    figs = front.get("figures") or []
    if not isinstance(figs, list):
        raise ContentError(f"{where}: figures must be a list")
    names = [s["title"] for s in sections]
    for f in figs:
        for field in ("file", "after", "caption"):
            if not str(f.get(field, "")).strip():
                raise ContentError(f"{where}: a figure is missing {field}")
        for key in ("file", "narrow"):
            if f.get(key):
                svg = path.parent / path.stem / str(f[key])
                if not svg.is_file():
                    raise ContentError(f"{where}: figure file {svg.relative_to(SITE).as_posix()} not found")
                f[key + "_svg"] = svg.read_text(encoding="utf-8").strip()
        if f["after"] != "top" and f["after"] not in names:
            raise ContentError(f'{where}: figure after "{f["after"]}": no such section')
    prose = lead + " ".join(s["md"] for s in sections if s["title"] != SOURCES)
    return {
        "file": where,
        "slug": path.stem,
        "title": str(front["title"]).strip(),
        "summary": str(front.get("summary", "")).strip(),
        "date": when,
        "minutes": max(1, math.ceil(len(re.findall(r"\w+", prose)) / WORDS_PER_MINUTE)),
        "draft": truthy(front.get("draft", "")),
        "lead": lead,
        "sections": [s for s in sections if s["title"] not in (SOURCES, DISCLAIMER)],
        "disclaimer": next((s["md"] for s in sections if s["title"] == DISCLAIMER), ""),
        "sources": src,
        "figures": figs,
    }


def essay_row(e: dict) -> str:
    return f"""      <li>
        <span class="kind">{nice(e['date'])}<br>{e['minutes']} min read</span>
        <div>
          <h3><a href="{esc(e['slug'])}/index.html">{esc(e['title'])}</a></h3>
          <p>{esc(e['summary'])}</p>
        </div>
      </li>
"""


def body_md(md: str) -> str:
    """Paragraphs and lists from sitegen.blocks, plus ### subheadings."""
    out = []
    for i, part in enumerate(re.split(r"^###\s+(.*)$", md, flags=re.M)):
        if i % 2:
            out.append(f"        <h3>{inline(part)}</h3>")
        elif part.strip():
            out.append(blocks(part))
    return "\n".join(out)


def figure(f: dict) -> str:
    name = str(f["file"]).removesuffix(".svg")
    art = f["file_svg"] + (f["narrow_svg"] if f.get("narrow_svg") else "")
    return (f'      <figure class="essay-fig essay-fig--{esc(name)}">\n        {art}\n'
            f'        <figcaption>{inline(str(f["caption"]))}</figcaption>\n      </figure>\n')


def with_figures(md: str, figs: list[dict]) -> str:
    """Section text with figures dropped in after the paragraph each one names."""
    paras = [p for p in re.split(r"\n\s*\n", md.strip()) if p.strip()]
    out, at = [], {}
    for f in figs:
        n = int(f.get("para", len(paras)))
        if not 0 <= n <= len(paras):
            raise ContentError(f'figure {f["file"]}: para {n} is past the end of "{f["after"]}"')
        at.setdefault(n, []).append(f)
    for i in range(len(paras) + 1):
        out += [figure(f) for f in at.get(i, [])]
        if i < len(paras):
            out.append(body_md(paras[i]) + "\n")
    return "".join(out)


def build_essay(e: dict) -> str:
    page = f"thinking/{e['slug']}/index.html"
    doc = [head(f"{e['title']} — Juan Mediavilla", e["summary"] or e["title"], page)]
    standfirst = f'\n    <p class="standfirst">{inline(e["summary"])}</p>' if e["summary"] else ""
    doc.append(f"""
<header class="head">
  <div class="wrap">
    <p class="eyebrow"><a href="../index.html">Thinking</a></p>
    <h1>{esc(e['title'])}</h1>
    <p class="meta">{nice(e['date'])} · {e['minutes']} min read</p>{standfirst}
  </div>
</header>

<article class="essay">
  <div class="wrap">
    <div class="essay__body">
""")
    figs = e["figures"]
    doc += [figure(f) for f in figs if f["after"] == "top"]
    if e["lead"]:
        doc.append(blocks(e["lead"]) + "\n")
    for s in e["sections"]:
        mine = [f for f in figs if f["after"] == s["title"]]
        doc.append(f"        <h2>{inline(s['title'])}</h2>\n"
                   + (with_figures(s["md"], mine) if mine else body_md(s["md"]) + "\n"))
    subject = urllib.parse.quote(e["title"])
    doc.append(f'      <p class="essay__reply">Disagree, or want to talk it through? '
               f'<a href="mailto:{EMAIL}?subject={subject}">Write to me</a>.</p>\n')
    if e["disclaimer"]:
        doc.append(f"""      <aside class="essay__disclaimer" aria-labelledby="disclaimer">
        <h2 id="disclaimer">{DISCLAIMER}</h2>
{blocks(e['disclaimer'])}
      </aside>
""")
    rows = []
    for s in e["sources"]:
        text = inline(s["text"])
        if s["url"]:
            text = (f'<a href="{esc(s["url"])}">{text}</a>'
                    f' <span class="essay__host">{esc(s["host"])}</span>')
        rows.append(f"          <li>{text}</li>")
    doc.append(f"""      <section class="essay__sources" aria-labelledby="sources">
        <h2 id="sources">{SOURCES}</h2>
        <ol>
{chr(10).join(rows)}
        </ol>
      </section>
    </div>
  </div>
</article>
""")
    doc.append(foot(page))
    return "".join(doc)


# ==================================================================== /thinking

def build_index(essays: list[dict]) -> str:
    listing = (f"""    <ul class="ledger">
{"".join(essay_row(e) for e in essays)}    </ul>
""" if essays else '    <p class="thinking__soon">First essay coming soon</p>\n')
    essays_html = f"""
<section class="sec">
  <div class="wrap"><div class="row">
    <h2>Essays</h2>
    <div>
{listing}    </div>
  </div></div>
</section>
"""
    books = """
<section class="sec">
  <div class="wrap"><div class="row">
    <h2>Books</h2>
    <p>My book write-ups are on the <a href="../reading/index.html">Reading</a> page.</p>
  </div></div>
</section>
"""
    return (head("Thinking — Juan Mediavilla", INTRO, "thinking/index.html")
            + f"""
<header class="head">
  <div class="wrap">
    <h1>Thinking</h1>
    <p class="standfirst">{esc(INTRO)}</p>
  </div>
</header>
"""
            + essays_html + books
            + foot("thinking/index.html"))


# ==================================================================== runner

def render_all() -> dict[pathlib.Path, str]:
    essays = [load_essay(p) for p in sorted(ESSAYS.glob("*.md")) if not p.name.startswith("_")]
    # The template is checked on every build too, so it can never drift from the rules.
    load_essay(ESSAYS / "_template.md")
    essays = sorted((e for e in essays if not e["draft"]), key=lambda e: e["date"], reverse=True)

    pages = {OUT / "index.html": build_index(essays)}
    for e in essays:
        pages[OUT / e["slug"] / "index.html"] = build_essay(e)
    for old in ("curious", "writing"):
        pages[SITE / old / "index.html"] = stub(f"{old}/index.html", "thinking/index.html")
    return pages


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="fail if any generated page would change")
    args = ap.parse_args()
    try:
        pages = render_all()
    except ContentError as exc:
        print(f"  content error: {exc}", file=sys.stderr)
        return 2
    return emit(pages, OUT, args.check, "thinking")


if __name__ == "__main__":
    sys.exit(main())
