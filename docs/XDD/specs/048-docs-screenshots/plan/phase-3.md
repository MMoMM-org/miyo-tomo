---
title: "Phase 3: Capture and the Hashi picture"
status: in_progress
version: "1.1.1"
phase: 3
---

# Phase 3: Capture and the Hashi picture

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Runtime View/Primary Flow]` and `[ref: SDD/Complex Logic]` (take pictures, Hashi mtime snapshot)
- `[ref: SDD/Implementation Examples/one note picture]`
- `[ref: SDD/Error Handling]`; `[ref: SDD/User Interface & UX]` (output lines)
- `[ref: SDD/ADR-4]`; Hashi: `src/commands/registerCommands.ts` 142-198, `src/ui/modalContent/previewView.ts` 37-132 (modal class at 43), `src/types/index.ts` 160-183
- Hakobi `scripts/docs-screenshots.ts` (viewport 107, hover 116, capture 118, clear 124, atomic write 73-76)
- `[ref: PRD/Feature 3, Feature 4, Feature 7]`

**Key Decisions**:
- A failed picture never touches its file (tmp + rename); others continue; exit 1.
- The Hashi preview is closed with at most two Escape keys and no clicks (the first cancels it into Hashi's summary with every action skipped, the second closes it); Execute is never clicked; files outside `.obsidian/` must keep their mtime and size and no file may be added or removed.
- Network only for the Hashi assets, only when a selected picture needs them.

**Dependencies**: Phase 1 (`build`, manifest) and Phase 2 (all modules). T3.1 → T3.2 → T3.3.

---

## Tasks

Delivers `shoot.mjs`: one command that builds the demo vault, opens it in a separate Obsidian and writes the registered pictures, including Hashi's preview.

- [x] **T3.1 The runner for note pictures** `[activity: backend]`

  1. Prime: `[ref: SDD/Complex Logic]`, `[ref: SDD/Primary Flow]`, Hakobi `docs-screenshots.ts`
  2. Test: `tests/docs_shots/runner.test.mjs` with fake CDP and a fake builder — the builder runs once into `<root>/Tomo-Demo` and a builder failure stops before Obsidian with its stderr shown (exit 1); for each selected note picture the snippets run in order open → wait → normalise → probe → capture and the PNG is written via tmp + rename; a capture error leaves an existing file byte-identical, prints `✗ <name>: <reason>`, continues, exits 1 (F3-AC5); `--only` captures only the named pictures, and an unknown name exits 2 with the list and creates no temp root (F3-AC4); viewport is 1200 × scale 1, light theme and CLEAN_CSS applied before capture (F3-AC3); with `--keep` stdout holds the absolute `<root>/Tomo-Demo` path and that directory still exists (F7-AC1); the summary line counts written/failed; SIGINT mid-run leaves no `.tmp` file and triggers cleanup (F3-AC6), including a SIGINT and a builder failure between `createTempRoot` and `withObsidian` (the root is gone afterwards; `withObsidian` removes it after a normal run, so `shoot.mjs` does not call `removeSession` again).
  3. Implement: `scripts/docs-shots/shoot.mjs` (args, host checks, session, builder child process with `DOCS_SHOTS_PYTHON`, `withObsidian`, per-picture loop, output lines).
  4. Validate: unit tests green; owner-gated live run on the Mac: `node scripts/docs-shots/shoot.mjs --only inbox-suggestions --keep` writes one picture; the owner looks at it.
  5. Success: `[ref: PRD/F3-AC1, F3-AC3, F3-AC4, F3-AC5, F3-AC6, F7-AC1]`

- [x] **T3.2 Hashi install and preview picture** `[activity: integration]`

  1. Prime: `[ref: SDD/ADR-4]`; `previewView.ts` 37-132; `DEFAULT_SETTINGS` (types/index.ts 160-183)
  2. Test: `tests/docs_shots/hashi.test.mjs` with a fake `fetch` and fake CDP — the three assets land in `.obsidian/plugins/miyo-tomo-hashi/`, the plugin is listed in `community-plugins.json`, `data.json` holds `chosenInstanceName: null`, `ideBridgeEnabled: false`, `executionMode: "confirm"` (F4-AC3), the printed version comes from the downloaded `manifest.json` (F4-AC1); a fetch that fails or exceeds 30 s, and a command that never registers within 20 s, each fail only `inbox-hashi-preview` while the other pictures still run (F4-AC4); the preview sequence is mtime snapshot → open `instructions_md` → `executeCommandById("miyo-tomo-hashi:execute-instructions-document")` → wait `.hashi-execution-modal` → capture (the `modal` region must clip to the `.hashi-execution-modal` element; check the class's element against `previewView.ts` and pin it in this test) → at most two Escape keys → compare mtime, size, added or removed files, no snippet clicks Execute, and a changed note fails the picture with its path (F4-AC2); fetch is never called when no selected picture needs Hashi.
  3. Implement: `scripts/docs-shots/lib/hashi.mjs`; wire into `shoot.mjs`.
  4. Validate: unit tests green; owner-gated live run `--only inbox-hashi-preview --keep`: picture written, Hashi version printed, "vault unchanged" printed.
  5. Success: `[ref: PRD/F4-AC1, F4-AC2, F4-AC3, F4-AC4]`

- [ ] **T3.3 Phase Validation** `[activity: validate]`

  - All unit tests (`node --test "tests/docs_shots/*.test.mjs"`, pytest) green; `node --check` clean. Owner-gated full live run on the Mac writes all six pictures; the owner reviews them. Verify against SDD Runtime View and PRD F3, F4, F7.
