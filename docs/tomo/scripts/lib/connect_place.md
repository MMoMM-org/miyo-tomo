# WHY: lib/connect_place.py

> Rationale for decisions in `tomo/scripts/lib/connect_place.py` (spec 053 T1.3, ADR-4, ADR-5).
> Decides where one note keeps its parents or its related notes, and builds the one action for a change there.

## WHY `read` and `add` / `replace` Are Apart

The user sees old and new value before anything is approved, and may choose again. `read` therefore only reports the
place. `add` and `replace` build from that place, as often as needed. `next_id` is called only for an action that is
handed out, so a refused change leaves no gap in the ids of a set.

There is no function that only removes a link. `/connect` removes a parent only when another one takes its place.

## WHY the Place in Use Wins

A note must not end up with two places for its parent (ADR-5). A template often brings an empty `up:` property next to
a filled `up::` line, so an empty place never competes with a filled one. Two filled ones are reported and not changed:
Tomo cannot tell which one counts.

| In the note | Place | Reason |
|---|---|---|
| One of the two is filled | that one | It is in use, whatever the configuration says |
| Both are empty | the configured one, else the line | Nobody uses one yet |
| One is there, empty | that one | The note offers it |
| None, callout configured and there | callout | The configured place |
| None, frontmatter configured | new property | The configured place |
| None, otherwise | ask for a heading | Tomo creates no callout (ADR-4) |

## WHY the Text Is Searched Also With a Frontmatter Configuration (v0.2.0)

The configuration only says where a new relationship goes. A note may still keep its parent in the text, and a property
next to that line would be a second place. So the line is always looked for.

## WHY a Bare Word Is Looked for With `::`

Hashi finds a line by its beginning. `up` would also find "update the list". A marker without a colon is therefore
looked for as `up::`, the usual form of a line, and a change of that line uses `up::` as its marker. A marker with a
colon is taken as it is. The bare word is never written as a line.

A bare word with an inline configuration is no error (v0.2.1). A missing line goes the normal way, into the callout or
under a heading the user names, and is written as `up::`, so the next run finds it.

## WHY an Unusual Marker Line Blocks (v0.3.0)

`Up:: [[Food]]`, `> > up:: [[Food]]`, `**up**:: [[Food]]`, `[up:: [[Food]]]`, `up :: [[Food]]` and `- [ ] up:: [[Food]]`
are parent lines for the user. Hashi finds none of them for `up::`, so Tomo would write a second place. A body line
counts as such a line when it is the marker once quotes, a bullet, a checkbox, `*`, `_`, `[` and `(` around the key and
the spaces before the colons are gone, in any case. The user has to correct it. The cause is `marker-unusual`, and the
line is part of `Place.text`.

- With a link on it, it always blocks, also next to a filled place in the usual spelling: both are in use.
- Without a link it blocks unless there is such a filled place. Then that one is used: the change stays in the place in
  use, no new one appears, and the other line is not touched. An empty line or a sentence that begins with "Related:"
  is no reason to refuse that.

A field in the middle of a sentence is not looked for.

## WHY These Cases Are Blocked

| Case | Cause | Reason |
|---|---|---|
| Line and property both filled | `two-places` | See above |
| Another line with the marker and a link | `two-lines` | Hashi changes the first line only; the other one holds parents too |
| A marker line in an unusual form | `marker-unusual` | See above |
| Text without a link on the line | `line-without-link` | Tomo cannot tell what it means |
| Hashi would take a line in the properties, in code or in a comment | `line-outside-body` | It would change YAML or a sample |
| Something else than links in the property | `property-not-only-links` | One text with two links or a remark has no certain place for a change |
| No heading to offer, or the user wants none | `no-place` | The other items go on |
| A second link, one allowed | `single-link-only` | `relationship_lines.build` would add it |
| A link of the same name, not surely the same note | `same-name` | See below |
| The name cannot be written as a link | `name-not-linkable` | `[[C# notes]]` points to a heading of `C` |
| The link to replace is not there | `link-not-there` | The note changed |

Causes of `property_edit` and `relationship_lines` are passed on. An action that comes together with a cause is not
handed out: it would do less than what was approved.

