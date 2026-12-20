---
title: "Kado conflicts recognised by their reason, and /review says what to do"
status: approved
version: "1.0"
date: "2026-12-20"
---

# Solution Design Document

## Validation Checklist

### CRITICAL GATES (Must Pass)

- [x] All required sections are complete
- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Architecture pattern is clearly stated with rationale
- [x] **All architecture decisions confirmed by user**
- [x] Every interface has specification

### QUALITY CHECKS (Should Pass)

- [x] All context sources are listed with relevance ratings
- [x] Project commands are discovered from actual project files
- [x] Constraints → Strategy → Design → Implementation path is logical
- [x] Every component in diagram has directory mapping
- [x] Error handling covers all error types
- [x] Quality requirements are specific and measurable
- [x] Component names consistent across diagrams
- [x] A developer could implement from this design
- [x] Implementation examples use actual schema column names (not pseudocode), verified against migration files
- [x] Complex queries include traced walkthroughs with example data showing how the logic evaluates

---

## Output Schema

### SDD Status Report

| Field | Value |
|-------|-------|
| specId | 050-kado-conflict-reason |
| architecture | see below |
| sections | all COMPLETE |
| adrs | ADR-1 to ADR-5 CONFIRMED |
| validationPassed | 15 |
| validationPending | 0 |
| nextSteps | Decomposition (classifier) |

### ArchitectureSummary

| Field | Value |
|-------|-------|
| pattern | Structured error at the client boundary, plus one shared policy module consulted by every caller |
| keyComponents | `KadoConflictError` (kado_client), `kado_conflict` (cause + retry policy), `review_kado_conflict` (cause → /review name), callers (state-promoter, kado-write-file, strip-tomo-frontmatter, live_walk_kado, /review scripts), /review prose |
| externalIntegrations | Kado ≥ 1.5.0 MCP gateway (`CONFLICT` error payload) |

### SectionStatus

| Name | Status | Detail |
|------|--------|--------|
| Constraints | COMPLETE | |
| Implementation Context | COMPLETE | |
| Solution Strategy | COMPLETE | |
| Building Block View | COMPLETE | |
| Runtime View | COMPLETE | Traced walkthroughs for the cause mapping |
| Deployment View | COMPLETE | update-tomo sync only |
| Cross-Cutting Concepts | COMPLETE | |
| Architecture Decisions | COMPLETE | ADR-1 to ADR-4 confirmed 2026-12-20; ADR-5 with the SDD |
| Quality Requirements | COMPLETE | |
| Acceptance Criteria | COMPLETE | 22 PRD criteria traced |
| Risks and Technical Debt | COMPLETE | |
| Glossary | COMPLETE | |

### ADRStatus

| ID | Name | Status |
|----|------|--------|
| ADR-1 | `KadoConflictError` replaces `KadoConcurrencyError` | CONFIRMED |
| ADR-2 | Shared module `kado_conflict.py` for the cause and the retry rule | CONFIRMED |
| ADR-3 | /review reports four Tomo names in one `conflict` field | CONFIRMED |
| ADR-4 | Kado version warning (former F6) dropped to Won't Have | CONFIRMED |
| ADR-5 | Test conflicts are built through the real client parser from Kado's real payload | CONFIRMED |

---

## Constraints

- **CON-1:** Python 3 standard library only in `tomo/scripts` (runs inside the Tomo container); bash 3.2 for shell. No new dependency.
- **CON-2:** Runtime prose in `tomo/dot_claude` holds only imperatives. Each decision's reason is written to `docs/tomo/<mirrored-path>.md` **before** prose is stripped or changed (repo CLAUDE.md). Every edited managed file bumps its `# version:` header (`update-tomo.sh` is version-gated). Skill files are edited through `tcs-helper:skill-author` (authoring rules).
- **CON-3:** No eval-gated file is touched: `synthesis-conductor.md`, `suggestion-conductor.md`, `suggest-handling/SKILL.md`, `inbox.md`, `settings.json`. The state-promoter exit codes that `synthesis-conductor.md` reads (0 / 1 / 2) keep their meaning.
- **CON-4:** Outputs carry the error class name, Kado's code and a cause name only, never Kado's message text (PRD F1-AC5; spec 045 rule; MiYo Constitution L2).
- **CON-5:** Kado ≥ 1.5.0 is assumed. There is no message-text fallback (owner decision, 2026-12-20).

## Implementation Context

### Required Context Sources

