# WHY: lib/render_resolve.py

> Rationale for decisions in `tomo/scripts/lib/render_resolve.py`.

WHY `resolve_section_names` indexes in-set `create_moc` actions by
`lib.vault_paths.path_key` (NFC, then casefold) and looks `target_moc_path` up
the same way (CON-6, spec 034 T6.0, spec 039 W7): it is the paired consumer of
`_build_create_moc_actions`' `by_dest`. If the two keys disagree, a
`link_to_moc` whose target differs from the `create_moc` destination only in case
or Unicode normalisation form misses the in-set template and loses its anchor.
Tests: `tests/test_034_t6_0_case_folded_destination_keys.py`,
`tests/test_039_t4_7_nfc_target_keys.py`.

## Extend-MOC Targets Are Verified Before the Build (spec 042, T4.4)

WHY `filter_missing_extension_targets` runs before any action is built: an
`extend_moc` item gives every ticked member an `up::` to the MOC and a line in
the MOC body. If the MOC does not exist, or is not one definite note, those
writes point at nothing or at the wrong file, so the item is judged first and
withheld whole.

- **Exact-stem `.md` search.** The MOC is looked up with `client.search_by_name`
  and the hits are narrowed by `render_helpers.exact_stem_paths`: only `.md`
  hits whose file stem equals the MOC stem count. A name search is fuzzy, so a
  substring hit (`Health MOC Archive` for `Health MOC`) or an attachment must not
  verify the target.
- **Three verdicts.** One exact hit: the target exists, keep the item. Zero hits:
  `absent` (renamed or deleted). Two or more: `ambiguous`, because the wikilink
  `[[<MOC>]]` Obsidian resolves would be a guess. A search that raises (transport
  or validation error) is `unverifiable`: Kado not answering is not evidence the
  note is missing, and the remedy differs (re-run once Kado answers, versus fix
  the name). Each verdict has its own reason (`EXTENSION_WITHHELD_REASONS`) and
  its own remedy line in `render_md._WITHHELD_EXTENSION_REMEDIES`.
- **Withheld with a cause.** A withheld item is not dropped silently. The record
  carries id, `target_moc`, `kind`, `reason`, the exact-stem `paths` found and
  `member_count`: metadata only, no note content. `instruction-render.py` prints
  a `[skip]` line to stderr, and `render_md` lists it under "MOC extension not
  applied" so the owner learns that no `up::` and no MOC line were written.
- **`target_moc_path` stamped.** A kept item gets the single verified path as
  `target_moc_path`. `render_actions` reuses it for the already-linked check and
  for every `link_to_moc` action, so the build does not search again and cannot
  resolve a different note than the one verified here. It repeats the search only
  for an item that arrives without the stamp.
- **No client keeps everything.** With `client is None` (offline render) nothing
  can be verified and nothing is withheld; the check is a guard, not a gate on
  rendering. Items of any other action pass through untouched.

## All Entries of a Set for One MOC Are Placed Together (spec 052 T3.5, v0.10.0)

WHY the four-way choice left this module: v0.9.0 resolved a section apart from an entry, each by its own rule, with a
list of the entries' anchors between them. The rules disagreed in sets nobody had listed (two review rounds). Now
`moc_entry_place.place_entries` gets all `link_to_moc` actions of the set for one MOC, in the order Hashi runs them, and
checks every place on the applied set. The reasons are in `docs/tomo/scripts/lib/moc_entry_place.md`, the places of a
section in `docs/tomo/scripts/lib/new_section_place.md`.

WHAT stays here: reading each MOC once, the template of a MOC the set creates, and the count.

WHY a MOC is not read when every anchor is set: an anchor from Pass 1 is honoured as before, without I/O.

WHY the template is tried after the MOC, for what is still open: the MOC does not exist yet when the set creates it.
The body is told to be a template, because `{{body}}` or `## About {{title}}` is another text in the MOC made from it,
and Hashi would not find it there. In a MOC that exists it is a text like any other.

WHY a `block` anchor counts as `line` in the telemetry: both name the end of the note. An entry without a section can
have one since v0.10.0.

WHY the entries are sorted by the number in their id: that is Hashi's order (`compareId`), and the check must run them
as Hashi does.

## A New MOC Is Also Read as It Was Rendered (spec 052 T4.5, v0.11.0)

WHY: a template line with a placeholder names no place, because rendering replaces it. In a template of `# {{title}}`
and `{{body}}` every line is one, so an entry into that MOC had no anchor and Hashi reported it. The MOC that
`create_moc` puts into the vault is already rendered at this point (`rendered_dir`), and there `# Rest` is a line like any
other.

WHY only for what the template leaves open: an entry that has a place from the template keeps it, to the letter.

WHY still `template=True`: Templater code is in the rendered text too, and Templater can replace it once the MOC exists.

WHY `without_tomo_block`: the rendered file carries Tomo's own properties until Hashi has moved it
(`stripTomoFrontmatter`). An anchor on one of these lines would be gone. The function does what Hashi's does, also the
two fences it leaves in a note without other properties.

Known limit: a place from the template is not checked against the rendered text. When the MOC's title is the same text
as a heading or the last line of the template, Hashi finds the title first and writes below it.

## WHY a MOC That Is Not Found by Name Is `absent` (#332)

`resolve_target_moc_paths` used to fall back to the first search hit. Hits that
only contain the name now count as Kado's answer "no such MOC": the link is left
out and named in the readable file, like any missing MOC. Only a hit without a
path stays `probe-failed`, because it may be the MOC asked for.

## WHY `editable_callouts` Stands Here

Pass 2 and `/connect` both place entries with `place_entries`. With different defaults the same MOC would get its entry in
two places.
