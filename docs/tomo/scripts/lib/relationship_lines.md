# WHY: lib/relationship_lines.py

> Rationale for decisions in `tomo/scripts/lib/relationship_lines.py` (spec 052 T1.3, ADR-7).
> The module finds the `up::` / `related::` line Hashi would replace and builds the one action for it.
> No Kado, no clock, no file I/O.

## WHY One Action per Note and Marker

Hashi's `add_relationship` replaces the whole marker line. Two actions for one line overwrite each other,
and with the stale-write guard the second would also be refused. `build` therefore receives everything
approved for a note and marker (`add`, `remove`, `replace_all`) and returns one action.

The action carries the line it was built from, so Hashi can refuse it when the user has edited that line
since. When there was no line it carries that fact instead: `expected_absent_marker` on an insert,
`expected_absent` on a frontmatter edit.

## WHY a Mirror of Hashi's Locator

`expected_line` is compared with the line Hashi finds. If Tomo read another line, every such action would be
refused, or the wrong line guarded. `find_line` follows `addRelationship.ts`: one `>` prefix, optional
indent, one bullet, then the marker as a literal prefix; first match in the whole file. Whitespace is
ECMAScript's (`review_hashi_text.JS_WS`), at the end too, so Hashi's side is a plain `trimEnd()`. Lines are
split on `\n` only.

## WHY Text Is Edited, Not Rebuilt

The line used to be rebuilt from its links, which dropped plain text and aliases. Now links are cut, swapped
or appended in place and everything else stays byte for byte. Only trailing whitespace goes, as in
`expected_line`.

- `remove` cuts one link and one separator, the one before it if there is one. Hashi's `remove_up_link` does the
  same since miyo-tomo-hashi#235, with the comma as its only separator.
- `replace_all` puts the new links where the first old one stood, so `see also [[Old]]` stays readable. A
  link that is both old and wanted is not touched. The same holds when `remove` takes every link and `add`
  brings new ones: that is a repointed parent, and it keeps its place.
- An emptied line keeps its marker: the field is part of the note's structure.

Links are compared by target: alias, heading and `.md` do not count. Names are compared in NFC, because macOS and
Obsidian can write one name in two forms; case counts as written, and the line keeps the form it has. (`remove_up_link` leaves out only the alias,
so its link pattern is another one.) A bare name matches a path that ends in it. Two paths must be equal, because
two folders can hold notes of the same name. For the same reason a removal means the same target first: from
`[[Garden]], [[Old/Garden]]` the removal of `Old/Garden` takes the second link. Only when the line has no such
target does it mean a link of the same name, and only if that is one note.

## WHY `resolve` Is Not `remove` Plus `add` (v0.2.0)

A dead link that the user unlinks keeps its text, one that is replaced keeps its display text and its place. Neither is
a newly approved parent, so `multi: false` does not count it. If the text that remains would hide what follows it on
the line (`%%`), the change is `line-unclear`.

`is_dead` compares more strictly than the rest of the module: only the display text is left out, as in Hashi's
`resolveDeadLink.ts`. A link to a heading or block of the dead note is another link and stays (v0.2.1).

## WHY Some Links Count as Plain Text

A change must never destroy what the user wrote on the line. Only a certain link to another note is touched;
everything else is plain text and stays. The line is read from the left, and the earliest opener wins:

| On the line | Reason |
|---|---|
| `![[…]]` | An embed shows something, it relates nothing |
| `%% … %%`, `<!-- … -->` | A comment is the user's own remark, often an older parent |
| Inline code | A sample |
| `[[#Part]]`, `[[]]` | Names no other note |
| `%%`, `<!--` or a backtick that is not closed | Not certain, to the end of the line. A `%%` comment may close on a later line, and a lone backtick may be a typo |
| `[[` … `]]` with a bracket inside, `[[` without `]]` | Not certain. An alias with brackets, or unfinished: nobody can say where the link ends |

An opener inside a link's alias (`[[Old|100 %%]]`) opens nothing, because the link began first. An escaped backtick
or bracket opens nothing either. A line whose only links are plain text is a line without a link. Only the marker
line is read: a comment that began on an earlier line is not seen.

## WHY a Change Is Never Half Made

The user approved the whole change. If a part of it were skipped, the report would call it done. So a change does
exactly what was approved, or it is left out as `line-unclear`. (`single-link-only` is no exception: there the
report names what was not written.)

- **What a removal means stands only in plain text.** Tomo does not edit comments, code or embeds, and the rest of
  the change alone is not what was approved. A link that also stands in a comment is removed; the comment stays.
- **A removal fits links to two notes.** `Garden` could be `[[Maps/Garden]]` or `[[Old/Garden]]`; Tomo does not guess.
- **`replace_all`, and something that is not closed hides a link.** It could be one of the parents to replace. A
  closed comment is certain, so `[[Old]] %% was [[Older]] %%` becomes `[[New]] %% was [[Older]] %%`.
- **The new line does not say what it should.** It is read once more, as the next run will read it. Every new link
  must be a link, and every other link, comment, embed and piece of code must be what it was. An added link behind
  `[[` or a lone backtick, or a name with brackets, would be plain text, and the next run would add it again. A cut
  can also join its neighbours: `%[[Old]]%` would open a comment. `is_link` asks this for one name before anything
  is built (v0.3.0), so a producer can leave out the one change with a bad name and make the others of the line.

## WHY an Added Link Goes Before Comments and the Block Id

Obsidian reads a block id only at the end of a line, and a link inside a comment is no link. A new link therefore
goes before the comments and the block id at the end of the line. Everything else is text it follows, so a sentence
is not split: `` [[A]] uses `grep` ^ref `` becomes `` [[A]] uses `grep`, [[B]] ^ref ``.

## WHY Some Lines Are Left Out

`build` returns a cause instead of guessing. The causes are fixed identifiers that end up in the set's `tomo`
block, so they never hold note text.

| Cause | Reason |
|---|---|
| `note-unreadable` | The read failed (`content` is None). An empty text would look like "no line" |
| `relationship-not-configured` | No complete entry for the marker, or a blank marker, which would match the first line of the note. A guessed separator or place could damage the line. The producers pass no entry either when both markers find one line |
| `line-without-link` | Text without a link that counts (see above): Tomo cannot tell what it means |
| `line-unclear` | This change cannot be made exactly on this line (see above). The user has to look at it |
| `line-outside-body` | Hashi's first match stands in the frontmatter or a code block; rewriting it would break YAML or change a sample |
| `no-certain-place` | No line, and no place ADR-7 calls certain |
| `property-exists` | No line, position `frontmatter`, but the property is there; `expected_absent` would always be refused |
| `single-link-only` | `multi: false`. Comes **with** an action when the first new link was written and the others were not |
| `no-change` | The line already looks as approved |

`multi: false` limits newly approved links only. A link the user has on the line is theirs to remove.

## WHY the `[!connect]` Callout Is Matched Like This

The anchor value is the callout's opening line without `>`. Hashi takes the first callout with that type and
title, which is the first `[!connect]` callout Tomo saw; Tomo's templates hold two (navigation, then
categories).

Callouts in the frontmatter or a code block do not count. `hashi_anchor.non_body_mask` marks those lines, for
the marker line too, so every mirror skips the same ones.

One trailing `\r` is removed before the opener is matched, so a CRLF note has the same callouts as its LF twin.
Hashi 0.35.x matches the opener with its `\r` and does not find a callout with a title there. That is a bug, not
a rule: following it would leave the change out, or put it into a later callout without a title. Until Hashi is
fixed, it reports `anchor not found` for such an insert and writes nothing. The affected vectors carry a `note`.
