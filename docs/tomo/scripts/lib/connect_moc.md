# WHY: lib/connect_moc.py

> Rationale for decisions in `tomo/scripts/lib/connect_moc.py` (spec 053 T2.2, ADR-9; F2-AC6, F3-AC1, F3-AC2, F3-AC4, F8-AC5).
> Reads one MOC for one note: may it be the parent, does it list the note already, and where does the entry go.

## WHY a Name Is Never Guessed

A name that only resembles one in the list is `moc-unknown` (#332). Other upper and lower case is the same name. An
excluded MOC is not in the list, so its file name is looked up in the inventory. Otherwise the user would read "unknown"
about a MOC that is there.

`picks.json` names a MOC by the name `look` gave it, so that name must lead back to the same MOC. A MOC the user named by
path can share its file name with one in the list, or with one the user named before. It then goes by its path.

## WHY `Maße` and `Masse` Stay Apart

Names and paths are compared with `nfc_lower`, not with `path_key`. `path_key` turns `ß` into `ss`, so the entry could go
into the MOC of the other name, and a link to one note would count as a link to the other.

## WHY a MOC Below the Note Is Refused

With it as the parent, the note would be its own ancestor. The chain of parents is followed in the inventory, because
reading every MOC on the way would cost one Kado call each. The first step comes from the text of the MOC itself, with
all its parents. It is newer than the inventory: a parent the user has just removed no longer counts.

The inventory holds names, not paths. When several MOCs have the name, each of them is followed, and one that reaches the
note is enough. A name that no MOC has can still be the note. A name that a MOC has means the MOC, not a plain note of
the same name: a folder note `Cooking` must not block every MOC below the MOC `Cooking`.

## WHY the Exclude Tag Is Read in the Text Too

The inventory is as old as the last `/explore-vault`, and a MOC the user names by path may not be in it. The tag is the
user's own "leave this alone".

## WHY the Graph Decides Who Is Listed (ADR-9)

`[[Ramen]]`, `[[Recipes/Ramen|soup]]` and `[[ramen]]` can be one note, and `[[Ramen]]` can be another one. Obsidian has
decided that already, and Kado's graph gives the answer.

The graph lags behind a fresh edit. So a link in the text counts too, but only when the graph knows no note it could mean.
With a second note of the same name only the whole path is certain. An unknown number of such notes is treated like two.

Links in the properties and in callouts count, as they do in the graph. Code, also indented code, and comments do not.

A link written as `[x](path.md)` and an embed (`![[…]]`) are not read in the text. They count once the graph knows them.
Until then, a few seconds after they were typed, a second entry can be proposed.

`outgoing` is `None` when the graph gave no answer, and `()` when the MOC links to nothing. Without an answer nobody knows
whether the entry would be a second one, so none is made (`listing-unknown`). A server that cannot be reached is another
matter: it concerns the whole run and is raised.

## WHY Sections Are Told by Applying an Entry

Hashi takes the first visible heading with a text and writes after the last list item above the next heading or callout.
`hashi_link.apply` does just that. Each heading gets a trial entry; the list items above the place where it lands are the
entries of the section. A second reading of the rules here could differ from the first.

A heading text stands in the list once, because Hashi can only reach the first one. A section in which Hashi would refuse
the entry, in front of a hidden line for example, is not offered.

## WHY Section and Neighbours Come from the Result

`entry` builds the action, applies it to the text just read, and reads section and neighbours from the result. What the
user approves is then what Hashi makes of the same text. This holds for all three kinds of place, also for `auto`, where
only `moc_entry_place` knows where the entry goes.

A new section that exists by now is shown as the section it is: Hashi writes into it, and adds no heading.

## WHY a Missing Heading Is a Cause

Hashi would write a renamed heading again, as a new section. The user approved an entry under a heading that was there,
so this is asked anew.

## WHY the Basis Leaves Out Anchor and Neighbours

An existing section needs no anchor. The set carries one for the case that the heading is gone, often the last line of
the MOC. Comparing it would reopen the entry after every edit at the end of the MOC (F8-AC3). Neighbours change with every
new entry and do not matter either. So the basis holds the MOC, whether it lists the note, the kind of place with its
heading, whether that heading is there, and the cause if there is one.

## WHY the Action Depends on Nothing

If the place in the MOC is gone, the changes in the note must still be applied (F8-AC5). The action carries no
`depends_on`, and it replaces nothing: `link_to_moc` only adds lines.

## WHY a Name That Cannot Be Linked Has a Cause

`[[C# notes]]` is a link to the heading `notes` of `C`. Such an entry would list another note.

## WHY `shown` Is Public

Every question of `/connect` to Kado needs the same answer to "is it the note or the server?". The client has one class for
a missing note and a missing endpoint. A second copy of the rule could tell the user that a note is missing when the
address of Kado is wrong.