#### Documentation Context
```yaml
- doc: docs/XDD/specs/050-kado-conflict-reason/requirements.md
  relevance: HIGH
  why: "22 criteria this design traces"
- doc: _inbox/from-kado/2026-12-10_kado-to-tomo_conflict-reason-shipped.md
  relevance: HIGH
  why: "Kado's announcement of the reason field and client guidance"
- doc: /Volumes/Moon/Coding/MiYo/Kado/docs/api-reference.md ("Conflict reasons", line ~1993; line 413, 532, 1969)
  relevance: HIGH
  why: "Kado's documented contract: branch on reason, never on message"
- doc: docs/tomo/scripts/lib/review_kado_conflict.md
  relevance: HIGH
  why: "Why /review names conflicts the way it does today (spec 045 ADR-11, P6 live walk)"
- doc: docs/tomo/scripts/review-instructions.md, docs/tomo/scripts/lib/review_discard.md
  relevance: MEDIUM
  why: "Rationale for the deliver/drop/discard outcomes this spec extends"
- doc: evals/README.md
  relevance: MEDIUM
  why: "Which files are eval-gated (CON-3)"
```

#### Code Context
```yaml
- file: tomo/scripts/lib/kado_client.py
  relevance: HIGH
  why: "_parse_rpc_response (920-974) builds every tool exception; write_frontmatter (496-499) holds the dead promotion; KadoConcurrencyError (75)"
- file: tomo/scripts/lib/review_kado_conflict.py
  relevance: HIGH
  why: "is_conflict / conflict_reason / error_of: the message-text matching this spec removes"
- file: tomo/scripts/lib/review_instructions_deliver.py
  relevance: HIGH
  why: "_mark_document (39-55) and _overwrite_step (58-77): the deliver conflict points"
- file: tomo/scripts/review-instructions.py
  relevance: HIGH
  why: "drop (150-180) and the output-contract docstring (25-60)"
- file: tomo/scripts/review-doc.py, tomo/scripts/lib/review_discard.py
  relevance: HIGH
  why: "write/replace stopped output (write_error, 255-259), discard (59-67), output-contract docstring (45-70)"
- file: tomo/scripts/lib/staged_delivery.py
  relevance: MEDIUM
  why: "DeliveryStop.reason: set by the caller, never stored in meta.json"
- file: tomo/scripts/state-promoter.py
  relevance: HIGH
  why: "flip_state + _handle_concurrency_retry (95-158), _cli_flip exit 2 (184-211)"
- file: tomo/scripts/kado-write-file.py
  relevance: HIGH
  why: "_is_concurrency_conflict (69-79), exit 4 (193-202)"
- file: scripts/strip-tomo-frontmatter.py
  relevance: MEDIUM
  why: "a fifth KadoConcurrencyError user (retry once, 170-185)"
- file: scripts/lib/live_walk_kado.py
  relevance: HIGH
  why: "_delete_note (246-257), _update (342-366): retry loops; its FakeKado already emits reason"
- file: tomo/dot_claude/skills/periodic-review/reference/pass2.md, tomo/dot_claude/skills/periodic-review/SKILL.md
  relevance: HIGH
  why: "the prose that turns outcomes into sentences (pass2.md:85, 101-102; SKILL.md:51, 160)"
- file: tomo/dot_claude/skills/kado-write-patterns/SKILL.md
  relevance: MEDIUM
  why: "teaches except KadoConcurrencyError and exit codes 0-3 (77, 103, 178-200)"
- file: tests/note_fake_vault.py, tests/review_deliver_helpers.py, tests/test_review_deliver_report.py, tests/test_review_doc_discard.py, tests/test_046_t6_3_resume_stored_payloads.py, tests/test_kado_client_frontmatter.py, tests/test_kado_write_file.py, tests/test_state_promoter.py, tests/test_live_walk_kado.py, tests/test_review_skill_pass2.py, tests/test_review_skill_contract.py
  relevance: HIGH
  why: "fakes with invented message texts, and prose pins that change with the prose"
```

#### External APIs
```yaml
- service: Kado (MiYo MCP gateway) >= 1.5.0
  doc: Kado repo src/mcp/response-mapper.ts:140-148, src/types/canonical.ts:489-516, src/core/concurrency-guard.ts
  relevance: HIGH
  why: "CONFLICT payload shape and the closed reason set"
```

### Implementation Boundaries

- **Must Preserve:**
  - state-promoter exit codes 0 / 1 / 2 and their meaning for `synthesis-conductor.md`.
  - `kado-write-file.py` exits 0 / 1 / 2 / 3.
  - Every `/review` status and problem name (`doc-changed`, `kado-write-failed`, `set-changed`, …).
  - The resume behaviour of a stopped `/review` delivery.
  - `KadoNotFoundError` for Kado's NOT_FOUND.
