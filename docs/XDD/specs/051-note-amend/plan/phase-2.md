---
title: "Phase 2: The amend CLI on a fake vault"
status: in_progress
version: "1.0"
phase: 2
---

# Phase 2: The amend CLI on a fake vault

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Internal API Changes; CLI amend-instructions.py]`
- `[ref: SDD/Runtime View/Primary Flow; Error Handling]`
- `[ref: SDD/Constraints; CON-4, CON-5, CON-7]`
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-5, ADR-7]`

**Key Decisions**:
- Exit codes: 0 answered state, 1 Kado transport/config, 2 invocation/config/local I/O, 3 inbox name taken (same split as `note-instructions.py:45-56`).
- `KadoNotFoundError` and any non-conflict `KadoToolError` both become `unreadable`; nothing says "does not exist".
- Full Kado read only (CON-7). `deliver` compares the full-note SHA-256, not `modified`.
- Until Phase 3, `new --kind replace` answers `replace-unavailable` (ADR-5 reads the real schema). Replace-path tests in this phase use a schema fixture directory that declares the field.

**Dependencies**:
- Phase 1 complete.

---

## Tasks

This phase delivers the whole amend lifecycle as a script, proven on `tests/note_fake_vault.NoteFakeVault`.

- [x] **T2.1 `new` and `drafts`: target checks and refusals** `[activity: backend-api]`

  1. **Prime:** `tomo/scripts/note-instructions.py` (CLI layout, `read_note_config` 146-158, `_create_stage` 225-235, `remove_view`), `lib/note_paths.py` (`vault_note`, `is_inside`), `lib/kado_client.py` (`read_note` 173, error classes), `tests/note_fake_vault.py`. `[ref: SDD/Internal API Changes; new, drafts]` `[ref: SDD/Error Handling]`
  2. **Test:** `tests/test_amend_instructions.py` (new + drafts):
     - `in-inbox` before any Kado call.
     - NOT_FOUND and a FORBIDDEN-style `KadoToolError` (injected through the fake's existing `fail[(method, path)]`) both give `unreadable`. Transport, auth, `KadoRateLimitError` and `KadoBudgetExhausted` exit 1.
     - A non-`.md` target is refused; `--placement` defaults to `inside`.
     - a CRLF note is accepted and located like its LF twin; `anchor-missing` with `headings`, `anchor-duplicate` with `occurrences`, `anchor-templater`, `marked-section` (both kinds), `replace-unavailable` with the real v4 schema.
     - `ok` writes `meta.json` (with `note_sha256`, `section_sha256`) and `section.md` (section plus neighbours, never the full note); a refusal leaves no stage and no inbox file.
     - `drafts` lists stages by target, heading, time, steps, frozen; it never lists `/note` stages.
     - Exactly one Kado call per `new`.
  3. **Implement:** `tomo/scripts/lib/amend_target.py` (`# version: 0.1.0`, file-level WHY docstring: inbox check, full read, `unreadable` mapping, `locate`, marker, ADR-5 availability) and `tomo/scripts/amend-instructions.py` (`# version: 0.1.0`, file-level WHY and output-contract docstring, argparse and dispatch only, ≤ ~400 LOC) with `drafts` and `new`, using `amend_target`, `hashi_anchor`, `amend_meta`. WHY page `docs/tomo/scripts/lib/amend_target.md` first. WHY page `docs/tomo/scripts/amend-instructions.md` first (why its own script, why `unreadable`, why full reads).
  4. **Validate:** RED by removing each refusal; ruff clean.
  5. **Success:**
     - Inbox targets refused `[ref: PRD/F1-AC4]`; only notes read through Kado in this run go on `[ref: PRD/F2-AC1, F2-AC2]`.
     - Missing, duplicate and Hashi-only headings handled `[ref: PRD/F2-AC3, F2-AC4, F2-AC5]`; no file after any refusal `[ref: PRD/F2-AC6]`.
     - Replace refused while the wire lacks the field `[ref: PRD/F5-AC4]`.

- [ ] **T2.2 `stage`, `deliver`, `drop`: draft checks and resumable delivery** `[activity: backend-api]`

  1. **Prime:** `lib/staged_delivery.py` (`StagedDelivery` 86, `deliver_step` 125, `DeliveryStop` 49), `note-instructions.py` deliver and drop, `lib/amend_set.py`. `[ref: SDD/Internal API Changes; stage, deliver, drop]` `[ref: SDD/Primary Flow steps 5-9]`
  2. **Test:** in `tests/test_amend_instructions.py`:
     - `stage` refuses each finding with no `view.md`; a clean draft writes `view.md`; every subcommand removes `view.md` at start.
     - `deliver` re-reads: a changed note gives `changed` and writes nothing; else json then md at the inbox top level; a failure at md stops and keeps the stage with `failed_step`.
     - Identical file already present counts as done; different text gives `exists` exit 3; `--restem` draws a new stem only when not frozen.
     - Resume after a failure writes nothing twice; success removes the stage; `drop` removes it and reports `steps_done`; abort before deliver leaves no inbox file.
     - At most 5 Kado calls for `deliver` (6 per amend).
     - `deliver` on a note moved or deleted since `new` answers `refused unreadable`, writes nothing and keeps the stage; `failed` exits 1.
     - `exists` when frozen offers no `--restem` (`frozen: true`); `--restem` after an in-flight upload (recorded `failed_step`) is refused, so no landed file is orphaned.
     - `drop --stem <unknown>` answers `ok` with `removed: false`; `drop` reports `landed` inbox paths.
  3. **Implement:** add `stage`, `deliver`, `drop` to `amend-instructions.py` through `StagedDelivery(client, ("instructions_json", "instructions_md"), …, script="amend-instructions")`.
  4. **Validate:** RED by skipping the re-read, the json-before-md order and the stage removal; ruff clean.
  5. **Success:**
     - Unsafe drafts never offered for delivery `[ref: PRD/F3-AC6, F3-AC7, F3-AC8]`.
     - One change at the inbox top level, target never in `tomo.sources` `[ref: PRD/F4-AC1, F4-AC3]`.
     - Order, stop-on-failure, change detection, no overwrite `[ref: PRD/F4-AC4, F4-AC5, F4-AC6]`.
     - Interruption, resume, drop, abort and cleanup `[ref: PRD/F6-AC1 – F6-AC6]`.

- [ ] **T2.3 Privacy walk: `tests/test_amend_privacy.py`** `[activity: backend-api]`

  1. **Prime:** `tests/test_note_privacy.py` (`USER_TEXT_FIELDS` 55-96, `MARKERS` 47-52), `tests/test_review_privacy.py` (116, 724-739). `[ref: SDD/Constraints; CON-5]` `[ref: SDD/System-Wide Patterns]`
  2. **Test:** markers for request, note body, heading and new content; every subcommand runs in-process on the fake; no marker on stderr; no marker in stdout outside allowlisted fields (`new.headings[].text`, `new.occurrences[].text`, `anchor`, `target`, `drafts[].target/anchor`), each with a reason; every allowlisted field hit; no stale entry; `findings[].detail` carries no marker; the stage is gone after deliver, drop and abort.
  3. **Implement:** the test file; fix any field the walk flags.
  4. **Validate:** RED by printing a note line to stderr and by adding an unlisted text field.
  5. **Success:** script output carries only paths, states and allowlisted fields `[ref: PRD/F4-AC8]`.

- [ ] **T2.4 Phase Validation** `[activity: validate]`

  - Run the Phase 1 and Phase 2 test files plus `tests/test_note_*` and `tests/test_review_*` in one invocation, then the full suite. ruff clean. `wc -l` shows `amend-instructions.py` ≤ ~400 and every new lib module ≤ ~300. Every new module has a file-level WHY docstring. No `tomo/dot_claude` file changed yet.
