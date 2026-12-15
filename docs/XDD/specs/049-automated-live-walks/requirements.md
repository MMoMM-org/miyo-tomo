---
title: "Automated live walks"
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

A live check of a Tomo workflow runs from one command, with nobody at the keyboard, and ends in a report that a spec close-out quotes instead of hand-counted transcripts.

### Problem Statement

A live walk is the only check that the model follows a runtime skill with real scripts against a real Kado. Today every walk needs the owner at the keyboard for its whole length. The owner syncs the instance and starts the container. They type the command and answer each question, then edit and approve the document in Obsidian. Afterwards they count transcripts by hand for the close-out.

The evidence:

- The spec 047 walk (R1a–R6) cost $51.60 in model time. The owner sat through about 20 runs of 6–16 minutes each.
- Spec 045's walk had 19 runs. Spec 046 left "no section-fit row walked". Spec 044 walked 13 of 45 rows (32 were not walked). The close-outs record these gaps because the walks were too expensive in owner time to finish.
- After #259 (the review skill split into reference files) the owner deferred the live check: "aktuell sind die einfach zu viel arbeit".

The consequence is that the model's behaviour on real data stays unproven at merge. Close-outs carry criteria "on a prose pin alone".

### Value Proposition

The two automatic layers that exist today each miss half of a live walk:

- The script end-to-end tests run real scripts on a fake vault, with no model.
- The plugin eval runs the model against stubs and cannot answer questions.

An automated live walk runs the real model, the real scripts and a real Kado. A fixed answer list stands in for the owner's answers, and the walk runs in a throwaway copy of the test vault. The owner starts it and later reads one verdict line. A deviation from the expected dialogue is reported as a finding, not papered over.

## User Personas

### Primary Persona: The owner (maintainer of Tomo)

- **Demographics:** The single maintainer of Tomo and the MiYo components, and an expert user of Obsidian, Claude Code and Docker. Works on one macOS machine with the live private instance running alongside development.
- **Goals:** Prove that a runtime change still works end to end with the real model before closing a spec. Spend minutes, not hours, per check. Never risk the live private instance, their own Obsidian, or their login.
- **Pain Points:**
  - Every walk takes their attention for its whole length.
  - The evidence has to be counted by hand from transcripts.
  - Test runs have changed real state before (the stale `test-ide-bridge-smoke` registry entries; the 2026-04-22 test cascade that wiped installations).

### Secondary Personas

#### The development assistant (Claude in a host coding session)

- **Demographics:** The coding agent working in the Tomo repo, sandboxed. It cannot read 1Password and cannot start Obsidian inside its sandbox.
- **Goals:** Write and extend walk definitions for a spec. Prepare a run for the owner. Read a run's report and quote its verdict in a close-out.
- **Pain Points:** It cannot judge a runtime change without live evidence. Today it can only ask the owner to run the check and transcribe the results.

## User Journey Maps

### Primary User Journey: Prove a runtime change before closing a spec

