# WHY: lib/amend_set.py

> Rationale for decisions in `tomo/scripts/lib/amend_set.py`.
> The module builds what one `/amend` draft delivers (spec 051, SDD "Internal
> API Changes", "User Interface & UX", ADR-2, ADR-4): the one-action Hashi
> instruction set, its readable instructions file, and the approval view.

## WHY One Library for the Set, the Readable File and the View

All three are derived from the same three inputs: the stage state
(`AmendMeta`), the drafted block and the note text as read. `deliver` builds
them, a resumed `deliver` rebuilds them to compare with what already landed,
and the tests check them without Kado. A hyphenated script cannot be imported,
so the builders live in `lib/`, as `note_actions` does for `/note`.

## WHY Exactly One Action, `I01`

An amendment changes one section of one note (PRD F4-AC1). There is no
`move_note` and no `delete_source`: the target is a filed note the user keeps,
so the set never names it for cleanup (F4-AC3).

## WHY `inside` and `before` Only, Never `after`

`after` lands between the heading line and the section's own text. The
approval view words the two placements the user can pick as "end of section"
and "above the heading"; a third placement has no wording and no draft path,
so the builder refuses it rather than emit an action the user never saw.

## WHY the Insert Ends in a Blank Line

Hashi adds no blank line around an inserted block. Without one, the block
glues to the next heading (`inside`) or to the anchor heading (`before`). The
rule is the one `review_section_plan` uses (`blank_after`): a final empty line
unless the note already has a blank line at the insertion point. Keeping the
same formula keeps `/review` and `/amend` inserts byte-compatible.

## WHY the Fingerprint Is Computed From the Note and Cross-Checked

ADR-4 requires `expected_section_sha256` on every `replace_section`; Hashi
refuses the action when the section changed. The value is
`hashi_anchor.section_fingerprint` of the note text given, so it uses Hashi's
own line rules (ADR-2). The builder also refuses when that value differs from
the `section_sha256` the stage recorded: detecting a changed note is
`deliver`'s job (the `note_sha256` compare), and this check is a cheap second
floor so a fingerprint of the wrong text can never reach the wire.

## WHY the Readable File Carries `sources: []`

The `tomo:` block's `sources` lists files Tomo may clean up after the user
applies the set. The target is a filed note, never a source, so the list is
empty for every kind (F4-AC3). `render_instructions_md` gets no `run_id`, so it
emits no `tomo:` block of its own; the block is merged afterwards through
`stable_block(..., sources=[])`, whose `updated_at` is `generated`, so a
rebuild is byte-identical.

## WHY the Readable File Holds No Old Text and No Fingerprint

The inbox files may be read by other tools and synced; the old section text
stays in the note only (F5-AC3). `render_instructions_md` shows the new block
and never the `expected_section_sha256` field. The fingerprint is not secret
(ADR-2), but it means nothing to a reader.

## WHY the Readable File Says It Is a View

The user approves in Tomo before delivery; Hashi applies the JSON file, not
the Markdown one. An edit to the readable file changes nothing, so the file
says so in its first line under the title.

## WHY the Approval View Is a `diff` Fence

The view (`view.md`, in the stage, not the inbox) is what the user approves
on. A `diff` fence marks what Hashi will add (`+ `) and, for a replace, what it
will discard (`- `), with the untouched lines of the section as context. A
replace discards the sub-headings under the anchor too, which is easy to miss,
so the view says it in a line of its own (F3-AC2, F3-AC3). Because the view
lives in the stage, it may quote the old text.
