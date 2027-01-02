# WHY: lib/connect_items.py

> Rationale for decisions in `tomo/scripts/lib/connect_items.py` (spec 053 T2.4, ADR-2, ADR-6).
> The list the user approves: numbers, choices, and whether it still holds at delivery.

## WHY One Path for `propose`, `choose` and `deliver`

All three build the list anew from the picks, the earlier list and fresh readings. `choose` only changes choices in the
earlier list first; `deliver` only compares afterwards. So what was shown is what is delivered, and a rule cannot hold
in one and be missing in another.

## WHY Numbers Are Kept Beside the Items

An item can leave the list and come back: the entry goes when the parent is kept, and returns with add. Its number must
be the same then, and no other item may have got it in between. `numbers` holds every number ever given in the run.

## WHY More Than the Basis Is Compared

The basis says whether the place is the same. Something else can change what would be written: a second note of the same
name turns `[[Ramen]]` into `[[Recipes/Ramen|Ramen]]`, or a tag was typed into the text. So state, cause, choice, MOC and
new value are compared too. Section and neighbours of the entry are not, because text elsewhere must not reopen it
(F8-AC3).

Only items that change something count, before or now. A dropped item is not asked about again. An item that is gone is
named too, as long as it was approved.

## WHY a New Comment in the Frontmatter Asks Again (v0.5.0)

Obsidian drops comments there when Hashi changes a property, and the view says so (F5-AC7). A comment written after the list
was shown would be lost without a word. It belongs to no item, so the answer is `changed` without numbers, and the view has
the notice. The stored list says whether the notice was there, so it is told once. Without a property change no comment
is lost, and nothing is asked.

## WHY `changed` Carries No Actions

Nobody can deliver by mistake what was not approved.

## WHY a Blocked List Is Not `nothing`

The design says "no open item: nothing". Blocked items have a cause the user has to see, and sometimes another choice
solves it. So the list is shown, without the option to deliver. `nothing` means that everything is there or that there is
nothing to propose.

## WHY Choices Wait When the Picks Need Something First (v0.2.0)

"3 take, 5 drop" can bring up a question for a heading, or show that a section is missing in the picks. The words of the
user were right, so they are stored at once. Otherwise the next list would show the old choices, and the user would have
to notice. That document was never shown as a list. It is marked, and `deliver` refuses to take it for approved.

## WHY the Stored List Is Checked

items.json is a file, and a damaged one would end in a traceback. Every value that is used later is checked once, in one
place. The error is the one all stage files have, so the caller handles one kind. It names the problem, not the value.

Related notes and tags have no MOC, so `null` is right there. A parent and an entry are always made for one. Without it
nobody can tell whether the choice was given for the MOC of today, so `null` is damage there.

## WHY `choose` Lets a Note Stay Gone (v0.4.0)

`deliver` can find that a related note was deleted, and shows its item as blocked. Then the user drops another item. A
finding would stop that, although the user did nothing wrong, and without the knowledge the item would look possible
again until the next delivery stops at it. So `choose` keeps an item blocked that the list shows as `related-not-found`. Only
such an item: a note the list shows as there is a new fact, and the finding tells it. `propose` answers the finding for both,
because the model can take the note out of the picks.

## WHY a Choice Is Checked Against the List as Shown

The user answers to what stands there. A number or choice that is not on it changes nothing at all, also when the other
words were right: half of a request is hard to notice.

An item can have no choices for two reasons: it is done, or its MOC was lost after it was done. The finding says which, in
the words of the list.

"1 keep, 2 drop" moves the entry to the current parent, and a choice normally starts again with another MOC. But the user
has just said what shall happen to number 2. So a choice from the same request holds for the new MOC too.

## WHY a Moved Entry Says Which MOC Its Choice Is For (v0.6.0)

Choices can wait while the picks are corrected, and the correction can name another MOC. At first the item only said "the
user gave this choice just now". That counted for any MOC, so "1 replace, 2 drop" for a lost MOC came back as the preset of
the next one: an old parent would have gone for a MOC the user never said that about.

Most choices need nothing: they are for the MOC their item shows. Only the entry can move within one request. Then it
carries `named`, the path of that MOC. With that, a choice that waited counts for the MOC it was given for and for no
other, whatever the picks name next, also when they name that MOC itself.

With "1 keep" the request does not say which MOC that is when there are several parents. The list that is built for the
request does, so the path is taken from there before the choices are stored. Only when that list has no entry,
`named` is an empty text: the MOC of any parent that stays, but not a chosen one.

A choice for an entry that was shown stays when a later request moves the entry and has to wait: "2 drop" for `Food`,
then "1 add" that waits, then picks that lead back to `Food`. No other list was shown in between, so the drop is still
the user's last word on that MOC. Had the list for the other MOC been shown, the entry would start at the preset.
