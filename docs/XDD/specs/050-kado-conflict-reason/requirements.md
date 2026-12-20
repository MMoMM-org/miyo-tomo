---
title: "Kado conflicts recognised by their reason, and /review says what to do"
status: approved
version: "1.1"
date: "2026-12-20"
---

# Product Requirements Document

> v1.1 (2026-12-20): Feature 6 (Kado version warning) moved to Won't Have by owner decision at SDD ADR-4: the client sends no MCP `initialize`, so a version check needs a new handshake. 22 criteria.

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

## Output Schema

### PRD Status Report

| Field | Value |
|-------|-------|
| specId | 050-kado-conflict-reason |
| title | Kado conflicts recognised by their reason, and /review says what to do |
| status | COMPLETE |
| sections | see below |
| clarificationsRemaining | 0 |
| acceptanceCriteria | 22 |
| openQuestions | none |

### SectionStatus

| Name | Status | Detail |
|------|--------|--------|
| Product Overview | COMPLETE | Includes the terms used |
| User Personas | COMPLETE | |
| User Journey Maps | COMPLETE | |
| Feature Requirements | COMPLETE | F1–F4 Must, F5 Should; F6 moved to Won't (v1.1) |
| Detailed Feature Specifications | COMPLETE | Feature 4 (/review) |
| Success Metrics | COMPLETE | No telemetry (local-first); evidence comes from tests and live walks |
| Constraints and Assumptions | COMPLETE | |
| Risks and Mitigations | COMPLETE | |
| Open Questions | COMPLETE | Scope and fallback settled by the owner on 2026-12-20 |
| Supporting Research | COMPLETE | Three research reports of 2026-12-20 |

---

## Product Overview

### Vision

When Kado refuses a write because of a conflict, Tomo knows exactly why, from the cause Kado names. It recovers on its own only where that helps. In `/review` it tells the user, in one sentence, what happened and what to do next.

Terms used in this PRD:

- **Conflict**: Kado refuses a write, delete or rename with the error code `CONFLICT`.
- **Cause**: since Kado 1.5.0, every conflict names one cause from a closed set:
  - **changed since read** (`modified-mismatch`): the file changed after Tomo read it.
  - **guard missing** (`modified-required`): Tomo wrote over an existing file without saying which version it read. This also happens when it creates a note on a path that is already taken.
  - **open with unsaved changes** (`editor-unsaved`): the note is open in Obsidian with unsaved edits.
  - **heading moved** (`heading-moved`): the heading a section write was aimed at is no longer there.
  - **name taken** (`already-exists`): the target path of a rename or create is occupied.
- **Unknown cause**: a conflict whose cause is missing, or is a value outside that set.
- **Recover**: Tomo re-reads the file and tries the same write once more, without asking the user.

### Problem Statement

Today Tomo works out why a write was refused by searching Kado's error message for phrases. Research on 2026-12-20, against Kado's source at 1.6.1 and Tomo `main`, found:

1. **One check has never matched.** The phrase Tomo looks for ("expectedModified" together with "mismatch") occurs in no Kado message in any version. As a result:
   - `state-promoter.py` never does its single re-read-and-retry. On a real "changed since read" it stops with a traceback and exit 1 instead of retrying, or exiting 2 when the retry also fails. The `/inbox` Pass 2 state flip depends on this.
   - `kado-write-file.py` never reports its own conflict outcome (exit 4). Every conflict looks like any other failure (exit 1).
   - The tests stay green because their fakes use invented message texts.
2. **The checks that do work depend on message wording.** `/review` tells "open with unsaved changes" apart from "changed since read" only because two phrases happen to be unchanged. Kado says message text is not a contract, and the tail of the unsaved-changes message already changed in 1.5.0.
3. **Three causes reach `/review` users as "unknown"**: guard missing, heading moved and name taken. All the options then offered include an immediate Retry, even where a retry cannot succeed (name taken) or does not help without the user acting first (open with unsaved changes). `/review discard` gives the same sentence for every cause, and `/review` write/replace and drop name no cause at all.
4. **The live-walk harness retries every conflict up to three times**, including "open with unsaved changes", where Kado says re-reading alone does not help.

