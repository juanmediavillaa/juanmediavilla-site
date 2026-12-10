#!/usr/bin/env python3
"""Build the explainer diagrams as inline SVG.

Hand-authored, coloured by the page's tokens, and small enough to inline (which is what lets them
carry <title> hover readouts). Written to figures/dia-*.svg and injected into the
pages between <!-- DIAGRAM:name --> markers, the same contract make_figures.py uses.

Standard library only. Run:  python3 tools/make_diagrams.py [--check]
"""

from __future__ import annotations

import argparse
import math
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

SITE = pathlib.Path(__file__).resolve().parent.parent
W = 660

STYLE = (
    # Inline SVG inherits the page tokens deliberately, so a token change in
    # style.css reaches every diagram.
    ".bx{fill:var(--surface);stroke:var(--line);stroke-width:1}"
    ".bx1{stroke:var(--c1);stroke-width:1.5}"
    ".bx2{stroke:var(--c2);stroke-width:1.5}"
    ".bx3{stroke:var(--c3);stroke-width:1.5}"
    ".t{font:13px var(--sans);fill:var(--ink)}"
    ".ts{font:12px var(--sans);fill:var(--ink-2)}"
    ".tm{font:12px var(--sans);fill:var(--ink-2)}"
    ".ar{stroke:var(--muted);stroke-width:1.2;fill:none;marker-end:url(#a)}"
    ".ar1{stroke:var(--c1)}.ar2{stroke:var(--c2)}"
    ".dash{stroke-dasharray:4 3}"
)


