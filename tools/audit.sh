#!/usr/bin/env bash
# Every check for this site, in one command:  bash tools/audit.sh
#
# Starts a headless Chrome, runs the browser-measured audits (layout at four
# widths, computed contrast (the site is light-only), structure with scripting on
# and off),
# then the generator idempotence checks and the prohibited-content sweeps.
# Non-zero exit means something failed. See MAINTENANCE.md.
set -uo pipefail
cd "$(dirname "$0")/.."
SITE="$(pwd)"
FAIL=0
note() { printf '\n\033[1m%s\033[0m\n' "$1"; }

# Flush WSL's writes before a Windows-side Chrome reads them over /mnt/c. Without
# this the browser audits can measure the PREVIOUS version of a page that a
# generator has just rewritten — which is the one failure mode worse than a red
# audit, because it is green on content that is not what will ship. Observed: the
# chart-overlap check reported five collisions that had already been fixed on disk.
sync 2>/dev/null || true

CHROME="${CHROME:-/mnt/c/Program Files/Google/Chrome/Application/chrome.exe}"
PROFILE="$(mktemp -d)"
if [ -x "$CHROME" ]; then
  WINPROF=$(wslpath -w "$PROFILE" 2>/dev/null || echo "$PROFILE")
  "$CHROME" --headless=new --disable-gpu --remote-debugging-port=9222 \
    --remote-allow-origins='*' --user-data-dir="$WINPROF" about:blank >/dev/null 2>&1 &
  CHROME_PID=$!
  for _ in $(seq 1 20); do
    curl -s --max-time 1 http://127.0.0.1:9222/json/version >/dev/null && break
    sleep 0.5
  done
  WIN=$(wslpath -w "$SITE" 2>/dev/null | sed 's|\\|/|g' || echo "$SITE")
  note "browser-measured audits"
  node tools/audit.js "$WIN" || FAIL=1
  kill "$CHROME_PID" 2>/dev/null
else
  echo "!! Chrome not found at $CHROME — set CHROME=/path/to/chrome. Browser audits SKIPPED."
  FAIL=1
fi
rm -rf "$PROFILE"

note "generators are idempotent"
python3 tools/make_figures.py --check   || FAIL=1
python3 tools/make_diagrams.py --check  || FAIL=1
python3 tools/build_glossary.py --check || FAIL=1
python3 tools/build_books.py --check    || FAIL=1
python3 tools/build_thinking.py --check || FAIL=1

note "no external subresources"
# rel=canonical/alternate/me name a URL for crawlers and are never fetched, so
# they are exempt. Anything the browser actually requests is not.
if grep -rnoE '<(link|script|img|iframe)[^>]*(src|href)="(https?:)?//[^"]*"' --include='*.html' . \
     | grep -vE 'rel="(canonical|alternate|me|author)"'; then
  FAIL=1; else echo "  none"; fi

note "no infrastructure, secrets, identifiers or student data"
# Base64 payloads are blanked before the scan. These patterns look for a leak in
# READABLE TEXT — a wallet address, a key, a hostname — and an encoded image is
# none of those: it is opaque bytes in which "0x" followed by six hex characters
# turns up by chance in roughly every kilobyte. Scanning it can only ever produce
# a false positive, and a check that cries wolf on every attachment gets muted,
# which is how a real match would get waved through. The patterns themselves are
# unchanged, and three positive controls assert as much before the scan runs.
python3 - <<'PY' || FAIL=1
import pathlib, re, sys

PATTERNS = re.compile(
    r'0x[0-9a-f]{6,}|s3565122|ssh://|[0-9]{1,3}(\.[0-9]{1,3}){3}'
    r'|api[_-]?key|bearer |secret[_-]?key|access[_-]?token', re.I)
# No \s in the payload class: the scan is line-by-line, so a data URI never
# spans a newline here, and allowing whitespace let the match run past the URI
# and swallow the readable text after it — which the controls below caught.
DATAURI = re.compile(r'data:[a-z/+.-]+;base64,[A-Za-z0-9+/=]+')
SUFFIXES = {'.html', '.css', '.csv', '.py', '.yml'}