### Value Proposition

- **Users of `/review`** learn what blocked the write and what to do (save or close the note, choose another name, or just retry), instead of a generic "it was edited" followed by a retry that may fail again.
- **The `/inbox` state flip** recovers from a stale read as designed, instead of crashing.
- **Maintainers** get conflict handling that keeps working when Kado rewords a message, and tests that use the payloads Kado really sends.

## User Personas

### Primary Persona: The reviewer
- **Demographics:** a Tomo user who runs `/review` on their own Obsidian vault and keeps notes open while working. Not a developer.
- **Goals:** to deliver, discard or drop a review without having to understand Kado's internals. When something blocks it, they want to know what to do in Obsidian.
- **Pain Points:** a refused write today says "the document was edited, or is open with unsaved edits", whatever the real cause, and offers a Retry that may fail the same way again.

### Secondary Personas

**The maintainer**: develops Tomo, runs the automated live walks (spec 049) and the test suite, and reads the scripts' output.
- **Goals:** conflict handling that follows Kado's documented contract, and tests that fail when it breaks.
- **Pain Points:** green tests on behaviour that never works against real Kado, and a live-walk harness that re-reads in a loop when it should stop.

The `/inbox` user is not a separate persona here. They benefit from Feature 2 (the state flip recovers) without seeing any new message (Won't Have).

## User Journey Maps

### Primary User Journey: A review delivery blocked by an open note
1. **Awareness:** the reviewer runs `/review` Pass 2 and chooses Deliver while the review document is open in Obsidian with unsaved edits.
2. **Consideration:** Tomo stops and says the document is open with unsaved changes. The user should save it (Cmd+S) or close it, or wait about two seconds for Obsidian's auto-save, then choose Retry.
3. **Adoption:** the reviewer saves and chooses Retry.
4. **Usage:** the delivery goes through. Nothing was written twice and nothing was lost.
5. **Retention:** the next time a write is blocked, the sentence again names the cause and an action that works.

### Secondary User Journeys

**Name taken**: the reviewer delivers, and a note with the target name has appeared in the meantime. Tomo says the name is taken and that retrying unchanged will fail again. It offers only the choices that make sense: Drop or Abort, not Retry.

**Stale read in `/inbox` Pass 2**: the user edits a rendered note while Pass 2 flips its state. Tomo re-reads and flips once more on its own. If that also fails, it reports the conflict as a persistent conflict, not as a crash.

**Maintainer live walk**: a walk ticks a checkbox in a note that is open with unsaved changes. The harness stops after the first refusal and reports the cause instead of re-reading three times.

## Feature Requirements

### Must Have Features

#### Feature 1: Every conflict is recognised by its cause
- **User Story:** As the maintainer, I want every part of Tomo that handles a Kado conflict to know its cause from Kado's named cause, so that handling keeps working when Kado rewords a message.
- **Acceptance Criteria:**
  - [ ] F1-AC1: Given a conflict from Kado that names one of the five causes, When any part of Tomo handles it, Then it acts on that cause; no part of Tomo reads Kado's message text to decide what a conflict is or why it happened.
  - [ ] F1-AC2: Given a conflict whose cause is missing or is a value outside the five, When Tomo handles it, Then it treats it as changed since read, and nothing else breaks.
  - [ ] F1-AC3: Given an error from Kado that is not a conflict, When Tomo handles it, Then it is never treated as a conflict, even when its message contains words such as "mismatch", "unsaved" or "CONFLICT".
  - [ ] F1-AC4: Given a conflict on a write of any kind (whole note, frontmatter, file), When the write method of Tomo's Kado client raises it, Then the caller can tell a conflict and its cause from any other failure without reading message text.
  - [ ] F1-AC5: Given a conflict and its cause, When Tomo reports a failure in any output, Then it shows only the error code and the cause name, never Kado's message text (as spec 045 already requires for `/review`).

#### Feature 2: Tomo recovers only where recovering helps
- **User Story:** As the reviewer and the maintainer, I want Tomo to re-read and retry on its own only for causes a retry can fix, so that it neither crashes on a stale read nor loops on a cause only the user can resolve.
- **Acceptance Criteria:**
  - [ ] F2-AC1: Given the `/inbox` state flip and a conflict changed since read, or an unknown cause, When the flip is refused, Then Tomo re-reads, does nothing if the state is already the target, and otherwise flips once more; if that also fails, it reports a persistent conflict (its documented exit code), never a traceback.
  - [ ] F2-AC2: Given the state flip and a conflict of any other cause, When the flip is refused, Then Tomo does not retry, and reports the conflict and its cause as a failure.
  - [ ] F2-AC3: Given the live-walk harness and a conflict changed since read, heading moved, or an unknown cause, When a write or delete is refused, Then it re-reads and retries as today, at most three attempts in all.
  - [ ] F2-AC4: Given the live-walk harness and a conflict open with unsaved changes, name taken or guard missing, When a write or delete is refused, Then it stops at once without re-reading and reports the cause.

#### Feature 3: The vault write script reports a conflict as its own outcome
- **User Story:** As the maintainer and the agents that call it, I want `kado-write-file.py` to report a conflict as its own outcome, naming the cause, so that a caller can tell "re-read and retry" from "a real failure".
- **Acceptance Criteria:**
  - [ ] F3-AC1: Given a write refused by a conflict of any cause, When `kado-write-file.py` ends, Then it ends with its documented conflict exit code (4), and its error line names the cause.
  - [ ] F3-AC2: Given a write that fails for any other reason, When the script ends, Then it ends with exit 1 as today; the no-overwrite outcome (exit 3) is unchanged.
  - [ ] F3-AC3: Given the runtime guidance that teaches agents to call the script, When an agent reads it, Then it lists every exit code the script can return, including the conflict code and what to do for it.

#### Feature 4: `/review` names the cause and offers only actions that can work
- **User Story:** As the reviewer, I want `/review` to tell me why my document could not be written and what to do, so that I can fix it in Obsidian and finish the review.
- **Acceptance Criteria:**
  - [ ] F4-AC1: Given a `/review` step that writes, discards or drops, When Kado refuses it with a conflict, Then the user is told the cause in one sentence with its action, as the table in "Detailed Feature Specifications" defines, at every step that can meet a conflict: deliver (including the set writes), discard, drop, write and replace.
  - [ ] F4-AC2: Given a conflict open with unsaved changes, When `/review` stops, Then the sentence tells the user to save (Cmd+S) or close the document, or to wait about two seconds for Obsidian's auto-save, before Retry.
  - [ ] F4-AC3: Given a conflict name taken, When `/review` stops, Then the sentence says the name is taken and that retrying unchanged fails again, and Retry is not offered.
  - [ ] F4-AC4: Given a conflict changed since read, heading moved or an unknown cause, When `/review` stops, Then the sentence says the document changed since Tomo read it, and Retry re-reads before writing again.
  - [ ] F4-AC5: Given a conflict guard missing, When `/review` stops, Then the sentence says Tomo wrote without the required check, that nothing was overwritten, and that this is a Tomo problem to report; Retry is not offered.
  - [ ] F4-AC6: Given a `/review` stage stopped by a conflict and stored by a Tomo version before this spec, When the user resumes it after the update, Then the stored outcome is still read and shown with a sentence from the table; no stored stage becomes unreadable.
  - [ ] F4-AC7: Given a `/review` step that was not refused, When it reports, Then its output is the same as before this spec.

### Should Have Features

#### Feature 5: The documentation states what Tomo needs and what to do
- **User Story:** As the reviewer, I want the docs to state the Kado version Tomo needs and what each conflict means, so that I can fix a blocked write without help.
- **Acceptance Criteria:**
  - [ ] F5-AC1: Given the user docs, When a reader looks for Tomo's requirements, Then Kado 1.5.0 or newer is stated as the minimum, and the reason is given (conflict causes).
  - [ ] F5-AC2: Given the troubleshooting and vault-compatibility pages, When a reader looks up a blocked write, Then each of the five causes is described with what the user does, including the two-second auto-save wait.
  - [ ] F5-AC3: Given the runtime guidance that teaches agents how to handle a conflict on a frontmatter write, When an agent follows it, Then the example handles the cause and not message text.

### Could Have Features

None. Feature 6 (a warning for Kado older than 1.5.0) moved to Won't Have in v1.1.

### Won't Have (This Phase)

- **Cause-specific messages in `/note`, `/inbox` Pass 1 and Pass 2, garden-auditor and moc-architect.** They keep today's generic failure reports. `synthesis-conductor.md` and `suggest-handling` are behind the eval gate, and their messages are a separate change. Backlog entry.
- **Matching Kado's message text when the cause is missing** (Kado ≤ 1.4). Owner decision, 2026-12-20.
- **The client's "not found" detection by message text** and **`review_previous.py`'s FORBIDDEN detection by message text.** They are the same pattern for other error codes. Backlog entry.
- **A warning when Kado is older than 1.5.0** (former Feature 6). Tomo's client sends no MCP `initialize`, so reading Kado's version needs a new handshake. Backlog entry. The docs state the minimum (F5-AC1).
- **Any change to Kado.**
- **A retry in `/review` without the user's choice.** `/review` keeps asking before it writes again.

## Detailed Feature Specifications

### Feature: `/review` names the cause and offers only actions that can work (Feature 4)

**Description:** every `/review` step that writes to the vault can be refused by a conflict: deliver (the document mark and the instruction-set writes), discard, drop, and the document write and replace. Each refusal ends the step and stores what happened, so that the user can resume. What the user is told depends only on the cause.

**User Flow:**
1. The user chooses Deliver, Discard, Drop, or confirms a write or replace.
2. Kado refuses the write with a conflict and a cause.
3. Tomo stops the step, writes nothing more, keeps the stage, and shows the sentence and the choices for that cause.
4. The user acts in Obsidian if the sentence says so, then picks a choice.
5. On Retry, Tomo re-reads what it is about to write and runs the step again.

**Business Rules:**

| Cause | What the user is told | Choices offered |
|---|---|---|
| open with unsaved changes | The document is open in Obsidian with unsaved changes. Save it (Cmd+S) or close it, or wait about two seconds for auto-save, then Retry. | Retry · Drop · Abort |
| changed since read, heading moved, unknown | The document changed since Tomo read it. Retry reads it again first. | Retry · Drop · Abort |
| name taken | A note with this name already exists. Retrying unchanged fails again. | Drop · Abort |
| guard missing | Tomo wrote without the required check, and nothing was overwritten. This is a Tomo problem; please report it. | Drop · Abort |

- Rule 1: the choices for a step that has no Drop today (discard, write, replace) keep that step's own choices, minus Retry where the table removes it.
- Rule 2: a sentence never quotes Kado's message.
- Rule 3: a stage stored before this spec carries an older cause name (`open-unsaved`, `changed-since-read`, `unknown`). It is read as the matching row: `open-unsaved` as open with unsaved changes, the other two as changed since read.

**Edge Cases:**
- A conflict on a frontmatter write (discard) can never be open with unsaved changes, because Kado does not produce that cause there. → The table still applies. No special case is needed.
- The same step is refused twice in a row with different causes. → Each refusal shows the sentence for its own cause.
- A conflict without a cause (an outdated Kado). → Changed since read row (F1-AC2).

## Success Metrics

### Key Performance Indicators

Tomo has no telemetry (MiYo Constitution, local-first). Success is measured in the repo and in the live walks:

- **Adoption:** every Tomo site that handles a conflict acts on its cause. Target: 0 places in `tomo/scripts` and `scripts/lib` that read Kado's message text to classify a conflict.
- **Engagement:** not applicable (no new user action).
- **Quality:**
  - The state-flip retry and the script's conflict exit code are each proven by a test that uses Kado's real payload and fails when the behaviour is removed.
  - A live walk that meets an unsaved note makes 0 re-reads after the refusal.
- **Business Impact:** fewer stalled `/review` runs. Not measured; there is no telemetry.

### Tracking Requirements

| Event | Properties | Purpose |
|-------|------------|---------|
| Conflict in a script result | error code, cause name (never message text) | The maintainer sees the cause in run reports and live-walk results |
| Live-walk conflict retry | `conflict_retries` count per action, cause | Proves no retry on open with unsaved changes (F2-AC4) |

---

## Constraints and Assumptions

### Constraints
- Kado 1.5.0 or newer: the cause is available only there (owner decision: no message-text fallback).
- Runtime prose in `tomo/dot_claude` holds imperatives only. The reasons behind each change go to `docs/tomo/<mirrored-path>.md` first (repo CLAUDE.md).
- No eval-gated file changes (`synthesis-conductor.md`, `suggestion-conductor.md`, `suggest-handling/SKILL.md`, `inbox.md`, `settings.json`). Otherwise a full eval run would be needed.
- Outputs of `/review` scripts that existing stages store must stay readable (F4-AC6).
- Privacy: audit and output fields carry code and cause names only, never message text (MiYo Constitution L2).

### Assumptions
- Kado's set of causes stays closed. A new cause is added deliberately and announced through a handoff. Kado pins the set in its own tests.
- Kado ≥ 1.5.0 never sends a conflict without a cause (verified: Kado turns such a conflict into an internal error).
- Users run a Kado new enough. Kado 1.5.0 was released before this spec.

## Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| A user on Kado ≤ 1.4 gets "changed since read" for every conflict, including unsaved changes | Medium | Low | Docs state the minimum (F5-AC1); a version warning is backlog |
| Changing the `/review` output names breaks stored stages | High | Medium | F4-AC6: old names are read as before; tests resume a stored stage |
| Prose pins in tests make the new sentences hard to change | Low | High | Change prose and pins together; pins match each sentence exactly once |
| The state flip now retries where it crashed before, and a retry hides a real problem | Low | Low | One retry only, then a reported persistent conflict (F2-AC1) |

## Open Questions

- [x] Scope: core plus `/review` (owner, 2026-12-20).
- [x] Message-text fallback for Kado ≤ 1.4: none (owner, 2026-12-20).

---

## Supporting Research

### Competitive Analysis
Not applicable. Kado is MiYo's own gateway, and its documented contract is the reference: `docs/api-reference.md` "Conflict reasons" (Kado repo), which says to branch on the cause and never on the message.

### User Research
Three research reports of 2026-12-20, in this spec's session:
- **Kado contract** (Kado HEAD `d1f8d90`):
  - Shape: `{code, reason, message, _hints}` in the tool result's text.
  - Sources of each cause: open with unsaved changes comes only from whole-note and section writes; name taken comes in practice from renames.
  - Fail-closed: no conflict without a cause from 1.5.0 on.
  - The version is readable only through the MCP `initialize` answer.
- **Tomo sites**:
  - The client's frontmatter promotion, `kado-write-file.py` exit 4 and the state-promoter retry all depend on a phrase Kado never sends.
  - `review_kado_conflict.conflict_reason` depends on two phrases.
  - The live-walk harness retries every conflict.
  - Its fake Kado is the only place that already sends a cause.
- **User-facing messages**: only `pass2.md`'s unsaved-changes branch names a cause and an action. Every other conflict reaches the user undifferentiated.

### Market Data
Not applicable.
