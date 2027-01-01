# WHY: lib/connect_tags.py

> Rationale for decisions in `tomo/scripts/lib/connect_tags.py` (spec 053 T1.4, F5-AC1 to F5-AC6).
> Decides which tags one note may get, and builds the one action that adds them.

## WHY Checking, Comparing and Building Are Apart

The user sees each tag as its own item, but all taken tags form one change of one property. So `check` looks at one
tag alone, `missing` compares many tags with the note, and `build` takes only those the user approved.

Three answers must stay different for the caller: a refused tag goes back to the model, a tag that is there already is
done, and a property that is not certain blocks every tag.

## WHY the Rules Depend on Who Named the Tag

The prefixes limit what Tomo may invent. They do not limit the user.

| Case | Tomo | The user |
|---|---|---|
| Prefix not proposable, or not configured | `tag-not-proposable` | accepted |
| Value missing in a fixed list | `tag-unknown`, also when `confirmed` | `tag-unknown` until `confirmed` |
| Not a tag for Obsidian | `tag-invalid` | `tag-invalid`, also when `confirmed` |

- A fixed list is asked about even when Tomo may not propose its prefix: the user can mistype there too.
- A prefix that is not configured has no list, so there is nothing to ask.
- Only the exact word `user` gives the rights of the user. Anything else gets the strict rules.
- A bare prefix (`topic`) has no value. A wildcard allows new values, so Tomo may not propose the bare prefix either,
  unless the list holds it.

## WHY Tomo's Tags Get the Spelling of the Configuration

`Topic/Cooking` and `topic/cooking` are one tag for Obsidian, so Tomo's tag is accepted in either form. It is written
as the configuration spells it, because no new spelling may creep in. The user's tag stays as typed.

## WHY This Rule for a Valid Tag

Other places of the repository only *find* tags in a text, and only with ASCII letters. Tags such as
`status/inwork/💭` are in the example configuration, so that rule would refuse configured values. The character set is the one
of Obsidian's own parser (read in 1.16.2). Two rules come with it:

- A tag of digits only is no tag for Obsidian. `60-00` and `1984/2` are.
- Empty parts (`topic/`, `a//b`) are refused here although Obsidian takes them: nobody means them.

An emoji joined from several (with U+200D) is refused, because Obsidian ends the tag there.

## WHY `lower()` and Not `casefold()`

Obsidian lowers both sides. `casefold` would also equate `straße` and `strasse`, and a wanted tag would be left out.

## WHY Both Property Names Are Read

Older Obsidian versions read `tags` and `tag`, and Kado still does. Obsidian 1.16.2 reads only `tags`.

- **Only `tag`** (`old-tag-property`): a tag added there would not be a tag for Obsidian. A new `tags` beside it would be
  a second tag property. So neither is done, also when `tag` is empty, and the user learns why.
- **Both** (`two-tag-properties`): it is not certain which one the user maintains.

`Tags` and `TAGS` are the same property as `tags` and are used as they are.

## WHY a Single Value With a Comma or a Blank Is Refused

`tags: a, b` is one text for YAML and two tags for Kado and older Obsidian versions. Kept as one list entry, it would
stop being two tags. Split, its spelling would change. Entries of a list are never split, so they do not matter.

## WHY Tags in the Text Only Count for Comparing

A tag in the text makes the property entry needless. Copying it into the property would be a change nobody asked for.
`new_value` therefore knows only the property. The caller filters with `missing` and the tags of the text.

## WHY the Tags of the Text Are Read Here

Kado's `tags` read knows ASCII letters only: `#küche` arrives as `k`, and the tag would be proposed again. So `in_text`
uses the character set of the check.

A tag seen that is none costs one proposal. A tag missed is proposed although it is there. So in doubt it is seen:

- Obsidian starts a tag only after white space or at the start of a text. Here only a letter, a digit, `_`, `/`, `#`, `&`
  or `\` before the `#` rules it out. That way `(#tag)` and `**#tag**` are seen without reading the markup.
- Indented code, comments and HTML are not left out. Finding them for certain needs a full parser.
- Inline code is closed within its line. Across lines a single stray backtick could hide real tags.
- A link target ends at the first blank, unless a title follows. `](see #tag)` is no link.
- An end `/` is dropped: `#topic/` counts as `topic`.

The fence masks of `hashi_anchor` and `review_md` are not used. They let any fence mark close any block of its kind, so a
block with four marks that shows one with three would hide the text after it. `hashi_anchor` also counts a fence inside
the frontmatter. `hashi_hidden_text` builds on it and hides HTML and comments too. The rule here is the one of
`moc_hidden_text`, which follows Obsidian: the closing fence is at least as long as the opening one.

Three rules go beyond it, because a closing fence taken for an opening one hides the whole rest of the note:

- An opening fence is also found behind list marks, a task box and quote marks (`` - ```js ``, `` > ``` ``).
- The closing fence may have any indentation. In a list it is indented as far as the item, or carelessly not at all. The price: an open fence in a
  list pairs with the next one below the list and hides the tags between them.
- A block in a quote ends with the quote. A fence left open there does not pair with one further down.

Obsidian lets a fence without an end hide everything up to the end of the note. Here it hides nothing: the user most
likely forgot the end, and a tag seen too many costs less. The lines of such fences are remembered, so that a note with
many of them is not searched to its end for each.

## WHY `new_value` Skips Tags Again

It must never write a tag twice, whatever the caller passes. The existing entries are copied unchanged, with their own
`#`, also when two of them are equal.

## WHY the Basis Text Holds Name, State and Value

An absent property, an empty one and an empty text need different expectations in the action, so they must differ here
too. The name is part of it because the action names the key as the note spells it, `Tags` or `tags`. Tags in the text are not part of it: an
edit there concerns a proposed tag only when it is the same tag, and `missing` finds that.
