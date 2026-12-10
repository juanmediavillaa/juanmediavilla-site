#!/usr/bin/env python3
"""Shared machinery for the generated pages, and the shell every page wears.

The menu, the footer and the tab icon are defined once, here. The generators
call head() and foot(); tools/sync_shell.py writes the same three into the pages
that are edited by hand, so a menu change is one edit and one command.

The book pages are one markdown file per book: front matter for the facts and a
small prose subset for the body. The parsers for both are below.

Standard library only.
"""

from __future__ import annotations

import hashlib
import html as _html
import pathlib
import re
import sys

# Done here rather than in each generator because all three import this module.
# A Windows console is cp1252 and cannot encode the em dash this file prints in
# its orphan warning; the encode raises, and since pages are written before the
# summary line, the run aborts having already applied part of its work. Force
# UTF-8 on the streams so a status line can never take down the job it reports.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):   # already wrapped, or not a real tty
        pass

SITE = pathlib.Path(__file__).resolve().parent.parent

# Files whose URLs carry ?v=<hash>. A changed file gets a new URL, so a browser
# can never pair an old cached stylesheet with a new page (or the reverse).
VERSIONED = ("style.css", "sections.css", "assets/ucl-logo.svg",
             "assets/leiden-logo.svg", "assets/tudelft-logo.svg", "assets/omina-mark.svg")


def ver(name: str) -> str:
    """The cache-busting query for a site file: first 8 hex digits of its SHA-256."""
    return "?v=" + hashlib.sha256((SITE / name).read_bytes()).hexdigest()[:8]

ICON = ("data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2064%2064'"
        "%3E%3Crect%20width='64'%20height='64'%20fill='%2334558B'/%3E%3Ctext%20x='32'%20y='43'%20"
        "font-family='Georgia,serif'%20font-size='31'%20fill='%23F8F6F1'%20text-anchor='middle'"
        "%3EJM%3C/text%3E%3C/svg%3E")

# The menu: five links, one line at every width. tools/audit.js checks the count
# and that they fit on one line, so a longer label fails there and not on a phone.
NAV = [
    ("index.html", "Home"),
    ("building/index.html", "Building"),
    ("reading/index.html", "Reading"),
    ("thinking/index.html", "Thinking"),
    ("about/index.html", "About"),
]
# Pages that live under a menu entry without being it.
PARENT = {
    "projects": "building/index.html", "research": "building/index.html",
    "reading": "reading/index.html", "thinking": "thinking/index.html",
    "cv": "about/index.html", "how-i-work": "about/index.html",
}
MORE = [
    ("cv/index.html", "CV"),
    ("research/index.html", "Research"),
    ("projects/index.html", "Case studies"),
    ("how-i-work/index.html", "How I work"),
    ("glossary/index.html", "Glossary"),
]
GITHUB = "https://github.com/juanmediavillaa"
LINKEDIN = "https://www.linkedin.com/in/juanmediavilla"
# The published address, entity-encoded. It stays encoded wherever it appears.
EMAIL = ("&#106;&#109;&#101;&#100;&#105;&#97;&#118;&#105;&#108;&#108;&#97;&#115;&#97;"
         "&#101;&#122;&#64;&#103;&#109;&#97;&#105;&#108;&#46;&#99;&#111;&#109;")

MOTIF = ('<svg class="motif" aria-hidden="true" focusable="false"><defs><pattern id="tile" width="24" '
         'height="24" patternUnits="userSpaceOnUse"><path d="M0 .5h24M12 0a12 12 0 0 0 12 12 12 12 0 0 '
         '0-12 12A12 12 0 0 0 0 12 12 12 0 0 0 12 0z" fill="none" stroke="currentColor" '
         'stroke-width=".8"/></pattern></defs><rect width="100%" height="24" fill="url(#tile)"/></svg>')


class ContentError(Exception):
    """A content file that cannot be trusted. Never guessed around."""


