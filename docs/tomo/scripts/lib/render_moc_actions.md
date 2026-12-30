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

WHY the placement of a new section can differ from the document's: see `docs/tomo/scripts/lib/new_section_place.md`. The
document says "before the footer" for a callout and "at the end of the MOC" for a line, so `inside` becomes `before` or
`after`. No document Tomo writes holds `inside` with a new section, but a suggestions wire edited by hand can.

WHY the entries of a new section get the smaller ids (v0.4.0): Hashi runs the entries by id. At the end of a MOC a section
and an entry without one go after the same line, and the later one comes to stand above. With the section last, its heading
took over the entry of the same set. They are sorted before they get their ids, because nothing is numbered again later,
and among themselves they keep the order of the document. The readable file has the same order.

WHY the entries of an extended MOC are numbered here too (v0.5.0): `_build_moc_extension_actions` runs before the notes
are moved, and gave its entries ids there, smaller than any section entry's. In a set with both, the member's entry was
written first and the section then took it over (`- [[Walk]]` under `## Sleep`). v0.4.0 said no set holds both, because
`extend_moc` comes from `/moc-propose`; the builders do not enforce that, and the rule "sections first" must hold for
every `link_to_moc` of a set, not for the ones of one builder. So the extension builder only names its entries
(`links`), and `_build_link_to_moc_actions` numbers all: sections, then extended MOCs' members, then the others. The
relationship lines of the members keep their ids and their place in the list; only entries moved. No other builder of
this renderer emits `link_to_moc`: `render_garden_actions` does, for `file_note`, in a garden-audit set that holds no
section.

WHY an entry names its own note: two notes with one title used to share one entry, and the second note was missing in
the MOC. `authors_by_item` gives each entry the action of its item. Dedup is per note, so a note that is both an
approved child and lists the MOC as parent still gets one. An item id that occurs twice names nothing.
