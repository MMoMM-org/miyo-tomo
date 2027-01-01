# WHY: lib/property_edit.py

> Rationale for decisions in `tomo/scripts/lib/property_edit.py` (spec 053 T1.2, ADR-7).
> Reads one property of a note and builds the one `edit_frontmatter` action that changes it.

## WHY Three Steps: `read`, `new_value`, `build`

The callers need the current values before they decide. The relationship code compares links, the tag code compares
tags, and neither rule belongs here. So `read` only reports, `new_value` only chooses the form (one text or a list),
and `build` only adds the expectation. `/note` writes the same value into a draft instead of an action, so it uses the
first two steps without the third.

## WHY Two Sources for One Property

Hashi compares `expected` with the value Obsidian parsed. Kado returns exactly that value, so `expected` is always
Kado's. A value read from the text by PyYAML could differ: PyYAML follows YAML 1.1 and reads `yes` as true and
`2027-01-02` as a date, Obsidian reads both as text.

Kado alone is not enough, for two reasons:

- It answers `{}` both for a note without properties and for a block Obsidian could not parse. Taking the second for
  the first would build `expected_absent` for a property that stands in the note.
- It reads from a cache that can lag behind the file.

So the text decides whether the block is readable, whether the property is there, and whether Kado's value is the
current one. It never supplies a value for the action.

## WHY the Comparison Works on the Written Form

The YAML is only composed, never converted to Python values. A text is then the same in YAML 1.1 and 1.2, whatever
type PyYAML would give it. An invalid date such as `2027-13-45` raises no error either. Only texts, lists of texts
and null are compared. A written null agrees with null only, not with `""` or `"null"`: Hashi tells them apart. Every other value is refused anyway.

## WHY These Cases Are Blocked

| Case | Cause | Reason |
|---|---|---|
| The block is no mapping, or is no valid YAML | `frontmatter-unreadable` | Hashi could not change it |
| A character escape beyond Unicode, `"\U00110000"` | `frontmatter-unreadable` | PyYAML raises `ValueError` or `OverflowError` there, no YAML error |
| The same key stands there twice | `frontmatter-unreadable` | PyYAML keeps the last one silently; the other one would be lost |
| Two keys differ only in case | `two-keys` | Obsidian treats both as the same property; which one is meant is not certain |
| In one source only, other spelling or other value | `not-indexed` | One of the two is older; the user tries again |
| The text has properties, Kado has none | `not-indexed` | Also covers YAML that PyYAML accepts and Obsidian does not |
| A number, a mapping, a list with a null or a list in it | `other-value` | Replacing it would drop something Tomo does not understand |

Unquoted `up: [[Food]]` is a list in a list for YAML, so it is `other-value`.

A first line `---` that is never closed is no frontmatter, as in Hashi (`hashi_anchor.frontmatter_close`).

## WHY an Empty Property Keeps Its Raw Value

`up:`, `up: ""` and `up: []` all hold nothing, and Obsidian writes each of them. Callers treat them alike (`empty`),
but Hashi does not: `expected` must be `null`, `""` or `[]`, whichever is there. `expected: null` means "there and
empty"; only `expected_absent` means "not there".

## WHY `new_value` Keeps a List a List

A list with one entry is the form the user chose. One text becomes a list only when a second is added. With
`multi: false` a new or empty property gets one text. A list that already holds more than allowed is not cut down:
it may be changed, but it may not grow. Blank entries do not count as held: otherwise `["", "[[Food]]"]` could get
a second parent.

## WHY Comments Are Found Through the YAML Tokens

Obsidian rewrites the whole block and drops its comments, so the user is told before. A search for `#` would also
find `"#topic"`, `a#b` and lines of a block text. PyYAML skips comments without reporting them, so a `#` between two
tokens can only be a comment. The header of a block text (`|  # note`) belongs to its token and is looked at on its
own. `tags: #topic` is a comment for YAML: the property is empty and the text would be lost, so it is announced too.
