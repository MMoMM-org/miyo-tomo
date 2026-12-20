---
title: "Phase 1: Client and shared cause reader"
status: completed
version: "1.0"
phase: 1
---

# Phase 1: Client and shared cause reader

## Phase Context

**GATE**: Read all referenced files before starting this phase.

**Specification References**:
- `[ref: SDD/Architecture Decisions; ADR-1, ADR-2, ADR-5]`
- `[ref: SDD/Interface Specifications/Internal API Changes]`
- `[ref: SDD/Implementation Examples; traced table, test example]`
- `[ref: SDD/Runtime View/Error Handling]`

**Key Decisions**:
- ADR-1: the client parses the error text once and raises `KadoConflictError` on a parsed `code == "CONFLICT"`, before the "not found" heuristic. In this phase `KadoConcurrencyError` **stays**, so that callers keep working until they have moved. It is removed in T3.3.
- ADR-2: the cause and the retry rule live only in `kado_conflict.py`.
- ADR-5: the test helper feeds Kado's real JSON-RPC error body through `_parse_rpc_response`.

**Dependencies**:
- None. T1.1 before T1.2, because the module imports the new class.

---

## Tasks

This phase gives every caller a typed conflict with Kado's cause, and the one place that interprets it.

- [x] **T1.1 Typed conflict in the client, and the test payload helper** `[activity: backend-api]`

  1. **Prime:** read `tomo/scripts/lib/kado_client.py`: exceptions (40-76), `_parse_rpc_response` (920-974), `write_frontmatter` (447-500). Read the Kado payload shape and the messages as of 1.5.0 (SDD External APIs; research report). Read `tests/test_kado_client_frontmatter.py`. `[ref: SDD/ADR-1]` `[ref: SDD/Internal API Changes; kado_client.py]`
  2. **Test:** write `tests/kado_conflict_payloads.py` (`KADO_MESSAGES`, `conflict_body(reason)`, `conflict_error(reason, tool)`) and `tests/test_kado_client_conflict.py`:
     - A CONFLICT body with each of the five reasons gives a `KadoConflictError` with `.code == "CONFLICT"` and that `.reason`.
     - Without `reason`, or with a non-string `reason`, it gives a `KadoConflictError` with `.reason is None`.
     - A CONFLICT whose message contains "not found" is still a `KadoConflictError` (parse order).
     - VALIDATION_ERROR with the message "… mismatch …", IO_ERROR "CONFLICT while writing", and non-JSON text holding `"code":"CONFLICT"` give a `KadoToolError` that is not a `KadoConflictError`. `.code` is the parsed code or None.
     - `write_note`, `write_file`, `write_frontmatter` and `_call_tool("kado-delete", …)`, each driven by a mocked transport returning the body, raise `KadoConflictError`.
     - `str(exc)` keeps the form `"<tool> returned an error: <text>"`.
  3. **Implement:** in `kado_client.py`:
     - Add `KadoToolError.code`, then `KadoConflictError(KadoToolError)` with `.reason`.
     - In `_parse_rpc_response`, try `json.loads` on the error text. If it gives a dict with `code == "CONFLICT"`, raise `KadoConflictError`. Otherwise keep the existing "not found" check and `KadoToolError`, now with `.code`.
     - Leave `KadoConcurrencyError` and the `write_frontmatter` promotion as they are until T3.3.
     - Bump the version and update `docs/tomo/scripts/lib/kado_client.md` (why: Kado's message is not a contract; the dead promotion).
  4. **Validate:**
     - Prove the new tests RED by reverting the `_parse_rpc_response` change.
     - Full client test files green. ruff clean.
     - `kado_client.py` grows by no more than 25 lines.
  5. **Success:**
     - The client exposes conflict and cause on every write method `[ref: PRD/F1-AC4]`.
     - Non-conflicts are never conflicts `[ref: PRD/F1-AC3]`.

- [x] **T1.2 Shared cause reader `kado_conflict.py`** `[activity: backend-api]`

  1. **Prime:** `[ref: SDD/Internal API Changes; kado_conflict.py]` `[ref: SDD/Implementation Examples; traced table]`
  2. **Test:** `tests/test_kado_conflict.py`:
     - `cause_of` returns each of the five values verbatim.
     - It returns `unknown` for None, `"new-thing"` and `""`.
     - `CAUSES` is exactly the five values.
     - `retries` is true for modified-mismatch, heading-moved and unknown, and false for editor-unsaved, already-exists and modified-required.
     - Errors are built only through `conflict_error`.
  3. **Implement:**
     - Create `tomo/scripts/lib/kado_conflict.py` with `CAUSES`, `UNKNOWN`, `cause_of` and `retries`, under 60 lines, with a header comment on why the file exists and `# version: 0.1.0`.
     - Write `docs/tomo/scripts/lib/kado_conflict.md`: why the module exists, why unknown retries, and why there is no text fallback (owner decision, 2026-12-20).
  4. **Validate:** RED proof by mutating `retries` and dropping one value from `CAUSES`. ruff clean.
  5. **Success:**
     - One reader of the cause `[ref: PRD/F1-AC1]`.
     - Missing or unknown values are treated as changed since read `[ref: PRD/F1-AC2]`.

- [x] **T1.3 Phase Validation** `[activity: validate]`

  Run the full suite (`pytest tests -q --ignore=tests/ide_bridge`) and ruff. Every existing test is still green, because `KadoConcurrencyError` is untouched. Commit.
