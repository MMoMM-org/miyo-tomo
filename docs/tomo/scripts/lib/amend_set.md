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
rule (`needs_blank_after`): a final empty line unless the note already has a
blank line at the insertion point. It is copied deliberately from
`review_section_plan.py` (`_first_delivery`, `plan.blank_after = ...`): there it
is an inline expression, not an importable function, and `/review` stays
untouched by spec 051.

Through `build_action` the rule always answers "needs a blank line": `inside`
inserts at the next heading of the same or higher level or at the end of the
file, `before` at the anchor heading itself, and neither is a blank line. It is
kept for parity with `/review` and tested directly on the helper. Trailing
blank lines of the draft are trimmed first, so the block ends in exactly one.

## WHY a CRLF Note Gets an LF Block

The note is read through Hashi's line rules: one trailing `\r` is dropped per
line, so the fingerprint, the view and the drafted block all work on LF lines.
The action's `content` is LF on purpose: Hashi 0.34.4 converts inserted and
replaced lines to the note's own line endings (`matchLineEndings`). A draft
typed with CRLF, with LF or with no final newline gives the same action.

## WHY Empty Drafted Content Is Not Re-Checked

An empty or blank-only draft is refused before Deliver by
`hashi_anchor.draft_findings` (check `blank`). `build_action` runs only on a
draft that passed it, so it does not repeat the check.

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

## WHY the Fence Grows With the Section

The diff shows the section's own lines, and a note's section may hold a code
block. With a fixed ```` ``` ```` fence, a context line `  ```` ` (indented two
spaces, which CommonMark still accepts as a closing fence) would end the view's
fence early, and everything below it would render as note text. The opening
fence is therefore `render_helpers.fence_for(body)`: one backtick longer than
the longest backtick run in the diff, and never shorter than four. `/note`'s
approval view uses the same helper, so both views share one fence rule.

## WHY Line Splitting and Blank Trimming Come From `hashi_anchor`

The drafted block is trimmed by `hashi_anchor.block_lines`, and the note's
lines come from `hashi_anchor.hashi_lines`, so the presence check (`block_present`)
and the emitted `content` read the same lines with the same whitespace rule.
See `hashi_anchor.md`, "WHY One Whitespace Rule for Blank".

## WHY `/connect` Takes the Envelope and the Readable File From Here (v0.2.0)

Both files of a `/connect` run are the same but for the actions and the line that says where to change things. A copy
could start to differ from the schema or from what the delivery compares. So `set_document` and `render_readable` take
any stage state with `stem`, `run_id`, `generated` and `profile`, and the line is a parameter.
