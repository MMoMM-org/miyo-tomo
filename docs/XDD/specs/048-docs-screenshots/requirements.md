---
title: "Docs screenshots from a demo vault, taken on command"
status: approved
version: "1.0.2"
date: "2026-12-09"
---

# Product Requirements Document

> v1.0.1 (2026-12-09): picture count corrected from five to six (the instruction set yields the note picture and the Hashi preview), found in SDD validation. No criterion changed in substance.
>
> v1.0.2: F3-AC3 names a fixed viewport width, because the picture is its region and is narrower than the viewport.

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

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| specId | string | Yes | Spec identifier (NNN-name format) |
| title | string | Yes | Feature title |
| status | enum: `DRAFT`, `IN_REVIEW`, `COMPLETE` | Yes | Document readiness |
| sections | SectionStatus[] | Yes | Status of each PRD section |
| clarificationsRemaining | number | Yes | Count of `[NEEDS CLARIFICATION]` markers |
| acceptanceCriteria | number | Yes | Total testable acceptance criteria defined |
| openQuestions | string[] | No | Unresolved items requiring stakeholder input |

### SectionStatus

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| name | string | Yes | Section name |
| status | enum: `COMPLETE`, `NEEDS_CLARIFICATION`, `IN_PROGRESS` | Yes | Current state |
| detail | string | No | What clarification is needed or what's in progress |

---

## Product Overview

### Vision

Every Tomo workflow page shows the document the reader will actually see, in pictures that anyone can retake with one command, without a private vault ever entering the public repo.

### Problem Statement

Tomo's user docs (`docs/`, 9 workflow and reference pages after issue #41 steps 1–10) contain no picture at all. A reader learning `/inbox` or `/review` reads about a suggestions document, an instruction set or a review document without ever seeing one, although those documents are the whole user interface of Tomo's proposals.

Taking the pictures by hand is blocked:

