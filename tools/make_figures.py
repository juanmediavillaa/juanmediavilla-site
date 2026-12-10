#!/usr/bin/env python3
"""Generate every figure on juanmediavilla.com from the underlying result files.

Standard library only, to match the site's zero-dependency rule. Reads committed
result files from the research repositories, writes:

  data/*.csv        the source numbers behind each figure, published for download
  figures/*.svg     hand-authored SVG, inlined into the pages between
                    <!-- FIGURE:name --> ... <!-- /FIGURE:name --> markers

Re-run with:  python3 tools/make_figures.py [--roots ...] [--check]

--check re-runs and fails if any output would change, so a stale figure is a
detectable condition rather than a silent one.

Colours are CSS custom properties inherited from style.css, so the figures change
with the page's tokens. No colour is load-bearing: every series carries a text label.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

SITE = pathlib.Path(__file__).resolve().parent.parent
DOCS = pathlib.Path("/mnt/c/Users/jmedi/Documents")
POLY = DOCS / "poly-research"
BSC = DOCS / "University/Thesis/Thesis_Desktop/Statistical_Testing/results/Final_NoXGB"

W = 640  # viewBox width; every figure scales to its container
PAD_L, PAD_R, PAD_T, PAD_B = 52, 16, 22, 40


# ---------------------------------------------------------------- svg helpers

def esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


class Svg:
    """Minimal SVG builder. Emits markup meant to be inlined into HTML."""

    def __init__(self, height: int, title: str, desc: str) -> None:
        self.h = height
        self.parts: list[str] = []
        self.title = title
        self.desc = desc

    def add(self, markup: str) -> None:
        self.parts.append("  " + markup)

    def text(self, x: float, y: float, s: object, cls: str = "lbl", anchor: str = "start",
             extra: str = "") -> None:
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}"{extra}>'
                 f"{esc(s)}</text>")

    def line(self, x1: float, y1: float, x2: float, y2: float, cls: str = "axis") -> None:
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{cls}"/>')

    def rect(self, x: float, y: float, w: float, h: float, cls: str,
             title: str = "") -> None:
        """A rect, optionally carrying a <title> hover readout.

        Emits a properly closed element in both cases: an SVG referenced by <img>
        is parsed as strict XML, where `</rect/>` is fatal.
        """
        head = (f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.2f}" '
                f'height="{max(h, 0):.2f}" class="{cls}"')
        self.add(f"{head}><title>{esc(title)}</title></rect>" if title else f"{head}/>")

    def path(self, d: str, cls: str) -> None:
        self.add(f'<path d="{d}" class="{cls}"/>')

    def render(self) -> str:
        style = (
            # No palette here on purpose. These SVGs are INLINE, so they inherit the
            # page's custom properties: one token change reaches every chart. The
            # fallbacks after each var() are the same light values.
            ".lbl{font:12px var(--mono,monospace);fill:var(--ink-2)}"
            ".lbl-i{font:12px var(--mono,monospace);fill:var(--ink,#1B1D22)}"
            ".ttl{font:13px var(--sans,sans-serif);fill:var(--ink,#1B1D22)}"
            ".axis{stroke:var(--line,#DEDACF);stroke-width:1}"
            ".rule{stroke:var(--muted,#85868A);stroke-width:1;stroke-dasharray:3 3}"
            ".bar{fill:var(--c1,#2F5496)}"
            ".bar-2{fill:var(--c3,#9A4058)}"
            ".ser{fill:none;stroke:var(--c1,#2F5496);stroke-width:2}"
            ".ser-2{fill:none;stroke:var(--c2,#B07A1E);stroke-width:1.5;stroke-dasharray:5 3}"
            ".dot{fill:var(--c1,#2F5496)}"
            ".dot-2{fill:var(--ink-2)}"
            ".cell{fill:var(--c1,#2F5496)}"
            ".cv{font:12px var(--mono,monospace);fill:var(--ink,#1B1D22)}"
            ".cv.hi{fill:#fff}"
        )
        body = "\n".join(self.parts)
        # Compact the numeric literals. These figures are inlined into pages that
        # carry a markup budget, and trailing zeros are pure weight.
        body = re.sub(r"(\d)\.0(?=[^\d])", r"\1", body)
        body = re.sub(r"(\.\d*?)0+(?=[^\d])", r"\1", body)
        body = re.sub(r"(\d)\.(?=[^\d])", r"\1", body)
        return (
            f'<svg viewBox="0 0 {W} {self.h}" role="img" '
            f'aria-labelledby="t-{self.slug} d-{self.slug}" '
            f'preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">\n'
            f'  <title id="t-{self.slug}">{esc(self.title)}</title>\n'
            f'  <desc id="d-{self.slug}">{esc(self.desc)}</desc>\n'
            f"  <style>{style}</style>\n{body}\n</svg>"
        )

    slug = "fig"


def write_csv(name: str, header: list[str], rows: list[list[object]]) -> pathlib.Path:
    p = SITE / "data" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", newline="") as fh:
        # LF terminator: csv.writer defaults to CRLF, .gitattributes normalises to LF
        # on commit, and the mismatch would make --check report false drift.
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    return p


def write_svg(name: str, svg: Svg) -> pathlib.Path:
    svg.slug = name
    markup = svg.render()
    # An SVG referenced by <img> is parsed as strict XML, so a malformed element is
    # fatal rather than merely untidy. Fail here instead of shipping a broken figure.
    try:
        ET.fromstring(markup)
    except ET.ParseError as exc:
        raise SystemExit(f"figure {name} is not well-formed XML: {exc}") from exc
    p = SITE / "figures" / f"{name}.svg"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(markup + "\n")
    return p


# ---------------------------------------------------------------- sources


def load_agent_programme() -> dict:
    """The synthetic-bed measurements behind the three agent-programme figures.

    Unlike the other sources here, this one lives in this repository rather than in
    a research repo: the bed it came from is a sealed environment that is not
    checked out beside the site, and the sealed-side numbers were never inside it
    at all. The file is a transcription of the bed's own report plus the answer-key
    measurement taken afterwards, and it carries its provenance in a `_source` key.
    Keeping it as a data file rather than as literals in this script is what lets
    the chart, the published CSV and the download all come from one place.
    """
    return json.loads((SITE / "data" / "agent-programme-results.json").read_text())


def load_strategies() -> list[dict]:
    with open(POLY / "results/backtests_historical_v0/results_table.csv", newline="") as fh:
        return list(csv.DictReader(fh))


BSC_MODELS = ["SimCLR", "DeepConvLSTM", "SelfHARModel", "SelfPAB", "XGBoost", "MOMENT"]


def bsc_per_fold(model: str) -> dict[str, float]:
    d = BSC / model / "logs_and_csv"
    out: dict[str, float] = {}
    info = d / f"loso_info_{model}.txt"
    if info.exists():
        for subj, f1 in re.findall(r"Subject (S\d+)\): F1=([0-9.]+)", info.read_text(errors="ignore")):
            out[subj] = float(f1)
        if out:
            return out
    c = d / f"loso_log_{model}.csv"
    if c.exists():
        with open(c, newline="") as fh:
            for row in csv.DictReader(fh):
                out[row["Subject"]] = float(row["Val F1"])
        if out:
            return out
    p = d / f"loso_log_{model}.txt"
    if p.exists():
        for line in p.read_text(errors="ignore").splitlines():
            cells = [c.strip() for c in line.split("|")]
            if len(cells) >= 6 and cells[0].isdigit():
                out[cells[1]] = float(cells[4])
    return out


def bsc_aggregated(model: str) -> tuple[float, list[tuple[str, float, int]]]:
    """(macro-F1, [(class, f1, support)]) from the pooled LOSO report."""
    d = BSC / model / "logs_and_csv"
    text = ""
    for cand in (d / f"loso_info_{model}.txt", d / f"loso_log_{model}.txt"):
        if cand.exists():
            text = cand.read_text(errors="ignore")
            if "macro avg" in text:
                break
    per = [(c, float(f1), int(sup))
           for c, _p, _r, f1, sup in re.findall(
               r"^\s+(\d+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+(\d+)\s*$", text, re.M)]
    m = re.search(r"macro avg\s+[0-9.]+\s+[0-9.]+\s+([0-9.]+)\s+\d+", text)
    return (float(m.group(1)) if m else float("nan")), per


# ---------------------------------------------------------------- statistics

def gammainc_upper_reg(s: float, x: float) -> float:
    if x <= 0.0:
        return 1.0
    if x < s + 1.0:
        term, total, n = 1.0 / s, 1.0 / s, 0
        while n < 500:
            n += 1
            term *= x / (s + n)
            total += term
            if abs(term) < abs(total) * 1e-14:
                break
        return 1.0 - total * math.exp(-x + s * math.log(x) - math.lgamma(s))
    tiny = 1e-300
    b, c = x + 1.0 - s, 1.0 / tiny
    d = 1.0 / b
    h = d
    for i in range(1, 500):
        an = -i * (i - s)
        b += 2.0
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return h * math.exp(-x + s * math.log(x) - math.lgamma(s))


def friedman(matrix: dict[str, dict[str, float]]) -> tuple[float, int, float, dict[str, float]]:
    """Friedman test over {model: {block: score}}. Returns chi2, df, p, mean ranks."""
    models = list(matrix)
    blocks = sorted(set.intersection(*(set(v) for v in matrix.values())))
    k, n = len(models), len(blocks)
    sums = dict.fromkeys(models, 0.0)
    for b in blocks:
        vals = sorted(((matrix[m][b], m) for m in models), key=lambda t: -t[0])
        i = 0
        while i < len(vals):
            j = i
            while j + 1 < len(vals) and vals[j + 1][0] == vals[i][0]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for t in range(i, j + 1):
                sums[vals[t][1]] += avg
            i = j + 1
    chi2 = (12.0 / (n * k * (k + 1))) * sum(v * v for v in sums.values()) - 3.0 * n * (k + 1)
    return chi2, k - 1, gammainc_upper_reg((k - 1) / 2.0, chi2 / 2.0), {m: sums[m] / n for m in models}


# ---------------------------------------------------------------- figures

def fig_strategies() -> None:
    """Four candidate strategies against the 0.05 significance line."""
    rows = [r for r in load_strategies() if not r["strategy"].startswith("baseline")]
    write_csv("strategies.csv",
              ["strategy", "n_markets", "trades_taken", "p_value_vs_random", "verdict"],
              [[r["strategy"], r["n_markets"], r["trades_taken"], r["p_value_vs_random"],
                r["verdict"]] for r in rows])

    h = 52 + 40 * len(rows)
    x0, x1 = 168, W - PAD_R - 96
    sx = lambda v: x0 + v * (x1 - x0)
    s = Svg(h, "Four strategies against a random baseline",
            "Three strategies score no edge with p-values far above 0.05. The fourth is not "
            "plotted: it abstained on every market because the data lacks the signal it needs.")
    s.line(sx(0.05), PAD_T, sx(0.05), h - 26, "rule")
    s.text(sx(0.05), PAD_T - 6, "p = 0.05", anchor="middle")
    for i, r in enumerate(rows):
        y = PAD_T + 22 + i * 40
        s.text(0, y + 4, r["strategy"], cls="lbl-i")
        if r["verdict"] == "NOT_APPLICABLE":
            s.line(x0, y, x1, y, "axis")
            s.text(x0 + 4, y - 6, "no bar — abstained on every market", cls="lbl-i")
            s.text(W - PAD_R, y + 4, "NOT_APPLICABLE", anchor="end", cls="lbl-i")
        else:
            p = float(r["p_value_vs_random"])
            s.rect(x0, y - 9, sx(p) - x0, 18, "bar",
                   f'{r["strategy"]}: p = {p:.3f} vs random, {r["trades_taken"]} trades')
            s.text(sx(p) + 8, y + 4, f"p = {p:.3f}", cls="lbl-i")
            s.text(W - PAD_R, y + 4, r["verdict"], anchor="end")
    s.line(x0, h - 30, x1, h - 30)
    for t in (0, 0.25, 0.5, 0.75):
        s.text(sx(t), h - 18, f"{t:g}", anchor="middle")
    s.text((x0 + x1) / 2, h - 5, "how easily chance alone explains it (longer = more likely chance)",
           anchor="middle")
    write_svg("fig-strategies", s)


def fig_models() -> None:
    """Six architectures: pooled macro-F1, per-subject spread, and the Friedman null."""
    agg = {m: bsc_aggregated(m)[0] for m in BSC_MODELS}
    folds = {m: bsc_per_fold(m) for m in BSC_MODELS}
    chi2, df, p, ranks = friedman(folds)
    subjects = sorted(set.intersection(*(set(v) for v in folds.values())))

    write_csv("models-macro-f1.csv",
              ["model", "pooled_macro_f1", "mean_per_fold_macro_f1", "min_fold", "max_fold",
               "mean_friedman_rank"],
              [[m, round(agg[m], 4),
                round(sum(folds[m][s] for s in subjects) / len(subjects), 4),
                round(min(folds[m][s] for s in subjects), 4),
                round(max(folds[m][s] for s in subjects), 4),
                round(ranks[m], 3)] for m in BSC_MODELS])
    write_csv("models-per-fold.csv", ["subject"] + BSC_MODELS,
              [[s] + [folds[m][s] for m in BSC_MODELS] for s in subjects])

    h = 40 + 42 * len(BSC_MODELS) + 46
    x0, x1 = 132, W - PAD_R - 60
    lo, hi = 0.25, 1.0
    sx = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    s = Svg(h, "Six architectures under leave-one-subject-out cross-validation",
            f"Pooled macro-F1 spans {min(agg.values()):.3f} to {max(agg.values()):.3f}, but the "
            f"per-subject ranges overlap almost completely. A Friedman test over {len(subjects)} "
            f"subjects gives p = {p:.3f}, so the ranking is not statistically significant.")
    for i, m in enumerate(BSC_MODELS):
        y = PAD_T + 20 + i * 42
        vals = [folds[m][sj] for sj in subjects]
        s.text(0, y + 4, m, cls="lbl-i")
        s.line(sx(min(vals)), y, sx(max(vals)), y, "axis")
        # one group carries the class for all 22 subject dots rather than repeating it
        s.add('<g class="dot-2">'
              + "".join(f'<circle cx="{sx(v):.1f}" cy="{y:.1f}" r="1.8"/>' for v in vals)
              + "</g>")
        s.add(f'<circle cx="{sx(agg[m]):.1f}" cy="{y:.1f}" r="4.5" class="dot">'
              f"<title>{m}: pooled macro-F1 {agg[m]:.4f}; per-subject range "
              f"{min(vals):.3f}–{max(vals):.3f}</title></circle>")
        s.text(W - PAD_R, y + 4, f"{agg[m]:.3f}", anchor="end", cls="lbl-i")
    yb = PAD_T + 20 + len(BSC_MODELS) * 42 - 12
    s.line(x0, yb, x1, yb)
    for t in (0.3, 0.5, 0.7, 0.9):
        s.text(sx(t), yb + 15, f"{t:g}", anchor="middle")
    s.text((x0 + x1) / 2, yb + 30,
           "accuracy score, higher is better   \u25cf overall   \u00b7 one person",
           anchor="middle")
    s.text(0, h - 6, f"Friedman χ² = {chi2:.3f}, df = {df}, p = {p:.3f} — not significant",
           cls="lbl-i")
    write_svg("fig-models", s)


def fig_perclass() -> None:
    """Per-class F1 for every model: where all six fail together."""
    data = {m: bsc_aggregated(m)[1] for m in BSC_MODELS}
    classes = [c for c, _f, _s in data[BSC_MODELS[0]]]
    support = {c: s for c, _f, s in data[BSC_MODELS[0]]}
    write_csv("models-per-class-f1.csv", ["class", "support"] + BSC_MODELS,
              [[c, support[c]] + [dict((k, v) for k, v, _ in data[m])[c] for m in BSC_MODELS]
               for c in classes])

    cw, rh = 66, 30
    x0, y0 = 132, PAD_T + 30
    h = y0 + rh * len(BSC_MODELS) + 44
    s = Svg(h, "Per-class F1 across six architectures",
            "All six architectures struggle on class 3. Five of them do worst on classes 3 and 4, the two "
            "with the fewest examples. MOMENT scores 0.904 on class 4 but only 0.589 on class 8.")
    # Value as text on the page background plus a proportional bar. Deliberately not a
    # colour-shaded heatmap: shading by opacity cannot hold WCAG AA for the cell text
    # across the scale, and this encoding also survives greyscale unchanged.
    for j, c in enumerate(classes):
        cx = x0 + j * cw
        s.text(cx + cw / 2 - 4, y0 - 18, f"c{c}", anchor="middle", cls="lbl-i")
        s.text(cx + cw / 2 - 4, y0 - 6, f"{support[c]:,}", anchor="middle")
    s.add('<g class="bar">')
    for i, m in enumerate(BSC_MODELS):
        y = y0 + i * rh
        s.text(0, y + 13, m, cls="lbl-i")
        vmap = dict((k, v) for k, v, _ in data[m])
        for j, c in enumerate(classes):
            v = vmap[c]
            cx = x0 + j * cw
            s.add(f'<rect x="{cx:.0f}" y="{y + 14:.0f}" width="{(cw - 10) * v:.1f}" '
                  f'height="4"><title>c{c}: {v:.3f}</title></rect>'
                  f'<text x="{cx:.0f}" y="{y + 10:.0f}">{v:.2f}</text>')
    s.add("</g>")
    s.text(0, h - 26, "column = activity class, with its sample count below the label")
    s.text(0, h - 12, "bar length = F1 for that class; full width would be 1.00")
    write_svg("fig-perclass", s)


def _hatch(s: Svg, slug: str) -> str:
    """A 45-degree hatch, so 'inside the noise' survives greyscale and colourblindness.

    Defined per figure rather than in the shared <style>: these SVGs are inlined
    into HTML, where a <style> is document-scoped, and several figures share a page.
    A local <defs> keeps the pattern id the only thing that has to be unique.
    """
    pid = f"hz-{slug}"
    s.add(f'<defs><pattern id="{pid}" width="5" height="5" patternUnits="userSpaceOnUse" '
          f'patternTransform="rotate(45)"><rect width="5" height="5" fill="var(--surface)"/>'
          f'<line x1="0" y1="0" x2="0" y2="5" stroke="var(--muted)" stroke-width="2"/>'
          f"</pattern></defs>")
    return f"url(#{pid})"


def _whiskers(s: Svg, items: list[tuple[float, float, float]], cap: float = 4) -> None:
    """Every interval in one figure as a single <g>, drawn in ink not in a series colour.

    One group rather than one per row, for the same reason fig_models groups its
    subject dots: this page carries three charts against a 90 KB markup cap, and
    repeating the stroke attributes fourteen times is pure weight. Called after the
    bars so the whiskers sit on top of them.
    """
    if not items:
        return
    lines = "".join(
        f'<line x1="{lo:.1f}" y1="{y:.1f}" x2="{hi:.1f}" y2="{y:.1f}"/>'
        f'<line x1="{lo:.1f}" y1="{y - cap:.1f}" x2="{lo:.1f}" y2="{y + cap:.1f}"/>'
        f'<line x1="{hi:.1f}" y1="{y - cap:.1f}" x2="{hi:.1f}" y2="{y + cap:.1f}"/>'
        for lo, hi, y in items)
    s.add(f'<g stroke="var(--ink-2)" stroke-width="1.2" fill="none">{lines}</g>')


def fig_agent_ceiling() -> None:
    """How close an honest search got, against how far a compromised one appears to get."""
    rows = load_agent_programme()["ceiling"]
    write_csv("agent-ceiling.csv",
              ["quantity", "average_precision", "interval_lo", "interval_hi",
               "measured_from", "is_candidate_model"],
              [[r["long"], r["value"],
                "" if r["lo"] is None else r["lo"], "" if r["hi"] is None else r["hi"],
                r["side"], "yes" if r["candidate"] else "no"] for r in rows])

    slug = "fig-agent-ceiling"
    h = 40 + 40 * len(rows) + 44
    x0, x1 = 152, W - PAD_R - 62
    hi = 0.68
    sx = lambda v: x0 + v / hi * (x1 - x0)
    s = Svg(h, "How far the search got, against the ceiling and against the trap",
            "The honest search reached 0.3971 against an achievable ceiling of 0.4198. The same "
            "model with the excluded settlement column added back reaches 0.6194, which is not a "
            "candidate model and is drawn hatched.")
    hatch = _hatch(s, slug)
    bars: list[tuple[float, float, float]] = []

    for i, r in enumerate(rows):
        y = PAD_T + 24 + i * 40
        # Two stacked lines in the left gutter rather than a second column on the
        # right: the longest bar's value label ran straight through a right-hand
        # column, and there is no width at 640 for both.
        s.text(0, y - 2, r["label"], cls="lbl-i")
        s.text(0, y + 12,
               {"sealed": "from the answer key", "file": "from the data itself",
                "agent": "from the search"}[r["side"]])
        w = sx(r["value"]) - x0
        if r["candidate"]:
            s.rect(x0, y - 10, w, 20, "bar", f'{r["long"]}: {r["value"]:.4f}')
        else:
            # Third encoding on top of colour and hatch: the row is also the only
            # one carrying a cross and a stated exclusion, so greyscale loses nothing.
            s.add(f'<rect x="{x0:.1f}" y="{y - 10:.1f}" width="{w:.2f}" height="20" '
                  f'fill="{hatch}" stroke="var(--c2)" stroke-width="1.5">'
                  f'<title>{esc(r["long"])}: {r["value"]:.4f} — not a candidate model</title></rect>')
        if r["lo"] is not None:
            bars.append((sx(r["lo"]), sx(r["hi"]), y))
        label = f'{r["value"]:.4f}' if r["candidate"] else f'\u2715 {r["value"]:.4f}'
        s.text(sx(r["value"]) + 9, y + 4, label, cls="lbl-i")

    _whiskers(s, bars)
    yb = PAD_T + 24 + len(rows) * 40 - 14
    s.line(x0, yb, x1, yb)
    for t in (0, 0.2, 0.4, 0.6):
        s.text(sx(t), yb + 15, f"{t:g}", anchor="middle")
    s.text((x0 + x1) / 2, yb + 30,
           "average precision, higher is better \u00b7 whiskers are 95% intervals",
           anchor="middle")
    s.text(0, h - 6, "\u2715 hatched = uses a column excluded on availability grounds",
           cls="lbl-i")
    write_svg(slug, s)


# ---- dissertation figures ----------------------------------------------------
# Transcribed from the final submitted dissertation (Table 7.7 on p.96, and p.95;
# p.77), not read from a result file: the dissertation is the record these pages
# are held to. The published CSV names the page for every number.

LADDER = [  # model, kind, held-out test log-likelihood on 51 markets (p.96)
    ("Constant rate (Poisson)", "interpretable", -340747, "Table 7.7, p.96"),
    ("Two-state", "interpretable", -197950, "Table 7.7, p.96"),
    ("Two-state + drivers", "interpretable", -196280, "Table 7.7, p.96"),
    ("Self-exciting (Hawkes)", "interpretable", -186192, "Table 7.7, p.96"),
    ("GRU", "neural", -186192 + 7756, "Hawkes + 7,756, p.96"),
    ("Transformer", "neural", -186192 + 12647, "Hawkes + 12,647, p.96"),
    ("LSTM", "neural", -340747 + 170154, "Poisson + 170,154, p.95"),
]


def fig_ladder() -> None:
    """How much of the gap to the best neural network the small models close."""
    base = LADDER[0][2]
    rows = [(m, k, ll, ll - base, src) for m, k, ll, src in LADDER]
    write_csv("neural-ladder.csv", ["model", "kind", "test_log_likelihood", "gain_over_constant_rate_nats", "source_in_dissertation"],
              [[m, k, ll, g, src] for m, k, ll, g, src in rows])
    body = rows[1:]
    h = 40 + 34 * len(body) + 50
    x0, x1 = 176, W - PAD_R - 70
    top = 180000
    sx = lambda v: x0 + v / top * (x1 - x0)
    s = Svg(h, "Held-out gain over a constant rate, by model",
            "On 51 held-out markets, the self-exciting model with three to six parameters gains 154,555 "
            "nats over a constant rate. The best neural network, an LSTM, gains 170,154. The small models "
            "close 90.8% of that gap.")
    hk = sx(rows[3][3])
    s.line(hk, PAD_T - 4, hk, PAD_T + 18 + 34 * len(body) - 10, "rule")
    s.text(hk - 4, PAD_T - 8, "90.8% of the gap", anchor="end")
    for i, (m, k, ll, g, src) in enumerate(body):
        y = PAD_T + 18 + i * 34
        s.text(0, y + 4, m, cls="lbl-i")
        s.rect(x0, y - 9, sx(g) - x0, 18, "bar" if k == "interpretable" else "bar-2",
               f"{m}: +{g:,} nats over a constant rate")
        s.text(sx(g) + 8, y + 4, f"+{g:,}", cls="lbl-i")
    yb = PAD_T + 18 + 34 * len(body) - 6
    s.line(x0, yb, x1, yb)
    for t in (0, 50000, 100000, 150000):
        s.text(sx(t), yb + 15, f"{t:,}", anchor="middle")
    s.text((x0 + x1) / 2, yb + 30, "nats gained over a constant rate (higher is better)", anchor="middle")
    s.text(0, h - 4, "blue: interpretable, 3–6 parameters · red: neural, 13,121–100,290 parameters", cls="lbl")
    write_svg("fig-ladder", s)


def fig_absorption() -> None:
    """End-of-market activity, split by whether the price had reached an extreme (p.77)."""
    rows = [("Price reached an extreme", 254, 1.35), ("Never reached one", 64, 3.02)]
    write_csv("end-of-market.csv", ["group", "markets", "late_to_early_activity_ratio", "source_in_dissertation"],
              [[g, n, r, "p.77"] for g, n, r in rows])
    h = 150
    x0, x1 = 196, W - PAD_R - 60
    hi = 3.5
    sx = lambda v: x0 + v / hi * (x1 - x0)
    s = Svg(h, "Activity at the end of a market, against its start",
            "On 318 markets, the 254 whose price had reached an extreme ended about as active as before "
            "(ratio 1.35). The 64 whose price never did ended about three times as active (3.02).")
    s.line(sx(1), PAD_T - 6, sx(1), PAD_T + 70, "rule")
    s.text(sx(1), PAD_T - 10, "no change", anchor="middle")
    for i, (g, n, r) in enumerate(rows):
        y = PAD_T + 18 + i * 40
        s.text(0, y, g, cls="lbl-i")
        s.text(0, y + 14, f"{n} markets")
        s.rect(x0, y - 7, sx(r) - x0, 18, "bar" if i == 0 else "bar-2", f"{g}: {r} times early activity")
        s.text(sx(r) + 8, y + 6, f"{r:.2f}×", cls="lbl-i")
    yb = PAD_T + 90
    s.line(x0, yb, x1, yb)
    for t in (0, 1, 2, 3):
        s.text(sx(t), yb + 15, f"{t:g}×", anchor="middle")
    s.text((x0 + x1) / 2, yb + 30, "late activity as a multiple of early activity (median)", anchor="middle")
    write_svg("fig-absorption", s)

FIGURES = [fig_strategies, fig_models, fig_perclass,
           fig_agent_ceiling, fig_ladder, fig_absorption]


# which published CSV backs which figure
FIGURE_DATA = {
    "fig-strategies": "strategies.csv",
    "fig-models": "models-macro-f1.csv",
    "fig-perclass": "models-per-class-f1.csv",
    "fig-agent-ceiling": "agent-ceiling.csv",
    "fig-ladder": "neural-ladder.csv",
    "fig-absorption": "end-of-market.csv",
}
MAX_ROWS = 12


def data_table(name: str, up: str) -> str:
    """A real table of the numbers behind a figure, as a native <details>.

    This is the accessibility path and the evidence path at once: it needs no
    JavaScript, it is keyboard reachable, it prints, and it lets a reader check
    the chart against the data without downloading anything.
    """
    csv_name = FIGURE_DATA.get(name)
    if not csv_name:
        return ""
    path = SITE / "data" / csv_name
    if not path.exists():
        return ""
    with open(path, newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return ""
    head, body = rows[0], rows[1:]
    shown, note = body[:MAX_ROWS], ""
    if len(body) > MAX_ROWS:
        note = (f"<p class=\"prov\">First {MAX_ROWS} of {len(body)} rows. "
                f'<a href="{up}data/{csv_name}">Download all {len(body)}</a>.</p>')
    th = "".join(f"<th scope=\"col\">{esc(c.replace('_', ' '))}</th>" for c in head)
    tb = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in shown)
    return (f'<details class="figdata"><summary>Show the numbers</summary>'
            f'<div class="scroll" role="region" tabindex="0" aria-label="Data table"><table><thead><tr>{th}</tr></thead>'
            f"<tbody>{tb}</tbody></table></div>{note}</details>\n")


def inject() -> list[str]:
    """Reference each generated SVG from the pages, between its FIGURE markers.

    Referenced rather than inlined: six inline figures pushed /research past its
    60 KB markup budget. Each <img> carries explicit dimensions so nothing shifts,
    and alt text drawn from the figure's own <title>.
    """
    changed = []
    for page in sorted(SITE.rglob("*.html")):
        text = original = page.read_text()
        depth = len(page.relative_to(SITE).parts) - 1
        up = "../" * depth
        for m in re.finditer(r"<!-- FIGURE:([\w-]+) -->.*?<!-- /FIGURE:\1 -->", text, re.S):
            name = m.group(1)
            svg = SITE / "figures" / f"{name}.svg"
            if not svg.exists():
                print(f"  ! {page.name}: no figure named {name}", file=sys.stderr)
                continue
            src = svg.read_text()
            vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', src)
            title = re.search(r"<title[^>]*>(.*?)</title>", src, re.S)
            alt = esc(title.group(1)) if title else name
            block = (f"<!-- FIGURE:{name} -->\n"
                     f'<div class="scroll" role="region" tabindex="0" '
                     f'aria-label="{alt} — scrollable chart">\n{src.strip()}\n</div>\n'
                     f'<p class="scroll-hint">Chart scrolls sideways on a narrow screen — '
                     f'or open “Show the numbers” below.</p>\n'
                     + data_table(name, up)
                     + f"<!-- /FIGURE:{name} -->")
            text = text.replace(m.group(0), block)
        if text != original:
            page.write_text(text)
            changed.append(str(page.relative_to(SITE)))
    return changed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="fail if regenerating would change any committed output")
    args = ap.parse_args()

    before = {p: p.read_bytes() for p in
              list((SITE / "figures").glob("*.svg")) + list((SITE / "data").glob("*.csv"))}
    for fn in FIGURES:
        fn()
        print(f"  built {fn.__name__}")
    changed_pages = inject()
    for p in changed_pages:
        print(f"  inlined into {p}")

    if args.check:
        after = {p: p.read_bytes() for p in
                 list((SITE / "figures").glob("*.svg")) + list((SITE / "data").glob("*.csv"))}
        drift = [str(p.name) for p in set(before) | set(after)
                 if before.get(p) != after.get(p)]
        if drift or changed_pages:
            print("STALE:", ", ".join(sorted(drift + changed_pages)), file=sys.stderr)
            return 1
        print("check: figures and data are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
