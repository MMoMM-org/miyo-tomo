# WHY: lib/render_moc_actions.py

> Rationale for decisions in `tomo/scripts/lib/render_moc_actions.py`.
> The create_moc, link_to_moc and extend_moc action builders.

## Split Out of `render_actions.py` (#216)

WHY this module exists: `render_actions.py` had grown to 2682 lines. It was split verbatim along its natural seams, and `render_actions.py` re-exports every name moved here. The full module map is in `docs/tomo/scripts/lib/render_actions.md`, section "Module Layout".

Every action that creates a MOC or writes a bullet into one lives here. The link_to_moc dict is built in one place (`_link_to_moc_action`), so every path that writes a bullet produces the same shape.

The decisions baked into this code are explained in `docs/tomo/scripts/lib/render_actions.md`:

- `_build_create_moc_actions` Keys by `path_key` Too (spec 039 W7, v0.29.3)
- `source_note_title` Is Display Text, `source_note_stem` Is the Vault Key
- An Accepted Extension Expands Into Existing Action Kinds (spec 042 T4.4, ADR-6, v0.32.0)

## One Entry per Note, and the New Section as a Field (spec 052 ADR-4, v0.3.0)

WHY no joined entries any more: a joined action is applied or refused as a whole. One note that could not be filed
would cost the others their entry, and an applied action is never tried again for the missing one. Hashi finds the
heading that the first entry wrote and adds the next one to its list. So Tomo no longer writes `## <section>` into
`line_to_add`, and no longer looks whether the heading exists: Hashi looks when it writes, which is later and right.

WHY `new_section` is cleaned here: a model can answer with a sentence below the heading, or with the `##`. Hashi writes
the text as one heading, so only the first line counts, without leading marks. Nothing left means no section, and the
entry goes to the anchor. The key is absent then, because the wire knows no null.

WHY `inside` becomes `before` with a new section: a callout cannot hold a heading Hashi would find again, and it refuses
the pair. No document Tomo writes leads to it, but a suggestions wire edited by hand can. `before` is what the document
says for a callout ("before the footer"). For a line it says "at the end of the MOC", so there it becomes `after`. At a heading
it is `before` too (v0.3.1): `after` would put the new section between that heading and its own entries.

WHY an entry names its own note: two notes with one title used to share one entry, and the second note was missing in
the MOC. `authors_by_item` gives each entry the action of its item. Dedup is per note, so a note that is both an
approved child and lists the MOC as parent still gets one. An item id that occurs twice names nothing.
