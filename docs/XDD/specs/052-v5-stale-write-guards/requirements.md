---
title: "Applying a set never overwrites what the user changed since"
status: approved
version: "1.1"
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

The user can edit their notes at any time, also while a Tomo proposal waits. When they apply it later, everything that still fits is applied, and the one change that collides with their edit is left for them to decide.

### Problem Statement

Tomo proposes changes to notes, and the user applies them in Hashi, the Obsidian plugin that carries them out. Days can lie between the two. The user goes on working in the same notes.

Reading Hashi's code on 2026-12-27 showed that four of its sixteen kinds of change overwrite or delete without noticing such an edit:

- **Relationship lines.** The whole `up::` or `related::` line is replaced. A link the user added is gone.
- **Tracker values.** A value the user entered in the daily note is replaced. The proposal does not even show that a value was there.
- **Review blocks.** Edits inside a block that `/review` wrote are replaced at the next run.
- **Inbox sources.** The inbox note is deleted together with text the user added after Tomo read it. Depending on the Obsidian setting, the deletion is permanent.

A fifth fault has the same cause. When a note cannot be moved because its destination was taken meanwhile, its link is still entered in the MOC (Map of Content, a note that lists other notes). That link then points to the other note of the same name.

None of this is reported. MiYo's rule is that no component overwrites the user's data. Spec 051 closed the gap for replaced sections, and frontmatter edits were already checked. This spec closes the rest.

### Value Proposition

- The user's own edits survive, whatever the time between proposal and apply.
- One collision costs one change, not the whole set.
- The user settles a collision where it shows up, in Hashi, without a new Tomo run.
- A MOC never lists a note that was not filed.

## User Personas

### Primary Persona: The applier

- **Demographics:** The owner of a personal Obsidian vault who applies Tomo's sets in Hashi, often a day or more after the proposal. Comfortable in Obsidian; reads names, checkboxes and short reports, not frontmatter.
- **Goals:** Apply what was approved without checking first whether a note has changed.
- **Pain Points:** Cannot see that something was overwritten. Would have to compare notes by hand to find out.

### Secondary Personas

**The approver.** The same owner earlier, ticking proposals in the suggestions document. Needs to see that a tracker already has a value before replacing it.

## User Journey Maps

### Primary User Journey: Apply a set after editing a note

1. **Awareness:** A set with five changes waits in the inbox. Meanwhile the user has changed `up::` in one of the notes.
2. **Consideration:** Today the alternatives are applying at once, before touching any note, or accepting that edits may be lost.
3. **Adoption:** The user applies the set as usual. There is nothing to switch on.
4. **Usage:** Four changes are applied. The `up::` change is refused, and the report names the note and the line. The user opens it in Hashi, sees the current line beside Tomo's proposal, and applies or drops it.
5. **Retention:** Waiting sets are no longer a risk, so the user applies them when it suits.

### Secondary User Journeys

1. **A tracker that already has a value (approver).** An inbox note says "slept 6 hours", but the daily note already holds 7. The suggestions document shows 7 → 6. The user leaves it unticked, and 7 stays.
2. **An extended inbox note (applier).** After the proposal, the user adds a paragraph to the inbox note. On apply the new note is filed and the source is kept, with a message saying why.
3. **A destination that was taken (applier).** One of three notes cannot be moved. The other two are filed and listed in the MOC. The third appears in neither place, and its source is kept.
4. **Applying again (applier).** After sorting out a refusal, the user applies the same set again. What was done stays done, and nothing is entered twice.
5. **Updating the plugins (applier).** The user applies waiting sets, updates Hashi, then Tomo. A set from before the update is refused as a whole, with a message saying what to do.

## Feature Requirements

Criteria marked **[H]** are carried out by Hashi and proven by its tests. All others are Tomo's.

"Unchanged" always means: compared with what the user's approval was based on.

### Must Have Features