## WHY a Line in a Code Block Is No Place

A sample in a code block is not the parent of the note. It does not block a filled property. It does block a new line:
Hashi looks for the marker in the whole file and would refuse the insert. An empty line that Hashi cannot reach does not
count either, so an empty property next to it can be used.

## WHY Text That Is Not Visible Is No Place (v0.3.0)

A `%%` or `<!--` comment over several lines often holds an older parent. Hashi does not know comments here: it would
change the line in the comment, and the user would see nothing. So a marker line there is no place, and it blocks the
visible line below it and any new line (`line-outside-body`). A filled property is still used.

A callout there is skipped for the next visible one, unless both have the same title: Hashi would take the first. A
comment that is still open at the end of the callout would hide the new line, so that callout is not used either.
Headings there are not offered, but they count as a second one of the same name, because Hashi counts them.

`moc_hidden_text` decides, not `hashi_hidden_text`. The question is what the user sees. The second one mirrors Hashi's
`link_to_moc` only; `add_relationship` and `insert_under_marker` do not use it. It also takes all text below a single
`%%` in a sentence for a comment, which Obsidian shows. `moc_hidden_text` also covers formulas and HTML, and takes a
line for hidden when it is in doubt. Here that means a block, never a second place. It does not read comments inside a
quote, but parent lines often stand in a callout. Each quote with a comment mark is therefore read once more without
its `>`.

## WHY Unreadable Frontmatter Blocks Only Sometimes

A filled line can be changed without the properties, so broken YAML does not block it. Without a filled line the
property could be the place in use. Then the cause of `property_edit` is passed on, but only if the property name stands
in the block or in Kado's answer. If it stands in neither, there is no such property, and the line, the callout or a
heading can be used. A property that text and Kado disagree about blocks a filled line too: it may just have been
filled.

## WHY Notes Are Compared by Path First

`[[food (moc)]]` and `[[Maps/Food (MOC)|Food]]` can be one note. `relationship_lines` compares names as they are
written, so resolved paths are compared here before it is asked to add. Without a path, a bare name is the same note
only when the new link is bare too, which means that the name is unique.

Paths and names are compared with `nfc_lower`, not `path_key` (v0.3.1): `path_key` makes `Maße` and `Masse` one note, and
a new parent would be reported as already there.

A different note of the same name blocks `add`, for a line and for a property. On a line a bare `[[Food]]` looks like
the new link to `relationship_lines`, and it would answer `no-change`, which reads as "already there". One rule for both
forms is easier to explain. `replace` works, because the old link goes.

## WHY the Result Is Read Again

After a build the links on the line must be the old ones, without the replaced one, plus the new ones. With
`[[Food]], [[Food|Essen]]` `relationship_lines` takes the first link, also when the second was chosen. Such a result is
`line-unclear` and not handed out.

## WHY a Link Gets Its Path Early

`link_to` writes the bare name only when exactly one note carries it. An unknown count, or 0 while Obsidian still
indexes, gives `[[path|name]]`, which is right in every case.

## WHY a Blank Line Follows a Line Under a Heading

Hashi writes directly below the heading. Without a blank line the text below would join the new line's paragraph, and a
`---` there would turn it into a heading. Each of the two lines brings its own blank line, because the other one can be
refused. When the note has a blank line there already, or nothing below, none is added.

Each new line ends up above the one written before. The peer line must therefore get the smaller id when both places
have the same `heading`. In a callout Hashi appends, so there the parent line gets the smaller id.

Only headings that occur once are offered. Hashi refuses an ambiguous one. A heading named `none` is not offered, because
it cannot be told from the answer "none". A heading that reads like a callout (`[!x] a`) is not offered either: in that
form Hashi's section search looks for a callout.

## WHY `basis` Holds So Little

It is compared before delivery. It changes when the line or the property changes, or when the place becomes another one.
Text elsewhere in the note, the title of the callout and the lines below the heading are not in it, because the action
is built anew from the fresh note anyway. With `two-lines` all marker lines are in it, as in `Place.text`. It contains note text, so callers store its hash.
