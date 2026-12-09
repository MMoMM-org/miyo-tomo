---
title: "Phase 4: Docs, live run and close-out"
status: pending
version: "1.0"
phase: 4
---

# Phase 4: Docs, live run and close-out

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/User Interface & UX]` (alt text example)
- `[ref: SDD/Acceptance Criteria]` F6-AC1..3 and the whole list for the trace
- `[ref: SDD/Quality Requirements]` (5-minute retake, measured once)
- `[ref: PRD/Feature 6, Success Metrics]`
- `docs/XDD/ideas/2026-11-01-docs-ia-plan.md` step 7; close-outs of specs 045–047 for the trace format

**Key Decisions**:
- Pictures go next to the text that explains the document; alt text says what is visible.
- The duration KPI is measured once with the owner, never asserted (CON-5).
- Close-out traces every criterion to node ids run in ONE pytest invocation plus recorded live evidence, as in specs 041–047.

**Dependencies**: Phase 3 (the six pictures exist). T4.1 ∥ T4.2 → T4.3 → T4.4.

---

## Tasks

Delivers the pictures in the docs, the maintainer page, a measured live retake, and the close-out of issue #41 step 7.

- [ ] **T4.1 Maintainer page** `[activity: documentation]` `[parallel: true]`

  1. Prime: `evals/README.md` (shape of a maintainer page), `scripts/CLAUDE.md` contents list `[ref: SDD/ADR-2]` `[ref: PRD/F6-AC3]`
  2. Test: pytest `test_maintainer_page_names_the_essentials` — `scripts/docs-shots/README.md` names the command, macOS + Obsidian + Node ≥ 22, `--only`, `--keep`, `refresh`, and the Hashi download as the one network call (exactly-once sentence pins); `scripts/CLAUDE.md` lists `docs-shots/` and `lib/docs_demo.py`.
  3. Implement: the README; the `scripts/CLAUDE.md` entry.
  4. Validate: test green; links resolve.
  5. Success: `[ref: PRD/F6-AC3]`

- [ ] **T4.2 Pictures in the docs pages** `[activity: documentation]` `[parallel: true]`

  1. Prime: `docs/workflows/{inbox,review,garden-audit,moc-propose}.md`; registry `[ref: PRD/F6-AC1, F6-AC2]`
  2. Test: pytest `test_pictures_are_embedded_with_alt_text` — each registry `file` is linked from its `page` exactly once; every image link's alt text has ≥ 5 words and is not the file name (RED: an empty alt text in a temp copy).
  3. Implement: embed the six pictures at the explaining text; write the alt texts.
  4. Validate: test green; the link checker over `docs/` reports nothing broken.
  5. Success: `[ref: PRD/F6-AC1, F6-AC2]`

- [ ] **T4.3 Live retake with the owner** `[activity: validate]`

  1. Prime: `[ref: PRD/Success Metrics]`; `[ref: SDD/Quality Requirements]`
  2. Test: the owner runs `node scripts/docs-shots/shoot.mjs` on the Mac with their own Obsidian open. Record: the per-picture lines, the Hashi version, the wall-clock duration (KPI ≤ 5 min, measured, not gated); that the owner's Obsidian kept running and its profile folder's mtime is unchanged (F3-AC2 live); that `$TMPDIR` holds no `tomo-docs-shots-*` root afterwards (F3-AC6 live); a run on the container prints the host message and exits 2 (F3-AC7 live).
  3. Implement: commit the six pictures from this run; record the evidence lines verbatim in the close-out.
  4. Validate: the owner approves each picture by eye.
  5. Success: `[ref: PRD/F3-AC1, F3-AC2, F3-AC6, F3-AC7]` live; Engagement KPI recorded

- [ ] **T4.4 Close-out** `[activity: validate]`

  1. Prime: `docs/XDD/specs/047-review-chunked-read/close-out.md` (format)
  2. Test: every one of the 28 criteria traced to node ids executed in ONE pytest invocation, or to the T4.3 live evidence; any criterion no test can fail is closed by a RED-proven test in `tests/test_048_close_out_gaps.py`.
  3. Implement: `docs/XDD/specs/048-docs-screenshots/close-out.md`; issue #41 step 7 ticked in `docs/XDD/ideas/2026-11-01-docs-ia-plan.md`; Critical Documentation entry in `docs/ai/memory/memory.md`; README/docs updated per the standards.
  4. Validate: whole pytest suite (one invocation) and `node --test` green apart from the known unrelated failures, named.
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
| F3-AC3, F3-AC4, F3-AC5 | T3.1 (F3-AC4 registry part: T2.1) |
| F3-AC6 | T2.3 (logic), T3.1 (runner), T4.3 (live) |
| F3-AC7 | T2.3, T4.3 (live) |
| F4-AC1, F4-AC2, F4-AC3, F4-AC4 | T3.2 (F4-AC2 also live in T3.2) |
| F5-AC1, F5-AC2 | T1.5 |
| F5-AC3 | T1.5 (drift offline), T2.5 (node wrapper) |
| F5-AC4 | T2.1 |
| F6-AC1, F6-AC2 | T4.2 |
| F6-AC3 | T4.1 |
| F7-AC1 | T2.3 |

- [ ] **T4.5 Phase Validation** `[activity: validate]`

  - Whole suite in one invocation; `node --test`; ruff; link check over `docs/`. Verify every PRD criterion against the trace table and the close-out.
