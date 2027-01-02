# WHY: lib/vault_config_edit.py

> Rationale for decisions in `tomo/scripts/lib/vault_config_edit.py`.
> The module owns text-preserving edits of one nested key in
> `vault-config.yaml`: insert, replace or remove a scalar, a list or a
> mapping at any depth, creating the missing parents on the way, while every
> other byte of the file stays as it was (spec 045, T2.1, ADR-5).

## WHY a Nested Editor Instead of the Section Writers

`vault-config-writer.py` renders whole top-level blocks
(`replace_top_level_section`) or one key inside `templates:`
(`set_templates_note_include`). The review setup touches four sections, some
of them hand-curated (`concepts`, `templates`), and inserts keys that do not
exist yet four levels deep (`concepts.calendar.granularities.weekly`). Rendering
`concepts:` from the input would destroy every other concept path the user
configured; the `templates-include` walker knows one key at one depth. The
generic walker here is the `templates-include` logic made recursive: find the
key line at the expected indent, descend into its block, insert at the end of
the block when a key is absent, replace the key's extent when it is present.

It lives in `lib/` rather than the writer because the writer is already the
largest script in `tomo/scripts` (SDD Implementation Gotchas: add only the
subcommand there) and because the line-walking helpers are shared with
`templates-include`; the writer imports them from here so the two edit paths
cannot drift.

## WHY Edits Apply One Leaf at a Time, in Order

A mapping value is decomposed into leaf paths and applied sequentially on the
text. The first leaf that finds `review:` missing appends the section; the
next leaf finds it and inserts inside it. One pass that tried to build the
whole tree at once would need to know the file's indentation before any of
the new lines exist; sequential leaves read the indentation the previous
insert produced. Order is the order of the caller's edit list, which is the
order the keys appear in the SDD's config example, so a created section reads
like the documented one.

## WHY a Key Is Found by Indent, Not by Name Alone

`weekly:` appears under `granularities` and under `review`. The walker searches
only the body of the parent it descended into and only at the indent the
parent's children use, so a same-named key under another parent is never
touched. A quoted spelling (`"weekly":`) is the same key to YAML and is found
too; inserting a second, unquoted copy next to it would leave two keys of
which YAML silently keeps one.

## WHY an Absent Key Is Inserted at the End of Its Parent's Block

The end of the block is the one position that cannot split an existing
key from its continuation lines or from the comment above it. Trailing
comment lines that are indented deeper than the parent are part of its block
and stay above the inserted line; a comment at the parent's own indent ends
the block and stays below. A missing top-level section is appended at the end
of the file after one blank line, the same path the section writers use.

## WHY a Flow Mapping on the Key Line Is Rewritten as a Block

The profile spells granularities as `weekly: { enabled: true, path: "…" }`.
A config copied from it holds the same line, and no byte-level edit inside a
flow mapping is safe without knowing where its members begin and end. So the
mapping is split into its members as text (`_scan_flow_mapping`: quotes,
nested `[]`/`{}` and `#` comments honoured), the one member the path names is
replaced, removed or appended, and the result is written as a block at the
same indent. Only that line (or those lines, for a mapping spanning several)
changes; a scalar where a mapping is expected is refused (`EditRefused`)
rather than overwritten.

### WHY the Other Members Are Copied as Text, Not Re-rendered

The first version parsed the mapping with `yaml.safe_load` and rendered every
member back through the module's renderer. That rewrote bytes the user never
confirmed: a plain `path: Calendar/` came back double-quoted, a `template: ~`
member vanished (the renderer skipped nulls), a trailing `# from the profile`
on the key line was lost, and a float or date sibling (`ratio: 0.5`,
`since: 2026-01-05`) made the edit fail with "value must be a string, number,
boolean, list or mapping" — a message about the *caller's* value, for a
sibling the caller never touched. Copying each untouched member's raw text
onto its own block line (`key: <text as written>`) keeps all of that: the
spelling, the null as `~` or `null` as written, a nested flow mapping as a
flow mapping, and whatever scalar type YAML gives it. A bare member
(`{ a, b: 1 }`) becomes `a:` — the block spelling of the same null. The text
after the closing brace — the key line's comment — is appended to the new
key line unchanged (`weekly:  # from the profile`). A comment *inside* the
braces of a multi-line mapping is dropped, because no block line corresponds
to it; a single-line flow mapping cannot carry one.

### WHY the Scan Is Checked Against `yaml.safe_load`

