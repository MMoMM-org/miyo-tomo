# WHY: lib/garden_relationship_lines.py

> Rationale for decisions in `tomo/scripts/lib/garden_relationship_lines.py` (spec 052 T3.2, PRD F1-AC5).
> The `/garden-audit` fixes that meet on one parent line.

## WHY the Note Is Read

The builder used to write `up:: [[New]]` from the report alone. That dropped every other parent and all text on the
line, and nobody could tell that the user had edited it. Now the broken link goes, the new parent comes, and the rest
stays. For this the parser also passes the broken link of a repoint (`link`).

## WHY Only a Fix That Adds a Parent Starts a Line

`remove_up_link` and `resolve_dead_link` name one link and look for it when they run, so they overwrite nothing the
user wrote. A line written as a whole does: next to it, their change would be undone or make it refused. So they join
it, and stay on their own when there is no such line or when it is left out.

## WHY a Name That Cannot Be a Link Leaves the Fix Out (v0.2.0)

The user can enter any text as the new parent, or pick a MOC called `Night [draft]`. In double brackets that is no link,
and `#Harbour` names no other note. The broken parent was removed, nothing took its place, and the set did not say so:
the fix counted as made, because no link of it was missing. Now it is left out as `no-usable-link`, the broken parent
stays on the line for the next audit, and the user is told. The other fixes of the line are made.

Filing a note under such a name goes the same way. No parent was lost there, but it took every other fix of the line
along, and the reason was about the line instead of the name.

## WHY Another Marker Needs a Whole Line

Hashi's `remove_up_link` knows `up::` only. Under any other marker it finds nothing and reports the change as done.
Then the removal is built as `add_relationship`, or left out with its reason.

## WHY the Text of a Dead Link Stays

The report says for an empty "Replace with": "Unlink every [[X]] (removes the [[ ]] brackets, keeps the text)". The
line does what the user read there. A replaced link keeps its display text and its place, as in Hashi's handler. A
dead link that is also the broken parent goes completely, because that is what the other finding says.

The new target can come with a display text of its own (`[[Found|Nice]]`). Hashi's handler takes only the target from
it (`extractNewTarget`), so the line does too (v0.2.1). It used to write `[[Found|Nice|l]]` over the `[[Found|l]]` Hashi
had just written.

Only a link to exactly this target counts. `[[Maps/Lost]]` is another note than the dead `Lost`.

`[[Lost#Part]]` does not count either (v0.1.1). The audit takes its dead targets from Obsidian, which can count it under `Lost`. But the report offers to
unlink every `[[Lost]]`, and Hashi's handler leaves the longer link alone everywhere else in the note. Resolving it on
the line only would write `Lost#Part` as text or drop the heading of a replaced link, which nobody approved. It stays
and is reported again by the next audit.

## WHY `resolve_dead_link` Sometimes Stays Beside the Line

It covers the whole note. When the link stands elsewhere too, the action stays. Hashi runs it first, changes the
marker line as well and carries `expected_line` along; the new line holds the same result.

When the dead link stands on the line in a place Tomo does not edit (an embed, a comment), Hashi changes it there, but
the line built from the earlier text would write it back. That line is left out as `line-unclear`.
