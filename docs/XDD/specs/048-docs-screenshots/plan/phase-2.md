---
title: "Phase 2: Harness core"
status: pending
version: "1.0"
phase: 2
---

# Phase 2: Harness core

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Directory Map]` — `scripts/docs-shots/lib/*.mjs`, `test/`
- `[ref: SDD/Application Data Models/Picture registry]`
- `[ref: SDD/Error Handling]` — host checks, unknown `--only`, cleanup
- `[ref: SDD/Implementation Gotchas]` — single-instance lock, vault chooser, large CDP messages
- Hakobi sources: `test/obsidian/{cdp,launch,session,emergency,wait,config,version,docShots}.ts` and their tests
- `[ref: PRD/Feature 3, Feature 5 (F5-AC3, F5-AC4), Feature 7]`

**Key Decisions**:
- ADR-1: plain `.mjs`, Node ≥ 22 built-ins only; tests with `node --test`; no `package.json`.
- Port Hakobi's generic modules; keep their unit tests (fake transport, session plan, guards).
- `shots.json` is the single registry, read by Node and by pytest.

**Dependencies**: none on Phase 1. T2.1 ∥ T2.2 ∥ T2.3; T2.4 needs T2.2 and T2.3; T2.5 needs T2.1–T2.4.

---

## Tasks

Delivers the tested building blocks to launch a separate Obsidian on a temp vault, talk CDP to it and clean up, plus the picture registry, all verifiable without Obsidian.

- [ ] **T2.1 Picture registry and its checks** `[activity: testing]` `[parallel: true]`

  1. Prime: `[ref: SDD/Picture registry]`; Hakobi `docShots.ts` (registry shape, `--only` parsing 37-50, `textLiteral` 53, CLEAN_CSS 136, `lightThemeSnippet` 204-211, `grownHeight` 214)
  2. Test: `node --test` — `--only` accepts registered names, rejects an unknown one listing all names; `textLiteral` rejects non-whitelisted characters; every snippet string parses (`new Function`); `grownHeight` caps at 2000. pytest `test_registry_is_complete` — every entry's `document` is a Document key, `page` exists, `file` is under `docs/images/`, names unique; every PNG in `docs/images/` is registered (RED: an unregistered PNG planted in a temp copy).
  3. Implement: `scripts/docs-shots/shots.json` (six entries per SDD); `lib/shots.mjs` (load, `--only`, CLEAN_CSS, light theme, note-open and region-probe snippets).
  4. Validate: both test sets green; `node --check` clean.
  5. Success: `[ref: PRD/F5-AC4]`; registry part of `[ref: PRD/F3-AC4]`

- [ ] **T2.2 CDP client and polling** `[activity: backend]` `[parallel: true]`

  1. Prime: Hakobi `cdp.ts` (target list 106-123, target pick 126-136, connect 139-169, call/timeout 37-95), `wait.ts`, `cdp.test.ts`
  2. Test: `test/cdp.test.mjs` with a fake transport — replies matched by id, error replies reject, a call times out, close rejects pending calls, target picking skips `starter`/devtools; `waitFor` resolves and times out.
  3. Implement: `lib/cdp.mjs`, `lib/wait.mjs` (global `WebSocket`, `fetch` for `/json/list`).
  4. Validate: tests green; `node --check` clean.
  5. Success: CDP layer for `[ref: PRD/F3-AC1]`

- [ ] **T2.3 Session plan, guard, emergency cleanup and host checks** `[activity: backend]` `[parallel: true]`

  1. Prime: Hakobi `session.ts` (plan 49-56, `obsidian.json` 86-88, `--keep` 121, `assertRemovable` 130-136), `emergency.ts` 30-87, `config.ts`, `version.ts`, their tests
  2. Test: `test/session.test.mjs` — every planned path is under one `$TMPDIR/tomo-docs-shots-*` root and none under `~/Library/Application Support/obsidian` (F3-AC2 plan); `obsidian.json` lists only the demo vault with `open: true` and updates disabled; `assertRemovable` refuses anything that is not such a root directly under the real tmpdir; `--keep` removes only `profile/` (F7-AC1); emergency handler with a fake process kills it, removes the root, re-raises. `test/host.test.mjs` — non-macOS, missing binary and Node < 22 each give exit code 2 and the missing item, with no file written (F3-AC7); `minAppVersion` comparison.
  3. Implement: `lib/session.mjs`, `lib/emergency.mjs`, `lib/host.mjs`.
  4. Validate: tests green; `node --check` clean.
  5. Success: `[ref: PRD/F3-AC2 (plan), F3-AC6 (cleanup logic), F3-AC7, F7-AC1]`

- [ ] **T2.4 Launch and stop Obsidian** `[activity: backend]`

  1. Prime: Hakobi `launch.ts` (withObsidian 62-132, spawn args 95, basePath check 110-111, plugin trust 150-160, stop 81-90, 213-219)
  2. Test: unit — spawn arguments are exactly `--user-data-dir=<root>/profile` and `--remote-debugging-port=<port>` and never `open`/`obsidian://` (assert on the argument builder); a basePath mismatch and a vault-chooser state both abort with a reason (fake CDP).
  3. Implement: `lib/launch.mjs` (`withObsidian(session, fn)`: free port, spawn, layoutReady, basePath, version, trust community plugins, stop with SIGTERM then SIGKILL after 10 s).
  4. Validate: unit tests green. A live smoke (`withObsidian` opening an empty temp vault and closing) runs only on the owner's go, on the Mac.
  5. Success: `[ref: PRD/F3-AC2]`; `[ref: SDD/Primary Flow steps 5, 7]`

- [ ] **T2.5 pytest runs the harness tests** `[activity: testing]`

  1. Prime: `[ref: SDD/Integration Points]` (node --test wrapper, skip when node absent)
  2. Test: `test_harness_unit_tests` — runs `node --test scripts/docs-shots/test/`, fails with its output on a non-zero exit, is skipped (not failed) when `node` is missing (RED: a deliberately failing `.test.mjs` in a temp copy makes it fail).
  3. Implement: the wrapper in `tests/test_docs_shots.py`.
  4. Validate: green in the host venv; green or skipped in the container.
  5. Success: `[ref: PRD/F5-AC3]`

- [ ] **T2.6 Phase Validation** `[activity: validate]`

  - `node --test scripts/docs-shots/test/` and `tests/test_docs_shots.py` green; `node --check` on all `.mjs`; ruff clean. Verify against SDD Directory Map and PRD F3-AC2/AC6/AC7, F5-AC3/AC4, F7-AC1.
