# Tier 2: Inbox Change Detection & Pass Routing

> How `/inbox` decides **what changed** in the inbox and **which action** to run.
> Companion to [`inbox-processing.md`](inbox-processing.md) (the broad 2-pass model);
> this doc is the decision layer that sits in front of it.
> Source of truth: `tomo/scripts/inbox-triage.py`. Lifecycle states:
> `tomo/scripts/lib/tomo_lifecycle.py`.

## 1. The idea

Every `/inbox` run is **stateless from the user's side** — they just type `/inbox`.
`inbox-triage.py` reconstructs "what state is the inbox in?" from the vault each
time, by reading the `tomo:` frontmatter on every doc, comparing it against what's
already been produced, and emitting a single `routing-plan.json` with one `action`.
The conductors then execute that action. No action is ever taken twice for the same
work unless the user explicitly forces it.

There is **no local run history** that can drift from reality — the vault *is* the
state. Triage's job is to classify each doc and pick the next action.

## 2. The lifecycle states (the vocabulary of "changed")

Each doc-type carries a `tomo.state` in its frontmatter. "Change" is always a
transition between these states, or new content arriving with no state at all.

| doc-type | states | terminal |
|----------|--------|----------|
| `source` (inbox note) | `captured` | `captured` |
| `suggestions` / `suggestions-fan` | `pending-approval` → `approved` | `approved` |
| `moc-proposal` | `pending-accept` → `accepted` | `accepted` |
| `instructions` | `pending-apply` → `applied` | `applied` |
| `rendered-note` (Pass-2 staging note/MOC) | `pending-move` | — (Hashi strips the block on apply) |

```mermaid
stateDiagram-v2
    direction LR
    [*] --> source_new : user drops a note
    source_new --> captured : Pass 1 (mark-captured)
    source_new --> suggestions_pending : Pass 1 writes suggestions doc
    suggestions_pending --> suggestions_approved : user ticks [x] Approved
    suggestions_approved --> instructions_pending : Pass 2 (synthesize) renders instructions
    instructions_pending --> instructions_applied : clean-up by Hashi (off by default)
    instructions_applied --> [*]

    note right of suggestions_approved
        A re-run here is the danger zone:
        coverage + drift decide whether to
        re-synthesize or stay idle (#74/#78)
    end note
```

## 3. The triage pipeline (one run)

`inbox-triage.py::discover()` then `main()` run these steps in order. The ORDER
matters — drift is computed before coverage so a drifted source is not counted as
covered.

