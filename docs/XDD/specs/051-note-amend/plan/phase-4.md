---
title: "Phase 4: Runtime: skill, command, view mod, docs"
status: in_progress
version: "1.0"
phase: 4
---

# Phase 4: Runtime: skill, command, view mod, docs

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Building Block View; note-amend skill, commands/amend.md, tomo-note-view mod]`
- `[ref: SDD/User Interface & UX]`
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-6, ADR-7, ADR-8]`
- `[ref: SDD/Constraints; CON-2, CON-3]`

**Key Decisions**:
- CON-2: every WHY goes to `docs/tomo/` before the runtime file is written; the skill is authored with `tcs-helper:skill-author`; runtime files hold imperatives only.
- CON-3: no eval-gated file changes. The skill uses the existing `Bash(python3 scripts/*.py*)` permission; its tools are Read, Write, Bash and AskUserQuestion (Write only for `draft.md`; Decisions Log 2026-12-24), never `kado-write`.
- The description triggers on plain words and names its boundaries (not `/note`, `inbox-author`, inbox docs, `/review` sections, templates, frontmatter).

**Dependencies**:
- Phase 2 complete (the skill calls the CLI). T4.3 and T4.4 can run in parallel with T4.2.

---

## Tasks

This phase gives the user the conversation, the side-pane view and the documentation.

- [x] **T4.1 WHY pages for the runtime files** `[activity: documentation]`

  1. **Prime:** repo CLAUDE.md Rules (runtime vs docs), `docs/tomo/dot_claude/skills/note-from-template.md` and `docs/tomo/dot_claude/commands/note.md` as models. `[ref: SDD/CON-2]`
  2. **Test:** `tests/test_amend_docs.py`: each new runtime file has its `docs/tomo/<mirrored-path>.md`; each ADR that shapes prose (1, 6, 7, 8) is named on the matching page.
  3. **Implement:** `docs/tomo/dot_claude/skills/note-amend.md`, `docs/tomo/dot_claude/commands/amend.md`, and the `tomo-note-view` page update.
  4. **Validate:** the docs test RED with one page missing.
  5. **Success:** every runtime decision has its WHY before the runtime text exists `[ref: SDD/CON-2]`.

- [x] **T4.2 `note-amend` skill and `/amend` command** `[activity: prompt-authoring]`

  1. **Prime:** `tomo/dot_claude/skills/note-from-template/SKILL.md`, `tomo/dot_claude/commands/note.md`, the memory notes on skill frontmatter, print-before-ask and prose pins. `[ref: SDD/Primary Flow]` `[ref: SDD/User Interface & UX]`
  2. **Test:** `tests/test_note_amend_skill.py` prose pins, each sentence-anchored and matched exactly once:
     - description: `/amend` and plain-word triggers, and the NOT list.
     - `allowed-tools` has no `kado-write`.
     - `drafts` runs first and offers resume or drop.
     - missing parts are asked in plain text.
     - placements in words (end of section / above the heading).
     - approval options Deliver / Change something / Abort with the view in every preview.
     - a revision shows the full section again.
     - `marked-section` points to `/review`.
     - `replace-unavailable` offers insert.
     - `changed` offers to draft again.
     - `exists` offers rename or abort.
     - the delivery report names both files, target, heading and the next step.
     - drafting keeps the user's language and the headings verbatim.
     - The shim invokes the skill in this session.
     - The runtime files hold no rationale: no `ADR-`, `F<n>-AC`, `spec 0`, or dates (`rg` assertion).
  3. **Implement:** with `tcs-helper:skill-author`: `tomo/dot_claude/skills/note-amend/SKILL.md` and `tomo/dot_claude/commands/amend.md`, both with `# version: 0.1.0`.
  4. **Validate:** RED by deleting each pinned sentence (delete-sentence sweep); skill-author audit clean.
  5. **Success:**
     - Entry by command and plain words; missing parts asked `[ref: PRD/F1-AC1, F1-AC2, F1-AC3]`.
     - Placement, approval, revision, language `[ref: PRD/F3-AC1, F3-AC4, F3-AC5, F3-AC9]`.
     - Report after delivery `[ref: PRD/F4-AC7]`.

