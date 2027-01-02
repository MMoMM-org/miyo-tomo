# WHY: lib/connect_read.py

> Rationale for decisions in `tomo/scripts/lib/connect_read.py` (spec 053 T3.2).
> The reading side of `connect-instructions.py`: configuration, stage and Kado become the values the
> `connect_*` libraries take.

## WHY Apart From the Script

Every subcommand needs the same few readings. In the script they would stand between arguments and answers, and the
commands that build and deliver the list could not use them.

## WHY Links Are Resolved Through the Graph

`KadoClient.resolve_stem_to_path` takes a name. It answers nothing for `Maps/Food (MOC)`, the first of two notes with
one name, and a PDF when there is no note. A parent without a path counts as "no MOC", so a wrong answer
would propose a second parent or an entry in the wrong place. Obsidian has resolved the links of the note already, and
the graph gives these paths.

The graph does not say which link leads to which path. So the link is matched against the paths: one hit is taken, of
several only the one whose whole path the link gives. Otherwise the answer is "not known". Nothing is guessed.

When Kado does not show the links of the note, no link has a path. The links themselves are still there and stay.
`links_unknown` tells this from a link that leads nowhere. The stage keeps it for the values `new` stored. Whoever reads the
note again asks its own `Lookups`, because the answer may be there by then.

## WHY the Name Count Is Not `BasenameCensus`

That class answers None for every failure, also for a rate limit. Here None means "write the link with its path". At
delivery a None after a number would change the link and reopen an item nobody touched. So failures that concern every call
are raised.

The count compares with `nfc_lower`: `Maße` and `Masse` are two names. No hit at all, although the note is there,
is not zero but "not known": the index of Obsidian lags behind a new file.

## WHY a Cache That Cannot Be Used Counts as No Cache

The user has to do the same in both cases: run `/explore-vault`, which writes it anew. `vault-config.yaml` is another
matter. The user's own settings stand there, so a fault in it is reported.

A cache with MOCs that are all excluded or have no title gives the model an empty list. That is "no list" too. The shapes
are checked in `lib/connect_shape.py`.

## WHY the Cache Is Loaded on Demand

It can be large, and YAML is slow to read. `look` does not need it.

## WHY inventory.json Is Checked When It Is Read

It decides which notes are left out and which MOCs are refused. A damaged file must not look like "nothing excluded". The
error names the file, never its content. Every value that is used later is checked for its type too, so that damage ends
in this one error and not somewhere in the middle of a list.

## WHY Candidates Are Stored Twice

`candidates.md` is for the model. Note text in it could look like another candidate. The picks are checked against
`inventory.json`, which holds the paths as data. Each excerpt stands in a fence longer than any row of backticks in it.

The old `candidates.md` goes first and the new one comes last. If the disk is full in between, there is none, and the
model asks again. It never chooses from a list the picks are not checked against.