- The only test vault is a copy of the owner's private vault. Its notes, names and templates must not appear in the public repository.
- Hand-taken pictures go stale silently. The document formats changed in at least four specs in the last two months (044 to 047, issue #277); nothing would tell anyone that a picture no longer matches.
- Faking documents by hand produces something that only looks like Tomo's output; it can drift from the real format from day one.

Without a fix, step 7 of the docs plan (`docs/XDD/ideas/2026-11-01-docs-ia-plan.md`) stays open and the docs keep describing a UI the reader cannot see.

### Value Proposition

- **Real format, invented content:** the pictures show documents produced by Tomo's own renderers, so they look exactly like a real run, but every note, name and path in them is invented.
- **One command to retake:** the owner retakes all pictures, or some of them, on the Mac in one command, without touching their own Obsidian, profile or vaults.
- **Stale pictures are noticed:** when a document format changes, the test suite says which pictures need retaking, in the same pull request that changed the format.

## User Personas

### Primary Persona: Owner and maintainer

- **Demographics:** the single maintainer of the Tomo repo; expert in Tomo, Obsidian, Python and the MiYo tooling; works on a macOS host with Obsidian installed.
- **Goals:** pictures in the docs that match the current release, retaken in minutes when a format changes, with no risk to the private vault or to their running Obsidian.
- **Pain Points:** no shareable vault; hand-taken screenshots need cropping, theme switching and a privacy check every time; nothing flags a stale picture.

### Secondary Personas

#### Docs reader (Tomo user)

- **Demographics:** an Obsidian user installing or learning Tomo; comfortable with Obsidian, not necessarily with Python or Claude Code.
- **Goals:** recognise the document Tomo puts in the inbox and know where to tick, edit and approve.
- **Pain Points:** text-only descriptions of a checkbox document; no way to know what "the suggestions document" looks like before the first run.

#### Contributor changing a document format

- **Demographics:** whoever changes a renderer (today the owner, or Claude Code sessions working for the owner); runs the test suite in the container or on the host, without Obsidian.
- **Goals:** know immediately when their change makes a docs picture wrong.
- **Pain Points:** pictures are binary files nobody reviews in a format change.

## User Journey Maps

### Primary User Journey: Retake the pictures

1. **Awareness:** a test fails after a format change and names the affected pictures, or the owner wants a new picture.
2. **Consideration:** retake now, or merge the format change first and retake in a follow-up.
3. **Adoption:** the owner runs one documented command on the Mac host.
4. **Usage:** a separate Obsidian opens on a throwaway demo vault, takes the registered pictures and closes; the pictures land in `docs/images/`; the owner looks at the changed images and commits them.
5. **Retention:** the command is the only way pictures are made, so every later change goes the same way.

### Secondary User Journeys

#### Read a workflow page

1. The reader opens a workflow page such as `docs/workflows/review.md`.
2. The page shows the document at the point where the text explains it, with alt text that says what the picture shows.
3. The reader recognises the document in their own inbox later.

#### A format change is caught

1. A contributor changes a renderer; the test suite runs without Obsidian.
2. The drift check fails and names the demo document whose output changed and the pictures built from it.
3. The contributor updates the checked-in state of the demo documents (one documented command) and either retakes the pictures or leaves a note for the owner to retake them on the Mac.

#### Something goes wrong during a retake

1. A picture cannot be taken (Obsidian missing, a document did not open, Hashi could not be installed).
2. The command names the failed picture and why, leaves the existing image file as it was, takes the others, and ends with a failure status.
3. Interrupted with Ctrl-C, the command closes the separate Obsidian and removes its temporary files.

## Feature Requirements

### Must Have Features

#### Feature 1: Demo vault with invented content

- **User Story:** As the owner, I want a vault built from invented content so that pictures of it can be published without exposing my private vault.
- **Acceptance Criteria:**
  - [ ] F1-AC1: Given the demo content checked into the repo, When the demo vault is built, Then it holds an inbox, a handful of notes on invented topics, one finished week of daily notes, the weekly note template, at least one MOC, and every note any demo document links to or acts on
  - [ ] F1-AC2: Given the demo vault, When it is built, Then it is created fresh in a temporary place outside the repo and the owner's vaults, and nothing in it is edited by hand
  - [ ] F1-AC3: Given the demo vault, When it is opened in Obsidian, Then Tomo's `miyo-tomo-doc` style is active, so the documents look as they do in a user's vault that follows `docs/vault-compatibility.md`
  - [ ] F1-AC4: Given the demo content and every document built from it, When the test suite runs, Then no file contains the user name of the machine running the tests, and every absolute path in them uses one fixed placeholder home (`/Users/you`)

#### Feature 2: Demo documents in Tomo's real format

- **User Story:** As the owner, I want the demo documents produced by Tomo's own renderers so that the pictures show exactly what a real run produces.
- **Acceptance Criteria:**
  - [ ] F2-AC1: Given the demo content, When the demo documents are built, Then the demo vault's inbox holds a Pass 1 suggestions document, a Pass 2 instruction set (readable `.md` and `.json`), an English weekly review document, a garden-audit report and a MOC proposal
  - [ ] F2-AC2: Given the documents are built, When any of them is produced, Then it comes from the same rendering code a real Tomo run uses; no document text is written by hand or by an LLM
  - [ ] F2-AC3: Given the documents are built, When they are produced, Then no Kado server, no Tomo instance and no network is needed
  - [ ] F2-AC4: Given the review document, When it is built, Then it shows at least one item of each kind the review page explains: Done, Open, a recurring theme, and a carried item with a mark such as `still open (previous review)`
  - [ ] F2-AC5: Given the instruction set, When it is built, Then every item ticked in the demo suggestions document reaches it; none is dropped because a note it refers to is missing from the demo vault

#### Feature 3: Pictures on command

- **User Story:** As the owner, I want one command that takes the registered pictures so that retaking them costs minutes, not an afternoon.
- **Acceptance Criteria:**
  - [ ] F3-AC1: Given a macOS host with Obsidian installed, When the owner runs the command, Then it builds the demo vault and documents and writes every registered picture to `docs/images/<page>-<subject>.png`
  - [ ] F3-AC2: Given the owner's Obsidian is running with their own vaults, When the command runs, Then a separate Obsidian with its own temporary profile opens only the demo vault; the owner's profile, vault list, settings and vaults are not read or written, and their running Obsidian keeps running
  - [ ] F3-AC3: Given any picture, When it is taken, Then it uses the light theme, a fixed viewport width, and shows no text cursor, tooltip, notice or status bar
  - [ ] F3-AC4: Given the command names some pictures, When it runs, Then only those pictures are taken and the other image files stay unchanged
  - [ ] F3-AC5: Given one picture fails, When the command runs, Then that picture is named with its reason, its existing image file stays unchanged, the remaining pictures are taken, and the command ends with a failure status
  - [ ] F3-AC6: Given the command is interrupted or fails, When it stops, Then the separate Obsidian is closed and its temporary profile and vault are removed
  - [ ] F3-AC7: Given a machine that is not a macOS host or has no Obsidian (such as the Tomo container or CI), When the command runs, Then it stops at once with a message saying what is missing, and changes no file

#### Feature 4: The Hashi preview picture

- **User Story:** As the owner, I want a picture of Tomo Hashi's preview of the demo instruction set so that the docs show the step where the user applies Tomo's proposals.
- **Acceptance Criteria:**
  - [ ] F4-AC1: Given the command takes the Hashi picture, When it prepares the demo vault, Then Tomo Hashi is installed into the demo vault from the `miyo-tomo-hashi` GitHub repository, and the command names the Hashi version it used
  - [ ] F4-AC2: Given the demo instruction set is open, When the picture is taken, Then Hashi's preview lists its actions and no action is executed: no note in the demo vault changes
  - [ ] F4-AC3: Given the demo vault, When Hashi loads, Then it starts no connection to Docker, a Tomo container or the IDE bridge
  - [ ] F4-AC4: Given Hashi cannot be downloaded or installed, When the command runs, Then the Hashi picture fails as in F3-AC5 and every other picture is still taken

#### Feature 5: Stale pictures are noticed

- **User Story:** As a contributor, I want the test suite to tell me when my change alters a document shown in the docs so that no picture silently goes stale.
- **Acceptance Criteria:**
  - [ ] F5-AC1: Given the checked-in state of the demo documents, When the test suite runs and a renderer now produces a different document, Then a test fails, names the changed document and the pictures built from it, and names the command that refreshes the checked-in state
  - [ ] F5-AC2: Given nothing in the rendering changed, When the test suite runs twice, on different days, Then it passes both times: values that change between runs, such as timestamps, do not fail it
  - [ ] F5-AC3: Given the test suite runs in the container or CI, When the drift check runs, Then it needs no Obsidian, no Kado and no network
  - [ ] F5-AC4: Given the registered pictures, When the test suite runs, Then every registered picture names a demo document it shows (or Hashi's preview of one) and the docs page it belongs to, and every picture file in `docs/images/` is registered

#### Feature 6: The pictures in the docs

- **User Story:** As a docs reader, I want each picture at the place where the text explains the document so that I recognise it in my own inbox.
- **Acceptance Criteria:**
  - [ ] F6-AC1: Given the six pictures exist, When the docs are read, Then each appears on its page (`workflows/inbox.md` for suggestions, instruction set and Hashi preview, `workflows/review.md`, `workflows/garden-audit.md`, `workflows/moc-propose.md`) next to the text that explains that document
  - [ ] F6-AC2: Given any picture in the docs, When it is shown, Then it has written alt text that says what the picture shows, not just its file name
  - [ ] F6-AC3: Given a maintainer wants to retake the pictures, When they look for how, Then one maintainer page names the command, its prerequisites, how to take some pictures only, and how to refresh the checked-in demo documents

### Should Have Features

#### Feature 7: Inspect the demo vault

- **User Story:** As the owner, I want to keep the demo vault open after a run so that I can check a picture's source by hand.
- **Acceptance Criteria:**
  - [ ] F7-AC1: Given the owner asks to keep the demo vault, When the command ends, Then the demo vault stays on disk, its path is printed, and only the temporary profile is removed

### Could Have Features

- More pictures later through the same registry, such as the `/note` template-process file or a second review kind; each is a new registry entry, not a new feature.

### Won't Have (This Phase)

- Terminal pictures (the `/review setup` table, the Pass 2 preview, the `/note` draft pane). Session output goes into the docs as text blocks.
- Running on Linux, Windows, in the Tomo container or in CI.
- Comparing picture pixels. Drift is detected on the documents, not the images.
- A German review picture, or a monthly or quarterly review picture.
- A live Kado server, a Tomo instance, or any LLM call.
- Changes to Tomo Hashi.

## Detailed Feature Specifications

### Feature: Pictures on command (Feature 3)

**Description:** The command builds a fresh demo vault with the demo documents, prepares a separate Obsidian that knows only that vault, opens each registered document (or Hashi's preview of the instruction set), normalises the view, captures the region that shows the document, and writes it to `docs/images/`. It closes the separate Obsidian and removes its temporary files when it ends, fails or is interrupted.

**User Flow:**
1. Owner runs the command on the Mac host, optionally naming some pictures.
2. System checks it is on a macOS host with Obsidian, builds the demo vault and documents, and opens the separate Obsidian.
3. System takes each picture and reports one line per picture: written, or failed with the reason.
4. Owner reviews the changed images and commits them with the change that caused them.

**Business Rules:**
- Rule 1: Only registered pictures are taken; each registration names its file, its docs page and the document it shows.
- Rule 2: A picture file is replaced only by a complete new picture; a failed picture never leaves a partial or empty file.
- Rule 3: The command never starts Obsidian in a way that reaches the owner's own Obsidian, profile or vaults.
- Rule 4: Nothing in the demo vault is executed by Hashi; the Hashi picture shows its preview only.
- Rule 5: The command writes nowhere in the repo except `docs/images/`.

**Edge Cases:**
- The owner's Obsidian is open → Expected: it keeps running; the separate Obsidian runs beside it (F3-AC2).
- A document does not open in time → Expected: that picture fails with a timeout reason (F3-AC5).
- A document is taller than the window → Expected: the picture shows the whole document up to a fixed maximum height; beyond it, the top part.
- The installed Obsidian is older than the demo vault needs → Expected: the command stops before any picture with the version it found and the one it needs.
- A picture name given on the command line does not exist → Expected: the command stops before any picture and lists the registered names.
- Ctrl-C during a picture → Expected: no partial image file; Obsidian closed; temporary files removed (F3-AC6).

## Success Metrics

### Key Performance Indicators

- **Adoption:** all 6 first-batch pictures are in the docs (F6-AC1) when the spec closes; from then on every docs picture comes from the command (F5-AC4: no unregistered file in `docs/images/`).
- **Engagement:** a full retake of all pictures takes at most 5 minutes of wall-clock time on the owner's Mac, and needs no manual step between starting the command and reviewing the images.
- **Quality:** 0 personal data in the repo from this feature (F1-AC4); 0 changes to the owner's Obsidian profile or vaults (F3-AC2); every format change that alters a demo document fails the test suite in the same pull request (F5-AC1).
- **Business Impact:** issue #41 step 7 closed; the docs show Tomo's documents on every workflow page that explains one.

### Tracking Requirements

Tomo has no telemetry (MiYo constitution); all tracking is local output.

| Event | Properties | Purpose |
|-------|------------|---------|
| Command run ends | per picture: written or failed with reason; Hashi version; duration | Engagement KPI (duration), failure diagnosis |
| Drift check fails | changed document, affected pictures, refresh command | Quality KPI (format changes caught) |
| Privacy check runs | files checked, offending file and line on failure | Quality KPI (no personal data) |
| Registry check runs | registered pictures vs. files in `docs/images/` | Adoption KPI (every picture registered) |

---

## Constraints and Assumptions

### Constraints

- macOS host with Obsidian installed; the Tomo container has no Obsidian and no display (owner decision: macOS only, like Hakobi's `docs:screenshots`).
- MiYo constitution: no code shared across repos (Hakobi's approach is ported, not imported); a new dependency needs a written justification; the public repo holds no personal data.
- Constitution L1 on network surfaces: the Hashi download is a network call made by maintainer tooling on the owner's command only; it is documented on the maintainer page and never runs in the test suite or in a user's Tomo instance.
- Tomo's runtime (`tomo/`, the instance) does not change; this is maintainer tooling under `scripts/` and `tests/`, plus docs.
- Perf runs are never gates (owner standard): the 5-minute KPI is measured once with the owner, not asserted by a test.

### Assumptions

- **Hashi from GitHub:** the command installs the latest release files of `miyo-tomo-hashi` from GitHub, as obsidian-manabi installs other plugins (owner, confirmed 2026-12-09; a local `Hashi/` build was not chosen).
- Tomo Hashi's latest release accepts the instruction set's wire version (Tomo writes v4; Hashi 0.33.0 or later reads it).
- Hashi opens its preview in a bare vault with default settings without Docker or network (research: no IDE bridge and no auto-connect when no instance is chosen).
- Obsidian on the owner's Mac can run a second instance with its own profile beside the owner's (Hakobi's harness relies on the same).
- The demo content can be invented once and stays small enough to review by eye in a pull request.

## Risks and Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Personal data reaches the repo through demo content or a picture | High | Low | All content invented and checked in for review; privacy test (F1-AC4); pictures come only from the demo vault (F3-AC2) |
| The separate Obsidian touches the owner's profile or vaults | High | Low | Own temporary profile that lists only the demo vault; never started through the system's app or URL launcher (F3-AC2, Rule 3) |
| A Hashi release changes the preview or refuses the demo set | Medium | Medium | The Hashi picture fails on its own and names the version (F4-AC1, F4-AC4); other pictures unaffected |
| Drift check too strict: fails on every run | Medium | Medium | Values that change between runs are excluded from the comparison (F5-AC2) |
| Drift check too loose: a visible format change passes | Medium | Low | The comparison covers the full document text apart from the excluded values (F5-AC1) |
| An Obsidian update changes the window layout and breaks the capture | Medium | Medium | Picture fails with a reason instead of writing a wrong image (F3-AC5); the Obsidian version is checked before any picture |
| Demo documents look unrealistic (empty groups, odd names) | Low | Medium | F2-AC4 requires every explained item kind; the owner reviews the pictures before commit |

## Open Questions

- [x] Hashi source: the latest GitHub release of `miyo-tomo-hashi` (owner, 2026-12-09).

---

## Supporting Research

### Competitive Analysis

- **Hakobi `npm run docs:screenshots`** (`Hakobi/docs/live-testing.md`, ported from obsidian-manabi): a separate Obsidian with its own profile on a throwaway vault, pictures taken over the Chrome DevTools Protocol, light theme, a fixed viewport width (1200 px), cursor and notices hidden, failed pictures leave the old image. The pattern works in the MiYo setup today; its Hakobi-specific part is only the picture registry and the vault data.
- **obsidian-manabi:** installs community plugins from their GitHub repositories into its throwaway vaults (owner, 2026-12-09).

### User Research

- Owner, 2026-12-09: the only test vault is a copy of the private vault; documents based on the owner's templates must be faked; automation chosen over hand-taken pictures and over a full temporary Tomo instance with Kado.
- Research in this session: four of the five documents render from data alone; the instruction set renders with a stand-in for Kado that an existing test already uses (`tests/fixtures/034-t6-2-instructions-golden/`); Hashi's preview opens with default settings and executes nothing until the user confirms.

### Market Data

Not applicable: maintainer tooling for one open-source project.
