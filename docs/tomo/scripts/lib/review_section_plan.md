# WHY: lib/review_section_plan.py

> Rationale for decisions in `tomo/scripts/lib/review_section_plan.py`.
> The module plans one kept, mapped section of a `/review` delivery into an
> existing note (spec 046 T5.1; PRD F4-AC2, F4-AC3, F4-AC4, F5-AC1, F5-AC2,
> F5-AC3, F5-AC5; Rules 3, 4, 8, 9; SDD "Runtime View / Complex Logic",
> ADR-4, ADR-10, ADR-12). It says whether the section is inserted the first
> time, replaced between its own markers, or stopped for the user's choice.
> No Kado, no clock, no file I/O.

## WHY a Module of Its Own

`review_actions.py` plans the one "Tomo Review" section of spec 045 and is
past the size guide when the section planner was added (463 lines then; 413 since the splits). The section planner is a second
concern with its own rules — marker pairs, home ranges, the off-limits
landing, the Tomo Review range — and T5.2/T5.4 compose its plans with the
Tomo Review plan. It reuses the Hashi mirror in `review_hashi_text.py`
(`JS_WS`, `fenced_mask`, `hashi_headings`, `bare`, `split_lines`,
`marker_index`, `item_lines`) instead of copying it: one parse, so the two
planners can never disagree about where a heading or a marker is. The
mirror lived in `review_actions.py` until spec 046 T5.2; it moved out
because this module and `review_actions` imported each other and both were
at their size limits (docs/tomo/scripts/lib/review_hashi_text.md, "WHY a
Module of Its Own"). This module imports `review_hashi_text`, never
`review_actions`.

## WHY Tomo Mirrors Hashi's Parse and Stops Instead of Writing Blind

Hashi resolves a heading anchor by exact text, the first match at any level
(`anchorResolver.resolveHeading`, `sectionLocator.locateSection`), and
`replace_between_markers` counts marker lines over the whole note. Tomo
cannot see Hashi's apply; it can only predict it. So every decision is made
on the note exactly as Hashi will split, fence-mask and parse it, and every
case where the prediction is not unique is a stop the user answers (Rule 9):
a heading text that occurs twice is `section-ambiguous` even when the row's
(level, parent, occurrence) would tell them apart, because Hashi's anchor
would not. Writing blind risks the user's text; a stop costs one question.

## WHY Unique End Markers and Whole-Note Counts (ADR-4)

The block is `%% tomo:<id> <period> %%` … `%% /tomo:<id> <period> %%`. A
shared end marker would pair a block whose end the user deleted with the next
block's end and wipe the user's text between them. A start or end counted
other than exactly once, or in the wrong order, is `section-broken`; nothing
targets the note's later lines.

## WHY a Hidden Copy Is Broken (step 3b)

A marker line counts only unfenced, at column 0, equal after JavaScript's
`trimEnd`. A copy inside a fence, indented, quoted (`> `) or inside other
text is no marker for Hashi — but it shows the block was moved, pasted or
edited, and a replace would then act on the wrong pair or fail at apply
time. Any line that contains the marker text beyond the counted marker
lines therefore stops as `section-broken`. Containment, not equality: an
inline code span or a quote holding the marker is a copy too.

## WHY `rstrip(JS_WS)`, Not `rstrip()`

Hashi compares `line.trimEnd() === marker`. ECMAScript's whitespace set and
Python's differ: U+FEFF is trimmed by JavaScript and kept by Python;
U+0085 and U+001C–U+001F are trimmed by Python and kept by JavaScript. A
line ending in U+FEFF is a marker for Hashi, a line ending in U+0085 is not.
The mirror uses `JS_WS` so Tomo counts the same lines Hashi will.

## WHY Item Lines Are Escaped Against Markers

Item lines run through `review_hashi_text.item_lines` (ids stripped,
`neutralised`, bullet and continuation prefix). A prefixed line can never
equal a marker line, but it can contain one — an item quoting an earlier
block — and step 3b would then call the next run's block broken. So every
`%% tomo:` / `%% /tomo:` inside an item line becomes `%% tomo\:` /
`%% /tomo\:`: the text stays readable and no line contains a marker of any
section. The count joins `item_lines`' escaped count.

## WHY Home Ranges, Not "the Nearest Heading Above" (ADR-10)

An `end` block delivered before T6.3 sits after the mapped heading's last
subsection; the nearest heading above it is that subsection, not the mapped
heading. The re-run
therefore asks whether the block lies in the row's home: the mapped
heading's whole range for `end`, its range and its own body for `under`,
the gap above the mapped heading for `before`. A `before` home passes over
a whole Tomo Review section that ends directly above the mapped heading,
because a later spec 045 insert `before` the same anchor puts Tomo Review
between the block and its heading.

## WHY Placement Maps to Hashi's Words

`before` → Hashi `before` (at the heading line); `under` → Hashi `after`
(directly below the heading line, above the user's own text); `end` →
Hashi `inside` (at the end of the heading's section) when the heading has
no sub-headings, and Hashi `before` at the first sub-heading when it has
some (below). The insert content ends with a newline, which Hashi's split
turns into one blank line after the end marker — unless the note already
has a blank line at the insertion point (below); the replace content has no
trailing newline (the contract's "lines between the markers").

### WHY the Insert's Trailing Blank Line Depends on the Note (spec 046 T6.2)

Hashi inserts verbatim and adds nothing: `insertUnderMarker.ts:72` splits
`content` on `\n`, `:98` picks `insertAfter` (the heading line + 1,
`anchorResolver.ts:106`) for `after`, and `:110` hands the lines to
`spliceLines` (`blockInsert.ts:37-44`), which inserts them at the index
and keeps the note's own final newline. Hashi's own tests send content
without a trailing newline and get no blank line
(`test/unit/actions/insertUnderMarker.test.ts:30`, `:73-85`): separation
is the producer's job. So the blank line after the end marker is Tomo's
alone. Sent always, an `under` insert into the common shape `## Notes`,
blank line, text left two blank lines between the block and the user's
text — the blank Tomo sent plus the one already there. Since T6.2
`SectionPlan.blank_after` is false when the line at the insertion point
exists and is blank (after JavaScript's `trimEnd` whitespace, `JS_WS`):
the note's own blank line separates the block, and the result has one.
Everywhere else the blank line stays — before a heading (`before`, `end`
above the next heading, `under` a heading followed by a sub-heading) and
before text, where the block would otherwise run into the next line. At
the end of the file (`end` with no later heading) it stays too: the file
then ends with one empty line after the block, pinned as is. `block()`
and the `content` are built from the same list, so a new note spliced by
Tomo (`review_section_set.splice_blocks`) gets the same lines Hashi would
insert. The `replace_between_markers` content is untouched. Pinned per
layout in `tests/test_046_t6_2_carried_debt.py` against the reference
splice of `tests/test_review_section_plan.py`.

### WHY `end` Stops at the First Sub-heading (spec 046 T6.3, owner 2026-11-17)

`end` means the end of the heading's own text, not the end of its whole
section. Hashi's `inside` appends at the end of the section, which runs to
the next heading of the same or a higher level, so a heading with
sub-headings got its block after the last sub-section: in the joint run
`### In my own words` (four `####` children) received it below the last
question, `## Organisation` (children `### Planning`, `### Last Check`) at
the end of the file. Hashi has no "before the first sub-heading"
placement, and `after` at the heading would put the block above the
user's own text. So with sub-headings Tomo sends `before` at the first
sub-heading (the next heading in the note, deeper than the mapped one):
the block lands at the end of the parent's own body, and an empty body
puts it directly below the heading line with the one blank line after it,
before the sub-heading, as everywhere else. Without sub-headings `inside`
lands at the same place and stays.

The anchor is then the sub-heading's Hashi text, and Hashi takes the
first heading with that text. A sub-heading text that occurs more than
once in the note is `section-ambiguous` (Rule 9 applied to the anchor
actually sent), with the same choices as an ambiguous mapped heading.

The landing heading of such a block is the mapped heading itself, so an
off-limits last sub-section no longer stops `end`: nothing lands in it.
An off-limits first sub-heading does not stop it either: a `before` block
lands in the body of the heading above, the parent. Re-runs are
unchanged: `replace_between_markers` is scoped to the mapped heading,
whose range holds both the new position and the old one (a block an
earlier run left after the last sub-section is still home and is
replaced in place, not moved). The "Tomo Review" place keeps spec 045's
`inside` (the end of the whole section) — only a mapped row's `end`
changed.

## WHY Scope for `under`/`end`, None for `before`, Always on the Moved Path

With `scope`, Hashi checks that the markers lie in the range of the first
heading with that text and level — the same range Tomo checked. A `before`
block lies outside the mapped heading's range by definition; the markers are
unique in the whole note (steps 3–3b), so no scope is needed. A block the
user moved is replaced only with `--confirm-moved`, and then always scoped
to the heading it sits under, and only when that heading is Hashi's first
match by (text, level); a block in the preamble is never replaced.

## WHY the Landing Check Runs on the Note, Twice

Setup checks the template (`setup-input`), but the note may differ from it.
On a first delivery the check runs where the block would land (the heading
whose own body receives the insertion line); on a re-run where it actually
sits. The heading identity is rebuilt on the note's headings as
`review_mapping` builds it on the template (bare text, level, parent,
occurrence, ancestors) so `review_mapping.landing_off_limits` is the one
check for both. A level-1 heading or the preamble is never covered.
`place_off_limits` runs the same check on spec 045's Tomo Review placement
(`before` / `inside` an anchor), for T5.2. `review_off_limits` runs it on an
existing Tomo Review on a re-run — the heading above its marker and the
heading whose body holds that heading's line — because a re-run's replace
writes wherever the section sits now, mirroring this module's own re-run
rule (where it actually sits, not where it was planned).

## WHY a Section Never Lands In or At the Tomo Review Range (ADR-12)

Hashi runs every `insert_under_marker` before `replace_section`
(`planner.ts` `KIND_ORDER`). A section inserted inside the Tomo Review
range is wiped by that set's own Tomo Review replace. The range is the
heading above the spec 045 marker of this period, as `review_actions`
finds it (`review_hashi_text.marker_index`), to the next heading of the same or a higher
level. An insertion point strictly after that heading line and up to the
line after the range lands inside it; an insertion at the heading line
lands above it. For a new Tomo Review the caller passes its planned
insertion index (`review_at`); a section insert at the same index is
stopped, because the order of two inserts at one index decides which ends
up inside. A block already inside the range is stopped too (owner rule:
skip or Abort).

## WHY Choices Apply Only at the Stop That Offers Them

`skip` and `review` answer `section-missing` / `section-ambiguous`; `skip`
answers `section-broken`, `section-moved`, `block-in-review-section`;
`confirm-moved` answers `section-moved` (and a missing heading on a re-run
whose block is intact). A choice given where no stop arises changes
nothing: the section is planned as if no choice were given, so a stale
flag cannot drop or reroute a section that is fine. `landing-off-limits`
offers no choice (Rule 4): the user unticks the section or corrects the
setup. Whether a stale or unknown choice refuses is `review-instructions.py`'s
decision (T5.5: it refuses `choice-invalid`; docs/tomo/scripts/review-instructions.md,
"WHY Every Section Stop Refuses Until a Choice Answers It").

`SectionPlan.offers` names the choices a stop that stays offers, so the
output can list them next to the stop and the skill never offers one the
planner would ignore: the tuple the stop accepts, plus `confirm-moved` where
it opens another path — a missing heading whose intact block can be replaced
where it sits (below), and a block moved under a heading (`skip` or
`confirm-moved`; moved into the preamble only `skip`, never replaced
without a scope). `landing-off-limits` offers nothing. A choice that was
taken leaves `offers` empty: the section has no stop.

### WHY No `review` Beside an Intact Earlier Block (owner decision, T5.7)

One block per section and period (Rule 8, F5-AC5). When a re-run finds
exactly one start and one end marker of the section and period, in order,
but its mapped heading is gone (`section-missing`) or stands twice
(`section-ambiguous`), `review` would put the items into "Tomo Review" and
leave the earlier block where it is: two Tomo copies of one section for
the period. So with such a block `section-missing` offers `skip` and
`confirm-moved` (replace the block where it sits), `section-ambiguous`
only `skip`; `review` stays where no earlier block exists (a first
delivery). A `--section-choice <key>=review` given there is not taken and
`review-instructions.py` refuses it `choice-invalid`.

The gate is any earlier block material of the section and period, not
only an intact pair: a start marker alone, an end marker alone, a
duplicated pair, or a textual copy of either marker. A broken block
stays in the note just as an intact one does, so `review` beside it
would equally leave two Tomo copies of the section for the period. With
broken material `section-missing` and `section-ambiguous` offer `skip`
only — `confirm-moved` needs exactly one pair to replace, so only an
intact pair keeps it at `section-missing`. A hidden copy (fenced,
indented, quoted, inside other text) never reaches these steps: step 3b
stops it `section-broken` first, which offers `skip` only, as does a
broken block whose mapped heading is found.

### WHY `confirm-moved` Is Offered Only Where It Is Taken (spec 052 T2.5)

When the mapped heading was gone, every intact, unedited block used to offer `confirm-moved`. A block above the first
heading, under a heading that is there twice, around a heading, inside "Tomo Review" or in an off-limits section cannot
be replaced there. The answer ran into that next stop and came back as `choice-invalid`: the user read that the note
had changed and was asked the same question again. The planner now tries the answer on a copy of the plan and offers it
only when the block would be replaced, so the rules of the moved path stay in one place. Everywhere else `skip` is the
only choice, as beside a broken block.

## WHY Notices `block-replaced` and `block-moved-confirmed`

A replace overwrites whatever the user edited inside Tomo's block; the
preview says so (`block-replaced`). A confirmed moved block is replaced
where it now sits; the preview names that (`block-moved-confirmed`).

## WHY the Set-Level Steps Live in `review_section_set` (spec 046 T5.4)

Planning every row of a delivery, the new note's routing, `routed_keys`,
the "Tomo Review" sub-parts and `splice_blocks` sat at the end of this
module until T5.4; they moved to `lib/review_section_set.py` with the
composition of the set's actions, so this module keeps room for the
per-section rules (docs/tomo/scripts/lib/review_section_set.md, "WHY a
Module of Its Own"). Their WHY sections moved with them.

## WHY `_Note.read` Keys Headings Through `review_mapping.walk_headings` (spec 046 T6.2)

A row names its heading by the identity the template analysis gave it;
the planner must compute the same identity on the note, or a heading that
is there reads as `missing`. The planner had its own copy of the walk;
since T6.2 it calls `review_mapping.walk_headings` with Hashi's heading
list and `rht.bare` as the name, so the two cannot drift. Rationale and
the golden that pins both results: docs/tomo/scripts/lib/review_mapping.md,
"WHY the Heading Walk Is Shared With the Note Planner".

## WHY the Ambiguity Count Is `hashi_anchor.occurrences` (spec 051 T3.5)

The `section-ambiguous` stop exists because Hashi fails a duplicate anchor (since 0.34.4; before that it took
the first). The stop must fire exactly when Hashi would fail, so the count is Hashi's: `hashi_anchor
.occurrences(note text, anchor text)`. The positions (`heads`, ranges, markers) still come from
`review_hashi_text`, which differs from Hashi on two inputs: a `#` line in the leading frontmatter (a
heading for the old mirror, none for Hashi — it made a false stop) and a CRLF heading line (none for the old
mirror, a heading for Hashi — a CRLF twin went uncounted and the insert failed in Hashi). Aligning the
positions themselves is the remaining half of the backlog entry on `review_hashi_text`.

The landing check has the same blind spot, and it guards privacy: `_Note.covered(_Note.above(p))` judges a
landing by the headings `review_hashi_text` keys, so an insert next to an off-limits CRLF heading, or a
re-run's block sitting under one, passed the gate (found in the T3.5 review, older than T3.5). The next
section is how the gate is guarded.

## WHY One Whole-Note Agreement Check While Off-Limits Rows Exist (spec 051 T3.5)

The off-limits rows name headings as the template analysis keys them, with the frontmatter skipped and a CRLF
heading seen, which is also how Hashi 0.34.4 reads a note. The gate (`_Note.covered`, `place_off_limits`,
`review_off_limits`, `_Note.review_range`) keyed `review_hashi_text`'s whole heading list. The earlier guard
(`_Note.sees_alike`, and `review_actions`' `_lands_alike`) compared only the heading directly above the landing
line, and the re-review failed it. It never looked at the ancestors that `with_subsections` coverage runs on, so
a CRLF `## Private` two levels up still let a mapped insert, a mapped re-run and both "Tomo Review" paths
through. It also counted a frontmatter `# comment` line as the heading above, and refused a note Hashi reads
cleanly (a regression against 33639f3e).

So, while off-limits rows exist:

- The gate keys `hashi_anchor.body_headings`, the headings after the leading frontmatter, through
  `_Note.read(text, body=True)`. `plan_section` asks for it whenever rows exist; `place_off_limits` and
  `review_off_limits` always do, since they run only with rows. On the whole list, a frontmatter line got past
  the gate on an LF note in three ways, all older than T3.5. `## Private` there made the off-limits body
  heading occurrence 2. `## yaml` became the parent of a body `### Private`. `# In my own words` was found as
  the anchor instead of the body heading.
- One check, `hashi_anchor.mirrors_agree(text)`, compares that list with Hashi's as (line, level, text). When
  it holds, the gate keys exactly the headings Hashi resolves: the keys, ancestors, ranges and landing lines
  are Hashi's. When it fails (in practice, a CRLF heading line anywhere in the body), a mapped insert and a
  re-run's replace stop `landing-off-limits`, covered or not. A heading the mirror does not see cannot be
  keyed, so "not covered" cannot be shown.

The price: while off-limits rows exist, a CRLF heading anywhere in the body refuses every landing, even one
below the landing that cannot move it (pinned by a test). One rule over the whole note replaced the per-landing
comparisons, which the re-review found incomplete. A CRLF line inside a fence costs nothing: both mirrors mask a fence
alike. Without off-limits rows the planner reads the note as before (the whole list, no check), so nothing
that was delivered is refused. The check is lifted once the gate and the positions move to `hashi_anchor`
(backlog).

## WHY an Edited Block Stops as `block-edited` (spec 052 ADR-9, F3-AC3, F3-AC4)

The set's own check only covers edits made after the run. An edit made before it is part of the note the plan
is built on, and a re-run would replace it. So a block is replaced without a question only when `edited(...)`
answers False: it matches a block Tomo delivered there. True and None (no usable record) both stop; `edit_state`
(`edited`, `unknown`) says which, because the user is told something different.

`keep` leaves the block, `replace` replaces it. `keep` does what `skip` does, under the name that fits a block that
is already there. A choice counts only at this stop, like every other: `keep` for a block that is unedited again is
`choice-invalid`. `replace` is not, because the block is then replaced as the user asked.

### WHY Every Replace Goes Through `_replace` (spec 052 T3.4)

An edit made after the plan is Hashi's to find: `expected_block_sha256` is the hash of the lines this plan read
between the markers. A block at home, a moved one the user confirmed and an unscoped one above its heading are the
same action, so one function sets mode and hash together and none can be built without it. An edited block the user
chose to replace carries the hash of the edited lines, the ones the user was asked about.

### WHY a Moved, Edited Block Is One Stop

There is one choice per section key, and a choice that no plan took is `choice-invalid`. Two stops in a row for
one block would need two answers under one key: `--confirm-moved` would lead to `block-edited`, count as not taken,
and send the user back to the first question, for ever. So a block that is edited and moved, or whose mapped heading
is gone, stops only as `block-edited`, with `block_at`; `replace` then also confirms the place. `--confirm-moved`
alone never covers edits: a block edited between the preview and Deliver stops again.

### WHY Items for a Kept "Tomo Review" Are Their Own Stop

`review` sends a section's items to "Tomo Review", and `keep` leaves "Tomo Review" as it is. Each answer is valid, but
together they give the items no place. The first version delivered the rest and reported success, so approved items were
lost unseen. `stop_without_place` turns the pair into the stop `items-without-place`. It lists the sections that hold such
items and "Tomo Review" itself, each with the choices it had before: any one of them alone would be a dead end, because
`skip` belongs to the section and `replace` to "Tomo Review". Both answers count as taken (`review_section_report.untaken`),
since `choice-invalid` would say that the note changed.

Items that go to "Tomo Review" without an answer (the groups, the rows a query fills) do not stop: their only way out is
the question about "Tomo Review" itself, and that has just been answered. The preview shows them as left out.

Stops where the block cannot be replaced at all (broken, inside "Tomo Review", off limits, ambiguous) come first
and stay as they were.

## WHY the Mode `done` (spec 052 T5.0)

A review that was delivered before sends only what is missing. Dropping the finished sections from the plan would hide them
from the preview, and `skip` or `keep` would say that their lines do not land. `done` has no action, no stop and no
notice, and the skill has its own sentence for it.