def scan(text):
    return PATTERNS.search(DATAURI.sub('', text))

# Positive control: the check must still fire on a readable wallet address.
assert scan('taker 0xdeadbeef12'), "wallet pattern stopped matching"
assert scan('data:image/png;base64,AAAA and 0xdeadbeef12'), "text beside a data URI must still scan"
assert not scan('data:image/png;base64,QQQQ0xdeadbeef12QQQQ'), "base64 payload should be skipped"

bad = 0
for f in sorted(pathlib.Path('.').rglob('*')):
    if '.git' in f.parts or f.suffix not in SUFFIXES or not f.is_file(): continue
    for n, line in enumerate(f.read_text(encoding='utf-8', errors='replace').split('\n'), 1):
        m = scan(line)
        if m:
            print(f"  {f.as_posix()}:{n}: {m.group(0)}"); bad += 1
print("  none" if not bad else f"  {bad} match(es)")
sys.exit(1 if bad else 0)
PY

note "every internal link resolves"
# Pages moved when projects and the theses each became their own page. A link
# that still points at the old location is invisible until someone clicks it,
# so it gets a checker rather than a proofread.
python3 - <<'PY' || FAIL=1
import pathlib, re, sys
bad = 0
for f in sorted(pathlib.Path('.').glob('**/*.html')):
    if str(f) == '404.html': continue          # served at any depth; absolute by necessity
    text = f.read_text()
    ids = set(re.findall(r'\sid="([^"]+)"', text))
    # src as well as href: a broken image resolves to nothing, is not an
    # off-origin request, and is skipped by the budget check, so it was
    # invisible to every other sweep here.
    for href in re.findall(r'(?:href|src)="([^"]+)"', text):
        if re.match(r'^(https?:|mailto:|data:|#$)', href): continue
        target, _, frag = href.partition('#')
        target = target.partition('?')[0]       # ?v= cache-busting query
        if not target:
            if frag and frag not in ids:
                print(f"  {f}: dead anchor #{frag}"); bad += 1
            continue
        dest = (f.parent / target).resolve()
        if not dest.exists():
            print(f"  {f}: missing {href}"); bad += 1
        elif frag and dest.suffix == '.html' and frag not in set(
                re.findall(r'\sid="([^"]+)"', dest.read_text())):
            print(f"  {f}: {target} has no #{frag}"); bad += 1
print("  none" if not bad else f"  {bad} broken")
sys.exit(1 if bad else 0)
PY

note "every menu, footer and icon matches tools/sitegen.py"
python3 tools/sync_shell.py --check || FAIL=1

note "no prose that expires (books)"
# A page saying "right now" or "last quarter" is true the day it is written and
# silently false later; nothing else here can detect that, because the sentence
# stays grammatical and the figures stay put. Name the period instead — "in Q2
# 2026" is still correct in five years. Quoted speech is exempt: altering words
# inside quotation marks to tidy the prose would be a misquote.
python3 - <<'PY' || FAIL=1
import pathlib, re, sys

EXPIRING = re.compile(
    r"\b(right now|currently|so far|thus far|at the moment|these days|for now|"
    r"nowadays|as things stand|to date|last quarter|this quarter|next quarter|"
    r"the previous quarter|the most recent quarter|the latest quarter|"
    r"this year|last year|newest|most recently|have not owned|has not happened yet|"
    r"not yet|no longer)\b", re.I)

QUOTED = re.compile(r"[\u201c\"][^\u201d\"]*[\u201d\"]")

bad = 0
for f in sorted(pathlib.Path("content").glob("*/*.md")):
    # Essays are dated pieces: each carries its date, and its disclaimer says the
    # date the facts are as of, so "this year" in an essay is anchored, not expiring.
    if f.parent.name == "essays":
        continue
    for n, line in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
        # Dated ledger entries are anchored by their own date, not by when read.
        if line.lstrip().startswith("- **20"):
            continue
        for m in EXPIRING.finditer(QUOTED.sub(lambda q: " " * len(q.group(0)), line)):
            bad += 1
            print(f"  {f.as_posix()}:{n}  \"{m.group(0)}\"  {line.strip()[:78]}")
