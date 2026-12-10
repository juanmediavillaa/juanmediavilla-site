#!/usr/bin/env python3
"""Build the working-files page (research/thesis/pre-registration/) from the committed research documents.

Reproduces research/thesis/pre-registration/index.html verbatim from the SPEC,
REPORT and CAVEATS of each study, with one transformation: venue
market identifiers are replaced by stable pseudonyms.

That redaction is not cosmetic. An 8-hex prefix of a market's condition id is
effectively unique within the corpus, so publishing one alongside its per-market
statistics would identify a specific venue market — which CONTENT-RULES.md
forbids. Pseudonyms are assigned in order of first appearance across all
documents, so the same market keeps the same label throughout.

Standard library only. Run:  python3 tools/build_prereg.py
"""

from __future__ import annotations

import html
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SITE / "tools"))
from sitegen import ICON, footer, nav, ver  # noqa: E402
RESULTS = pathlib.Path("/mnt/c/Users/jmedi/Documents/poly-research/results")
OUT = SITE / "research/thesis/pre-registration/index.html"

PACKAGES = [
    ("hier_mmpp_v0", "Hierarchical MMPP fit and pooling study",
     "SPEC ab05bc1 committed 2026-06-16, before any fit; results 5293b7a."),
    ("wf_mmpp_v0", "Walk-forward predictive-validity study",
     "SPEC ba92b6c committed 2026-06-17, before any outcome statistic; results a90c9bf."),
]
DOCUMENTS = ("SPEC.md", "REPORT.md", "CAVEATS.md")
MARKET_ID = re.compile(r"0x[0-9a-fA-F]{6,}")

HEAD_COMMENT = """<!--
  UNLISTED. Public, but kept out of search and out of sitemap.xml (robots
  noindex), and linked from one place only: the "working files" link on the
  MSc dissertation page (research/msc/). These are working files, not the
  dissertation.

  Why it was worth holding: a frozen SPEC next to the report that fails
  its own primary test is the strongest evidence of method on this site, because
  it is the one claim that cannot be constructed retroactively - the commit
  ordering proves it. Publishing it early would have spent that for nothing.

  REDACTION: venue market identifiers in the source documents are replaced with
  stable pseudonyms ("market A", "market B", ...) by tools/build_prereg.py. Do not
  paste the raw documents in; regenerate with that script. That redaction is the
  reason this page can be public at all - see CONTENT-RULES.md 6.
-->"""


def main() -> int:
    pseudonyms: dict[str, str] = {}

    def scrub(text: str) -> str:
        def replace(m: re.Match[str]) -> str:
            key = m.group(0).lower()
            if key not in pseudonyms:
                pseudonyms[key] = f"market {chr(ord('A') + len(pseudonyms))}"
            return pseudonyms[key]
        return MARKET_ID.sub(replace, text)

    sections = []
    for pkg, title, receipt in PACKAGES:
        blocks = []
        for doc in DOCUMENTS:
            path = RESULTS / pkg / doc
            if not path.exists():
                print(f"  ! missing {path}", file=sys.stderr)
                continue
            blocks.append(f'    <h3>{doc}</h3>\n    <pre class="code" tabindex="0" '
                          f'role="region" aria-label="{title}: {doc}">'
                          f"{html.escape(scrub(path.read_text(encoding='utf-8')))}</pre>")
        sections.append(
            f'  <section class="section">\n'
            f'    <p class="eyebrow">{pkg}</p>\n'
            f"    <h2>{title}</h2>\n"
            f'    <p class="meta">{receipt}</p>\n'
            + "\n".join(blocks)
            + "\n  </section>"
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>Working files for two exploratory studies — Juan Mediavilla</title>
<meta name="robots" content="noindex">
<link rel="stylesheet" href="../../../style.css{ver('style.css')}">
<link rel="icon" href="{ICON}">
</head>
{HEAD_COMMENT}
<body>
<a class="skip" href="#main">Skip to content</a>

{nav("../../../", "research/thesis/pre-registration/index.html")}

<main id="main">
  <header class="head">
    <div class="wrap">
      <h1>Working files for two exploratory studies</h1>
      <p class="standfirst">
        The specification, report and caveats files for two exploratory studies from my MSc
        research, reproduced verbatim from the research repository.
      </p>
      <p class="meta">
        <b>These are working files, not the dissertation.</b> Each specification was committed
        before the study it governs was run. Where these files differ from the final
        <a href="../../msc/index.html">dissertation</a>, the dissertation is the record: it calls
        this practice specification freezing rather than pre-registration, and some numbers and
        framings here did not carry into it. Venue market identifiers are replaced with stable
        pseudonyms; nothing else is altered.
      </p>
    </div>
  </header>
  <div class="wrap">
{chr(10).join(sections)}
  </div>
</main>

{footer("../../../")}

</body>
</html>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding='utf-8', newline='\n')
    print(f"  wrote {OUT.relative_to(SITE)} ({len(page):,} bytes)")
    print(f"  pseudonymised {len(pseudonyms)} venue market identifier(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