def esc(value: object) -> str:
    return _html.escape(str(value), quote=True)


# =============================================================== front matter

def parse_front_matter(text: str, where: str) -> tuple[dict, str]:
    """A deliberately small subset: scalars, [] and lists of flat mappings.

    Small enough to read in one sitting, strict enough that a typo is an error
    rather than a silently dropped field. There is no YAML library because this
    repository has no dependencies and is not about to acquire one.
    """
    if not text.startswith("---\n"):
        raise ContentError(f"{where}: missing opening --- front-matter fence")
    _, _, rest = text.partition("---\n")
    block, fence, body = rest.partition("\n---\n")
    if not fence:
        raise ContentError(f"{where}: missing closing --- front-matter fence")

    data: dict = {}
    key: str | None = None
    for lineno, raw in enumerate(block.split("\n"), start=2):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()

        if indent == 0:
            key, _, value = line.partition(":")
            key, value = key.strip(), value.strip()
            if not key:
                raise ContentError(f"{where}:{lineno}: line has no key")
            data[key] = [] if value in ("", "[]") else scalar(value)
            continue

        if key is None or not isinstance(data.get(key), list):
            raise ContentError(f"{where}:{lineno}: indented line under no list key")
        if line.startswith("- "):
            data[key].append({})
            line = line[2:].strip()
        if not data[key]:
            raise ContentError(f"{where}:{lineno}: list item must start with '- '")
        field, _, value = line.partition(":")
        data[key][-1][field.strip()] = scalar(value.strip())

    return data, body


def scalar(value: str) -> object:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    try:
        return int(value) if re.fullmatch(r"-?\d+", value) else float(value)
    except ValueError:
        return value


DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def date(value: object, where: str, field: str) -> str:
    if not isinstance(value, str) or not DATE.match(value):
        raise ContentError(f"{where}: {field} must be an ISO date, got {value!r}")
    return value


