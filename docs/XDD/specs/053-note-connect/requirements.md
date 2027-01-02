---
title: "/connect: give a note its parent, related notes, tags and a place in a MOC"
status: approved
version: "1.0"
---

# Product Requirements Document

## Validation Checklist

### CRITICAL GATES (Must Pass)

- [x] All required sections are complete
- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Problem statement is specific and measurable
- [x] Every feature has testable acceptance criteria (Gherkin format)
- [x] No contradictions between sections

### QUALITY CHECKS (Should Pass)

- [x] Problem is validated by evidence (not assumptions)
- [x] Context → Problem → Solution flow makes sense
- [x] Every persona has at least one user journey
- [x] All MoSCoW categories addressed (Must/Should/Could/Won't)
- [x] Every metric has corresponding tracking events
- [x] No feature redundancy (check for duplicates)
- [x] No technical implementation details included
- [x] A new team member could understand this PRD

---

## Product Overview

### Vision

Any note, new or filed long ago, gets its place in the vault with one request and one approval: a parent MOC, an entry in that MOC, related notes and fitting tags.

### Problem Statement

`/inbox` connects the notes it files. Every other way to a note leaves it unconnected (#300):

- **A new note from `/note` stands alone.** It gets no `up::`, no fitting tags and no entry in a MOC. Spec 044 left this out on purpose.
- **A filed note cannot be connected later.** `/amend` changes one section under one heading. No command adds a parent, a related note or a tag to a note that is already filed.
- **The concrete case.** In the session behind #300 (2026-12-19), a recipe created with `/note` should have been listed in `Cooking (MOC)`. Tomo could not do it. It recommended `/moc-propose check:moc-uplinks`, which looks for MOCs without a parent and does not find notes missing from a MOC.
- **Normal notes have no path either.** #301 asks for a way to update `up` and `related` in ordinary notes, outside the MOC workflows.

### Value Proposition

- One command, `/connect`, for one filed note. `/note` makes the same proposals for a new note, under the approval it already asks for.
- The user sees every proposed change with its reason and its exact place, changes or drops single items, and approves once.
- Existing values are safe. Tomo removes a parent only when the user picks a replacement, and never removes a related note or a tag.
- One conflict costs one item, never the whole set.

## User Personas

### Primary Persona: The connector

- **Demographics:** The owner of a personal Obsidian vault with MOCs, who runs Tomo in its container. Comfortable in a console session. Reads filenames, lists and Tomo's reports, not frontmatter.
- **Goals:** Give a note its place without browsing MOCs by hand. Find a better parent for a note whose current one no longer fits.
- **Pain Points:** Has to remember which MOCs exist, open the right one, find the right section and type the same link in two places. Notes created with `/note` drop out of sight.

### Secondary Personas

**The applier.** The same owner later in Obsidian, who reviews the readable instructions file and applies the set in Hashi. Needs to see what changes in which of the two notes, and needs the remaining changes to go through when one of them no longer fits.

## User Journey Maps

### Primary User Journey: Connect a filed note

1. **Awareness:** The user notices a note that no MOC lists, such as the Okonomiyaki recipe.
2. **Consideration:** The alternatives are editing the note and the MOC by hand, or moving the note back to the inbox for `/inbox`.
3. **Adoption:** `/connect Okonomiyaki`, or "connect my Okonomiyaki note".
4. **Usage:** Tomo reads the note, finds the MOCs that fit and shows a numbered list: `up::` to `Cooking (MOC)`, the entry under `### Japan` in that MOC, two related notes, one tag. The user types "drop 4" and approves. Tomo delivers one instruction set to the inbox, and the user applies it in Hashi.
5. **Retention:** The next note takes one request and one approval.

### Secondary User Journeys

1. **Find a better parent (connector).** The note has `up::` already. Tomo compares it with the MOCs that fit and shows old and new, with the reason. The user adds the new parent, replaces the old one, or keeps things as they are.
2. **Connect while creating (connector).** The user creates a note with `/note`. The draft shows the same list. After the approval, the note is created with its parent, related notes and tags, and its entry goes into the MOC once the note is in place.
3. **Nothing to propose (connector).** No MOC fits, or the note is fully connected. Tomo says so, names the next step where there is one, and writes nothing.
4. **The note cannot be connected (connector).** It is unreadable, in the inbox, or maintained by `/review`. Tomo says which applies and writes nothing.
5. **Something changed before apply (applier).** The user edited `up::` after delivery. Hashi refuses that one change and applies the others.
6. **Interrupted (connector).** The session ends before the approval. The next `/connect` offers the unfinished proposals first.

## Feature Requirements

### Must Have Features

#### Feature 1: Starting and checking the note

- **User Story:** As the connector, I want to name a note in plain words and have Tomo check it first, so that proposals are only made for a note Tomo really read.
- **Acceptance Criteria:**
  - [ ] **F1-AC1** Given the user runs `/connect` with a note, or asks in plain words to connect or classify a filed note, When Tomo starts, Then it enters the same flow
  - [ ] **F1-AC2** Given no note is named, When Tomo starts, Then it asks for the note in plain text and writes nothing
  - [ ] **F1-AC3** Given the name fits several notes, When Tomo looks it up, Then it lists each with its path and proposes nothing until the user picks one
  - [ ] **F1-AC4** Given only notes whose names merely contain the given name, When Tomo looks it up, Then it offers them as candidates and never picks one itself
  - [ ] **F1-AC5** Given the note cannot be read, When Tomo reports it, Then it says that the note may not exist or that the Kado key may lack access, and writes nothing
  - [ ] **F1-AC6** Given the note lies in the inbox or is a review maintained by `/review`, When Tomo checks it, Then it says so, names the command that handles such notes, and writes nothing
  - [ ] **F1-AC7** Given Tomo has no list of the vault's MOCs yet, When the user starts, Then Tomo names `/explore-vault` and writes nothing
  - [ ] **F1-AC8** Given an instruction set that was not applied yet and changes the same note waits in the inbox, When Tomo starts, Then it names that file and asks whether to go on or stop
  - [ ] **F1-AC9** Given the note carries `MiYo/Tomo/exclude/note`, When the user connects it, Then Tomo says in one line that the tag only keeps the note out of `/moc-propose`, and goes on

#### Feature 2: Choosing the parent MOC

- **User Story:** As the connector, I want Tomo to find the MOC that fits by meaning, also when the note already has a parent, so that the note sits where I will look for it.
- **Acceptance Criteria:**
  - [ ] **F2-AC1** Given the note has no parent and at least one MOC fits, When Tomo proposes, Then the list holds `up::` to the best one with a reason, and names up to two other MOCs that fit
  - [ ] **F2-AC2** Given the note has a parent and a better or additional MOC fits, When Tomo proposes, Then the item shows the current and the proposed parent with the reason; the choices are add (preset), replace and keep
  - [ ] **F2-AC3** Given the configuration allows one parent only and the note has one, When Tomo proposes another, Then the choices are replace and keep, and keep is preset
  - [ ] **F2-AC4** Given the current parent fits best, When Tomo proposes, Then it says so and proposes no other parent
  - [ ] **F2-AC5** Given the user picks replace, When the change is built, Then only the replaced link leaves the parent line; other links and text on it stay, and Tomo says that the old MOC still lists the note if it does
  - [ ] **F2-AC6** Given the note is itself a MOC, When Tomo chooses, Then it proposes neither the note itself nor any MOC that lies below it
  - [ ] **F2-AC7** Given a MOC carries `MiYo/Tomo/exclude/moc`, When Tomo chooses, Then it does not propose that MOC
  - [ ] **F2-AC8** Given no MOC fits, When Tomo proposes, Then it says so, points to `/moc-propose`, invents no MOC, and still offers tags and related notes where they fit
  - [ ] **F2-AC9** Given the user asks for another MOC, When Tomo revises, Then `up::`, the entry in the MOC and the related notes taken from that MOC all follow the new choice

#### Feature 3: The entry in the MOC

- **User Story:** As the connector, I want to see exactly where my note will appear in the MOC, so that the entry does not land in the wrong place.
- **Acceptance Criteria:**
  - [ ] **F3-AC1** Given a chosen MOC that does not list the note, When Tomo proposes, Then the item shows the entry, the section it goes into and its neighbours, taken from the MOC as read in this run
  - [ ] **F3-AC2** Given the MOC already links the note, also under another display text, with its path or in other upper and lower case, When Tomo checks, Then it says "already listed" and proposes no entry
  - [ ] **F3-AC3** Given the current parent is kept and its MOC does not list the note, When Tomo proposes, Then it proposes the entry in that MOC
  - [ ] **F3-AC4** Given no section of the MOC fits, When Tomo proposes, Then it proposes a new section with a name, and marks it as new
  - [ ] **F3-AC5** Given the user drops `up::` or the entry in the MOC, When Tomo revises, Then the other one stays
  - [ ] **F3-AC6** Given another note has the same name, When Tomo writes a link to the connected note or to a MOC, Then the link names the right note unambiguously

#### Feature 4: Related notes

- **User Story:** As the connector, I want a few related notes proposed, so that I find connections I would not have thought of.
- **Acceptance Criteria:**
  - [ ] **F4-AC1** Given fitting notes exist, When Tomo proposes, Then the list holds at most three, each with a reason
  - [ ] **F4-AC2** Given any proposed related note, When it is shown, Then Tomo has read it through Kado in this run, and it is not the note itself, its parent, or already related
  - [ ] **F4-AC3** Given existing related notes, When new ones are added, Then everything already on the line stays as it is

#### Feature 5: Tags

- **User Story:** As the connector, I want fitting tags from my own tag scheme, so that the note is found by tag without new spellings creeping in.
- **Acceptance Criteria:**
  - [ ] **F5-AC1** Given configured tag prefixes, When Tomo proposes tags, Then every proposal uses a prefix Tomo may propose, and only a known value where the prefix has a fixed list
  - [ ] **F5-AC2** Given the note has a tag already, in the frontmatter or in the text, also in other upper and lower case, When Tomo proposes, Then it does not propose that tag again
  - [ ] **F5-AC3** Given the user types a tag whose prefix Tomo may not propose, When Tomo revises, Then it takes the tag over
  - [ ] **F5-AC4** Given the user types a value that a fixed list does not hold, When Tomo revises, Then it asks once whether to use it anyway
  - [ ] **F5-AC5** Given no tag prefixes are configured, When Tomo proposes, Then it leaves tags out, says why in one line, and proposes the rest
  - [ ] **F5-AC6** Given tags are added, When the change is built, Then every existing tag stays, in its order and spelling
  - [ ] **F5-AC7** Given the frontmatter holds comments, When the list contains a change to the frontmatter, Then Tomo says that Obsidian drops those comments

#### Feature 6: Where a relationship is written

- **User Story:** As the connector, I want parents and related notes written where my notes keep them, so that no note ends up with two places for the same thing.
- **Acceptance Criteria:**
  - [ ] **F6-AC1** Given the note has the relationship already, as a line in the text or as a property, filled or empty, When Tomo proposes a change, Then it uses that place, also when the configuration names another
  - [ ] **F6-AC2** Given the note has no such line or property, When the configured place exists in the note, Then Tomo uses it
  - [ ] **F6-AC3** Given the configured place does not exist in the note, or none is configured, When Tomo needs one, Then it asks under which heading the line should go
  - [ ] **F6-AC4** Given the line holds text but no link, or its place cannot be read for certain, When Tomo checks, Then it says what is wrong, proposes no change to that line, and still proposes the rest
  - [ ] **F6-AC5** Given the frontmatter cannot be read, When Tomo checks, Then it leaves out the items that need it, says why, and proposes the rest

#### Feature 7: The list and the approval

- **User Story:** As the connector, I want one list I can correct in a few words, so that I approve exactly what will happen.
- **Acceptance Criteria:**
  - [ ] **F7-AC1** Given proposals, When Tomo shows them, Then each item has a number, the exact old and new value, a short reason and its current choice
  - [ ] **F7-AC2** Given the list, When Tomo asks for approval, Then the options are Deliver, Change something and Abort, and the full list is visible with every option
  - [ ] **F7-AC3** Given a request such as "2 replace, drop 4", When Tomo revises, Then only the named items and those that depend on them change, every item keeps its number, dropped items stay visible as dropped, and the full list is shown again
  - [ ] **F7-AC4** Given every item is dropped or kept as it is, When Tomo revises, Then it does not offer Deliver
  - [ ] **F7-AC5** Given everything is connected already, When Tomo checks the note, Then it says so and writes nothing
  - [ ] **F7-AC6** Given the user writes in one language and the note is in another, When Tomo shows reasons, asks and replies, Then it uses the language of the user's message, and a name for a new section follows the language of the MOC

#### Feature 8: Delivery and conflicts

- **User Story:** As the applier, I want one instruction set in which each change stands on its own, so that one conflict does not cost me the rest.
- **Acceptance Criteria:**
  - [ ] **F8-AC1** Given an approved list, When Tomo delivers, Then one instruction set and its readable file land in the inbox, hold exactly the approved items, and pass Hashi's format check and Tomo's own
  - [ ] **F8-AC2** Given the approval, When Tomo delivers, Then it reads the note and the MOC again first; if an item no longer fits, it proposes only that item again, keeps the others as approved, and delivers after a new approval
  - [ ] **F8-AC3** Given text changed elsewhere in the note or the MOC, When Tomo reads them again, Then no item is proposed again because of it
  - [ ] **F8-AC4** Given `up::`, the related notes or the tags changed after delivery, When the user applies the set, Then Hashi refuses only that change and applies the others
  - [ ] **F8-AC5** Given the place in the MOC is gone when the user applies the set, When Hashi runs, Then the note's own changes are applied all the same, and nothing in the MOC is overwritten
  - [ ] **F8-AC6** Given delivery succeeded, When Tomo reports, Then it names both files, the note, the MOC and each change in one line, and says that nothing changes until the user applies the set in Hashi
  - [ ] **F8-AC7** Given a file of that name is in the inbox already, When Tomo delivers, Then it overwrites nothing
  - [ ] **F8-AC8** Given the delivered set, When it names notes Hashi may clean up after applying, Then neither the note nor the MOC is among them
  - [ ] **F8-AC9** Given any run, When scripts run, Then no note text appears in logs or error output

#### Feature 9: Interruption and abort

- **User Story:** As the connector, I want an interrupted or aborted run to leave nothing half done, so that I never clean up after Tomo.
- **Acceptance Criteria:**
  - [ ] **F9-AC1** Given unfinished proposals, When the user next runs `/connect`, Then Tomo shows them first by note, number of items and time, and offers to resume or drop them
  - [ ] **F9-AC2** Given a resume, When Tomo shows the list, Then the user's choices are kept, and items that no longer fit are proposed again
  - [ ] **F9-AC3** Given Abort or a drop, When Tomo handles it, Then the unfinished proposals are removed, and a file that reached the inbox is named
  - [ ] **F9-AC4** Given a delivery that failed midway, When the user resumes it, Then a file that landed already is not written twice
  - [ ] **F9-AC5** Given a successful delivery, When it completes, Then no copy of note text remains in Tomo's working files

#### Feature 10: The same proposals in `/note`

- **User Story:** As the connector, I want a new note to come with its connections, so that I do not have to run a second command.
- **Acceptance Criteria:**
  - [ ] **F10-AC1** Given a `/note` draft, When Tomo shows it, Then it shows the same list with the same choices, under the approval `/note` asks for already
  - [ ] **F10-AC2** Given approved proposals, When the note is created, Then `up::`, related notes and tags are in the new note, and values the template or the user set stay
  - [ ] **F10-AC3** Given an approved entry in a MOC, When the user applies the set, Then the entry is written only if the note reached its place
  - [ ] **F10-AC4** Given the title or the destination changes after the proposals, When Tomo shows the draft again, Then the entry in the MOC uses the new one
  - [ ] **F10-AC5** Given the user drops all proposals, or Tomo has no list of the vault's MOCs, When the note is created, Then `/note` works as it does today
  - [ ] **F10-AC6** Given a kept `/note` draft, When the user resumes it, Then its proposals and choices are still there

### Should Have Features

#### Feature 11: User documentation

- **User Story:** As the connector, I want to read what `/connect` does and refuses, so that I trust it with filed notes.
- **Acceptance Criteria:**
  - [ ] **F11-AC1** Given the user documentation, When a user reads it, Then it explains the list, the choices for an existing parent, every refusal, what happens when only part of a set is applied, and that a replaced parent's MOC still lists the note
  - [ ] **F11-AC2** Given the same page, When a user reads it, Then it says to let Obsidian save the note first, because Tomo cannot see text that is not saved yet
  - [ ] **F11-AC3** Given the privacy documentation, When a user reads it, Then it says what is sent to the model: the whole note; of the MOCs considered their stored details, their headings with the number of entries, and the lines beside the new entry; of notes that may be related their first 1,500 characters

### Could Have Features

- A hint after `/amend` or a delivered `/note` without connections that `/connect` exists.
- Showing which MOCs list the note although `up::` does not name them.

### Won't Have (This Phase)

- Removing the note's entry from the old MOC after a replaced parent.
- Removing related notes or tags.
- Replacing text in other notes with a link to a new note (#301).
- Several notes in one run.
- Creating a MOC; `/moc-propose` does that.
- Finding notes whose parent does not list them.
- Connecting notes in the inbox; `/inbox` does that.

## Detailed Feature Specifications

### Feature: Conflicts per item (Feature 8)

**Description:** The list changes up to two notes in up to four independent places: the parent, the related notes, the tags and the entry in the MOC. Days may pass between proposal and apply. Each change is checked on its own, twice: by Tomo before delivery and by Hashi when it is applied.

**User Flow:**
1. User approves the list.
2. System reads the note and the MOC again and compares each item's place with what it showed.
3. Items whose place is unchanged stay approved. A changed one is proposed again with its current value, and the user approves again.
4. System delivers one set.
5. User applies it in Hashi. Hashi checks each change again and refuses only those that no longer fit.

**Business Rules:**
- Rule 1: An item depends only on its own place: the parent line or property, the related line or property, the tag list, the place in the MOC. A change anywhere else does not touch it.
- Rule 2: All new related notes form one change, and all new tags form one change. A conflict there concerns all of them.
- Rule 3: The entry in the MOC only adds a line. It overwrites nothing, and Hashi does not compare the MOC's text for it.
- Rule 4: No change waits for another, except the MOC entry of a new note, which waits until the note is in place (Feature 10).
- Rule 5: A refusal changes nothing in the place it concerns.

**Edge Cases:**
- The user adds the proposed parent by hand before applying → Expected: Hashi reports it as already done or refuses it; no second link appears.
- The user adds the note to the MOC by hand in another form, after delivery → Expected: Hashi does not notice and adds the entry; the documentation says so.
- The place in the MOC is gone → Expected: Hashi reports a failure for that change, or writes the section anew when the set describes it; the other changes are applied.
- The note is renamed or moved after delivery → Expected: Hashi does not find it and changes nothing in it.
- The set is applied twice → Expected: no link, tag or entry appears twice.

Edge cases across the features:
- The note has no frontmatter → Expected: a tag change adds one.
- The tags are a single value instead of a list, or the property is called `tag` → Expected: existing tags stay and no second tag property appears; if that is not certain, Tomo leaves tags out and says why.
- The note names a parent that is not a MOC or does not exist → Expected: treated as the current parent, with that fact in the reason; removed only on replace.
- The same relationship stands in the text and as a property → Expected: Tomo reports both, proposes no change to it, and proposes the rest.
- `up::` already names the MOC that fits, among several parents → Expected: no item for the parent; the entry in the MOC is still checked.

## Success Metrics

### Key Performance Indicators

- **Adoption:** The owner connects at least three notes on the live vault in the first month after release, counted from Hashi's run logs.
- **Engagement:** In the live walks, at least half of the proposed items are approved without a change, counted from the transcripts.
- **Quality:**
  - 100 % of delivered sets pass both format checks, in tests.
  - 0 existing links, tags or texts lost, across the tests and the live walks.
  - 0 items refused although their place was unchanged, in the live walks.
  - 0 files in the inbox after a refusal or an abort.
  - 0 note text in logs, proven by the privacy test.
- **Business Impact:** The Okonomiyaki case from #300 is walked live through both entry points, `/connect` and `/note`, and ends with the recipe listed in `Cooking (MOC)`.

### Tracking Requirements

MiYo has no telemetry (constitution L1). Every metric is measured by a test, or by the transcript and Hashi's run log of a live run on `tomo-instance`.

| Event | Properties | Purpose |
|-------|------------|---------|
| Note check | outcome (ok, several, unreadable, inbox, review, no MOC list, set waiting) | Quality: refusals before proposals; tests |
| Items proposed | kinds, number | Engagement; transcript |
| Item decided | kind, choice (taken, changed, dropped) | Engagement; transcript |
| Item proposed again before delivery | kind | Quality: conflicts per item; tests |
| Delivery step done or failed | step, paths | Quality: order and failure handling; tests |
| Hashi result per change | kind, outcome | Quality and adoption; Hashi run log |

---

## Constraints and Assumptions

### Constraints

- Tomo writes only to the inbox. The note and the MOC change only when the user applies the set in Hashi.
- All vault reads go through Kado. An empty or failed read never proves that a note does not exist.
- The instruction format stays at v5, and no change to Hashi is needed. Hashi 0.36.0 or later is required, as since spec 052.
- Hashi offers no way to drop a change that failed because its place is gone. The user corrects the place there or leaves it.
- Constitution L2: logs and script output carry metadata only. Fields that show note text for the approval are named one by one.
- A question dialog can hide text printed before it, so the list must be part of the question.
- Runtime files hold imperatives only; rationale goes to `docs/tomo/`.
- No eval-gated file may change. If one has to, the full eval suite must be GREEN before merge.
- Delivery in two steps: `/connect` first (Features 1 to 9 and 11), then `/note` (Feature 10).

### Assumptions

- The owner's Kado key reads the notes, the MOCs and the links between notes.
- Kado returns frontmatter values exactly as Obsidian compares them when Hashi applies a change. Found by reading the code, to be confirmed in a live run.
- Two changes to the same note in one set, one in the text and one in the frontmatter, do not disturb each other. Also found by reading the code, to be confirmed in a live run.
- Tomo's list of MOCs is at most a few days old. A MOC created since then is missing from the proposals, but the user can name it.
- Any number of change rounds before the approval counts as one approval.
- Dropped items are not remembered for the next run.

## Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| An existing link, tag or text is lost | High | Medium | Features 2, 4 and 5: nothing is removed without a choice; Hashi compares before it writes |
| The entry lands in the wrong MOC or points to a note of the same name | High | Medium | F3-AC6; exact names only (#332); the MOC is read in the same run |
| The model ignores a rule written as prose | Medium | High | The list, numbers, presets and checks come from scripts; the model only chooses what fits |
| The proposals do not fit the vault | Medium | Medium | A reason per item, runners-up by name, changes in plain words, engagement measured in the live walks |
| A note ends up with two places for its parent | Medium | Medium | Feature 6: the place in use wins over the configured one |
| The MOC lists the note twice | Low | Medium | F3-AC2 before delivery; the remaining gap after delivery is documented |
| A change to `/note` breaks the existing flow | Medium | Medium | Feature 10 comes second; F10-AC5 keeps today's behaviour |
| The list is too long to approve | Low | Low | One note per run; at most one parent, one entry and three related notes |

## Open Questions

- [x] May the note be a MOC? Yes, without proposing itself or a MOC below it (owner, 2027-01-01).
- [x] What happens when a set for the same note is waiting? Tomo warns and asks (owner, 2027-01-01).
- [x] Does `exclude/note` block `/connect`? No, one line says what the tag does (owner, 2027-01-01).
- [x] May the user add a tag Tomo may not propose? Yes (owner, 2027-01-01).
- [x] Does this need a Hashi release? No, by reading Hashi 0.37.1; the live walks confirm it.

---

## Supporting Research

### Competitive Analysis

Inside Tomo: `/inbox` makes the same kind of proposals, for inbox notes and through a suggestions document. `/moc-propose` creates and extends MOCs from the MOC's side. `/amend` changes one section. None starts from a single filed note. Plugins outside MiYo were not surveyed, because the feature depends on Tomo's approval model.

### User Research

- The session behind #300 (2026-12-19): the missing entry in `Cooking (MOC)`, and Tomo's wrong recommendation.
- Owner decisions of 2026-12-27 in the [idea document](../../ideas/2026-12-27-note-connect.md), and of 2027-01-01 above.
- Live walks of specs 044 and 051: text before a question stayed hidden, and replies switched to the note's language until a strict rule was added.

### Market Data

Not applicable: MiYo is a free tool for a small group of users, and collects no usage data.