1. **Awareness:** A spec changes a runtime skill or agent, and its close-out needs live evidence (e.g. #259: does the model read `reference/pass2.md` before step 6?).
2. **Consideration:** The plugin eval cannot ask questions and has no real Kado. A manual walk costs the owner an afternoon.
3. **Adoption:** A walk definition for the workflow exists, or the assistant writes one. The owner runs one command.
4. **Usage:**
   - The owner confirms the one login unlock and leaves.
   - The walk runs in a throwaway Obsidian, vault copy and instance, and answers Tomo's questions from its list.
   - It writes a report with a verdict line, one line per check, and the cost.
   - The owner or the assistant reads the verdict and quotes it in the close-out.
5. **Retention:** The next runtime change reuses the same walk. A walk that keeps passing is a cheap regression check before a merge.

### Secondary User Journeys

#### Write a walk for a new workflow (the assistant)

1. The assistant reads the runtime skill's questions and the evidence the close-out needs.
2. It writes a walk definition: the period, any seeds, the dialogue steps with expected questions and answers, and the vault actions. It adds checks for the behaviour the spec cares about.
3. The definition is checked when it is loaded. An unknown step, an answer without a question, or a vault action outside the inbox is refused before anything starts.
4. The owner runs it. A first run that aborts on an unexpected question shows the exact question, and the assistant corrects the walk.

#### Recover from an aborted or failed run (the owner)

1. The report's verdict says why the run stopped and which kind of failure it was: the walk machinery (harness), the model or API (model), or Tomo's behaviour (behaviour).
2. For a harness failure (Kado not up, login expired, timeout) the owner fixes the cause and runs again. Nothing of theirs was changed.
3. For a behaviour failure the report holds the full unexpected question or the failing check. With the keep option the throwaway vault and transcripts stay for inspection.

## Feature Requirements

### Must Have Features

#### Feature 1: A slim golden copy of the test vault

- **User Story:** As the owner, I want one prepared copy of my test vault that every walk starts from, so that walks are reproducible and cannot leak secrets or touch my test vault.
- **Acceptance Criteria:**
  - [ ] F1-AC1: Given the test vault, When the owner creates the golden copy, Then it holds the notes and the vault settings Tomo needs. It also holds the four plugins Kado, Hashi, Templater and Linter, and no other community plugin.
  - [ ] F1-AC2: Given the test vault holds embedding caches, audit logs, archives, the trash and zip files, When the golden copy is made, Then none of them are in it.
  - [ ] F1-AC3: Given the test vault holds review documents and instruction sets in its inbox, When the golden copy is made, Then none of them are in it.
  - [ ] F1-AC4: Given the test vault holds a Kado access key and a Hashi bridge token, When the golden copy is made, Then it holds no working Kado key and no Hashi bridge token. Hashi's settings have the bridge off and no instance chosen.
  - [ ] F1-AC5: Given the test vault's daily notes end on 2026-09-12 on purpose, When the golden copy is made, Then that gap is still there.
  - [ ] F1-AC6: Given the golden copy exists, When any other user on the machine tries to read it, Then they cannot. The golden copy is readable by the owner only, and it lives outside the repo.
  - [ ] F1-AC7: Given a golden copy exists, When a walk runs, Then the golden copy is only read. It is unchanged afterwards.

#### Feature 2: An isolated run environment

- **User Story:** As the owner, I want every walk to run in its own throwaway Obsidian, vault, Kado, instance and container, so that a walk can never change my test vault, my instances, my Obsidian or my login.
- **Acceptance Criteria:**
  - [ ] F2-AC1: Given a walk starts, When its environment is prepared, Then the vault is a fresh copy of the golden copy in a temporary place. That copy has its own Kado on a port that is not 23026, 23027 or 23030, listening on the local machine only.
  - [ ] F2-AC2: Given a walk starts, When its Kado is prepared, Then it gets a new access key for this run only. The owner's Kado on 23026 and 23027 refuses that key. A refused connection also counts as refused.
  - [ ] F2-AC3: Given a walk starts, When its Tomo instance is created, Then the instance has a name unique to the run that no registered instance has. It is not added to the owner's instance registry, and it carries the test vault's review setup.
  - [ ] F2-AC4: Given a walk starts, When its container starts, Then the container runs the existing Tomo image as it is. No image is built or retagged, and no other host process starts besides Obsidian and the container tools.
  - [ ] F2-AC5: Given a walk has ended, whether it passed, failed or aborted, keep option included, When the owner's instance registry, development instance, development home and test vault are compared with before the run, Then they are unchanged.
  - [ ] F2-AC6: Given a walk has ended without the keep option, When it tears down, Then its container, Obsidian and temporary folders are gone. Teardown touches only what this run created.
  - [ ] F2-AC7: Given the owner's live private instance is running, When a walk runs, Then the live instance's container, home and login are untouched.

#### Feature 3: A login that is not the owner's copied session

- **User Story:** As the owner, I want walks to use a dedicated long-lived Claude token, so that a walk can never log out my own sessions.
- **Acceptance Criteria:**
  - [ ] F3-AC1: Given the owner has stored a long-lived Claude token in 1Password and named it in the walk's token reference file, When a walk starts, Then the token is unlocked once at the start. It reaches the model's sessions only through the environment, never as a visible command argument.
  - [ ] F3-AC2: Given a walk runs with the dedicated token, When its throwaway home is inspected, Then it holds no copy of the owner's Claude credentials.
  - [ ] F3-AC3: Given no token reference file exists, When a walk starts, Then it falls back to a copy of the owner's credentials. It does so only if the copied login stays valid longer than the walk's maximum duration; otherwise it stops before the first turn and names the reason.
  - [ ] F3-AC4: Given a walk ended, keep option included, When its throwaway home is inspected, Then no credentials file remains in it.

#### Feature 4: Walk definitions with a scripted dialogue

- **User Story:** As the assistant, I want to describe a walk as a file with its period, seed data, dialogue and vault actions, so that a walk is repeatable and reviewable like code.
- **Acceptance Criteria:**
  - [ ] F4-AC1: Given a walk definition, When it is loaded, Then it states the period it reviews, its seed data, an ordered list of steps, the line that marks a finished run, and its limits.
  - [ ] F4-AC2: Given a step expects a question with numbered options, When Tomo asks it, Then the walk answers with the option whose label matches. Option numbers that differ between runs do not break the walk.
  - [ ] F4-AC3: Given a step expects a question without numbered options, When Tomo asks it, Then the walk sends the free-text answer the step gives.
  - [ ] F4-AC4: Given Tomo asks a question the current step does not expect, When the turn ends, Then the run aborts as a behaviour finding, and the report holds the full question text.
  - [ ] F4-AC5: Given a turn ends with no question and without the finished-run line, When the walk expects a question or the end, Then the run aborts as a behaviour finding.
  - [ ] F4-AC6: Given a step ticks the review document, When it runs, Then it finds the document from Tomo's own output. It ticks the approval line, at least one section box and at least one item in that section, which is what Tomo accepts as approved with something to deliver.
  - [ ] F4-AC7: Given a vault action conflicts with an edit made since it read the note, When it writes, Then it reads the note again and retries. Kado's rate limit is waited out.
  - [ ] F4-AC8: Given a walk definition holds a vault action outside the inbox, an unknown step kind, or an answer with nothing to answer, When it is loaded, Then the walk is refused before anything starts.
  - [ ] F4-AC9: Given a walk definition holds seed data, When the run is prepared, Then the seeds are written into the run's vault copy before Obsidian starts. Seeds never reach the golden copy.

#### Feature 5: Limits and abort reasons

- **User Story:** As the owner, I want every run to stop on its own within known bounds and say why it stopped, so that a stuck run never costs unbounded time or money.
- **Acceptance Criteria:**
  - [ ] F5-AC1: Given a walk's limits for turns, cost and time per turn, When a limit is reached, Then the run stops and is reported as aborted, naming the limit and its value.
  - [ ] F5-AC2: Given a turn exceeds its time limit, When the run stops it, Then the model process inside the container has ended too.
  - [ ] F5-AC3: Given Kado does not answer in time, the login fails, the container cannot start, or the image is missing, When the run stops, Then it is reported as an abort of the harness kind.
  - [ ] F5-AC4: Given the model's service returns an error, When the run stops, Then it is reported as an abort of the model kind.
  - [ ] F5-AC5: Given a turn ends while an agent it started has not reported back, When the turn is evaluated, Then the run is reported as an abort of the harness kind, not graded as a failure.
  - [ ] F5-AC6: Given a run aborts at any point, When it stops, Then the report and the traces up to that point are written.

#### Feature 6: Checks over the run

- **User Story:** As the assistant, I want to state the behaviour a walk must show as checks over the session trace and the vault, using the format the plugin eval already uses, so that the existing eval checks carry over and a close-out cites checks instead of counts.
- **Acceptance Criteria:**
  - [ ] F6-AC1: Given a check written in the eval case format, When it is graded against a recorded trace, Then it gives the same result as the repo's existing offline grader. That grader mirrors the plugin eval.
  - [ ] F6-AC2: Given a check names one turn, When it is graded, Then only that turn's trace is used. Given it names no turn, Then a "must not contain" check passes only if every turn passes, and a "must contain" check passes if any turn matches.
  - [ ] F6-AC3: Given a walk's trace shows no subagent event at all, When the walk's checks are graded, Then a canary check fails. A trace blind to subagents cannot pass "must not contain" checks hollowly.
  - [ ] F6-AC4: Given a walk delivered an instruction set, When the vault checks run, Then they confirm the set and its readable file exist in the inbox and the set is valid against Tomo's instruction schemas.
  - [ ] F6-AC5: Given vault checks of the kinds file exists, file absent and file matches, When they run after the walk, Then they read the walk's vault copy as it is at the end.

#### Feature 7: The report

- **User Story:** As the owner, I want one report per run with a verdict line, one line per check and the cost, so that I can judge a run in a minute and a close-out can quote it.
- **Acceptance Criteria:**
  - [ ] F7-AC1: Given a run ended, When its report is written, Then its first line is the verdict: passed, failed, or aborted with its kind (harness, model or behaviour), followed by the walk's name.
  - [ ] F7-AC2: Given a run ended, When its report is written, Then it lists every check with pass or fail. It gives the cost of each turn and of the whole session, the duration, and the Tomo, Kado and Hashi versions.
  - [ ] F7-AC3: Given a run ended, When its results are stored, Then they sit in a new folder per run inside an area the repository ignores, next to the traces, the session transcripts and the list of changed vault files. No earlier result is deleted.
  - [ ] F7-AC4: Given a run's results, When they are checked for secrets before the run ends, Then a Kado key, a Hashi token or a Claude token found anywhere fails the run, with the finding named. Nothing is silently rewritten. No credentials file, instance access file or plugin settings file is ever stored with the results.
  - [ ] F7-AC5: Given a run ended, When the command exits, Then the exit status separates passed, failed or aborted, and wrong arguments or a machine that cannot run walks.

#### Feature 8: Guards against damage

- **User Story:** As the owner, I want the walk command to refuse anything that could reach my real data, so that running it is safe even though it runs outside the sandbox.
- **Acceptance Criteria:**
  - [ ] F8-AC1: Given the walk removes a folder, When the folder is not one of this run's own throwaway folders in the system temporary area, Then the removal is refused. This covers the home folder, the repo, the golden copy and a symbolic link leading out.
  - [ ] F8-AC2: Given the walk command is started from the test suite, from a Node test run, or in continuous integration, When it would start a real run, Then it refuses.
  - [ ] F8-AC3: Given the repository does not ignore the results area, When a run would start, Then it refuses before anything starts.
  - [ ] F8-AC4: Given the run's instance points at any Kado other than the run's own, When the check before the first turn runs, Then the run stops before the first turn.

#### Feature 9: The first walk, a cold weekly review

- **User Story:** As the owner, I want a first walk that runs a weekly `/review` from a fresh session through approval to delivery, so that #259's open live check is closed and the harness proves itself on a real workflow.
- **Acceptance Criteria:**
  - [ ] F9-AC1: Given the golden copy and the period 2026-W36, When the walk `review-weekly-cold` runs, Then Pass 1 writes the review document. The walk approves it, and Pass 2 delivers an instruction set into the inbox.
  - [ ] F9-AC2: Given the walk ran, When its checks are graded, Then they show five things:
    - the model read `reference/pass2.md` before its first Pass 2 step;
    - the main session read no stage file;
    - every agent call named its agent type;
    - every agent call ran in the foreground;
    - the delivered instruction set is valid.
  - [ ] F9-AC3: Given the walk ran, When its report is written, Then the cost of Pass 1 and of Pass 2 is reported but not graded.

#### Feature 10: The harness is testable without a model

- **User Story:** As the assistant, I want every part of the walk machinery covered by tests that need no model, no Obsidian and no container, so that a change to the harness is checked in the normal test suite at no cost.
- **Acceptance Criteria:**
  - [ ] F10-AC1: Given the normal test suite runs, When it covers the walk machinery, Then it covers loading definitions, matching questions, running steps, the limits, every guard, the checks and the vault actions. Each runs against fakes.
  - [ ] F10-AC2: Given a guard of Feature 8 or a secret check of F7-AC4, When its test runs with the guard or check removed, Then the test fails.

### Should Have Features

#### Feature 11: Keep a run for inspection

- **User Story:** As the owner, I want to keep a run's throwaway vault, instance and transcripts after it ends, so that I can look into a failure in Obsidian myself.
- **Acceptance Criteria:**
  - [ ] F11-AC1: Given the keep option, When a run ends, Then the container is stopped and Obsidian is closed. The vault copy, instance and home stay, and their paths are printed.
  - [ ] F11-AC2: Given a kept run, When the owner deletes its folders, Then nothing of the owner's state depends on them.

### Could Have Features

#### Feature 12: Repeat a walk

- **User Story:** As the owner, I want to run the same walk several times in one command, so that I can tell a regression from the model's variance.
- **Acceptance Criteria:**
  - [ ] F12-AC1: Given a repeat count N, When the command runs, Then it runs the walk N times in sequence, each with a fresh environment. A summary line gives how many runs passed, failed and aborted.

### Won't Have (This Phase)

- **Hashi applying the instruction set.** A walk ends at Tomo's delivery. A Hashi apply step comes when a walk needs it.
- **A simulated user** answering unexpected questions with a second model.
- **Scheduled runs** and **a merge gate**. Walks run on request, and their cost and verdict never gate a merge.
- **Walks for `/inbox` and the spec 036 path that relies on the daily gap.** They come after the first walk.
- **A heavier seeded review walk** (e.g. 2026-W50 with several digest units).
- **Grading cost against a KPI.** Cost is reported; the owner compares it.
- **Re-seeding the test vault from the private vault.**

## Detailed Feature Specifications

### Feature: Walk definitions with a scripted dialogue (Feature 4)

**Description:** A walk definition is a file in the repo. It describes one run: which period Tomo works on, which extra notes exist at the start, what is sent and answered in which order, what is changed in the vault in between, when the run counts as finished, and its limits. The walk command plays the steps against Tomo one turn at a time. Each turn ends when Tomo waits for the user. The walk compares Tomo's question with the step's expectation, answers, and moves on.

**User Flow:**

1. The owner runs the walk command with the walk's name.
2. The system loads the definition and refuses it if it is invalid.
3. The system prepares the environment and writes the seeds into the vault copy.
4. The system sends the first step's text as a new session.
5. Tomo works, then asks a question or finishes.
6. The system matches the question against the next step and sends the answer, or performs the vault actions that come first. It repeats until the finished-run line, an abort or a limit.
7. The system grades the checks, writes the report, scans for secrets, tears the environment down, and exits with the verdict.

**Business Rules:**

- Rule 1: A question is matched on Tomo's final question line only. The free text before it does not count, so a rewording of Tomo's explanation does not break a walk.
- Rule 2: An answer to an option question names the option by its label. The walk sends that option's current number.
- Rule 3: Vault actions write only into the inbox. That is the only place the run's Kado key may write, and it matches what the owner does in Obsidian during a review.
- Rule 4: The period is always given explicitly. "Today" never decides what a walk reviews.
- Rule 5: Seeds are dated inside the walk's period and exist only in the run's copy.
- Rule 6: A finished run requires the finished-run line. Running out of steps without it is an abort.

**Edge Cases:**

- Tomo asks about an earlier open review first → Expected: the walk aborts with that question (behaviour). The golden copy carries no review documents, so this happens only if a walk seeds one.
- Tomo's question has the expected label but at a different number → Expected: the walk answers with the current number.
- The review document is open in Obsidian's editor while the walk ticks it → Expected: the conflict is detected, the note is read again, and the write retried.
- Kado's rate limit is hit by a burst of vault actions → Expected: the walk waits and retries.
- A turn ends while an agent is still running in the background → Expected: abort of the harness kind (F5-AC5).
- The approval tick leaves no item ticked → Expected: refused when the definition is loaded. A tick step must name at least one item.

## Success Metrics

### Key Performance Indicators

- **Adoption:** Every spec closed after this one that changes a runtime skill, agent or command quotes at least one walk verdict in its close-out.
- **Engagement:** The owner's time per live check drops from the full walk length (6–16 minutes per run, about 20 runs for spec 047) to starting the command and reading the report, under 2 minutes of attention per run.
- **Quality:**
  - Three consecutive runs of `review-weekly-cold` on an unchanged tree all end PASS.
  - No run ever changes the owner's state, measured by F2-AC5 on every run.
- **Business Impact:** The live evidence that was missing at merge is supplied. #259's open questions are answered: the `reference/pass2.md` read, and the Pass 1 cost against the $0.50 guidance.

### Tracking Requirements

| Event | Properties | Purpose |
|-------|------------|---------|
| Run finished | walk name, verdict and abort kind, duration, turn count | Pass rate per walk; distinguishes harness trouble from Tomo regressions |
| Check graded | check name, turn, pass/fail | Which behaviour regresses; the evidence a close-out quotes |
| Turn finished | turn number, cost, duration, whether an agent was still running | Cost and duration trends; the limits' calibration |
| Owner state compared | hash match per protected item | Proves F2-AC5 on every run |
| Close-out cites walk | spec id, walk verdict line, results path | The adoption KPI (counted from close-out documents) |

All events are lines in the run's report. Nothing is sent anywhere.

---

## Constraints and Assumptions

### Constraints

- macOS host only. The run needs Obsidian, Docker and Node, like the docs-pictures command it builds on.
- Real runs run outside Claude Code's sandbox, because Obsidian cannot start inside it.
- Real runs that unlock the Claude token from 1Password are started by the owner in a terminal. The assistant may not call the 1Password CLI. The assistant prepares the run and reads the report.
- Every run costs model time. Walks run on request only and never gate a merge, in the spirit of the project's performance-test rule.
- The live private instance must never be read, written or stopped.
- The constitution's privacy rules apply. Results stay local and ignored by the repository. Close-outs and PRs quote only the verdict line and the results path. The owner decided on 2026-12-15 that the "metadata only" rule for traces does not cover these developer-harness results, which hold invented test data, as with the eval traces.

### Assumptions

- `claude -p` with a resumed session behaves like the interactive session the skills are written for. The Phase 0 spike on 2026-12-15 confirmed this for a weekly review's Pass 1: agents ran in the foreground, the command resolved, and subagent events appeared in the trace.
- A long-lived Claude token passed through the environment works in the Tomo container. Kouzou's PR reviewer uses this pattern with `claude -p`; the Tomo image is not yet verified.
- Kado accepts an access key written into a copied vault's settings before Obsidian starts. The code shows this, but it has not been run live.
- The test vault stays the source of the golden copy, and its deliberate daily gap stays.
- The Tomo image already exists on the machine. A walk does not build it.

## Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| An agent runs in the background on a heavier week and its report is lost when the turn ends | High | Medium | Detect it and abort as a harness kind (F5-AC5); a heavier walk is parked until then |
| The model's variance makes one run fail without a regression | Medium | Medium | The verdict separates abort kinds; three-run stability is the quality KPI; repeat runs are a Could (F12) |
| A walk reaches the owner's real data | High | Low | Feature 2 and Feature 8 guards, each with a test that fails without it (F10-AC2); owner state compared by hash every run |
| Templater or Linter in the vault copy rewrites a file Tomo or the walk writes | Medium | Medium | They stay on purpose, because they caused real conflicts before and a walk should show them. Conflicts are retried (F4-AC7), and remaining interference shows as a behaviour finding |
| The dedicated token expires mid-series | Low | Low | The login check before the first turn; a harness abort names it |
| Secrets end up in results through the model reading access files with full permissions | Medium | Low | A per-run key; secret scan fails the run (F7-AC4) |

## Open Questions

- [ ] Does the Tomo container accept the long-lived token through the environment with no credentials file? Phase 1 verifies this; F3-AC3 is the fallback.
- [ ] Which 1Password item holds the walk's token: Kouzou's reviewer token or a separate one? The owner decides when creating the token reference file; the requirements hold either way.

---

## Supporting Research

### Competitive Analysis

There is no product to compare. The two internal alternatives are the current layers:

- **Script end-to-end tests:** no model, a fake vault, automatic.
- **Plugin eval:** a real model, stub scripts, no questions possible, automatic, with a cost.

The manual live walk is the third. The automated walk takes the eval's checking format and the docs-pictures command's throwaway Obsidian. It takes the plain-text question style the runtime skills already use, which is what makes the answers scriptable.

### User Research

The research comes from the owner's own walks and three investigations.

The walk records:

- Spec 047's live walk: 20 runs, $51.60, 6–16 minutes per Pass 1 turn.
- Spec 045: 19 runs.
- Spec 046 and spec 044: their unwalked rows.
- The owner's statement after #259.

The Phase 0 spike (2026-12-15): a weekly review Pass 1 through `claude -p` in two turns, $0.34. All five spike questions came back positive. See `docs/XDD/ideas/2026-12-15-automated-live-walks.md`.

The research team (technical, security, integration) established the facts below; each is recorded in the spec README's decisions:

- The installer copies the host's Claude login.
- The golden copy would carry two secrets and 692 MB of embedding caches.
- The test vault's Kado runs on 23027, the same as the bridge default, and Hashi's bridge is on 23030.
- The review setup lives in the instance.
- The launcher can rebuild the shared image and starts a notify bridge.

### Market Data

Not applicable: an internal developer tool for a single maintainer.
