# WHY: lib/source_run_ids.py

> Rationale for decisions in `tomo/scripts/lib/source_run_ids.py` (spec 052 T2.2, ADR-2).
> The module reads the Pass 1 run ids out of the review documents Pass 2 works from.
> `suggestion-parser.py` emits them as `source_run_ids`.

## WHY the Id Comes From the Document

`shared-ctx-builder.py` stores the baselines under its `--run-id`. The skill passes the same id to
`suggestions-reducer.py`, and the renderer writes it into the frontmatter and the wire. Pass 2 runs
in another session under an id of its own. `tomo-tmp/.run_id` holds only the newest Pass 1 run, and
a fan run overwrites it, so the document is the one place that names its own run.

`tests/test_052_source_run_ids.py` takes the commands from the skill files and runs them, so a skill
that passed a different id to one of the scripts would turn it red.

## WHY Damaged Means None

The user can edit both files. A missing or damaged id is left out, never guessed: no id, no
baseline, no deletion. The source then stays in the inbox, which the user can repair by hand.

Pass 1 writes the id twice into the frontmatter (`run_id` and `tomo.run_id`). One of them is enough.
Two different ones show that somebody changed the block, and nothing tells which is right, so the
document has no id.

With a merged fan, each document is judged alone. A damaged fan id leaves the id of the primary
document. The hash then belongs to the text the primary run read, and Hashi refuses the deletion if
the source has any other text.

## WHY No Format Check

`shared-ctx-builder.py` accepts any id, and makes one in another format when it gets none. The id is
only a dictionary key; it never becomes a path or a command. The one thing it must not do is break
the parser's JSON output, so control characters and half surrogate pairs are refused.

## WHY `yaml.BaseLoader`

`safe_load` turns digits into a number and a date into a date object, and the text of the id would
be lost. `BaseLoader` keeps every scalar as written.

WHY `OverflowError` is caught beside `ValueError`: PyYAML passes an escape such as `"\UFFFFFFFF"` to
`chr()` unchecked. Python 3.11 (CI and the container) raises `OverflowError` there, newer versions
`ValueError`. Uncaught, one damaged escape would stop the parser.
