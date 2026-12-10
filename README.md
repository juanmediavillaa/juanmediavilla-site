# juanmediavilla.com

My personal site. Hand-written HTML and CSS, no framework, no build step, no dependencies, no
JavaScript files and no requests to anyone else's server. One theme: light.

```
index.html      home
building/       what I'm making
reading/        the shelf and the book write-ups (generated from content/books/)
thinking/       essays (generated from content/essays/)
about/          about me, and my education

projects/       case studies
research/       the MSc and BSc theses
how-i-work/     how I work with AI agents
cv/             the CV; print it for a PDF
glossary/       the technical terms, in plain words (generated)

style.css       shared styles          sections.css   the pages in the menu
data/           the numbers behind the charts
figures/        the charts and diagrams, also inlined in the pages
tools/          the scripts that make and check all this
notes/ curious/ writing/   old addresses, sending links to the new ones
```

Read [CONTENT-RULES.md](CONTENT-RULES.md) before changing any words, and
[MAINTENANCE.md](MAINTENANCE.md) before changing anything else. `bash tools/audit.sh` checks
everything.

The site is served by GitHub Pages from `main`, so a push to `main` publishes it.

The fonts are Newsreader, Instrument Sans and IBM Plex Mono, all under the SIL Open Font Licence, with
the licences in `assets/fonts/`.
