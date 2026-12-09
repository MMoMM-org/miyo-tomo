---
title: "Phase 1: Demo content and builder"
status: pending
version: "1.0"
phase: 1
---

# Phase 1: Demo content and builder

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Building Block View/Components]` — Demo content, Demo builder, Checks rows
- `[ref: SDD/Interface Specifications/Internal API Changes]` — Builder API, Document keys, demo week 2026-W10, run date 2026-03-09
- `[ref: SDD/Implementation Examples/drift comparison]` — normaliser and its guard
- `[ref: SDD/Implementation Gotchas]` — importlib for hyphenated scripts, `sys.argv` and `KadoClient` replacement, carried item shape, profiles relative to script dir
- `[ref: PRD/Feature 1, Feature 2, Feature 5]`

**Key Decisions**:
- ADR-3: only `generated` and `updated_at` are normalised; the builder fixes every other run value.
- ADR-5: own Kado stand-in in `docs_demo.py`; never import from `tests/`.
- All content invented; absolute paths only under `/Users/you`.

**Dependencies**: none. T1.1 → T1.2 → T1.3 → T1.4 → T1.5 (all touch `docs_demo.py` or its inputs; not parallel).

---

## Tasks

Delivers a builder that turns checked-in invented content into the five Tomo documents and a throwaway vault, plus the drift and privacy checks that guard them, all without Obsidian, Kado or network.

- [ ] **T1.1 Invented demo content and the privacy check** `[activity: testing]`

  1. Prime: PRD Feature 1; SDD Document keys (vault paths, demo week); `tomo/schemas/suggestions-doc.schema.json`; `tests/fixtures/034-t6-2-instructions-golden/{suggestions-doc.json,vault.json,vault-config.yaml}` as shape references only `[ref: SDD/Internal API Changes]` `[ref: PRD/F1-AC1, F1-AC4]`
  2. Test: `tests/test_docs_shots.py::test_demo_content_has_no_personal_data` — fails on a planted file containing the OS user name (`getpass.getuser()`) and on an absolute path outside `/Users/you` (RED-proven with a temporary planted file), passes on `demo/`; `test_demo_vault_has_the_demo_week` — the seven dailies 2026-03-02..08, a weekly template, one MOC, `100 Inbox/`.
  3. Implement: `scripts/docs-shots/demo/vault/` (a fictional person's notes on 3–4 invented topics, dailies of 2026-W10 with tasks and tracker values, `Templates/` with a weekly template, one MOC, the notes the inbox items refer to) and `scripts/docs-shots/demo/inputs/` (suggestions-doc input with 2–3 items incl. at least one approved per action kind used, the approval decisions, review groups incl. a carried item and a previous week, garden-audit doc with 3 findings, MOC discovery report).
  4. Validate: both tests green; content reviewed by eye for realism and invention; ruff clean.
  5. Success: no personal data `[ref: PRD/F1-AC4]`; the vault holds what F1-AC1 names (link resolution comes in T1.4) `[ref: PRD/F1-AC1]`

- [ ] **T1.2 Four documents through the pure renderers** `[activity: backend]`

  1. Prime: `tomo/scripts/suggestions-render.py` (render_* functions, main() lines 576-588), `tomo/scripts/lib/review_doc.py` (DocInput line 325, render_document line 421, carried items), `tomo/scripts/garden-audit-render.py` (render_report line 936, build_wire_payload), `tomo/scripts/suggestions-reducer.py` (render_moc_proposal_doc line 1657); an existing review test for the carried item shape `[ref: SDD/Document keys]` `[ref: SDD/Implementation Gotchas]`
  2. Test: `render_documents()` returns keys `suggestions`, `review_week`, `garden_audit`, `moc_proposal`; each is produced by the named entry point (test patches each entry point to raise and expects the builder to fail, proving no hand-written fallback); `review_week` holds ≥ 1 item in Done, Open, Recurring themes and the mark `still open (previous review)`; no socket is opened (test patches `socket.socket` to raise); `normalise()` replaces exactly the two stamp lines (guard: diff raw vs normalised, every changed line matches one of the two shapes).
  3. Implement: `scripts/lib/docs_demo.py` — loading via importlib with `tomo/scripts` on `sys.path`; `render_documents(content_dir)`; `normalise(text)`; fixed `run_id` `docs-demo-<key>` and dates.
  4. Validate: tests green; `docs_demo.py` contains no document markdown (grep for `- [ ]`/`## ` literals in the module is empty); ruff clean.
  5. Success: `[ref: PRD/F2-AC2, F2-AC3, F2-AC4]`

