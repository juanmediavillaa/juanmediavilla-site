# Content rules

These bind anyone editing this site, human or agent. If a change would break one, don't make the
change.

**This repository is public.** A rule, a comment, a file name or a commit message is published as
surely as a page is. Write every rule so that it governs without disclosing what it protects.

## 1. Publishing is Juan's decision, every time

Never `git push`, and never merge to `main`, unless Juan asks for it in that same exchange. `main`
is the live site, and a revert removes the page, not the fact that it was published.

- Permission covers one change and ends when that change is published. It never carries forward.
- Commit locally as much as you like. When work is ready, say so, say what changed, and stop.
- A passing audit means the work is correct. It does not mean it may be published.
- If it isn't clear, don't push. The same goes for pull requests, releases and anything else public.

## 2. What this site is

A personal site: what Juan is building, reading and thinking about, in the first person, in plain
short sentences. It is not a pitch. The case studies, research pages, CV and glossary sit behind it
for anyone who wants the detail.

- **Juan's words are Juan's.** If a page needs a feeling, an opinion, a memory or a reason that Juan
  has not given, put a visible placeholder in its place: `[JUAN: the question]`, with class `todo`.
  Never write it for them, and never turn a guess into a statement.
- Quotation marks mean the exact words.
- Every placeholder is gone before a page is published.

## 3. No invented facts, and every number has a source

A factual statement goes on the site only if it comes from one of these:

- something Juan said;
- a file in this repository, such as `data/*.csv`, `content/books/*.md` or the BSc thesis PDF;
- a committed result file from the research, or the MSc thesis text;
- a public page that was opened and checked, by URL.

If it can't be traced, it comes out. Never round a number into existence and never strengthen a
hedge. A summary may not claim more than the technical text it summarises.

### Current claims only

Publish only current, true, sourced claims. Don't publish personal weaknesses or correction
histories. Null results are findings and are framed as such.

Superseded figures are listed in `tools/audit.sh`, which fails if one appears on a page. The archive
is **~1.05 TB as of August 2026**, and always carries that date.

### Wording the evidence does not support

- "Belief consensus" as an identified mechanism, or "self-excitation" as identified. Say
  *consistent with*. "Near-critical" needs the bias caveat.
- "Founder" or "startup" for ResolveIt (the five-person venture from the TU Delft minor) or
  Alphatrack (a solo side product).
- More about `agent-research-protocol` than its own README claims for it.

## 4. Grades

- MSc: Merit. MSc dissertation: Distinction. BSc: no grade shown. Nothing beyond these, and **no percentages**.
- The MSc grades appear only in an education entry, on About and the CV. **The dissertation grade is
  never a headline, a stat, a label above a title, or part of a link preview.**

## 5. Never publish

None of these, in any form: text, alt text, comments, file names, commit messages, image metadata.

- Contact details other than the published email address, which stays entity-encoded.
- Home address or home area.
- Immigration status.
- Pay, or goals about money.
- Grades or marks beyond section 4.
- Job applications: where, when, and how they went. Interview practice and take-home tasks.
- Names of recruiters, contacts, friends, family or partners.
- Health, supplements, training or mood.
- Private reflections, unless Juan picks the exact line for the site.
- Investments: positions, tickers, prices paid, returns, accounts.
- Trading activity on any account.
- Anything about the people Juan builds with: names, roles, disagreements.
- Other companies' confidential or unpublished material.
- Screenshots of private tools.
- Student names, grades or work.

Colleagues and collaborators are not named. The MSc supervisor is named on the research pages only,
and never beside a grade.

## 6. Private code and data

- Private repositories are never linked. Three public ones may be: `agent-research-protocol` (how I
  work now), `fund-terminal` (synthetic data only) and `default-fail` (superseded, so only where the
  sentence is about the past).
- No hostnames, providers, addresses, keys, storage layout or private URLs.
- No raw market data. Aggregates and fitted results only, nothing finer than ten minutes, and never a
  venue's market identifier or a wallet address.
- No pricing or purchase path for the data portal, no self-reported Sharpe ratio, no user counts.
- How I Work describes a private knowledge vault. The method is public and the contents are not:
  quote its operating rules, never what is stored in it.

## 7. Figures

- A chart is drawn by a script in `tools/` from a real data file, and links that file. A diagram only
  shows what the text beside it supports.
- On the research and case-study pages a caption says what you're looking at, then its source.
  Results say whether they were frozen in advance, held out, or exploratory. For the MSc, the word is
  "specification freezing", never "pre-registered": the final dissertation avoids it (pp.60, 114).
- Every project page follows one order: what it is, the question, how it works, findings (each with
  its number and source), what it ruled out, scope and next steps, links.
- A log scale says it is one. Uncertainty is drawn where the data has it.
- An SVG takes its colours from the page (`var(--c1)`, `var(--ink-2)`), so one change to a token
  changes every chart. It is inlined for the same reason.

## 8. Design

Warm paper, deep ink and one accent, in one theme: light. No dark mode and no theme switch. A serif
for names and titles, a sans for reading, a mono for labels. Thin rules, two columns, real content. Calm: no cartoons, no colour bands, no badges, no
decorative motion.

- Chart colours are `--c1`, `--c2`, `--c3`, in that order. Any change is measured for contrast and
  colour-blind separation on the paper first.
- `--muted` and `--fig-line` are for lines and never carry text.
- A logo appears only beside the thing it names: the three universities in the education entries,
  Omina, and the GitHub mark beside open-source links. One image per logo, never a light/dark
  pair. Official colours, never recoloured, filtered, faded or blended. Every logo sits straight
  on the paper with its own transparency: no tile, box, border or background. Width comes from the
  file's own proportions, so nothing is squashed. The three university logos are sized for equal
  visual weight, not equal height (About: UCL 32px, Leiden 52px, TU Delft 41px; CV: 22, 36 and
  29px); Omina is 24px. On the CV a logo never shares a line with text. The GitHub mark is inline SVG in the colour of the
  surrounding text.
  Self-hosted, not printed (the small GitHub icons in text excepted), and never a hint of
  endorsement. No logos of companies Juan invests in or applies to.
  Book covers belong to the shelf.
- No text under 12px. A wide chart scrolls inside its own labelled box; the page never scrolls
  sideways.
- The menu is six links on one line, at every width.

## 9. Nothing from anyone else's server

No CDN, analytics, embeds, external images or hosted fonts. The fonts are in `assets/fonts/` with
their licences. JavaScript stays under 25 KB for the whole site, with no library, and only adds to a
page that already works without it.

## 10. Writing that lasts

On the research, case-study and book pages, name the period: "in Q2 2026", not "last quarter". "Now",
"Where it stands" and the essays on Thinking are the exceptions, because they say when they were written
or are meant to be kept up to date. Quotes stay exact.

On the technical pages, define a term where it first appears and link it to the glossary. A heading
says what was built or found. A null result is a finding and is stated as one, in a title or in the
text, never as an apology.

## 11. Before asking to publish

`bash tools/audit.sh` passes, no `[JUAN: …]` placeholder is left, and Juan has read the words.