#### Feature 1: Relationship lines keep the user's edits

- **User Story:** As the applier, I want a changed `up::` or `related::` line to stay as I left it, so that links I added are not lost.
- **Acceptance Criteria:**
  - [ ] F1-AC1 **[H]** Given the line is unchanged, When the set is applied, Then the line is replaced as proposed
  - [ ] F1-AC2 **[H]** Given the user changed the line, When the set is applied, Then the line stays as the user left it and the change is refused
  - [ ] F1-AC3 **[H]** Given a proposal to add a line that the note did not have, When the user has added such a line meanwhile, Then no second line is written and the change is refused
  - [ ] F1-AC4 Given Tomo cannot read the current line, When it builds the set, Then it leaves this change out and says so
  - [ ] F1-AC5 Given several proposals concern the same line of one note, When Tomo builds the set, Then it contains one change for that line with all approved links

#### Feature 2: Tracker values keep the user's entries

- **User Story:** As the approver, I want to see that a tracker already has a value, so that I replace it only on purpose.
- **Acceptance Criteria:**
  - [ ] F2-AC1 Given the daily note already holds a different value, When Tomo proposes a new one, Then the proposal shows the current and the new value, in the suggestions document and in Hashi's editor, and is not ticked
  - [ ] F2-AC2 Given the user does not tick the proposal, When the set is built, Then it contains no change for that tracker
  - [ ] F2-AC3 Given the daily note already holds the proposed value, When Tomo builds the suggestions, Then it proposes no change for that tracker
  - [ ] F2-AC4 Given Tomo cannot tell the current value, When it shows the proposal, Then it says that the current value is unknown
  - [ ] F2-AC5 **[H]** Given the user ticked the proposal and the value is unchanged, When the set is applied, Then the new value is written
  - [ ] F2-AC6 **[H]** Given the value was changed after the proposal, When the set is applied, Then the user's value stays and the change is refused
  - [ ] F2-AC7 **[H]** Given the daily note or the field was missing at the proposal and exists without a value at apply, When the set is applied, Then the value is written; blank and an unticked box count as no value, `0` and `false` count as values
  - [ ] F2-AC8 Given two approved proposals set the same tracker of the same day to different values, When Tomo builds the set, Then it contains neither and names both

#### Feature 3: Review blocks keep the user's edits

- **User Story:** As the applier, I want my edits inside a review block to survive a new `/review` run, so that I can work with the review.
- **Acceptance Criteria:**
  - [ ] F3-AC1 **[H]** Given the block is unchanged, When the set is applied, Then the block is replaced and everything outside it stays
  - [ ] F3-AC2 **[H]** Given the user edited the block, When the set is applied, Then the block stays as it is and the change is refused; the other blocks of the note are still replaced
  - [ ] F3-AC3 Given the user edited a block Tomo delivered earlier, When `/review` runs again for the same period, Then before the delivery it names the section and asks whether to keep or replace the block; a kept block gets no change in the set (added 2026-12-27, owner)
  - [ ] F3-AC4 Given Tomo cannot tell whether a block was edited, because it was delivered before the update, When `/review` runs again, Then it says so and asks the same question (added 2026-12-27)

#### Feature 4: Inbox sources are not deleted with new text in them

- **User Story:** As the applier, I want an inbox note I extended to be kept, so that the added text is not thrown away.
- **Acceptance Criteria:**
  - [ ] F4-AC1 **[H]** Given the text of the source is unchanged, When the set is applied, Then the source is deleted as today
  - [ ] F4-AC2 **[H]** Given the user added or changed text, When the set is applied, Then the source is kept and the deletion is refused
  - [ ] F4-AC3 **[H]** Given only the frontmatter changed, by Tomo, the user or a plugin, When the set is applied, Then the source is deleted
  - [ ] F4-AC4 **[H]** Given only trailing spaces or blank lines at the end changed, When the set is applied, Then the source is deleted
  - [ ] F4-AC5 Given the user edits the source after Tomo read the text it carries over, but before the set is built, When the set is applied, Then the source is kept, unless the edited text is what was carried over
  - [ ] F4-AC6 Given the user asked for the deletion with a checkbox, When the set is built, Then the same protection applies
  - [ ] F4-AC7 Given Tomo could not read the source in full when it analysed or when it builds the set, and no filed note holds the text it did read, When it builds the set, Then the set contains no deletion of it

