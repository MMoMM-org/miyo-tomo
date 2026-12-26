---
title: "/amend: change a filed note through Hashi, with the user's approval"
status: approved
version: "1.3"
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

The user tells Tomo in plain words what should change in a note that is already filed, and the change reaches the note the way every other Tomo change does: proposed by Tomo, approved by the user, applied by Hashi. Nothing the user wrote is lost along the way.

### Problem Statement

Once a note has left the inbox, Tomo has no supported way to change it (#299):

- **The concrete case.** A book note was filed to `Atlas/202 Notes/` a few days earlier (observed 2026-12-19). The owner then wanted a researched section about the origin of the ikigai Venn diagram under its existing heading `## Hintergrund: Ikigai`. Tomo had the content and the research, but could not hand it to Hashi. The only way left was editing by hand, which bypasses the "Tomo proposes, the user applies" model.
- **The pieces exist, the path does not.** Hashi's instruction format already describes changes to existing notes: insert under a heading, replace a section, edit text, edit frontmatter. Hashi applies them to any note. But in Tomo only `/review` produces them, and only for its own periodic notes. `/note` produces only "move a new note" and "delete its source".
- **Hand-built sets are unsafe.** Tomo refused to build an instruction set by hand in the session behind #300: "a mistake would hit your MOC". A hand-built set skips every check: the note might not exist, the heading might be ambiguous, and the readable instructions file might be missing. Tomo's own instruction-set check even rejects the "insert under a heading" kind today, so it could not have confirmed a hand-built set either.
- **Replacing text can overwrite the user's own edits.** Replacing a section discards whatever is there when Hashi applies it. If the user edited the section after Tomo read it, those edits are gone, and nothing on the way notices. This breaks the MiYo rule that no component overwrites data.

### Value Proposition

- One supported way to change a filed note: add a block under a heading, or rewrite a section. The user asks in plain words or with `/amend`.
- The user sees the exact result in context, meaning the heading, the surrounding text and the new or replaced text, before anything is written, and applies it in Hashi like every other Tomo change.
- Tomo checks the note and the heading before it proposes anything, so a change never lands under the wrong heading or in a note Tomo cannot see.
- A section the user changed after Tomo read it is never overwritten: Hashi refuses the replacement and writes nothing.

## User Personas

### Primary Persona: The amender

- **Demographics:** The owner of a personal Obsidian vault who runs Tomo in its container. Comfortable in a console session. Reads filenames, checkboxes and Tomo's own reports, not frontmatter.
- **Goals:** Extend or correct a note that is already filed: add a section of new material, or rewrite a section that is outdated. Describe the change in a sentence and approve it, with no hand editing.
- **Pain Points:** Today every change to a filed note is manual. Material Tomo already prepared, such as research or a summary, has to be copied by hand. A hand edit has no record in Tomo's or Hashi's logs.

### Secondary Personas

**The applier.** The same owner later in Obsidian, reviewing the readable instructions file and applying the set in Hashi, or deleting it. Needs the file to show exactly what will change in which note, and needs Hashi to refuse rather than guess when the note no longer matches what was approved.

## User Journey Maps

### Primary User Journey: Add a section to a filed note

1. **Awareness:** The user has new material for a filed note, such as research on the ikigai diagram's origin.
2. **Consideration:** The alternatives are editing the note by hand, or asking Tomo to write a new note and linking it. The first loses Tomo's help and record. The second splits one topic over two notes.
3. **Adoption:** "Add a section on the origin of the ikigai diagram under 'Hintergrund: Ikigai' in my ikigai book note", or `/amend` with the same words.
4. **Usage:** Tomo reads the note, confirms that the heading exists exactly once, and drafts the block. It shows the section as it will read after the change. The user approves, Tomo delivers the instruction set to the inbox, and the user applies it in Hashi.
5. **Retention:** The next change to a filed note is one sentence and one approval.

### Secondary User Journeys

1. **Rewrite a section (amender).** The user asks to replace an outdated section. Tomo shows the current section and its replacement side by side and delivers a replacement that Hashi applies only if the section is still exactly as Tomo read it.
2. **The note or heading is not usable (amender).** The note cannot be read, the heading is missing, or its text appears twice. Tomo says which case it is, lists the note's headings where it can, and writes nothing until the user picks a valid target or aborts.
3. **The note changed before apply (applier).** The user edits the section after delivery, then applies the replacement in Hashi. Hashi refuses it and the note stays as the user left it. The user asks Tomo for a fresh amend.
4. **Interrupted delivery (amender).** A delivery fails midway or the session ends while a draft waits for approval. The next amend request offers to resume or drop it before anything else.
5. **Abort or discard (amender, applier).** The user aborts before delivery and nothing is written. After delivery, the user deletes the two inbox files in Obsidian instead of applying them.

## Feature Requirements

### Must Have Features

#### Feature 1: Asking for a change

- **User Story:** As the amender, I want to ask for a change to a filed note in plain words or with `/amend`, so that I do not have to remember a command or a format.
- **Acceptance Criteria:**
  - [ ] Given the user runs `/amend` with a description of the change, When Tomo starts, Then it enters the amend flow
  - [ ] Given the user writes, without a command, that they want to add something to or change something in a named existing note, When Tomo reads the request, Then it enters the same amend flow as `/amend`
  - [ ] Given the request does not name the note, the heading or the kind of change (add or replace), When Tomo starts, Then it asks for exactly the missing part in plain text and writes nothing
  - [ ] Given the named note lies inside the inbox folder, When Tomo starts, Then it says that inbox notes are changed through `/inbox` or `/note`, and writes nothing

#### Feature 2: Checking the note and the heading

- **User Story:** As the amender, I want Tomo to check the note and the heading before it drafts anything, so that a change never lands in the wrong place or in a note Tomo cannot see.
- **Acceptance Criteria:**
  - [ ] Given a named note, When Tomo checks it, Then it proposes a change only for a note it has read successfully through Kado in the same run
  - [ ] Given the note cannot be read, When Tomo reports it, Then it says the note may not exist or the Kado key may lack read access, never that the note does not exist, and writes nothing
  - [ ] Given the heading does not exist in the note, When Tomo reports it, Then it lists the note's headings to choose from and writes nothing
  - [ ] Given the heading text appears more than once in the note, When Tomo detects it, Then it lists each occurrence with its level and does not use that heading as a target
  - [ ] Given text that only looks like a heading, such as a line inside a code block, a comment line in the frontmatter, or a heading quoted inside a callout, When Tomo matches the requested heading, Then it counts headings exactly the way Hashi will when it applies the change
  - [ ] Given any check fails, When the run ends, Then no file has reached the inbox

#### Feature 3: Drafting and approving the change

- **User Story:** As the amender, I want to see the note as it will read after the change, so that I approve exactly what Hashi will apply.
- **Acceptance Criteria:**
  - [ ] Given an "add" request, When Tomo drafts, Then the placement is either at the end of the heading's section or directly above the heading, the end of the section when the user names none, and the draft says which
  - [ ] Given an "add" draft, When Tomo shows it, Then it shows the heading, the existing text around the new block, the new block marked as new, and the target note's path
  - [ ] Given a "replace" request, When Tomo shows the draft, Then it shows the section's current text marked as removed and the new text marked as new, and says that subsections under the heading are replaced too
  - [ ] Given a draft, When Tomo asks for approval, Then the options are Deliver, Change something and Abort, and the draft is visible with every option
  - [ ] Given the user asks for a change, When Tomo revises, Then it shows the full revised section again before asking again
  - [ ] Given the new text already appears word for word in the note, or is blank, When Tomo checks the draft, Then it says so and does not offer Deliver
  - [ ] Given the new text contains a heading at the target heading's level or above it (for an H2 target: any H1 or H2), or an unclosed code block, When Tomo checks the draft, Then it says the text would break the note's structure and does not offer Deliver
  - [ ] Given the new text contains Templater syntax, When Tomo checks the draft, Then it is never delivered in a form that Templater would run
  - [ ] Given the user writes in one language and the note is in another, When Tomo drafts, asks and replies, Then it drafts the new text in the note's language, asks every question and writes every reply in the language of the user's message, and keeps the note's headings exactly as they are (amended 2026-12-26, owner decision after the T5.2 live walks)

#### Feature 4: Delivery

- **User Story:** As the applier, I want an instruction set and its readable file in the inbox, so that I review and apply the change in Hashi like every other Tomo change.
- **Acceptance Criteria:**
  - [ ] Given an approved draft, When Tomo delivers, Then an instruction set with exactly one change to the target note, and its readable instructions file, land directly in the inbox folder, not in a subfolder
  - [ ] Given the delivered set, When it is checked against Hashi's instruction schema and by Tomo's own instruction-set check, Then both accept it
  - [ ] Given the delivered set, When it names notes Hashi may clean up after applying, Then the target note is never among them
  - [ ] Given delivery, When it runs, Then the instruction set is written before the readable file, and a failed step stops every later step
  - [ ] Given the user's approval, When Tomo delivers, Then it reads the note again first, and if the note changed since the draft, it delivers nothing and offers to draft again from the current note
  - [ ] Given a file with the same name is already in the inbox, When Tomo delivers, Then nothing is overwritten and Tomo offers to rename or abort; once part of the set has landed, it offers only to drop and names the landed file
  - [ ] Given delivery succeeded, When Tomo reports, Then it names both inbox files, the target note, the heading, and that the next step is to review and apply the set in Hashi
  - [ ] Given any run, When scripts run, Then no note text and no new text appears in script logs or error output; script output carries only paths, states and the fields the user must see to approve

#### Feature 5: Protection against overwriting a changed section

- **User Story:** As the applier, I want Hashi to refuse a replacement when the section changed after Tomo read it, so that my own edits are never lost.
- **Acceptance Criteria:**
  - [ ] Given a delivered replacement, When the section is still exactly as Tomo read it, Then Hashi replaces it
  - [ ] Given a delivered replacement, When the section changed in any way other than its line endings after Tomo read it, Then Hashi refuses the action, writes nothing to the note, and reports the target and the heading
  - [ ] Given a delivered replacement, When it is stored in the inbox, Then it does not contain a copy of the section's old text
  - [ ] Given the instruction format Tomo ships does not yet carry the fingerprint, When the user asks to replace a section, Then Tomo says replacing is not available yet, offers to add instead, and delivers no replacement (amended 2026-12-21, SDD ADR-5)
  - [ ] Given a Hashi older than the format Tomo ships, When the user applies a set, Then Hashi refuses the whole set and nothing is applied (consumer-owned: Hashi's version check, evidenced by the live walk and the release note; split from F5-AC4 on 2026-12-22)

#### Feature 6: Interruption and abort

- **User Story:** As the amender, I want a failed or aborted run to leave nothing half done, so that I never clean up after Tomo.
- **Acceptance Criteria:**
  - [ ] Given a delivery failed, When it stops, Then the draft is kept and Tomo says which step failed
  - [ ] Given a kept draft, When the user next asks for an amend, Then before anything else Tomo shows each kept draft by target note, heading and time, and offers to resume or drop it
  - [ ] Given a resume, When a step's file is already in the inbox with identical content, Then that step counts as done and nothing is written twice
  - [ ] Given a drop, When it completes, Then the draft is removed, and Tomo names any file that already landed so the user can delete it
  - [ ] Given the user chooses Abort before delivery, When Tomo handles it, Then nothing is written to the inbox or the vault and the draft is removed
  - [ ] Given a successful delivery, When it completes, Then no draft and no copy of the note's text remains in Tomo's working files

### Should Have Features

#### Feature 7: User documentation

- **User Story:** As the amender, I want to read what `/amend` can and cannot do, and how to undo it, so that I trust it with filed notes.
- **Acceptance Criteria:**
  - [ ] Given the user documentation, When a user reads it, Then it names both kinds of change, the two placements, the refusals (unreadable note, missing or duplicate heading, changed section) and how to discard a delivered set
  - [ ] Given the privacy documentation, When a user reads it, Then it says that the amend flow sends the body of a filed note outside the inbox to the model, and where that text rests until the run ends

### Could Have Features

- Editing a frontmatter property of a filed note, on the same path, with Hashi's existing check of the old value.
- `/note` offering to hand a note it just filed to the amend flow.

### Won't Have (This Phase)

- Tags, `up::` and MOC links when `/note` creates a note (#300). That is classification at creation time and needs its own spec.
- A general "note handling" skill (#301). Further kinds of change, such as replacing text with a link, join this path one by one.
- Replacing a span of text, or anchoring on a line, a block or a callout instead of a heading.
- Inserting directly below a heading line, above the section's existing text.
- Several notes or several changes in one run.
- Amending notes inside the inbox.
- Tomo writing to the target note itself; Hashi applies every change.
- Instruction sets written by hand in the conversation.

## Detailed Feature Specifications

### Feature: Protection against overwriting a changed section (Feature 5)

**Description:** Replacing a section is the only change in this spec that discards the user's text. Between Tomo reading the note and Hashi applying the change, the user may edit that section. Tomo records a fingerprint of the section as it read it. Hashi compares it with the section at the moment it applies, and refuses when they differ. The fingerprint contains no copy of the text, so no second copy of the user's text rests in the inbox (amended 2026-12-21, SDD ADR-2).

**User Flow:**
1. User asks to replace a section of a filed note.
2. System reads the note, checks the heading, and records the section's fingerprint.
3. System shows the current section as removed and the new text as new; the user approves.
4. System reads the note again; if the section changed, it delivers nothing and offers to start over.
5. User applies the set in Hashi, possibly much later.
6. Hashi compares the fingerprint with the section's current text and replaces it only on a match. Otherwise it refuses and the note stays unchanged.

**Business Rules:**
- Rule 1: The fingerprint covers exactly the text the replacement discards: everything under the heading up to the next heading of the same or higher level, subsections included.
- Rule 2: Any change to that text refuses the replacement, including whitespace a user would not notice. Line endings are not a change: a CRLF and an LF copy of the same section match. The exact definition is SDD ADR-2, agreed with Hashi.
- Rule 3: A refusal never partly applies. The note is either fully replaced as approved or not touched.
- Rule 4: Adding and replacing ship together with the instruction format that carries the fingerprint, after Hashi's release (Hashi 0.35.0; SDD ADR-3 and ADR-5).
- Rule 5: The fingerprint is part of the instruction format that Tomo and Hashi share. It is a contract change, recorded with Kokoro before it ships.

**Edge Cases:**
- The section is empty when Tomo reads it → Expected: the fingerprint of an empty section; a later edit that adds text refuses the replacement.
- The user renames the heading before applying → Expected: Hashi does not find the heading and writes nothing.
- The user applies the same set twice → Expected: the second apply refuses, because the section no longer matches the old fingerprint.
- The section is the last in the note → Expected: it ends at the end of the note; the fingerprint covers that span.

Edge cases across the features:
- The target is not a Markdown note → Expected: Tomo refuses; only `.md` notes are amendable.
- Two kept drafts target the same note → Expected: both are listed, each with its heading and time.
- The note is moved or deleted between the draft and the delivery → Expected: Tomo says it can no longer read the note and writes nothing.
- "Add above" an H1 right after the frontmatter → Expected: allowed; the block lands between the frontmatter and the H1.

## Success Metrics

### Key Performance Indicators

- **Adoption:** The owner uses the amend flow on the live vault at least once in the first month after release, and the ikigai case from #299 is walked live on `tomo-instance`.
- **Engagement:** At least 50 % of the amends in the live walk are approved in the first round, with no "Change something", counted from the transcripts.
- **Quality:**
  - 100 % of delivered sets pass Hashi's schema and Tomo's instruction-set check, in tests.
  - 0 sections overwritten after a change, across the replacement tests and the live walk.
  - 0 delivered sets that name the target note among the notes Hashi may clean up.
  - 0 files in the inbox after a failed check or an abort.
  - 0 note text or new text in script logs, proven by the privacy test.
- **Business Impact:** The #299 case is applied through Hashi in the live walk with a run-log row, so changing a filed note no longer requires hand editing.

### Tracking Requirements

MiYo has no telemetry (constitution L1), so every metric is measured by a test or by the session transcript and Hashi run log of a live run on `tomo-instance`.

| Event | Properties | Purpose |
|-------|------------|---------|
| Target check | outcome (readable, unreadable, heading missing, heading duplicate) | Quality: refusals before drafting; tests |
| Draft check | outcome (ok, already present, blank, breaks structure, Templater) | Quality: no broken content delivered; tests |
| Approval asked | round number | Engagement: rounds per amend; transcript |
| Delivery step done or failed | step name, exit status, paths | Quality: order and failure handling; tests |
| Changed before delivery | target path | Quality: re-read before delivery; tests |
| Hashi apply outcome | action kind, outcome (applied, refused, failed), target and heading | Quality: refusals of changed sections; Hashi run log on the live walk |

---

## Constraints and Assumptions

### Constraints

- Tomo writes only to the inbox. The target note changes only when the user applies the set in Hashi.
- All vault reads go through Kado. Hashi writes through Obsidian without Kado's checks, as it does for every Tomo set today (moves to any destination, MOC links, `/review` sections). The user's approval and the apply in Hashi are the write gate; the Kado read is the visibility gate, so Tomo never proposes a change to a note it could not read through Kado (Constitution L2; SDD ADR-9).
- An empty or failed Kado read cannot tell a missing note from a denied one, so messages never claim that a note does not exist.
- Constitution L2: logs and script output carry metadata only. Fields that carry note text for approval are named and justified one by one.
- The fingerprint for replacements changes the instruction format Tomo and Hashi share. It needs a new schema version, a matching Hashi release and a Kokoro record before `/amend` ships. Every Tomo instruction set moves to the new version at the same time, so the user updates Hashi first (amended 2026-12-21, SDD ADR-3).
- Cross-repo work follows the handoff protocol. The Hashi handoff for the fingerprint went out on 2026-12-21. A Kokoro handoff naming the touched channels (ADR-029 §2) went out on 2026-12-21; Kokoro's record is a merge condition.
- Runtime files hold imperatives only; rationale goes to `docs/tomo/`.
- No eval-gated file may change. If one has to, the full eval suite must be GREEN before merge.

### Assumptions

- Hashi applies "insert under a heading" to any existing note, with no tag handler involved. This is confirmed by reading Hashi's code at `8fca827`, not by a run; the live walk confirms it.
- When a change is aborted partway, Obsidian writes nothing to the note. Hashi relies on this; it is not verified on the Obsidian side.
- Hashi accepted the fingerprint check and released it in 0.35.0 (2026-12-22); the heading-rule patch is in 0.34.4.
- The owner's Kado key reads the notes the owner wants to amend.
- One amend run changes one note in one place.

## Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| A replacement overwrites a section the user changed | High | Medium | Feature 5: fingerprint checked by Hashi at apply; re-read before delivery |
| The flow reaches notes Kado would deny | High | Low | Only notes read through Kado in the same run; a test with a denied read |
| Hashi's optional cleanup trashes the target note | High | Low | The target is never among the notes named for cleanup; test; Hashi asked to limit cleanup to the inbox |
| Templater runs code from the delivered readable file | High | Low | Feature 3: Templater syntax is never delivered in a runnable form |
| The change lands under the wrong heading | Medium | Medium | Refuse duplicate heading text; match headings the way Hashi does |
| Hashi reports a block as already present when it was never inserted | Medium | Low | Refuse text already in the note or blank; Hashi asked to limit the check to the section |
| New text breaks the note's structure | Medium | Medium | Refuse headings at or above the target's level and unclosed code blocks |
| The user edits the readable file, but Hashi applies the instruction set | Medium | Medium | Changes happen in the conversation before delivery; the readable file says it is a view |
| Copies of vault text stay in Tomo's working files | Low | High | Feature 6: removed after delivery, drop and abort |
| Users run Tomo's v5 sets on a Hashi older than 0.35.0 | Medium | Medium | Hashi refuses the whole set, nothing applied; user docs and release note say to update Hashi to 0.35.0 first, pinned by a test |

## Open Questions

- [x] How exactly is the section fingerprint computed (which text, which normalisation, the empty-section case)? Decided in SDD ADR-2; agreed with Hashi in a follow-up handoff.
- [x] How does Tomo know the installed Hashi checks fingerprints? It does not need to: SDD ADR-5 makes availability a property of the format Tomo ships.
- [x] Does Hashi accept the fingerprint check? Yes: released in Hashi 0.35.0 (`_inbox/from-hashi/2026-12-22_hashi-to-tomo_wire-v5-released-0.35.0.md`).

---

## Supporting Research

### Competitive Analysis

Obsidian's own editing and plugins such as Templater or QuickAdd insert text at the cursor or at a fixed place, with no review step and no check that the note still matches what the user saw. Sync tools such as Obsidian Sync or Git resolve conflicts after the fact. This flow keeps Tomo's model instead: the change is proposed with its context, approved, and applied only if the note still matches.

### User Research

Issue #299, with the ikigai case observed on 2026-12-19, issues #300 and #301 (the owner, 2026-12-19 and 2026-12-20), and the owner decisions in this spec's README on 2026-12-21 are the user research: a separate `/amend` that also starts from plain words; adding and replacing in the first version; a fingerprint checked by Hashi for replacements only; changes only to notes read through Kado; and #300 and #301 as separate work. The four research reports (requirements and experience, Tomo code, Hashi executor, privacy and safety) are summarised in the README's Decisions Log.

### Market Data

Not applicable: Tomo is a personal tool with one owner.
