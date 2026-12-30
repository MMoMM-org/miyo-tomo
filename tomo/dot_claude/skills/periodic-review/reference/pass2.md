# Periodic Review — Pass 2
# version: 0.5.1

Steps 6 to 9 of the periodic-review skill (`SKILL.md` beside `reference/`). Its Rules apply.

Add `--doc-path "<doc_path>"`, with the entry's `doc_path`, to every `parse`, `preview` and `deliver` call of steps 6 to 8.

## Conflict sentences

A `stopped` output with `conflict` is said by the sentence of its name, never by Kado's message; each step names the choices that follow it:
- `open-unsaved` → the document is open in Obsidian with unsaved changes; the user saves it (Cmd+S) or closes it, or waits about two seconds for Obsidian's auto-save.
- `changed-since-read`, or a name not listed here → the document changed since Tomo read it; trying again reads it again first.
- `name-taken` → a note with this name already exists; trying again unchanged fails again.
- `guard-missing` → Tomo wrote without the required check, and nothing was overwritten; this is a Tomo problem, please report it.

## 6. Continue an open review

```bash
python3 scripts/review-doc.py parse --stem <stem>
```

Branch on `status` first:
- `stopped` → the stopped rule.
- `not-found` → say the review document was not found at `doc_path` and ask `1 Start over · 2 Abort`. Start over → step 4 with the entry's `period` and `kind`. Abort → stop.
- `ok` → report `counts` (`kept`, `unticked`, `deleted`, `added`), then one plain line per entry of `warnings`:
  - `approved-line-missing` → the Approved line is missing; restore `- [ ] Approved` at column 0 and tick it.
  - `unknown-group` → a heading the parser does not know; its items do not land.
  - `duplicate-group` → the second heading of that name is ignored.
  - `frontmatter-broken` → the document's frontmatter could not be read; the period is taken from the stage.
  - `item-outside-group` → an item above the first heading; it is filed under an unknown group and does not land.
  - `section-checkbox-missing` → per entry of `section_problems`: the checkbox line of the section `<section heading>` (step 5) of its `key` is missing or broken; restore the line `restore`, verbatim, under that heading and run `/review` again. Stop after the warnings; nothing is delivered.

  Then: `approved` false → say the document is not approved yet and name the box `- [ ] Approved`; stop, nothing is delivered. `nothing_to_deliver` true → say nothing is ticked and ask `1 Start over · 2 Abort`; Start over → step 4 with the entry's `period` and `kind`, Abort → stop. Otherwise → step 7.

## 7. Preview

```bash
python3 scripts/review-instructions.py preview --stem <stem>
```

