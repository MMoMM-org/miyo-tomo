---
title: "Phase 4: Docs, live run and close-out"
status: in_progress
version: "1.1"
phase: 4
---

# Phase 4: Docs, live run and close-out

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/User Interface & UX]` (alt text example); `[ref: SDD/System-Wide Patterns]` (network note)
- `[ref: SDD/Acceptance Criteria]` F6-AC1..3 and the whole list for the trace
- `[ref: SDD/Quality Requirements]` (5-minute retake, measured once)
- `[ref: PRD/Feature 6, Success Metrics]`
- `PRIVACY.md` (line 218, "No other inbound or outbound network surfaces exist"); `docs/XDD/ideas/2026-11-01-docs-ia-plan.md` step 7; close-outs of specs 045–047 for the trace format

**Key Decisions**:
- Pictures go next to the text that explains the document; alt text says what is visible.
- The network surfaces of the maintainer tool are documented in `PRIVACY.md` as not shipped (constitution L1).
- The duration KPI is measured once with the owner, never asserted (CON-5).
- Close-out traces every criterion to node ids run in ONE pytest invocation plus recorded live evidence, as in specs 041–047.

**Dependencies**: Phase 3 (the six pictures exist). T4.1 ∥ T4.2 → T4.3 → T4.4. T4.1 and T4.2 add tests in separate functions of `tests/test_docs_shots.py`; run them one after the other if one agent cannot hold both edits.

---

## Tasks

Delivers the pictures in the docs, the maintainer page and privacy note, a measured live retake, and the close-out of issue #41 step 7.

- [x] **T4.1 Maintainer page and privacy note** `[activity: documentation]` `[parallel: true]`

  1. Prime: `evals/README.md` (shape of a maintainer page), `scripts/CLAUDE.md` contents list, `PRIVACY.md` around line 218 `[ref: SDD/ADR-2]` `[ref: SDD/CON-3]` `[ref: PRD/F6-AC3]`
  2. Test: pytest `test_maintainer_page_names_the_essentials` — `scripts/docs-shots/README.md` names the command, macOS + Obsidian + Node ≥ 22, `--only`, `--keep`, `refresh`, and the Hashi download as the one network call (sentence pins, each matching exactly once); `scripts/CLAUDE.md` lists `docs-shots/` and `lib/docs_demo.py`; `test_privacy_names_the_maintainer_tool` — `PRIVACY.md` names the docs-screenshot tool, the GitHub download and the loopback CDP port as maintainer tooling not shipped to users.
  3. Implement: the README; the `scripts/CLAUDE.md` entry; the `PRIVACY.md` note (keeping its statement about the shipped product true).
  4. Validate: tests green; links resolve.
  5. Success: `[ref: PRD/F6-AC3]`; `[ref: SDD/CON-3]`

- [x] **T4.2 Pictures in the docs pages** `[activity: documentation]` `[parallel: true]`

  1. Prime: `docs/workflows/{inbox,review,garden-audit,moc-propose}.md`; registry `[ref: PRD/F6-AC1, F6-AC2]`
  2. Test: pytest `test_pictures_are_embedded_with_alt_text` — each registry `file` is linked from its `page` exactly once; every image link to `docs/images/` has alt text of ≥ 5 words that is not the file name (RED: an empty alt text in a temp copy); `test_picture_pages_links_resolve` — every relative link and image in the four pages resolves to a file (RED: a misspelled image path).
  3. Implement: embed the six pictures at the explaining text; write the alt texts.
  4. Validate: tests green; the owner confirms each picture sits next to its explaining text (F6-AC1 placement).
  5. Success: `[ref: PRD/F6-AC1, F6-AC2]`

- [x] **T4.3 Live retake with the owner** `[activity: validate]`

  1. Prime: `[ref: PRD/Success Metrics]`; `[ref: SDD/Quality Requirements]`
  2. Test: before the run, touch a marker file and list files under the owner's Obsidian profile newer than it during a 2-minute baseline with the harness not running. The owner then runs `node scripts/docs-shots/shoot.mjs` on the Mac with their own Obsidian open. Record: the per-picture lines, the Hashi version, "vault unchanged", the wall-clock duration (KPI ≤ 5 min, measured, not gated); `find <profile> -newer <marker>` after the run shows nothing beyond the baseline's set (F3-AC2 live); `$TMPDIR` holds no `tomo-docs-shots-*` root afterwards (F3-AC6 live); a run in the container prints the host message and exits 2 (F3-AC7 live).
  3. Implement: commit the six pictures from this run; record the evidence lines verbatim in the close-out.
  4. Validate: the owner approves each picture by eye.
  5. Success: `[ref: PRD/F3-AC1, F3-AC2, F3-AC6, F3-AC7]` live; KPI recorded

- [ ] **T4.4 Close-out** `[activity: validate]`

  1. Prime: `docs/XDD/specs/047-review-chunked-read/close-out.md` (format)
  2. Test: every one of the 28 criteria traced to node ids executed in ONE pytest invocation (plus `node --test` via its wrapper), or to the T4.3 live evidence; F4-AC3 recorded as covered by configuration and F6-AC1 placement by owner review; any criterion no test can fail is closed by a RED-proven test in `tests/test_048_close_out_gaps.py`.
  3. Implement: `docs/XDD/specs/048-docs-screenshots/close-out.md`; step 7 in `docs/XDD/ideas/2026-11-01-docs-ia-plan.md` ticked and amended (pictures come from the demo vault by command, not from a running instance; the `/note` draft side pane not in this batch); Critical Documentation entry in `docs/ai/memory/memory.md`; README/docs updated per the standards.
  4. Validate: whole pytest suite (one invocation) and `node --test "tests/docs_shots/*.test.mjs"` green apart from the known unrelated failures, named.
  5. Success: all 28 criteria traced; spec ready to finalize

### Criteria traceability

| PRD criterion | Task |
|---|---|
| F1-AC1 | T1.1 (content), T1.4 (link resolution) |
| F1-AC2, F1-AC3 | T1.4 |
| F1-AC4 | T1.1 (content), T1.4 (built vault) |
| F2-AC1 | T1.4 |
| F2-AC2, F2-AC3, F2-AC4 | T1.2 |
| F2-AC5 | T1.3 |
| F3-AC1 | T3.1, T4.3 (live) |
| F3-AC2 | T2.3 (plan), T2.4 (launch), T4.3 (live) |
| F3-AC3, F3-AC5 | T3.1 |
| F3-AC4 | T2.1 (registry, parsing), T3.1 (runner, exit 2) |
| F3-AC6 | T2.3 (logic), T3.1 (runner), T4.3 (live) |
| F3-AC7 | T2.3, T4.3 (live) |
| F4-AC1, F4-AC2, F4-AC3, F4-AC4 | T3.2 (F4-AC2 also live in T3.2 and T4.3; F4-AC3 by configuration) |
| F5-AC1 | T1.5 (key, command), T2.1 (picture names) |
| F5-AC2 | T1.5 |
| F5-AC3 | T1.5 (drift offline), T2.5 (node wrapper) |
| F5-AC4 | T2.1 |
| F6-AC1 | T4.2 (test, owner review of placement) |
| F6-AC2 | T4.2 |
| F6-AC3 | T4.1 |
| F7-AC1 | T2.3 (removal), T3.1 (path printed) |

- [ ] **T4.5 Phase Validation** `[activity: validate]`

  - Whole suite in one invocation; `node --test "tests/docs_shots/*.test.mjs"`; ruff. Verify every PRD criterion against the trace table and the close-out.
