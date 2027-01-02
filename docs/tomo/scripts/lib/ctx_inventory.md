# WHY: lib/ctx_inventory.py

> Rationale for decisions in `tomo/scripts/lib/ctx_inventory.py` (spec 053 ADR-10).
> The module turns the discovery cache and the vault configuration into the MOC list and the
> tag prefixes. `/inbox` uses it through `shared-ctx-builder.py`, `/connect` uses it directly.
> No Kado, no clock, no file I/O.

## Why It Is a Library

`/inbox` and `/connect` must offer the same MOCs under the same names. `/connect` cannot read
`tomo-tmp/shared-ctx.json`: every `/inbox` run rewrites it. It cannot run `shared-ctx-builder.py`
either: that script stops when no tag prefixes are configured, and `/connect` has to go on without
tags. So the two parts moved here and both workflows call them.

The move changes nothing for `/inbox`. `tests/fixtures/053-t1-1-ctx-golden.json` holds the output,
the stderr text and the exit code of the builder from before the move.

The rules for the delivered name, the excluded MOCs and the order are explained in
`docs/tomo/scripts/shared-ctx-builder.md`, "Eligible MOCs and the delivered `name`".

## Why Two Errors for the Tag Prefixes

A library must not end the process, so the function raises. There are two classes because
`/connect` treats the cases differently:

- **`TagPrefixesMissing`**: the user never configured prefixes. That is a valid setup.
  `connect_context` answers with an empty list and `tags_left_out`, and the rest goes on.
- **`TagPrefixesMalformed`**: something is configured and cannot be read. Going on silently would hide
  the user's own settings from them, so `connect_context` lets the error through.

`tags:` holding a list or a text is malformed here, although the builder's message calls it
missing. The message stays as it was, because the builder's stderr must not change. The class
tells the truth. `prefixes:` without a value is malformed too, as it always was for the builder.

An empty mapping (`prefixes: {}`) is well formed and configures nothing. The builder accepts it.
`connect_context` reports `tags_left_out` for it, because the user gets no tags and should learn why.

The exception text is the builder's message without `ERROR: `. The builder adds that word and exits 1.

## Why the Inventory Is Separate from the Shared Context

The model reads the shared context through `read-shared-ctx.py`. It may only see what it may propose:
no excluded MOC, no prefix that is not proposable. The script needs more to check a choice:

- **Every MOC path with its parent, excluded MOCs too.** A chain of parents can run through an
  excluded MOC. Without it the chain would end early, and a MOC below the note could become its parent.
  An entry that the list leaves out for lack of a title is kept here for the same reason.
- **Every configured prefix.** The user may type a tag that Tomo may not propose. The script then has to
  know whether the prefix has a fixed list, and its values. The values are merged with the cache by the
  same function, so both files always agree. Only a prefix whose name YAML does not read as text
  (`on`, `no`, `null`) is left out: the config writer itself puts no quotes around such a name, and `on`,
  `yes` and `true` cannot be told apart afterwards.

## Why `up_target` Is Reduced to a Bare Name

The chain compares names. The cache normally holds a plain name, but it can hold a path when the
link was written with one, and older caches hold the text of a Python list (`"['020 Index']"`). Left
as they are, these would match no MOC and end the chain without a word. A name can match several MOCs.
That makes the check stricter, never looser.

Only the first parent is known. The cache stores one per MOC (see the design's known limits).