With a chosen heading add `--place-anchor "<heading>"`. Branch on `status` first:
- `stopped` → the stopped rule. `not-found` → as in step 6. `refused` → show `problems` and `errors` verbatim and stop.
- `ok` with a non-empty `problems` → one line per problem:
  - `not-approved` → name the box `- [ ] Approved`; stop.
  - `approved-line-missing` → say the Approved line is missing; restore `- [ ] Approved` at the line start and tick it; stop.
  - `section-checkbox-missing` → run `python3 scripts/review-doc.py parse --stem <stem>` and say its `section-checkbox-missing` line of step 6; stop.
  - `nothing-to-deliver` beside `choice-invalid` → only the line of `choice-invalid` applies.
  - `nothing-to-deliver` after a rerun with section choices → say that every section was kept or left out, so nothing is delivered, and that the document stays open; stop.
  - `nothing-left` → say that everything the document holds is in the target note already, or was dropped, kept or left out by the user, so nothing is delivered. Ask `1 Discard · 2 Abort`; Discard → the Discard line of step 1 with the entry's `stem` and `doc_path`, Abort → stop, the document stays open.
  - `nothing-to-deliver` → say nothing is ticked and ask `1 Start over · 2 Abort` as in step 6.
  - `place-missing`, `place-too-deep` or `user-heading-collision` with `mode` `replace` → say what is wrong with the heading above the Tomo marker in the target note: there is none (`place-missing`); it is one of the user's own sections, or another heading in the note has the same name (`user-heading-collision`); it is too deep to replace under, the review heading would pass level 5 (`place-too-deep`). Ask `1 Start over · 2 Abort`; Start over → step 4 with the entry's `period` and `kind`, Abort → stop.
  - `user-heading-collision` with `mode` `insert` or `new-note` after a heading pick (the rerun with `--place-anchor`) → say the target note holds a heading that clashes with the review: one named like the review heading, or the picked heading is one of the user's own sections; the user renames or removes the clashing heading in Obsidian. Ask `1 Start over · 2 Abort`; Start over → step 4 with the entry's `period` and `kind`, Abort → stop. Never print `headings` or ask for a number a second time.
  - `place-missing`, `place-ambiguous` or `place-too-deep` with `mode` `insert` or `new-note` → name `place.anchor` and `place.placement`, and say that this heading is not in the target note (`place-missing`), that the target note holds this heading more than once (`place-ambiguous`), or that the review heading would pass level 5 under it (`place-too-deep`); print `headings` as a numbered list and ask: Which number, or 0 Abort? A number → rerun `preview` with that heading as `--place-anchor`, keep it for step 8 and branch on the rerun by this list. 0 → stop.
  - `user-heading-collision` with `mode` `insert` or `new-note` before any heading pick → say a heading of the user's with the same name is never replaced and the review never lands inside one of the user's own sections; print `headings` as a numbered list and ask: Which number, or 0 Abort? (as above).
  - `set-exists` → say an instruction set for this review waits for Hashi and is not applied yet; nothing is delivered. Stop.
  - `set-withdrawn` → say an earlier Drop emptied the instruction set but did not finish (its readable file may still list the actions); nothing is delivered. Ask `1 Drop · 2 Abort`; Drop → step 9 with `<stem>`, Abort → stop.
  - `landing-off-limits` with no entry of `sections` carrying a `stop` → say that the "Tomo Review" section, placed at `place.anchor`, would land in an off-limits section, that the place is changed with `/review setup`, and that nothing is delivered; stop.
  - `section-missing`, `section-ambiguous`, `section-broken`, `section-moved`, `block-in-review-section`, `block-edited`, `items-without-place` or `landing-off-limits` with no other problem in `problems` →
    - Print the plan as `ok` with empty `problems` below does, without its question.
    - Then per entry of `sections` with a `stop` one line in `<language>` (`review.language` of `config/vault-config.yaml`, Read it), naming:
      - the section `<section heading>` (step 5) of its `key`; the `key` `tomo-review` is named "Tomo Review"
      - its `placement`; the `key` `tomo-review` has none
      - why it stops: its heading is not in the target note, is there more than once, Tomo's earlier block in it is broken, the block was moved under `block_at.heading`, the block sits inside the "Tomo Review" section, or it would land in an off-limits section
      - for `edit_state` `edited`: the user changed Tomo's earlier block since it was delivered, and replacing it discards these changes
      - for `edit_state` `unknown`: Tomo has no record of this block and cannot tell whether the user changed it, and replacing it discards any changes
      - for `block-edited` with `block_at`: the block sits under `block_at.heading`, and `replace` replaces it there
      - for `items-without-place`: the items of these sections were to go into the "Tomo Review" section, which was to stay as it is, so they have no place; either `skip` for every such section, or `replace` for the "Tomo Review" section
      - its `choices`: `skip` leaves the section out, `review` puts its items into the "Tomo Review" section, `confirm-moved` replaces the block where it sits now, `keep` leaves the block as it is and its new items do not land, `replace` puts the new text in its place
    - Beside another problem only that problem's line applies.
    - An entry with empty `choices` → say that it can only be aborted; nothing is delivered; stop.
    - Otherwise ask per listed section for one of its `choices`, or 0 Abort, and end the turn. The answer → rerun `preview` with `--confirm-moved <key>` for `confirm-moved` and `--section-choice <key>=<choice>` for every other choice, per listed section, and the section choice flags of the last `preview` for every section not listed, keep these flags for step 8 and branch on the rerun by this list; `ok` with empty `problems` → its bullet below, its question included. 0 → stop.
  - `choice-invalid` → say the note changed since the preview: the choice for each key in `choices_invalid` answers no stop of that section now; rerun `preview` without the section choice flags and branch on the rerun by this list.
