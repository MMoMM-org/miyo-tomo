# WHY: lib/review_state.py

> Rationale for decisions in `tomo/scripts/lib/review_state.py`.
> The module is the only owner of the open-review states of `/review`
> (spec 045, SDD Complex Logic `review_state`, ADR-2, ADR-6): the canonical
> state list, the one function that classifies a review document, the
> content-free `meta.json` reader, the probe-and-classify step one stem goes
> through, and the listing `start` prints.

## Step Numbers

The code comments and the module docstring of `review_state` use the SDD's
step numbers (Complex Logic: 0 to 9, with 3a and 3b), and the three state
conditions that take a rule of their own are named predicates
(`_is_finished_set_of_an_earlier_run` = 3a, `_is_delivery_complete_and_set_deleted`
= 3b, `_is_delivery_without_its_last_step` = 3). Older sections of this document
were written against an earlier numbering (a begun delivery as "step 1", the
withdrawn meta as "step 3", the two probes as "step 5/6"); read them by their
rule, not the number: the probes are now steps 7 and 8, the begun delivery is
step 3 and the withdrawn meta is step 2 (#261).

## The States as Implemented

The first row that fits decides. "Complete" means that `doc_mark` is in `steps_done`.

| Step | Document | Record (`meta.json`) | Set in the inbox | State |
|---|---|---|---|---|
| 2 | any | withdrawn | any | not listed |
| 2/3 | any | begun or complete | emptied | `failed-delivery` |
| 2/3 | any | none, or never began | emptied | not listed |
| 3a | any | present, never began, not `applied_reported` | every action finished | `open` |
| 3b | approved | `applied_reported`, complete or made by `start` | gone | not listed |
| 3b | approved | complete | gone, and the note holds every block delivered | not listed |
| 3b | approved | complete | gone, and the note does not | `open`, `delivered_before` |
| 3 | any | begun, not complete | any | `failed-delivery` |
| 3 | approved | none, or never began | gone | `failed-delivery` |
| 4 | not approved | none, never began or complete | none | `open` |
| 5 | approved | any | not readable | `delivered` |
| 6 | approved | any | every action applied or dropped | `applied` |
| 6a | approved | any | some applied, some waiting | `open`; `delivered_before` when complete |
| 7 | approved | any | a waiting move, source and destination there | `move-refused` |
| 8 | approved | any | a waiting section, target gone | `target-missing` |
| 9 | approved | any | otherwise | `delivered` |

## WHY One Function Owns the States

WHY: SDD Internal API Changes names six canonical states (`open`,
`failed-delivery`, `delivered`, `applied`, `move-refused`, `target-missing`)
and three readers of them: `review-session.py start` (the listing),
`review-instructions.py status` (one stem) and the skill's offers. A state
computed in two places drifts: `start` would call a review "open" while
`status` calls the same stem "failed-delivery". `review_state` is the single
function; `STATES` is the single list; every caller imports both and never
spells a state itself.

## WHY `stem_state` Is the One Probe-and-Classify Step (T4.3)

WHY: `review_state` is pure — it takes the document, the meta, the set JSON
and two probe answers and returns a state. Someone has to read the set JSON
and run the probes through Kado, and that someone was about to exist twice:
once in the `start` listing, once in `status`. Two copies would decide
differently which documents to probe, how to read a Kado failure and which
path to ask for. `stem_state(vault, doc, meta, stem, inbox)` is the one
function: it computes the set path, reads the set when the document is
approved, runs the probes the set needs, and calls `review_state`.
`open_reviews` calls it per document; `status` calls it for its stem with
the same five inputs. A test records the calls of both scripts and asserts
they are identical for the same vault, document and meta.

## WHY Steps 3–7 Read `applied` From the Set JSON (ADR-6)

WHY: Hashi never sets `tomo.state: applied` on anything. Its
`executor/jsonAppliedWriter.ts` rewrites `<stem>_instructions.json`
atomically and monotonically with `applied: true` on each action it
executed (per action id, batched once per source after the run). The set
JSON in the inbox is therefore the only place that says whether the review
landed, and `applied` per action is the only field to read. The document's
own state (`approved`) says "delivered", not "applied"; `meta.json` is
Tomo's record of its own writes and knows nothing of Hashi.

`move-refused` is read from what a refused move leaves behind: Hashi's
`actions/moveNote.ts` returns `failed` with "Inconsistent state — both
source and destination present" when the destination already exists, and
touches neither file. So an unapplied `move_note` whose `source` (the staged
copy in the inbox) and `destination` (the periodic note) both exist is the
refusal (step 5). A copy that is gone while the move is unapplied is a move
done by hand or a copy the user deleted: `delivered`, never a guess beyond
that. `target-missing` (step 6) is an unapplied `insert_under_marker` or
`replace_section` whose `target_path` no longer answers: the user moved or
deleted the periodic note after delivery, and Hashi would fail on it.

## WHY Withdrawn Is Tested Before the Begun-Delivery Reading

WHY: coordinator decision 2026-11-12. The SDD numbers the steps 1 (a begun
delivery, or approved without a set → `failed-delivery`), 2 (no set →
`open`), 3 (withdrawn → not listed). Read in that order, every dropped
review is listed as `failed-delivery` forever: `drop` after a partial
delivery keeps `meta.json` with its `steps_done` and `withdrawn: true`
(ADR-13 — Kado offers Tomo no delete, so the record of what was written
must stay), and that record satisfies step 1. The function therefore tests
step 3 first — `meta.withdrawn` — and only then step 1. Where the SDD's
numbering and this order disagree, this order is the one implemented; the
step names in the code keep the SDD's numbers so the two can be read side by
side.

A withdrawn meta also costs no probe: the answer is fixed before the set is
read, so `stem_state` returns before touching Kado.

### WHY an Emptied Set Withdraws Only Without a Begun Record (P5)

WHY: owner decision, spec 045 Phase 5 cleanup. Until then a set JSON whose
`actions` list is empty counted as withdrawn whatever `meta.json` said.
`review-instructions.py drop` writes that empty set first, the readable MD
second and marks `meta.json` last (docs/tomo/scripts/review-instructions.md,
"WHY `drop` Withdraws Instead of Deleting"); a Kado failure on the MD write
therefore leaves the set empty, the MD still listing the actions and the
meta unmarked. Read as withdrawn, that stem vanished from `start` after a
drop of a complete delivery (the document is `approved`, so the set is read)
while its MD in the inbox still named the actions, and only the one in-session
rerun the skill makes could finish it. The rule is now: a stem is withdrawn
when `meta.json` says so; an emptied set is `drop`'s signature and is trusted
only when no begun delivery record contradicts it (meta absent, or no step
done or in flight — a cleaned `tomo-tmp` after a finished drop). On a begun
stem that meta does not call withdrawn, the emptied set is a drop that did
not finish: `failed-delivery`, the state the SDD gives a begun-but-unfinished
delivery, so the next `/review` offers Resume and Drop again. Drop is the
path that works — it reads the empty set back (nothing applied), rewrites it
under the guard, writes the MD and marks the meta. Resume (`deliver`) on an
emptied set is refused as `set-withdrawn` (`is_emptied_set` is the one
predicate both use; docs/tomo/scripts/review-instructions.md, "WHY the
Second Set Is Refused Before Anything Is Built"), because on a delivery
stopped before `doc_mark` the loop would skip `set_json` as done, write the
MD with the actions and mark the document — an empty set that this function
would then read as `applied` (every action of none is applied). Listing the
stem with a seventh state was rejected: the skill's offers are the six, and
`failed-delivery` already names Drop.

The alternative order — an emptied set under a begun meta reading None, as
before — was the one bug the owner named; `failed-delivery` under an absent
meta was rejected because Drop on a stem with no begun record only removes
the stage (`dropped`) and the stem would be listed forever.

## WHY a Fresh Record Over a Fully Applied Set Reads `open` (T6.1 fix round)

WHY: owner decision 2026-11-12 — a rerun of a period writes its new set
over the first run's fully applied set instead of refusing `set-exists`
(docs/tomo/scripts/review-instructions.md, "WHY a Fully Applied Set Is
Written Over"). Between `review-doc.py replace --confirm` (a fresh
`meta.json`: no step done or in flight) and that delivery, the approved new
document sits beside the old set, and steps 4–6 read "every action
applied" as `applied`: the listing would report the rerun as finished once,
record `applied_reported`, and never offer the approved document again —
the rerun would be lost. So a record that is present but never began a
delivery, over a set whose every action is applied, reads `open`: the set
is the finished one of an earlier run, not this review's. `all_finished`
(first named `all_applied`; a dropped action counts since spec 052) is the
predicate; `may_be_overwritten`, which `review_delivery.second_set` takes,
is true for every such set, so the listing and the refusal cannot disagree; an empty `actions` list never
counts, that is `drop`'s signature and handled first. The rule needs the
meta to be present: with no stage at all (meta None) an approved document
beside an applied set is a finished review whose `tomo-tmp` was cleaned,
and `applied` stays the honest answer there — `start` writes it a minimal
meta with `applied_reported`, as before. A begun record over an applied
set is unchanged: `failed-delivery` without `doc_mark`, `applied` with it.

The rule also needs the record not to carry `applied_reported`
(`applied_reported(meta)` False). WHY: the minimal meta `start` writes when
it reports an applied review whose `meta.json` was gone — `{stem,
steps_done: [], failed_step: "", applied_reported: true}` — is present and
never began a delivery, so the rule as first written (873c8478) read it as
a rerun's fresh record over the earlier run's set and the next `start`
listed the stem `open` forever
(`test_start_reports_applied_once_also_when_the_meta_is_gone` caught it).
A record that reported the set as applied is not a fresh record over it:
it falls through to step 4 and reads `applied`, which `status` still
answers and the listing drops, as for every other reported stem. The
rerun's fresh record never carries the flag: `replace --confirm` resets
`meta.json`, and `start` writes the flag only beside a set it listed as
`applied`, which a fresh record cannot be (it reads `open`). Making the
listing's `applied_reported` filter part of the classifier instead was
rejected: `status` answers `applied` for a reported stem by design (see
"WHY `applied` Is Offered Once, and the Listing Applies It").

## WHY a Dropped Change Counts as Finished (spec 052 T3.4)

WHY: Hashi marks an action `dropped: true` when the user drops the change
after a refusal, and never attempts it again (spec 052, solution.md
"Consumer contract (Hashi)", §4). A set whose actions are all applied or
dropped therefore has nothing left to do. With `applied` alone counted it
read `open` or `delivered`, `/review` offered it again, and a new delivery
undid the user's decision. `landed_set.is_finished` (applied or dropped, exactly `true`)
is the one test; the set reads `applied` also when every change was dropped.
A seventh state was rejected: its offer would be the same single line, and
the skill's line says "applied or dropped".

A set with dropped and waiting actions and none applied still waits: it
reads `delivered` (or what the probes say) and stays `set-exists`, because
the user may still apply the rest. The probes look at waiting actions only;
a dropped move whose target exists is a decision, not a refusal.
`drop` keeps asking `any_applied`: withdrawing a set nothing of which
reached the vault loses nothing.

## WHY a Partly Applied Set Reads `open` (spec 046 T5.4, ADR-12)

WHY: a mapped delivery into an existing note is a set of several actions
(`I01…In`: the sections, then "Tomo Review"), and Hashi resolves each on
its own — one section can fail (its heading was renamed, its markers were
edited) while the others land. Hashi writes `applied: true` only for an
action it applied, so a failed one stays unflagged. Before spec 046 such a
set read `delivered` ("waits for Hashi or by hand; no second set is
delivered"), and the next `/review` of the period met `set-exists` and
`drop` met `already-applied`: the review was stuck (SDD research finding,
README Decisions Log 2026-11-14). ADR-12 says a set with any applied
action can be overwritten by a new delivery, so the listing must offer
one. `partly_applied` (step 6a: some actions applied, some not finished — `any_applied`
and not `all_finished`) therefore reads `open`, the state whose offers lead
there: Continue runs step 6 (parse) and step 7 (preview), which re-plans
from the note as it is — the landed sections become `replace`, the failed
one is planned again or stops for the user's choice — and step 8 delivers
the new set over the old one (`_overwrite_step` with the `modified` guard,
wired by T5.5); Start over and Abort keep their meaning.

Step 6a sits after step 6 (every action finished → `applied`) and before
the probes of steps 7 and 8: no partly applied set needs a probe, and
`stem_state` returns `open` without a Kado call. A partly applied set can
only be a multi-action set into an existing note (a new note's set is one
`move_note`), so `move-refused` is never shadowed. A begun delivery without
`doc_mark` over such a set is still `failed-delivery` (step 3 comes first):
the resume of that delivery is the open question there, not the old set.

The alternatives were rejected. A seventh state (`partly-applied`) needs
its own offer in the skill (`tests/test_review_skill.py` pins the skill's
offers to `STATES`), and its offer would be `open`'s Continue — the same
path under a second name, the reason the earlier seventh states were
rejected above. `failed-delivery` offers Resume and Drop: Resume runs
`deliver` straight away, without the preview that shows the user the
re-plan and its stops, and the delivery it would resume had finished
(`doc_mark` recorded). Keeping `delivered` keeps the dead end.

`SECTION_ACTIONS` names the action kinds that write into an existing note
— `insert_under_marker`, `replace_section` and, since spec 046,
`replace_between_markers` — so step 8 (`target-missing`) and the probe in
`stem_state` treat a section's own action like the "Tomo Review" action.

## WHY a Deleted Set Is Judged by the Note (spec 052 T5.0)

WHY: the rule in the next section took every deleted set for an applied one. Hashi 0.36.0 refuses a set from before
the update as a whole; the user deletes it, and the review vanished with everything they had edited in its document.
A new review of the period was the only way on, and the edits had to be copied by hand.

The rule now, for a complete delivery whose set is gone:

1. The record says `applied_reported`: finished. `start` saw the set applied, or found the text in the note once.
2. The target note holds every block of the delivery, unchanged ([review_landed.md](review_landed.md)): finished.
   `start` records `applied_reported` for it without a word, through the `finished` list of `open_reviews`. The
   note goes on living: without the record, a task ticked in the block a week later would bring the review back.
3. Otherwise: `open`. The set was never applied, or only in part, or the user changed a block after applying it.

Case 3 holds one doubt: applied, changed in the note, deleted, all before the next `/review`. Tomo cannot tell it
from a refused set, so it offers the review once. Nothing can be lost there: the preview leaves out what the note
holds and asks before it replaces an edited block. `Discard` ends the review.

No new state was added. `open` has the offers the user needs, Continue and Discard among them; the entry's key
`delivered_before` lets the skill say why the review is back. It is set for a partly applied set too, because the
sentence and the way on are the same. The key is only present when true.

This replaces the reading of 2026-11-12 that a deleted set is the user's abort. An abort now takes one `Discard`.
The owner confirmed the new rule on 2026-12-30.

A lost record (`meta.json` gone, no set) stays `failed-delivery`: nothing proves that the delivery completed. Resume works
since the document's path comes from the listing ([review_doc_read.md](review_doc_read.md)); it sends only what the
note lacks. The record `start` makes for a reported review without one holds `applied_reported` alone; such a
review is finished too when its set goes, and read `failed-delivery` before.

### WHY `delivers_again` Is Asked by `deliver`

WHY: a partly applied set read `open` (step 6a), but `deliver` looked at `doc_mark` alone and refused `set-exists`,
so Continue led nowhere for the review's own set. `delivers_again` answers for `build_run` with the same
classification the listing uses: complete, and listed `open`. Then the record is opened again
(`ReviewMeta.begin_again`), in memory first, so a refused run leaves `meta.json` as it was. A set that waits
untouched stays `delivered` and `set-exists`.

## WHY a Complete Delivery Whose Set Is Gone Is Not Failed (Phase 6, pre-live-walk)

"Finished" in this section holds since spec 052 only for a set that was applied; see the section above.

WHY: owner decision 2026-11-12, for a set that was never applied replaced on 2026-12-30 (section above). The
"approved document without a set →
`failed-delivery`" clause was written for a lost record: the document says
`approved`, so a delivery wrote the set once, and with no set and no
`meta.json` the honest offer is resume or drop. But the same clause fired
for a delivery that *finished* — `meta.json` records `doc_mark` in
`steps_done` — whose set JSON the user deleted from the inbox by hand after
Hashi applied it (Hashi marks actions `applied` and never deletes a set;
only the user does). That stem was listed `failed-delivery` on every
`/review`, and Resume → `deliver` refused `set-exists`, because
`review_delivery.ReviewMeta.second_set` is True whenever `doc_mark` is done,
whatever sits at the path: the skill then said a set waits for Hashi
although none was there, forever, with Drop the only way out — a Drop that
writes a withdrawn set for a review that had landed.

The rule now (step 3b, between the fresh-record rule and step 1): an
approved document with no set JSON whose record carries `doc_mark` is
finished and not listed — None, the same value `applied_reported` and
`withdrawn` lead to, so `status` prints `state: null` for it. The three
conditions are all needed. `doc_mark` is the proof the delivery completed;
without it (a begun record that died at the mark, a lost `meta.json`, a
fresh record that never began) the set's absence still means a delivery to
resume, and `failed-delivery` stays — and there `deliver` does resume,
since `second_set` is False with no set at the path. The document must be
approved, because `stem_state` reads the set only for an approved document
and a pending one with a complete record has always read `open` from the
meta alone. The set must be absent: a complete record beside a present set
keeps reading from the set (`applied`, `delivered`, the probes, the
half-withdrawn emptied set as `failed-delivery`). The neighbours are
untouched: `withdrawn` is tested first as before; the fresh-record-over-
applied-set rule needs a present set; meta None keeps its reading, since a
record that is gone cannot prove the delivery completed, and the owner
chose not to guess — an approved document with no meta and no set stays
`failed-delivery`, the "lost record" case the clause was written for.

The stem still costs the one set read per `start`: finished is learned from
the set being gone, and a withdrawn meta is the only answer known before
Kado is asked. Start over keeps working for the period afterwards: the
document is still found by its frontmatter, `write` refuses `review-exists`,
`replace --confirm` resets `meta.json` (no step done), the rerun reads
`open`, and its `deliver` meets no set at the path. The alternative — a
seventh state, or listing it `applied` once more — was rejected: the review
was already applied and, when `start` listed it, already reported; a
deleted set is the user's tidy-up, not news.

### WHY Hashi's Cleanup Needs No New State (spec 046 T6.3)

WHY: owner decision 2026-11-17. Since review peers carry `tomo.sources`
(`review_delivery.md`), Hashi's cleanup after a full apply trashes the review
document, the peer and the set JSON — the paragraph above ("Hashi never
deletes a set") holds only for a Hashi with `cleanupAfterFullApply` off. No
code here changed; the three outcomes are pinned in
`tests/test_review_e2e_cleanup.py`:

| Document | Set JSON | Listing | `status` | Next `/review` of the period |
|---|---|---|---|---|
| gone | gone (full cleanup) | not listed | `not-found` | `write` finds no document, writes it and resets `meta.json`; `deliver` meets no set → re-run against the note |
| gone | left (cleanup stopped after the sources, peer left or gone) | not listed | `not-found` | as above; the applied set is written over (`second_set` is False for an applied set) |
| left | gone (the document trash warned, cleanup went on) | not listed (step 3b: the note holds the blocks) | `state: null` | `write` refuses `review-exists`; `replace --confirm`, then delivers |

The listing is driven by the inbox's review documents: a stem whose document
is gone is never classified, so it cannot read `failed-delivery`, whatever
its `meta.json` says. The re-run needs neither the old document nor the old
set: `write` keys on the document path, and the plan reads the target note's
markers.

## WHY a Begun Delivery Is Read Through `ReviewMeta.started()`

WHY: coordinator decision 2026-11-12, from the T4.2 fix round. The SDD's
step 1 says "`meta.failed_step` set". A delivery killed after a recorded
non-final step — `steps_done: ["note"]`, `failed_step: ""`, the kill landed
between `record(note)` and the in-flight mark of `set_json` — has no
`failed_step`, and under the SDD's wording it reads `open`: the next
`/review` offers a fresh Pass 1 on a review whose new note already sits in
the inbox. `lib/review_delivery.ReviewMeta.started()` (a step done or one
in flight) is the reading `drop` and `preview` already use for the same
question, so `review_state` reuses it rather than carrying a third
definition of "began": a begun delivery without `doc_mark` in `steps_done`
is `failed-delivery` (resume or drop), whatever the document and the set
say. A complete delivery (`doc_mark` recorded) falls through to the set.

### WHY `review_state` Imports `review_delivery` and the Cycle Was Broken in `note_meta`

`review_delivery` imported `META_FILE` from this module; this module now
imports `ReviewMeta` from `review_delivery`. The constant was the only
reason for the back edge, and it is not this module's: `meta.json` is the
file name of every staged delivery, `/note`'s as much as `/review`'s, and
`lib/note_meta.META_FILE` already owns it for `staged_delivery`. Both
modules now take it from there (this module re-exports it, so
`review-doc.py` keeps its import). The alternative — a function-local
import inside `review_state` — hides a dependency that a reader of the
import block should see. The module is no longer stdlib-only; the three
scripts that import it already load the delivery libs.

## WHY the Probe Answers "Absent" Only on `KadoNotFoundError`

WHY: an empty Kado answer may hide a denial (memory rule, SDD Rule 6). Each
probe — the set JSON, the move's source, the insert's target — reads
"absent" only when Kado says NOT_FOUND. A refused key stops the run as
`kado-auth`, any other failure as `kado-unreachable`, through
`review_vault.kado_stops`, the same mapping every Pass 2 reader uses. The
alternative, reading a failed probe as "not there", would turn a key that
cannot reach the inbox into `failed-delivery` for every approved review
(offering resume and drop on sets that exist) and a key that cannot reach
the periodic notes into `target-missing`. `KadoClient.path_exists` is not
used for the same reason: it is correct, but a probe that catches only
NOT_FOUND inside `kado_stops` says the rule in one place.

### WHY `read_set` Is Public and Carries `modified`

WHY: T4.4 fix round, coordinator decision 2026-11-12. `review-instructions.py
drop` must know whether Hashi applied any action before it rewrites the set
(docs/tomo/scripts/review-instructions.md, "WHY `drop` Reads the Set
First"). A private `_read_set` would have been copied into the script, and
two readers of the same file would drift on what "unreadable" means. The
reader is public, and it returns the file's `modified` beside the parsed
object (`SetRead`), because `drop` writes the set back with that value as
`expected_modified`; reading the file twice to get it would cost a call.
The rules are unchanged: None only on `KadoNotFoundError`, `{}` for a file
that is not a JSON object, any other Kado failure stops through
`kado_stops`. `stem_state` reads `.data` and ignores `modified`.

`md_modified` is the readable set's stamp for the same reason on the MD
(F-R3b-2): Kado refuses an overwrite without `expectedModified`. It raises
any Kado failure but NOT_FOUND instead of stopping through `kado_stops`, so
the writer reports it as that write's failure (`deliver`'s resumable
`set_md` stop, `drop`'s `kado-write-failed`).

## WHY Only Approved Documents Are Probed, and the Step 5/6 Probes Are Lazy

WHY: ADR-6 and the coordinator's cost decision 2026-11-11. A set JSON can
exist only for a document that went through `deliver`, and `deliver`'s last
step marks the document `approved`; a pending document therefore costs no
read. A begun delivery on a pending document (`steps_done` non-empty, the
mark not yet written) is caught by step 1 from the meta alone, so skipping
its probe loses nothing. The step 5/6 probes run only for a set that is
present, not withdrawn and not fully applied, and only for the paths the
set's one action names: a `move_note` probes its `source` first and its
`destination` only when the source still exists (a gone source is
`delivered` whatever the destination says); an `insert_under_marker` or
`replace_section` probes its `target_path`. The paths come from the set
JSON, not from `meta.json` or the document, because the set is what Hashi
executes — if the two disagreed, the set would be the one that failed.

Kado calls of one listing: one `byFrontmatter` query, one frontmatter read
per hit (T2.3), plus per approved document with an open meta one
`read_file` of the set, plus one read of the target note for a complete delivery whose set is gone (and of the
review document when the delivery kept no record), until `applied_reported` is written, plus for a set that waits one probe (insert or
replace) or one to two (move). A closed meta (withdrawn) costs none.

WHY `stem_state` checks `withdrawn` before the set read although
`review_state` checks it again: the early return exists to skip the Kado
read of the set, not to classify. A withdrawn review is never listed
whatever its set says, so reading the set would spend a call (and risk a
`Stopped` on a refused key) for an answer already known. The repeated check
in `review_state` is the classifier's own rule for callers that hand it a
set directly; neither check replaces the other.

## WHY `applied` Is Offered Once, and the Listing Applies It, Not the Classifier

WHY: SDD step 4: "applied (reported once: `meta.applied_reported`)". The
review is finished; the user should hear it once and not on every later
`/review` while the document and the set linger in the inbox. The
classifier stays pure: `review_state` returns `applied` whenever every
action carries `applied: true`, and `status` therefore keeps answering
`applied` for the stem — the truthful answer to a direct question.
`open_reviews` is the offer, so it is the listing that drops an `applied`
review whose meta carries `applied_reported`; `review-session.py start`
writes the flag for every `applied` review it listed, after the listing,
because the script that reports is the one that knows it reported. A
missing meta (a cleaned `tomo-tmp`) gets a minimal one with the flag, or the
review would be offered on every start.

## WHY `review_state` Returns None for "Not Listed"

WHY: the canonical list has six states and "a withdrawn set is not listed"
is not one of them. A seventh name would leak into `start`'s output and
the skill's offers; None is the honest value for "nothing to offer", and
`open_reviews` drops it. `status` on a withdrawn stem prints `state: null`
for the same reason.

## WHY an Unreadable Set JSON Reads as `delivered`

WHY: a file at the set path that is not JSON, not an object, or whose
`actions` is not a list of objects exists and is not Tomo's withdrawal.
`failed-delivery` would offer resume (which refuses: `set-exists`) and drop
(which overwrites a file Tomo cannot read); `applied` would claim what
nobody verified. `delivered` — waits for Hashi or by hand — is the state
under which the user looks at the inbox, and Hashi's validator will say what
is wrong with the file. An empty `actions` list is the withdrawal signature,
because only `drop` writes one: `nothing-to-deliver` refuses before a set is
built — read as withdrawn without a begun record, as a drop that did not
finish under one ("WHY an Emptied Set Withdraws Only Without a Begun Record").

## WHY an Unsafe `review_stem` Is Skipped, Never Read as Meta-Absent

WHY: `read_meta` returns None for a stem that fails `safe_stem`, and until
T4.3 the listing classified such a document as if its meta were absent —
`open` or `failed-delivery`, with a stem the skill would then pass to
`review-read.py --stem`, which exits 2. A document whose `review_stem` (or,
without the key, whose `review_period`) is not a plain folder name is
listed under `skipped_review_docs` with reason `stem-unsafe`: visible, never
offered, never probed. The vault is the source of truth and a corrupted
record must stay visible (design-for-corruption rule), but it must not
become an offer no later step can act on.

## WHY the Document Is the Source and `meta.json` Only Adds

WHY: ADR-2: the open state lives in the vault. The review document finds
itself by `tomo.doc_type=review` even when renamed, and its top-level
`review_period`, `review_kind` and `review_stem` keys say which review it
is. `meta.json` under `tomo-tmp/review/<stem>/` is content-free and may be
gone (a cleaned `tomo-tmp`, a new container home); it adds Tomo's own
record — `steps_done`, `failed_step`, `withdrawn`, `applied_reported` —
nothing more. A missing or unparsable `meta.json` therefore counts as
absent, never as an error: an approved document with no meta and no set is
`failed-delivery`, which offers resume or drop — the honest answer when the
delivery's record is lost (a record that says `doc_mark` is the one case
read otherwise; "WHY a Complete Delivery Whose Set Is Gone Is
Not Failed") — while an approved document with no meta but a
set in the inbox is whatever the set says. A document whose frontmatter
Kado cannot read or that carries no `review_period` is listed under
`skipped_review_docs` with its reason rather than dropped.

## WHY `new_read` Is the Presence of `proposals.json` (Spec 047 Walk F-R3b-3)

WHY: in the spec 047 live walk a quarter Pass 1 finished its proposals, then
its `write` stopped, so the older review document of the period stayed in
the inbox, state `open`. The state cannot tell that apart from an open
document with nothing behind it: the document and `meta.json` are the old
run's. The stage can: `review-doc.py` deletes `proposals.json` when `write`
or `replace --confirm` writes the document and when `replace --abort`
discards the read, so a `proposals.json` next to an open document is a newer
Pass 1 whose document was never written. `open_reviews` therefore sets
`new_read` per entry from `<meta_root>/<stem>/proposals.json` existing — a
file check only, its content is never read, and any other stage file
(`meta.json`, the read, the digests) leaves it false. It is a listing key,
not a state: the review is `open` either way and every other reader of the
state (`status`, `deliver`) is unchanged. The file name is a local constant
because `review-doc.py` (hyphenated, a script) cannot be imported from
`lib/`; it must stay equal to that script's `PROPOSALS_FILE`.

## WHY `read_staged` Is a Manifest Without `proposals.json` (Spec 047 v1.14)

WHY: once a period's review document is written, a newer read of the same
period can stop before its proposals (a stopped digester round, a closed
session). `review-read.py` writes `manifest.json` last, so such a read stands
in the stage as a complete stored read without `proposals.json`, beside the
open document. With `new_read` alone the entry looked like any `open` one:
Continue ran Pass 2 on the old document and Start over passed `--fresh`,
which threw the stored read away (live-walk open item of F-R5-2, "a read
interrupted on a period whose document is open cannot be resumed"; owner
decision 2026-11-29). `open_reviews` sets `read_staged` when the stage holds `manifest.json` and no `proposals.json`.
`new_read` keeps priority: once `proposals.json` exists the entry is `new_read` and `read_staged` stays false, so the two are never both true.
The proposals are the further step, and the skill's Replace path writes
them without a new proposer run. A read that crashed before its manifest
leaves no `manifest.json` and reads as no read, the same rule
`review-read.py` applies. A written document's stage holds only `meta.json`
(and `payloads.json`) after `review_stage.discard`, so both keys stay false.
The file name is `review_stage.MANIFEST`, imported rather than spelled a
second time; `review_stage` does not import `review_state`, so there is no
cycle. Like `new_read` it is a file check only and a listing key, not a
state.

## WHY a Discarded Document Is Never Listed (Spec 047 Walk F-R5-2)

WHY: `review-doc.py discard` marks an open review document `tomo.state:
discarded` and keeps the file (the owner's decision; WHY in
`docs/tomo/scripts/lib/review_discard.md`). `open_reviews` skips a document
whose `doc_state` is `DOC_STATE_DISCARDED` before `read_meta` and
`stem_state`, so the mark is all it takes and the entry costs no Kado call.
It is a named constant beside `DOC_STATE_APPROVED`, so the script that
writes the mark and the listing that reads it cannot spell it differently.
The skip lives in the listing, not in `review_state`: `discarded` is not
one of the `STATES`, and the one-stem reader (`review-instructions.py
status`) is unchanged. A later `/review` of that period still meets the
file at the document's name: `write` refuses `review-exists` and the skill
asks before replacing it.

## WHY the Stem Falls Back to `<period>_review`

WHY: SDD Data Storage Changes fixes the stem as `<period-name>_review`.
A document written before `review_stem` existed, or one whose key the user
removed, still names its period; deriving the stem from it keeps `meta.json`
and the set JSON reachable instead of listing a review no later step can
act on.

## WHY One Stem Guard (`safe_stem`) Lives Here

WHY: a stem names a folder *under* `tomo-tmp/review/`, and three callers
joined it onto that root — `read_meta` here, `review-read.py --stem` and
`review-doc.py --stem`. Each had its own copy of the check, and the copies
drifted: `review-read.py` refused `.` while `review-doc.py` did not, so
`review-doc.py write --stem .` would have staged, written and then deleted
files in `tomo-tmp/review` itself, beside every other review's folder, and
`read_meta(root, ".")` read `tomo-tmp/review/meta.json` as if it were a
stem's. One predicate, `safe_stem`, now refuses what cannot be a plain
folder name — empty or whitespace, `.`, `..`, anything carrying `/` or
`\` — and the three callers call it; the CLIs keep their argparse
`type=` wrappers only to turn `False` into exit 2. It lives in this module
because this module already owns the stem's shape (`STEM_SUFFIX`) and the
stage layout (`<root>/<stem>/meta.json`); a guard beside the layout it
guards cannot drift from it. The check is a substring test on purpose: a
`..` anywhere (`a..b`) is refused although it is a legal folder name, since
no `<period>_review` stem ever contains it and the cost of a false refusal
is one exit 2.

## WHY the Listing Is Ordered by Period Start

WHY: SDD `OUTPUT: list ordered by period`. Weeks and months interleave
(`2026-W09`, `2026-03`, `2026-W13`), so the order is the period's first day
under the configured week rule **and the configured name formats**, name as
the tie-breaker; a period name no format parses sorts last so the listing
never hides it. The sort is stable across runs, which lets the skill number
the offers.

`open_reviews` takes `formats` (merged over `period.DEFAULT_FORMATS`, the
same merge `period.parse_args` does) because the first version ordered with
the defaults alone, and the default week format `GGGG-[W]WW` carries ISO
tokens: `period.parse_name` applies the ISO rule to upper-case week tokens
whatever `rule` says (`iso-tokens-need-iso-rule`), so the configured rule
was silently ignored. Under a confirmed Sunday/1 setup with `gggg-[W]ww`,
`2027-W01` starts 2026-12-27 and belongs before the month `2027-01`; ordered
with `GGGG-[W]WW` it starts 2027-01-04 and lands after it. The T2.3 code
review caught this; `start` now passes `review_config.configured_formats`
together with the rule, so the listing counts weeks the way the request does.

## WHY the Kind Is Inferred by Parsing, Not by a Letter

WHY: a document without `review_kind` (written before the key existed, or
the key removed by the user) still needs a kind for the listing and for the
format its period is parsed with. The first version guessed `week` when the
name contained a `W`; that letter is an artefact of the default format, not
of the kind — a week named under `gggg.ww` (`2027.01`) carries no `W` and
was listed as a month, parsed under `YYYY-MM` and sorted last. The kind is
now the first kind, in `KINDS` order (week before month), whose configured
format parses the name; a name no format parses falls back to the letter
guess so the listing still shows a kind for it: `W` is a week, `Q` a quarter
(spec 046 T1.4), anything else a month. Week first because a name
that parses under both (a week format `gggg-ww` and the month format
`YYYY-MM` both accept `2027-01`) is an ambiguity the frontmatter normally
settles; the fallback only has to be deterministic, and the SDD's listing
puts weeks first.
