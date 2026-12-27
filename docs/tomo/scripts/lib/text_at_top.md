# WHY: lib/text_at_top.py

> Rationale for decisions in `tomo/scripts/lib/text_at_top.py` (spec 052 T2.3).
> The module decides whether a source loses text when everything between its first two `---` lines is dropped.

## WHY the Check Exists

In `---`, `Alpha`, `---`, `Beta` the canonical rule of `guard_text` takes `Alpha` as frontmatter, as Obsidian
does. It is not filed, because `{{body}}` starts behind the frontmatter, and Hashi's hash ignores it. The
source would be deleted as unchanged and `Alpha` would be gone. The same happens when the closing fence is
mistyped (`--- ` or `----`) and a real `---` stands further down: all text up to there counts as frontmatter.

The canonical rule stays: both repos hash by it, and plugins write frontmatter all the time. Instead the
source is kept, with the cause `text-at-top`.

## The Rule

Every line between the fences has to belong to a property. Otherwise the block holds text. These belong:

- blank lines, and a line that is only a Templater command (`<% … %>`, also over several lines) or a
  placeholder (`{{…}}`);
- `name:` followed by a blank, the line end or a placeholder, at any indentation, unless the line starts with
  a Markdown mark (list, number, quote, table, link, emphasis);
- after a property: an indented line, a closing bracket, and `- item` when the property has no value of its own;
- a comment (`#`), but only beside a property. Alone it is a heading somebody wrote.

A block that is one JSON object is properties too, because Obsidian accepts that form.

## WHY Not a YAML Parser

Real notes have frontmatter a parser refuses: a tab, a Templater line, a quote never closed, a name used
twice. Nothing a user wrote as text is lost there, so they must not all be kept. A parser also accepts
`Alpha` and a bare list as valid YAML. The question is what a line is, not whether the block parses.

## The Two Errors

Whatever is not recognised counts as text, because the errors do not weigh the same.

- **Kept without need** (the user deletes one note by hand): `title:Sleep` without a blank, a quoted value or
  bracket list that goes on at the start of a line without indentation, JSON with an error.
- **Text lost** (what this check cannot see): text that has the form of a property. `Remember: call the bank`,
  a list under `Shopping:`, indented text under a property, a heading above such a line. Obsidian shows most of
  it as a property as well. The note goes to where Obsidian puts deleted files.

Both lists are pinned in `tests/test_052_text_at_top.py`, so a change of them is a decision.

## WHY Pass 1 and Pass 2 Both Ask

`certain_deletions` asks for every source Pass 2 reads. A source with only a daily entry, a ticked deletion or
a tag handler is not read there. So `source_baselines` asks when Pass 1 reads the source, and neither needs an
extra read. What Pass 1 did not see and Pass 2 does not read stays unseen: a block added after the analysis
to a source without a note. Hashi's hash does not cover it either.