#### Feature 5: Only the colliding change is refused

- **User Story:** As the applier, I want one collision to cost only that one change, so that the rest of my approval still counts.
- **Acceptance Criteria:**
  - [ ] F5-AC1 **[H]** Given three changes to one note and one collides, When the set is applied, Then the other two are applied and only the third is refused
  - [ ] F5-AC2 **[H]** Given the change that carries over a source's content was refused or failed, When the set is applied, Then the source is kept
  - [ ] F5-AC3 **[H]** Given a note could not be moved or a new MOC could not be created, When the set is applied, Then no link to it is entered in any MOC and nothing is written into the note that occupies its place; Tomo names these dependencies in every set
  - [ ] F5-AC4 **[H]** Given three notes go under a new heading of a MOC and one cannot be moved, When the set is applied, Then the heading and the other two entries are written, once
  - [ ] F5-AC5 **[H]** Given none of the notes for a new heading could be moved, When the set is applied, Then the heading is not written
  - [ ] F5-AC6 **[H]** Given an earlier change of the same set altered a line, value, block or source, When a later change of that set concerns it, Then this does not count as the user's edit; an edit by the user still does

#### Feature 6: The user decides about a refused change in Hashi

- **User Story:** As the applier, I want to see my current text beside Tomo's proposal and decide, so that I need no new Tomo run.
- **Acceptance Criteria:**
  - [ ] F6-AC1 **[H]** Given a refused change, When the report is shown, Then it names the note, the line, tracker, block or source concerned, that it changed since Tomo read it, and where to decide
  - [ ] F6-AC2 **[H]** Given the user opens the refused change, When Hashi shows it, Then the current text and Tomo's proposal stand side by side
  - [ ] F6-AC3 **[H]** Given the user chooses to apply it anyway, When they confirm, Then only this change is made, against the text they were just shown
  - [ ] F6-AC4 **[H]** Given the text changed again after it was shown, When the user confirms, Then nothing is written and the new current text is shown
  - [ ] F6-AC5 **[H]** Given the user drops the change, When the set is applied again, Then it is not attempted again
  - [ ] F6-AC6 **[H]** Given a set is applied again, When some changes were done before, Then they are not made twice, and undecided refusals are checked anew
  - [ ] F6-AC7 **[H]** Given any refusal, When it is logged, Then the log names note, kind and field, and contains no value and no note text

#### Feature 7: A safe change-over

- **User Story:** As the applier, I want to know what to do with waiting sets when I update, so that no approval is lost.
- **Acceptance Criteria:**
  - [ ] F7-AC1 Given any set Tomo builds after the update, When it contains a relationship, non-checkbox tracker, review block or note deletion, Then it carries the information Hashi needs for the check, and Tomo's own set check rejects a set without it
  - [ ] F7-AC2 **[H]** Given a set in the current format from before the update that contains such a change, When it is applied with the new Hashi, Then the whole set is refused with a message to have Tomo build it again
  - [ ] F7-AC3 **[H]** Given a set built by the new Tomo that contains such a change, When an older Hashi reads it, Then nothing is applied
  - [ ] F7-AC4 **[H]** Given a waiting set in an older format (version 3 or 4), When it is applied, Then it behaves as before, without the new checks
  - [ ] F7-AC5 Given the release notes of both plugins, When the user reads them, Then they say: apply waiting sets, update Hashi, then Tomo, and how to rebuild a set that was refused, a delivered review included

