# Stale-write guards in instruction wire v5

Brainstorm result, 2026-12-27. It comes out of the `/connect` brainstorm (#300, #301) and is built first: see [2026-12-27-note-connect.md](2026-12-27-note-connect.md).

## Problem

Days can pass between Tomo reading a note and the user applying the instruction set in Hashi. The user may edit the note in that time. Four Hashi actions overwrite or delete without checking for that. A fifth problem links a MOC to the wrong note.

Read in the Hashi code on 2026-12-27 (`src/actions/`, `src/executor/planner.ts`); not reproduced live.

| Action | Emitted by | What the user can lose |
|---|---|---|
| `add_relationship` | `/inbox`, `/garden-audit`, later `/connect` | An edited `up::` or `related::` line: the first line with the marker is replaced whole |
| `update_tracker` | `/inbox` | A tracker value the user entered |
| `replace_between_markers` | `/review` | Edits inside a Tomo block |
| `delete_source` | `/inbox`, `/note` | Text added to the inbox note after Tomo read it. Trash or permanent deletion, depending on the Obsidian setting |

**Wrong MOC link.** `link_to_moc` runs even when the `move_note` of the same set failed, for example because the destination was taken after rendering. The MOC then links to the other note of that name. Hashi derives dependencies from `create_moc` only.

## Decisions

| Question | Decision | Why |
|---|---|---|
| Which actions get a guard | All four (owner, 2026-12-27) | One change to v5; afterwards no action overwrites unchecked. |
| New wire version | No. v5 is extended in place (owner, 2026-12-27) | v5 is days old and the owner knows of no other user. |
| Release order | Hashi first, then Tomo (owner, 2026-12-27) | Hashi 0.35.0 rejects unknown fields, so it refuses a set that carries the new ones. |
| Trackers | Guarded. This replaces the Hashi rule of 2026-04-29 that Tomo's value wins | Part of "all four". |
| Granularity | Per action. Only the change with the conflict is refused; every other change to the same note is applied (owner, 2026-12-27) | One edited line must not cost the user the rest of the set. |
| Required or optional | Required in v5 sets (proposed) | A producer cannot forget the guard. |
| Wrong MOC link | `link_to_moc` may carry `depends_on` in v5, and Tomo sets it (proposed) | Matching by title is not enough: `_merge_new_section_links` clears the title when several notes share a new section, and a new MOC linked into its parent has no `move_note`. Hashi's planner already honours `depends_on` on any action. |

## Design

### Guard fields

Field names are proposals; the SDD fixes them with Hashi.

| Action | Field | Compared with |
|---|---|---|
| `add_relationship` | `expected_line` (text) | The located marker line, without callout prefix and list bullet |
| `update_tracker` | `expected_value` (text, or the checkbox state) | The value currently in the field |
| `replace_between_markers` | `expected_block_sha256` | The lines between the markers, hashed like `expected_section_sha256` |
| `delete_source` (notes) | `expected_body_sha256` | The source note's body **without frontmatter** |
| `insert_under_marker` (optional) | `expected_absent_marker` | No line with this marker, for example `up::`, may exist in the note |

- Short values travel as text, as `edit_frontmatter.expected` does, so the message can name both values. Blocks and note bodies travel as a hash only, so no second copy of the user's text rests in the inbox.
- `expected_absent_marker` is for `/connect`: without it, an `up::` line the user added meanwhile would get a second one beside it.
- `delete_source` must leave out the frontmatter. Tomo writes its own state there after reading, and a whole-file hash would then refuse its own deletes.

### Rules in Hashi

1. The comparison runs inside the write callback, on the content Obsidian hands over. `delete_source` has no such callback, so it reads the file directly before trashing it.
2. A mismatch refuses **only this one action**: it writes nothing for it and names the note and what changed. All other actions in the set still run, including those on the same note.
3. A line, value or block that already equals the target counts as done, before the comparison. For `delete_source`, a source that is already gone counts as done. A re-run stays harmless.
4. The only exception is a real dependency, as today: a source is not deleted when the action that captured its content failed, and a MOC link is not set when its note was not moved.
5. A MOC link depends on the action that puts its note in place: the `move_note`, or the `create_moc` for a new MOC linked into its parent.
6. When several notes share one new MOC section, a failed move withholds only that note's bullet. The heading and the other bullets are still written; with no bullet left, no heading is written.
7. Changes made by the same set are not a conflict. Example: Obsidian may rewrite an embed in the source when `move_asset` renames the attachment, and the source must still be deletable.

### Also in the Hashi change

`remove_up_link` rebuilds the line from its links only, so plain text on that line is lost. It should remove just the one link.

### Changes in Tomo

- Every producer of the four actions fills its guard from the text it read: `render_garden_actions.py`, `render_up_preservation.py`, `render_inbox_actions.py`, `review_section_plan.py`, `render_source_actions.py`, `note_actions.py`.
- Every `link_to_moc` whose note is moved or created in the same set names that action in `depends_on`.
- `instructions-dryrun.py` rejects a v5 set without the guards.
- Hashi's vendored schema copy is updated in the same change.

## Transition

- The user applies waiting v5 sets that contain one of the four actions **before** updating Hashi. Afterwards Hashi rejects them.
- Between the Hashi update and the Tomo update, Hashi rejects every new set with these actions. The release notes say to update both together, Hashi first.
- v3 and v4 sets still waiting run unguarded, as accepted for spec 051.
- Kokoro amends ADR-038: v5 was extended in place, and why. The owner's go-ahead covers this one extension and is not a general rule.

## Testing

- Per guard, in both repos: unchanged → applied; changed → refused with nothing written; already at the target → done.
- One set with three changes to one note, one of them in conflict: the other two are applied, and the report names only the refused one.
- Shared hash vectors for the block and the body, as for `expected_section_sha256`.
- `delete_source`: a source whose frontmatter Tomo changed is still deleted; one with an added body line is kept.
- MOC link: a failed move withholds it; a successful one does not. Same for one of three bullets in a shared new section.
- `insert_under_marker` with `expected_absent_marker`: inserted when the marker is absent, refused when it exists.
- `remove_up_link`: other links and plain text on the line stay.
- One live walk: edit an `up::` line between delivery and apply, and see it survive.

## Open for the SDD

- `delete_source` for files that are not notes (audio, attachments) and for deletions the user asked for: which guard, if any.
- Whether every producer has the old text at hand when it builds the action, or needs another Kado read.
- Which text `/inbox` hashes for a source: the text the analyst read in Pass 1, not the text at rendering. Otherwise an edit between the two passes goes unnoticed.
- Several actions on one line in one set, including `remove_up_link` and `resolve_dead_link` before `add_relationship`: how rule 7 is implemented.
- How rule 6 is expressed: one action per bullet, or one action with a dependency per bullet.
- How Hashi's Instruction Fixer shows and edits the new fields.

## Not in scope

- A new wire version.
- Merging the user's edit with Tomo's change. A mismatch is refused, and the user asks Tomo again.
- Guards for other inserts, which overwrite nothing, and for moves, which already refuse a taken destination.
