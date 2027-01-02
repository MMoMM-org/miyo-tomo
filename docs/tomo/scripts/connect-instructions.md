# WHY: connect-instructions.py

> Rationale for decisions in `tomo/scripts/connect-instructions.py` (spec 053, #300).
> The script owns the lifecycle of one `/connect` run: `drafts`, `find`, `new`, `look`, `candidates`.

## WHY a Script of Its Own (ADR-1)

`/amend` makes one change in one note, and any edit of that note stops it. `/connect` proposes several changes that do not
depend on each other. One state machine for both would weaken both. What is the same is called, not copied: the stage
rules in `lib/amend_meta.py`, the argument checks and exit codes in `lib/stage_cli.py`.

The script holds arguments, the order of the steps and the answers. Reading stands in `lib/connect_read.py`, each rule in
its own `lib/connect_*`.

## WHY stdout Names Each Field

The model reads stdout, and it also lands in transcripts. Paths, headings and links have to be there, because the model
and the user choose by them. Text of the note goes into the files of the stage only. So `candidates` answers a number, and
the excerpts stand in `candidates.md`.

## WHY a Refusal Is Exit 0

"This note lies in the inbox" is an answer. The skill tells it to the user. Exit 1 and 2 mean that there is no answer: Kado
failed, or the call or the local files are wrong.

## WHY `new` Creates the Stage Last

All reads are done by then. A refusal, a waiting set and a Kado that stops in the middle leave no stage, so the
next `/connect` does not offer a run that never began.

## WHY `new` Stores What It Read of the Note

`look` and `candidates` need the name count, the parents, the related notes and the tags. Reading them again would cost
four Kado calls each time. The list itself is never built from these values: it is built from a fresh read.

## WHY `tags_left_out` Has Two Values

`no-prefixes`: nothing is configured, and `/explore-vault` can change that. `no-proposable-prefix`: prefixes are
configured, and the user lets Tomo propose none of them, or YAML does not read the name of any as text (`on:` is a truth
value, `5:` a number), so Tomo has to leave them out. The advice differs. In both cases the user can still name a tag.

A configuration that cannot be used is neither. It ends the call with exit 2 and the text of the error, which says
what to do. Going on without tags would hide the fault.

## WHY `look` Also Reads the Current Parents

With "keep" the entry goes into the MOC of a current parent. The model has to name a section there as well, before the user
has chosen anything. A parent that cannot be used is left out with its cause and stops nothing. The named MOCs are read
first: when all of them are refused, nothing else is read.

## WHY `look` Takes Several MOCs

Each call reads the current parents, so two calls for two MOCs would read them twice and pass the limit of 40. In one call
a further MOC costs two Kado calls. Six is the number of MOCs the model may nominate. One that cannot be used does not
take away the others: it stands in `left_out`.

## WHY `links-unknown` Is a Notice

Without the links of the note no parent has a path, and each looks like a note that does not exist. The notice says that
nobody knows. An empty answer is an answer: then the link leads nowhere.

`candidates` has the same notice for the links of the MOC, with its path. Without them the section yields no candidate,
which would read as "nothing in this section is related".

## WHY `--moc-path` Is Remembered Only After a Good Look

The list of MOCs can be some days old, so the user may name a new one by path. `picks.json` names it later, and `look` must
find it by that name. A path that was refused is not remembered, or a typing error would stay in the run.

Paths are added at the end and never sorted. The name of a MOC depends on those before it when two share a file name. In
another order the name in `picks.json` could mean the other MOC.

## WHY `candidates` Takes `--moc` and `--section` Together

A MOC without a section does not say which notes belong together. A section without a MOC says nothing. Without
both, only the shared tags count.

## WHY a Frozen Run Is Not Looked At

Once a file of the set may be in the inbox, the set is finished as built (ADR-11). New candidates could only lead to
another list, and no list may be built any more.

## WHY 0.3 Seconds Between Two Calls

Kado takes 20 calls in 5 seconds from one address. One reading run makes more than that. The client would wait and try
again after each refusal, which takes longer, and other sessions on the same address would be refused too.

## Kado Calls

For a note with one parent and plain ASCII names (another name costs one more search):

| Command | Calls |
|---|---|
| `drafts` | 0 |
| `find` | 1 |
| `new` | 5: note, frontmatter, inbox, links, name; 1 more per set in the inbox |
| `look` | 2 per MOC: each one named and each parent that is a MOC |
| `candidates` | 2 for the MOC, 1 for the tag list, 1 per tag that is searched, 1 per note read (12 are kept) |

With two MOCs in one `look`, one tag and twelve candidates that is 28. The readings for `propose` take 12 more, which
is the limit of 40. A name with an umlaut costs one search more each time it is looked up: 43 when only the note has one,
47 when every name has.