def slugify(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


# ============================================================ markdown subset

INLINE = [
    (re.compile(r"`([^`]+)`"), r"<code>\1</code>"),
    (re.compile(r"\[([^\]]+)\]\(([^)]+)\)"), r'<a href="\2">\1</a>'),
    (re.compile(r"\*\*([^*]+)\*\*"), r"<strong>\1</strong>"),
    (re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)"), r"<em>\1</em>"),
]


def inline(text: str) -> str:
    out = esc(text.strip())
    for pattern, repl in INLINE:
        out = pattern.sub(repl, out)
    return out


def blocks(md: str, indent: str = "        ") -> str:
    """Paragraphs, bullet lists and block quotes. That is the whole vocabulary.

    Anything richer belongs on a hand-written page. Keeping the subset this small
    means the generator can never emit markup nobody reviewed.
    """
    out: list[str] = []
    bullets: list[str] = []

    def flush() -> None:
        if bullets:
            out.append(f"{indent}<ul>")
            out.extend(f"{indent}  <li>{b}</li>" for b in bullets)
            out.append(f"{indent}</ul>")
            bullets.clear()

    for para in re.split(r"\n\s*\n", md.strip()):
        para = para.strip()
        if not para:
            continue
        if para.startswith("- "):
            # A bullet runs until the next "- ", so it may wrap over several
            # lines; the source is written to a readable measure.
            for line in para.split("\n"):
                line = line.strip()
                if line.startswith("- "):
                    bullets.append(line[2:].strip())
                elif bullets:
                    bullets[-1] += " " + line
                else:
                    raise ContentError(f"ragged bullet list near: {para[:48]!r}")
            bullets[:] = [inline(b) for b in bullets]
            flush()
        elif para.startswith("> "):
            flush()
            quote = " ".join(ln.strip().lstrip(">").strip() for ln in para.split("\n"))
            out.append(f'{indent}<blockquote class="pull">{inline(quote)}</blockquote>')
        else:
            flush()
            out.append(f"{indent}<p>{inline(' '.join(para.split()))}</p>")
    flush()
    return "\n".join(out)


# ===================================================================== shell

def nav(up: str, page: str) -> str:
    """The menu for `page`, a path like 'research/msc/index.html'."""
    parent = PARENT.get(page.split("/")[0], "")
    name = "Juan Mediavilla"
    rows = [f'    <span class="nav__name" aria-hidden="true">{name}</span>']
    for href, label in NAV:
        here = (' aria-current="page"' if href == page else
                ' aria-current="true"' if href == parent else "")
        rows.append(f'    <a href="{up}{href}"{here}>{label}</a>')
    return ('<nav class="nav" aria-label="Primary">\n  <div class="wrap">\n'
            + "\n".join(rows) + "\n  </div>\n</nav>")


def footer(up: str, *, contact: bool = False) -> str:
    """The footer. `contact` adds the email, for the home and About pages."""
    links = [f'<li><a href="{up}{href}">{label}</a></li>' for href, label in MORE]
    social = [f'<li><a href="{GITHUB}">GitHub</a></li>', f'<li><a href="{LINKEDIN}">LinkedIn</a></li>']
    if contact:
        top = ('    <h2>Contact</h2>\n    <div>\n      <ul class="contact">\n        '
               f'<li><a href="mailto:{EMAIL}">{EMAIL}</a></li>\n        '
               + "\n        ".join(social) + "\n      </ul>\n")
    else:
        top = '    <p class="label">Also here</p>\n    <div>\n'
        links += social
    return (f'<footer class="foot">\n  <div class="wrap">{MOTIF}</div>\n  <div class="wrap row">\n{top}'
            '      <ul class="quiet">\n        ' + "\n        ".join(links)
            + "\n      </ul>\n    </div>\n  </div>\n</footer>")


def head(title: str, description: str, page: str, *, noindex: bool = False) -> str:
    up = "../" * page.count("/")
    url = "https://juanmediavilla.com/" + page.removesuffix("index.html")
    robots = '\n<meta name="robots" content="noindex, nofollow">' if noindex else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">{robots}
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="https://juanmediavilla.com/assets/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://juanmediavilla.com/assets/og.png">
<link rel="stylesheet" href="{up}style.css{ver('style.css')}">
<link rel="stylesheet" href="{up}sections.css{ver('sections.css')}">
<link rel="icon" href="{ICON}">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

{nav(up, page)}

<main id="main">
"""


def foot(page: str) -> str:
    up = "../" * page.count("/")
    return f"""</main>

{footer(up)}
</body>
</html>
"""


def stub(page: str, target: str) -> str:
    """A page that has moved. GitHub Pages cannot redirect, so this does."""
    up = "../" * page.count("/")
    url = "https://juanmediavilla.com/" + target.removesuffix("index.html")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={up}{target}">
</head>
<body><p>This page has moved <a href="{up}{target}">here</a>.</p></body>
</html>
"""


# ==================================================================== writing

def emit(pages: dict[pathlib.Path, str], out_dir: pathlib.Path, check: bool, label: str) -> int:
    """Write the pages, or report which would change."""
    stale = []
    for path, text in pages.items():
        if path.exists() and path.read_text(encoding="utf-8") == text:
            continue
        stale.append(path.relative_to(SITE).as_posix())
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")

    known = {p.resolve() for p in pages}
    strays = [p.relative_to(SITE).as_posix() for p in out_dir.glob("*/index.html")
              if p.resolve() not in known]

    if check:
        for p in stale:
            print(f"  stale: {p}")
        for p in strays:
            print(f"  orphan: {p} (no content file builds it)")
        if not stale and not strays:
            print(f"  {len(pages)} {label} pages up to date")
        return 1 if (stale or strays) else 0

    for p in strays:
        print(f"  orphan: {p} — delete it or restore its content file")
    print(f"  wrote {len(stale)} of {len(pages)} {label} pages")
    return 1 if strays else 0
