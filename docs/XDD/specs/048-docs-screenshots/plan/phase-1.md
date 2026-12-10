---
title: "Phase 1: Demo content and builder"
status: completed
version: "1.1.1"
phase: 1
---

# Phase 1: Demo content and builder

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Building Block View/Components]` — Demo content, Demo builder, Checks rows
- `[ref: SDD/Interface Specifications/Internal API Changes]` — Builder API, `frozen_clock()`, instruction-set staging, Document keys, demo week 2026-W10, run time 2026-03-09 09:30 UTC
- `[ref: SDD/Implementation Examples/drift comparison under the frozen clock]`
- `[ref: SDD/Implementation Gotchas]` — importlib for hyphenated scripts, `sys.argv` and `KadoClient` replacement, host time zone in `astimezone()`, tuple returns, relay files in the parent of `--output-dir`
- `[ref: PRD/Feature 1, Feature 2, Feature 5]`

**Key Decisions**:
- ADR-3: every renderer runs under `frozen_clock()`; documents are compared byte for byte, no masking.
- ADR-5: own Kado stand-in in `docs_demo_kado.py`; never import from `tests/`. The demo has no attachments.
- All content invented; absolute paths only under `/Users/you`.

**Dependencies**: none. T1.1 → T1.2 → T1.3 → T1.4 → T1.5 (all touch `docs_demo.py`, its inputs or `tests/test_docs_shots.py`; not parallel).

---

## Tasks

Delivers a builder that turns checked-in invented content into the five Tomo documents and a throwaway vault, plus the drift and privacy checks that guard them, all without Obsidian, Kado or network.

- [x] **T1.1 Invented demo content and the privacy check** `[activity: testing]`

  1. Prime: PRD Feature 1; SDD Document keys (vault paths, demo week); `tomo/schemas/suggestions-doc.schema.json`; `tests/fixtures/034-t6-2-instructions-golden/{suggestions-doc.json,vault.json,vault-config.yaml}` as shape references only `[ref: SDD/Internal API Changes]` `[ref: PRD/F1-AC1, F1-AC4]`
  2. Test: `tests/test_docs_shots.py::test_demo_content_has_no_personal_data` with the SDD F1-AC4 matching rule (whole-word, case-insensitive user name, skipped under 3 characters or `you`; the absolute-path pattern) — RED on a planted file with the OS user name and on one with `/Users/<other>/`, GREEN on `scripts/docs-shots/demo/`; a planted `encoder` does not trip a user named `coder`; `test_demo_vault_has_the_demo_week` — seven dailies 2026-03-02..08, a weekly template, at least one MOC, `100 Inbox/`, no attachment files.
  3. Implement: `scripts/docs-shots/demo/vault/` (a fictional person's notes on 3–4 invented topics, dailies of 2026-W10 with tasks and tracker values, `Templates/` with a weekly template, one MOC, the notes the inbox items refer to; templates use no clock tokens such as `{{datestamp}}`) and `scripts/docs-shots/demo/inputs/` (suggestions input with 2–3 items, at least one approved per action kind used, `generated: 2026-03-09T09:30:00Z`; `approvals.json` (the suggestion ids to tick, key `suggestion_ids`); a demo `vault-config.yaml` (invented folders and the inbox `100 Inbox/`); review groups incl. a carried item and a previous week; garden-audit doc with 3 findings; MOC discovery report).
  4. Validate: both tests green; content reviewed by eye for realism and invention; `./venv/bin/ruff` clean.
  5. Success: no personal data `[ref: PRD/F1-AC4]`; the vault holds what F1-AC1 names (link resolution comes in T1.4) `[ref: PRD/F1-AC1]`

- [x] **T1.2 Frozen clock and four documents through the pure renderers** `[activity: backend]`

  1. Prime: `tomo/scripts/suggestions-render.py` (render_* chain in main(), lines 576-588), `tomo/scripts/lib/review_doc.py` (DocInput 325, render_document 421 returning `(text, counts)`, carried items), `tomo/scripts/garden-audit-render.py` (render_frontmatter + render_report, main() 1364-1365), `tomo/scripts/suggestions-reducer.py` (render_moc_proposal_doc 1657 returning `(filename, body)`, clock at 104 and 1708-1710), `tomo/scripts/lib/doc_frontmatter.py` (`_utc_now` 247-250); an existing review test for the carried item shape `[ref: SDD/Builder API]` `[ref: SDD/Document keys]`
  2. Test: inside `frozen_clock()`, `doc_frontmatter._utc_now()` returns `2026-03-09T09:30:00Z`, the reducer's `time.localtime()` and the instruction module's `datetime.now()` give 2026-03-09 09:30, `TOMO_VERSION` is unset; after exit `TZ`, the patched names and `TOMO_VERSION` are restored (also when the body raises); `render_documents()` returns `suggestions`, `review_week`, `garden_audit`, `moc_proposal`; each comes from its named entry point (patching an entry point to raise fails the build: no fallback); `review_week` holds ≥ 1 item in Done, Open, Recurring themes and the mark `still open (previous review)`; `moc_proposal`'s filename is `2026-03-09_0930_moc-proposal-<slug>.md`; no socket is opened (`socket.socket` patched to raise).
  3. Implement: `scripts/lib/docs_demo.py` — importlib loading with `tomo/scripts` on `sys.path`; `frozen_clock()` (since T1.4 in `docs_demo_clock.py`); `render_documents(content_dir)` for the four keys; fixed `run_id` `docs-demo-<key>`.
  4. Validate: tests green; `docs_demo.py` holds no document markdown (no `## ` heading or prose literals; the only checkbox literal is the toggle pattern added in T1.3); ruff clean.
  5. Success: `[ref: PRD/F2-AC2, F2-AC3, F2-AC4]`; `[ref: SDD/ADR-3]`

