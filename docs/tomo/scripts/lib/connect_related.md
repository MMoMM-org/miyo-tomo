# WHY: lib/connect_related.py

> Rationale for decisions in `tomo/scripts/lib/connect_related.py` (spec 053 T2.3, F4-AC2, ADR-3).
> Finds the notes that may be proposed as related notes of one note, and reads each of them.

## WHY the Section First, Then Tags

Both are places where the user has already said that notes belong together. The section is the narrower of the two. A
rare tag says more than a common one, and a tag on more than 50 notes says nothing. Links in the note itself are no
source: proposing them would repeat what the text says.

Twelve candidates are the limit. A long section can fill all of them; then no tag is asked for at all.

## WHY the MOC Arrives as Arguments

`connect_moc` has read the MOC and its links already. Reading them here again would cost two more Kado calls and could
give another answer. When the graph gave no answer, the caller passes no links, and only the tags count.

## WHY a Missing Heading Raises

The caller names a heading it has just seen in this text. If it is not there, the two do not belong together. An empty
list would look like "nothing fits".

The heading is chosen as Hashi chooses it, the first visible one, so that the candidates come from the section that gets
the entry. Its sub-sections belong to it.

## WHY Links in Callouts Count

Tomo's own MOC template keeps its lists in callouts, and many vaults do the same. What the user sees in the section is
in the section. (`look` counts only the entries outside callouts, because it tells where Hashi would write.)

Links in code, comments and HTML do not count: nobody sees them. When it is not certain whether a line is visible, it
counts as hidden. The price is one candidate less. An embed is no list entry and does not count either.

## WHY Link Targets Are Matched Against the Outgoing Links

The graph knows which note a link means, but not in which section the link stands. So the text gives the order and the
graph gives the path. A link the graph does not know leads to no candidate.

Two outgoing notes can have the same name. A link then counts only when it gives the whole path of one of them, because
Obsidian takes that one. For a note at the top of the vault the name is the whole path. Otherwise it is not certain
which note stands in the section, and none is taken.

Files that are no notes never match: the target is always looked up as a note name.

## WHY the Tag List Is Read Before the Notes of a Tag

Kado's `listTags` answers three questions with one call (one more per 500 tags in the vault):

- **How rare is each tag.** Common tags need no search, and the search stops as soon as twelve notes are found.
- **How is the tag spelled.** Kado's tag search compares exactly: `#topic/cooking` does not find a note with
  `#Topic/Cooking`. For Obsidian they are one tag. So every spelling in the list is searched.
- **May the key search it.** Kado refuses a search for a tag outside the key's rights. The list leaves such tags out, so
  the refusal never comes.

The counts of the spellings are added. A note that carries two of them counts twice, which does not matter here.

## WHY Non-ASCII Tags Are Safe Here

Kado's `tags` *read* cuts `#küche` to `k`. Its tag search and its tag list do not use that reading; they take the tags
from Obsidian's index, so `#topic/küche` is found. The tags of the note itself must come from `connect_tags`, never from
Kado's `tags` read.

## WHY a Nested Tag Is Another Tag

`topic/cooking` does not find notes with `topic/cooking/japan`. Sharing a tag means the same tag. Widening it would make
rare tags common. A bare prefix (`topic`) names no topic and is not searched.

## WHY Notes Are Left Out Before They Are Read

Reading costs a call, and the text goes to the model. A note that can never be proposed must do neither.

- A parent or related link whose note is not known leaves out every candidate it could mean.
- MOCs are known by the list, and by the name ending of the profile for those the list does not hold yet.
- Daily notes are told by `NodeEligibility.is_periodic`, the same rule as in `/moc-propose`. The rest of that class is not used: it refuses
  notes the cache does not know, and new notes are good candidates.

## WHY an Unreadable Candidate Is Silent and a Failing Kado Is Not

One locked note must not stop the run; the next one takes its place. A server that cannot be reached, a refused sign-in or a
rate limit concerns every read, so it is raised. The client uses one error class for "no such note" and "no such
endpoint"; `error_text` tells them apart.

## WHY No Pacing Here

The limit of Kado counts all calls of the run, not only these. The caller sets `min_interval` on its client.
