# WHY: review-instructions.py

> Rationale for decisions in `tomo/scripts/review-instructions.py`.
> The script is Pass 2 of `/review` (spec 045 T4.2; PRD F5-AC1, F5-AC2,
> F5-AC8 to F5-AC11, F6-AC2, F6-AC4; SDD Internal API Changes, Runtime View,
> ADR-3, ADR-6, ADR-11, ADR-13): `preview` shows what an approved review
> document would land, `deliver` writes the instruction set (and a new
> periodic note) resumably, `drop` neutralises a set Tomo already wrote,
> `status` names the review's state.

## WHY `preview` and `deliver` Read the Document Fresh, Through One Reader

The document in the inbox is the source of truth (ADR-2): the user ticks,
edits and saves between the `parse` that reported counts and the delivery
that lands text. Both subcommands therefore read `<period> Review.md`
through Kado at call time and parse it in-process; nothing text-derived is
kept in `tomo-tmp` (ADR-9). They parse through `lib/review_doc_read.read_document`,
the same path `review-doc.py parse` uses, because the reader is the only
place that knows to hand `meta.json`'s `pass1_links` to the parser — without
the map every Tomo item reads as unedited and `deleted` degrades to a count.
Three private copies of "read the note, look up the map, parse" would drift
the day one of them forgot the map; a test fails when either script parses
without it.

## WHY Problems Are Split Into `problems` and `notices`

The plan builder (`lib/review_actions`) reports everything it noticed in one
list. The skill needs two answers from it: what stops the delivery (the user
must change something first) and what the user should merely know before
choosing Deliver or Abort. `lib/review_delivery.classify` is the one place
that sorts the names: `not-approved`, `approved-line-missing`,
`nothing-to-deliver`, `place-missing`, `place-too-deep`,
`user-heading-collision`, `set-exists` and `already-applied` refuse —
`deliver` writes nothing when any is present (`already-applied` is `drop`'s
refusal, see below; it sits in the same tuple so the one pin test covers
it); `heading-renamed`, `unlanded-items`,
`variant_missing`, `templater_hint` and `template_unmergeable` are notices —
shown, delivery proceeds. The plan's boolean flags join the notices as names
so the skill reads one list. A name the classification does not know is
treated as refusing: a new problem added to the builder stops a delivery
until someone decides it may proceed, never the other way round. A test
pins every name to its side. Spec 046 T5.5 adds the section stops, the
choice refusals and the section notices to both tuples; see "WHY Every
Section Stop Refuses Until a Choice Answers It" below.

## WHY the Second Set Is Refused Before Anything Is Built

F6-AC2 and Rule 5: one instruction set per period. `deliver` probes
`<inbox>/<stem>_instructions.json` first. A file there that this delivery
did not write — `meta.json` neither recorded `set_json` as done nor as the
step in flight — is `set-exists` while any action in it waits: refused,
nothing written. A delivery whose
`doc_mark` is recorded is complete; running `deliver` again is the same
refusal, because the only honest second answer would be "nothing to do", and
the SDD chose the refusal so the skill says the set waits for Hashi. A set
this delivery wrote and did not finish is the resume case, not a second set.
The one set that is not a second set is a finished one — every action
applied — of an earlier run of the period; see the next section.

### WHY a Fully Applied Set Is Written Over, Not Refused (T6.1 fix round)

