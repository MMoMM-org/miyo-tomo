---
title: "Phase 1: Pure core: Hashi mirror, stage state, set builder"
status: completed
version: "1.0"
phase: 1
---

# Phase 1: Pure core: Hashi mirror, stage state, set builder

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-2, ADR-6, ADR-7]`
- `[ref: SDD/Interface Specifications/Internal API Changes; lib/hashi_anchor.py]`
- `[ref: SDD/Implementation Examples; locating the anchor (traced), the fingerprint]`
- `[ref: SDD/Runtime View/Complex Logic]`
- `[ref: SDD/Interface Specifications/Application Data Models; AmendMeta]`

**Key Decisions**:
- ADR-1: every module in this phase is pure or local-file only. No Kado, no clock inside `hashi_anchor`.
- ADR-2: the fingerprint uses `review_hashi_text.split_lines` and `review_md.section_end`; never `str.splitlines()`.
- `/review` code is imported, not edited. `tests/test_review_instructions.py` and `tests/test_review_section_plan.py` stay green unedited in this phase.

**Dependencies**:
- None. T1.1 and T1.2 run in parallel; T1.3 needs T1.1.

---

## Tasks

This phase delivers everything `/amend` decides without I/O: where Hashi will act, whether the draft is safe, what the set looks like, and the stage state.

- [x] **T1.1 Hashi mirror and checks: `lib/hashi_anchor.py`** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `tomo/scripts/lib/review_hashi_text.py` (`split_lines` 65, `fenced_mask` 74, `hashi_headings` 88, `bare` 103), `lib/review_md.py` `section_end` (96), `lib/review_actions.py` `_first`/`_resolved` (183-192), Hashi `blockInsert.ts:20-34`. `[ref: SDD/Internal API Changes; lib/hashi_anchor.py]` `[ref: SDD/Implementation Examples]`
  2. **Test:** `tests/test_hashi_anchor.py`:
     - `headings` on the traced Ikigai note: the frontmatter block is skipped (`# a yaml comment` is no heading, Hashi's patched rule); fenced lines are skipped; closing `#`s are kept.
     - `locate` returns `found` with Hashi's text, `missing`, and `duplicate` with every occurrence (level, line); comparison through `bare()`.
     - `section_span`/`section_body`: sub-headings inside; heading line excluded; EOF without the final newline; an empty section is `""`.
     - a CRLF note yields the same headings as its LF twin (Hashi PR #222 rule).
     - `section_fingerprint` equals the three shared vectors (ADR-2); a `"\r"`-ended line hashes like its LF twin; a source-level test fails if `splitlines(` appears in the module.
     - `marked` is true for a section containing `%% tomo-review <period> %%`, `%% tomo:<key> <period> %%`, or only the end marker `%% /tomo:<key> <period> %%` (a sub-heading between start and end), false otherwise.
     - `## X` and `## X ##` count as duplicates (deliberate, through `bare()`).
     - `block_present` finds a consecutive run anywhere in the note, CRLF block lines included (deliberately stricter than Hashi 0.34.4's section scope).
     - `draft_findings` returns exactly one finding each for `blank`, `already-present`, `heading-level` (level ≤ anchor), `open-fence` (odd toggles), `templater` (`<%`), and none for clean text; `detail` carries a class and a line number, never the text.
  3. **Implement:** `tomo/scripts/lib/hashi_anchor.py` (`# version: 0.1.0`, file-level WHY docstring, ≤ ~200 LOC) with the functions of the SDD interface. Import, do not modify, `review_hashi_text`, `review_md`. `headings()` wraps `hashi_headings` to follow Hashi 0.34.4: strip one trailing `\r` per line before parsing, then drop headings inside the frontmatter span; do not blank frontmatter lines (the fence mask runs over all lines). `section_end` gets the heading index and `cut_at_rule=False`. `bare()` duplicates and the whole-note `block_present` are deliberate conservative choices, named in the WHY page. Write `docs/tomo/scripts/lib/hashi_anchor.md` first (why a mirror, why exact bytes, why never `splitlines`).
  4. **Validate:** prove each test RED by mutating its target (stop skipping frontmatter, use `splitlines`, drop `bare`, flip the fence parity). ruff clean. `/review`'s two suites green unedited.
  5. **Success:**
     - Missing and duplicate headings are detected the way Hashi resolves them `[ref: PRD/F2-AC3, F2-AC4, F2-AC5]`.
     - Draft checks name blank, present, structure-breaking and Templater text `[ref: PRD/F3-AC6, F3-AC7, F3-AC8]`.
     - The fingerprint matches Hashi's vectors `[ref: PRD/F5-AC1, F5-AC2; SDD/ADR-2]`.

- [x] **T1.2 Stage state: `lib/amend_meta.py`** `[activity: backend-api]` `[parallel: true]`

  1. **Prime:** `lib/note_meta.py` (`draw_stem` 89, `_STR_FIELDS` 47, `mark_step_done/failed` 179-191, `list_stages` 238), `lib/note_io.py` `atomic_write_text`, `lib/staged_delivery.py` (what `StagedDelivery` needs from `meta`). `[ref: SDD/Application Data Models; AmendMeta]` `[ref: SDD/Data Storage Changes]`
  2. **Test:** `tests/test_amend_meta.py`: round-trip of every `AmendMeta` field; `frozen()` after any step; stage root is `tomo-tmp/amend/` and never lists `tomo-tmp/note/` folders; listing skips folders without a readable `meta.json` and reports them as stale; `meta.json` holds no note text (a marker in the source note never appears in it); `frozen()` is true after a recorded `failed_step`; `remove_stage` on a missing directory is a no-op; a failing `write_meta` leaves no partial `meta.json`.
  3. **Implement:** `tomo/scripts/lib/amend_meta.py` (`# version: 0.1.0`) with a file-level WHY docstring, `AmendMeta` (`frozen()` = `steps_done` or `failed_step` in the amend steps, as `note_meta.is_frozen`), `stage_dir`, `read_meta`, `write_meta`, `list_stages`, `remove_stage`, reusing `draw_stem` and `atomic_write_text`. WHY page `docs/tomo/scripts/lib/amend_meta.md` first.
  4. **Validate:** RED by reverting each behaviour; ruff clean; `tests/test_note_*` green (no `/note` change).
  5. **Success:** kept drafts are listable by target, heading and time, separate from `/note` `[ref: PRD/F6-AC2]`; the stage carries no note text `[ref: SDD/System-Wide Patterns; privacy]`.

- [x] **T1.3 Set, readable file and view: `lib/amend_set.py`** `[activity: backend-api]`

  1. **Prime:** `lib/note_actions.py` `build_note_instruction_set` (60-69), `note-instructions.py` `_payloads` (429-438), `lib/render_md.py` `render_instructions_md` (1001) with its `insert_under_marker` (319-341) and `replace_section` (343-358) blocks and tomo block (605-625), `lib/staged_delivery.py` `stable_block` (60), `lib/doc_frontmatter.py` `merge_tomo_block_into_markdown` (177), `lib/review_section_plan.py` `blank_after`. `[ref: SDD/Internal API Changes; wire]` `[ref: SDD/User Interface & UX]`
  2. **Test:** `tests/test_amend_set.py`:
     - insert: exactly one action `I01`, `anchor.type == "heading"`, placement `inside|before`, `content` ends with the blank line rule; never `after`.
     - replace: carries `expected_section_sha256` equal to `hashi_anchor.section_fingerprint` of the note as read.
     - envelope: `schema_version` from `wire_schema_version`, `md_peer == "<stem>_instructions"`.
     - readable file: `tomo.sources == []` for every kind; the target path never appears in `tomo.sources`; the old section text and the fingerprint never appear in the `.md`; a "this file is a view" line is present.
     - view text: header line (target, heading, placement in words, inbox names); `diff` fence with `+ ` for new and `- ` for removed lines; replace adds the subsection notice.
  3. **Implement:** `tomo/scripts/lib/amend_set.py` (`# version: 0.1.0`, file-level WHY docstring): `build_action`, `build_set`, `render_readable`, `render_view`. Reuse `render_instructions_md` and `stable_block(..., sources=[])`. WHY page `docs/tomo/scripts/lib/amend_set.md` first.
  4. **Validate:** RED by putting the target into `sources`, dropping the fingerprint and echoing old text; add `lib/amend_set.py` to the no-literal-`schema_version` producer list in `tests/test_046_t6_1_wire_v4.py`; ruff clean.
  5. **Success:**
     - One change, target never named for cleanup `[ref: PRD/F4-AC1, F4-AC3]`.
     - No old section text in the inbox files `[ref: PRD/F5-AC3]`.
     - The view marks new and removed text and the subsection rule `[ref: PRD/F3-AC2, F3-AC3]`.

- [x] **T1.F Phase 1 drift fixes** `[activity: backend-api]` `[ref: SDD/User Interface & UX; SDD/Implementation Gotchas]`

  - Added after the Phase 1 drift check (owner: fix impl + update spec). The approval view's diff fence is longer than any backtick run in the section (`render_helpers.fence_for`); one JS_WS line/blank helper set in `hashi_anchor` (`hashi_lines`, `is_blank`, `block_lines`) is used by the presence check, the blank finding and the emitted block. Commit 90b7aa5e; spec and code-quality review PASS.

- [x] **T1.4 Phase Validation** `[activity: validate]`

  - Run `tests/test_hashi_anchor.py`, `tests/test_amend_meta.py`, `tests/test_amend_set.py`, `tests/test_review_instructions.py`, `tests/test_review_section_plan.py` in one pytest invocation, then the full suite. ruff clean. Each new module carries `# version:` and a WHY page. No file under `tomo/dot_claude` changed.
