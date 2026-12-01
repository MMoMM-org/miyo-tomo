# /inbox Cost Log

Running log of token usage and estimated cost per live `/inbox` run.
Tracks cost trajectory across implementation versions to catch regressions
and validate optimizations.

**How to add an entry**: After a live run, execute from the repo root:
```bash
python3 scripts/tomo-session-stats.py --session-latest
```
Copy the output into a new row below. Note the conductor/analyst versions
from `tomo/dot_claude/agents/*.md` headers.

**Pricing**: until `tomo-session-stats.py` 0.2.0 every token was priced at Sonnet list rates
($3/$15/$3.75/$0.30 per M tokens for input/output/cache_create/cache_read). Since 0.2.0 each reply is
priced at its model family's rate from the `PRICE` table of `scripts/tomo-token-usage.py` (the single
source; opus $15/$75, sonnet $3/$15, haiku $0.80/$4), so a step run on opus or haiku costs what its model
costs (spec 047 F8-AC1). A model id outside the table falls back to the `--price-*` rates (default
Sonnet) and the report marks the step `default price`. Actual billed cost may differ (volume discounts,
batch API); rows logged before 0.2.0 keep their Sonnet-rate figures.

**Per step** (since 0.2.0): the `=== Per step ===` block lists the main session and each subagent
(labelled by its `agentType`) with turns, model families, cost, wall time (first to last transcript
timestamp) and peak single-turn context, counts only.

**Peak** = the largest single reply's input + cache_read tokens (cache_create excluded); spec 046's
close-out peaks used input + cache_read + cache_write and are not comparable.