1. **Discover files** — list the inbox (`.md` + audio).
2. **Query frontmatter** — seven `byFrontmatter` calls, one per known `tomo.state`,
   bucketing every doc (pending-approval, pending-accept, captured, instructions,
   approved, accepted, and `pending-move` — the Pass-2 rendered staging notes/MOCs
   awaiting Hashi apply, excluded so a pre-apply re-run does not re-ingest them, #108).
   *Kado returns empty `frontmatter:{}` on these hits.*
3. **Enrich instructions** — `read_frontmatter` each instructions doc to recover its
   real `tomo.sources` (byFrontmatter can't supply it) — without this, coverage is
   blind (#74).
4. **Compute new sources** — `.md` files in the inbox that appear in **no**
   frontmatter bucket → genuinely new content.
5. **Check audio** — uncached audio (no sibling transcript) present?
6. **Read approval state** — read each pending doc's body, detect `[x] Approved`,
   cache the body + record a body checksum in the manifest. Under `--pass2`/`--force`,
   also pull terminal `approved` docs into the work-list (and cache them).
7. **Detect drift** — compare each instructions source's recorded checksum against
   the cached current checksum; emit `checksum_mismatch`. Also `orphaned_state`.
8. **Compute coverage (drift-aware)** — a suggestions doc is *covered* iff an
   instructions doc lists it in `tomo.sources` **and it has not drifted**.
   `to_process = approved − covered`.
9. **Trim the work-list** — drop covered+undrifted docs from the approved buckets so
   the conductor never re-processes a done set (skipped under `--force`).
10. **Determine action** — priority tree (§5) → `routing-plan.json`.

## 4. The change classes (what triage catches, and how)

| Change in the inbox | Detected by | Routes to |
|---------------------|-------------|-----------|
| Brand-new note (no `tomo` state) | `compute_new_sources` | **suggest** (Pass 1) |
| Audio with no transcript | `check_audio` | **transcribe** (stop-gate) |
| Suggestion approved, never synthesized | `to_process` (uncovered) | **synthesize** (Pass 2) |
| Approved suggestion **edited** after instructions exist | drift (`checksum_mismatch`) → uncovered, only with `--pass2` or `--force` | **synthesize** (re-render); a plain `/inbox` does not read a document in state `approved` and stays **idle** |
| Approved suggestion already covered, unchanged | covered ∧ ¬drift → empty `to_process` | **idle** |
| `[x] Force Atomic Note` ticked on an item | `force_atomic_items` | **fan-resolve** |
| Captured source, but every downstream doc vanished | `orphaned_state` drift | **idle** + recommend `--recover` |

### Drift = real content edits only (#78-B)

The drift checksum hashes the doc **body only** (frontmatter stripped via
`lib.doc_frontmatter.body_after_frontmatter`), on both the record side
(`instruction-render._compute_sha256`) and the check side
(`inbox-triage._compute_checksum`). This is essential: `state-promoter` rewrites a
doc's `tomo:` frontmatter (`state` → `approved`, `updated_at`) **after** rendering,
so a frontmatter-inclusive hash would flag every covered doc as "changed" on the
next run and re-synthesize forever. Body-only means drift fires only for genuine
edits (approval ticks, placement changes, item edits — all in the body).

### Coverage = "an instructions doc already covers this source" (#74)

Coverage reads `instructions.tomo.sources[].path`. Because byFrontmatter returns no
frontmatter, triage `read_frontmatter`s each instructions doc to recover it. A
drifted source is explicitly **excluded** from `covered`, so it lands back in
`to_process` and gets re-synthesized.

## 5. The routing decision (priority tree)

`determine_action` — first match wins:

```mermaid
flowchart TD
    A([/inbox run]) --> P1{--pass1?}
    P1 -- yes --> SUG[suggest]
    P1 -- no --> F{--force?}
    F -- yes --> Fsrc{new sources?<br/>incl. captured}
    Fsrc -- yes --> SUG
    Fsrc -- no --> Fapp{any approved?}
    Fapp -- yes --> SYN[synthesize]
    Fapp -- no --> AUD
    F -- no --> P2{--pass2?}
    P2 -- yes --> P2w{to_process<br/>non-empty?}
    P2w -- yes --> SYN
    P2w -- no --> IDLE[idle]
    P2 -- no --> AUD{audio<br/>to transcribe?}
    AUD -- yes --> TR[transcribe]
    AUD -- no --> FA{force-atomic items<br/>& no fan doc?}
    FA -- yes --> FR[fan-resolve]
    FA -- no --> TP{to_process<br/>non-empty?}
    TP -- yes --> SYN
    TP -- no --> RC{--recover<br/>& captured?}
    RC -- yes --> SUG
    RC -- no --> NS{new sources?}
    NS -- yes --> SUG
    NS -- no --> IDLE

    SYN --> DISP[dispatch synthesis-conductor]
    SUG --> IMP[impersonate suggestion-conductor]
    FR --> IMP
    TR --> VT[dispatch voice-transcriber, then re-run]
    IDLE --> RPT[report idle reasons + drift warnings]
```

## 5b. When multiple changes are pending at once

`determine_action` returns **one action per run** — first match wins. When several
changes are present, the priority order decides which advances *this* run; the rest
wait for the next `/inbox`. The ordering encodes a single rule: **finish in-flight
work before starting new intake.**

| Pending at once | What runs now | What waits |
|-----------------|---------------|-----------|
| approved-uncovered **+** new note | **synthesize** (Pass 2 on the approved doc) | the new note → next run suggests it |
| approved-covered-unchanged **+** new note | **suggest** (covered doc is `to_process`-empty, so skipped) | nothing — covered doc stays done |
| drifted-covered doc **+** new note, plain `/inbox` | **suggest** (the doc is in state `approved` and is not read) | the re-render → `/inbox --pass2` |
| drifted-covered doc **+** new note, `/inbox --pass2` | **synthesize** (drift → uncovered → re-render) | the new note |
| audio **+** anything | **transcribe** (blocking precondition) | everything else |

So each `/inbox` moves the inbox **one step**, draining higher-priority work first.
`--pass1` is the override for "intake my new notes *now*, even though synthesize work
is pending" — it phase-selects suggest. (Theoretical starvation — new notes never
suggested while approved work is always pending — is why that override exists; in
practice the user approves in batches and `to_process` drains.)

## 6. The flags — a complete, symmetric matrix (#78)

A user who hits a problem should get the right behavior without Tomo asking "should I
update X / delete temp?". `--force` is a **modifier**: every phase has a
state-respecting form and a force-all form.

|              | "only what's needed" (state-respecting) | "redo all" (ignore state) |
|--------------|------------------------------------------|----------------------------|
| **Pass 1**   | `--pass1` (new sources only)             | `--pass1 --force` (incl. captured) |
| **Pass 2**   | `--pass2` (only uncovered/drifted)       | `--pass2 --force` (all approved, ignore coverage) |
| **both**     | `/inbox` (auto)                          | `--force` (full rebuild) |

- `--pass2` is the everyday "redo what I changed" button → a second `/inbox --pass2`
  after an applied run is **idle**, not a duplicate.
- `--pass2 --force` fills the "redo all of Pass 2 only" cell a bare sledgehammer
  couldn't express.
- `--force` alone re-suggests (captured folded in), then synthesizes on the next run.
- `--recover` is a named convenience ≈ `--pass1 --force` (recover an orphaned state).

Mechanics: `determine_action` evaluates `--pass2` before the bare-`--force` branch (so
`--pass2 --force` synthesizes, never diverts to suggest); the captured-fold in `discover`
is gated `force_all and not force_pass2` (so `--pass2 --force` never re-intakes captured);
the work-list trim is skipped whenever `force_all` is set (so all approved docs survive).

## 7. What the conductor sees

`routing-plan.json` carries the `action`, the trimmed work-list
(`approved_suggestions` / `approved_fan` / `approved_moc_proposals`), `fresh_sources`,
`drift_indicators`, and `idle_reasons`. The conductor executes exactly the action and
exactly the work-list — all change-detection intelligence is upstream in triage, so the
conductor stays a thin executor.

## Cross-references

- [`inbox-processing.md`](inbox-processing.md) — the broad 2-pass proposal model.
- `docs/tomo/dot_claude/commands/inbox.md` — WHY behind `--pass2`/`--force` and the drift baseline.
- `docs/tomo/scripts/inbox-triage.md` — WHY behind the triage script's design.
