# WHY: connect-instructions.py

> Rationale for decisions in `tomo/scripts/connect-instructions.py` (spec 053, #300).
> The script owns the lifecycle of one `/connect` run: `drafts`, `find`, `new`, `look`, `candidates`, `propose`,
> `choose`, `deliver`, `drop`.

## WHY a Script of Its Own (ADR-1)

`/amend` makes one change in one note, and any edit of that note stops it. `/connect` proposes several changes that do not
depend on each other. One state machine for both would weaken both. What is the same is called, not copied: the stage
rules in `lib/amend_meta.py`, the argument checks and exit codes in `lib/stage_cli.py`.

The script holds arguments, the order of the steps and the answers. Reading stands in `lib/connect_read.py`, each rule in
its own `lib/connect_*`. What a list is built from is read in `lib/connect_now.py`.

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

## WHY `propose` and `choose` Are One Path

Both read the same things and build the list anew. They differ in one point: `choose` changes choices first. What was shown
is then what the next call starts from.

## WHY the Answer Holds Numbers and Not Values

The list stands in `view.md`, and that file is what the user approves. If the model got the values too, it would tell them
in its own words, and the user would approve those. Causes, links and headings are there, because the model has to ask
about them.

## WHY There Is No View Without `ok`

Every call removes the view first. A refusal or a question for a heading shows no list, and an old one on the screen would
look like the answer.

The exception is a wrong word for `choose`. Nothing has changed, so the list the user saw is still true, and it is put back.
The words are checked against the stored list before Kado is asked. All runs share one `view.md`, so it is put back only
when it shows exactly the list of this run. Another list would be worse than none. The beginning is not enough: two runs of
one note can have lists of which one is longer.

## WHY Waiting Choices Are Stored

"3 take, 5 drop" can bring up a question first. The words of the user were right, so they must not be lost. They are kept in
`items.json` and marked as not shown, and the next `propose` goes on with them.

## WHY `choose` Is Refused With `picks-changed`

The user chooses by the numbers of the list that was shown. When `picks.json` was edited since, the same call would also
bring in new content that nobody has seen. Only `propose` records which file a list belongs to, and only when it showed
one.

## WHY the View Is Written Before the List Is Stored

`items.json` says what the user has seen. If it were stored first and the view then failed, choices would count as
approved that nobody was shown. The other way round, the view is removed again, whatever stopped the write, Ctrl-C included.

`picks.json` and the list have to belong together as well. Two files cannot be replaced in one move. So the record of
`picks.json` is emptied first, then the list is stored, then the new record is written. A stop in between leaves a list
that belongs to no picks, and `choose` and `deliver` answer `picks-changed`. With any other order new picks could be
recorded against the old list, or the other way round.

## WHY `picks.json` Is Read Once per Call

The record is the hash of the bytes the list was built from. A second read could see an edit made in between, and that
edit would count as shown.

## WHY a Note That Is Gone Is `unreadable` Here Too

The run can be days old. The note may have been moved or deleted since, and the user has to hear that in the same words as
in `new`.

## WHY `deliver` Reads Everything Again

Hours can pass between the list and the approval. Every item is built again from the same readings as the list and compared
with what was shown, before the first write. Only an item that no longer fits is asked about again; text elsewhere
stops nothing. The comparison stands in `lib/connect_items.py`, the writing in `lib/connect_delivery.py`.

Two questions are asked only here: whether the related notes Tomo picked are still there, and how many notes have the name
of the note by now. Both can change what the links lead to.

## WHY `changed` Names Numbers Only

The list is in the view again, with every item. The model says which numbers are new, and the user approves the view.
A blocked item has its cause there.

## WHY `failed` Says Whether the Run Is Frozen

It comes for an upload without an answer, for a name that could not be checked and for a set Hashi would refuse. Only after
the first is the run frozen, or when it was before. Then the list cannot be changed any more; otherwise the user still can.
The step alone does not tell.

## WHY `deliver` Asks Nothing New of a Frozen Run

Once a file of the set is in the inbox, Hashi may apply it at any time. So the set is finished as it was approved and
built, even if the note, the picks or the configuration have changed (ADR-11). Hashi compares each place itself.

## WHY `--restem` Comes After the Comparison

A new name is needed only when something is delivered. When the list has changed, the run keeps the name the model knows.
From the move on, every answer carries `stem`, because the old one leads nowhere.

It is refused once a file may be in the inbox: a second set with another name would stand next to the first one.

## WHY `nothing` and `set-gone` Keep the Run

The user has to hear it first. Then the model calls `drop`, which is also where files that landed are named.

## WHY `drop` of a Stale Run Names No File

Without a usable `meta.json` nobody knows whether anything was delivered. An empty `landed` alone would say that nothing
was, so the answer carries `landed_unknown`, and the user can look into the inbox. Such a run is mostly the rest of a delivery
that ended well and could not be cleaned up; its files were named then.

## WHY `drop` Does Not Wait for Kado

The user wants the run gone, and Obsidian may be closed. Exit 1 would keep a run nobody wants and offer it again each time.
So `drop` removes it and says what it knows: the files that are known to be in the inbox, and `landed_unknown` for the one
that may be there. The class of the failure goes to stderr.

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
| `propose`, `choose` | 3 for the note, 2 per MOC (the chosen one and each parent that is one), 1 per name written, 1 per note the user named, 1 per note of Tomo the last list showed as gone |
| `deliver` | as `propose`, and 1 for the name of the note, 1 per related note Tomo picked, 2 for the names of the files, 2 writes |
| `deliver` of a frozen run | 2 to find the set, 2 for the readable file |
| `drop` | 0; 1 when a file may have landed, and it goes on without an answer |

With two MOCs in one `look`, one tag and twelve candidates that is 28. `propose` takes 11 more with three related notes, so
39 of 40 are used. A name with an umlaut costs one search more each time it is looked up: 43 when only the note has one,
47 when every name has.