if bad:
    print(f"  {bad} phrase(s) that will expire — name the period instead")
    sys.exit(1)
print("  none")
PY

note "no superseded figures"
# Figures replaced by the final sources. CONTENT-RULES.md 3: current claims only.
if grep -rnoE '(\+?665 nats|17,349|0\.939|0\.0585|236 GB|118 GB|800 GB|7 of 7)' --include='*.html' .; then
  FAIL=1; else echo "  none"; fi

note "no disclaimers or correction histories"
# CONTENT-RULES.md 3: current, true, sourced claims only; no personal weaknesses
# and no correction histories. The study working files are verbatim and exempt.
# An essay's Disclaimer section (<aside class="essay__disclaimer">) is exempt by
# design: it is the one place a page says it may be wrong and asks to be told,
# e.g. "If I've got something wrong, tell me and I'll fix it". The whole aside is
# dropped, so every line in it is covered, including the note on how AI was used
# ("I used AI as a research assistant and a sparring partner ..."). Everywhere else
# the check still applies, including the rest of every essay.
python3 - <<'PY' || FAIL=1
import re, html, pathlib, sys
BAD = re.compile(r"acknowledged gap|not claimed as|retract|withdr[ae]wn?\b|corrected downward|"
                 r"overstated|should be honest|an earlier version of (the|this) (table|page|site)|"
                 r"previously (said|claimed)|caught it after", re.I)
bad = 0
for f in sorted(pathlib.Path('.').glob('**/index.html')):
    if 'pre-registration' in str(f) or str(f).startswith(('preview', 'docs')): continue
    t = f.read_text()
    if '<main' not in t: continue
    b = re.sub(r'<(script|style|svg)[\s\S]*?</\1>', '', t.split('<main', 1)[1].split('</main>')[0])
    b = re.sub(r'<aside class="essay__disclaimer"[\s\S]*?</aside>', '', b)
    text = html.unescape(re.sub(r'<[^>]+>', ' ', b))
    text = text.replace("If I've got something wrong, tell me and I'll fix it", "")
    for m in BAD.finditer(text):
        print(f"  {f}: ...{text[max(0, m.start() - 40):m.end() + 30].strip()}...")
        bad += 1
print("  none" if not bad else f"  {bad} found")
sys.exit(1 if bad else 0)
PY

note "budgets"
python3 - <<'PY' || FAIL=1
import pathlib, re, sys
js  = sum(p.stat().st_size for p in pathlib.Path('.').glob('*.js'))   # none today
figs = {p.name: p.stat().st_size for p in pathlib.Path('figures').glob('*.svg')}
# Fonts are referenced from the stylesheet, not the markup, so counting only
# assets named in the HTML missed them entirely. Charged to every page as the
# full set: a unicode-range means a reader may fetch less, never more.
fonts = sum(pathlib.Path(m).stat().st_size
            for m in sorted(set(re.findall(r'url\("(assets/fonts/[\w.-]+)"\)',
                                           pathlib.Path('style.css').read_text()))))