- [x] **T1.3 Instruction set through the Kado stand-in and staging** `[activity: backend]`

  1. Prime: `tomo/scripts/instruction-render.py` (main() 332 parsing `sys.argv`, KadoClient 429-435, missing-source skip 440-458, date prefix 473-474, output files 631/674/998/1022/1194/1234), `tests/fixtures/034-t6-2-instructions-golden/record.py` (60-112), `fake_kado.py` (method list only) `[ref: SDD/ADR-5]` `[ref: SDD/Instruction-set staging]`
  2. Test: the ticked `suggestions` document has `[x]` exactly on the Approve boxes of the suggestion ids in `approvals.json` and is otherwise byte-identical to the unticked render; `render_documents()` adds `instructions_md` and `instructions_json`; the JSON validates against `tomo/schemas/instructions.schema.json` (jsonschema); the approved item ids equal the ids in the staging `out/manifest.json`, and `tomo.dropped_sources` and `withheld_extensions` are empty (F2-AC5); removing one referenced note from a copy of the demo vault fails the build and names that item (RED); `md_peer` and every rendered-note link carry `2026-03-09_0930_`; `source_suggestions` is `parsed-suggestions.json`; running the builder with the working directory set to a folder holding a different `config/vault-config.yaml` gives identical output; `sys.argv` and the module's `KadoClient` are restored after the call; nothing is written outside the scratch directory (relay files included).
  3. Implement: `DemoKado` (in `docs_demo_kado.py`, re-exported by `docs_demo.py`) (read-only `read_note`, `search_by_name`, `note_exists`, `resolve_stem_to_path`, `list_dir` over `demo/vault`); the approval tick step; `suggestion-parser.py` (cwd `<scratch>`) then `instruction-render.main()` with the pinned arguments of the SDD staging paragraph; collect the pair and the rendered notes from the stage.
  4. Validate: tests green; `docs_demo.py` imports nothing from `tests/`; ruff clean.
  5. Success: `[ref: PRD/F2-AC5]`; `[ref: SDD/ADR-5]`

- [x] **T1.4 build(), the vault, the snippet and the manifest** `[activity: backend]`

  1. Prime: `[ref: SDD/Builder API]` `[ref: SDD/Build manifest]`; `tomo/config/snippets/miyo-tomo-doc.css`; `docs/vault-compatibility.md` `## Checked items are crossed out`
  2. Test: `build(out)` refuses an `out` outside `tempfile.gettempdir()` (e.g. inside the repo) and an existing non-empty one (F1-AC2); writes the six document files to the Document keys paths, copies the rendered notes into `100 Inbox/`, and lists the keys in `.docs-demo.json` (F2-AC1); copies the snippet and lists it in `.obsidian/appearance.json` `enabledCssSnippets` (F1-AC3); every wikilink and every action target naming an existing note in the five documents resolves in the built vault, notes the set would create excluded (F1-AC1, RED: drop the copy of the rendered notes); the privacy test also scans a built vault (F1-AC4); CLI `build --out` exits 0, and 1 with stderr on a render error.
  3. Implement: `build()`, the `main()` CLI (`build`; `refresh` stub until T1.5) in `docs_demo.py`.
  4. Validate: tests green; a manual `build --out "$TMPDIR/x"` gives the expected tree; ruff clean.
  5. Success: `[ref: PRD/F1-AC1, F1-AC2, F1-AC3, F2-AC1]`

- [x] **T1.5 Drift check, clock check and refresh** `[activity: testing]`

  1. Prime: `[ref: SDD/ADR-3]` `[ref: SDD/Implementation Examples/drift comparison under the frozen clock]`
  2. Test: `test_demo_documents_match_expected` per key, byte for byte — on a difference fails with the key and `./venv/bin/python scripts/lib/docs_demo.py refresh` (RED: edit one line of an `expected/` file; the picture names join in T2.1); `test_renders_ignore_the_real_clock` — renders under `TZ=UTC` and `TZ=Pacific/Kiritimati` are identical, and no document and no rendered note copied into a built vault holds today's real date or real `YYYY-MM-DD_HHMM_` prefix (RED: make `frozen_clock()` skip one of its four patches, once per patch); both run with sockets patched to raise (F5-AC3).
  3. Implement: `refresh()` writing `tests/fixtures/048-docs-shots/expected/<key>.md` (`instructions_json.json` for the JSON key) and printing changed keys; first refresh committed.
  4. Validate: suite green; a second refresh reports no change.
  5. Success: `[ref: PRD/F5-AC1, F5-AC2, F5-AC3]`

- [x] **T1.6 Phase Validation** `[activity: validate]`

  - Run `tests/test_docs_shots.py` and the whole pytest suite in one invocation (no new failures beyond the known unrelated ones, named). Ruff clean. Verify against SDD Builder API and PRD F1, F2, F5-AC1..3.
