# WHY: lib/render_garden_actions.py

> Rationale for decisions in `tomo/scripts/lib/render_garden_actions.py`.
> Garden-audit action assembly: `build_garden_audit_actions` and the edit_note_text / edit_frontmatter builders.

## Split Out of `render_actions.py` (#216)

WHY this module exists: `render_actions.py` had grown to 2682 lines. It was split verbatim along its natural seams, and `render_actions.py` re-exports every name moved here. The full module map is in `docs/tomo/scripts/lib/render_actions.md`, section "Module Layout".

Garden-audit confirmed_items are semantic fix items, not the suggestions manifest, and `build_actions` never reaches them. Keeping them apart leaves the Pass-2 hot path untouched. The `_construct_edit_frontmatter_fields` contract is in its docstring.

## Parent Lines Are Built From the Note (spec 052 T3.2, v0.3.0)

WHY it takes a Kado client: a line written as a whole must name the line it replaces. `instruction-render.py` always has
a client here, because a run with confirmed items stops without one. A caller without one gets no parent line, only the
record `note-unreadable`. The reasons for joining fixes are in `docs/tomo/scripts/lib/garden_relationship_lines.md`.
The marker comes from the vault's configuration. The action no longer names a MOC to show (`target_moc`): the heading in
the document now names the note that changes.

WHY the new parent is read back from the line the parser passes (`up_line`): items parsed by an earlier version have
nothing else, so a field with the name would only be a second way to read the same thing. A name that cannot be a link
gives no link there. `GardenLines` leaves such a fix out (v0.3.1).