print(f"  fonts {fonts/1024:.1f} KB (self-hosted, charged to every page)")
bad = 0
for f in sorted(pathlib.Path('.').glob('**/index.html')):
    s = f.read_text(encoding='utf-8'); h = len(s.encode())
    if 'http-equiv="refresh"' in s: continue          # moved-page file
    # Charge each page for the stylesheets it actually links, not for style.css
    # alone: the pages in the menu load a second sheet that the others do not.
    css = sum((f.parent / m).resolve().stat().st_size
              for m in re.findall(r'<link rel="stylesheet" href="([^"?]+)', s)
              if (f.parent / m).resolve().exists())
    used = sum(figs.get(m+'.svg', 0) for m in re.findall(r'figures/([\w-]+)\.svg', s))
    # Any local asset the page references, at any depth. The old pattern stopped
    # at assets/<name> and silently measured a directory for anything nested.
    for rel in set(re.findall(r'(?:src|href)="([^"]*assets/[\w./-]+)(?:\?[^"]*)?"', s)):
        a = (f.parent / rel).resolve()
        if a.is_file(): used += a.stat().st_size
    markup, total = h + css, h + css + used + js + fonts
    cap = 400*1024 if str(f) == 'index.html' else 600*1024
    # /research used to need 110 KB because it carried all six inline charts on
    # one page. The two theses are now separate pages, so the largest of them
    # fits the ordinary budget and the exception is gone.
    markup_cap = 90*1024
    flag = ''
    if markup > markup_cap: flag += ' MARKUP OVER'; bad += 1
    if total > cap:      flag += ' TOTAL OVER';  bad += 1
    print(f"  {str(f):34} markup {markup/1024:6.1f} KB  total {total/1024:6.1f} KB{flag}")
sys.exit(1 if bad else 0)
PY

note "light only: no dark theme, no theme switch, no logo tiles"
python3 - <<'PY' || FAIL=1
import pathlib, re, sys
bad = 0
DARK = re.compile(r'prefers-color-scheme|data-theme|theme-toggle|localStorage|color-scheme:\s*light dark')
SKIP = {'preview-screens', 'tools', 'docs', 'drafts', '.git'}
for p in pathlib.Path('.').rglob('*'):
    if p.suffix not in {'.html', '.css', '.js'} or SKIP & set(p.parts): continue
    for n, line in enumerate(p.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
        if DARK.search(line): print(f"  {p}:{n}: {line.strip()[:80]}"); bad += 1
for p in sorted([pathlib.Path('404.html'), *pathlib.Path('.').glob('**/index.html')]):
    s = p.read_text(encoding='utf-8')
    if 'http-equiv="refresh"' in s or SKIP & set(p.parts): continue
    if '<meta name="color-scheme" content="light">' not in s:
        print(f"  {p}: no color-scheme meta"); bad += 1
    for m in re.finditer(r'<img[^>]*assets/(?:ucl|leiden|tudelft|omina)[^>]*>', s):
        if 'class="logo logo--' not in m.group(0):
            print(f"  {p}: logo without .logo: {m.group(0)[:70]}"); bad += 1
# A logo sits straight on the paper in its own colours: no tile, and nothing
# that alters its colour.
css = pathlib.Path('style.css').read_text(encoding='utf-8') + pathlib.Path('sections.css').read_text(encoding='utf-8')
for m in re.finditer(r'([^{}]*\.logo[^{}]*)\{([^}]*)\}', css):
    if re.search(r'\b(background|border|padding|filter|opacity|mix-blend-mode|box-shadow)\s*:', m.group(2)):
        print(f"  logo rule draws a tile or alters colour: {m.group(1).strip()[:60]}"); bad += 1
print("  clean" if not bad else f"  {bad} found")
sys.exit(1 if bad else 0)
PY

note "placeholders still waiting for Juan (reported, not a failure)"
grep -rnoE '\[JUAN: [^]]*\]' --include='*.html' . | sed 's/^/  /' || echo "  none"

note "JavaScript budget"
python3 - <<'PY' || FAIL=1
import pathlib, re, sys
app = sum(p.stat().st_size for p in pathlib.Path('.').glob('*.js'))   # none today
inline = sum(len(m.group(1).encode()) for p in pathlib.Path('.').rglob('*.html')
             for m in re.finditer(r'<script(?![^>]*src)[^>]*>(.*?)</script>', p.read_text(), re.S))
print(f"  {app+inline:,} bytes of 25,600")
sys.exit(1 if app + inline > 25600 else 0)
PY

if [ "$FAIL" -eq 0 ]; then printf '\n\033[1mALL CHECKS PASSED\033[0m\n'; else printf '\n\033[1mAUDIT FAILED\033[0m\n'; fi
exit "$FAIL"
