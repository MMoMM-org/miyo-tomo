# Specification: 048-docs-screenshots

## Status

| Field | Value |
|-------|-------|
| **Created** | 2026-12-09 |
| **Current Phase** | Implemented |
| **Decomposition tier** | Incremental |
| **Model tier** | frontier |
| **Last Updated** | 2026-12-10 |

## Documents

| Document | Status | Notes |
|----------|--------|-------|
| requirements.md | completed | v1.0.2 (2026-12-10): 7 features (F1–F6 Must, F7 Should), 28 criteria; approved by owner; v1.0.1 picture count five → six; v1.0.2 F3-AC3 fixed viewport width |
| solution.md | completed | v1.1.3 (2026-12-10): 5 ADRs confirmed (ADR-2 amended, ADR-3 changed after validation), 28/28 criteria owned; approved by owner; aligned to the code at the Phase 2 and Phase 3 drift checks |
| plan/ | completed | v1.1 (2026-12-09): 4 sequential phases, 20 tasks (5 parallel inside phases), 28/28 criteria traced in phase-4.md; approved by owner; all phases completed 2026-12-10 |

**Status values**: `pending` | `in_progress` | `completed` | `skipped`

**Decomposition tier**: `Direct` (no plan) | `Incremental` (phase plan). Set by the classifier at the decomposition step and confirmed by the user; leave the placeholder until then. Read back by `spec.py --read`, which treats anything it does not recognise as absent.

