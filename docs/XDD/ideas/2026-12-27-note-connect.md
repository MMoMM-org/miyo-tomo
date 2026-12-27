# /connect: classify a note with up::, related::, tags and a MOC link

Brainstorm result for #300 and part of #301, 2026-12-27. The owner approved scope and building blocks section by section. The gap review's findings are folded in.

**Depends on** [2026-12-27-v5-stale-write-guards.md](2026-12-27-v5-stale-write-guards.md), which ships first.

## Problem

- `/note` creates a note without `up::`, fitting tags or a link in the MOC. Spec 044 left that out on purpose.
- Tomo has no way to add these to a note that is already filed. `/amend` changes one section under a heading and nothing else.
- In the session behind #300, Tomo recommended `/moc-propose check:moc-uplinks`. That mode audits MOCs that lack a parent. It does not find notes missing from a MOC.

## Decisions

| Question | Decision | Why |
|---|---|---|
| Scope | Filed notes and `/note`, in one spec (owner) | Solves #300 completely with one shared logic. |
| Approval | In the chat, one approval, one instruction set (owner) | Fits a single note. A suggestions document is the `/inbox` way. |
| Entry point | New command `/connect`; `/note` uses the same logic (owner) | `/amend` stays limited to one change in one note. |
| Existing values | A filled `up::` gets proposals too (owner). Tomo replaces it only when the user picks that; tags are never removed | A better parent may be the reason for running `/connect`. Without this, the user would have to clear `up::` first. |
| Amount | One note per run (owner) | Keeps the approval readable. |

### Approaches considered

- **`/connect` with shared logic (chosen).**
- **Extend `/amend`.** Rejected: it guarantees exactly one change in one note, and this needs several across the note and the MOC.
- **Run the note through `/inbox`.** Rejected: it expects inbox notes and a suggestions document.

## Flow

### /connect

1. The user runs `/connect <note>` or asks in plain words.
2. Tomo reads the note through Kado and records what is there: `up::`, `related::`, tags, and whether the chosen MOC already links it.
3. Tomo picks MOCs by meaning with the `/inbox` building blocks: all MOC names, then details of at most 6. It reads the chosen MOC fresh through Kado before it names a position.
4. Tomo shows a numbered list with a short reason per item, for what is missing or could fit better:
   - `up::` to the best MOC. When `up::` is already filled, the item shows the current parent and the proposed one, and the user picks add or replace
   - the link in that MOC, with its exact position
   - at most 3 new `related::` links, also next to existing ones
   - tags, only with prefixes from the configuration

   Candidates for `related::` (proposed): notes the chosen MOC lists in the same section, then notes that share a topic tag. Tomo names only notes it could read through Kado.
5. The user drops or changes items and approves once.
6. Tomo delivers one instruction set to the inbox. The user applies it in Hashi.

### /note

The same list appears with the draft, under the same approval. `up::`, `related::` and tags go straight into the new note. The MOC link becomes an extra action that Hashi runs only when the move succeeded.

## Actions

| Change | Action |
|---|---|
| Marker line exists, empty or filled | `add_relationship` with the expected old line |
| Marker line missing, inline position | `insert_under_marker` with `expected_absent_marker` |
| Tags, or `up`/`related` kept in the frontmatter | `edit_frontmatter` with `expected` or `expected_absent` |
| Link in the MOC | `link_to_moc` |

`edit_note_text` is not used. It matches part of a line, so filling an empty `up::` can merge with a link the user added meanwhile. It also reports success when the line changed.

## Rules

- **State of a relationship:** absent, empty, filled or unreadable. Filled means at least one link. Tomo fills an empty line. It extends a filled line by appending: everything already on the line, plain text included, stays as it is. Only a replacement the user picked for `up::` removes a link, and only the link it names. An unreadable line, meaning text without any link, is reported and left alone.
- **Position of a missing line:** the connect callout and the frontmatter are supported. For any other position, a missing callout or no configured position, Tomo asks for a heading.
- **Existing parent (owner):** a filled `up::` is compared with the MOCs that fit.
  - A better or additional MOC fits: Tomo proposes it as old → new, with the reason. The choices are add (default) and replace. When the configuration allows one parent only, the choices are replace and keep.
  - The current parent fits best: Tomo says so and proposes no other. It still proposes the link in that MOC when it is missing.
  - After a replacement, the old MOC still lists the note. Tomo says so and does not remove that entry.
- **No fitting MOC:** Tomo says so and points to `/moc-propose`. It invents none.
- **Everything connected:** Tomo says so and delivers nothing.
- **Refused notes:** unreadable, in the inbox, or maintained by `/review`. Nothing is written.
- **No MOC cache:** Tomo points to `/explore-vault`.
- **Conflicts are handled per item (owner).** `up::`, `related::`, tags and the MOC link are separate actions. One conflict never blocks the others.
  - Between proposal and delivery: Tomo re-reads the note and the MOC, proposes only the affected item again and keeps the approved others.
  - At apply: Hashi refuses only the affected action and applies the rest. The approval says that this can happen. The MOC link only inserts, so it overwrites nothing; it is refused when its position no longer exists.
- **YAML comments:** Obsidian drops them when Hashi edits frontmatter. Tomo warns when the note has any.

## Building blocks

- Skill `note-connect` and a thin command `/connect`.
- Script `connect-instructions.py` with `new`, `stage`, `deliver` and `drop`, modelled on `amend-instructions.py`. The model decides what fits; the script decides how it is written.
- A shared library for checks and actions, used by `/connect` and `/note`. The MOC placement logic now sits partly in the analyst's prompt and partly inside `render_resolve.py`, so this is a real extraction.
- Its own path for the shared context, because `/inbox` rebuilds `tomo-tmp/shared-ctx.json`.

## Phases

1. `/connect` for filed notes.
2. The same proposals in `/note`.

## Testing

- Per action, one success and one refusal, validated against Hashi's schema.
- A conflict on `up::` alone: tags, `related::` and the MOC link are still applied.
- A filled `up::`: add keeps the old parent, replace removes only the named link, keep changes nothing.
- Each relationship state and each configured position.
- `/note`: a failed move leaves the MOC without the link.
- Live walks for both entry points, modelled on the Okonomiyaki case from #300.

## Open for the SDD

- Detecting an existing MOC link written with an alias or a path.
- Two notes with the same name: `[[Title]]` is ambiguous.
- Kado returns tags with `#`, Obsidian compares them without. The expected value must match Obsidian's.
- `/note`: a title or destination change after the proposals must update the MOC link, and a resumed draft must keep the proposals.
- "Maintained by `/review`" exists per section today and needs a definition for a whole note.

## Parking lot

- Removing the note's entry from the old MOC after a replaced `up::`
- Replacing text in other notes with a link to a new note (#301)
- Several notes in one run
- Creating a MOC
- Finding notes whose `up::` points to a MOC that does not link them
