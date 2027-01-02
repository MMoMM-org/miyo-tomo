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
counts as hidden. The price is a candidate less. An embed is no list entry and does not count either.

## HOW Hidden Lines Are Found

No parser here: the masks of `hashi_anchor`, `hashi_hidden_text` and `moc_hidden_text` are joined. Three things are added,
because these masks read the lines of a note without the blocks around them:

- A quote is read again without its mark, and quotes in it likewise. It may be indented or stand in a list item. Each
  list item begins a quote of its own, so a fence left open in one does not reach the next.
- List marks before a fence are read as blanks. Otherwise only the closing fence is seen, and it hides what follows.
- Code by indent is looked for below each heading alone, because a heading ends a list. A nested list is indented too,
  and its entries count.

Not covered, a link there counts although it is code:

- Code by indent inside a list item (six blanks or more after a blank line). It looks like the further text of the item.
- Code in quotes that are more than eight deep.
- Inline code that goes on over a line end.

## WHY Link Targets Are Matched Against the Outgoing Links

The graph knows which note a link means, but not in which section the link stands. So the text gives the order and the
graph gives the path. A link the graph does not know leads to no candidate.

Two outgoing notes can have the same name. A link then counts only when it gives the whole path of one of them, because
Obsidian takes that one. For a note at the top of the vault the name is the whole path. Otherwise it is not certain
which note stands in the section, and none is taken.

Files that are no notes never match: the target is always looked up as a note name.

## WHY `nfc_lower` and Not `path_key`

`path_key` equates `Maße.md` and `Masse.md`. For Obsidian they are two notes. Here that would offer the wrong one, or leave
out a note because its namesake is the note itself. Only the inbox folder is still compared by `path_key`, in `is_inside`.

## WHY the Tag List Is Read Before the Notes of a Tag

Kado's `listTags` answers three questions with one call (one more per 500 tags in the vault):

- **How rare is each tag.** Common tags need no search, and the search stops as soon as twelve notes are found.
- **How is the tag spelled.** Kado's tag search compares exactly: `#topic/cooking` does not find a note with
  `#Topic/Cooking`. For Obsidian they are one tag. So every spelling in the list is searched.
- **May the key search it.** Kado refuses a search for a tag outside the key's rights. The list leaves such tags out, so
  the refusal never comes.

A note can carry two spellings, so their counts must not simply be added: 26 notes would look like 52, and the order by
rarity would be wrong too. A tag with several spellings is therefore searched at once and its notes are counted. That is
rare, and the result is used again. When one spelling alone stands on more than 50 notes, no search is needed.

A `*` or `?` in a tag makes Kado search for a pattern. Obsidian knows no such tags, so they are skipped.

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

Notes tagged `MiYo/Tomo/exclude/note` stay candidates: the tag only keeps them out of `/moc-propose` (F1-AC9).

## WHY an Unreadable Candidate Is Silent and a Failing Kado Is Not

One locked note must not stop the run; the next one takes its place. A server that cannot be reached, a refused sign-in or a
rate limit concerns every read, so it is raised. The client uses one error class for "no such note" and "no such
endpoint"; `error_text` tells them apart.

## WHY No Pacing Here

The limit of Kado counts all calls of the run, not only these. The caller sets `min_interval` on its client.
