# WHY: lib/hashi_anchor.py

> Rationale for decisions in `tomo/scripts/lib/hashi_anchor.py` (spec 051 T1.1, `/amend`).
> The module reads a filed note the way Hashi 0.34.4 reads it, so the anchor, the section
> and the fingerprint `/amend` writes into an instruction set are the ones Hashi resolves.
> No Kado, no clock, no file I/O.

## WHY a Mirror of Hashi at All

`/amend` proposes an insert into, or a replace of, one section of a filed note. Hashi
applies it later, inside `vault.process`, and resolves the heading anchor itself. If Tomo
reads a heading, a section boundary or a fence differently from Hashi, the user approves
one section and Hashi changes another, or Hashi answers `anchor not found` after the user
has already reviewed the proposal. So every check `/amend` runs before Deliver (missing or
duplicate heading, marked section, draft that would break the structure) runs on Hashi's
reading of the note, not on a CommonMark reading.

The mirror reuses `review_hashi_text` (`split_lines`, `fenced_mask`, `hashi_headings`, `bare`)
and `review_md.section_end` and does not modify them: `/review`'s planners pin their
behaviour in their own suites. `hashi_anchor` adds only the two rules Hashi's PR #222
(released in 0.34.4) introduced and `/review`'s mirror predates:

- **One trailing `\r` per line is ignored** when a heading is parsed (`parseHeadings` runs
  `replace(/\r$/, "")`). A CRLF note therefore has the same headings as its LF twin and is
  amendable. `review_hashi_text.hashi_headings` still treats `## X\r` as no heading, so
  `headings()` strips the `\r` before calling it.
- **Frontmatter is skipped.** `nonBodyLineMask` marks a leading `---` line through the next
  `---` line, delimiters included; a YAML `# comment` is no heading any more. The test is
  `trimEnd()` — trailing whitespace only — so `"  ---"` on line 0 is not frontmatter, and a
  first `---` with no closing line is body. The frontmatter lines are not blanked before the
  fence mask: Hashi computes the fence mask over all lines and only then adds the
  frontmatter, so a fence opener inside the frontmatter still toggles.

`non_body_mask` is that rule for every reader that must skip what is no note body: `tracker_values` (callout
sections) and `relationship_lines` (marker lines and the `[!connect]` callout). `frontmatter_close` is public
because `relationship_lines` also looks for a property inside the frontmatter, which the mask cannot tell from
a fence.

When Hashi's parser changes, this mirror changes with it.

## WHY `bare()` Duplicates (Deliberately Conservative)

Hashi resolves an anchor by exact text, so `## X` and `## X ##` are two different headings
to it (`X` and `X ##`). `locate` compares through `bare()` anyway and reports both as a
`duplicate`. A user who names the section `X` cannot tell the two apart in Obsidian's
reading view, and a proposal that lands under the "wrong" one is worse than a refusal that
asks them to rename one heading. `/review`'s `_first` makes the same comparison.

## WHY Exact Bytes for the Fingerprint, and Never `str.splitlines()`

`section_fingerprint` is the `expected_section_sha256` of a `replace_section` (ADR-2): Hashi
recomputes it over the section it resolved and refuses the replace on any mismatch. Both
sides must therefore hash the same bytes. The section lines come from `split("\n")` — the
split Hashi does — with the last empty element after a final newline dropped and one
trailing `\r` removed per line, joined by `"\n"`. Nothing else is normalised: any change by
the user since the proposal is meant to refuse (PRD Rule 2).

The `\r` rule, the join and the hash live in `guard_text.block_sha256` (spec 052), which the
block guards share; `section_fingerprint` only picks the section. It passes the raw lines, not
`hashi_lines`: both drop one `\r`, so together they would hash `x\r\r` as `x`, where Hashi
hashes `x\r`.

`str.splitlines()` is never used in the module. It also splits on `\x0b`, `\x0c`,
`\x1c`–`\x1e`, `\x85`, U+2028 and U+2029, so a note holding one of them would yield a
different section span and a different hash than Hashi, and every replace on it would fail.
A source-level test fails if `splitlines(` appears in the module.

`section_body` returns the raw lines joined by `"\n"` (a CRLF note keeps its `\r`); only the
fingerprint drops them, as ADR-2 defines.

## WHY a Whole-Note `block_present` (Deliberately Stricter)

Hashi 0.34.4 skips an insert whose block already sits in the target section. `/amend`'s
check runs over the whole note (PRD F3-AC6): text that already exists anywhere in the note
is almost always a mistake the user wants to hear about before Deliver. Lines are compared
with one trailing `\r` removed on both sides, so a CRLF note still matches an LF draft. The
draft's leading and trailing blank lines are not part of the block.

`already-present` is `block_present` alone — whole consecutive lines, never a substring.
PRD F3-AC6 means "word for word" as whole lines: a substring match refused the one-word draft
`Ja` because the note held `Jahr`.

## WHY Marked Sections Count Fenced Lines

`marked` (ADR-7) refuses a section holding a line that starts with `%% tomo-`, `%% tomo:` or
`%% /tomo:` at column 0 — `/review`'s start and end markers. A section holding only the end
marker counts too: `/review`'s block can start above a sub-heading and end inside it.
Fenced lines are not excluded: refusing one section too many is harmless, letting `/amend`
delete or bury a `/review` marker is not.

