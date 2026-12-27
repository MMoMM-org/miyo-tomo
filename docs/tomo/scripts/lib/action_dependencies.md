# WHY: lib/action_dependencies.py

> Rationale for decisions in `tomo/scripts/lib/action_dependencies.py` (spec 052 T1.4, ADR-4).
> The module names, on each action, the move or new MOC of the same set it needs, and removes
> dependents when an action is left out. No Kado, no clock, no file I/O.

## WHY Tomo Names the Dependencies

When Hashi cannot move a note, the place is often occupied by another note of that name. A MOC
entry would then link to the wrong note, and a relationship or insert would write into it
(PRD F5-AC3). Hashi derives only one such edge itself: `link_to_moc` and `add_relationship` whose
target is a new MOC. Tomo knows the rest and declares all of them, the derived one included; Hashi
unites both.

## WHICH Field Names the Note

| Kind | Writes into | Newly written text | Text that was there before |
|---|---|---|---|
| `link_to_moc` | `target_moc_path`; `target_moc` while the path is null | `line_to_add` | none |
| `add_relationship` | `target_moc_path` (the changed note, despite the name) | `line` | `expected_line` |
| `insert_under_marker` | `target_path` | `content` | none |
| `edit_frontmatter` | `path` | `value` (text, list or map) | `expected` |

- **Both sides count.** The note written into must exist, and so must every note the new text links to.
  A new MOC entered in its parent needs its `create_moc` through the link, not through the path.
- **Paths** are compared with `destination` and with `source`. Builders write the place after the
  move; a path looked up in the vault during Pass 2 can still be the one before it.
- **Links** are compared with the file name or path of `destination`, and with `title`. The
  relationship builders and `target_moc` carry the title as approved, and the file name is its
  sanitised form, so `Sleep: Basics` and `Sleep- Basics` are one note.
- **Links that were there before do not count.** A `related::` line repeats the links it already
  had; they do not make the change depend on anything.
- `source_note_title` is not used: it is display text, and is null on merged entries.

## WHY Namesakes Are Told Apart by the Target MOC

Two moves can carry one file name into two folders, and the entry `[[Dresden]]` fits both. If it
depended on both, one withheld note would cost the other its entry. A `move_note` lists its
`parent_mocs`, so the entry in a MOC belongs to the note that names this MOC. When that does not
decide it, both are named: a missing entry is reported and can be retried, a wrong one is not seen.

## WHY `delete_source` Is Not Annotated

Its builder declares what justifies the deletion (spec 036). There `[]` means "delete
unconditionally" and an absent field means "nothing declared", which
`withdraw_unjustified_deletes` treats as a reason to withhold. Neither may change here.

## WHY `annotate` Runs Before Anything Is Left Out

A move that was already removed can no longer be recognised as the one a link needs, and the link
would stay. Spec 036 met the same ordering fault with deletions.

## WHY `withdraw` Repeats, and Never Shortens a List

A withdrawn relationship can itself be what a deletion needs, so the search repeats until nothing
new is found. They are returned round by round: each depends on a dropped action or on one listed
before it. An action with causes in different rounds goes with the first of them, so a later cause
can follow it in the list. The withdrawn actions keep their `depends_on`: it names the reason to report. No list
is cut down either, because removing the last id would turn a conditional deletion into an
unconditional one.

It follows `dropped_ids` only. An id that is in neither the set nor `dropped_ids` is a fault of the
producer; `withdraw_unjustified_deletes` and `assert_no_dangling_dependencies` find it on deletions.

## WHY Only These Kinds

Hashi runs `create_moc` and `move_note` before every other kind (`KIND_ORDER` in its `planner.ts`),
so a dependency on them can always be met. The test holds a copy of that order and fails when a
provider or dependent kind added here breaks it; a change in Hashi has to be copied by hand. `update_log_link` can also link to a moved note, but
the wire has no `depends_on` for it (SDD, Application Data Models).