**Model tier**: `routine` | `hard` | `frontier`. The classifier recommends it at the decomposition step and the user confirms it; leave the placeholder until then. `spec.py --read` treats anything it does not recognise as absent.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-09 | Automated screenshots from a synthetic demo vault, not the owner's vault | The only test vault is a copy of the owner's private vault; the repo is public. Owner chose automation (Hakobi `docs:screenshots` pattern) over hand-taken shots or a full temporary Tomo instance with Kado |
| 2026-12-09 | First batch: all five shots | Owner: suggestions + instruction set, weekly review, Hashi preview, garden-audit report + MOC proposal |
| 2026-12-09 | Hashi installed from its GitHub repo, not a local build | Owner: "wir können hashi einfach aus dem repo installieren — manabi hat das auch für verschiedene plugins gemacht". Confirmed at PRD review: the latest GitHub release of `miyo-tomo-hashi` (not a local build) |
| 2026-12-09 | Drift: pytest re-renders the demo documents and compares them to a checked-in state; re-shoot by command | Owner chose the recommended option over command-only |
| 2026-12-09 | Research: Standard mode, three agents (Hakobi harness, Tomo renderers, Hashi preview) | Findings: four documents render through pure functions, the instruction set through the existing FakeKado pattern (`tests/fixtures/034-t6-2-instructions-golden/`); Hakobi harness uses five CDP methods, Python port ~750 + ~400 test lines; Hashi preview opens via `miyo-tomo-hashi:execute-instructions-document` with default settings |
| 2026-12-09 | PRD v1.0 approved | 28 criteria; Hashi source settled; no open questions |
| 2026-12-09 | ADR-1 harness in Node, zero dependencies | Owner: near 1:1 Hakobi port, no own WebSocket, no new dependency; precedent scripts/notify-bridge.js |
| 2026-12-09 | ADR-2 to ADR-5 confirmed | Layout scripts/docs-shots/ + scripts/lib/docs_demo.py; drift normalises only generated/updated_at; Hashi latest release, no cache; own Kado stand-in in the builder |
| 2026-12-09 | PRD v1.0.1: six pictures, not five | SDD validation: the instruction set yields the note picture and the Hashi preview |
| 2026-12-09 | SDD v1.0 approved | Owner |
| 2026-12-09 | Decomposition tier: Incremental | Classifier recommended Incremental (3 new units: builder, harness, checks; 6 Must features, 28 criteria; no parallel markers). Accepted. |
| 2026-12-09 | Model tier: frontier | Classifier recommended frontier (novel_pattern=true: builder/harness file contract; high_risks=2; adr_count=5). Accepted; the session suggested hard, owner chose frontier. |
| 2026-12-09 | Plan v1.0 approved; spec validation run | Two parallel reviewers (document consistency, code alignment): 6 FAIL (all in the drift design and F2-AC5), MEDIUM/LOW findings on staging, privacy note, layout, tests |
| 2026-12-09 | ADR-3 changed: frozen clock instead of masking | Validation: renderers stamp file-name prefixes, links, `md_peer`, `created:`, JSON `generated`, `tomo_version`; owner chose to freeze the clock (2026-03-09 09:30 UTC) and compare byte for byte |
| 2026-12-09 | ADR-2 amended: tests and expected documents under tests/ | `scripts/CLAUDE.md` allows only user-invoked scripts in scripts/; owner chose tests/docs_shots/ and tests/fixtures/048-docs-shots/expected/ |
| 2026-12-09 | SDD v1.1, plan v1.1: all validation findings worked in | Owner: work in all findings. F2-AC5 by item ids; instruction-set staging; PRIVACY.md note (constitution L1); phases sequential; link test; reference corrections. PRD unchanged |
| 2026-12-09 | SDD v1.1.1, phase-1 v1.1.1: re-check findings worked in | Re-check reviewer: actions carry no item id, so F2-AC5 joins via the staging manifest; parser/renderer inputs pinned (config, cwd, fixed parsed file name); approval tick step specified (ticked document is the suggestions picture); token-render subprocess outside the freeze, so demo templates carry no clock tokens; time stand-in keeps strftime |
| 2026-12-09 | F1-AC4 path rule widened (SDD text) | T1.1 code review: the prefix class missed paths after a backtick, `=`, `,`, `file://` or a tag; rule now rejects only a preceding path character |
| 2026-12-09 | T1.2 BLOCKED at the highest reachable rung (fable) | Two code-review FAILs in a row on fable: 6f5de074 (TZ leak after the clock test), d4014455 (the fix restores the zone only on the success path, not in a finally). Run halted per the model ladder; owner decides |
| 2026-12-09 | T1.2 unblocked by owner: one more fix round | Owner chose another round on fable for the finally fix, with a failure-path proof |
| 2026-12-09 | SDD staging: three upstream arguments added | T1.1 dry run: without --upstream-type/--upstream-path/--run-id the instructions' tomo block is null, so F2-AC5 cannot read dropped_sources |
| 2026-12-09 | SDD staging matches T1.3 code | approvals.json holds suggestion ids (one Approve box each, gate box stays open); parser gets --suggestions-doc as record.py does; source_suggestions is the base name parsed-suggestions.json |
| 2026-12-10 | Phase 1 complete; spec text aligned to code | Drift check: no code gap; SDD Directory Map, expected/ file names, lint command, plan wording and scripts/CLAUDE.md updated (owner: Spec anpassen). Suite gate: 4 baseline failures only; test_note_instructions.py deliver-failure test is a pre-existing wall-clock flake ('503' inside the HHMMSS stamp 175038), passes on rerun |
| 2026-12-09 | Terminal shots out of scope | Session output (`/review setup` table, Pass 2 preview) goes into the docs as text blocks; only Obsidian-rendered documents and the Hashi preview are pictures |
| 2026-12-10 | T2.2 BLOCKED at the highest reachable rung (fable) | Two code-review FAILs in a row on fable: d4b99e5f (no test fails when clearTimeout is removed), a9ae0fcc (the timeout test's not-settled-at-999-ms check is hollow: two microtask hops, an early-firing timer survives). Run halted per the model ladder; owner decides |
| 2026-12-10 | T2.2 unblocked by owner: one more fix round | Owner chose another round on fable: setImmediate in the timeout test and the send-failure clearTimeout check, each with a RED proof |
| 2026-12-10 | T2.4 live smoke passed (owner's go) | withObsidian on an empty temp vault, outside the Bash sandbox: Obsidian 1.15.0, basePath = the temp vault, layoutReady, community plugins on; stopped and the temp root removed in 1.1 s, no process left. Inside the Seatbelt sandbox Electron dies at start with SIGTRAP, so live runs need the sandbox off; the error path still removed the root |
| 2026-12-10 | Phase 2 drift: spec updated (owner) | SDD v1.1.2 and plan: `node --test` over the sorted `tests/docs_shots/*.test.mjs` files (bare-folder form fails on Node 22.22.1); step 7 and Error Handling say withObsidian removes the root and the harness owns cleanup before it; view/region pairing and the grow formula worded as built; T3.1 gains the pre-Obsidian cleanup window, T3.2 the `.hashi-execution-modal` clip check |
| 2026-12-10 | Phase 2 complete | T2.1–T2.5 done; 122 node tests, 210 in test_docs_shots.py; suite gate 12,758 passed with only the four baseline failures |
| 2026-12-10 | T3.1 live run found a reload race; fixed | The first live run failed (`app is not defined`): `enableCommunityPlugins` passed its "plugins on" check on the old page because `isEnabled()` reads the just-set flag, and the scheduled reload hit after the hand-over (diagnosed live: `timeOrigin` changed 75 ms after hand-over). Fix 36e66b3b waits for a stale-page marker to vanish; RED-proven with a `node:vm` fake page. Fix round also closed five review advisories. Live re-run wrote `inbox-suggestions.png`, exit 0. |
| 2026-12-10 | T3.1 done; picture polish deferred | Owner accepted the picture and chose "polish later": scrollbar visible, 2000 px cap cuts the suggestions note inside S03, the `tomo` object property shows as raw JSON. Folded into T3.2's brief; final pictures are retaken in T4.3. |
| 2026-12-10 | T3.2 live run found the Hashi preview needs two Escapes; fixed | First live run (Hashi 0.33.4 downloaded fine) timed out closing the preview. Live diagnostic: Escape while previewing cancels (all actions skipped, nothing written) into Hashi's summary view with the same class; Escape on the summary closes. Fix 414e9faa: Escape, wait for summary (`.hashi-execution-modal-stats`) or closed, Escape again, keys only, no clicks; the vault compare runs even when closing fails; the download follows the run's abort signal. Live re-run: `vault unchanged`, picture written, exit 0. |
| 2026-12-10 | T3.2 done; deviations from the SDD text accepted | Reviews judged as refinements: the mtime compare runs before the PNG write (a changed vault leaves the file untouched), the wait targets the rendered action list, the compare includes size and added/removed files, the modal region clips to `.hashi-execution-modal` (Hashi's contentEl), an interrupt during the download exits 1. SDD Complex Logic and Error Handling text to be aligned at the phase drift check. |
| 2026-12-10 | T3.3: full live run, polish round | Owner-approved full run: 6 written, 0 failed, vault unchanged, Hashi 0.33.4, 10.9 s. Owner picked two capture fixes (scrollbar, empty band under short documents); 179f8cd7 + test pin 905cbdca; re-run 6/6 in 10.5 s, scrollbar gone, pictures end 24 px below the content. Not fixed by owner choice: properties block (raw `tomo` JSON) stays visible. |
| 2026-12-10 | 2000 px cap: cut, recorded | Owner: content taller than 2000 px is cut there (the picture shows the top), no warning, no failure. Suggestions 1921 px and instructions 1794 px fit today. |
| 2026-12-10 | Phase 3 drift: spec updated | Owner chose "Update spec": SDD v1.1.3, PRD v1.0.2 (F3-AC3 = fixed viewport width), plan phase-3 v1.1.1 (0804a5d1). No code change needed; no PRD criterion missing. |
| 2026-12-10 | Phase 3 complete | T3.1–T3.3 done; 223 node tests, 210 in test_docs_shots.py; suite gate 12,759 passed with only the four baseline failures. Pictures in docs/images/ stay uncommitted until Phase 4 embeds them (T4.3 retakes them). |
| 2026-12-10 | T4.1 done | Maintainer page `scripts/docs-shots/README.md`, `scripts/CLAUDE.md` entry, PRIVACY.md "Maintainer tooling (not shipped)" (24b31ad3). One spec-review fix round (95a9446a): the network sentence is scoped to the command (the second Obsidian runs with app updates off, no account, only Hashi, IDE bridge off; other traffic is Obsidian's own), output example in the real order. SDD output-order line fixed (d56181b4). |
| 2026-12-10 | T4.2 embedded, placement pending owner | Six pictures embedded with alt texts true to the pictures (d7662935); reviews PASS. Placement (F6-AC1) is confirmed by the owner at T4.3. Found doc drift outside the task: `docs/workflows/inbox.md:12` and `README.md:38` still describe the retired tri-state checkbox. |
| 2026-12-10 | T4.3 live retake passed; T4.2 placement approved | Baseline 12:41:07–12:43:07Z: 2 files changed in the owner's Obsidian profile (WebStorage/QuotaManager, -journal). Run with the owner's Obsidian open: 6 written, 0 failed, vault unchanged, Hashi 0.33.4, 10.8 s (wall clock 11 s; KPI ≤ 5 min, measured once); 0 profile files changed during the run; 0 `tomo-docs-shots-*` roots left; in the `miyo-tomo` container (Node 22.23.4) the command printed the host message and exited 2. Owner approved all six pictures and their placement; pictures committed. Evidence lines in the close-out. |
| 2026-12-10 | Tri-state doc text fixed in this PR | Owner: fix `docs/workflows/inbox.md:12` and `README.md:38` (retired Approve / Skip / Delete source wording) here, with the suggestions alt text naming the Keep source files checkbox. |
| 2026-12-10 | Live single-picture runs recorded | T3.1 and T3.2 were walked live with `--only <name> --keep` (one picture taken, `Demo vault kept: <path>` printed); their first runs failed a picture live (`✗ inbox-suggestions: … app is not defined`, `0 written, 1 failed`, exit 1; `✗ inbox-hashi-preview: Timed out … close on Escape`, exit 1). Recorded for the close-out trace of F3-AC4, F3-AC5, F7-AC1. |
| 2026-12-10 | Phase 4 complete | T4.1–T4.5 done: maintainer page + PRIVACY note, six pictures embedded and committed (owner approved pictures and placement), live retake 10.8 s with 0 profile files changed, close-out 28/28 traced (15 tests alone, 11 with a live part, 1 configuration, 1 owner review; 3 gaps closed in `tests/test_048_close_out_gaps.py`). Suite gate 12,823 passed with only the four baseline failures; 223 node tests; ruff clean. A transient 20 vs 18 skips: all skips are environment opt-ins, none in docs-shots. |
| 2026-12-10 | Implementation complete | Branch `feature/41-docs-screenshots` (PR pending): `scripts/docs-shots/` harness + `scripts/lib/docs_demo*.py` builder, six pictures in `docs/images/`, docs pages, maintainer page, PRIVACY note; close-out `close-out.md`. No version bumps of managed runtime files. |

## Context

Issue #41 step 7 (`docs/XDD/ideas/2026-11-01-docs-ia-plan.md`): screenshots for the user docs, convention `docs/images/<page>-<subject>.png` with written alt text.

Starting point:
- Tomo's documents come from deterministic renderers without an LLM (`tomo/scripts/suggestions-render.py`, `instruction-render.py`, `review-doc.py`, `garden-audit-render.py`, the MOC proposal); golden fixtures already exist under `tests/fixtures/` (e.g. `034-t6-2-instructions-golden/` with a `fake_kado.py`).
- Hakobi's `npm run docs:screenshots` (`Hakobi/docs/live-testing.md`, `Hakobi/test/obsidian/*.ts`, ~1650 lines incl. tests, ported from obsidian-manabi) launches a separate Obsidian with its own Electron profile on a throwaway vault and captures registered shots over CDP. Tomo has no Node setup and Python's standard library has no WebSocket client.
- The Hashi preview shot needs Hashi's build output (`Hashi/build/`).

Candidate shots: inbox suggestions document, instruction set, Hashi preview modal, weekly review document; then garden-audit report, MOC proposal.

---
*This file is managed by the xdd-meta skill.*