**Correction (2026-11-13, #262)**: until `tomo-session-stats.py` 0.1.1 the tool summed `usage` once per
transcript line. Claude Code writes one line per content block of a reply, and every line repeats the
reply's `usage`, so costs taken from the tool before that date are overstated, typically about 2×. Since
0.1.1 each `message.id` is counted once. Rows below are left as logged. Comparisons inside one row
(before/after, same tool) keep their ratios. Recomputed whole-transcript totals for the sessions the log
names: spec 039 `790a0265` **$8.11** (logged $16.90), spec 040 `0656bb24` **$8.02** (logged $8.36,
already close: those figures came from `baseline.md`, not from the tool).

---

## Log

### DEFERRED — F-41 multi-topic cost regression (spec 016, GH #32, CON-3)

| Key | Value |
|-----|-------|
| **Date** | PENDING (deferred manual in-container run) |
| **Phase** | Pass 1 (suggest) — F-41 cost regression vs F-32 baseline |
| **Items** | ~20 mixed (single-thread + multi-thread), Privat-Test |
| **Vault** | Privat-Test |
| **Versions** | inbox-analyst (F-41 build, Step 7.5 segmentation), TBD |
| **Baseline** | F-32 (`docs/XDD/specs/016-multi-topic-atomic-notes/README.md:55` nominal ~$26/run on opus; recorded current-architecture anchor ~$10–12 / 18-item Pass-1, 2026-05-26 rows below) |

**Acceptance criterion:** measured Pass-1 main-thread cost increase **≤ +10%**
vs the same-architecture baseline (PRD CON-3 / C2, §7, §10).

| Metric | Baseline (control) | F-41 (segmentation) | Delta |
|--------|--------------------|---------------------|-------|
| Pass-1 main cost | TBD | TBD | TBD (≤ +10%) |
| Total cost | TBD | TBD | — |
| Per-item avg | TBD | TBD | — |
| Items > 200 words | TBD | TBD | — |
| Multi-thread items | — | TBD | — |

**Notes:**
- DEFERRED per user decision: analytical bound documented now in
  [`docs/XDD/specs/016-multi-topic-atomic-notes/cost-analysis.md`](../XDD/specs/016-multi-topic-atomic-notes/cost-analysis.md);
  live measured run is a manual in-container step (host runs hit Kado 429 on
  the heavy read storm — see auto-memory).
- Procedure: run a control (pre-F-41 / single-thread-forced) ~20-item batch and
  an F-41 (segmentation-on) ~20-item batch; capture both via
  `python3 scripts/tomo-session-stats.py --session-latest`; compute the Pass-1
  main-thread delta; confirm ≤ +10%.
- Projected analytical bound (not a measurement): the >200-word gate
  (`inbox-analyst.md:199-203`) means short items pay zero extra; only long
  items pay the one-time ~500–1000-token segmentation prompt (`solution.md:239`)
  → typical ~30%-long batch adds single-digit-% reasoning tokens, inside +10%.
- No fabricated figures: measured columns left TBD until the run is logged.

### 2026-06-16 — Pass 1 (suggest), 21 items, spec-023 T5.1 live validation

| Key | Value |
|-----|-------|
| **Date** | 2026-06-16 |
| **Phase** | Pass 1 (suggest) — MOC placement-fit confidence live walk |
| **Items** | 21 dispatched, 21 `done`, 0 errors (21 subagents, 398 turns) |
| **Vault** | Privat-Test |
| **Versions** | suggestions-reducer v1.10.8, instruction-render v0.24.10, inbox-analyst v0.18.0, moc-tree-builder v0.6.1, shared-ctx-builder v1.5.1 |

| Metric | This run | Baseline (2026-05-26, 18 items) | Delta |
|--------|----------|----------------------------------|-------|
| Main session cost | $2.33 | — | — |
| Subagents cost | $10.45 | — | — |
| **Total cost** | **$12.77** | $10.71 | +$2.06 (3 more items) |
| **Per-item** | **$0.61** | $0.59 | **+2%** (within noise) |
| Model | Sonnet 4.6 | Sonnet 4.6 | — |

**Spec-023 success metrics:**
- **AC-1/4/11 (tier-1 confidence %)** — ✅ live. `under \`## Thinking Frameworks\` (confidence: 90%)` (FPT strong fit) + 50–90% across the run.
- **AC-5/6/7/13 (footer tier-2, the 022 regression)** — ✅ live. Japanese-city notes became `new section \`## Japanische Städte\`/\`Japanische Geographie\`/\`Hokkaido\` (before the footer)` with `## Content` demoted to the **Other sections** advisory — NOT filed under the structural `## Content` heading. Intra-cluster consistency held.
- **No `fit_confidence` leak** — ✅ suggestions doc shows `%`, raw field absent (0 occurrences).
- **AC-9 (no-footer `(at the end of the MOC)`)** — ⚠️ **NOT triggered live this run**: no inbox item fell to tier-2 against a footer-less MOC (Concepts (MOC) only drew the FPT *tier-1* hit). Surfacing + last-body-line resolution are unit-covered (`test_moc_insertion_resolution.py`, `test_suggestions_reducer_t6_1_placement.py`). Accepted on unit coverage (user decision 2026-06-16).

**Notes:**
- Cost envelope held: 023 added zero new LLM passes and zero new Kado reads by design; the +$2.06 is entirely item-count-driven (21 vs 18). Per-item +2% is within run-to-run noise.
- MOC structure cache rebuilt via `/explore-vault` first so `has_footer` was fresh (Concepts (MOC)=false, Japan (MOC)=true, both confirmed in cache).
- Pass-2 (`instructions.json`) not executed this walk; the no-`fit_confidence`-in-action-anchor check rides on `TestEmitFitConfidenceNoLeak` (unit) + the clean Pass-1 doc.

### 2026-06-09 — Pass 1 (suggest), 18 items, spec-021 T4.3 live validation

| Key | Value |
|-----|-------|
| **Date** | 2026-06-09 |
| **Phase** | Pass 1 (suggest) — `/inbox --recover`, full re-process |
| **Items** | 18 dispatched, 18 `done`, 0 errors → 14 sections, 6 daily updates, 5 proposed MOCs |
| **Vault** | Privat-Test (clean, post-reset) |
| **Versions** | moc-tree-builder v0.5.0, placeholder_detect v0.2.0, shared-ctx-builder v1.4.0, inbox-triage v0.8.0 |

**Spec-021 success metrics (all green):**
- **M1/M5/M9/F7** — confirmed (earlier runbook + 206-orphan scan).
- **M2/M4** — placeholder links 397→196 unique (detection: 224-fix + 23 date-shaped periodic-note FPs removed); Condition C feed filtered to 38 MOC-named (`(MOC)`/` MOC`). `placeholder.build`/`moc-cache.build` telemetry now emitted to stderr.
- **M3** — `accumulation_index` absent.
- **M6** — shared-ctx envelope **35,664 bytes** (≤36KB; was 54.5KB).
- **M7** — 0 `X/` template-vault leaks in cache/`shared_ctx.mocs`.
- **M8** — 63 MOCs in `shared_ctx.mocs`, 0 `X/` leaks.

**Notes:**
- `--recover` was broken pre-021 (action flipped but empty dispatch list) — fixed in inbox-triage v0.8.0; this run is the first where all 18 captured items re-dispatched.
- No cutoff on the heavy 18-item dispatch (the original concern): all `done`, no stuck/running, no missing `result.json`.
- Token cost NOT captured this run — in-container validation run, not instrumented via `tomo-session-stats.py`. Metrics validation was the goal; cost-trajectory measurement deferred to a future instrumented run.
- ~~Follow-up #49~~ **closed as not-a-bug 2026-06-10**: the created MOC name uses the normalized `proposed_mocs[].name` field, which DOES apply the convention (`Notemaking`→`Notemaking (MOC)`, `AI MOC`→`AI (MOC)`); test-locked. The initial finding misread the raw `topic` field instead of `name`.

### 2026-05-26 — Pass 1 (suggest), 18 items, batch dispatch

| Key | Value |
|-----|-------|
| **Date** | 2026-05-26 |
| **Phase** | Pass 1 (suggest) |
| **Items** | 18 fresh sources |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 |
| **Versions** | suggestion-conductor v0.3.0, inbox-analyst v0.12.0, inbox-triage v0.4.0, /inbox v0.10.0 |
| **Batch size** | 5 (default) |

| Metric | Main | Subagents (18) | Total |
|--------|------|----------------|-------|
| Turns | 54 | 300 | 354 |
| Input tokens | 3,224 | 351 | 3,575 |
| Cache read | 1,749,587 | 9,783,686 | 11,533,273 |
| Cache create | 100,554 | 1,326,230 | 1,426,784 |
| Output tokens | 63,394 | 62,423 | 125,817 |
| Total context | 1,752,811 | 9,784,037 | 11,536,848 |
| Peak turn ctx | 56,320 | 47,252 | — |
| **Est. cost** | **$1.86** | **$8.85** | **$10.71** |

**Per-item average**: $0.49/item (subagent only), $0.60/item (total).

**Notes**:
- First run with the 018 architecture (triage → routing plan → conductor → batch dispatch).
- Previous architecture (opus main thread + sequential dispatch) cost ~$26 for comparable item count.
- Subagents dominate cost (83%). Next optimization: reduce per-analyst context loading.
- Shared-ctx-builder ran correctly (STRICT block enforced). Batch dispatch 5-at-a-time confirmed.

---

### 2026-05-26 — Transcription stop-gate, 2 audio files (all cached)

| Key | Value |
|-----|-------|
| **Date** | 2026-05-26 |
| **Phase** | Transcribe (stop-gate, all cached) |
| **Items** | 2 audio files, both already transcribed |
| **Model** | Sonnet 4.6 (main), Haiku 4.5 (voice-transcriber) |
| **Versions** | /inbox v0.9.0, voice-transcriber v0.4.0 |

| Metric | Main | Subagents (1) | Total |
|--------|------|---------------|-------|
| Turns | 8 | 15 | 23 |
| Context | 117,301 | 190,535 | 307,836 |
| Output | 960 | 4,296 | 5,256 |
| **Est. cost** | **$0.32** | **$0.30** | **$0.62** |

**Notes**: Minimal cost — stop-gate exits immediately when all audio is cached.

---

### 2026-05-26 — Pass 1 (suggest), 18 items, skill-owned pipeline

| Key | Value |
|-----|-------|
| **Date** | 2026-05-26 |
| **Phase** | Pass 1 (suggest) |
| **Items** | 18 fresh sources |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 |
| **Versions** | suggestion-conductor v0.6.0 (pure router), suggest-handling skill v0.1.0, inbox-analyst v0.12.1, inbox-triage v0.5.0, /inbox v0.10.0 |
| **Batch size** | 5 (default) |

| Metric | Main | Subagents (18) | Total |
|--------|------|----------------|-------|
| Turns | 51 | 373 | 424 |
| Input tokens | 81 | 409 | 490 |
| Cache read | 1,479,900 | 13,140,028 | 14,619,928 |
| Cache create | 117,000 | 1,415,707 | 1,532,707 |
| Output tokens | 56,266 | 68,600 | 124,866 |
| Total context | 1,479,981 | 13,140,437 | 14,620,418 |
| Peak turn ctx | 48,654 | 50,609 | — |
| **Est. cost** | **$1.73** | **$10.28** | **$12.01** |

**Per-item average**: $0.57/item (subagent only), $0.67/item (total).

**Notes**:
- First run with skill-owned pipeline (suggest-handling v0.1.0). Conductor is now a pure 60-line router.
- Pipeline compliance: 7/7 scripts called, 0 errors across main + 18 subagents.
- Batch dispatch working: 4 batches (5/5/5/3), parallel within each batch.
- Cost up ~12% vs previous run ($12.01 vs $10.71). Subagent cache read +34% (13.1M vs 9.8M) — likely due to skill context loading adding to each analyst's prompt. Main session slightly cheaper ($1.73 vs $1.86).
- Coexistence enforcement (reducer v1.2.0) active — no duplication bugs observed.

---

### 2026-05-26 — Fan-resolve, 3 items, skill-owned pipeline (fixed path)

| Key | Value |
|-----|-------|
| **Date** | 2026-05-26 |
| **Phase** | Fan-resolve (force atomic) |
| **Items** | 3 (Furano, Sapporo, Beppu Onsen) |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 |
| **Versions** | suggestion-conductor v0.6.0, force-atomic-handling skill v0.3.0, inbox-analyst v0.12.1, inbox-triage v0.5.0 |

| Metric | Main | Subagents (3) | Total |
|--------|------|---------------|-------|
| Turns | 30 | 60 | 90 |
| Input tokens | 43 | 66 | 109 |
| Cache read | 778,912 | 2,037,470 | 2,816,382 |
| Cache create | 20,638 | 285,788 | 306,426 |
| Output tokens | 12,555 | 14,384 | 26,939 |
| Total context | 778,955 | 2,037,536 | 2,816,491 |
| Peak turn ctx | 31,153 | 46,960 | — |
| **Est. cost** | **$0.50** | **$1.90** | **$2.40** |

**Per-item average**: $0.63/item (subagent only), $0.80/item (total).

**Notes**:
- v0.3.0 fix: analysts now get `<inbox_path>/<stem>.md` instead of `source_path` (suggestions doc). Previous run classified suggestions doc content as "Knowledge Management".
- All 3 dispatched in parallel (single batch). Pipeline compliance: 6/6 scripts, 0 errors.
- Per-item cost slightly higher than suggest ($0.80 vs $0.67) due to fixed overhead amortized over fewer items.

---

### 2026-05-26 — Pass 2 (synthesize), 2 source docs

| Key | Value |
|-----|-------|
| **Date** | 2026-05-26 |
| **Phase** | Pass 2 (synthesize) |
| **Items** | 2 source docs (suggestions + suggestions-fan) → 57 actions |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 |
| **Versions** | synthesis-conductor v0.2.0, inbox-triage v0.6.0, /inbox v0.10.0 |

| Metric | Main | Subagents | Total |
|--------|------|-----------|-------|
| Turns | 41 | 0 | 41 |
| Input tokens | 48 | — | 48 |
| Cache read | 1,392,248 | — | 1,392,248 |
| Cache create | 62,656 | — | 62,656 |
| Output tokens | 19,286 | — | 19,286 |
| Total context | 1,392,296 | — | 1,392,296 |
| Peak turn ctx | 44,394 | — | — |
| **Est. cost** | **$0.94** | **—** | **$0.94** |

**Notes**:
- Pure script pipeline: parse → render → upload → state-flip → coverage diff. No subagents needed.
- Coverage audit: 57/57 actions reconciled — full parity.
- Pipeline compliance: 7/7 scripts called, 0 errors.
- Required inbox-triage v0.6.0 fix (filename-based doc_type inference) — v0.5.0 misclassified fan docs as suggestions, causing infinite fan-resolve loops.

---

### Full /inbox cycle summary — 2026-05-26

| Phase | Items | Cost | Notes |
|-------|-------|------|-------|
| Pass 1 suggest | 18 | $12.01 | suggest-handling v0.1.0 |
| Fan-resolve | 3 | $2.40 | force-atomic-handling v0.3.0 |
| Pass 2 synthesize | 2 docs / 57 actions | $0.94 | No subagents |
| **Total** | **18 sources → 57 actions** | **$15.35** | **3 /inbox invocations** |

---

### 2026-05-27 — MOC Propose, tag `topic/knowledge/lyt`, 30 candidates

| Key | Value |
|-----|-------|
| **Date** | 2026-05-27 |
| **Phase** | MOC Propose (moc-architect) |
| **Items** | 30 candidates → 11 clusters (6 overflow) |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 |
| **Versions** | moc-architect v0.4.0, moc-discovery.py, suggestions-reducer moc-proposal mode |

| Metric | Main | Subagents | Total |
|--------|------|-----------|-------|
| Turns | 33 | 0 | 33 |
| Input tokens | 45 | — | 45 |
| Cache read | 1,270,106 | — | 1,270,106 |
| Cache create | 194,068 | — | 194,068 |
| Output tokens | 49,083 | — | 49,083 |
| Total context | 1,270,151 | — | 1,270,151 |
| Peak turn ctx | 66,504 | — | — |
| **Est. cost** | **$1.85** | **—** | **$1.85** |

**Notes**:
- No subagents — moc-architect runs as impersonated agent with deterministic scripts.
- Topic extraction for 30 cache-miss candidates drove most of the output tokens (49K).
- 6 overflow clusters beyond max_results reported — re-run with narrower query if needed.

---

### 2026-05-27 — Pass 2 (synthesize), MOC proposal, dispatched haiku

| Key | Value |
|-----|-------|
| **Date** | 2026-05-27 |
| **Phase** | Pass 2 (synthesize) — MOC proposal |
| **Items** | 1 MOC proposal (4 accepted MOCs, 1 rejected) |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 (main) + Haiku 4.5 (synthesis-conductor) |
| **Versions** | synthesis-conductor v0.6.0 (haiku, dispatched), moc-proposal-parser v0.1.0, /inbox v0.11.0 |

| Metric | Main | Subagents (1) | Total |
|--------|------|---------------|-------|
| Turns | 9 | 15 | 24 |
| Input tokens | 12 | 74 | 86 |
| Cache read | 179,886 | 139,462 | 319,348 |
| Cache create | 37,731 | 26,148 | 63,879 |
| Output tokens | 1,400 | 1,997 | 3,397 |
| Total context | 179,898 | 139,536 | 319,434 |
| Peak turn ctx | 25,045 | 12,778 | — |
| **Est. cost** | **$0.22** | **$0.17** | **$0.39** |

**Notes**:
- First run with haiku-dispatched synthesis-conductor. Pipeline compliance: 5/5 scripts called in exact order. Zero improvisation.
- 59% cheaper than Sonnet-impersonated run ($0.39 vs $0.94). Haiku follows literal scripts perfectly.
- Partial failures (not conductor bugs):
  - upload-rendered.py: Kado 429 rate limit — 4 MOC notes failed to upload. Instructions + manifest landed.
  - state-promoter.py: exit 1 — missing expectedModified argument. Need to pass from routing plan.
- Kado 429 likely appears because haiku is faster than Sonnet, so upload-rendered fires rapid kado-write calls. Will also affect normal Pass 2 at scale.

---

### 2026-05-27 — Pass 2 (synthesize), MOC proposal, all fixes validated

| Key | Value |
|-----|-------|
| **Date** | 2026-05-27 |
| **Phase** | Pass 2 (synthesize) — MOC proposal |
| **Items** | 1 MOC proposal (4 accepted MOCs, 1 rejected) → 38 actions |
| **Vault** | Privat-Test |
| **Model** | Sonnet 4.6 (main) + Haiku 4.5 (synthesis-conductor) |
| **Versions** | synthesis-conductor v0.7.0, moc-proposal-parser v0.2.0, instruction-render v0.17.0, kado_client v0.5.0, inbox-triage v0.7.0, upload-rendered v0.3.0 |

| Metric | Main | Subagents (1) | Total |
|--------|------|---------------|-------|
| Turns | 8 | 15 | 23 |
| Input tokens | 11 | 67 | 78 |
| Cache read | 187,513 | 129,608 | 317,121 |
| Cache create | 2,044 | 23,444 | 25,488 |
| Output tokens | 1,238 | 1,730 | 2,968 |
| Total context | 187,524 | 129,675 | 317,199 |
| Peak turn ctx | 23,945 | 11,433 | — |
| **Est. cost** | **$0.08** | **$0.15** | **$0.24** |

**Notes**:
- All fixes validated in one clean run: exact stem match (no duplicates), callout up:: regex, Rule 4.2 (old up:: → related::), append mode for related::, state-promoter MODIFIED, 429 retry, triage approved/accepted exclusion.
- 5 children had existing up:: in callout blocks — all correctly detected and preserved as related:: (I30/I32/I34/I36/I38).
- Cost down to $0.24 from initial $0.94 (Sonnet impersonated) — 74% reduction.

---

## Spec 032 — property-resident broken-parent fix (T6.5 live validation)

| Key | Value |
|-----|-------|
| **Date** | 2026-09-03 |
| **Phase** | `/garden-audit` → `/inbox` → Hashi apply (garden path, `tomo_skip_inbox_analysis: true`) |
| **Items** | 42 `broken_up` findings surfaced, 1 approved → 1 action (`edit_frontmatter`) |
| **Vault** | Privat-Test |
| **Versions** | garden-audit 0.5.0, garden-audit-parser 0.14.0, garden-audit-render 0.18.2, render_actions 0.8.0, moc-tree-builder 0.9.1, up_parse 0.2.5 |

**Kado calls**

| Measure | Value |
|---|---|
| MCP-level `kado-*` tool calls by the model | **0** |
| Model tool calls total | 41 (34 Bash, 6 Read, 1 Agent) |
| Script-level HTTP calls to Kado | **not measured** — see caveat |

Caveat, stated rather than glossed: the count above comes from `tool_use` blocks in the container
session JSONL, so it measures what the *model* invoked. Tomo's scripts reach Kado over HTTP through
`kado_client`, which never appears as a `tool_use` block. The zero therefore proves the model added
no MCP round-trips; it does not enumerate script-level traffic.

CON-3 ("no added Kado calls") is nevertheless satisfied **structurally**, which is the stronger
guarantee: `_check_broken_up` takes no `graph_audit_fn` / `list_dir_fn` parameter and so cannot call
out at all, and `up_value` is read from content that `moc-tree-builder.py:410` already parsed for
`up_target`. The new field rides along on an existing read.

**Token table: absent.** `measure-f47-token-cost.py --session-latest` keys on `lifecycle.discovery`
events, which the garden-audit path does not emit (it sets `tomo_skip_inbox_analysis: true` and
never runs discovery). The tool exits with *"No lifecycle.discovery events found"*. Measuring this
flow would need a separate hook — noted here as a gap in the measurement tooling, not as a cost of
this spec.

**Notes**:
- The emitted action was byte-identical to the prediction computed from the wire before the run, and
  validated against the mirrored Hashi schema.
- Routed as `edit_frontmatter` with `operation: "remove"`; after the apply the note's `up:` key is
  gone from its frontmatter, sibling keys and body untouched.
- Two findings filed rather than folded in: the per-finding detail line still said `up::` for
  property-resident findings (fixed, `dd2712a`), and `broken_up` conflates three causes so its
  remedy is wrong for two of them (issue #157).
- The `Atlas/` audit exclusion had to be narrowed for the run and was restored afterwards
  (verified: 329/329 blocked again).

---

## Spec 033 — broken-parent cause split (T5.3 zero-added-vault-access validation)

| Key | Value |
|-----|-------|
| **Date** | 2026-09-04 |
| **Phase** | Phase 5 (`plan/phase-5.md` T5.3) — structural regression validation, not a live pipeline run |
| **Scope** | `garden-audit.py::_check_broken_up` — the single function issue #157's split routes into BOTH `broken_up` and the new `parent_not_moc` (spec 033 ADR-1) |
| **Versions** | garden-audit 0.6.1 |

**No `tool_use` table this entry.** This task validates a structural property of the scripts, not a
live `/inbox` run — there is no container session to pull a `tool_use` count from. Recorded anyway,
because the caveat spec 032 stated for its own T6.5 measurement applies here in advance, not just in
hindsight: a `tool_use` count (had one been taken) measures what the *model* invoked via MCP, not
what Tomo's scripts do over HTTP through `kado_client`. A zero (or an absent count, as here) proves
nothing about script-level traffic on its own — it takes the structural argument below to close that
gap.

CON-1 ("zero added vault access") is proven **structurally**, the same stronger guarantee spec 032's
entry above already leaned on for the pre-033 shape of this same function:
`tests/test_garden_audit_broken_up_no_vault_access.py` asserts (a) `_check_broken_up`'s signature —
`inspect.signature` — accepts no `graph_audit_fn` / `list_dir_fn` parameter (its full parameter set
is exactly `{entries, exclusions, counter}`), and (b) walking the AST of its body (docstring
excluded, so the prose "cache-only, NEVER triggers graph_audit" in its own docstring can't produce a
false hit) turns up no reference to a vault-callable identifier at all — closing the gap a
signature-only check leaves open (a module-level client or an inline `from lib.kado_client import
...` inside the function body would grant access without adding a parameter). Extended to
`_check_unparented` / `_check_duplicate_stem` (the other cache-only checks) for consistency, and
contrasted against `_check_stale_moc` (which legitimately takes `list_dir_fn`) so the guard is shown
to actually discriminate rather than describing every check identically.

Because spec 033 emits `parent_not_moc` from `_check_broken_up` itself — no second function was
added — this one structural proof covers both check outputs. The property is structural, so it
cannot regress silently: any future PR that threads a vault-callable into this function fails the
signature assertion immediately, without needing a live run to catch it.

**Notes**:
- `tests/test_garden_audit_broken_up_no_vault_access.py`: 5 tests, all green.
- `tests/test_garden_audit_render_con3_byte_identity.py` (T5.2, same session): loads
  `garden-audit-render.py` as of `8d866bb` (last commit before Phase 1) via `git show` + `importlib`,
  renders a 7-finding mixed document through both, and asserts every non-broken-parent finding block
  (`unparented`, `orphan`, `dead_link`, `duplicate_stem`, `stale_moc`) is byte-identical by F-id —
  scoped to blocks, not a changed-line count, per the CON-3 rationale in the file's own docstring.
  Guard proven to bite: a deliberate one-word mutation to the `dead_link` detail line (reverted
  immediately after) turned the test red on exactly that block before being reverted back to green.

---

## Spec 031 — ADR-4: `_count_kado_calls` corrected (T5.2)

| Key | Value |
|-----|-------|
| **Date** | 2026-09-05 |
| **Phase** | Phase 5 (`plan/phase-5.md` T5.2) — `inbox-triage.py`'s internal Kado-call estimator, not a live run |
| **Versions** | inbox-triage 0.28.0 → 0.29.0 |

**Discontinuity notice — read before comparing any `kado_calls=` figure across this date.**

`_count_kado_calls(state)` (the estimator behind the `kado_calls=` field in `inbox-triage.py`'s own
stderr metrics line and the `metrics.kado_calls` value in `routing-plan.json`) was **wrong before this
fix** and is a **different, larger number after it** for the same run — not because Tomo now makes
more Kado calls, but because the estimator now counts calls it previously missed entirely.

Before: `_count_kado_calls` returned `5 + body_reads`, while its own docstring claimed
`1 listDir + 7 byFrontmatter + N body reads` (= 8, not 5) — already inconsistent with itself — and
omitted three per-item read sites entirely: `enrich_instructions_frontmatter`'s per-instructions-hit
`read_frontmatter`, `resolve_handlers`' per-new-source `read_frontmatter` (tag-handler resolution),
and `_cache_wire_sibling`'s `read_file_bytes` (four call sites gated by doc_type/approval-state
combinations). T5.1 (same phase) also added a second, recursive `listDir` call, which the estimator
needed to learn about regardless.

After: `_count_kado_calls` returns `2 (listDir) + 7 (byFrontmatter) + instructions_frontmatter_reads +
tag_handler_reads + wire_sibling_reads + body_reads`, verified against a fake client's own observed
`.calls` invocation log (not a second hand-derived expectation) in
`tests/test_031_t5_2_kado_call_counter.py`.

**Addendum (T5.3, same phase, later commit).** The base constant above moved from `2` to `3`:
ADR-2's original premise (the analyst's regex extractor runs on note bodies the pipeline already
reads) was corrected the same phase — the pipeline never reads those fresh bodies, so embed
extraction was rewired to `client.list_notes(inbox_path, fields=["links"])`, a third base call
alongside the two `listDir`s. `_count_kado_calls` now returns `3 (listDir + listDir + listNotes) + 7
(byFrontmatter) + ...`, matching its own current docstring. This entry's own text above still says
`2` because it captured T5.2's commit at the time; the code and its docstring are the source of
truth going forward, not this paragraph's number.