`has_marker` is the same test for any lines. `/connect` asks it for the whole note (spec 053).

## WHY the Draft Findings Look Like This

`draft_findings` returns `template_syntax._finding`'s shape (`check`, `status: "FAIL"`,
`detail`, `fix`) so the `stage` refusal reads like `/note`'s. `detail` names the class and a
1-based draft line number, never the draft text: the findings travel into JSON the model
reads and into logs. A blank draft is the only finding, the other checks need text.

- `heading-level`: a heading in the draft at the anchor's level or higher would end the
  section early and move every following line into a new section. Draft headings are read
  with Hashi's heading rule (one `\r` ignored) but without the frontmatter skip: the draft is
  spliced into the middle of a note, where `---` is no frontmatter.
- `open-fence`: an odd number of fence toggles would fence the rest of the note. The line
  named is the opener of the fence left open: the last line `fenced_mask` marks with the fence
  closed just before it. "Marked, previous line unmarked" is not enough — adjacent blocks
  (```` ``` ```` closing, ```` ``` ```` opening on the next line) leave no unmarked line between
  them and would name the first block's opener. The parity
  is read from `fenced_mask` over the draft plus one empty line, so the module needs no copy
  of Hashi's fence regex.
- `templater`: Templater processes the readable inbox file on creation; `<%` is refused,
  never escaped (ADR-6). The check is `"<%" in content`: `template_syntax.TEMPLATER_RE`
  only matches text that already holds `<%`, so it would add nothing.

## WHY One Whitespace Rule for "Blank" (`is_blank`, `block_lines`)

A line is blank when nothing is left after stripping ECMAScript's whitespace
set (`review_hashi_text.JS_WS`), which is how Hashi trims. Python's `str.strip()`
reads a different set: it strips `\x1c`–`\x1f` (JavaScript does not) and keeps
U+FEFF (JavaScript strips it). Before T1.F, `hashi_anchor` used `strip()` and
`amend_set` used `JS_WS`, so a draft line of `\ufeff` or `\x1c` could be part of
the block that `block_present` looked for and not of the block `amend_set`
emitted, or the other way round. The `already-present` answer then described a
different block from the one the user approves.

`hashi_lines`, `is_blank` and `block_lines` are therefore public, and `amend_set`
imports them rather than keeping its own copies. The block that is checked for
presence is the block that is emitted. The `blank` draft finding uses the same
rule: a draft whose block is empty is blank.

## WHY `occurrences` Counts Exact Text While `locate` Compares `bare` (spec 051 T3.5)

Hashi 0.34.4+ fails `insert_under_marker` and `replace_section` with `ambiguous anchor: heading '<text>'
occurs N times` when `parseHeadings(...).filter(h => h.heading === value).length > 1` (Hashi 0.35.0
`insertUnderMarker.ts`, `replaceSection.ts`). That is an exact compare on the text with closing hashes kept,
at any level, with fenced and frontmatter lines skipped and one trailing `\r` ignored. `occurrences(text,
value)` is that count over `headings(text)`, nothing more.

`locate` stays `bare` for /amend: /amend emits the found heading's own text, so refusing `## X` beside
`## X ##` is a deliberate extra caution there. The other producers emit a value that is fixed before the note
is looked at (a tag handler's configured marker, /review's first match of its configured anchor), and for
them `locate` would answer wrongly both ways: `found` for a note holding only `## Captures ##` while Hashi
finds no `Captures`, and `duplicate` for `## X` + `## X ##` while Hashi resolves `X` to the one heading.
They ask `occurrences` of the exact value they emit: 0 is missing, more than 1 is ambiguous (owner decision,
T3.5 Q1: never refuse what Hashi resolves).

## WHY `body_headings` and `mirrors_agree` Live Here (spec 051 T3.5)

`/review`'s off-limits gate still reads `review_hashi_text`. That mirror differs from Hashi on two inputs: a
`#` line in the leading frontmatter, and a heading line ending in `\r`. `body_headings(lines)` is
`review_hashi_text.hashi_headings` with this module's frontmatter rule applied. `headings(text)` is
`body_headings` of the lines with one `\r` removed each, so the two mirrors share one parse and only the `\r`
sets them apart. `mirrors_agree(text)` compares the two lists as (line, level, text). While off-limits rows
exist, `/review` refuses every landing unless it holds, and the gate keys `body_headings`
(docs/tomo/scripts/lib/review_section_plan.md, "WHY One Whole-Note Agreement Check While Off-Limits Rows
Exist"). The frontmatter rule lives in this module, so the helper does too: both `/review` planners call this
one place.

The check compares parsed headings, not lines. A line-based test ("a body line ends in `\r`") would refuse a
CRLF line inside a fence, which neither mirror reads as a heading (pinned by a test). It would refuse more and
catch no disagreement the comparison misses, since the two lists can differ only on a body line ending in
`\r`. The frontmatter is dropped on both sides: Hashi never reads a frontmatter `# comment` as a heading, and
the gate keys `body_headings`, so such a line is no disagreement. Comparing `review_hashi_text`'s whole list
instead refused every note with such a line while off-limits rows existed.