### Should Have Features

#### Feature 8: Documentation

- **User Story:** As the applier, I want to read what is protected and what is not, so that I can rely on it.
- **Acceptance Criteria:**
  - [ ] F8-AC1 Given the user documentation, When a user reads the pages on `/inbox`, `/review`, `/garden-audit`, `/note` and troubleshooting, Then they say what is protected, what a refusal means and how to decide it
  - [ ] F8-AC2 Given the user documentation, When a user reads about deletions, Then it says that audio files and attachments are not covered
  - [ ] F8-AC3 Given the privacy documentation, When a user reads it, Then it says which old values a set carries, which texts only leave a fingerprint, and that Tomo now reads the daily note's tracker values

### Could Have Features

- Showing in Hashi's preview, before anything is applied, which changes will collide.
- Deciding several refusals at once.

### Won't Have (This Phase)

- Merging the user's edit with Tomo's proposal automatically.
- Protection for audio files and attachments.
- A check on checkbox trackers. A box has two states: either it already shows the proposed one, or it is unchanged.
- Checks for changes that only insert text, other than F1-AC3.
- A new version of the instruction format.
- `/connect` (#300, #301), which builds on this spec and gets its own.
- Three existing Hashi faults found in the research (a tracker that also ticks longer names, trackers in notes with Windows line endings, text lost when one `up::` link is removed). They went to Hashi as a separate handoff on 2026-12-27.

## Detailed Feature Specifications

### Feature: Only the colliding change is refused (Feature 5)

**Description:** A set is a list of single changes. Each is checked at the moment it is written, against what the user's approval was based on. A collision stops that change and whatever depends on it, and nothing else.

**User Flow:**
1. User applies a set.
2. System takes the changes one by one. For each it checks whether the place still looks as it did for the approval.
3. System applies it, notes that it is already done, or refuses it.
4. System skips a change whose precondition was refused or failed.
5. System shows a report: applied, already done, refused, skipped.
6. User decides about each refusal, or leaves it.

**Business Rules:**
- Rule 1: The comparison is with the state the approval was based on, not with the state when the set was built.
- Rule 2: A place that already looks as proposed counts as done, not as a collision.
- Rule 3: A change depends on another only when it would be wrong without it: deleting a source on carrying over its content; a MOC entry, or a change inside a moved note, on that note being in place.
- Rule 4: What an earlier change of the same set did is not a user edit.
- Rule 5: A refusal writes nothing to the place concerned, not even in part.
- Rule 6: When in doubt, the system refuses. A needless question costs less than a lost edit.

**Edge Cases:**
- The user reverts their edit before applying → Expected: applied, as unchanged.
- The user entered exactly the proposed value → Expected: counted as done.
- A tracker proposal is left out while building the set → Expected: the inbox note it came from is kept.
- The line, block or tracker is gone → Expected: refused or failed as today, nothing written elsewhere.
- Obsidian rewrote a link in a line because another note was renamed outside the set → Expected: refused; the user sees both versions and decides.
- A formatting plugin changed a review block → Expected: refused. For a source, trailing spaces and blank lines at the end do not count.
- A moved attachment was renamed, and Obsidian adjusted the embed in the source → Expected: not a collision.

## Success Metrics

### Key Performance Indicators

- **Adoption:** Every set Tomo builds after the release carries the checks (100 %, by test). There is nothing to switch on.
- **Engagement:** Every refusal in the live walk is decided in Hashi without a new Tomo run.
- **Quality:**
  - 0 user edits overwritten or deleted across the tests for all four kinds of change and the live walk.
  - 0 needless refusals in the live walk when no note was edited.
  - 0 values or note text in logs, by test.
- **Business Impact:** After the release, none of Hashi's sixteen kinds of change overwrites or deletes a user's edit unnoticed.

### Tracking Requirements

MiYo has no telemetry (constitution L1). Every metric comes from tests, or from the session transcript and Hashi's run log of a live walk.

| Event | Properties | Purpose |
|-------|------------|---------|
| Set built | kinds of change, checks present | Adoption: every set carries the checks; tests |
| Change applied, already done, refused or skipped | kind, note, field | Quality: edits kept, no needless refusals; tests and run log |
| Refusal decided | applied anyway or dropped | Engagement: decided without a Tomo run; live walk |

---

## Constraints and Assumptions

### Constraints

- Tomo writes only to the inbox. Hashi makes every change.
- The current instruction format (version 5) is extended in place. This departs from the written rule that a new required field raises the version. The owner decided it on 2026-12-27 as a one-off, because version 5 is days old and no other user is known. Kokoro records the exception in ADR-038.
- Hashi is released first. Between the two updates, new sets with these changes are refused.
- Showing current tracker values in Hashi's editor also extends the suggestions format, which Tomo and Hashi share.
- Cross-repo work follows the handoff protocol. A Kokoro handoff naming the touched channels goes out at design time (ADR-029 §2).
- Constitution L2: logs carry metadata only. Hashi's frontmatter check puts values into its messages today; that pattern is not copied.
- Short old values may stand as text in the set, because the set already contains the new ones. Longer texts leave only a fingerprint.
- No eval-gated file may change. If one has to, the full eval suite must be GREEN before merge.

### Assumptions

- Hashi's code was read, not run, for the four gaps. The live walk confirms them.
- Kado returns the body of a note unchanged after Tomo has written its frontmatter. Not verified yet.
- When Obsidian renames a file, it adjusts links in other notes at a moment Hashi can wait for. Not verified; it needs a live test before the design is final.
- The owner applies waiting sets before updating.

## Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Needless refusals make the user ignore them | Medium | Medium | F4-AC3, F4-AC4 and F5-AC6; 0 needless refusals as a KPI |
| A change made by the set itself is taken for a user edit | High | Medium | F5-AC6; live test of Obsidian's link adjustment before the design is final |
| Tomo and Hashi read a line or value differently, so every check fails | High | Medium | Shared test examples in both repos |
| Tomo takes a value the user has just entered as the old one | High | Medium | Rule 1; F2-AC1, F4-AC5 |
| Waiting sets become unusable with the update | Medium | Low | F7-AC2 and F7-AC5 |
| A text is changed between Hashi's check and the deletion of a source | Medium | Low | Obsidian offers no single step for both; the gap is kept as short as possible and documented |
| Deciding in Hashi grows beyond this spec | Medium | Medium | Exactly one decision per refusal; bulk decisions stay a Could Have |
| Values reach a log | High | Low | F6-AC7 with a privacy test in both repos |

## Open Questions

- [x] Which kinds of change are protected? All four (owner, 2026-12-27).
- [x] What happens to a tracker that already has a value? Show current → new, not ticked (owner, 2026-12-27).
- [x] How does the user get past a refusal? By deciding in Hashi (owner, 2026-12-27).
- [x] Where do the three existing Hashi faults go? Into a separate handoff (owner, 2026-12-27).

No question blocks the design. The two unverified assumptions above are checked at its start.

---

## Supporting Research

### Competitive Analysis

Tools that edit shared text solve the same problem in two ways. Version control such as Git merges both edits and stops only at a real conflict. Web forms often check whether a record changed since it was opened, and refuse to save. This spec takes the second way per change, and adds the side-by-side view of the first for the user's decision. Automatic merging is left out: a wrong merge in a note would go unnoticed.

### User Research

The owner's decisions of 2026-12-27, recorded in this spec's README: protect all four, extend the current format, refuse only the one colliding change, show current tracker values, decide in Hashi. Three read-only research reports of the same day (Tomo's side, Hashi's side, requirements and privacy) supplied the gaps and edge cases. No other users are known.

### Market Data

Not applicable: Tomo and Hashi are personal tools with one known user.
