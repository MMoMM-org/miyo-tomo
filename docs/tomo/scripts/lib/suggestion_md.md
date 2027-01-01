# WHY: lib/suggestion_md.py

> Rationale for decisions in `tomo/scripts/lib/suggestion_md.py`.
> The module holds the line primitives every suggestions-document walker shares:
> the checkbox, bold-field and wikilink patterns, the helpers that read them, and
> `_parse_tags`.

## One Set of Primitives for Every Walker (D-08, epic #25)

WHY its own module: the walkers that moved out of `suggestion-parser.py`
(`moc_proposal_doc`, `daily_updates_doc`, `tag_handler_doc`,
`attachment_conflicts_doc`) and the parser itself must agree on what a ticked box,
a field line and a link are. A module under `lib/` cannot import from the
hyphenated `suggestion-parser.py`, so the primitives had to move below all of them.
Copying them into each walker would have created five definitions of "ticked".

The rationale for individual helpers stays where it was written:
`_wikilink_or_text` in "An Empty Wikilink Is Absence, Not a Value" and
`_wikilink_display` in "A Source Link's DISPLAY Text Is Parsed, Not Its Target",
both in `docs/tomo/scripts/suggestion-parser.md`.

## WHY the First Box Approves a Document (v0.2.0)

Triage and the state promoter each looked for `- [x] Approved` anywhere in the document. The text of a tag handler can hold
a done task like `- [x] Approved the budget`, and the user can write one. The next `/inbox` then built the instruction
set, with everything Tomo had ticked itself, before the user had decided anything. The box of the document stands at the
top, above every text, so the first one decides, in whatever state it is.

WHY one function: both scripts had the same pattern, each its own copy. A garden audit has the same box in the same place.

WHY a box that goes on after `Approved` is passed over (v0.3.1): the user can write `- [ ] Approved by Anna?` above the box, and
their tick below it did not count then. Tomo writes `Approved — check this box …`, Hashi writes `Approved`. When there is no such box,
the user has written into its label, and the first of any kind decides.

## WHY a Note of the User Decides Nothing (v0.3.0)

The document is the user's to edit, so it can hold notes of their own. Three loose rules read them as structure:

| The rule was | What a note did |
|---|---|
| any `## ` ends a part | `## Notes` below a suggestion took its tick away, without a word |
| a heading with a letter and a number is a suggestion | `### T5.5 done` was one without a source, and the coverage check stopped the document for good |
| a box counts when `approve`, `accept` or `delete` is in it | `- [x] Approved the budget` approved the declined suggestion above it, `- [x] Delete old photos` had its source deleted |

Now each rule is what `suggestions-render.py` writes: `begins_part` knows the headings of its parts, and `decided` the labels of
its boxes.

WHY `## Summary` is not among those headings (v0.5.0): it heads the first part, so nothing ends there. A user can well write such a
heading of their own below a suggestion or a day. All ticks after it were gone then, and the set said "Skipped by user".

WHY a sign can follow a label: the document writes `Approve (create this MOC …)`, and the Tasks plugin puts `✅ 2026-12-30` behind a box
the user ticks.

WHY `Approved` and `Accepted` alone count like `Approve` and `Accept` (v0.4.0): below a suggestion they mean the same, and the skill for
the format showed `Approved` there. The first version of the rule read them as a note, so that tick was lost without a word.
The ending is taken off before the comparison, so the decision inventory needs no new row.

WHY emphasis marks do not count (v0.4.0, for the box at the top v0.5.0): `**Approve**` is what the user made of the box. It was read before,
and so was a MOC added as `**[[Nights]]**`. An `Approve` that is crossed out (`~~…~~`) is not taken for the box.

WHY plain comparisons with `label` and `text` in `decided`: `tests/test_038_decision_inventory_join.py` reads the labels out of the code
and checks that each has a row in the decision inventory. In a regular expression it would not find them.

## WHY Each Label Fails in Its Own Direction (v0.5.0)

A box with more words than its label is a task of the user's, or it is the box of the document and the user has written into it. The text
does not tell which. The first rule took every such box for a task. That is right for a deletion and wrong for the rest: `- [x] Keep source files
for now` had the source deleted without a word. So `decided` asks for each label what is lost when it is wrong.

| Label with more words | It says | The other way, this was lost |
|---|---|---|
| `Approve`, `Accept` | what its tick says, when there is no such box without words; the first one counts | the approval: nothing was filed, and the set said "Skipped by user". For an entry of the day also its text: another accepted entry of the note had the note deleted |
| `Approve`, `Accept` beside the box of the document, or above the decision line | nothing | the user's no: `- [x] Approved the budget` approved a declined suggestion |
| `Keep source`, ticked | keep, wherever it stands and whatever the other boxes say | the note |
| `Force Atomic`, ticked | make the note | the text of a note that is deleted once its entry is in the daily note |
| `Keep source`, `Force Atomic`, not ticked | nothing | a tick at the box of the document |
| `Delete source`, `Delete` | nothing, also with the words in brackets | the note: `Delete source (after the talk)` is a condition |
| `Approved` at the top | what its tick says, when there is no such box without words (`is_approved`) | the approval of the whole document |

When Tomo is wrong in this direction, the user gets to see it: a note stays in the inbox, or a second document offers a note they can decline.

WHY the words count anywhere in the text for `Keep source` and `Force Atomic`: `Approve, but keep source files` says two things.

WHY any mark is a tick for these two: Obsidian shows `[/]` and `[-]` as ticked boxes. They were neither ticked nor empty for Tomo.
For `Approve` and `Delete source` only `x` counts.

WHY a text in a link does not count: a note or a MOC can be called `Force Atomic Note`.

WHY all boxes are read together and not one by one: whether `Approve but shorter` is the box is known only when no other `Approve` follows. The
caller says which lines belong together: a suggestion, an entry of the day, a new MOC, a group below its decision line.