**No entry above this line reports a `kado_calls=` figure**, so nothing in this log's existing token/
cost rows needs correction retroactively — this notice exists so that if/when a future entry logs
`kado_calls=` (from the stderr metrics line or `routing-plan.json`'s `metrics` block), no one
compares it against a pre-2026-09-05 run and mistakes the jump for a regression. The corrected number
is more accurate, not more expensive: real Kado traffic is unchanged by this fix.

**Notes**:
- Known residual approximation, unchanged by this fix and out of this task's narrow scope: `body_reads`
  still undercounts by one per `read_note` call that raises `KadoError` mid-run (the call happened; its
  result lands in `drift_indicators`, not one of the five summed buckets). Documented in
  `_count_kado_calls`'s own docstring.
- Full suite: 3171 passed, 1 skipped, 0 failed. `ruff` clean.

## Spec 031 — inbox attachment filing (T6.5 live validation)

**Date**: 2026-09-05 · **Vault**: Privat-Test · **Branch**: `feat/031-inbox-attachment-filing`

Two live runs. Run 1 produced no attachment output at all — the fixtures had been placed in
`100 Inbox/Places/`, and `discover_files` runs at `depth=1`, so they were never discovered. Fixtures
moved to the inbox root; run 2 is the one reported here.

**Run 2 — Pass 1**: `kado_calls=20` (from `routing-plan.json`), 4 source items.

Four fixtures, each targeting one thing the offline suite cannot prove:

| Fixture | Case | Result |
|---|---|---|
| `Prag.md` | ADR-1 — image in a different inbox subfolder | resolved to `100 Inbox/Images/prag-karte.png` |
| `Dresden.md` | same basename in `Images/` and `Scans/` | `ambiguous`, `candidate_count: 2`, no action |
| `Bautzen.md` | same image embedded twice, once aliased | exactly one entry — PRD F1-AC4 |
| `Meissen.md` | no embed at all | absent from the map — CON-8 control |

**Apply (Hashi)**: 5 actions, 5 applied, 0 failed, 0 skipped. `move_asset` executed without a Hashi
change. `prag-karte.png` reached `Atlas/290 Assets/295 Attachments/`, the source note was deleted, and
`![[prag-karte.png]]` survived verbatim in the moved note — the basename is unique vault-wide, so
Obsidian resolves it to the new location.

**Residue**: zero for the approved item. Three files remain in the inbox, both deliberately:
`Images/karte.png` and `Scans/karte.png` are Dresden's ambiguous pair, retained because Dresden stays
in the inbox and a wrong move is worse than no move; `Images/bautzen-turm.jpg` remains because of
#165, a pre-existing force-atomic defect unrelated to the attachment path.

**Findings — three, none of them in the resolution layer, which was 4/4 correct on live data**:

1. **The analyst violated ADR-2 on the first live run.** `Bautzen.result.json` came back carrying
   `unresolved_embeds: [{"embed_target": "bautzen-turm.jpg", "status": "unresolved"}]` — a field ADR-2
   says the analyst never produces, with a verdict that was wrong. The override branch in
   `merge_resolved_attachments` replaced it with the deterministic map's answer and the run was
   correct. That guard is load-bearing, not defensive theatre.
2. **Suppressed items dropped the unresolved-embed warning at render** (fixed, `b28cd07`). Three of the
   four fixtures scored below the 0.5 worthiness threshold and took `render_suppressed_atomic`, a
   second renderer spec 031 never touched — spec 031 does not mention suppressed items anywhere.
   Dresden's ambiguity was computed, persisted, and silently dropped.
3. **Force Atomic on a suppressed item is a livelock** (#165, not fixed here). The approved
   resolve-doc proposal parses perfectly and is never read; every Pass 2 re-parks it. Pre-existing
   #88/XDD-012 defect that this validation walked into. Depends on #161.

**Note on the fixture count**: only Prag exercised the full path end-to-end. The other three were
suppressed by worthiness scoring, which is why finding 2 existed at all — a reminder that a fixture
proves what the pipeline actually does with it, not what it was designed to prove.

## Spec 034 — recursive inbox discovery (T6.4 live validation)

**Date**: 2026-09-08 · **Vault**: Privat-Test · **Branch**: `spec/034-recursive-inbox-discovery`

Six runs. Every guard validated, but across two Pass-2 runs rather than one — the first found a
defect that had to be fixed before the second could reach the cases behind it.

**Cost, from `state/inbox-cost-history.jsonl`** — written by the run itself, no manual step:

| time | action | items | base | total | dest folders |
|---|---|---|---|---|---|
| 16:08 | suggest | 12 | **2** | 17 | 1 |
| 17:08 | suggest | 12 | **2** | 13 | 1 |
| 18:07 | fan-resolve | 13 | **2** | 11 | 0 |
| 18:12 | synthesize | 14 | **2** | 13 | — |
| 19:23 | idle | 19 | **2** | 10 | — |
| 19:27 | synthesize | 14 | **2** | 12 | — |

`base_kado_calls: 2` on every run — ADR-3's claim (3 → 2) measured six times rather than declared
once, and observed rather than derived from a literal. All five action types appear, so T6.1's
criterion ("a history accumulates without anyone remembering to record it") holds on every path,
including the two that used to depend on a step in a skill document.

**Discovery — the spec's headline claim, proven on real content.** A filesystem walk before any
fixture was placed showed 8 files at `depth=1` and 13 recursively. Among the five this spec newly
sees were `Images/Test.md` and `assets/Test.md` — **a namesake pair the user had created and Tomo
could not see** — and spec 031's `karte.png` pair. Not constructed cases.

**What each run proved**

| case | run | result |
|---|---|---|
| Note two levels deep (`Reise/Tschechien/Prager Burg.md`) | 16:08 | discovered, promoted, MOC-linked under `## Tschechien` at 90% |
| Namesake notes, path-qualified source links | 17:08 | `[[100 Inbox/Notizen/Elbe\|Elbe]]` and `[[100 Inbox/Reise/Elbe\|Elbe]]` — T5.1 |
| **Destination clash** (T5.2/T5.3) | 18:12 | both withheld, both source paths named, paired MOC links withdrawn, neither source deleted |
| **Attachment clash** (T6.0 fold + T5.4) | 19:27 | `Scans/karte.png` refused, and the note embedding it withheld with it |
| **Subfolder note through Force Atomic** (T6.4a) | 19:27 | `100 Inbox/Fotos/Kai.md` — the fix; the 18:12 run probed `100 Inbox/Kai.md` and gave up |

**Two defects found live that 3735 offline tests did not**

1. **The fan document was never joined to its own identity map** (fixed, T6.4a). A subfolder note
   taken through Force Atomic reached the renderer with `item_key: null`. The companion loop was
   worse than the standalone one: it attempted no join at all. Only a live run could find this —
   no test drove the fan path with a subfolder note, and the case did not exist before this spec
   made subfolders visible.
2. **A withheld clash leaves its staging notes behind** (fixed 2026-09-09, T6.4c — see the
   re-validation entry below). The premise recorded here was wrong in one detail that mattered:
   Pass 2 does not render into the inbox at all. It renders locally and lists the file in
   `manifest.json`; `upload-rendered.py` writes it. Not re-ingested and not data loss, but
   nothing cleared them.

**One expectation of the orchestrator's was wrong.** The plan predicted both notes of the
attachment clash would stay in the inbox. Attachments are **first-claim-wins** (PRD Feature 8):
only the losing note is withheld, and `Hafen` filed correctly. The same confusion between ADR-4
(both claimants dropped, for note destinations) and Feature 8 had already been found once, in
T6.0d's SDD walkthrough.

**Not validated live, deliberately**: the audio-namesake case. Placing one would route a
validation run for this spec through a model-gated transcription pipeline with a known
infinite-loop mode. Covered offline; recorded as a live-coverage gap.

---

## Spec 034 — T6.4c re-validation, the withheld staging note

**Date**: 2026-09-09 · **Vault**: Privat-Test · **Branch**: `spec/034-recursive-inbox-discovery`

One run, `/inbox --pass2 --force`, against the same approved suggestions document the 19:27 run of
2026-09-08 used. An A/B with identical input, fifteen hours apart, across the T6.4c fix.

| time | action | items | base | total |
|---|---|---|---|---|
| 2026-09-08 19:27 | synthesize | 14 | **2** | 12 |
| 2026-09-09 13:35 | synthesize | 14 | **2** | 12 |

Byte-for-byte the same cost row. `base_kado_calls: 2` for the seventh time.

**What changed, and what deliberately did not**

| | 19:27 (before) | 13:35 (after) |
|---|---|---|
| `action_count` in `instructions.json` | 11 | 11 |
| staging notes uploaded to the inbox | **5** | **4** |
| staging note for the withheld `Kai` item | present, orphaned | **absent** |
| `tomo.attachment_suppressions` | names `karte.png` + dropped `I05` | unchanged |
| `withdrawn_deletes` / `withdrawn_moc_links` | present | unchanged |

The action set is identical. Only the upload differs — which is the whole claim of the fix: the
guard's decision did not move, the file that nobody would ever move is simply no longer written.
The report survives, so the user still reads that a note stays in the inbox and why.

**The live case was the attachment suppression, not the destination clash.** The task text
(`plan/phase-6.md`, T6.4c) was written from the 18:12 clash. What actually sat in the vault on
2026-09-09 was the 19:27 run's `attachment_suppressions` residue: `100 Inbox/Fotos/Kai.md`'s
staging note, withheld because `Scans/karte.png` lost the first-claim-wins race and the note that
embeds it was kept in the inbox with it. The second site — added to the fix because the shape has
two, not because the plan named it — is the one the vault could prove.

**`total_kado_calls` does not move, by design.** It counts round trips for the whole *triage* run
(`cost_history.py:71`), which finishes before Pass 2 renders or uploads anything. The write this
fix saves happens in `upload-rendered.py`, a separate process the counter never sees. A run that
uploads one note fewer therefore reports the same 12 — the saving is real and is not in this table.

**T6.4b confirmed live, having only been proven offline.** `source_note_title` now carries the raw
display title: `"Elbe-Schifffahrt: Tschechischer Pegel …"` at 13:35 against
`"Elbe-Schifffahrt- Tschechischer Pegel …"` at 19:27, and `"Kai: Die Gruendung …"` against
`"Kai- Die Gruendung …"` in the withdrawn MOC link. The colon is back where it belongs and the
emitted filename is still sanitised.

**Residue after the run**: four `pending-move` staging notes, each claimed by a surviving
`move_note`/`create_moc`. Nothing orphaned. The three deleted-source actions are still pending
apply.

## Spec 039 — T6.3 live runs (attachment conflict hardening)

**Date**: 2026-10-13 · **Vault**: Privat-Test · **Branch**: `spec/039-attachment-conflict-hardening`
· **Versions**: `inbox-triage.py` 0.40.0, `inbox.md` 0.20.0, `synthesis-conductor.md` 0.23.0 · Hashi 0.26.1

One container session (`790a0265`) carried cycle 1 Pass 1, Pass 2 and cycle 2 `/inbox --recover`.

| time (UTC) | run | action | items | base | total | listings / folders | basename searches / pages |
|---|---|---|---|---|---|---|---|
| 12:47 | `12-45-52Z-9a6594` | suggest | 11 | **2** | 14 | 2 / 2 | — |
| 12:53 | `12-53-52Z-b21442` | synthesize | 12 | **2** | 11 | — | — |
| 12:54 | `12-54-02Z-6e223e` | render | 6 | 0 | 31 | 3 / 3 | 4 / 4 |
| 13:05 | `13-03-47Z-070715` | suggest (`--recover`) | 11 | **2** | 11 | 2 / 2 | — |

Session cost: main $4.39 (Sonnet 5.5, 120 turns), 22 subagents $12.51, **total $16.90**. The tool
counted each reply once per content block. Recomputed with each message id counted once (#262):
main $3.12, subagents $4.99, **total $8.11** for the whole transcript.

The new spec 039 counters (`folder_listing_calls`, `distinct_destination_folders`,
`basename_searches`, `basename_pages`) hold their bound: one listing per distinct target
folder, one search per filed basename (four: `karte (2).png`, `leipzig-plan.png`,
`pirna-markt.jpg`, `radebeul-weinberg.jpg`), one page each. `base_kado_calls: 2` on both
triage passes. Evidence and findings: `docs/XDD/specs/039-attachment-conflict-hardening/live-runbook.md` (Results).

## Spec 040 — T6.3 after-run (relevant MOCs per item)

**Date**: 2026-10-24 · **Vault**: Privat-Test · **Branch**: `spec/173-relevant-mocs-per-item`
· **Versions**: `inbox-analyst.md` 0.27.0, `shared-ctx-builder.py` 1.14.0, `read-shared-ctx.py` 0.3.1,
`suggestions-reducer.py` 1.61.0 · Run `2026-10-24T15-41-07Z-f1879d`, session `0656bb24`

| run | items | avg cache-write / item | avg $ / item | subagents | session total |
|---|---|---|---|---|---|
| before (mean of 2) | 12 | 118,322 | 0.609 | $7.31 | — |
| after | 12 | **95,792** | **0.538** | $6.46 | $8.36 |

Cache-write per item −19%, cost per item −12%. 36 shared-ctx reads, none spilled.
Details: `docs/XDD/specs/040-relevant-mocs-per-item/baseline.md` (After-run).

Second after-run `2026-10-24T18-21-04Z-d23bfc` (same session, `--force`; a first attempt died in triage on
Kado 429 + timeout under host load): 98,863 cache-write / item, $0.567 / item, $6.80 subagents, 41 reads, 0
spilled. After mean: **97,328** cache-write / item (−18%), **$0.553** / item (−9%).

## #200 — classification MOCs no longer candidates

**Date**: 2026-10-24 · **Branch**: `fix/200-secondary-moc-stability` · **Versions**: `inbox-analyst.md` 0.28.0,
`suggestions-reducer.py` 1.62.0 · Session `d2e0cb52`

| run | items | avg cache-write / item | avg $ / item | subagents |
|---|---|---|---|---|
| `19-38-10Z-9737ad` | 12 | 99,125 | 0.561 | $6.73 |
| `19-55-38Z-7b2b5a` | 12 | 96,240 | 0.546 | $6.55 |

Cost unchanged against the spec 040 after-runs (mean 97,328 / $0.553). 74 reads, none spilled.

## Spec 045 — T6.3 live walk (`/review` weekly and monthly)

**Date**: 2026-11-12 and 2026-11-13 · **Branch**: `docs/31-weekly-monthly-review` · **Model**: Sonnet 5.5 (`claude-sonnet-5-5`, main session only, no subagents) · Sessions `5b959432`, `da0eedd9`, `68459faa`, `3a862c54`, `a5f4180a`, `80a4605a`, `269b1964`

Cost is counted once per API message id at $3 / $15 / $3.75 / $0.30 per M tokens. `tomo-session-stats.py`
adds the `usage` repeated on every content block and overstates it (`68459faa`: $5.41 against $2.658 here).
Run ids, evidence lines and the KPI verdicts: `docs/XDD/specs/045-weekly-monthly-review/live-walk.md`.

| run | what | cost | duration | Kado calls / retried / waited |
|---|---|---|---|---|
| R1 | setup, week (rejected, defect) | $0.268 | 58 s | — |
| R2 | setup, week + month | $0.566 | 123 s | — |
| R3 | **Pass 1 week 2026-W13** | **$0.469** | 48 s | 41 / 0 / 11.7 s (write 3) |
| R5 | **Pass 2 week W13** (+ default-week read) | **$0.322** | 94 s | ≈ 8 (audit log) |
| R6 | **Pass 1 month 2026-03** | **$0.909** | 161 s | 165 / 0 / 48.4 s (write 5) |
| R8 | Pass 1 month, second | $0.532 | 92 s | 165 / 0 / 48.2 s (write 5) |
| R9 | **Pass 2 month** (+ default-week read) | **$0.663** | 97 s | ≈ 11 (audit log) |
| R11 | Pass 1 month, third (ended at Replace / Keep) | $0.869 | 155 s | 165 / 0 / 48.2 s |
| R13 | Pass 1 month, fourth (target exists) | $0.682 | 132 s | 165 / 0 / 48.4 s (write 3) |
| R14-R17 | Pass 2 month, tries and resumes | $0.244 / $0.227 / $0.117 / $0.118 | 89 / 30 / 15 / 12 s | audit ≈ 9 / 16 / 7 / 10 |
| R18 | setup, week + month (frontmatter question) | $0.579 | 69 s | — |
| R4, R7, R10, R12, R19 | bare `/review` (parse or default week, nothing to review) | $0.231 / 0.231 / 0.163 / 0.182 / 0.134 | 9-23 s | W45 read 5 / 0 / ~1 s |

Total $7.51 over 19 runs. Weekly Pass 1 and monthly Pass 1 are inside their KPIs; Pass 2 ($0.322, $0.663) is not
inside the original KPI of $0.20; KPI raised to $0.75 by the owner on 2026-11-13 (README Decisions Log): $0.322 and $0.663 PASS; FAIL under the original $0.20. Items kept / unticked / deleted: W13 33 / 0 / 0 (habits 12), month 46 / 1 / 0.

## Spec 046 — T6.3 joint walk (`/review` sections, week / month / quarter)

**Date**: 2026-11-17 and 2026-11-18 · **Branch**: `docs/263-review-template-sections` · **Model**: Sonnet 5.5 (`claude-sonnet-5-5`); subagents only in `ac4c1d09` (4 × `general-purpose`, started by the model for the quarter read) · Sessions `19dd9084`, `42c0baa6`, `e0aa1fc5`, `97854f11`, `efc53872`, `88e4b1d2`, `ac4c1d09`, `07ac4fe2`

Cost is counted once per API message id at $3 / $15 / $3.75 / $0.30 per M tokens, as `tomo-session-stats.py` 0.1.1 does (#262).
A pass is the span from one typed `/review` to the next; active time is the model's and the scripts' time without the owner's answers.
Per-pass table, method and KPI verdicts: `docs/XDD/specs/046-review-template-sections/close-out.md` §5.

| pass | what | cost | active | peak context |
|---|---|---|---|---|
| setup | week + month + quarter, mapping, off-limits, analysis row (21 prompts) | $1.718 | 180 s | 108,969 |
| Pass 1 week W13 | cold / warm / cold re-run | $0.749 / $0.236 / $0.686 | 77 / 22 / 73 s | 141,035 / 144,331 / 122,764 |
| Pass 1 month 2026-03 | cold / warm re-run | $1.035 / $1.392 | 149 / 209 s | 154,901 / 243,332 |
| Pass 1 quarter 2026-Q1 | resumed / cold + 4 subagents / cold / compacted re-run | $1.412 / $4.256 / $1.463 / $1.305 | 246 / 372 / 269 / 124 s | 159,555 / 192,262 / 182,498 / 119,588 |
| Pass 2 week W13 | first / re-run | $0.814 / $0.463 | 57 / 29 s | 127,617 / 146,239 |
| Pass 2 month | first (+ a W13 preview) / re-run | $0.464 / $0.799 | 36 / 41 s | 77,949 / 272,144 |
| Pass 2 quarter | stopped at `doc_mark`, hand-written mark / first / re-run | $3.328 / $0.654 / $0.478 | 154 / 39 / 33 s | 285,810 / 211,405 / 146,229 |

Total $22.75 (main $19.92, subagents $2.83) over 21 `/review` spans. The quarter read files exceed the Read limit (#270): the round-3
Pass 1 runs (11:16, 14:52) fell back to partial `grep` reads, and the 08:30 run handed the read to 4 subagents it started itself.
So the quarter costs are not the cost of a full read.

## Spec 047 — T9.2 live walk (`/review` reads every day, three review agents)

**Date**: 2026-11-26 … 2026-11-30 · **Branch**: `feature/270-redesign-the-quarterly-read-chunked-data` · **Models**: main session sonnet; `review-digester` haiku, `review-carryover` sonnet, `review-proposer` opus until F-R2-1, then sonnet · 16 container sessions on `tomo-instance`

Cost per step at each model's rate (`tomo-session-stats.py` 0.2.x, the `PRICE` table of `scripts/tomo-token-usage.py`); time is machine time without the owner's answers; peak = input + cache_read.
Per-step figures and run notes: `docs/XDD/specs/047-review-chunked-read/live-walk.md`; KPI verdicts and overruns: `docs/XDD/specs/047-review-chunked-read/close-out.md` §5.

| run | what | Pass 1 cost / time | Pass 2 | proposer |
|---|---|---|---|---|
| R1a | week 2026-W13, `nothing-condensed` (digest over cap) | $1.25 / — | — | — |
| R1b / R1c / R1d | week 2026-W13 | $2.80 / $2.84 / $2.40 | R1d $0.34 | opus $1.95 / $2.06 / $1.50 |
| R2 | month 2026-03 | $6.27 / 8.3 min | $0.52 | opus $4.45 |
| R2b | month 2026-03 | $2.83 / 7.3 min | — | sonnet $0.95 |
| R3 | quarter 2026-Q1, W04a not condensed | $6.48 / 15.2 min | — | sonnet $1.19 |
| R3b + retry | quarter 2026-Q1, stopped at `replace` (F-R3b-1) | $6.53 + $0.35 | — | sonnet $1.34 |
| R3c | quarter 2026-Q1 | $4.93 / 9.9 min | $1.03 (Pass 1 context carried) | sonnet $1.06 |
| R4 | week 2026-W14 | $1.05 / 2.2 min | $0.33 | sonnet $0.31 |
| R5 / R5b / R5c / R6 | month resumes (two sessions each) | $2.76 / 6.8 · $2.65 / 6.6 · $3.14 / 7.6 · $3.10 / 8.0 min | — | sonnet $0.93 / $0.75 / $0.93 / — |

Total $51.60 over R1a–R6 (R3b and its retry computed from sessions `27684b9f` and `63e0739c` for the close-out). Every run read every day (0 not read because of size, 0 grep fallbacks). Guidance missed: weekly Pass 1 ($0.80) by every week run, monthly Pass 1 ($2.00) by every month run, quarterly ($5.00) by R3, Pass 2 ($0.85) by R3c; none blocks (F8-AC2).