- **Can Modify:**
  - Exception classes in `kado_client.py`.
  - `review_kado_conflict.py` entirely.
  - The `/review` stopped-output field carrying the conflict: `reason` becomes `conflict`.
  - The prose branches in `pass2.md` and `periodic-review/SKILL.md`.
  - The test fakes.
- **Must Not Touch:** eval-gated files (CON-3), `/note` and `/inbox` user messages (PRD Won't Have), Kado.

### External Interfaces

#### System Context Diagram

```mermaid
graph LR
    U[Reviewer] -->|/review| P[periodic-review prose]
    P --> RS[review scripts]
    RS --> C[kado_client]
    SP[state-promoter] --> C
    KW[kado-write-file] --> C
    ST[strip-tomo-frontmatter] --> C
    LW[live_walk_kado] --> C
    C -->|MCP tools/call| K[(Kado >= 1.5.0)]
    K -->|isError + CONFLICT JSON| C
    C -->|KadoConflictError .code .reason| RS & SP & KW & ST & LW
    RS & SP & KW & ST & LW -->|cause_of / retries| KC[kado_conflict]
    RS -->|conflict_name| RKC[review_kado_conflict]
```

#### Interface Specifications

```yaml
# Inbound (what Tomo receives from Kado), Kado >= 1.5.0
kado_tool_error:
  transport: JSON-RPC result with isError: true
  content[0].text: JSON string
  conflict_payload:
    code: "CONFLICT"
    reason: "modified-mismatch | modified-required | editor-unsaved | heading-moved | already-exists"
    message: "free text, NOT a contract"
    _hints: "[{do?, with?, why}] (ignored by Tomo)"
  non_conflict_payload: {code: "<UPPER_TOKEN>", message: "..."}   # never has reason
```

### Project Commands

```bash
# Tests (host, venv)
./venv/bin/python -m pytest tests -q --ignore=tests/ide_bridge
# Lint
./venv/bin/ruff check tomo/scripts scripts tests
# Sync to the dev instance before a live check (never tomo-privat)
scripts/update-tomo.sh --instance tomo-instance
```

## Solution Strategy

- **Architecture pattern:** parse once at the boundary, decide in one place.
  - The client turns Kado's CONFLICT payload into a typed exception carrying the structured `code` and `reason`.
  - One small policy module answers the only two questions callers ask: what is the cause, and does a re-read retry help?
  - `/review` adds a single translation from cause to its four user-facing names.
- **Integration approach:** every existing conflict site switches from message-text matching to the typed exception plus the policy module. No caller parses `str(exc)` any more.
- **Justification:**
  - Kado says its message text is not a contract. Today's text match is already dead in two places.
  - A typed exception is checkable by `isinstance`, and its fields can be tested without string fixtures.
  - The policy in one module keeps the retry rule from drifting between five callers.
- **Key decisions:** ADR-1 to ADR-5.

## Building Block View

### Components

```mermaid
graph TD
    subgraph client [tomo/scripts/lib/kado_client.py]
      PR[_parse_rpc_response] -->|code == CONFLICT| KCE[KadoConflictError .code .reason]
      PR -->|other isError| KTE[KadoToolError .code]
    end
    KC[kado_conflict.py: CAUSES, UNKNOWN, cause_of, retries]
    RKC[review_kado_conflict.py: is_conflict, conflict_name, error_of]
    KCE --> KC
    KC --> RKC
    KC --> SP[state-promoter.py]
    KC --> KW[kado-write-file.py]
    KC --> ST[strip-tomo-frontmatter.py]
    KC --> LW[live_walk_kado.py]
    RKC --> RID[review_instructions_deliver.py]
    RKC --> RI[review-instructions.py drop]
    RKC --> RD[review_discard.py]
    RKC --> RDOC[review-doc.py write/replace]
    RID & RI & RD & RDOC -->|conflict field| PROSE[pass2.md / periodic-review SKILL.md]
```

**Responsibility matrix:** each PRD criterion has exactly one owner.

| Component | Owns |
|---|---|
| `kado_client` (`_parse_rpc_response`, `KadoConflictError`) | F1-AC3, F1-AC4 |
| `kado_conflict` | F1-AC1 (the only cause reader), F1-AC2 (missing/unknown → `unknown`, retried like changed since read) |
| `review_kado_conflict` | F1-AC5 (names only, never message), the cause → /review name mapping used by F4 |
| `state-promoter` | F2-AC1, F2-AC2 |
| `live_walk_kado` | F2-AC3, F2-AC4 |
| `kado-write-file` | F3-AC1, F3-AC2 |
| `kado-write-patterns/SKILL.md` | F3-AC3, F5-AC3 |
| /review scripts (`review_instructions_deliver`, `review-instructions` drop, `review_discard`, `review-doc`) | F4-AC1 (a `conflict` on every stopped output from a conflict), F4-AC6, F4-AC7 |
| /review prose (`pass2.md`, `periodic-review/SKILL.md`) | F4-AC2 to F4-AC5 (sentence + choices per name) |
| user docs (`README.md`, `docs/troubleshooting.md`, `docs/vault-compatibility.md`, `docs/workflows/review.md`) | F5-AC1, F5-AC2 |
| `scripts/strip-tomo-frontmatter.py` | no PRD criterion. Follows ADR-1 (it uses the removed class). Retries only where `retries(cause)` |

### Directory Map

```
tomo/scripts/lib/
├── kado_client.py                 # MODIFY: KadoConflictError; KadoToolError.code; parse CONFLICT before "not found"; remove KadoConcurrencyError and write_frontmatter's promotion
├── kado_conflict.py               # NEW: CAUSES, UNKNOWN, cause_of(exc), retries(cause)
├── review_kado_conflict.py        # MODIFY: is_conflict = isinstance; conflict_name(exc) → 4 names; error_of from exc.code; drop text phrases and the "code":"CONFLICT" substring fallback
├── review_instructions_deliver.py # MODIFY: _mark_document and _overwrite_step set the stop's conflict name
├── review_discard.py              # MODIFY: conflict = conflict_name(exc)
└── staged_delivery.py             # unchanged (DeliveryStop.reason stays the caller's field)
tomo/scripts/
├── review-instructions.py         # MODIFY: deliver stopped output key reason → conflict; drop adds conflict; docstring contract
├── review-doc.py                  # MODIFY: write/replace stopped output adds conflict; docstring contract
├── state-promoter.py              # MODIFY: KadoConflictError + retries(); non-retry conflict → exit 1 with cause line
└── kado-write-file.py             # MODIFY: every KadoConflictError → exit 4, stderr names the cause
scripts/
├── strip-tomo-frontmatter.py      # MODIFY: KadoConflictError + retries()
└── lib/live_walk_kado.py          # MODIFY: retry only where retries(cause); error carries cause
tomo/dot_claude/skills/
├── periodic-review/reference/pass2.md   # MODIFY (+version): deliver and drop branch on conflict
├── periodic-review/SKILL.md             # MODIFY (+version): discard and write branch on conflict
└── kado-write-patterns/SKILL.md         # MODIFY (+version): KadoConflictError example; exit 4
docs/tomo/…                        # mirrors: kado_conflict.md NEW; kado_client, review_kado_conflict, review-instructions, review-doc, review_discard, state-promoter, kado-write-file, pass2, periodic-review SKILL, kado-write-patterns MODIFY
README.md, docs/troubleshooting.md, docs/vault-compatibility.md, docs/workflows/review.md   # MODIFY (F5)
docs/XDD/backlog.md                # MODIFY: /note+/inbox cause messages; not-found/FORBIDDEN text matching; Kado version warning
tests/
├── kado_conflict_payloads.py      # NEW: Kado's real payloads + errors built through _parse_rpc_response
├── test_kado_conflict.py          # NEW
└── (existing tests and fakes)     # MODIFY: fakes raise via the helper; pins follow the prose
```

### Interface Specifications

#### Interface Documentation References
```yaml
- doc: /Volumes/Moon/Coding/MiYo/Kado/docs/api-reference.md
  sections: ["Conflict reasons", "Error Reference"]
  relevance: HIGH
- doc: tomo/scripts/review-instructions.py, tomo/scripts/review-doc.py (module docstrings)
  sections: [output contracts]
  relevance: HIGH
```

#### Data Storage Changes
None. `meta.json` never stores the conflict (`DeliveryStop.reason` is computed at the stop and only printed). No vault format changes.

#### Internal API Changes

```yaml
# kado_client.py
class KadoToolError(KadoError):
  attributes:
    code: "Optional[str]: Kado's error code from the parsed payload, None when the text is not a JSON object with a string code"
class KadoConflictError(KadoToolError):
  raised_when: "isError and payload.code == 'CONFLICT'; checked BEFORE the 'not found' text heuristic"
  attributes:
    code: "'CONFLICT'"
    reason: "Optional[str]: payload.reason when it is a string, else None (verbatim, unvalidated)"
  str(): "'<tool> returned an error: <payload text>' (unchanged form)"
removed: [KadoConcurrencyError, "write_frontmatter's expectedModified/mismatch promotion"]

# kado_conflict.py (NEW)
CAUSES: "frozenset of the five Kado values"
UNKNOWN: "'unknown'"
cause_of(exc: KadoConflictError) -> str: "exc.reason when in CAUSES, else UNKNOWN"
retries(cause: str) -> bool: "True for modified-mismatch, heading-moved, unknown"

# review_kado_conflict.py
is_conflict(exc: KadoError) -> bool: "isinstance(exc, KadoConflictError)"
conflict_name(exc: KadoConflictError) -> str:
  editor-unsaved: open-unsaved
  modified-mismatch | heading-moved | unknown: changed-since-read
  already-exists: name-taken
  modified-required: guard-missing
error_of(exc: KadoError) -> dict: "{kind, code?}, code from exc.code when it is a closed uppercase token"
removed: [conflict_reason, tool_error_payload, tool_error_code, EDITOR_PHRASE, GUARD_PHRASE, UNKNOWN_CONFLICT]

# Script output contracts (stdout JSON)
review-instructions deliver, status stopped:
  before: "problems [doc-changed|kado-write-failed], reason? open-unsaved|changed-since-read|unknown (doc-changed only)"
  after:  "problems [doc-changed|kado-write-failed], conflict? open-unsaved|changed-since-read|name-taken|guard-missing (whenever the failed write was refused by a conflict, at any step)"
review-instructions drop, status stopped:
  after: "problems [set-changed|kado-write-failed], error {kind}, conflict? <4 names> (whenever a conflict)"
review-doc write / replace --confirm, status stopped:
  after: "problems [kado-write-failed], error {kind, code?}, conflict? <4 names> (whenever a conflict)"
review-doc discard, status stopped reason doc-changed:
  after: "conflict <4 names>"
state-promoter flip (exit codes):
  0: flipped, or a retried conflict found the state already flipped
  1: "error, including a conflict whose cause is not retried; stderr: 'state-promoter: conflict (<cause>) on <path>'"
  2: "a retried conflict refused again (persistent)"
kado-write-file.py (exit codes):
  4: "any KadoConflictError; stderr: 'error: kado-write operation=<op>: conflict (<cause>) on the vault path'"
live_walk_kado (result error):
  conflict: "{kind: KadoConflictError, code: CONFLICT, cause: <cause>}"
```

#### Application Data Models
```pseudocode
ENTITY: KadoConflictError (MODIFIED from KadoConcurrencyError)
  FIELDS: code = "CONFLICT", reason: str | None
  BEHAVIORS: none (data only)

ENTITY: /review conflict name (NEW vocabulary, four values)
  VALUES: open-unsaved, changed-since-read, name-taken, guard-missing
```

#### Integration Points
```yaml
Kado:
  - id: kado
    type: MCP over HTTP (JSON-RPC)
    data_flow: "Kado → Tomo: CONFLICT payload with reason"
    note: "Tomo reads only code and reason; message and _hints are ignored"
synthesis-conductor (eval-gated, unchanged):
  - reads state-promoter exit codes 0/1/2; their meaning is preserved (CON-3)
```

### Implementation Examples

#### Example: cause → retry → /review name (traced)

| Kado payload `reason` | `cause_of` | `retries` | state-promoter | live walk | `/review` `conflict` | Choices (prose) |
|---|---|---|---|---|---|---|
| `modified-mismatch` | modified-mismatch | yes | re-read, flip once more → 0 or 2 | retry, ≤ 3 attempts | changed-since-read | Retry · Drop · Abort |
| `heading-moved` | heading-moved | yes | (cannot occur on frontmatter) | retry | changed-since-read | Retry · Drop · Abort |
| missing / `"new-thing"` / `42` | unknown | yes | as mismatch | retry | changed-since-read | Retry · Drop · Abort |
| `editor-unsaved` | editor-unsaved | no | (cannot occur on frontmatter) → exit 1 | stop at once | open-unsaved | Retry · Drop · Abort (after save/close) |
| `already-exists` | already-exists | no | exit 1 | stop at once | name-taken | Drop · Abort |
| `modified-required` | modified-required | no | exit 1 | stop at once | guard-missing | Drop · Abort |

Walkthrough with real data. A `/review` deliver writes the document mark under `modified 1766000000000`, while the user has the note open with unsaved edits.
1. Kado answers `{"jsonrpc":"2.0","id":7,"result":{"isError":true,"content":[{"type":"text","text":"{\"code\":\"CONFLICT\",\"reason\":\"editor-unsaved\",\"message\":\"File 100 Inbox/2026-W51 Review.md is open in the editor with unsaved changes. …\",\"_hints\":[{\"why\":\"…\"}]}"}]}}`.
2. `_parse_rpc_response` loads the text as a JSON object with `code == "CONFLICT"`, so it raises `KadoConflictError(code="CONFLICT", reason="editor-unsaved")`. "not found" is never tested.
3. `_mark_document` catches it: `is_conflict` is true, so `stop.status = doc-changed` and `stop.reason = conflict_name(exc) = "open-unsaved"`.
4. deliver prints `{"status":"stopped",…,"failed_step":"doc_mark","problems":["doc-changed"],"conflict":"open-unsaved"}`.
5. `pass2.md` looks up `conflict` `open-unsaved` and shows the save/close/2 s sentence, with Retry · Drop · Abort.

#### Test Examples as Interface Documentation
```python
# tests/kado_conflict_payloads.py: the one way tests build a conflict
def conflict_error(reason, tool="kado-write"):
    """A KadoConflictError produced by the real _parse_rpc_response from Kado's real payload."""
    body = {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [
        {"type": "text", "text": json.dumps({"code": "CONFLICT", "reason": reason,
                                             "message": KADO_MESSAGES[reason]})}]}}
    try:
        _parse_rpc_response(json.dumps(body), tool)
    except KadoConflictError as exc:
        return exc
```
`KADO_MESSAGES` holds Kado's messages verbatim as of 1.5.0 (research 2026-12-20). They are kept only to prove that no decision reads them.

## Runtime View

### Primary Flow

#### Primary Flow: /review deliver refused by a conflict
1. The user chooses Deliver. `review-instructions.py deliver` runs its steps.
2. A write raises `KadoConflictError`. A set step goes through `_overwrite_step`; the last step through `_mark_document`.
3. The step records `failed_step`. The stop's `reason` attribute is set to `conflict_name(exc)`. `doc_mark` keeps problem `doc-changed`; set steps keep `kado-write-failed`.
4. `_stop_output` prints `conflict` from the stop's attribute.
5. The prose branches on `conflict` (sentence + choices). Retry reruns deliver, which re-reads the document and the set before writing.

```mermaid
sequenceDiagram
    actor User
    participant Prose as pass2.md
    participant RI as review-instructions deliver
    participant C as kado_client
    participant K as Kado
    User->>Prose: Deliver
    Prose->>RI: deliver --stem
    RI->>C: write_note(doc, expected_modified)
    C->>K: tools/call kado-write
    K-->>C: isError, {code CONFLICT, reason editor-unsaved}
    C-->>RI: KadoConflictError(reason=editor-unsaved)
    RI-->>Prose: stopped, problems [doc-changed], conflict open-unsaved
    Prose-->>User: save/close or wait ~2 s · 1 Retry · 2 Drop · 3 Abort
```

### Error Handling

| Error | Where it is decided | Handling |
|---|---|---|
| CONFLICT with a known reason | `kado_conflict.cause_of` | per the traced table |
| CONFLICT without a reason, or with an unknown value | `cause_of` → `unknown` | like modified-mismatch (F1-AC2) |
| isError whose text is not JSON, or JSON without a string `code` | client | `KadoToolError` with `code None`. The "not found" heuristic still applies (out of scope, backlog) |
| non-CONFLICT error whose message says "CONFLICT"/"mismatch"/"unsaved" | client | never a `KadoConflictError` (F1-AC3); the old substring fallback is removed |
| a retried conflict refused again | state-promoter | exit 2 (persistent). live walk: `ok false` after 3 attempts |
| any other KadoError | every caller | unchanged |

### Complex Logic
Covered by the traced table above. No other branching logic.

## Deployment View

No change to deployment. `update-tomo.sh --instance <name>` copies the changed scripts and the version-bumped skills into an instance. `scripts/` (strip-tomo-frontmatter, live_walk_kado) runs on the host from the repo. The documented minimum Kado version is 1.5.0.

## Cross-Cutting Concepts

### Pattern Documentation
```yaml
- pattern: "structured exception at the client boundary"
  relevance: HIGH
  why: "kado_client already maps NOT_FOUND to its own class; CONFLICT gets the same treatment, by code instead of by text"
- pattern: "WHY in docs/tomo mirror, imperatives in runtime prose"
  relevance: HIGH
  why: "repo CLAUDE.md; every prose change records its reason first"
- pattern: "prose pins match exactly once"
  relevance: MEDIUM
  why: "tests/test_review_skill_pass2.py and test_review_skill_contract.py pin the sentences; they change in the same task as the prose"
```

### User Interface & UX
The text the user reads comes from the PRD's Feature 4 table, rendered by the prose. Rules:
- one sentence per conflict name, never Kado's message;
- the choice list per name (no Retry for name-taken and guard-missing);
- a step without Drop (discard, write, replace) keeps its own choices, minus Retry where the table removes it.

### System-Wide Patterns
- **Privacy:** outputs gain one closed name (`conflict` / `cause`); no message text anywhere (CON-4).
- **Logging:** stderr lines name the class and the cause only.

## Architecture Decisions

- [x] **ADR-1: `KadoConflictError` replaces `KadoConcurrencyError`**
  - Choice: `_parse_rpc_response` parses the tool-error text once. On `code == "CONFLICT"` it raises `KadoConflictError(KadoToolError)` carrying `.code` and `.reason`, before the "not found" heuristic. `KadoToolError` gains `.code`. `KadoConcurrencyError` and `write_frontmatter`'s text promotion are removed, and all five users move.
  - Rationale: every write method (note, file, frontmatter, delete via `_call_tool`) raises the same typed conflict. The promotion never matched a Kado message.
  - Trade-offs: a breaking rename for any out-of-tree code catching `KadoConcurrencyError`. There is none outside this repo.
  - User confirmed: **Yes** (2026-12-20)

- [x] **ADR-2: shared module `tomo/scripts/lib/kado_conflict.py`**
  - Choice: the closed set, `cause_of` and `retries` live in one module of their own. `kado_client` only builds the exception.
  - Rationale: one SSoT for the retry rule across five callers. `kado_client.py` is already 1003 lines (MiYo Constitution L2, file size).
  - Trade-offs: one more module to sync into instances.
  - User confirmed: **Yes** (2026-12-20)

- [x] **ADR-3: /review reports four Tomo names in one `conflict` field**
  - Choice: `open-unsaved`, `changed-since-read` (also heading-moved and unknown), `name-taken`, `guard-missing`. They go in a `conflict` field on every `stopped` output caused by a conflict. Deliver's `reason` field is renamed `conflict`.
  - Rationale: one name per PRD table row, so the prose branches once per step. The prose stays independent of Kado's vocabulary. The field was never stored, so the rename cannot break a stage (F4-AC6).
  - Trade-offs: prose, docstring contracts and prose pins change together. A translation table lives in `review_kado_conflict`.
  - User confirmed: **Yes** (2026-12-20)

- [x] **ADR-4: no Kado version warning (former PRD F6)**
  - Choice: F6 moves to Won't Have, with a backlog entry. The docs state Kado ≥ 1.5.0.
  - Rationale: the client sends no MCP `initialize`, so a version read needs a new handshake for a Could feature.
  - Trade-offs: a user on Kado ≤ 1.4 sees "changed since read" for every conflict, without a hint why.
  - User confirmed: **Yes** (2026-12-20)

- [x] **ADR-5: test conflicts go through the real parser**
  - Choice: a helper `tests/kado_conflict_payloads.py` builds every test conflict by feeding Kado's real JSON-RPC error body (as of 1.5.0) through `_parse_rpc_response`. Fakes (`note_fake_vault`, `review_deliver_helpers`, `live_walk_kado`'s FakeKado, the state-promoter mocks) raise what it returns.
  - Rationale: the current fakes encode invented texts, which is exactly how the dead promotion stayed green. One builder ties every test to Kado's real shape.
  - Trade-offs: the fakes depend on the client parser. That's intended, because it is what production does.
  - User confirmed: **Yes** (confirmed with the SDD approval, 2026-12-20)