- `ok` with empty `problems` → print `target`, `mode` (`insert`, `replace` or `new-note`), `place` (`anchor`, `placement`, `level`) and `section_md` in full, in a fenced block, copied from the Bash result, then per entry of `sections` the section `<section heading>` (step 5) of its `key`, its `placement`, its `mode` and its `lines` in a fenced block. For `mode` `keep` or `skip`, say that these lines do not land. For `mode` `done`, say that an earlier set of this review applied or dropped these lines and that they are not sent again. The entry with `key` `tomo-review` is the "Tomo Review" section itself: name it so, with its `mode` only. Then one line for `mode` `replace`, per entry of `notices` and per flag set:
  - `mode` `replace` → the note already holds Tomo's review section; it is replaced, not added to. With `review-section-kept` in `notices` or a `stop` in the entry `tomo-review`, leave this line out. Leave it out for `mode` `done` in that entry as well.
  - `heading-renamed` → the marker was found under a renamed heading; the section is replaced there.
  - `target_appeared` true → the target note was created since Pass 1; the plan targets it instead of a new note.
  - `variant_missing` or `templater_hint` → the template's Tomo variant is gone, or the template holds Templater code; the readable instructions say to run Templater after the move.
  - `template_unmergeable` → a plain note is built instead.
  - `unlanded-items` → `unlanded` kept items are under a heading the parser does not know and do not land.
  - `block-replaced` → per entry of `sections` with this notice: Tomo's earlier block in that section is replaced; edits inside the block are replaced, text outside it is kept.
  - `block-moved-confirmed` → that block is replaced where it sits now.
  - `review-section-kept` → the earlier "Tomo Review" section gets nothing new and stays as it is. With an entry of `key` `tomo-review` and `mode` `keep` in `sections`, say that the items in `section_md` do not land.
  - `section-dropped` → per entry of `dropped`: the section `<section heading>` of its `key` is left out, and the user's own `added` items in it are dropped with it.
  - `section-empty` → per key in `empty`: the section `<section heading>` is empty and receives nothing.

  Then ask `1 Deliver · 2 Abort` and end the turn. Say in one line before it that a change is made by editing the document and running `/review` again. Deliver → step 8. Abort → stop; nothing is written, the document stays open.

## 8. Deliver

```bash
python3 scripts/review-instructions.py deliver --stem <stem>
```

# STRICT — never write the review document, the instruction set, the new note or a file under `tomo-tmp/` other than `tomo-tmp/review/confirmed-<kind>.json` yourself, not through Kado and not with Write; only the review scripts write them, and the review agents their own files (the digests, `carryover.json`, `proposals.json`). Why: a hand-written document mark and a hand-edited `meta.json` make the next deliver or drop act on a delivery that never happened.