- [x] **T4.3 View mod shows the amend view** `[activity: frontend-ui]` `[parallel: true]`

  1. **Prime:** `tomo/dot_claude/skills/tomo-note-view/hooks/register.tsx` (`VIEW_PATH` 12, triggers 44-49, 102-115), its tests and plugin manifest. `[ref: SDD/Directory Map; tomo-note-view]`
  2. **Test:** in the mod's test file: an approval question whose preview carries the amend view's header line (target or heading) opens the pane, also with a non-English option label; with `tomo-tmp/amend/view.md` present the pane shows it titled "Amend draft"; with only `/note`'s view it behaves as today; amend wins when both exist; the plain-text fallback stays.
  3. **Implement:** `VIEW_PATHS` (amend first) with per-path titles; bump `plugin.json` and `register.tsx` together.
  4. **Validate:** the mod tests through `tests/test_tomo_note_view_mod.py` (it wraps `claude plugin test`; there is no `npm test`); RED by reversing the order.
  5. **Success:** the draft is visible beside the approval question, new and removed lines marked `[ref: PRD/F3-AC4, F3-AC2, F3-AC3]`.

- [x] **T4.4 User guide, PRIVACY.md and setup advice** `[activity: documentation]` `[parallel: true]`

  1. **Prime:** `PRIVACY.md` (per-workflow sections, "Where read content rests"), the user guide pages for `/note` and `/review`, setup docs for the Kado key. `[ref: SDD/System-Wide Patterns]` `[ref: PRD/Feature 7]`
  2. **Test:** `tests/test_amend_docs.py` pins: the guide names both kinds, both placements, every refusal, and how to discard a delivered set; `PRIVACY.md` has "During `/amend`" naming what reaches the model and where it rests; setup docs recommend an inbox-only Kado write scope (ADR-8); the Templater limit is named (ADR-6); the guide and the release note say "update Hashi to 0.35.0 first" (F5-AC5). The docs test also pins `README.md`'s Tomo Hashi line naming 0.35.0 (line 223), the v5 / Hashi 0.35.0 line of `docs/instructions-json.md` ("Schema and version evolution") and the v5 row of `tomo/CHANGELOG.md`'s History table, each sentence-anchored and matched exactly once.
  3. **Implement:** the guide section, the `PRIVACY.md` section, the setup advice; the release note that Hashi must be updated first (ADR-3).
  4. **Validate:** RED by deleting each pinned sentence.
  5. **Success:** users can read what `/amend` does, refuses and sends to the model, and which Hashi it needs `[ref: PRD/F7-AC1, F7-AC2, F5-AC5]`.

- [x] **T4.6 Delivery hardening and Phase 4 drift fixes** `[activity: backend-api]` (added 2026-12-24, owner decision at the Phase 4 drift check)

  1. **Prime:** `tomo/scripts/amend-instructions.py` (`stage`, `deliver`, `_kado_or_stop`), `tomo/scripts/note-instructions.py`, `lib/note_meta.py` (`mark_step_failed`, `is_frozen`), `lib/amend_meta.py`, `lib/amend_set.py` (`_header`), the mod's `register.tsx` `amendMarks`; backlog entry "A `kado_config` failure unfreezes a draft whose upload may have landed". `[ref: SDD/Error Handling]` `[ref: SDD/Implementation Gotchas]`
  2. **Test:** (A) a `draft.md` changed after an `ok` `stage` is refused at `deliver` with nothing written, for `/amend` (and `/note` if its deliver has the same gap — check); (B) a draft frozen by an upload in flight stays frozen after a later `kado_config` failure, for `/note` and `/amend`; (C) the real `amend_set.render_view` header matches the regex in `register.tsx`, target and heading as groups 1 and 2; (D) the skill's deliver-time unreadable branch on a frozen draft says part of the set may already be in the inbox.
  3. **Implement:** (A) `stage` records the staged draft's hash, `deliver` compares it; (B) an upload step in `failed_step` is never replaced by `kado_config` (or "may have landed" is kept apart); (C) the test; (D) the SKILL.md clause; guide `docs/workflows/amend.md` states the frozen drop hedge and that "replacing is not available" needs an older instruction format; WHY pages for every change.
  4. **Validate:** each new test RED against HEAD before the fix; the existing resume paths of both workflows stay green.
  5. **Success:** what the user approved is what is delivered; a possibly landed upload is never reported as "nothing landed" `[ref: PRD/F3-AC4, F4-AC6, F6-AC1]`.

- [ ] **T4.5 Phase Validation** `[activity: validate]`

  - Full suite and the mod tests; ruff clean. Confirm no eval-gated file in `git diff --name-only main` (CON-3). Every edited managed file bumped its version.