A text scan can misread syntax the module never meant to support — explicit
keys (`{ ? a : 1 }`), a duplicated key, a key YAML types (`{ true: 1 }`).
So the mapping is also parsed, and the scanned key list must equal the
parsed one; otherwise the edit is refused with its own message ("the flow
mapping on the key line could not be rewritten as a block") rather than a
wrong rewrite or the misleading scalar message. A mapping that does not
parse at all gets the same refusal. The writer's per-leaf read-back after the
edit is the second guard for whatever the scan still gets wrong.

## WHY `null` and `[]` Remove the Key

The review setup's reader treats an absent key and `null` alike. Writing
`template: null` would keep a line that says nothing; removing the key line
(and a list's continuation lines) is the edit that matches what the user
confirmed. A `null` for a key that does not exist is a no-op.

An empty list removes the key too (spec 046, ADR-3). The per-template
section rows (`review.<g>.sections."<template>"`) and the off-limits rows are
lists; a template whose mapping the user cleared would otherwise leave
`"t_week_privat.md": []` behind, a key that says nothing and that the next
setup has to tell apart from "never mapped". The readers treat an absent
list and `[]` alike (`review_config._str_list`), so the writer's read-back
counts an absent key as holding `[]`. The removal applies to the key the
caller names only: a member inside a list item (`keywords: []`,
`parent: null`) is rendered as given, because the item is one value the user
confirmed and its read-back compares the whole item.

## WHY Lists of Mappings Render Block-Style

A section row holds nine members, one of them a heading the user wrote with
`%% folds %%`, colons and quotes. One flow line per row would be unreadable
and, for the user who opens the config to correct a description, uneditable.
So a list with any mapping item renders as block items one step below the
key: `- id: "s1"` and the item's other members on their own lines aligned
under the first (two columns past the dash), a member list of scalars as a
flow list, a member mapping as a block one step deeper. A list of scalars
keeps the one-line flow form — every spec 045 value is one, and changing it
would rewrite lines the earlier setup already wrote. The items sit deeper
than the key, so the block extent (`block_extent`) that finds a key's lines
for a later replace or removal is the same one that already covers block
lists: replacing one template's rows replaces exactly its own lines, and a
second template's rows under the same parent stay byte-identical (F2-AC10).

## WHY a Key Is Quoted Unless It Is a Plain Identifier

Template file names become keys (`"t_week privat: v2.md"`, `Übersicht.md`).
Written plain, `t_week privat: v2.md:` is not a key YAML reads back, and a
key such as `on`, `yes` or `null` reads back as a boolean or a null. The rule
is the narrow one: a key is written plain only when it is an ASCII
identifier (`[A-Za-z_][A-Za-z0-9_]*`) that YAML reads back as the same
string; everything else is double-quoted with JSON escaping, the same
rendering as string values. That keeps every spec 045 key (`weekly`,
`min_days_in_first_week`) spelled as before and quotes every template name,
which is how the SDD's config example writes them. The key finder
(`is_key_line`) also matches the JSON-escaped spelling, so a key with a quote
or a backslash inside is found again by the next edit instead of being
inserted a second time. A key the flow-mapping rewrite copies keeps its
spelling as written; only keys the module renders are quoted by this rule.

### WHY an Emptied Flow Mapping Is Written as `{}`

Removing the only member of a flow mapping (`weekly: { path: W/ }` with
`path` set to `null`) left `weekly:` with no block below it, which YAML reads
as `null` — the parent silently changed type from a mapping to a null, and
`review_config.folder_for` then saw no mapping where the user had one. The
rewrite now emits `weekly: {}` (the key-line comment still after it) when the
block body is empty, so the parent stays the mapping it was and a later leaf
insert descends into it as before (spec 045 Phase 2 drift finding).

## WHY an Inline Comment on a Replaced Line Is Not Kept

`path: "Calendar/301 Daily/ "  # trailing space on purpose` becomes
`path: "Calendar/301 Daily/"` when the user confirms the correction. Keeping
the comment needs a scanner that knows where the value ends inside quotes;
`templates-include` makes the same trade for comments between list items. A
replaced line is a value the user just confirmed, so the comment it carried
described the old value.

## WHY the Rendering Is Double-Quoted Strings and Flow Lists

Same convention as the section writers and `vault-example.yaml`: strings via
JSON escaping (safe for `#`, `:`, quotes and non-ASCII), lists of scalars on
one line (`["Habit", "Daily Log"]`; lists of mappings are block items, see
above), booleans lowercase. A list the file held as block
items is replaced by the flow form; the read-back in the writer guarantees
both parse to the same value. The renderer only ever sees the caller's value
(a leaf or the chain of new keys above it); text the file already holds is
copied, never re-rendered — see the flow-mapping section above.

## WHY a Few Characters Are Escaped (`quoted`)

JSON and YAML do not agree on every character. Inside double quotes YAML folds U+0085, U+2028 and U+2029 like a line
break, so they came back as a space. PyYAML refuses the whole file for U+007F to U+009F, U+FFFE and U+FFFF, and half a
surrogate pair cannot be written as UTF-8. These are written as `\uXXXX`. Everything else stays readable as it is,
umlauts and emoji included, and keeps the bytes it always had. `vault-config-writer.py` uses the same function.

`key_spellings` knows this form too, else a second edit of such a key would add a copy.

## WHY Line Endings Follow the File

A CRLF config gets CRLF insertions, determined from the file's first line,
so one file never mixes endings (the `templates-include` precedent).