Add `--place-anchor "<heading>"` when a heading was chosen in step 7, and the section choice flags of the last `preview` of step 7, unchanged. Branch on `status` first:
- `delivered` or `resumed` → report `target`, `place`, `paths.set_json`, `paths.set_md` and `paths.note` when set, and "Next: review and apply the instruction set in Hashi, or by hand with the readable instructions." Then the step 7 notice lines for `notices` and `target_appeared`.
- `refused` → `name-taken` with `step` `note` → say a note at `exists_path` is not Tomo's and nothing was overwritten; stop. `name-taken` with `step` `set_json` or `set_md` → say an earlier instruction set of this review waits at `exists_path` and nothing was overwritten; for a fresh delivery the user applies that set in Hashi, or deletes it in Obsidian (with `step` `set_json` also the readable instructions beside it), then runs `/review` and chooses Resume; stop. `set-exists` or `set-withdrawn` → as in step 7. `replan-differs`, `anchor-needed` or `choices-needed` → the lines below. Any other → the step 7 lines; nothing was written.
  - `name-taken` with `step` `note` for an entry with `delivered_before` → say instead that the new note at `exists_path` may hold changes of the user's, that nothing was overwritten, and that the user moves or deletes it in Obsidian and runs `/review` again; stop.
  - `replan-differs` → say the vault changed since the stopped delivery: the target note or its place is not what the first attempt wrote for; nothing more was written, and Resume would refuse again. Ask `1 Drop · 2 Abort`; Drop → step 9 with `<stem>`, Abort → stop.
  - `anchor-needed` → say the stopped delivery used a chosen heading that is asked again: print `headings` as a numbered list and ask: Which number, or 0 Abort? A number → rerun `preview` of step 7 with that heading as `--place-anchor`, keep it for this step and branch on the rerun by the step 7 list. 0 → stop.
  - `choices-needed` → say the stopped delivery was begun with section choices that are asked again: rerun `preview` of step 7 and branch by its list.
- `stopped` → the payloads in `paths` already written count as done. Then by `conflict`:
  - `conflict` `open-unsaved` → say the sentence of `conflict` (Conflict sentences); ask `1 Retry · 2 Drop · 3 Abort`.
  - `conflict` `changed-since-read` or a name not listed there → say the sentence of `conflict` (Conflict sentences); ask `1 Retry · 2 Drop · 3 Abort`.
  - `conflict` `name-taken` → say the sentence of `conflict` (Conflict sentences); ask `1 Drop · 2 Abort`.
  - `conflict` `guard-missing` → say the sentence of `conflict` (Conflict sentences); ask `1 Drop · 2 Abort`.
  - no `conflict` → say Kado refused or failed at `failed_step`; nothing more was written. Ask `1 Retry · 2 Drop · 3 Abort`.
  - Retry → rerun `deliver --stem <stem>` and branch on it by this list. Drop → step 9 with `<stem>`. Abort → stop; the next `/review` offers Resume or Drop.
- `not-found` → as in step 6.

## 9. Drop a failed delivery

```bash
python3 scripts/review-instructions.py drop --stem <stem>
```

Branch on `status` first:
- `withdrawn` → say the set was withdrawn (nothing for Hashi to apply) and name every file in `paths` so the user can delete them in Obsidian.
- `dropped` → say only the stage was removed (`removed`); nothing was in the inbox. For a `failed-delivery` entry then run the `discard` call of step 1 with the entry's `stem` and `doc_path`, and branch on its `status` as there.
- `refused` → one line per problem:
  - `already-applied` → say Hashi already applied an action of this review, so nothing is withdrawn and nothing more is delivered; stop.
  - `setup-missing`, `setup-invalid` or `inbox-not-configured` → as the `refused` line of step 7: show `problems` and `errors` verbatim and stop.
- `stopped` → one line per problem, then one line by `conflict`:
  - `set-changed` → say the set changed between read and write.
  - `kado-write-failed` → say the withdrawal may be partly written (the set may already hold nothing for Hashi while the readable file still lists the actions) and nothing else changed.
  - `conflict` `changed-since-read` or a name not listed there, or no `conflict` → say the sentence of `conflict` (Conflict sentences) when set, then run `drop` once more. A second `stopped` → show it, say the next `/review` lists this review again and offers Drop, and stop.
  - `conflict` `open-unsaved` → say the sentence of `conflict` (Conflict sentences); never run `drop` again; say the next `/review` lists this review again and offers Drop, and stop.
  - `conflict` `name-taken` or `guard-missing` → say the sentence of `conflict` (Conflict sentences); never run `drop` again; say the next `/review` lists this review again and offers Drop, and stop.
- `not-found` → as in step 6.