## Quality Requirements

- **Correctness:** 0 hits for Kado message phrases used in a decision in `tomo/scripts` and `scripts/lib`: `rg -n "unsaved changes|updated in the background|mismatch|already exists" tomo/scripts scripts/lib` shows no conflict-classification use (F1-AC1). The check is done once at the end of the work, with the full output read.
- **Regression proof:** the state-promoter retry, kado-write-file exit 4 and the live-walk stop on `editor-unsaved` each have a test that fails when the behaviour is removed (RED proven by reverting).
- **Compatibility:** the full suite passes (`pytest tests --ignore=tests/ide_bridge`). ruff is clean on touched files.
- **Size:** `kado_conflict.py` stays under 60 lines. `kado_client.py` does not grow by more than 25 lines.

## Acceptance Criteria

Each PRD criterion, and how the system meets it:

- **F1-AC1:** callers decide only via `kado_conflict.cause_of`. `rg` check in Quality Requirements.
- **F1-AC2:** `cause_of` returns `unknown` for a missing or unknown value, and `retries(unknown)` is true. Tests cover a missing key, `"new-thing"` and a non-string value.
- **F1-AC3:** `_parse_rpc_response` raises `KadoConflictError` only on parsed `code == "CONFLICT"`. Tests: VALIDATION_ERROR whose message says "mismatch", IO_ERROR "CONFLICT while writing", and non-JSON text holding `"code":"CONFLICT"` all → `KadoToolError`, not a conflict.
- **F1-AC4:** `write_note`, `write_file`, `write_frontmatter` and `_call_tool("kado-delete")` each raise `KadoConflictError` with `.reason`. One test per method.
- **F1-AC5:** `error_of`, `conflict_name`, stderr lines and the live-walk `cause` carry names only. A test asserts that Kado's message text appears in no output.
- **F2-AC1:** state-promoter on modified-mismatch or unknown: re-read; already flipped → exit 0; second refusal → exit 2. CLI tests through the helper.
- **F2-AC2:** state-promoter on editor-unsaved, already-exists or modified-required: no second write, exit 1, stderr names the cause.
- **F2-AC3:** live walk retries on modified-mismatch, heading-moved and unknown, at most 3 attempts.
- **F2-AC4:** live walk stops after the first refusal for editor-unsaved, already-exists and modified-required, with 0 re-reads after the refusal, and `error.cause` set.
- **F3-AC1:** kado-write-file: any `KadoConflictError` → exit 4, and stderr names the cause.
- **F3-AC2:** other `KadoError` → exit 1. `--no-overwrite` → exit 3 unchanged (existing tests).
- **F3-AC3:** `kado-write-patterns/SKILL.md` lists exits 0/1/2/3/4, with the action for 4.
- **F4-AC1:** a `conflict` field on the stopped outputs of deliver (doc_mark and set steps), drop (both writes), discard, and write/replace. One script test per step.
- **F4-AC2 to F4-AC5:** `pass2.md` and `periodic-review/SKILL.md` render the sentence and choices per name. Prose pins match each sentence exactly once.
- **F4-AC6:** a stage stopped by the pre-spec version (meta.json without any conflict) resumes. Test: a stored stage from `tests/test_046_t6_3_resume_stored_payloads.py`'s fixture, resumed under the new code.
- **F4-AC7:** outputs of non-refused steps are byte-identical to before. Existing tests unchanged and green.
- **F5-AC1, F5-AC2:** doc pages list the minimum version and the five causes with actions. Checked in review.
- **F5-AC3:** the frontmatter example in `kado-write-patterns` catches `KadoConflictError` and branches on `cause_of`.