Owner decision 2026-11-12. A rerun of a period (F6-AC3: `review-doc.py
replace --confirm`, a fresh document, a fresh `meta.json` with no step done)
finds the first run's set still in the inbox, because Kado offers Tomo no
delete and Hashi leaves the applied set where it is. Refusing `set-exists`
there sent the user to delete two files by hand before the rerun could land
— the e2e walk of T6.1 had to script that deletion, which is how the gap
was found. Once *every* action in the set carries `applied: true`
or `dropped: true`
(`review_state.all_finished`; Hashi writes the flag atomically and
monotonically, ADR-6) the set is history: the vault holds its effect and
nothing of it waits. So `deliver` writes the new set JSON and MD over it.
The set JSON write is guarded by the `modified` the probe read
(`review_state.read_set`, the same read `drop` guards with): a set Hashi
rewrote between read and write — the one way it could stop being fully
applied — refuses with Kado's `CONFLICT`, reported as `kado-write-failed`
(resumable: the resume reads the stamp afresh; no new problem name, so the
skill's step 8 lines hold). The MD peer is written under its own
`modified`, read by `review_state.md_modified` (one frontmatter read)
just before the write, as `drop` writes its withdrawn MD: Kado refuses any
overwrite of an existing file without `expectedModified` (F-R3b-2, spec 047
walk R3b), and the probe reads only the set JSON, so the MD's stamp costs
that one read. A stale stamp is `kado-write-failed` at `set_md`, resumable,
like any MD failure. The overwrite steps go through the same
`StagedDelivery` records (`mark_in_flight`, `record`, `fail`) as an upload,
so a failure among them resumes like any other; the loop's own
`deliver_step` is not used for them because its rule "other text at the
path is `name-taken`" is right for a user's note and wrong here.
`meta.json` keeps `set_replaced: true` from the first write on, because a
resume must also overwrite the old MD after the new set JSON landed
(`set_json` done, `set_md` not) — the probe then reads the new, unapplied
set and could not tell a rerun from a fresh delivery. On a resume the set
JSON step first looks whether the set at the path is Tomo's own; see "WHY a
Landed Set Is Recognised Before Any Write" below.

A set with no action applied and one still waiting stays `set-exists`: the listing shows the
stem as `delivered`, the skill says the set waits for Hashi. A set with
*some* actions applied — a multi-action set of spec 046 where Hashi failed
one section — is written over too since spec 046 T5.5; see "WHY a Partly
Applied Set Is Written Over (spec 046 ADR-12)" below. A withdrawn set (`meta.withdrawn`) stays `set-exists` as before; it
is never finished (its `actions` list is empty, and `all_finished`
needs at least one action). After the rerun's delivery the new set waits
unapplied, so the stem reads `delivered`, then `applied` once Hashi applied
it; between `replace --confirm` and the delivery a fresh record over the
old applied set reads `open` (docs/tomo/scripts/lib/review_state.md, "WHY a
Fresh Record Over a Fully Applied Set Reads `open`").

### WHY an Emptied Set on a Begun Stem Is `set-withdrawn`, Not Resumed (P5)

Owner decision, spec 045 Phase 5 cleanup. `drop` writes the empty set
before the MD and marks `meta.json` last, so a drop whose MD write failed
leaves a begun stem with an emptied set and an unmarked meta; the listing
offers it again as `failed-delivery` (docs/tomo/scripts/lib/review_state.md,
"WHY an Emptied Set Withdraws Only Without a Begun Record"), and Resume runs
`deliver`. On that set `deliver` misbehaves twice over: a delivery stopped
before `doc_mark` has `set_json` in `steps_done`, so the loop skips the set
as done, writes the MD with the actions and marks the document — the inbox
then holds an empty set beside an MD that lists actions, and the state
function reads the empty set as `applied`; a delivery whose `set_json` was
in flight finds other text at the path and refuses `name-taken`, naming the
set JSON as if it were the user's note. The probe of the set is therefore a
read (`review_state.read_set`, the same reader `drop` and `stem_state` use;
one call, as `path_exists` was), and a set with an empty `actions` list on a
stem whose delivery began and whose meta is not marked withdrawn refuses
`set-withdrawn` before `set-exists` is considered: nothing written, and the
skill offers Drop, which completes the withdrawal. Once the mark is written
the drop is finished and a later `deliver` stays `set-exists`, as the SDD
says for a withdrawn review — the skill then says the set waits, which is
wrong for an emptied set, but the review is unlisted and no step leads there. A begun delivery never writes an empty set itself
(`nothing-to-deliver` refuses before a set is built), so on a begun stem the
signature is `drop`'s. On a stem whose delivery never began the same file
stays `set-exists` — a file this delivery did not write, whatever it holds.

### WHY `drop` of a Begun Delivery Discards the Stage Content (spec 047 ADR-10)

Owner decision 2026-11-24, logged in the spec 047 README as an ADR-9
exception. Spec 047 CON-3 and ADR-10 say that stage files holding note text
are deleted on drop. A drop of a delivery that never began removes the whole
stage. A drop of a begun delivery keeps the stage, because `meta.json` records
the withdrawal. Before this fix that path removed only `payloads.json`. The
stage can still hold a later read, for example a new `/review` of the period
that read and condensed and was then interrupted before `write`. Its
`days/`, `growth/`, `children/`, `previous/`, `digests/`, `context*.json`,
`weeks.json`, `carryover.json`, `proposals.json`, `condensed.json` and
`manifest.json` then stayed on disk after a drop.
`tests/test_review_e2e_cleanup.py` found this. The withdrawn path now calls
`review_stage.discard(stage)`, the same discard that `write` and
`replace --abort` use. It keeps `meta.json` (the withdrawal record) and
`payloads.json` (removed right after by `remove_payloads`). Nothing else in
Pass 2 changes: the set, its MD peer and the wire stay the same.

## WHY the Steps Are `note → set_json → set_md → doc_mark` (ADR-11)

The order is the order of harm. The new note (only in `new-note` mode) is
the file whose absence makes the set unapplicable, so it lands first; the
set JSON is what Hashi executes; the MD peer is what a user without Hashi
reads; the document mark is last because it is the signal "delivered" — a
mark before the set would tell the next `/review` the review is done while
nothing waits for Hashi. `lib/staged_delivery.StagedDelivery` runs the
uploaded steps with `/note`'s rules (in-flight mark before every upload,
identical text counts as done, a done step is never rewritten); the step set
and the targets are this script's. `meta.json` is the dict `review-doc.py
write` created; `lib/review_delivery.ReviewMeta` lends it the attributes the
loop records (`steps_done`, `failed_step`, `run_id`, `generated`) and the
script persists it atomically after every change.

## WHY a Done Step Is Skipped on Resume, Not Compared

`/note` compares a done step's target with the rebuilt payload because its
payloads cannot change between runs. A review's payload is a pure function
of the document (ADR-3) — and the document may change between a failed
delivery and its resume: the SDD's `doc-changed` row says "resume after
saving; payloads already written count as done" (F5-AC10). So a step in
`steps_done` is skipped; a step marked in flight (the upload may or may not
have landed) still goes through the loop's compare-or-upload. Nothing is
written twice; a landed file is never overwritten with a rebuilt one.

## WHY a Resume Reports the Plan It Recorded, Not the Re-Plan (P6 live walk)

Owner decision 2026-11-13. `load_run` builds the plan against the vault as
it is now, on every call — a resume included, because the undone steps
need payloads and the plan is a pure function of the document and the
target (ADR-3). The live walk showed the cost of reporting that re-plan: the
first attempt wrote the `new-note` plan (the note `<inbox>/<period>.md` and
a set with one `move_note`) and stopped at the mark; Hashi moved the note
before the resume; the resume re-planned `replace` against the landed note,
skipped every done step, marked the document — and reported `mode: replace`,
`place.anchor: "Tomo Review"` and `target_appeared`, none of which had been
written. Nothing wrong landed; the report was wrong, and the skill repeats
the report to the user as what Tomo did. `meta.json`'s own `mode` is Pass
1's (`review-doc.py write`: `insert` or `new-note` by whether the target
existed then), not the delivered plan, so it could not answer either.

`deliver` therefore records the plan it is about to write — `mode`,
`target`, `place` under `delivered_plan` in `meta.json` — before the first
step, so the record is persisted with the first in-flight mark the way
`set_replaced` is: a delivery that wrote anything has the record, a refused
delivery (nothing written, meta never saved) has none. A `resumed` output
takes `mode`, `target` and `place` from the record, and `target_appeared`
on a resume compares Pass 1's mode with the recorded mode — the question it
answers is "did the delivery target an existing note although Pass 1
expected to create one", and the delivery is the recorded one.

The record holds `place.anchor` only when it is the configured anchor
(`setup.anchor`, text the instance config already holds). The plan's anchor
is otherwise the note's own text — the heading the user picked with
`--place-anchor`, the heading found above the marker on a replace — and
nothing text-derived may enter `tomo-tmp` (ADR-9; the privacy suite scans
every working file for the fixture's markers and went red on the first
version, which stored the anchor blind). For such a plan the record keeps
`placement` and `level` and `anchor: null`, and the resume reports the
rebuilt plan's anchor for that one field: the only live source, right
whenever the re-plan is the same kind of plan (a replace finds the same
heading above the same marker; a picked anchor is passed again by step 8),
and the accepted cost of not storing the note's text otherwise. A record is
written only by the run that begins the delivery; a resume never writes one
(it would record the re-plan as if it had been written), and a delivery
begun before this change — `meta.json` without `delivered_plan` — falls
back to the re-plan, as every resume reported before. Only the report
changes: the payloads a resume writes are still built from the re-plan,
because the `set_json` step compares the landed set with the rebuilt one
and a plan reconstructed from a three-field record could not rebuild the
section text. That left a gap the report did not cover — a resume whose
re-plan differs from the record while a set step is still undone would
write the re-plan's set beside the first attempt's note — recorded with
the P6 live walk as a known gap and closed by the two sections below
(fix #258).

## WHY a Resume Refuses a Re-Plan That Differs From the Record (fix #258)

Issue #258, owner decision 2026-11-13. The payloads a resume writes are the
re-plan's (previous section), so when the vault changed between the stop
and the resume — the target note appeared, vanished or moved; the mode
flipped between `new-note` and `insert` or `replace` — the undone steps
would land a set that contradicts what the first attempt already wrote:
a new note orphaned in the inbox while the set inserts into a target that
appeared meanwhile, or a `move_note` set for a note the first attempt never
wrote. Nothing can repair that after the fact — Hashi applies the set as it
finds it — so `deliver` compares before it writes: on a resumed run that
carries a `delivered_plan` record and still has an undone step among the
record's own steps (`note` only when the record's mode is `new-note`,
`set_json`, `set_md`), the re-plan's `mode`, `target`, `place.placement`
and `place.level` must equal the record's, and `place.anchor` too when the
record holds one (the configured anchor; a null anchor is the privacy rule
of the previous section, not a wildcard the comparison may read as "any").
A difference is `refused` with `replan-differs`: nothing written, `meta.json`
untouched — the comparison runs before the loop and before the `SET_REPLACED`
and record keys are set, so the stage still describes the first attempt and
`drop` withdraws it from that record. The comparison comes before the
re-plan's own refusing problems: a re-plan nobody will write has nothing to
fix, and sending the user through a heading pick (`place-missing` carries
`headings`) that ends in `replan-differs` would waste the pick.

Each compared field moves on its own through one change the user can make:
`target` when the note moves to the year subfolder or elsewhere (still
`insert`, same place); `place.level` when the anchor heading is demoted;
`place.anchor` when the configured heading is renamed and the new name is
picked on the resume (without a pick the re-plan is `place-missing` and
holds no level, so the level term catches it). `place.placement` is the
setup's alone — `review_actions` copies `setup.placement` into every insert
and new-note place, and `replace` arrives only together with the mode — so
no vault change moves it by itself; it changes when the user edits
`vault-config.yaml` between the stop and the resume, and the comparison
reads it for that case. tests/test_review_deliver_resume.py holds one test
per field on exactly that change, each red under a mutation that drops the
field.

The skill offers Drop: a vault that changed under a half-written set is the
user's to look at, and Resume from the listing would refuse again (the
re-plan is a pure function of the vault now). Two cases keep today's path.
When only `doc_mark` is undone the set is complete and the resume only marks
the document — the live-walk case, whose report 88773c67 fixed — so no
comparison runs; `note` counts as a step of the record only when the record's
mode is `new-note`, since an insert or replace delivery never writes one. A
record without `delivered_plan` (a delivery begun before 88773c67) has
nothing to compare with and writes the re-plan as every resume did before;
the record is never written by a resume, so such a delivery stays uncompared
to its end.

Both resume refusals — this one and `anchor-needed` below — guard what a
resume would write, so they apply only to a delivery still open: begun, the
mark undone, not withdrawn, and not a drop that did not finish (the emptied
set `set-withdrawn` names). A finished delivery (`doc_mark` done) and a
withdrawn one keep their own refusals, `set-exists` or `set-withdrawn`
(0.2.7): asking the user for a heading, or telling them the vault changed,
over a set nobody will write again would send them through a pick that ends
in `set-exists` anyway. The order inside `deliver` is therefore: closed
delivery → its own problems; open delivery → `anchor-needed`, then
`replan-differs`, then the re-plan's own problems.

## WHY a Resume Uploads the Stored Payloads (spec 046 T6.3)

Live walk 2026-11-18, owner decision. A quarter review in new-note mode
stopped at `doc_mark` (`doc-changed`, `open-unsaved`: a plugin had stamped
the open document). Two minutes later something in Obsidian moved a file
onto the target path. The Resume rebuilt the plan against that vault and
refused `place-missing` + `section-missing`, the rebuilt plan's own
problems, although the only undone step was the mark, which needs no plan.
With no way to retry, the model hand-wrote the mark through Kado and edited
`meta.json`. The re-plan was the wrong input: what a resume must write is
what the first attempt began, not what the vault would plan now.

So the first attempt stores its payloads. When `deliver` persists
`delivered_plan` it also writes `<stage>/payloads.json`, before the first
step's in-flight mark: the vault path and the text of every uploaded step
(`note` for new-note, `set_json`, `set_md`). A kill during the first upload
still leaves them. A resume of an open delivery (begun, `doc_mark` undone,
not withdrawn, no `set-withdrawn` and no `set-exists`) whose stage holds
them reads the document fresh and builds the plan only for the output's
shape. It does not refuse on the rebuilt plan's problems or on
`resume_refusal`: `replan-differs`, `anchor-needed` and `choices-needed`
are moot because nothing of the re-plan is written. It uploads each undone
step's stored text through the same `StagedDelivery` rules: done steps
skipped, a step in flight compared or uploaded, the `set_replaced`
overwrite path kept and compared against the stored set. Then
`_mark_document` runs as before, on the fresh read and guarded by its
`modified`. The output is `resumed` with the recorded `delivered_plan` and
no `problems`.

The file is removed once the mark is recorded, once `drop` withdraws the
delivery, and after a `name-taken` refusal on a delivery that never began.
It holds the note's and the set's text, the same content the inbox
receives. It is the one content-bearing file under `tomo-tmp/review/`
besides `read.json` and `proposals.json`, so the privacy walk names it
beside them. Keeping it only while a delivery is open keeps that exception
as short as the need.

A stage without the file (a delivery begun before this change), or with a
file of another shape, keeps the #258 path above unchanged. That includes a
new-note record whose stored paths lack the note.

Review round (2026-11-18):

- **Approval still counts.** The stored payloads are what the user
  approved, so a stored-payload resume still refuses `not-approved`
  (or `approved-line-missing`) when the Approved box was unticked since
  the first attempt. An edit to the document's content alone is ignored:
  it changes nothing the stored payloads say.
- **No notices.** The rebuilt plan's notices are dropped from the output
  as well, because they describe a plan this run never writes.
- **Cleanup on the next run.** A kill between the mark's record (or
  `drop`'s withdrawn record) and the cleanup would leave the file next to
  a closed delivery that nothing resumes. So `deliver` and `status` both
  remove it first whenever the record is finished or withdrawn.
- **Cleanup never fails the run.** Removing the file ignores an
  `OSError`. Housekeeping never turns a finished delivery into exit 1 or
  costs it its `delivered` output; the next run tries again.

The skill's step 8 now asks `1 Retry · 2 Drop · 3 Abort` on any `stopped`.
Retry reruns `deliver` in place, which this change makes safe whatever the
vault did meanwhile. One STRICT line forbids writing the document, the set,
the note or the stage by hand, the deviation the live walk observed.

## WHY a Picked Anchor Is Recorded as a Flag and Asked Again (fix #258)

The second half of #258. The listing's Resume (SKILL step 1,
`failed-delivery` → Resume → step 8) runs `deliver --stem` without
`--place-anchor`, because the heading the user picked in step 7 lives in the
conversation that stopped, not in `meta.json` — the record holds `anchor:
null` for a picked heading (ADR-9, previous section). The resume then
re-plans at the configured anchor: a `place-missing` refusal when that
heading is still absent (the user is sent through the pick again by
accident, which works), or — worse — a clean plan at the configured heading
when the note regained it meanwhile, so the set MD would name one heading
while the set JSON the first attempt landed names the pick, and the
comparison above cannot see it (a null record anchor compares nothing).

So the record keeps that a heading *was* picked — `anchor_picked: true`,
set only when `--place-anchor` was given, absent otherwise — and never the
heading. On a resume of such a record without `--place-anchor`, `deliver`
refuses `anchor-needed` and carries `headings`: the list the pick chooses
from, built by `review_actions.pick_headings` from the target note, or from
the chosen template for a new note, exactly as a place problem names them.
The refusal does not wait for the re-plan to refuse, and it holds when only
`doc_mark` is undone as well, because the re-plan at the configured anchor
may refuse there too (the first `place-missing` of #258) and one rule is
simpler than two; its only condition is the one above — the delivery is
still open (a finished or withdrawn stem keeps `set-exists` /
`set-withdrawn`, 0.2.7). With `--place-anchor` given the
resume continues, and the comparison above applies to the re-plan at that
heading: a *different* pick is not caught (the record cannot hold the
heading, so it compares placement and level only) — the accepted cost of
ADR-9, as before.

`anchor-needed` is a new name rather than a reuse of `place-missing` with
`headings`: the step 7 line for `place-missing` says "this heading is not
in the target note" and names `place.anchor`, which on a resume may be
false (the configured heading can be there), and a second meaning for a
plan problem would have to be told apart in the skill by `resume` alone.
One new step 8 line routes the pick back through step 7's rerun of
`preview --place-anchor`, so Deliver carries the heading again; no new pick
dialogue exists. The `headings` field on a `deliver` output is user text,
named in the privacy allowlist (tests/test_review_privacy.py
`USER_TEXT_FIELDS`) with this reason.

## WHY Every Section Stop Refuses Until a Choice Answers It (spec 046 T5.5, ADR-12)

ADR-12: "every stop asks before writing". `lib/review_section_set.compose`
(T5.4) composes only the sections that plan an `insert` or `replace`; a
stopped section (`section-missing`, `section-ambiguous`, `section-broken`,
`section-moved`, `block-in-review-section`, `block-edited`, `landing-off-limits`) stays in
`ReviewPlan.sections` with its mode and gets no action. Delivered as it is,
the set would quietly leave that section out — the user ticked it and would
find nothing in the note. So `lib/review_delivery.classify` adds the stop
of every section whose block holds lines to the refusing problems: `preview`
shows it, `deliver` writes nothing, and the whole delivery waits for the
user's answer, not only the stopped section — a half-delivered review the
user then has to complete by hand is the outcome the stop exists to avoid.
A stop of a section that holds no lines (an unticked one, or one whose
items were all unticked) refuses nothing: nothing of it would land, so
there is nothing to ask about; its mode is still recorded (below).

The answer comes back as flags on `preview` and `deliver` (ADR-12):
`--section-choice <key>=skip|review|keep|replace` and `--confirm-moved <key>`, both
collected into one `{key: choice}` by the flag parser. The planner
(`review_section_plan.plan_section`) applies a choice only at the stop that
offers it; at the CLI level a choice the plan did not take — a key no
placed section has, a choice where the section has no stop, `review` on a
stop that offers only `skip`, `--confirm-moved` for a section that is not
moved — refuses `choice-invalid` and names the keys in `choices_invalid`.
Ignoring it, as the planner does, would deliver something the user did not
see: the skill passes a choice only for a stop the preview showed, so a
choice without its stop means the note changed between preview and Deliver
(the user fixed the heading meanwhile) or the skill misread the keys, and
both deserve a fresh preview rather than a guess. A malformed value
(`s4=maybe`, no `=`, an empty key), a key that is no section key and a key
given twice (also across the two flags) are a bad invocation, exit 2: they
are the skill's mistakes, not the vault's state.

The key check is `lib/review_doc_parse.SECTION_KEY` (`^s[0-9]{1,3}$`), the
one definition the document parser reads `pass1_sections` with, never a
copy of the script's own (spec 046 T6.2). The flags once checked a looser
`[A-Za-z0-9_-]+`: `x`, `S1` or `s1000` passed the parser and came back as
`choice-invalid`, which tells the skill the note changed and to preview
again — the wrong remedy for a key no configuration can hold. ASCII digits
only: `\d` would also take the digits of other scripts, which `assign_ids`
never writes.

Each stop's output carries `sections` — per section with lines, mapping
order: `key`, `mode`, `placement` (the row's configured `before`, `under`
or `end`, whatever the mode), `notices`, `scope_level` for a scoped replace, and for
a stop `stop` and the `choices` it offers (`block_at` for a moved block:
the heading it sits under, note text like `headings`) — and `preview` adds
each section's `lines`, the block as it lands (F4-AC6; item text, printed on
purpose like `section_md`). Keys, never headings: the skill names a section
by its key from the config rows (step 5), as it does for
`section-checkbox-missing`, so no config or note heading text is in stdout
except where a refusal needs the note's own (`block_at`, `headings`).

The notices: `block-replaced` (a re-run replaces the section's earlier
block; the skill's sentence that edits inside Tomo's block are replaced and
text outside is kept, F5-AC4), `block-moved-confirmed`, `review-section-kept`
(an earlier "Tomo Review" section a re-run leaves nothing for), and two from
the parsed document's `section_counts`: `section-dropped` with `dropped:
[{key, added}]` for every unticked section that held anything — Tomo's items
or the user's (F3-AC4: the user's own items go with it, and the count says
how many) — and `section-empty` with `empty: [key]` for a ticked section
that receives nothing (F3-AC5). A section that started unticked because
Pass 1 found nothing for it (F1-AC8) and holds nothing is neither: naming
it "dropped" would report a loss that did not happen.

`nothing-to-deliver` keeps its spec 045 name. The gate in `review_actions`
already counts the kept sections and the "Tomo Review" part; what it cannot
see is a plan that composes no action after the choices (every section with
lines skipped, nothing for "Tomo Review", or a re-run that keeps an earlier
"Tomo Review" and lands no section). `classify` refuses `nothing-to-deliver`
for a plan with no refusing problem and no action, so an empty set is never
written and never marks the document delivered.

Kept section items never count as `unlanded-items`: `review_actions` hands
`landed_groups` only the groups that are not configured section keys, so an
item of a mapped section lands in its block, in "Tomo Review" (routed or
`review`), or is left out by a choice the user made — never "under a heading
the parser does not know". A key the parser files that the config no longer
has is still unlanded, as before.

### WHY the Record Holds Section Modes and Whether Choices Were Given

`delivered_plan.sections` is `[{key, mode, placement, scope_level}]` per
section whose block holds lines (`review_section_report.record`; Hashi's
placement of an insert, None otherwise — a section without lines gets no
action and no id, whatever its mode) and `choices_given` is a bool — keys and enums only, never
a heading or an item (SDD Data Storage; the privacy test reads the record).
`replan_differs` compares the list as a whole when the record holds one:
with dense ids `I01…In` (ADR-12) a section that turned from `insert` to
`skip` shifts every later id, so the set a resume writes would not be the
set the first attempt began, and a byte-identical resume needs the same
modes. A resume of a delivery begun with choices and run without any refuses
`choices-needed` (like `anchor-needed`, and in the same place: the delivery
still open, before `replan-differs`, also when only `doc_mark` is undone —
the re-plan without the choices would refuse on its stops anyway, and one
rule says why). The choices themselves are not recorded: the skill asks
again from a fresh `preview`, and the section comparison catches a
different answer as `replan-differs`.

### WHY a Partly Applied Set Is Written Over (spec 046 ADR-12)

A spec 046 set carries one action per section plus "Tomo Review". When
Hashi fails one (a heading renamed meanwhile, an end marker deleted) the
set holds some actions `applied: true` and some not, and
`review_state` reads the stem `open` (step 6a). Under the spec 045 rule
that set would be `set-exists` for every later delivery and `drop` would
refuse it `already-applied` — the review stuck. So the set at the path is
written over once *any* action in it is applied (`review_state.may_be_overwritten`
in `build_run`), through the same `_overwrite_step`
and the same `modified` guard as a fully applied set: the vault holds the
applied sections' effect, and a re-run plans from the note as it is now
(their blocks become `replace`). A set with no action applied and one
still waiting stays with Hashi (`set-exists`). `drop` keeps refusing a set with any applied
action (`already-applied`): withdrawing it would leave the applied sections
in the note while the set claims nothing was done, and a partly applied set
is not stuck without `drop` — a new delivery replaces it. Preview's
`set_finished` (first named `set_applied`) means "every action applied or dropped".

### WHY a Landed Set Is Recognised Before Any Write (spec 052 T3.4)

A delivery killed after the set JSON landed and before the step was recorded
leaves a set Hashi can work on. It may then hold `applied`, `dropped` and
replaced expectations when the resume meets it. Writing over it would lose
the flags and the user's decisions. `write_steps` therefore asks
`_landed_already` before it chooses a way to write: the set at the path
equals the payload apart from what Hashi writes
(`landed_set.without_hashi_marks`) → the step is recorded done.

The question stood in `_overwrite_step` before, which runs only when an
action is applied or a rerun replaces a set. With no action applied the step
went to `StagedDelivery.deliver_step`, whose plain text comparison took the
marked set for a foreign file and refused `name-taken`: nothing was lost,
but the review could not be finished. Since then `deliver_step` makes the
same comparison for `/note` and `/amend` (`docs/tomo/scripts/lib/staged_delivery.md`).
The question stays in `write_steps`, because `_overwrite_step` does not go through it.

### WHY a Resume Over an Earlier Set at the Path Is `name-taken`

A delivery stopped with `set_json` in flight resumes by comparing the set
at the path with the rebuilt payload (`staged_delivery`). When the set
there is another one — an earlier `schema_version` "3" set uploaded before
the release that bumps the wire to "4" (ADR-5), or any other content — the
comparison differs and the loop stops `exists`, which `deliver` reports as
`name-taken` with `exists_path`: nothing is overwritten, and the skill
offers a fresh delivery (T5.6). No converter: the SDD leaves a waiting v3
set to Hashi.

### WHY the Set Is Read Before the Target Note (spec 046 T6.2)

`load_run` reads the set JSON at the stem's path before the target note
(and its template). Hashi may apply that set at any moment. Read the other
way round, the note could be read just before Hashi lands the section and
the set just after: the set then says "applied" (`any_applied`, so the run
writes over it) while the plan was built against a note without the block,
and plans a second `insert` — two blocks for one section. Set first, the
window closes in both orders: a set read before the apply is not applied
(`set-exists` refuses, or the resume runs as recorded), and a note read
after a set read as applied already holds what that set landed, so the
re-plan replaces the block. The document is read before both: Hashi never
changes it. A test reads the order off the fake's call log.

### WHY `block-edited` Is One More Section Stop (spec 052 ADR-9)

A re-run used to replace whatever the user had written into Tomo's block. It now asks first, through the stops and
flags that exist. The rules are in `lib/review_section_plan.md`, "WHY an Edited Block Stops as `block-edited`"; "Tomo
Review" takes part under the key `tomo-review` (`lib/review_actions.md`). `items-without-place` follows from it: a section
sent to a "Tomo Review" the user keeps (same page). The answer survives a stopped delivery in the
stored payloads. After the update every block delivered before it is unknown and asked about once.

## WHY `generated` and `run_id` Come From `meta.json`

A resumed delivery must rebuild the set JSON, the MD peer and the new note
byte-identically, or the loop would report its own earlier upload as a
foreign file. `generated` is Pass 1's timestamp recorded by `review-doc.py
write`, `run_id` the document's; the tomo blocks pin `updated_at` to
`generated` through `staged_delivery.stable_block`. No clock is read for any
payload.

## WHY the Mark Is One Guarded `write_note`, Last

F5-AC11: the document shows in its first line that it was delivered, and its
`tomo.state` becomes `approved` (SDD ReviewDoc). Kado offers no rename, so
the first body line (the title) carries the word; `lib/review_doc.mark_delivered`
produces the marked text (idempotent). The whole text is written once with
`expected_modified` set to the `modified` the reader saw when it parsed the
document — the one guard that matters: the delivered set was built from
exactly that text. A refused guard is `doc-changed` with `failed_step:
doc_mark`: the user saved in between, the set already landed and stays
valid, the resume re-reads and marks. Any other failure on the mark is
`kado-write-failed`, resumable the same way. A document already marked (the
write landed, the record did not) is recorded without a second write.

### WHY a Conflict Is Recognised by the Client's Class (Spec 050)

Kado sends `code: CONFLICT` for every refused write: the write guard (the
file's `modified` is not the `expectedModified` the write carried), a note
open and dirty in an editor, a moved heading, a name already taken, and a
missing `expectedModified`. Since Kado 1.5.0 each carries a closed
`reason`; the client raises `KadoConflictError` for all of them, with the
reason on the exception. `review_kado_conflict.is_conflict` is that
`isinstance` check and nothing else.

Before spec 050 the client raised a plain `KadoToolError`, and the script
parsed the JSON after the client's prefix, compared `code` with
`CONFLICT`, fell back to the exact token `"code":"CONFLICT"` for a payload
wrapped in prose, and treated the client's `KadoConcurrencyError` (removed in spec 050) as a
conflict too. An even earlier version matched the loose substrings
`CONFLICT` or `mismatch`, which reported a `VALIDATION_ERROR` saying what
mismatched as `doc-changed` and sent the user into a resume that failed the
same way. The class check keeps that lesson: a tool error whose message
merely says "CONFLICT" or "mismatch" is never a conflict (PRD F1-AC3).

On the mark every conflict is `doc-changed`: the delivered set landed and
stays valid; what is left is the mark, and the stop's `conflict` says why
it was refused.

### WHY Every Conflict Stop Carries a `conflict` (Spec 050 ADR-3, P6 Live Walk)

Owner decision 2026-11-13, P6 live walk: `/review` stopped twice at
`doc_mark` with `doc-changed` while nothing had been saved. The review
document was open in Obsidian, and the `update-time-on-edit` plugin had
changed `Updated:` in the editor buffer without saving it, so Kado's
dirty-editor guard refused the write. The skill only knew "edited or open
with unsaved edits" and could not tell the user the one thing that helped:
save (Cmd+S) or close the note, then Resume. Kado then sent no structured
cause, so a `reason` name was read from Kado's message text.

Spec 050 replaces that with Kado's own `reason`, translated by
`review_kado_conflict.conflict_name` into four names (`open-unsaved`,
`changed-since-read`, `name-taken`, `guard-missing`; the table is in
`docs/tomo/scripts/lib/review_kado_conflict.md`). The field is named
`conflict`, the same key `review-doc.py discard` already used, and it is on
every `stopped` output a conflict caused, not only the mark's: a set step
(`kado-write-failed`), both writes of `drop`, and `review-doc.py`'s
`write`, `replace --confirm` and `discard` (PRD F4-AC1). The problem names
stay as they were (`doc-changed`, `kado-write-failed`, `set-changed`); only
the added field tells the cause, so the prose branches once per step and
the outputs of a step that was not refused are byte-for-byte what they
were (PRD F4-AC7).

The set steps reach the cause two ways. `_overwrite_step` and
`_mark_document` hold the exception and set the stop's name themselves. A
fresh set step goes through `StagedDelivery.deliver_step` (shared with
`/note`, which never sets a name); its stop is raised `from` the Kado
error, so `write_steps` names it from `__cause__`, and `StagedDelivery`
stays unchanged.

The stop puts the name on stdout and nothing else: Kado's message names
the document's path, and the script's contract is that stdout and stderr
carry problem classes only (PRD F1-AC5). A failure that is not a conflict
carries no `conflict`: a 503 has nothing to explain, and a key the skill
would have to read blind is worse than an absent one.

The name is not kept in `meta.json`. It is computed at the stop
(`DeliveryStop.reason`) and only printed; the next `/review` lists the stem
as `failed-delivery`, and Resume retries the step, which is refused again
with a fresh name if the cause is still there. So a stage stopped by a
Tomo version before spec 050 holds no older name (`open-unsaved`,
`changed-since-read`, `unknown`) and resumes like any other (PRD F4-AC6,
Rule 3).

### WHY the Kado Stop Mapping Is One Helper

The reads of this script (the target note, the set probe, the by-name
search) and the shared document reader all stop a run the same way: a
refused key is `kado-auth`, any other Kado failure `kado-unreachable`
(SDD Error Handling). Four hand-written copies of the same two `except`
clauses would let one of them stop for a different reason the day someone
edits three; `lib/review_vault.kado_stops` is the one context manager they
share, next to `Stopped` itself. A `KadoNotFoundError`
that is an answer (nothing at the path) is caught inside the block by the
caller, because only the caller knows whether "not found" is an answer or
a failure.

Two writes — a guarded frontmatter merge for the state, then a note write
for the title — were rejected: the second write would need the first one's
rendering of the frontmatter, and a kill between them leaves a state the
resume has to reconstruct. One write, one guard.

## WHY `drop` Withdraws Instead of Deleting (ADR-13)

Kado offers Tomo no delete. A review dropped after a partial delivery may
have left `<stem>_instructions.json` in the inbox, and Hashi would apply it.
`drop` rewrites that file with an empty `actions` list — still a valid
instruction set, so Hashi lists and validates it and finds nothing to do —
and rewrites the MD peer to say "withdrawn — delete these files", naming
every file the delivery left (the staged new note too). `meta.json` stays,
with `withdrawn: true` and the failed step cleared, so the state function
can leave the review unlisted (SDD Complex Logic step 3; T4.3) — the meta
mark is what withdraws; a drop that failed before it is listed again by the
next `/review` (P5, docs/tomo/scripts/lib/review_state.md, "WHY an Emptied
Set Withdraws Only Without a Begun Record"). A delivery that never began (no
step done, none in flight) left nothing in the vault to neutralise, and the
stage directory is simply removed.

### WHY Any Started Delivery Is Withdrawn, Not Only One With a Set

The first step in `new-note` mode is the note. A delivery killed after the
note landed — before `set_json` was recorded, or before it was even marked
in flight — leaves `<inbox>/<period>.md` in the inbox with nothing in
`meta.json` beyond `note` done or in flight. An earlier version withdrew
only when `set_json` was done or in flight; for this case it removed the
stage and answered `dropped`, and the new note stayed in the inbox with
nothing telling the user. `drop` now withdraws whenever `meta.started()`:
the same withdrawn set JSON and MD are written and the MD names the note
with the set's files, so the user is told what to delete through the one
channel the SDD gives `drop`. Returning `dropped` with the note's path was
the alternative; it would have added a second shape for the skill to
handle, while the withdrawn path already exists and names every file the
delivery left. The cost is two inbox files for a delivery whose first write
never landed (a Kado error on the note, nothing in the vault) — the same
cost the design already accepts for a `set_json` in flight; `meta.json`
cannot tell a failed first write from a kill after it landed, and probing
the note would read a denied path as absent (memory rule: an empty Kado
answer hides a denial).

### WHY a Review Can Be Delivered Again (spec 052 T5.0)

WHY: `doc_mark` closed a delivery for good, so the review's own partly applied set, listed `open`, was refused as
`set-exists`, and a set the user deleted because Hashi refused it could not be built again. `deliver` now asks
`review_state.delivers_again`. The new set holds only what is not finished (`lib/review_landed`), a set that still waits is
never written over, and the user has seen the preview before `deliver` runs.

### WHY `drop` Reads the Set First and Refuses on Any `applied` Action

Coordinator decision 2026-11-12 (T4.4 fix round). A delivery that reached
`doc_mark` is a set Hashi may already have executed, in full or in part:
Hashi's `executor/jsonAppliedWriter.ts` rewrites `<stem>_instructions.json`
with `applied: true` per action it ran (monotonic, batched once per source
after the run). An earlier `drop` rewrote the set without looking — the
applied record was erased, `status` read the review as withdrawn while its
section sat in the periodic note (or its note had been moved), and the
withdrawn MD told the user to delete files Hashi had already moved. `drop`
now reads the set JSON at its path through Kado before it writes. One
action with `applied: true` is enough to refuse (`already-applied`): there
is no partial withdrawal — the actions Hashi ran cannot be undone by a set
with nothing in it, and a set that lists only the unapplied remainder as
withdrawn would still erase the record of what ran. The stage, the meta and
both inbox files stay as they are, and the answer names no content; the
user resolves the applied review by hand (the `applied` state offers that).

The set is read through `lib/review_state.read_set`, the same reader
`stem_state` uses, made public for this — a second parser would decide
"applied" differently one day. Absent (`KadoNotFoundError`) means nothing
landed at the path — a delivery killed before `set_json`, or a set the user
already deleted — and the withdrawal proceeds as before. Any other Kado
failure on that read stops the run through `kado_stops` (`kado-auth`,
`kado-unreachable`), never as absent: a key that cannot read the inbox would
otherwise withdraw over a set it was not allowed to see (memory rule: an
empty Kado answer hides a denial).

### WHY an Unreadable Set Still Withdraws

A file at the set path that is not JSON, not an object, or whose `actions`
is not a list of objects is not proof that Hashi applied anything — Hashi's
writer keeps the set a valid instruction set, so a broken file was broken
by something else. Refusing would leave a review nobody can close: `status`
reads such a set as `delivered` (docs/tomo/scripts/lib/review_state.md,
"WHY an Unreadable Set JSON Reads as `delivered`"), Hashi's validator
rejects it, and `drop` would be the only way out. So `drop` proceeds as it
did before this fix: the withdrawn set replaces the unreadable file. The
guard below still applies, so a file that changed under the read is not
overwritten blind.

### WHY the Set Write Is Guarded (`set-changed`)

Hashi may write `applied` between `drop`'s read and its write — the user
runs Hashi and `/review` in the same minute. The set JSON is therefore
written with `expected_modified` set to the `modified` the read returned,
the same guard the document mark uses. A refused guard (Kado's `CONFLICT`,
recognised by `is_conflict` exactly as on the mark, its `conflict` named
as on the mark) is `set-changed`:
`status: stopped`, nothing written, the stage and the meta unchanged,
resumable by running `drop` again — the second run reads the set as it is
now and refuses or withdraws on what it finds. Any other failure stays
`kado-write-failed`. The withdrawn MD is written under the `modified` of
one frontmatter read just before it (`review_state.md_modified`), none when
absent: Kado's write guard refuses an overwrite without `expectedModified`
whether or not anyone else touched the file (F-R3b-2, spec 047 walk R3b; the
earlier "not guarded, a read would cost a call" held only against a fake
without the guard). A refused guard there stays `kado-write-failed` (with its
`conflict`), not `set-changed`: the set JSON is already withdrawn, and the
second `drop` completes it as any failed MD write. A set absent on the read is written
without a guard, as before.

## WHY `--place-anchor` Exists

F5-AC7: when the configured place is missing, the preview offers the note's
headings. The user picks one in the dialogue; the skill passes it as
`--place-anchor`, and the plan is built with that anchor instead of the
setup's. The setup is not changed — the next period's note may have the
configured place.

## WHY `status` Goes Through `review_state.stem_state` (T4.3)

`status` reads `meta.json` for the document's path, the document's
frontmatter through Kado, resolves the inbox (config over profile — the
only part of the setup it needs, so an incomplete setup does not hide the
state) and hands the five inputs to `lib/review_state.stem_state`, the one
function that reads the set JSON and runs the probes (ADR-6). `start` hands
the same function the same inputs per listed document, so the two cannot
disagree about a stem; a test records both scripts' calls and compares
them. `status` prints the state as classified — `applied` stays `applied`
here even after `start` reported it once, because the "offered once" rule
belongs to the listing, not to a direct question — and `state: null` for a
withdrawn review, which the listing never shows. An inbox that nothing
names is `inbox-not-configured`, as in `preview`.

## WHY the Exit Codes and the Bare Class Name on stderr

As in `review-doc.py`: 0 for every outcome the skill can act on, 2 for a
bad invocation, 1 for an unexpected exception with its class name alone on
stderr. The delivery loop's stderr line names the step and the error class.
Nothing of the document, the section or the note reaches stdout or stderr
except through the SDD's preview field `section_md`, which the skill prints
to the user on purpose (F5-AC2). A bad call names the flag and what it expects,
never the heading or the key that was typed ([cli_parser.md](lib/cli_parser.md)).

## Kado Calls

`preview`: the document (1), the set read (1; its `actions` decide
`set-withdrawn`), the target candidates (1–2), a by-name search when
neither exists (1), the template and its variant for a new note (0–2). `deliver`: the same, then per uploaded step one probe and
one write, and the document mark (1). `drop` on a begun delivery: the set
JSON (1), then the two writes. `status`: the frontmatter (1), the set
JSON for an approved document (1), then for a waiting set one probe (insert
or replace: the target) or one to two (move: the source, then the
destination only while the source exists). A week stays well under the
budget.

## WHY the Delivery Helpers Live in `lib/review_delivery.py` (#260)

`review-instructions.py` stood at 630 lines against the constitution's L2
band. The helpers that need no `Run` — Kado's refused guard (`tool_error_payload`,
`tool_error_code`, `is_conflict`, `conflict_reason`; all but `is_conflict` removed
in spec 050, see docs/tomo/scripts/lib/review_kado_conflict.md) and the #258 record and
resume (`plan_record`, `replan_differs`, `resume_refusal`,
`report_delivered_plan`), with the two path shapers `delivery_paths` and
`public_paths` — moved to `lib/review_delivery.py` as public names. They take
the plan, the meta, the problems and the configured anchor they read, not the
script's `Run`, so the lib has no import back into the script. The script
keeps the context of one run, the Kado reads, the four subcommands and the
argparse wiring. The reason of a `doc-changed` stop is read from
`DeliveryStop.reason` (declared in `lib/staged_delivery.py`, `None` unless the
mark set it). Nothing the script prints changed; the delivery tests run
unchanged. Spec 050 replaced the four guard readers with `is_conflict`,
`conflict_name` and `conflict_of`, and since then a set step sets the same attribute, so the stop's
output tests the status for `doc-changed` and prints the attribute as
`conflict` on its own. A `doc-changed` stop therefore always carries
`conflict` (the mark is `doc-changed` only for a conflict), while a
`kado-write-failed` stop carries it only when a conflict refused the
write; the docstring contract says so.

## WHY the Target Reads, the Flags and the Guard Reading Live in Libs (spec 046 T6.2)

The script stood at 536 lines (cap 540), `lib/review_delivery.py` at 348
(cap 350) and `lib/review_section_set.py` at 199 (cap 200), with Phase 6
still to add code. Three seams of the script and its libs needed no `Run`
and moved unchanged, each into a lib of its own: the Kado reads around the
target note (`lib/review_target_read.py`: `note_text`, `locate`,
`template`), the argparse pieces (`lib/review_instructions_args.py`: the
`--stem` type and the `preview` / `deliver` flags with `ChoiceFlag`), and
Kado's refused guard read off a `KadoError`
(`lib/review_kado_conflict.py`, out of `review_delivery`). The section
report and record moved from `review_section_set` to
`lib/review_section_report.py`. `build_parser`, `load_run` and the
subcommands stay here: the parser names the script's defaults, and the
order of reads is the script's. One adaptation: `locate` answers None for
a period the setup's naming does not parse, and the script raises
`setup-invalid` with the same pointer, so no lib imports the script's
`Refused`. Nothing the script prints changed; the delivery tests run
unchanged, two source-reading pins follow the code to its new place.

## WHY the Run, the Delivery Writes and a Trimmed Header Live Elsewhere (spec 046 T6.4)

The script stood at 510 lines against the constitution's L2 guide (300 to
500 lines of dense logic). Two seams carry no CLI knowledge and moved
unchanged: the context of one call (`Run`, `Refused`, `NotFound`,
`build_run`, the setup lookups) into `lib/review_instructions_run.py`, and
the write side of `deliver` (the staged steps, the resume with stored
payloads, the overwrite of an applied set, the guarded document mark) into
`lib/review_instructions_deliver.py`. The script keeps `load_run`,
`preview`, `deliver`, `drop`, `status`, the parser and `main` — 242 lines.

Why `load_run` stays in the script: the document read and the Kado client
are made here (`Vault(KadoClient)`, `read_document`), because the tests
replace those two names on the script module. The lib's `build_run` takes
the vault and the document read as arguments, so no lib constructs a client
or imports the script. `drop` stays for the same reason and because the
skill tests read its source order (set JSON write before the MD write before
the `withdrawn` mark).

Why the set is read before the target note, in `build_run`: Hashi applies a
set at any time. A note read first and a set read after could pair a stale
note with an applied set and plan a second insert; reading the set first
makes the worst case a set that is newer than the note, which `deliver`
treats as written-over (`set_replaced`) rather than as a second insert. The
order was already fixed at T6.2 (`test_the_set_is_read_before_the_target_note`);
T6.4 kept it through the split.

Why the header docstring is shorter: it is the LLM-facing contract of the
CLI, so it keeps every subcommand, argument, output key, rule and exit code,
and only the narrative paragraph that described how `deliver` works inside
moved here. What it said, in short: `preview` reads the approved document
fresh through Kado and builds the plan against the target note as it is now;
`deliver` writes the new note (new-note mode), the set JSON and the set MD
through `lib/staged_delivery`, then marks the document with one write guarded
by the `modified` the reader saw; `meta.json` records each step and the plan
written (`delivered_plan`: mode, target, place, `anchor_picked` — never the
heading), and the payloads are stored in `<stage>/payloads.json` before the
first in-flight mark so a resume uploads exactly what the first attempt built
(see "WHY a Resume Uploads the Stored Payloads"); a stage without it writes
the rebuilt payloads and refuses `replan-differs` or `anchor-needed` where the
record and the rebuilt plan differ; a set at the stem's path that this
delivery did not write is `set-exists` while no action in it is applied and one still waits, and
is written over once any is applied or none waits (`set_replaced`); `drop` withdraws a begun
delivery with an empty-`actions` set and an MD naming the files the delivery
left, refuses when Hashi marked any action applied, and marks `meta.json`
withdrawn last; `status` goes through `lib/review_state.stem_state`. The
target reads are `lib/review_target_read`'s, the flags
`lib/review_instructions_args`'s, Kado's refused guard is read by
`lib/review_kado_conflict`.

One test follows the code to its new place: `test_review_skill_pass2`
collects the `Refused` tokens of the setup lookups from
`lib/review_instructions_run.py`. Nothing the script prints changed.

## WHY `SetRefused` Ends With Exit 1 (spec 052 T3.6)

See `lib/review_instructions_deliver.md` and `lib/set_check.md`.
