# WHY: lib/render_link_fixes.py

> Rationale for decisions in `tomo/scripts/lib/render_link_fixes.py` (spec 052 T4.5, PRD F2-AC1).
> How a user takes out or redirects one broken link by hand.

## WHY Every Form Is Spelled Out

"Drop the `[[ ]]`, keep the display text (all forms incl. aliased/embed)" was meant for someone who knows Hashi's handler.
Taken by its word it gave other notes:

- `![[Lost]]` became `!Lost`.
- A link in the properties was unlinked too. Hashi leaves the properties alone.
- `[[Lost#Part]]` is no form of `[[Lost]]` for Hashi, and nothing said so.

So the sentences show each form and what becomes of it. The stand-in `words` is any display text.

## WHY the Comma Is Named

"Link to remove: `[[Gone]]`" left `up:: , [[Alpha]]` or `up:: [[Alpha]], `. Hashi takes one comma along, the one before the link if
there is one (`removeUpLink.ts`). The line itself stays without a link: an empty `up::` brings the note back into the next
audit.

## WHY a Redirected Embed Is Not Mentioned

Hashi turns `![[Lost]]` into `[[Found]]` when it redirects a link, without the `!`: the picture or note is no longer shown.
A user who changes the name inside the brackets keeps the embed. That is what they want, so the file does not tell them
to take the mark away. For a link that is only taken out the mark has to go, or it stays as a character in the text.

## WHY `new_target` Comes From `garden_relationship_lines`

What a redirected link points to is Hashi's `extractNewTarget`: the display text of the new link does not count. The mirror
of it stood there already, for a dead link on a relationship line. Two would drift.