- [ ] **T1.3 Instruction set through the Kado stand-in** `[activity: backend]`

  1. Prime: `tomo/scripts/instruction-render.py` (lines 333-494: argv, KadoClient use, missing-source filter 441-456), `tests/fixtures/034-t6-2-instructions-golden/record.py` (lines 60-112), `fake_kado.py` (method list only) `[ref: SDD/ADR-5]` `[ref: SDD/Implementation Gotchas]`
  2. Test: `render_documents()` adds `instructions_md` and `instructions_json`; the JSON validates against `tomo/schemas/instructions.schema.json`; its action count equals the approved items of the demo input (F2-AC5), and removing one referenced note from a copy of the demo vault makes the builder fail with the missing note named (RED); `sys.argv` and the module's `KadoClient` are restored after the call.
  3. Implement: `DemoKado` in `docs_demo.py` (read-only `read_note`, `search_by_name`, `note_exists`, `resolve_stem_to_path`, `list_dir` over `demo/vault`); run `suggestion-parser.py` then `instruction-render.main()` with it.
  4. Validate: tests green; `docs_demo.py` imports nothing from `tests/`; ruff clean.
  5. Success: `[ref: PRD/F2-AC5]`; `[ref: SDD/ADR-5]`

- [ ] **T1.4 build(), the vault, the snippet and the manifest** `[activity: backend]`

  1. Prime: `[ref: SDD/Builder API]` `[ref: SDD/Build manifest]`; `tomo/config/snippets/miyo-tomo-doc.css`; `docs/vault-compatibility.md` `## Checked items are crossed out`
  2. Test: `build(out)` refuses an `out` inside the repo or non-empty (F1-AC2); writes all six document files to the Document keys paths and `.docs-demo.json` listing them (F2-AC1); copies the snippet and lists it in `.obsidian/appearance.json` `enabledCssSnippets` (F1-AC3); every wikilink and every action target in the five documents resolves to a file in the built vault (F1-AC1); the privacy test also scans the built vault (F1-AC4); CLI `build --out` exits 0, and 1 with stderr on a render error.
  3. Implement: `build()`, `main()` CLI (`build`, `refresh` stub until T1.5) in `docs_demo.py`.
  4. Validate: tests green; a manual `build --out "$TMPDIR/x"` opens as a folder with the expected tree; ruff clean.
  5. Success: `[ref: PRD/F1-AC1, F1-AC2, F1-AC3, F2-AC1]`

- [ ] **T1.5 Drift check and refresh** `[activity: testing]`

  1. Prime: `tests/test_pass2_flat_instruction_golden.py` lines 116-183 `[ref: SDD/ADR-3]` `[ref: SDD/Implementation Examples/drift comparison]`
  2. Test: `test_demo_documents_match_expected` per key — on a difference fails with the key, the registry pictures for that `document` (read from `shots.json` when present, else the key alone until Phase 2 adds it) and the refresh command (RED: edit one line of an `expected/` file); `test_only_stamps_normalised` (guard); two renders a second apart compare equal (F5-AC2); the test needs no network/Obsidian/Kado (F5-AC3, runs with sockets patched to raise).
  3. Implement: `refresh()` writing `scripts/docs-shots/expected/<key>` (normalised) and printing changed keys; first refresh committed.
  4. Validate: suite green; refresh is idempotent (second run reports no change).
  5. Success: `[ref: PRD/F5-AC1, F5-AC2, F5-AC3]`

- [ ] **T1.6 Phase Validation** `[activity: validate]`

  - Run `tests/test_docs_shots.py` and the whole pytest suite (no new failures beyond the known unrelated ones). Ruff clean. Verify against SDD Builder API and PRD F1, F2, F5-AC1..3.
