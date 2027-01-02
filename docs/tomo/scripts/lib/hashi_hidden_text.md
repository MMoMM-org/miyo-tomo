# WHY: lib/hashi_hidden_text.py

> Rationale for decisions in `tomo/scripts/lib/hashi_hidden_text.py`: which lines of a note Hashi takes for hidden.
> The mirror of Hashi's `src/actions/hiddenText.ts` at 0.37.1 (06f29c0, miyo-tomo-hashi#253). No Kado, no clock, no file I/O.

## WHY Hashi Hides Lines

`link_to_moc` with `new_section` joins the list under the heading with that text. A heading inside `%% … %%`,
`<!-- … -->` or another HTML block is not one the user sees, so an entry that joined it was written where nobody finds
it. Both sides agreed on 2026-12-31 that such a heading does not count.

## WHY a Second Reading Next to `moc_hidden_text`

The two answer different questions, and neither can stand in for the other:

- `moc_hidden_text` says what the **user** may not see. It is careful: when two readings are possible, a place that one
  of them hides is not taken.
- This file says what **Hashi** decides. It has to be wrong where Hashi is wrong, or Tomo expects another note than the
  one Hashi writes.

`hashi_link` uses it, and `connect_related`, which joins both readings and also needs the lines of indented code alone
(`indented_code`). `hashi_anchor` stays as it is, because Hashi's shared heading parse did not change either:
`/amend`, `/review` and the anchors of `link_to_moc` still find a heading in a comment.

## WHAT Is Mirrored

- A line is hidden when it starts inside an Obsidian comment or belongs to a CommonMark HTML block, types 1 to 7. The
  line that opens a comment is not hidden.
- Of a comment and a block, the first to open wins: the syntax of the other one is not read inside it.
- Properties, fenced code and indented code are read for neither. A `%%` in inline code opens no comment.
- Hashi's simplifications too: a list ends at the first line without indent after a blank one; a list item or a quote
  counts as a paragraph, so a type-7 block does not start right below it.

WHERE Hashi and Obsidian differ: a single `%%` in the middle of a text. Obsidian 1.15.0 shows everything below
`100 %% sure` (measured, see `moc_hidden_text.md`); Hashi 0.37.1 takes all of it for a comment. In such a MOC Hashi
refuses every entry for a section below that line, also when the heading is there and can be seen. Tomo follows Hashi:
it names a place above the line or none. A section that stands below the line is refused by Hashi whatever Tomo names.

WHY the patterns look unlike Hashi's: ECMAScript's `\s`, `\d` and its `i` flag cover other characters than Python's.
With Python's `i`, `<ſcript>` would be a script tag.

## HOW It Is Kept True

- `tests/fixtures/052-guard-vectors/link-to-moc-hidden-heading.json` is Hashi's own file, 33 cases, byte for byte.
- `tests/test_052_hashi_link.py` holds the table of Hashi's `hiddenText.test.ts`.
- On 2027-01-01 mask, outcome and text were compared with Hashi's code at 0.37.1 over 100,000 random notes, 81,386 of
  them with hidden lines. There was no difference.