## Risks and Technical Debt

### Known Technical Issues
- **`KadoConcurrencyError` never fires against real Kado** (research 2026-12-20). state-promoter crashes on a stale read today. This spec fixes it.
- `review_previous.py` FORBIDDEN detection and the client's "not found" detection still read message text. They are out of scope and go to the backlog.

### Technical Debt
- Test fakes encode invented Kado texts in several files. ADR-5 replaces them.
- `kado-write-patterns/SKILL.md` documents exit codes 0-3 only. Fixed here.

### Implementation Gotchas
- **Parse order in `_parse_rpc_response`:** test CONFLICT before the "not found" heuristic, and only on a parsed JSON object. Never by substring.
- **`DeliveryStop.reason` is shared with `/note`:** keep the attribute name and change only `/review`'s output key to `conflict`. `/note` never sets it.
- **Prose pins:** `test_review_skill_pass2.py:297-320` and `test_review_skill_contract.py:81` change in the same task as `pass2.md`. Run the delete-sentence sweep (memory: prose pins match exactly once).
- **Version headers:** `pass2.md`, `periodic-review/SKILL.md`, `kado-write-patterns/SKILL.md`, and every changed script under `tomo/scripts` bump `# version:`.
- **Docs first:** write each WHY into `docs/tomo/...` before changing the runtime file (CON-2).
- **The `review-instructions.py` docstring** is a contract that tests read. Update it with the output.

## Glossary

### Domain Terms

| Term | Definition | Context |
|------|------------|---------|
| Conflict | Kado refuses a write, delete or rename with code `CONFLICT` | every vault-writing step |
| Cause | Kado's `reason`, one of five values | `kado_conflict.cause_of` |
| Conflict name | /review's four user-facing names | `review_kado_conflict.conflict_name` |

### Technical Terms

| Term | Definition | Context |
|------|------------|---------|
| `KadoConflictError` | the client's exception for every CONFLICT, with `.code` and `.reason` | ADR-1 |
| `retries(cause)` | true when a re-read and a second write can succeed | ADR-2 |

### API/Interface Terms

| Term | Definition | Context |
|------|------------|---------|
| `conflict` | the /review stopped-output field naming the conflict | ADR-3 |
| exit 4 | kado-write-file's conflict exit code | F3 |