def esc(s: object) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Dia:
    def __init__(self, h: int, title: str, desc: str) -> None:
        self.h, self.title, self.desc, self.p = h, title, desc, []

    def add(self, m: str) -> None:
        self.p.append("  " + m)

    def box(self, x, y, w, h, label, sub="", cls="bx", tip="") -> None:
        t = f"<title>{esc(tip)}</title>" if tip else ""
        self.add(f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="bx {cls}"/>{t}'
                 f'<text x="{x + w / 2:.0f}" y="{y + (h / 2 if not sub else h / 2 - 5):.0f}" '
                 f'class="t" text-anchor="middle" dominant-baseline="middle">{esc(label)}</text>'
                 + (f'<text x="{x + w / 2:.0f}" y="{y + h / 2 + 11:.0f}" class="ts" '
                    f'text-anchor="middle" dominant-baseline="middle">{esc(sub)}</text>' if sub else "")
                 + "</g>")

    def arrow(self, x1, y1, x2, y2, cls="") -> None:
        self.add(f'<path d="M{x1} {y1} L{x2} {y2}" class="ar {cls}"/>')

    def label(self, x, y, s, cls="ts", anchor="start") -> None:
        self.add(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{esc(s)}</text>')

    def render(self, slug: str) -> str:
        return (f'<svg viewBox="0 0 {W} {self.h}" role="img" aria-labelledby="dt-{slug} dd-{slug}" '
                f'xmlns="http://www.w3.org/2000/svg">\n'
                f'  <title id="dt-{slug}">{esc(self.title)}</title>\n'
                f'  <desc id="dd-{slug}">{esc(self.desc)}</desc>\n'
                f'  <defs><marker id="a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" '
                f'markerHeight="6" orient="auto"><path d="M0 0 L8 4 L0 8 z" fill="var(--muted)"/>'
                f"</marker></defs>\n  <style>{STYLE}</style>\n"
                + "\n".join(self.p) + "\n</svg>")


def d_pipeline() -> tuple[str, Dia]:
    d = Dia(240, "The collection pipeline",
            "Six scheduled collectors write to storage on a 15 to 60 minute cadence. A gap audit "
            "checks continuity, and the audited output is a panel of 400 resolved markets and "
            "188,856 trades.")
    for i in range(6):
        y = 18 + i * 24
        d.box(8, y, 118, 20, f"collector {i + 1}", cls="bx1",
              tip=f"scheduled collector {i + 1}, dispatched every 15–60 minutes")
    d.label(8, 172, "6 scheduled + 1 dormant")
    d.box(160, 60, 116, 56, "systemd timers", "15–60 min", cls="bx1",
          tip="each collector runs on a systemd timer")
    d.box(302, 60, 126, 56, "storage", "250 GB working set", cls="bx3",
          tip="server working set; periodically offloaded to a ~1.05 TB archive")
    d.box(452, 20, 200, 46, "gap audit", "continuity accounting", cls="bx2",
          tip="every feed gap is logged and masked, never interpolated")
    d.box(452, 96, 200, 56, "audited panel",
          "400 markets · 188,856 trades", cls="bx3",
          tip="licence-clean and hash-verified; 382 used in the backtests")
    for i in range(6):
        d.arrow(128, 28 + i * 24, 158, 88, "ar1")
    d.arrow(278, 88, 308, 88)
    d.arrow(422, 80, 450, 52, "ar2")
    d.arrow(422, 96, 450, 118)
    d.label(8, 196, "every gap logged and masked — never interpolated", cls="tm")
    d.label(8, 212, "offloaded to a ~1.05 TB archive (Aug 2026)", cls="tm")
    return "dia-pipeline", d


def d_two_state() -> tuple[str, Dia]:
    d = Dia(230, "The two-state market",
            "A market switches between a quiet state, moving its price about once every 25 "
            "minutes, and a busy state, moving about once every 53 seconds. The state itself is "
            "hidden and has to be inferred from the price moves.")
    d.box(60, 30, 200, 66, "QUIET state", "one move ≈ every 25 min", cls="bx3",
          tip="lambda_cold 0.041 moves per minute; dwell about 37 minutes")
    d.box(400, 30, 200, 66, "BUSY state", "one move ≈ every 53 s", cls="bx2",
          tip="lambda_hot 1.141 moves per minute; dwell about 8 minutes")
    d.add('<path d="M262 50 Q330 18 398 50" class="ar"/>')
    d.add('<path d="M398 82 Q330 114 262 82" class="ar"/>')
    d.label(330, 14, "switches", anchor="middle")
    d.label(330, 132, "switches back", anchor="middle")
    d.label(160, 112, "stays ~37 min", anchor="middle")
    d.label(500, 112, "stays ~8 min", anchor="middle")
    d.label(330, 160, "28× faster in the busy state", cls="t", anchor="middle")
    d.add('<rect x="60" y="180" width="540" height="34" rx="6" class="bx dash"/>')
    d.label(330, 201, "you never observe the state — only the moves it produces",
            cls="ts", anchor="middle")
    return "dia-two-state", d


def d_tiers() -> tuple[str, Dia]:
    d = Dia(250, "The three-tier wallet engine",
            "Three separate checks run on each wallet. Only when all three agree is a wallet "
            "labelled an insider; if on-chain tracing is unavailable the classification is capped "
            "rather than guessed.")
    for i, (t, sub, cls) in enumerate((
            ("tier 1 · trading pattern", "timing vs news", "bx1"),
            ("tier 2 · profit history", "early on winners", "bx1"),
            ("tier 3 · on-chain funding", "traced up to 3 hops", "bx1"))):
        d.box(8, 18 + i * 58, 220, 44, t, sub, cls=cls, tip=f"{t}: {sub}")
    d.box(280, 76, 150, 60, "all three agree?", cls="bx2",
          tip="corroboration gate — an insider label needs every tier")
    for i in range(3):
        d.arrow(230, 40 + i * 58, 278, 106, "ar1")
    d.arrow(432, 92, 500, 60, "ar2")
    d.arrow(432, 120, 500, 156)
    d.box(500, 38, 152, 44, "INSIDER", "all three", cls="bx2", tip="only when all tiers corroborate")
    d.box(500, 134, 152, 44, "SHARP / WHALE", "capped", cls="bx3",
          tip="without an on-chain key, tier 3 is disabled and the label is capped here")
    d.label(8, 210, "no on-chain key → tier 3 disabled → the label is capped, never guessed", cls="tm")
    d.label(8, 228, "one heuristic retired: it fired on the venue's proxy-wallet architecture", cls="tm")
    return "dia-tiers", d


def d_mark() -> tuple[str, Dia]:
    d = Dia(230, "Marking the book, and the refusal",
            "Recomputing what the fund is worth means pricing every holding against the market. "
            "If any one of them has no quote, the write is refused and the last value the book "
            "could stand behind is left in place.")
    d.box(8, 26, 168, 50, "mark to market", "operator asks for it", cls="bx3",
          tip="the only moment a new fund value is recorded")
    d.box(212, 26, 196, 50, "quote every holding", "live market data", cls="bx1",
          tip="each position is priced against live market data")
    d.box(452, 26, 200, 50, "every one priced?", cls="bx2",
          tip="the gate: a partial answer is not an answer")
    d.arrow(176, 51, 210, 51, "ar1")
    d.arrow(408, 51, 450, 51, "ar1")
    d.arrow(552, 78, 512, 128, "ar1")
    d.arrow(540, 78, 148, 128, "ar2")
    d.label(566, 106, "yes", cls="ts")
    d.label(300, 96, "no", cls="ts")
    d.box(372, 132, 280, 48, "fund value written", "cash + \u03a3 (position market value)",
          cls="bx1", tip="the invariant the book is kept to")
    d.box(8, 132, 280, 48, "write refused", "no value recorded, none guessed", cls="bx2",
          tip="a missing quote produces a refusal, never a filled-in number")
    d.label(8, 200, "positions are derived from an append-only trade ledger, not stored", cls="tm")
    d.label(8, 218, "each trade stamps the FX rate of its own trade date, so it cannot drift",
            cls="tm")
    return "dia-mark", d


def d_nav() -> tuple[str, Dia]:
    d = Dia(220, "Unitisation, and the ledger invariant",
            "Money paid in is converted to units at today's price per unit. The fund's value "
            "always equals its cash plus the market value of its positions.")
    d.box(8, 30, 140, 50, "money in", "€ deposit", cls="bx3", tip="a member deposits")
    d.box(190, 30, 150, 50, "price per unit", "value ÷ units", cls="bx1",
          tip="net asset value per unit, computed at the moment of the deposit")
    d.box(382, 30, 150, 50, "units issued", "deposit ÷ price", cls="bx1",
          tip="the member is issued units at that price")
    d.arrow(150, 55, 188, 55)
    d.arrow(342, 55, 380, 55)
    d.add('<rect x="8" y="112" width="524" height="50" rx="6" class="bx bx2"/>')
    d.label(270, 132, "fund value  =  cash  +  Σ (position market value)", cls="t", anchor="middle")
    d.label(270, 150, "checked on every write — the ledger cannot drift", cls="ts", anchor="middle")
    d.label(8, 190, "money is held as exact decimals and written as text, so nothing rounds", cls="tm")
    d.label(8, 206, "withdrawals redeem units at the price of the day, by the same arithmetic", cls="tm")
    return "dia-nav", d


def d_ssl() -> tuple[str, Dia]:
    d = Dia(230, "The self-supervised pipeline",
            "A model learns structure from a large pile of unlabelled sensor data, is then "
            "fine-tuned on the small labelled set, and is finally tested on people it has never "
            "seen.")
    d.box(8, 26, 176, 58, "unlabelled sensor data", "pretraining", cls="bx3",
          tip="learn the shape of the data without labels")
    d.box(240, 26, 160, 58, "small labelled set", "fine-tuning", cls="bx1",
          tip="labels are expensive; only a small set exists")
    d.box(456, 26, 196, 58, "held-out person", "leave-one-subject-out", cls="bx2",
          tip="tested on a person never seen in training — the only question that matters")
    d.arrow(186, 55, 238, 55, "ar1")
    d.arrow(402, 55, 454, 55, "ar2")
    d.label(8, 116, "repeated for each of 22 people in turn, then pooled", cls="tm")
    d.add('<rect x="8" y="132" width="644" height="76" rx="6" class="bx dash"/>')
    d.label(24, 154, "six architectures compared this way:", cls="t")
    d.label(24, 174, "SimCLR · DeepConvLSTM · SelfHARModel · SelfPAB · XGBoost · MOMENT", cls="ts")
    d.label(24, 194, "spread 0.880 to 0.843 — a Friedman test says that ordering is noise", cls="ts")
    return "dia-ssl", d


def d_orchestrator() -> tuple[str, Dia]:
    d = Dia(300, "The orchestrator topology",
            "One orchestrator holds the plan. It delegates reading and implementation to "
            "subagents that fan out in parallel, each with its own model tier and permission "
            "scope, and returns conclusions rather than file contents.")
    d.box(240, 14, 180, 46, "orchestrator", "strongest model", cls="bx1",
          tip="owns the plan and the judgement calls; deliberately keeps its own context light")
    d.box(20, 14, 190, 46, "context files", "conventions · hard rules", cls="bx3",
          tip="per-repo and per-agent context: structure, conventions, what must never be touched")
    d.arrow(212, 37, 238, 37, "ar1")
    agents = [("explore", "fast · read-only", 20), ("implement", "mid · write, no git", 180),
              ("review", "strong · read-only", 340), ("verify", "fast · read-only", 500)]
    for label, sub, x in agents:
        d.box(x, 116, 140, 48, label, sub, cls="bx1", tip=f"{label}: {sub}")
        d.arrow(330, 62, x + 70, 112, "ar1")
        d.arrow(x + 70, 166, 330, 208, "ar2")
    d.box(240, 210, 180, 42, "barrier", "only where earned", cls="bx2",
          tip="a barrier is used only when a stage genuinely needs every prior result at once")
    d.arrow(330, 254, 330, 274, "ar2")
    d.box(240, 274, 180, 22, "human gate → merge", cls="bx2",
          tip="anything irreversible or public stops here")
    d.label(20, 228, "results return as conclusions,", cls="tm")
    d.label(20, 244, "not file dumps", cls="tm")
    return "dia-orchestrator", d


def d_dispatch() -> tuple[str, Dia]:
    d = Dia(250, "The dispatch ladder",
            "Task difficulty decides the model tier and the reasoning effort. Mechanical work "
            "goes to fast cheap models; the strongest model is reserved for architecture, "
            "ambiguous debugging and adversarial review.")
    rows = [("mechanical", "renames · greps · formatting · boilerplate", "fast model, low effort", "bx3"),
            ("standard", "implement a described change · write tests", "mid model, medium effort", "bx1"),
            ("hard", "architecture · ambiguous debugging · review", "strongest model, high effort", "bx2")]
    for i, (k, ex, tier, cls) in enumerate(rows):
        y = 30 + i * 66
        d.box(8, y, 120, 46, k, cls=cls, tip=f"{k}: {ex}")
        d.label(140, y + 20, ex, cls="ts")
        d.label(140, y + 36, tier, cls="t")
        d.arrow(130, y + 23, 136, y + 23)
    d.label(8, 232, "the orchestrator makes this call per task, not once per session", cls="tm")
    return "dia-dispatch", d


def d_context() -> tuple[str, Dia]:
    d = Dia(252, "Context budget over a session",
            "Conceptual, not measured. An orchestrator that reads everything itself fills its "
            "context and degrades; one that delegates reading and receives summaries stays sharp "
            "for far longer.")
    x0, y0, x1, y1 = 56, 30, 620, 180
    d.add(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" class="ar"/>')
    d.add(f'<line x1="{x0}" y1="{y1}" x2="{x0}" y2="{y0}" class="ar"/>')
    d.add(f'<path d="M{x0} {y1} Q260 {y1 - 130} {x1} {y0 + 6}" fill="none" '
          f'stroke="var(--c2)" stroke-width="2"/>')
    d.add(f'<path d="M{x0} {y1} Q320 {y1 - 26} {x1} {y1 - 54}" fill="none" '
          f'stroke="var(--c1)" stroke-width="2"/>')
    d.label(x1 - 6, y0 + 2, "reads everything itself", cls="ts", anchor="end")
    d.label(x1 - 6, y1 - 60, "delegates reading", cls="ts", anchor="end")
    d.label(x0 - 6, y0 + 6, "full", cls="ts", anchor="end")
    d.label(x0 - 6, y1, "empty", cls="ts", anchor="end")
    d.label((x0 + x1) / 2, y1 + 20, "session length →", cls="ts", anchor="middle")
    d.label(8, 228, "CONCEPTUAL — the shape of the problem, not measured data", cls="t")
    d.label(8, 245, "the failure mode is gradual and invisible, so it is designed against up front",
            cls="tm")
    return "dia-context", d


def d_permissions() -> tuple[str, Dia]:
    d = Dia(240, "Permissions and gates",
            "Each agent class gets the narrowest scope that lets it work. Anything irreversible "
            "or public stops at an explicit human gate.")
    cols = [("read", 250), ("write", 330), ("git", 410), ("publish", 500)]
    for c, x in cols:
        d.label(x, 26, c, cls="ts", anchor="middle")
    rows = [("explorer", ["yes", "no", "no", "no"]),
            ("implementer", ["yes", "yes", "no", "no"]),
            ("reviewer", ["yes", "no", "no", "no"]),
            ("me", ["yes", "yes", "yes", "yes"])]
    for i, (name, vals) in enumerate(rows):
        y = 44 + i * 34
        d.box(8, y, 210, 26, name, cls="bx1" if i < 3 else "bx2")
        for (c, x), v in zip(cols, vals):
            d.label(x, y + 17, v, cls="t" if v == "yes" else "ts", anchor="middle")
    d.add('<rect x="470" y="38" width="60" height="140" rx="6" class="bx bx2 dash"/>')
    d.label(8, 200, "the rule: push · deploy · delete · publish → a human gate", cls="tm")
    d.label(8, 218, "for this site: nothing goes live without my review", cls="tm")
    return "dia-permissions", d


# ---- homepage figures -------------------------------------------------------
# These stretch instead of scaling: x positions are percentages and y positions
# are pixels, so the lettering is the same size on a phone and on a desktop.

FLUID_STYLE = (
    ".fb{fill:none;stroke:var(--fig-line);stroke-width:1}"
    ".fl{stroke:var(--fig-line);stroke-width:1}"
    ".fa{stroke:var(--accent);stroke-width:1.5}"
    ".fd{stroke-dasharray:3 4}"
    ".ff{fill:var(--accent)}.fg{fill:var(--fig-line)}"
    ".ft{font:15px var(--sans);fill:var(--ink)}"
    ".fh{paint-order:stroke;stroke:var(--plane);stroke-width:6px}"
    ".fs{font:12px var(--mono);fill:var(--ink-3)}"
)


class Fluid(Dia):
    def node(self, x, y, w, label, sub="", cls="fb") -> None:
        """A box; x and w in percent, y in pixels. 40px tall, or 58 with a second line."""
        h = 58 if sub else 40
        self.add(f'<rect x="{x}%" y="{y}" width="{w}%" height="{h}" class="{cls}"/>')
        self.label(f"{x + w / 2:g}%", y + 25, label, "ft", "middle")
        if sub:
            self.label(f"{x + w / 2:g}%", y + 45, sub, "fs", "middle")

    def rule(self, x1, y1, x2, y2, cls="fl", head=False) -> None:
        end = ' marker-end="url(#fh)"' if head else ""
        self.add(f'<line x1="{x1}%" y1="{y1}" x2="{x2}%" y2="{y2}" class="{cls}"{end}/>')

    def render(self, slug: str) -> str:
        head = ('  <defs><marker id="fh" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" '
                'markerHeight="8" markerUnits="userSpaceOnUse" orient="auto">'
                '<path d="M1 1 L7 4 L1 7" fill="none" stroke="var(--fig-line)"/></marker></defs>\n')
        return (f'<svg width="100%" style="height:{self.h}px" role="img" '
                f'aria-labelledby="dt-{slug} dd-{slug}" xmlns="http://www.w3.org/2000/svg">\n'
                f'  <title id="dt-{slug}">{esc(self.title)}</title>\n'
                f'  <desc id="dd-{slug}">{esc(self.desc)}</desc>\n{head}'
                f"  <style>{FLUID_STYLE}</style>\n" + "\n".join(self.p) + "\n</svg>")


def d_home_protocol() -> tuple[str, Dia]:
    d = Fluid(161, "The three roles in agent-research-protocol",
              "An orchestrator directs a worker and a reviewer. The worker's output goes to the "
              "reviewer, which is read-only.")
    d.node(27, 1, 46, "Orchestrator")
    d.rule(50, 41, 50, 68)
    d.rule(21, 68, 79, 68)
    d.rule(21, 68, 21, 99, head=True)
    d.rule(79, 68, 79, 99, head=True)
    d.node(0.3, 101, 41.4, "Worker", "does the work")
    d.node(58.3, 101, 41.4, "Reviewer", "read-only", "fb fa")
    d.rule(41.7, 130, 57.8, 130, head=True)
    return "dia-home-protocol", d


def d_home_forecast() -> tuple[str, Dia]:
    d = Fluid(228, "AI forecasters kept apart from the market price",
              "Each question has an AI forecast and a market price. A dashed line keeps them apart: "
              "the forecasters never see the price. The two are then scored against each other.")
    d.node(27, 1, 46, "Question")
    d.rule(50, 41, 50, 60)
    d.rule(21, 60, 79, 60)
    d.rule(21, 60, 21, 83, head=True)
    d.rule(79, 60, 79, 83, head=True)
    d.node(0.3, 85, 41.4, "AI forecasters", "every night")
    d.node(58.3, 85, 41.4, "Market price", "out of sight")
    d.rule(50, 74, 50, 154, "fa fd")
    d.rule(21, 143, 21, 168)
    d.rule(79, 143, 79, 168)
    d.rule(21, 168, 79, 168)
    d.rule(50, 168, 50, 185, head=True)
    d.node(27, 187, 46, "Score")
    return "dia-home-forecast", d


def d_home_rates() -> tuple[str, Dia]:
    """The dissertation's quiet and busy rates, exactly as it reports them.

    Section 6.6, p.78: a near-silent quiet state at about 0.04 price moves a minute
    and a busy state 27 times faster. The dissertation gives no interval for these
    two population values, so the chart draws none. A log scale, because the two
    rates are 27 times apart: on a linear one the quiet value is a dot on the axis.
    """
    q = 0.04                 # p.78: "~0.04 events/min"
    ratio = 27               # p.78: "a hot state 27x faster"
    b = q * ratio
    lo, hi = math.log10(0.01), math.log10(3)
    pct = lambda v: round((math.log10(v) - lo) / (hi - lo) * 100, 2)
    d = Fluid(188, "How often prices move in quiet and busy spells",
              f"A dot plot on a log scale, from the dissertation (p. 78). In a quiet spell prices "
              f"move about {q:.2f} times a minute. A busy spell is {ratio} times faster.")
    for t in (0.01, 0.1, 1):
        x = max(pct(t), 0.2)
        d.rule(x, 6, x, 138, "fl fd")
        d.label(f"{x:g}%", 157, f"{t:g}", "fs", "middle" if t > 0.01 else "start")
    # the busy label ends at its dot: centred, it would run off a 320px screen
    for y, name, v, cls, anchor in ((46, f"Quiet, about {q:.2f}", q, "fg", "middle"),
                                    (112, f"Busy, {ratio} times faster", b, "ff", "end")):
        d.add(f'<circle cx="{pct(v)}%" cy="{y}" r="6" class="{cls}"/>')
        d.label(f"{pct(v)}%", y - 16, name, "ft fh", anchor)
    d.label("0", 180, "price moves per minute, log scale", "fs")
    return "dia-home-rates", d


# ---- /building ---------------------------------------------------------------

def d_catches() -> tuple[str, Dia]:
    """Where the seven catches came from. The split is in the case study's text."""
    rows = [(3, "A reader with no stake"), (2, "Me, reading the output"),
            (1, "The worker, checking again"), (1, "Someone with the answer key")]
    d = Fluid(len(rows) * 40, "Who caught the seven errors",
              "Of seven catches that changed a result, three came from a reader with no stake in "
              "the work, two from me, one from the worker running its own scan again, and one from "
              "someone holding the answer key.")
    for i, (n, who) in enumerate(rows):
        y = 20 + i * 40
        for k in range(n):
            d.add(f'<circle cx="{8 + k * 20}" cy="{y}" r="6" class="{"ff" if i == 0 else "fg"}"/>')
        d.label("74", y + 5, who, "ft")
    return "dia-catches", d


def d_collect() -> tuple[str, Dia]:
    return chain("dia-collect", "The data pipeline",
                 "Streaming collectors record every order-book change for the 250 most active markets. "
                 "Every gap is logged and masked rather than filled, and the audited result is a set of "
                 "nested panels of 105, 206 and 318 markets.", [
        ("Streaming collectors", "250 markets, every book change", False, ""),
        ("Gap audit", "every gap logged, never filled", True, ""),
        ("Panels", "105 → 206 → 318 markets", False, ""),
    ])


# ---- project pages -------------------------------------------------------------
# One vertical chain per project: boxes top to bottom, an arrow between each, and
# an optional note beside an arrow. Fluid, so it fits a phone without scrolling.

def chain(slug: str, title: str, desc: str, steps: list[tuple]) -> tuple[str, Dia]:
    """steps: (label, sub, accent, note). `note` sits beside the arrow INTO the box;
    a note starting with "~" draws that arrow dashed (a gate, not a hand-off)."""
    gap, y, rows = 34, 1, []
    for label, sub, accent, note in steps:
        rows.append((y, label, sub, accent, note))
        y += (58 if sub else 40) + gap
    d = Fluid(y - gap + 1, title, desc)
    for i, (y, label, sub, accent, note) in enumerate(rows):
        if i:
            top = rows[i - 1][0] + (58 if rows[i - 1][2] else 40)
            dashed = bool(note) and note.startswith("~")
            d.rule(50, top, 50, y - 2, "fa fd" if dashed else "fl", head=not dashed)
            if note:
                d.label("53%", (top + y) / 2 + 4, note.lstrip("~"), "fs")
        d.node(14, y, 72, label, sub, "fb fa" if accent else "fb")
    return slug, d


def d_aifc() -> tuple[str, Dia]:
    return chain("dia-aifc", "How the AI forecasters run each night",
                 "Open Polymarket markets are screened into a cohort 32 to 60 days from closing. "
                 "A search guard blocks 39 betting and prediction-market sites. Ten independent AI "
                 "passes search the web without the price, are averaged and calibrated, and the "
                 "forecast is saved with the price before the outcome exists. Scoring waits for the "
                 "frozen analysis plan.", [
        ("Open markets", "Polymarket, read daily", False, ""),
        ("Cohort", "32–60 days to close, sampled", False, "enrol"),
        ("Search guard", "39 betting sites blocked", True, "nightly"),
        ("10 AI passes", "web search, never the price", False, ""),
        ("Average, then calibrate", "mean, fixed Platt", False, ""),
        ("Saved record", "before the outcome exists", False, ""),
        ("Score against the price", "Brier, net of costs", False, "~plan frozen first"),
    ])


def d_omina() -> tuple[str, Dia]:
    return chain("dia-omina", "How a call moves through Omina",
                 "A member places an order. Orders are matched by price, "
                 "then time, between members only. The points for a buy are held in escrow, every "
                 "movement of points is written to a hash-chained ledger, and markets settle from a "
                 "named source.", [
        ("Member", "1,000 pts each season", False, ""),
        ("Order book", "price, then time; members only", False, "order"),
        ("Escrow", "points set aside for the order", False, "match"),
        ("Points ledger", "hash-chained, closed list", True, ""),
        ("Settlement", "1 pt per right share", False, "resolve"),
    ])



def d_msc() -> tuple[str, Dia]:
    return chain("dia-msc", "From the order-book feed to a held-out score",
                 "Every order-book change for the 250 most active markets is recorded. Gaps are logged and "
                 "masked, price moves are counted per minute across 318 markets, a ladder of models is "
                 "fitted, and each is scored on markets it did not see, with specifications committed "
                 "before results.", [
        ("Order-book stream", "250 markets, ms timestamps", False, ""),
        ("Gap audit", "logged and masked", True, ""),
        ("Price moves per minute", "318 markets, 4.03M bins", False, ""),
        ("Model ladder", "constant rate up to neural", False, ""),
        ("Held-out score", "log score in nats, by market", False, "~spec committed first"),
    ])


def d_pmrs() -> tuple[str, Dia]:
    return chain("dia-pmrs", "The research system, from venue to test",
                 "A selector picks the 250 most active markets every 30 minutes. Streaming collectors in "
                 "three shards record every book change, logging every gap. Daily Parquet files are "
                 "mirrored to verified cloud storage, the book is rebuilt with only two-sided quotes kept, "
                 "and gap-masked panels feed models and cost-aware tests whose specifications were "
                 "committed first.", [
        ("Market selector", "top 250, every 30 min", False, ""),
        ("Streaming collectors", "3 shards: 200 / 200 / 100", False, "market list"),
        ("Gap audit", "shard, reason, start, end", True, ""),
        ("Daily Parquet files", "~2.4 GB of changes a day", False, ""),
        ("Verified cloud copy", "size + MD5 checked first", False, ""),
        ("Book replay", "two-sided quotes only", False, ""),
        ("Masked panels", "gaps excluded, never filled", False, ""),
        ("Models and tests", "costs, bootstrap, BH", False, "~spec committed first"),
    ])


def d_arp() -> tuple[str, Dia]:
    return chain("dia-arp", "One piece of work under the protocol",
                 "The operator writes a contract in which every criterion starts as a fail. The "
                 "orchestrator dispatches a seven-field brief to a worker, which runs it exactly or stops. "
                 "A read-only evaluator grades the artifact against the contract, a script refuses any "
                 "pass without evidence or graded by the doer, and a separate session reads the work "
                 "before anything irreversible.", [
        ("Contract", "every criterion starts FAIL", False, ""),
        ("Orchestrator", "plans, dispatches, never does", False, ""),
        ("Worker", "runs the brief or stops", False, "7-field brief"),
        ("Evaluator", "read-only, fresh context", True, "artifact + contract"),
        ("criteria-check.sh", "refuses self-graded passes", False, ""),
        ("Outside reader", "separate session, never fixes", False, "~before it leaves"),
    ])

DIAGRAMS = [d_pipeline, d_two_state, d_tiers, d_mark, d_nav, d_ssl,
            d_orchestrator, d_dispatch, d_context, d_permissions,
            d_home_protocol, d_home_forecast, d_home_rates, d_catches, d_collect,
            d_aifc, d_omina, d_msc, d_pmrs, d_arp]


def build() -> dict[str, str]:
    out = {}
    for fn in DIAGRAMS:
        slug, d = fn()
        markup = d.render(slug)
        try:
            ET.fromstring(markup)
        except ET.ParseError as exc:
            raise SystemExit(f"diagram {slug} is not well-formed XML: {exc}") from exc
        path = SITE / "figures" / f"{slug}.svg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markup + "\n", encoding='utf-8', newline='\n')
        # These are drawn 660 wide, so on a phone they scroll instead of shrinking
        # their lettering. The fluid ones fit any width as they are.
        out[slug] = markup if isinstance(d, Fluid) else (
            f'<div class="scroll" role="region" aria-label="{esc(d.title)}" tabindex="0">'
            f'{markup}</div>')
        print(f"  built {slug} ({len(markup):,} bytes)")
    return out


def inject(diagrams: dict[str, str]) -> list[str]:
    changed = []
    for page in sorted(SITE.rglob("*.html")):
        text = original = page.read_text(encoding='utf-8')
        for m in re.finditer(r"<!-- DIAGRAM:([\w-]+) -->.*?<!-- /DIAGRAM:\1 -->", text, re.S):
            slug = m.group(1)
            if slug not in diagrams:
                print(f"  ! {page.name}: no diagram named {slug}", file=sys.stderr)
                continue
            text = text.replace(
                m.group(0),
                f"<!-- DIAGRAM:{slug} -->\n{diagrams[slug]}\n<!-- /DIAGRAM:{slug} -->")
        if text != original:
            page.write_text(text, encoding='utf-8', newline='\n')
            changed.append(str(page.relative_to(SITE)))
    return changed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    before = {p: p.read_bytes() for p in SITE.glob("figures/dia-*.svg")}
    diagrams = build()
    for p in inject(diagrams):
        print(f"  inlined into {p}")
    if args.check:
        after = {p: p.read_bytes() for p in SITE.glob("figures/dia-*.svg")}
        if before != after:
            print("STALE: diagrams changed", file=sys.stderr)
            return 1
        print("check: diagrams are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
