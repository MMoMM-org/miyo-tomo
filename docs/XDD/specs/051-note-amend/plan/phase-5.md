---
title: "Phase 5: Integration, live walk and close-out"
status: completed
version: "1.0"
phase: 5
---

# Phase 5: Integration, live walk and close-out

## Phase Context

**GATE**: Read all referenced files before starting this phase. The live walk (T5.2) is started by the owner, on `tomo-instance` and the test vault only, with Hashi ≥ 0.35.0 installed there.

**Specification References**:
- `[ref: SDD/Quality Requirements]`
- `[ref: SDD/Acceptance Criteria]`
- `[ref: SDD/Constraints; CON-7, CON-8]`
- `[ref: PRD/Success Metrics]`

**Key Decisions**:
- Close-out follows repo practice: every criterion traced to node ids in ONE pytest invocation; a mutation sweep in a `git archive` copy; gaps closed by RED-proven tests in `tests/test_051_close_out_gaps.py`.
- `tomo-privat` is never touched (CON-8).

**Dependencies**:
- Phases 2, 3, 4 complete; Hashi v5 released and installed in the test vault.

---

## Tasks

This phase proves the feature end to end and closes the spec.

- [x] **T5.1 End-to-end on the fake vault** `[activity: testing]`

  1. **Prime:** `tests/test_amend_instructions.py`, both schemas, `instructions-dryrun.py`. `[ref: SDD/Primary Flow]`
  2. **Test:** `tests/test_amend_e2e.py`: for insert (inside, before) and replace, run `new → stage → deliver` as a subprocess the way the skill calls it; the delivered JSON validates against both schemas, passes `instructions-dryrun.py`, has one action, `tomo.sources == []`; a resume after an injected failure gives byte-identical files; the replace fingerprint equals the vector computed on the note text the fake served.
  3. **Implement:** the test file only.
  4. **Validate:** RED by mutating the builder (target in sources, second action).
  5. **Success:** the whole flow works as the skill drives it `[ref: PRD/F4-AC1, F4-AC2, F4-AC3]`.

- [x] **T5.2 Live walk on tomo-instance (owner starts it)** `[activity: testing]`

  1. **Prime:** `scripts/live-walk/` (spec 049), memory notes on syncing before a live walk and on test-vault plugins. `[ref: SDD/CON-8]`
  2. **Test (live rows):**
     - **#299's ikigai case:** a plain-word request (no command) adds a section `inside` "Hintergrund: Ikigai" in a filed note; it is applied in Hashi; a run-log row `target#heading (inside)` exists; the rest of the note is unchanged.
     - **Replace:** a section is replaced. Then a second set is delivered, the section is edited in Obsidian, and the second set is applied: Hashi refuses it and the note keeps the edit.
     - **Hash cross-check:** Tomo's `section_fingerprint` of a section read through Kado equals Hashi's at apply.
     - **Refusals:** a duplicate heading, a `/review`-marked section and `<%` in the draft are each refused.
     - **Discard:** both inbox files are deleted after delivery, and the note is untouched.
     - **Dialogue:** one request without a heading (Tomo asks for it), one German request (German draft, headings verbatim), one "Change something" round (full section shown again).
     - **Engagement KPI:** count amends approved in round 1 across the walk (target ≥ 50 %).
  3. **Implement:** the Tomo-side rows run as the T5.2a walks; the Hashi-apply rows (insert applied, replace refused after an edit, hash cross-check) are walked by hand in a `walk.mjs run --hold` world (README Decisions Log 2026-12-26; `--keep` only leaves files). Record the transcript, Hashi run log and outcomes in `docs/XDD/specs/051-note-amend/live-walk.md`; no code unless a row fails (then a fix task with a regression test).
  4. **Validate:** every row PASS or an owner-accepted note.
  5. **Success:** the adoption, engagement and zero-overwrite KPIs met live `[ref: PRD/F1-AC2, F1-AC3, F3-AC5, F3-AC9, F5-AC1, F5-AC2; PRD/Success Metrics]`.

- [x] **T5.2a Automated amend walks** `[activity: testing]`

  1. **Prime:** `scripts/live-walk/README.md`, `walks/review-weekly-cold.json` and its graders, `lib/definition.mjs`, `lib/run-steps.mjs`; the note-amend SKILL. `[ref: SDD/CON-8]`
  2. **Test:** the Tomo-side live rows of T5.2 as walks: plain-word trigger (#299 ikigai case, insert `inside`), replace delivery, the three refusals, discard (no inbox file left after Abort, note untouched), missing heading asked in plain text, German request (German draft, headings verbatim), one "Change something" round. Each walk ends on the delivered pair or the refusal and is graded from the transcript and the vault copy; `walk.mjs list` shows each as valid; the loader and grader tests cover any new step or grader kind.
  3. **Implement:** walk files and graders under `scripts/live-walk/walks/`; a change to `scripts/live-walk/lib/` only where a row needs a step the runner lacks, with its Node tests.
  4. **Validate:** the owner runs each walk (an agent never starts one); results and costs go into `live-walk.md` (the runs belong to T5.2; T5.2a is ticked on its offline proof).
  5. **Success:** the Tomo-side rows of T5.2 are repeatable without touching the owner's vault `[ref: PRD/F1-AC2, F1-AC3, F3-AC5, F3-AC9]`.

- [x] **T5.3 Close-out** `[activity: validate]`

  - Trace all 40 criteria to node ids run in ONE pytest invocation, plus the live rows; mark the consumer-owned criteria (F5-AC1/2 apply side, F5-AC5) with their evidence.
  - Run a mutation sweep in a `git archive` copy over the anchor rules, draft checks, Kado-read rule, `tomo.sources` guard, fingerprint, deliver re-check and the privacy allowlist. Close every survivor with a RED-proven test in `tests/test_051_close_out_gaps.py`.
  - Progress: the trace and the sweep are done (ce05d435, evidence in `../evidence/`): 40 criteria to 164 node ids, 263 passed in one invocation; 258 mutations, 23 survivors (5 closed by RED-proven tests, 3 equivalent, 15 unpinned guide sentences). Spec and quality review PASS. What remains waits for the T5.2 live rows.
  - Write `docs/XDD/specs/051-note-amend/close-out.md`, add it to Critical Documentation in `docs/ai/memory/memory.md`, and finalize the spec through `xdd-meta`.
  - Deferred by the owner on 2026-12-26: the PR opens once Kokoro has recorded the v5 contract; everything else in T5.3 is done.
  - Open the PR referencing #299; merge only after Kokoro's record of the v5 contract is in `_inbox/from-kokoro/` (Hashi 0.35.0 is released). Optional, owner's call: one full `scripts/run-evals.sh` before merge, since v5 changes `/inbox` Pass 2 output.
