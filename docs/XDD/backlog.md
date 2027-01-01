# Open Items Backlog

> **Open work now lives in GitHub Issues** — [MMoMM-org/miyo-tomo/issues](https://github.com/MMoMM-org/miyo-tomo/issues).
> Migrated 2026-06-03 after a full code-vs-backlog verification sweep.
> This file is now a slim **index + archive**: the GH mapping, the backburner (not migrated),
> the Done-record, deliberate design decisions, and design-note appendices.
> Maintained as a living document — when new post-MVP items appear, prefer opening a GitHub issue
> and recording the mapping here only if it needs backlog-level context.

## Active roadmap tracks

For the **Obsidian-power track** sequencing (MOC-creation, garden-audit, weekly-review, tag-audit, suggestions UX), see [`roadmap-obsidian-power.md`](roadmap-obsidian-power.md). The work items themselves are GitHub epics **#16** (Obsidian-Power Skills) and **#19** (Suggestions Doc UX).

## Milestones (GitHub)

| Milestone | Theme | Epics |
|-----------|-------|-------|
| **MVP-Polish** | Harden the core `/inbox` flow | #17 MOC Intelligence · #18 Inbox Analysis Quality · #19 Suggestions UX · #22 Orchestration Robustness · #24 Performance & Cost |
| **Obsidian-Power** | Next-layer vault skills | #16 Obsidian-Power Skills · #20 Profile-Agnostic Pipeline · #21 Discovery/Cache Infra |
| **Post-Launch** | Lifecycle & cross-repo | #23 Install & Lifecycle Tooling · #26 Hashi Executor |
| **Tech-Debt** | Docs + refactors | #25 Documentation & Tech-Debt |

## Migrated items → GitHub (2026-06-03)

Must/Should items are standalone issues; **☐ #N** means the item is a Could-checkbox inside epic #N.

| backlog ID | GitHub | Disposition |
|-----------|--------|-------------|
| F-01 | **#26** | Must — Hashi executor epic (cross-repo, primary work in `miyo-tomo-hashi`) |
| F-02 | ☐ #16 | Periodic-notes infra (config present, rendering open) |
| F-04 | ☐ #23 | Profile switching post-install |
| F-05 | **#124** | Topic weighting in MOC matching (promoted to sub-issue 2026-07-03; spec 029) |
| F-07 | ☐ #20 | Configurable classification threshold |
| F-09 | ☐ #21 | Incremental cache refresh |
| F-10 | ☐ #22 | Automated applied-action detection |
| F-12 | ☐ #18 | Atomic note sub-types (LYT) |
| F-15 | ☐ #21 | Batch read / chunked search in Kado (external dep) |
| F-16 | **#34** | Relationship markers from config |
| F-17 | ☐ #17 | Callout full-line matching — *detail in Appendix A* |
| F-18 | ☐ #21 | Frontmatter sampling script |
| F-19 | ☐ #21 | Tag analysis script |
| F-20 | ☐ #21 | Orphan detection script |
| F-21 | **#36** | Cache staleness warning |
| F-28 | ☐ #23 | Profile→vault-config frontmatter copy at install |
| F-29 | ☐ #23 | Backup remainder (MVP shipped; nested-git warning + verification open) |
| F-30 | **#29** | LLM-driven insertion-point resolution for link_to_moc |
| F-32 | **#40** | Opus cost reduction (lever a shipped; measurement + b/c open) |
| F-34 | ~~#27~~ | **Superseded by spec 021** (2026-06-10) — Condition B retired from `/inbox`; capability moved to `/moc-propose`. GH #27 closed. *Historical detail in Appendix B.* |
| F-36 | **#28** | New-section proposal logic |
| F-37 | ☐ #22 | Daily-log date-source re-audit |
| F-39 | ☐ #20 | Profile-driven `daily_log.entry_time_format` |
| F-41 | **#32** | Multi-topic detection — **code-complete 2026-06-11** (XDD 016 shipped; see Done record) |
| F-42 | **#33** | Suggestions document UX pass |
| F-44 | **#30** | Knowledge-garden audit skill |
| F-45 | **#31** | Weekly/monthly review skill |
| F-46 | ☐ #16 | Tag-audit skill |
| F-48 | ☐ #16 | Incremental-discovery cache |
| F-50 | ☐ #22 | Stop-gate branch (iii) (branches i shipped) |
| F-51 | **#37** | Phase 0b stale-state detection |
| F-55 | **#35** | Profile-agnostic pipeline scripts |
| F-56 | **#38** | Tracker wizard deselect/ignore |
| D-01 | ☑ #25 | Done 2026-10-23 — tier-1 component map, new agent table (entry point + impersonate/dispatch), workflow map incl. MOC proposal and garden audit |
| D-02 | ☑ #25 | Done 2026-10-23 — parking-lot link points at the Kokoro source spec |
| D-03 | ☑ #25 | Done 2026-10-23 — all 11 broken relative links under `docs/XDD/reference/` fixed (Kokoro sources, `specs/` depth) |
| D-04 | ☑ #25 | Done 2026-10-23 — examples show the real `daily_log` keys; instruction-render now honours `daily_log.section` (it read only `heading`) |
| D-05 | ☑ #25 | Done 2026-06-30 — WHY-docs for 6 skills created at `docs/tomo/dot_claude/skills/` |
| D-06 | ☑ #25 | Done 2026-06-30 — post-018 deprecation banners added to 7 stale reference docs |
| D-07 | **#42** | `instruction-render.py` 1870 LOC refactor |
| D-08 | ☑ #25 | Done 2026-12-16 — `suggestion-parser.py` 3280 → 1755 LOC: markdown walkers moved to `lib/{suggestion_md,moc_proposal_doc,daily_updates_doc,tag_handler_doc,attachment_conflicts_doc}.py`, re-exported by the parser (v0.45.0) |
| D-10 | **#41** | Documentation refresh (docs/ tree, coverage, screenshots) |
| D-11 | ~~#39~~ | **Done (2026-07-02)** — `cleanup-tomo.sh` v0.3 registry-aware: `registry-only` (deregister, you delete the folder) vs `--delete-disk --force`; interactive r/d/N; non-interactive defaults to registry-only; `--instance`/`--list`; hardened path guard. |
| D-12 | ☐ #23 | `move-tomo.sh` / instance-relocate helper |

**Operational follow-ups (from `docs/ai/memory/context.md`), also migrated:**

| context item | GitHub | Disposition |
|--------------|--------|-------------|
| #9 Audio classification post-transcription | → #33 | Resolved 2026-06-03: misclassification obsolete (audios partitioned out before dispatch); audio-as-deletable-source folded into the #33 source-model |
| #16 Suggestions checkbox layout (audio pairs) | → #33 | Folded into #33 2026-06-03: root cause is the origin/source terminology split + 3-file (m4a/transcript/note) ambiguity |
| Pass-2 happy-path `run-pass2.sh` | ☐ #24 | perf |
| Pass-1 token audit | ☐ #24 | perf |

## Backburner — Templates & Concepts (not migrated, stays here)

Deferred-by-nature Could items kept in the backlog as an idea store; promote to a GitHub issue when one becomes relevant.

| ID | Item | Priority | Notes |
|----|------|----------|-------|
| F-03 | Templater rendering by Tomo | Could | Eliminate user's manual Templater step; currently parked. Tomo resolves `{{tokens}}`; Templater syntax passes through unchanged. |
| F-14 | Additional PKM concepts (resource, reference, log, dashboard) | Could | Deferred until workflows require them. MVP concept set: inbox, atomic_note, map_note, calendar, project, area, source, template, asset. |
| F-22 | Document splitting for large batches | Could | Soft limit 30 items; no splitting logic. Batches are typically <10. |
| F-23 | Archive subdirectory for processed items | Could | Optional move to `+/archive/YYYY-MM/`. Tags-only suffices for MVP. |
| F-24 | Delete auxiliary files after cleanup | Could | Rendered notes/diffs stay in inbox after cleanup. Safer to leave for now. |
| F-05a | Typed-topic provenance at extraction (approach A) | Could | F-05 (#124) follow-on. Store extraction-time provenance in the cache instead of the title-token proxy. Only if #124's proxy proves insufficient. Heavy: cache schema bump + squelch-signature risk. |
| F-05b | Topic-match threshold re-derivation | Could | F-05 (#124) follow-on. Standalone data-driven re-tune of `JACCARD_DUP_THRESHOLD` / analyst keep-gate beyond #124's in-scope validation. Only if #124's placement-confidence check shows misseparation. |
| F-05c | Replay archived inbox as F-05 golden fixture | Could | F-05 (#124) follow-on. Recover the archived inbox that produced the original mis-match to build a real (not synthetic) regression fixture. Contingent on data recovery. |
| R-47a | `/review`: a further condensing level (weeks into months before the proposals) | Could | Spec 047 Won't Have (#270). Only if the condensed weeks of a quarter prove too large for the proposer. |
| R-47b | `/review`: a setup marker for intention sections | Could | Spec 047 Won't Have (#270). The carryover model decides from the text what counts as open or intended; revisit if the live walk shows poor detection. |
| R-47c | `/review`: an age counter for carried items ("open for three weeks") | Could | Spec 047 Won't Have (#270). Today an item still open is carried again with the same mark and no age. |
| R-47d | `/review`: leave non-note embeds out of the "not in a weekly or monthly review" lists | Could | Parked from the spec 046 live walk, kept parked by spec 047 (#270). |
| R-47e | `/review`: `review-doc.py write` refuses on its own when every unit failed to condense (defence in depth; today the skill stops at `review-digest.py check`'s `nothing-condensed`) | Could | Found in the spec 047 T8.2 end-to-end tests (#270). |
| R-47f | `/review`: a lone surrogate escape (`\ud800`) in a carryover item's text would likely raise `UnicodeEncodeError` when `review-digest.py` rewrites the settled `carryover.json` (`review_stage_codec.encode`, `ensure_ascii=False`); the digest measure is already surrogate-safe | Could | Found in the spec 047 T9.3 review of the digest-cap fix (#270). |
| R-47g | `/review`: an applied review document of R2 (`100 Inbox/2026-03 Review.md`, valid `tomo.doc_type: review` frontmatter on disk at 12:57) read as not Tomo's at 13:24 (Kado `frontmatter` 1 ms, `doc-name-taken`); `start` at 13:17 had not listed it either. A missing path reads as `absent`, a present one as `tomo-review` again; cause unknown (Obsidian metadata cache, Hashi 0.33.3 installed 12:15, or a user edit), not reproduced. Safe: nothing was overwritten. Watch in the next runs; if it recurs, capture the frontmatter Kado returns | Could | Found in the spec 047 live walk R2b (#270). |
| R-50a | Cause-specific Kado conflict messages in `/note`, `/inbox` Pass 1 and Pass 2, `garden-auditor` and `moc-architect` (today they give the generic failure report); reuse the `/review` Conflict sentences of `periodic-review/reference/pass2.md`, never Kado's message | Could | Spec 050 Won't Have (#304). `synthesis-conductor.md` and `suggest-handling` are behind the eval gate: a separate change with a full-suite GREEN from `scripts/run-evals.sh`. |
| R-50b | Branch on `KadoToolError.code` for Kado's not-found and forbidden codes instead of message text: `_parse_rpc_response` still raises `KadoNotFoundError` on "not found" in the text, `review_previous.py` matches the quoted `"FORBIDDEN"` | Could | Spec 050 Won't Have (#304). The substring pattern spec 050 removed for CONFLICT; needs a test per code with a message lacking the old wording. |
| R-50c | Warn when Kado is older than 1.5.0 (no `reason` on a CONFLICT, treated as changed-since-read) | Could | Spec 050 Won't Have (#304), former PRD Feature 6, ADR-4. The client sends no MCP `initialize`, so reading Kado's version needs a new handshake; the user docs state the 1.5.0 minimum. |

## Done (historical record)

| ID | Item | Closed | Evidence |
|----|------|--------|----------|
| F-08 | Configurable MOC proposal minimum | 2026-06-03 | `MocProposalConfig.min_notes` config-driven (shared-ctx-builder.py:79-95) |
| F-11 | Callout-based tracker syntax | 2026-06-03 | `callout_body` in `TRACKER_SYNTAXES` (vault-config-writer.py:401); title-matching → F-17 |
| F-13 | Standalone MOC density scan | 2026-06-03 | Superseded by F-43 `/moc-propose` (no `/scan-mocs` needed) |
| F-25 | Default-doc template for undefined types | 2026-06-22 | `t_default_tomo.md` (tags + body) + `templates.mapping.default` role + `/tomo-setup` Phase 4 ask + `default-doc-writer` skill |
| F-26 | Voice memo transcription | 2026-04-21 | faster-whisper, XDD 009 (commits c7c9688…5d6aed7) |
| F-27 | Custom @-file picker | 2026-04-21 | `file-suggestion.sh` v0.5.0, spec 010 DONE |
| F-33 | Force Atomic Note via follow-up doc | 2026-04-23 | XDD 012 (commit 08a1f22) |
| F-35 | MSP Condition C — Placeholder MOC trigger | 2026-05-07 | Code-complete (commit 5b3a031); live-validation pending |
| F-38 | "Create daily note first" checkbox | 2026-06-03 | Emitted at suggestions-reducer.py:369 |
| F-41 | Multi-topic detection — N atomics per source | 2026-06-11 | XDD 016 (GH #32); Step 7.5 segmentation (inbox-analyst v0.16.0) + C1–C6 cardinality fixes (suggestions-reducer, suggestion-parser v0.10.0, instruction-render v0.21.0); live-validation pending |
| F-43 | MOC-creation skill | 2026-05-21 | `/moc-propose` + `moc-architect` shipped; F-47 blocker cleared; live-validation pending |
| F-47 | Tomo lifecycle state (frontmatter + byFrontmatter discovery) | 2026-05-21 | XDD 017 all 6 phases; 300 tests |
| F-49 | `resolve_stem_to_path`/`path_exists` latent bug | 2026-05-26 | Both added to KadoClient (commit f1600e5) |
| F-52 | Voice-transcriber dispatch optimization | 2026-05-21 | `voice-precheck.py` v0.1.0 (commit 602e5f4) |
| F-54 | Re-evaluate orchestrator dispatch-vs-impersonation | 2026-05-22 | Dispatch flip tested + reverted (commit 4f2b810); impersonation retained |
| D-09 | Shared `render-launcher` helper | 2026-05-30 | spec 020 Phase 1, `scripts/lib/render-launcher.sh` |
| B-01 | suggestion-parser.py dropped log entries for re-seen dates | 2026-04-18 | commit a963d73 |
| B-02 | instruction-render.py 404 on bare template stems | 2026-04-18 | commit a963d73 |

## Deliberate Design Decisions (YAGNI — not gaps)

Documented here so future sessions don't re-investigate these as "missing features".

| Decision | Rationale | Date |
|----------|-----------|------|
| No frontmatter baseline in profiles | Templates ARE the frontmatter definition. A separate profile baseline would duplicate the same info and risk drift. Users should define a template, not a schema. | 2026-04-19 |
| No tag taxonomy baseline in profiles | Tag taxonomy is already fully defined in `vault-config.yaml` under `tags.prefixes` with `known_values`, `wildcard`, `required_for`. `tomo.suggestions.proposable_tag_prefixes` and `excluded_tag_prefixes` provide additional control. Profile baseline would only be seed data for first-session wizard — not needed since wizard scans vault. | 2026-04-19 |
| Workflow documents use checkboxes, not tags | Frontmatter tags are not easily accessible in Obsidian. Suggestions use `[x] Approved` (global), instructions use `[x] Applied` (per action). Discovery by filename pattern. Source items still use tags (Tomo-managed). | 2026-04-19 |
| Section placement via LLM, not deterministic scoring | Spec describes a scoring algorithm (H2 matching, depth bonus, callout avoidance). Implementation uses LLM judgment. Works correctly; deterministic scoring is future optimization if drift becomes a problem. | 2026-04-19 |
| Classification matching via LLM, not weighted scoring | Spec describes weighted keyword scoring (exact=2, cache=1, substring=0.5). Implementation uses LLM keyword-overlap heuristic. Same reasoning as section placement. | 2026-04-19 |

---

## Appendix A — F-17 Detail: Callout Full-Line Matching (End-to-End)

> Reference design notes for GitHub **#17** (Could checkbox F-17). Kept here because the 4-layer plan predates the migration.

**Problem:** Same callout type can have different titles with different semantics:
- `>[!EXAMPLE]- New Notes Today` → editable (user content)
- `>[!EXAMPLE]- Modified Notes Today` → protected (DataviewJS output)

Matching on type alone (`EXAMPLE`) is unsafe. Need `type + full first line` as key.

**Current workaround:** instruction-builder reads the MOC at Pass 2 via `kado-read`
and extracts the callout first line. This works but is fragile — the builder gets
no guidance on which callouts are safe to edit.

**Proper implementation (4 layers):**

| Layer | Change | Why |
|-------|--------|-----|
| **vault-config.yaml** | Callout mapping keys become `type- title` (e.g. `"EXAMPLE- New Notes Today": "editable"`). Existing type-only keys (`blocks`, `shell`) remain as shorthand for callouts without titles. | Config is the source of truth for which callouts are safe |
| **moc-tree-builder.py** | When reading MOCs, extract callout signatures (type + full first line) per MOC. Store in `sections[]` alongside H2 headings. Format: `{"type": "callout", "callout_type": "blocks", "full_line": "> [!blocks]- Key Concepts", "editable": true}` | Cache knows the actual callout signatures per MOC |
| **shared-ctx-builder.py** | Include callout signatures in per-MOC data in shared-ctx. Subagent sees which sections are editable vs protected. | Subagent can emit the correct `section_name` with full callout info |
| **inbox-analyst.md** | `section_name` in `link_to_moc` action becomes the full callout line (e.g. `"> [!blocks]- Key Concepts"`) instead of just the type. | Reducer and instruction-builder get the exact target |

**Dependencies:** Requires vault-config callout mapping to support full-line keys first.
The current `callouts.editable` structure (`blocks: "Key Concepts section"`) would change to
include the title: `"blocks- Key Concepts": "Key Concepts section"` or a structured format.

**Validation:** After implementation, instruction-builder no longer needs to read the MOC
at Pass 2 to find the right callout — the information flows through the pipeline from
cache → shared-ctx → subagent → reducer → instruction-builder.

## Appendix B — F-34/F-35 Detail: Mental Squeeze Point Completion Plan

> Reference design notes for GitHub **#27** (F-34) and the shipped **F-35**.
> **⛔ F-34 Condition B is SUPERSEDED by spec 021 (2026-06-10).** Live validation proved it never fires; Condition B was retired from `/inbox` and the vault-wide accumulation → new-MOC capability now lives in `/moc-propose`. GH #27 closed. The notes below are historical context for the original F-34 design.

**Context.** Spec defines four MOC-creation triggers (Tier-3 New MOC
Proposal §2):
- **A — Batch Cluster** (≥3 items in a single /inbox run share a topic
  with no MOC). **Implemented** in `tomo/scripts/suggestions-reducer.py`
  (`topic_clusters` dict line 507, loop lines 594-606, render line 632+).
  Default threshold = 1 (every `needs_new_moc` surfaces).
- **B — Accumulation** (current item topics match existing notes
  with no MOC link / `up::` absent). **Shipped** — F-34 (XDD 015 / GH #27).
- **C — Placeholder Match** (item topics match a `placeholder_mocs[]`
  entry — a wikilink with no backing file). **Shipped** — F-35 (commit 5b3a031).
- **D — `/scan-mocs` manual command.** YAGNI per spec; superseded by F-43 `/moc-propose`.

**Constraint.** All F-34 changes are additive on hot paths (`inbox-analyst`,
`instruction-render`, `suggestions-reducer`, `shared-ctx-builder`). A run
with no accumulation index is byte-identical to pre-F-34 behaviour.

**F-34 architecture decision — RESOLVED.** Two options were evaluated:

| Option | Where Condition B logic lives | Pass-1 cost impact | Implementation effort |
|--------|-------------------------------|--------------------|-----------------------|
| **(a)** Add `kado-search` to `inbox-analyst` tool list | Per-item, in subagent (Step 8) | Adds N searches per Pass-1 batch | LOW (tool list + Step 8 logic) |
| **(b)** Pre-compute accumulation index in `shared-ctx-builder.py` | Once per run, in shared-ctx envelope | Zero Pass-1 subagent cost added | MEDIUM (new builder logic + index format) |

**Option (b) was chosen and implemented.** Cold-path pre-compute keeps Pass-1/subagent
cost profile unchanged and preserves the "no kado-search in subagent" invariant that
XDD-009 / XDD-012 designs rely on.

**F-34 shipped pipeline (XDD 015):**
- `tomo/scripts/atomic-note-indexer.py` (NEW) — scanner: `listNotes` bulk read + per-candidate `dataview-inline-field` for `up::` classification; emits `{topic: [unclassified stems]}` for clusters ≥ `min_cluster_size` (default 3)
- `tomo/scripts/cache-builder.py` (`--accumulation` arg) — persists to `discovery-cache.yaml.unclassified_topic_clusters`
- `tomo/scripts/shared-ctx-builder.py` (`build_accumulation_index()`) — surfaces to `shared-ctx.json.accumulation_index`, budget-trimmed (A4)
- `tomo/dot_claude/agents/inbox-analyst.md` Step 4 — Condition-B trigger: case-insensitive/whitespace-normalised topic match; Condition C wins on conflict (A7)

**Live-validation status (2026-06-05):** Run end-to-end against the real ~281-note vault
(`listNotes` available on Kado `feat/listnotes-search-op`). The cold-path pipeline produces
the cache + `unclassified_topic_clusters` field correctly. Two real-world defects surfaced by
the live run (fixtures could not) were fixed on `feat/f-34-msp-condition-b-accumulation`:

- **Topic-extraction quality** — first run gave 166 noise-dominated clusters. Fixed via
  `topic-extract.py` v0.4.0: drop level-2 headings (measured: genuine headings are freq-1 and
  never cluster, frequent ones are template sections); tags restricted to a configurable
  `topic/` prefix array (`tomo.accumulation.topic_tag_prefixes`, default `["topic/"]`); no
  title single-word split; date-shaped link targets filtered. Result: **166 → ~118 reliable,
  thematic clusters**, zero heading/bracket/date noise.
- **Kado rate-limiting** — per-candidate `up::` reads tripped HTTP 429; each was treated as
  "classified", silently dropping notes (44 in one run). Fixed via `kado_client.py` v0.7.0
  retry-with-backoff (429/503, `Retry-After`-aware). Result: **44 → 0** dropped reads;
  reliable cluster membership.

**Remaining for full T5.2 sign-off (in-container, user-run):** `/inbox` against an item
matching a known cluster to confirm a Proposed-MOC suggestion surfaces, and a Pass-1 token-cost
check vs the F-32 baseline (no regression — additive cold-path design). Open quality polish
(optional): tiny residue keys (`@` fragments, structural `i_*` tokens). Open SDD risk to confirm:
whether `dataview-inline-field` returns callout-embedded `up::` (SDD §Risks / A5).

## Spec 024 — `_count_kado_calls` undercounts handler frontmatter reads

`inbox-triage.py` `_count_kado_calls` does not include the per-source `read_frontmatter`
calls that `resolve_handlers` makes when a handler registry is active (one read per new source).
The `kado_calls` metric therefore undercounts on active-registry `/inbox` runs. **Byte-identity
(AC-5) is unaffected** — the empty-registry path makes zero handler reads, so a no-registry run
is byte-identical and its count is correct. Surfaced during T2.1 code review (2026-06-23).
Follow-up: thread a handler-read counter through `TriageState` and add it to the metric.

## ✅ RESOLVED — Pass-2 rendered staging notes re-ingested by `/inbox` before apply → [#108](https://github.com/MMoMM-org/miyo-tomo/issues/108)

Re-running `/inbox` **before Pass-2 output is applied** made Tomo re-ingest its own rendered staging
notes as fresh inbox items, because the renderer stamped a `tomo:` block only on the instructions
doc, not on the rendered atomic notes/MOCs it wrote into the inbox — so triage treated them as new
content. Surfaced during spec-027 live testing (`source_items` 4 → 9).

**Trigger** fixed separately: a PreToolUse hook (`block-inbox-selfschedule.sh`, PR #110) blocks the
model from self-scheduling `/inbox` via `ScheduleWakeup`, so the `/loop`-driven auto-re-run no longer
happens.

**Symptom** fixed via **Option A**: the renderer stamps `tomo: {doc_type: rendered-note,
state: pending-move}` on every rendered note/MOC (`instruction-render.py` +
`doc_frontmatter.merge_tomo_block_into_markdown`); triage adds a `tomo.state=pending-move` bucket and
excludes it from fresh sources (`inbox-triage.py::compute_new_sources`); Hashi's `stripTomoFrontmatter`
(895c0ac) already wipes the block on `move_note`/`create_moc` apply, so the moved note stays clean —
no cross-repo change. Fail-safe: a note whose frontmatter can't take the block is written unstamped
(worst case = pre-fix re-ingestion, never a corrupted note).

## OPEN — F-16 follow-up: `moc-proposal-parser.py` parent-checkbox marker hardcoded

Spec 028 (F-16) de-hardcoded relationship markers across the pipeline, but a Phase-4 seam grep
found `moc-proposal-parser.py:132` (`if "up::" in cb_text`) parsing an approved MOC proposal's
parent checkbox with a hardcoded `up::`. Deferred from 028 because it is **pure future-proofing**
(both bundled profiles use `up::`, so zero behavioral impact today) and the script has **no
`--config`/`--profile` channel** — threading it needs a delivery-channel design like the one
`suggestion-parser` got (read the marker from an upstream artifact's `conventions` block, or add a
flag). Pick up if/when a non-`up::` profile ships. Related: spec 028, epic #20.

## RESOLVED — F-57: `move_asset` for attachment moves (shipped 2026-09-01)

Hashi shipped `move_asset` in **0.20.1** (PR #120) for moving **attachments** (images, PDFs, audio)
inside the vault: `{id, action:"move_asset", source, destination, applied?}`,
`additionalProperties:false`, same idempotency matrix as `move_note`, routed through
`fileManager.renameFile` so embeds and links follow the file. It never calls `vault.process`, so
the bytes are never read. **`schema_version` stays `"2"`** — Hashi pins `const: "2"` and would
reject every instruction set if Tomo bumped it.

**Tomo emits it.** Present in BOTH `tomo/schemas/instructions.schema.json` (producer) and
`tomo/schemas/hashi-instructions.schema.json` (mirror), covered by
`tests/test_hashi_instructions_schema.py`.

The producer is **not** the deterministic renderer — `_build_move_note_actions`
(`lib/render_moc_actions.py:53`) only ever moves Tomo-rendered `.md` notes, and `_dest_join` (`:498`)
hardcodes a `.md` suffix. `move_asset` comes from **session-composed instruction sets**: the
cross-vault import that surfaced the need wrote `tomo-tmp/rendered-hashi/instructions.json` by
hand, with 13 `move_note` + **8 `move_asset`** actions for `.jpg`/`.png` map images, moving
`100 Inbox/Images/*` → `Atlas/290 Assets/295 Attachments/*`.

**Correction — the mistake worth remembering.** PR #152 first added `move_asset` to the mirror
*only*, registered in `MIRROR_ONLY_ACTIONS` as "no Tomo emitter", on the strength of a
renderer-only audit. That audit was correct about the renderer and wrong about Tomo: a live
instruction set was already emitting the kind and failing validation against the producer schema
while applying cleanly in Hashi. **Auditing the deterministic pipeline is not the same as auditing
what Tomo emits** — session-composed instruction sets are a first-class producer with no code path
to grep. `tests/test_hashi_instructions_schema.py::test_move_asset_present_in_producer_schema_oneof`
is the regression guard.

Related: Hashi 0.20.1 also narrowed `move_note` to `.md`/`.canvas`/`.base` on **both** endpoints;
anything else now returns `failed` instead of silently corrupting the file via a UTF-8 round trip.
Documented in `docs/instructions-json.md`.
Source: `_inbox/from-hashi/2026-09-01_hashi-to-tomo_wire-sync-move-asset-and-replace-section.md`;
Hashi PRs #119 + #120, spec 002 decision log 2026-09-01. Tomo PRs #152 (mirror) + the correction.

**Update — the deterministic pipeline emits it too (spec 031).** The gap this entry describes —
"the producer is not the deterministic renderer" — is closed: spec 031 (Inbox attachment filing)
added `_build_move_asset_actions` (`lib/render_actions.py`), which reads `attachments[]` off each
manifest entry (populated by `inbox-triage.py`'s embed detection/resolution, `instruction-render.py`'s
manifest-entry threading) and emits `move_asset` for every unique resolved path, globally
deduplicated. Session-composed instruction sets remain a valid second producer for the same kind;
see `docs/instructions-json.md`'s "Who emits it" for `move_asset`.

## OPEN — Adopt Kado `kado-graph` navigation tool for MOC/related-note features (opportunity)

Kado shipped a read-only `kado-graph` navigation tool (PR #87, ~v0.17.0): per-note `backlinks` /
`outgoing` / `neighbors` (1-hop union) / `related` (2-hop, each node carries `via`) / `dangling` (a
source's unresolved link targets + `count`). Params `{operation, path(.md), limit?}` →
`{source, operation, nodes:[{path, relation, via?, count?}]}`; scope-filtered (resolved neighbours
outside the key's scope are silently omitted, so Tomo only ever sees paths it could already read).
**This is a DIFFERENT tool from `kado-graph-audit`** (vault-wide orphans + deadLinks), which Tomo
already consumes via garden-audit (spec 030). Not adopted — pure **opportunity** for future
MOC-accumulation / related-note discovery (returns *resolved* paths, vs `listNotes fields:['links']`'s
*raw unresolved* targets); `dangling` overlaps garden-audit's dead-link check but per-note instead of
vault-wide. From the same handoff, no action needed: `kado-search byContent` is now full-text ranked
(additive `score`/`snippets`) — **zero impact on Tomo** (`kado_client.search_by_content()` has no
callers); `_hints` responses are optional and currently ignored. Source:
`_inbox/from-kado/2026-06-24_kado-to-tomo_graph-tool-and-search-ranking.md`; Kado ADR-002 (disclosure
guard) / ADR-003 (`_hints` contract).

## OPEN — `garden-audit-render.py` is 1387 LOC, 2.8-4.6x over the constitution guideline

Flagged by the Phase 5 constitution check of spec 032-up-source-routing (2026-09-02); revisited
after spec 033-broken-up-cause-split Phase 4's constitution check (2026-09-04).

MiYo Constitution, Code Quality L2: *"Files implementing core behaviour … should remain small and
focused. When a file grows beyond ~300–500 LOC of dense logic, it should be refactored into smaller
modules along its natural seams."*

Measured: **1387 LOC**. It was **1059 LOC** at the spec-032 checkpoint above (1068 LOC once spec
033's own Phases 1-3 had also landed, +9 LOC registering the new `parent_not_moc` check). Phase 4
(T4.1-T4.6) then added **+319 LOC** on its own (338 insertions, 19 deletions against the pre-Phase-4
commit) — a ~30% increase, material rather than incidental, matching spec 032's own precedent above.
The growth bought: the per-check advisory message table and the once-per-run "Untagged parents"
grouping block that lets one MOC tag resolve several findings at once (T4.1); the reworded
`broken_up` wording that stops implying a target was found to be missing when the check cannot tell
missing from out-of-scope (T4.2); the per-situation "Flagged parents" counts, extended to a third
bucket after the fact (T4.3, corrected T4.5); the `cause-unknown` withholding path that reuses the
existing `_UNROUTABLE_REMEDY` mechanism rather than adding a parallel one (T4.4); and the fixes and
regression coverage the T4.5 prose read and T4.6 required to prove all of the above holds up as
rendered English, not just as passing assertions. L2 requires rationale on violation rather than a
hard block, so this did not gate either phase.

Natural seams observed while working in it:
- the three once-per-run summary renderers (`_render_summary`, `_render_unroutable_summary`,
  `_render_broken_up_split`) — the last two are structural twins sharing a
  classify → bucket → suppress-at-zero skeleton
- the withheld-finding surface: `_broken_up_withhold_reason`, `_render_withheld_block`,
  `_log_unroutable_findings`, plus the three parallel dicts `_UNROUTABLE_REMEDY`,
  `_UNROUTABLE_REASON_LABEL`, `_UNROUTABLE_SUMMARY_TEXT`

A code-quality reviewer recommended NOT extracting the twin renderers yet — two instances with
different render shapes make it a complexity wash — and named the trigger: **a third broken_up-scoped
summary line is the point to extract the shared skeleton.** Same judgment applies to the three
parallel dicts: a fourth unroutable reason would be the moment to collapse them into one dict of
records, since a reason currently needs an entry in all three and nothing enforces completeness.

**Both triggers arguably fired in Phase 4, unassessed.** T4.3 added `_render_flagged_parent_situations`
— a fourth once-per-run summary renderer sharing the same classify → bucket → suppress-at-zero
skeleton as the two already named (it is not `broken_up`-scoped alone, since it also counts
`parent_not_moc`, so it may or may not be the "third broken_up-scoped summary line" the original
trigger meant precisely — a judgment call for whoever picks this up, not decided here). T4.4 added a
fourth entry (`cause-unknown`) to all three parallel dicts, exactly the count the second trigger
named. Neither was extracted or collapsed during Phase 4 — flagging that the triggers exist, not
acting on them, since this entry's own scope is documentation, not refactoring.

Not spec-032 or spec-033 scope. Pick up when either trigger fires (now, arguably), or as a standalone
refactor.

## Decision record — the split line's "Broken parents:" label outlives its own precision

Spec 033 T4.5's prose read (2026-09-04) fixed the same defect — a `broken_up` finding's rendered
text asserting breakage it cannot confirm — at the per-finding heading, detail line, and Summary
levels for a cause-unknown finding (see `docs/tomo/scripts/garden-audit-render.md`'s T4.5 entry).
One instance survives, one level up. `_render_broken_up_split`'s section label ("Broken parents: N
findings — B in the note body, P in a note property…") still reads "Broken parents" even when N
includes a cause-unknown survivor. A reader who encounters this line in isolation — skipping the
Summary's own "Flagged parents" breakdown two lines above it, which DOES separate cause-unknown out
after T4.5's fix — sees "Broken parents: 1 finding" attached to a finding that may turn out to be
untagged-but-real rather than confirmed broken.

**Accepted, not fixed.** This is spec-032 verbatim-locked text (ADR-4, solution.md UI & UX,
"DO NOT PARAPHRASE" provenance); the check itself is named `broken_up` and this spec does not rename
it; and the trailing clause (T4.3/ADR-7) already scopes the count to declaration site rather than
asserting a cause. Rewording the label itself would mean reaching into 032-locked text and adding a
fourth sanctioned byte-identity difference to `test_032_t6_2_regression_inline_unchanged.py`'s
baseline comparison, for a residual the Summary line two lines above already resolves for a reader
who reads the whole Summary rather than one line of it in isolation.

Pick up if a future spec touches this line for an unrelated reason anyway, or if user feedback shows
readers land on the split line without reading the Summary above it.

## Decision record — `remove_up_link` stays unguarded; spec 032's routing is the alternative

Hashi's shipped `remove_up_link` executor has no guard against a note whose parent is declared in a
frontmatter `up:` property rather than an inline `up::` line — the action would find no line to
remove from and report `skipped-already` (a no-op that looks identical to "nothing to remove", not a
loud failure). Hashi raised this as a blind spot on 2026-09-01: a guard is technically possible
("fail only when the note has no inline `up::` line AND a frontmatter `up:` exists whose value
references the link; absent everywhere stays `skipped-already`"), but Tomo recommended **not**
building it — the durable fix is to stop *sending* `remove_up_link` for a frontmatter-declared parent
in the first place, which is exactly what this spec (032-up-source-routing) does by routing such
findings to `edit_frontmatter` instead. A guard on Hashi's side would fail honest no-ops in order to
absorb an action Tomo should never have sent.

Hashi accepted the reasoning and recorded the decision in their own spec — `spec-002
(instruction-executor)`, decision row 2026-09-01, PR **#128** (merged, commit `244cb45`) — including
the guard condition Tomo supplied, precisely because they are *not* implementing it: a future reader
finding `remove_up_link` unguarded next to two guarded siblings should find a written answer, not an
invitation to guess. Kokoro carries the same open-by-design note in ADR-028 §5, with an explicit
warning that the class must not be assumed swept clean. Hashi's `edit_frontmatter` (`operation:
"remove"` + `expected`) shipped in **0.22.0** and needs nothing new to receive this spec's output.
(Corrected 2026-09-03: the earlier **0.23.0** here named neither the release that added the kind nor
the one that added the `expected`/`expected_absent` split — that is 0.23.1. Tomo keeps 0.23.0 as a
stated floor deliberately, for its comment-preserving pre-check.)

Hashi is not tracking an issue on their side for this — there is nothing left for them to build. They
are waiting for Tomo to notify them once the routing ships (plan task **T6.6**), at which point the
frontmatter case stops being merely rare (measured: 1 of 29 live `broken_up` findings) and becomes
**unreachable** through `remove_up_link`, and the cross-repo record closes on both sides.

Source: `_inbox/from-hashi/2026-09-01_hashi-to-tomo_remove-up-link-acknowledged-unguarded.md`;
`_outbox/for-hashi/2026-09-01_tomo-to-hashi_remove-up-link-yes-it-can-occur.md`; spec
`032-up-source-routing` (this repo).

## OPEN — `broken_up` conflates three causes; the offered fix destroys valid links for two → [#157](https://github.com/MMoMM-org/miyo-tomo/issues/157)

`_resolve_up_state` (`tomo/scripts/moc-tree-builder.py:280`) returns `broken` for exactly one
condition — the `up::` target is not the stem of an **in-scope** MOC. Three unrelated vault states
land on that label, and `_check_broken_up` offers the same remedy to all three:

| actual state | is "repoint, or leave empty to remove" correct? |
|---|---|
| target does not exist | yes |
| target exists in scope, no MOC tag | no — the link is fine, the tag is missing |
| target exists outside `scope_paths` | no — the scanner is blind, not the vault |

Measured on the 2026-09-03 run (359 entries, scope `Atlas/200 Maps/` + `Atlas/202 Notes/`): 42
findings — **20** whose target sits in the cache as `kind: note`, **22** whose target is absent from
it. Cause 3 is confirmed rather than assumed: seven of those 22 name one target by bare stem while an
eighth records the same target as a full path under a folder outside `scope_paths`. The note exists;
it is never scanned.

Consequence is user-data, not code: nothing crashes and the emitted instruction is well-formed and
correctly guarded. Accepting the fix on causes 2 and 3 deletes a working parent link and flattens
deliberate hierarchy (notes parented to notes, or across a folder boundary).

Scope boundary worth keeping straight: spec 032 decides **where** a broken-parent fix is written
(`edit_frontmatter` vs. a body edit) and is unaffected by this. This issue is the separate question
of **whether** the fix should be offered.

Found while validating spec 032 — see `docs/XDD/specs/032-up-source-routing/live-validation.md`.

## OPEN — placeholder links carry no `section` (which H2 the link sits under)

`moc-indexing.md §6` specifies that placeholder output should record the **section** a
placeholder link appears under, so a later fix can put a created note back where it was
referenced. Today `moc-tree-builder.py` emits `placeholder_links` as `{target,
referenced_by}` only — the heading context is dropped at detection time in
`lib/placeholder_detect.py`.

Consequence: anything acting on a placeholder has to re-open the referencing MOC and
re-derive the heading, which is exactly the kind of second parse that
[spec 022's insertion-point work](specs/022-moc-insertion-point-intelligence/) exists to avoid.

Not urgent — no current consumer needs it. Recorded so the gap stays visible.

Provenance: filed during a 2026-04-12 drift check against `cache-generation.md` /
`structure-scan.md` / `moc-indexing.md`. That check listed seven spec-defined gaps; the
other six (orphan detection, cache post-write validation, classification coverage,
frontmatter sampling, per-tag counting, deep-nesting warning) have since shipped. This is
the last one, re-verified open on 2026-09-03 while retiring the memory file that carried
the list.

## RELEASE NOTE — spec 033 (`parent_not_moc`) may make excluded `broken_up` findings reappear

Spec 033 splits the `broken_up` garden-audit check: a link whose parent target exists but carries no
MOC tag now reports as a separate advisory check, `parent_not_moc`, instead of as `broken_up`. This
is correct (the two are different situations — see
[spec 033](specs/033-broken-up-cause-split/README.md)) but it silently changes what an existing
exclusion config suppresses (ADR-4 in `specs/033-broken-up-cause-split/solution.md`):

- An exclusion using `checks: all` for a path/note/tag keeps covering everything, `parent_not_moc`
  included. No action needed.
- An exclusion that names checks **explicitly** and lists `broken_up` does **not** automatically
  cover `parent_not_moc` — a finding on that path that used to be silent as `broken_up` can reappear,
  now labeled `parent_not_moc`, in the advisory tier.

Measured against this project's own live vault config
(`tomo-instance/config/garden-audit-exclusions.yaml`, spec 033 T3.3, 2026-09-03): 4 of 6 rules use
`checks: all` (unaffected); one rule (`Efforts/` → `[broken_up, dead_link, stale_moc]`) names
`broken_up` explicitly and will see reappearance the first time `/garden-audit` runs after this
ships. Confirmed by running the actual `GardenExclusions` loader against the file, not by reading the
YAML.

Action for anyone shipping this: mention it in the release note for spec 033 — "if you excluded
`broken_up` by name rather than with `checks: all`, you may see a few new advisory findings; this is
expected, not a regression" — and, for users who prefer silence, that adding `parent_not_moc` to the
explicit `checks` list restores it.

## OPEN — check-name knowledge is duplicated across six structures; it has already caused a real miss

Adding one garden-audit check requires editing **nine** separate registration sites, because no
single structure owns the set of check names. They are spread across:

- `tomo/scripts/garden-audit.py` — `_TIER` (name → tier), `_FIXABLE` (which names may carry a fix)
- `tomo/scripts/lib/garden_exclusions.py` — `ALL_CHECK_NAMES`
- `tomo/scripts/garden-audit-configure.py` — `_VALID_CHECKS`
- `tomo/scripts/garden-audit-render.py` — `_CHECK_LABEL`, plus two check-name tuples
- `tomo/scripts/garden-audit-stats.py` — `_CHECKS`, `_COL_LABEL`, **and a second, stats-local
  `_TIER`** that duplicates `garden-audit.py`'s
- `tomo/schemas/` — three separate check-name enums (`garden-audit-doc`, `garden-audit-wire`,
  `garden-audit-exclusions`), plus four prose descriptions that enumerate checks and validate
  nothing

**This is not hypothetical debt.** Spec 033's SDD first drafted the registration inventory at six
must-register sites. An independent audit found three more, all of them in `garden-audit-stats.py`
or the third schema enum — the surfaces furthest from the check that owns the name. The most severe
(`_CHECKS`, guarded by a module-scope `assert` at `garden-audit-stats.py:50`) would have raised
`AssertionError` at **import**, taking the stats tool down entirely, and the planned verification
walk would not have caught it: a walk over the inventory can only prove the sites named in it are
covered, never that no others exist. Spec 032 hit the same class of miss, and spec 031's
`move_asset` is still unregistered in three places for the same reason.

Spec 033 mitigated the symptom rather than the cause: it corrected the inventory to nine sites, and
rewrote its verification to include a completeness grep independent of the table (classify every
occurrence of an existing check name as either registered-or-deliberately-excluded). That grep is
reusable and should be the minimum bar for any future check — but it is a detector, not a fix.

The fix would be a single source of truth for check metadata (name, tier, fixable, label, column
label) with every other structure derived from it, leaving only the genuinely independent decisions
— the three sites where a name must deliberately NOT appear — as explicit opt-outs. The schema
enums could be generated rather than hand-maintained.

Worth doing before the next check is added, not after.

## RELEASE NOTE — spec 033: the first `/garden-audit` run after upgrading offers no broken-parent fixes

Spec 033 classifies *why* an `up::` parent link is flagged, using a new `up_broken_reason` field the
MOC-structure cache only gains once it is rebuilt. An index built before this change carries no such
field — and per PRD Feature 6, a report drawn from it must not claim a cause it cannot determine, nor
offer a fix that would be wrong for two of the three situations it cannot tell apart.

So on an unrefreshed index, every `broken_up` finding is **withheld**: no Apply checkbox, no
`Repoint to:` field, no Suggest opt-in. The block instead discloses that the index predates the
classifier and names the remedy — run `/explore-vault` to refresh the cache, then re-run the audit.

**This affects the first run for every existing user, not an edge case.** Measured on this project's
own vault (spec 033 T2.4, 2026-09-03): the live cache carried 359 entries and 42 `up_state=="broken"`
findings, and **0 of the 42** carried `up_broken_reason`. All 42 would be withheld on the first run
after this ships.

This is the designed behaviour, not a regression. Before spec 033 the audit offered one remedy —
*"repoint it to a MOC, or leave empty to remove"* — for three unrelated situations, and it was wrong
for two of them: it deleted links whose target was a real note that simply carried no MOC tag, and it
blamed the vault when the target merely sat outside the audited scope. Withholding until the index can
tell the cases apart is the honest behaviour; the spec's own Could-Have ("counting the saved
deletions") anticipates it.

Action for anyone shipping this: say so in the release note — *"the first audit after upgrading will
ask you to refresh the index before it offers broken-parent fixes; run `/explore-vault` once and the
fixes come back, now with the right one offered for each situation."* One refresh clears it
permanently.

### `link_to_moc` per-item coverage is title-keyed (spec 034 residual)

Found during spec 034 T2.7 review, 2026-09-06. `instructions-diff.py`'s `run_diff` uses
`source_key = info["title"]` (~`:752`) to look up `actual["links_by_source"]` for the
`link_to_moc` per-item coverage row. `title` falls back to the bare stem
(`:225,255,268`), so two confirmed items that both default their title to the same
filename merge in that coverage row — structurally identical to the `move_note` /
`delete_source` collapse that spec 034 T2.7 fixed, but for `link_to_moc`.

Not fixable within spec 034: `render_actions._build_link_to_moc_actions` (`:758-761`)
emits only `source_note_title` and carries no `source_path` or `item_key` traceability
field, so `instructions-diff.py` has nothing to key on. Closing it needs a renderer
schema change to add that field, plus title disambiguation on collision.

Narrower blast radius than the fixed case: needs two items sharing a filename *and*
neither title user-edited.

### `inbox_state.last_state_per_item_key` drops a key-less line silently (spec 034 residual)

Flagged by T2.5's review, 2026-09-06. `tomo/scripts/lib/inbox_state.py` fails open: an
unparseable or `item_key`-less line in `inbox-state.jsonl` is passed over rather than
aborting the run. An entry missing `item_key` therefore never reaches `done_keys`, is
never counted in the `declined` tally, and produces no per-item diagnostic — only the
generic "no done items to mark" if it was the sole entry.

Not reachable from a well-formed log: `item_key` is `required` + `minLength: 1` in
`state-entry.schema.json`, and `state-update.py` takes `--item-key` as a mandatory CLI
argument with no default. The fail-open is deliberate and inherited from the reducer's
prior tolerance.

Worth closing anyway on the same principle as T2.3's "a vanished item is now audible":
a truncated final line (disk full mid-write) is a real corruption shape, and the helper
should count skipped lines and let callers report them rather than swallowing them.
Small: a counter plus a stderr line in each of the two callers.

### Three more `listDir` consumers carry their own `type == "file"` check (spec 034 residual)

Found by T3.1, 2026-09-06, while unifying the two filters ADR-3 needs. Outside that ADR's
stated two-consumer scope, so deliberately left alone:

- `tomo/scripts/voice-precheck.py:52`
- `tomo/scripts/garden-audit.py:381`
- `tomo/scripts/shared-ctx-builder.py:204`
- `tomo/scripts/lib/moc_discovery_phase1.py:45` (`_is_md_file`, moved out of `moc-discovery.py` by #216) — added by T3.1's reviewer
- `tomo/scripts/vault-scan.py:259` (root-scan folder check) — added by T3.1's reviewer

Each classifies Kado `listDir` entries independently. `tomo/scripts/lib/attachment_index.py`
now exposes `is_file_entry(item)` — case-insensitive, None-safe, non-dict-safe — which is what
`discover_files` and `build_inbox_index` share. The three above could route through it too.

Worth doing because T3.1 found the divergence was not merely cosmetic: the old
`discover_files` predicate **crashed** with `AttributeError` on a non-dict entry where
`build_inbox_index` returned `False`. Any consumer still on a hand-rolled check carries that
same latent fragility. Not urgent — Kado emits lowercase literals and well-formed dicts today.

Note on scope: all five consume **different** `listDir` calls, not the inbox listing ADR-3
shares, so none belonged in T3.1. T3.1 reported three; its reviewer found two more, so the
"grepped, zero remaining" framing was correct for the two named call sites but not literally
repo-exhaustive. Whoever picks this up should re-grep rather than work from this list.

### `test_mark_captured.py` shadows the real `lib.doc_frontmatter` for the whole process

Found 2026-09-06 during spec 034's inbox-state hardening; pre-existing, not introduced by it.
Confirmed by `git stash` before any edit.

`tests/test_mark_captured.py` registers a fake `lib.doc_frontmatter` module via
`sys.modules.setdefault(...)`. That fake is missing `body_after_frontmatter`. Because
`sys.modules` is process-global, the fake shadows the real module for anything that imports
it transitively **later in the same pytest process**.

The file fails when run in isolation. It only passes in the full suite because some earlier
test happens to import the real module first — so the suite's health depends on collection
order, and a future reordering or a new `-k` selection can surface it without warning.

Fix shape: register the fake with the real module's full surface, or scope it with a fixture
that restores `sys.modules` on teardown, rather than a process-global `setdefault`.

Worth doing because the failure mode is invisible: the suite stays green while a real module
is silently replaced for every later importer in that process.

### Dead shell tests still assert the retired `inbox-orchestrator` exists

Traced 2026-09-06 while closing spec 034's voice-path recursion. `inbox-orchestrator` was
deleted under spec 018 (agent-architecture-cleanup), retired in favour of
`suggestion-conductor` + `synthesis-conductor`. Three stale references survive:

- ~~`tests/test-phase3.sh:141-144`~~ — fixed; the Classification Guard check now reads `inbox-analyst.md`.
- ~~`tests/test-004-phase3.sh:193,219`~~ — script retired; its live checks moved to `tests/test_retired_shell_checks.py`. Fed the missing path to a Python check and grepped it
  for `mcp__kado__kado-write`. Guaranteed to fail.
- `tomo/dot_claude/agents/voice-transcriber.md:261` — a boundary line reading "You do NOT
  invoke `inbox-orchestrator`, `inbox-analyst`, or any other agent". Harmless but it is an
  LLM-loaded runtime file naming an agent that does not exist, which is exactly the noise CON-5
  exists to keep out. One-word removal; the sentence stays sound without it.

These two `.sh` scripts are not pytest-collected, which is why they have been failing silently
for some time — spec 034 repeatedly confirmed them as "pre-existing, unrelated" via `git stash`
without anyone identifying the cause. This is that cause.

Fix shape: either retarget the assertions at the agents that replaced it, or delete the dead
blocks. Deleting is likely right — the format rules those greps guard moved with the agent.

`docs/XDD/specs/005-daily-note-workflow/solution.md:12` also names it; that is a historical
spec and should be left as written.

### The Hashi wire-hygiene test skips silently when offline

Observed 2026-09-06 during spec 034: `tests/test_instruction_render_wire_hygiene.py:317`
skips with "upstream Hashi schema unreachable — offline". Across three consecutive full-suite
runs on a quiet tree it skipped once and ran twice — a transient network hiccup is enough.

Why it matters more than a typical skip: this test guards a **cross-repo contract**. CON-4 of
spec 034 states that what Hashi receives must not change, and Hashi is a separate repository —
so this is one of the few tests standing between a wire-shape change here and a break there.
A contract test that quietly opts out on a network blip can pass a drift through on exactly
the run where nobody is watching, and the suite still reports green.

The skip itself is reasonable (the alternative is a hard failure on every offline run). The
problem is that it is **invisible**: `pytest -q` reports only a count, so the difference
between "3435 passed, 1 skipped" and "3434 passed, 2 skipped" is easy to read past.

Fix shape, cheapest first: vendor a pinned copy of the upstream schema and test against that,
refreshing it deliberately — turning a network dependency into a reviewable diff. Failing that,
make the skip loud (a warning summary that names the contract left unverified), or gate it so
CI treats an offline skip as a failure while local runs stay tolerant.

### The clash surface has outgrown two files — `suggestions-reducer.py` and `render_actions.py`

Observed 2026-09-07 during spec 034 T5.2, raised by that task's code-quality review and
deliberately declined at the time.

The file is now 2388 lines. The MiYo Constitution's L2 code-quality rule says files of dense
logic should be refactored along their natural seams beyond roughly 300-500 LOC, so this is
not a near miss — and T5.2 added about 195 lines to it.

The seam is already visible. `resolve_destination_clashes` and `_clash_reason` are
self-contained pure functions whose only outside dependency is `_dest_join`, which is itself
imported from `lib/render_actions.py`. They would move into a `lib/` module without dragging
reducer-internal state behind them, and the move would put the Pass-1 proposal logic beside
the Pass-2 guard logic that T5.3 is about to write against the same `_dest_join`.

Why it was declined rather than done: T5.3 builds directly beside this code, so extracting it
mid-phase moves ground the next task is standing on. A refactor folded into a task about
destination clashes is also precisely the scope creep the review gates exist to catch — the
right call is to do it deliberately, as its own change, not as a rider.

Best done after Phase 5 closes, when T5.2, T5.3 and T5.4 have all landed and the final shape
of the clash logic is known. Doing it before then means refactoring code that is still moving.

**Updated 2026-09-07 after T5.3.** The entry above was written during T5.2 and named only
`suggestions-reducer.py`. T5.3 grew `tomo/scripts/lib/render_actions.py` from 1659 to 1854
lines, and T5.4 took it to 2046 — equally past the Constitution's L2 ~300-500 guidance, and from the same task family.
Naming it explicitly matters: a deferral that covers a second file only by inference from
"the whole clash surface" is a deferral someone will read as not covering it.

Two concrete seams now, not one:

- `resolve_destination_clashes` / `_clash_reason` in `suggestions-reducer.py` (Pass 1).
- `validate_destinations` in `render_actions.py` (Pass 2) — about 90 lines doing several
  jobs: grouping claims by folded destination, consulting the vault, building the clash
  record, computing drop and withdraw bookkeeping, and filtering the action list. Well
  documented and thoroughly tested, so this is legibility rather than correctness, but it
  splits cleanly along those named concerns.

And one duplication that should collapse when they move: `make_folder_listing`
(`render_actions.py`) is a near-verbatim copy of `_vault_folder_notes`
(`suggestions-reducer.py`), including identical comments. Both cache one
`list_dir(folder, depth=1)` per normalised destination folder, both deliberately avoid a
per-name probe because CON-7 forbids measuring Kado's case semantics. Two copies of a
decision is exactly the drift shape this spec hit in T5.0c, where an emitter moved and its
paired consumer did not. The shared module is the fix, and Pass 1 and Pass 2 already share
ground via `lib/` — `_dest_join` is imported across that boundary today.

**Condition met 2026-09-08 — Phase 5 is closed.** T5.4 was the last task moving this code,
and T5.5 added `lib/source_link.py`, which is the first piece of the shared ground this
extraction would land in. The blocker was never the work; it was that the code kept
moving underneath it. It has stopped.

### `state-update.py --stem` is unvalidated, and an LLM writes it

Found 2026-09-07 during spec 034 T5.0c, as the assumption that task's implementer could not
verify from its own diff.

`lib/inbox_state.display_stem` returns `entry["stem"]` verbatim when present — its basename
fallback only guards a *malformed* entry. So everything rests on what writes that field, and
there are two writers with different guarantees:

- `inbox-triage.py:659,772` writes `Path(note_path).stem`, which can never contain a slash.
- `state-update.py:93` writes `args.stem`, a `required=True` CLI argument with **no
  validation**, documented as "display only; not used for lookups".

That documentation was true until T5.0c widened a comparison. `_same_note_as_any` in
`instructions-diff.py` applies `_keys_match` in both directions, so a multi-segment
`source_stem` like `Places/Dresden` would collapse against `100 Inbox/Places/Dresden` — two
notes the emitter keeps distinct. The state-entry schema permits it: `stem` is
`{"type": "string", "minLength": 1}` with no pattern.

What makes it reachable rather than theoretical: `state-update.py`'s callers are
`tomo/dot_claude/agents/inbox-analyst.md` (four sites), an LLM-loaded runtime file where the
model substitutes `<stem>` itself, with no instruction that it must be a bare filename. And
recursion is what put subfolder notes in front of that agent — handling
`100 Inbox/Places/Dresden.md`, writing `Places/Dresden` is a plausible thing for a model to do.

Cheapest fix is a guard at the CLI boundary, where it is deterministic: reject a `/` in
`--stem`, or take its basename. A schema `pattern` would catch it a layer later. Worth doing
before the next live run over a subfolder-heavy inbox, since that is the first time the
analyst meets these paths at scale.

## ~~Cross-run document join — a stale structured doc can bind a wrong anchor~~ — FIXED

**Found 2026-09-08** by T6.4a's implementer, as the assumption its diff could not verify. **Fixed
2026-12-30** in spec 052 T5.5: each document is read by the files of its own run, pairwise as asked
for below. See `docs/tomo/scripts/lib/suggestions_doc_source.md` and, for the tag-handler groups,
`docs/tomo/scripts/lib/approved_groups.md`.

`suggestion-parser.py` resolves both `_own_doc_path` and the companion `_resolve_doc` by falling
back to a **single cwd-relative filename** (`tomo-tmp/suggestions-doc.json`,
`tomo-tmp/suggestions-fan-doc.json`). Nothing checks that the `run_id` in the markdown being
parsed matches the `run_id` of the document it binds against.

**Reachable**: `suggest-handling/SKILL.md:30` clears only `tomo-tmp/items` and
`tomo-tmp/inbox-state.jsonl`. The structured documents are never cleared — a live instance was
observed holding `tomo-tmp/*.json` files from June and July.

**Consequence, and why it is asymmetric**: the *identity* join degrades safely, because
`bind_section_item_key`'s stem cross-check (`:1913`) rejects a mismatched entry and leaves the key
unset. The *anchor* join has **no such cross-check**, so a stale document with an overlapping
section id binds a **wrong placement anchor** silently — a MOC bullet lands under a heading from
another run.

**The naive fix is wrong.** A companion merge legitimately pairs two documents with *different*
`run_id`s — the primary from one run, the fan from the next (observed live:
`2026-09-08T17-07-05Z-807b53` and `...T18-06-09Z-afc46b`). Any check must be **pairwise** — each
markdown against its own structured doc — never equality across the pair.

Not caused by spec 034, but 034 introduced the doc-join mechanism that makes it reachable. Left
out of T6.4a deliberately: it is a distinct defect with its own fix, and T6.4a's scope was already
widened once.

## `suggestion-parser.py` loads its own structured doc four times

**Found 2026-09-08** by T6.4a's code-quality review.

T6.4a's companion path loads `_resolve_doc` once and reuses it for the item-key map, the anchor
map and the topic members. The **pre-existing primary path was not retrofitted**: `_own_doc_path`
is read from disk four separate times — inside `load_doc_anchor_map`, then `_load_json_doc` at
`:2278`, `:2383` and `:2421`. The `docs/tomo` mirror's claim that "the document is read once
instead of three times" is true only of the new half.

No correctness impact — small JSON, single-process invocation. But the two paths now do the
identical shape (resolve doc → key map → anchor map → member map) with separate variable names
and no shared helper. A `_load_doc_bundle(path) -> (item_keys, anchor_map, members)` would
collapse the duplication **and** the redundant reads in one move, and is a net LOC reduction in a
file the constitution already flags as too large.

Deliberately not done in T6.4a: it refactors a path that task did not break, on a task whose scope
had already widened once, while a live validation run was waiting on it.

## ~~A destination clash leaves orphaned `pending-move` staging notes~~ — FIXED

**Found 2026-09-08** in the T6.4 live run. **Fixed 2026-09-09** as spec 034 T6.4c.

The fix rewrites `manifest.json` after both guards, so `upload-rendered.py` never writes a
staging note whose move was withheld. Both premises below turned out wrong in a way that
mattered: Pass 2 does **not** render into the inbox — it renders locally and a separate
process uploads from the manifest — and the residue also occurs for
`suppress_moves_for_unfiled_attachments`, not only for the destination clash. The live case on
2026-09-09 was in fact the attachment one. Neither of the two "possible closes" below was
taken; see `docs/tomo/scripts/lib/render_actions.md` (T6.4c) for why.

Pass 2 renders each approved atomic into the inbox as a staging note
(`doc_type: rendered-note`, `state: pending-move`) **before** `validate_destinations` runs. When
the clash guard then withholds both claimants (T5.3), their staged files are already written and
stay in the inbox waiting for a move that will never be emitted.

Observed: two `2026-09-08_1813_elbe-schifffahrt-...` files, one per withheld claimant.

`pending-move` is excluded from fresh-source discovery, so they are not re-ingested — no loop, no
data loss. But nothing detects or removes them either: `detect_orphaned_state` covers *captured
source items whose downstream docs vanished*, a different case. The instruction set tells the user
to rename one item and re-run Pass 2, and that re-run renders a **new** pair, leaving the old pair
behind indefinitely.

Correctness is unaffected — the guard's own promise ("every source note below is untouched in the
inbox") holds. This is residue the user has to clear by hand, and it accumulates once per clash
per re-run.

Two possible closes: render after validation rather than before, or have the clash record carry
its withheld staging paths so something can clean or reuse them. The first is the larger change
and would also stop paying Kado writes for notes that are then withheld.

## OPEN — spec 034's per-item token cost was never measured

**Recorded 2026-09-09** at spec 034's close-out (T6.5).

The SDD's Quality Requirements table carries a row `≤ $0.65 subagent, ≤ $0.70 total`, to be
measured against the 21-item baseline via `measure-f47-token-cost.py --session-latest`. It was
not measured for this spec: the tool keys on a `lifecycle.discovery` marker that the runs
exercising these paths do not all carry, and none of the six live runs was a 21-item run made
under the tool.

Not a blocker for 034 and not a regression: the cost claim 034 itself makes is the **base Kado
call count** (F9/ADR-3, 3 → 2), measured seven times over and recorded in
`docs/evolution/inbox-cost-log.md`. The dollar figure is a standing budget inherited from F-47.

What closing this needs: either a run instrumented so the tool can key on it, or an honest
decision that the budget row belongs to F-47's own validation rather than to every spec that
touches the pipeline.

## ~~Link coverage fails for any title containing a sanitised character~~ — FIXED

**Fixed 2026-09-09** as spec 034 T6.4b: the field was split into `source_note_title`
(raw display text, on the wire) and `source_note_stem` (the vault key, Tomo-internal,
stripped before the wire). The same defect had a second victim —
`_subtract_unresolvable_links` joins the same two forms — now covered too. Kept below
for the diagnosis, in particular the entity theory that was wrong.

**Found 2026-09-08** in the T6.4 live run, by reading the container's own session transcript —
the instruction document alone did not show it.

`instructions-diff.py`'s link coverage matches exactly (`:634`,
`a.get("source_note_title") == stem`). The **emitter** puts the *sanitised* title into
`link_to_moc.source_note_title`, while `derive_expected` puts the *raw* title in. Any title
containing a character `sanitize_stem` replaces — `\ / : * ? " < > |` — therefore never matches,
and the audit hard-fails a run whose instruction set is correct.

Observed live:

| | value |
|---|---|
| emitted (`I07`) | `Elbe-Schifffahrt**-** Tschechischer Pegel bei Usti nad Labem …` |
| expected (`S01`) | `Elbe-Schifffahrt**:** Tschechischer Pegel bei Usti nad Labem …` |

The link itself was emitted correctly and points at the right MOC — only the audit's join fails.
Two sibling items in the same run passed solely because their titles carry no forbidden character.
**A colon in a title is not exotic**: the analyst produced this one unprompted, so this fires on
ordinary content.

**The likely correct fix is at the emitter, not the audit.** Under ADR-2 `source_note_title` is a
**display** field; carrying a sanitised *filename* in it is the category error. Making the audit
compare sanitised forms on both sides would hide that rather than fix it, and would also make the
field's meaning depend on who reads it.

Same class as T6.0d: an audit that hard-fails a correct run, so the user reads it as Tomo drifting
from its own instruction set.

**Note for whoever picks this up**: the container's orchestrator diagnosed this as an HTML-entity
mismatch (`&amp;` vs `&`) after seeing the MOC name `Elbsandstein & Tschechien 2026 (MOC)` in the
failure line. That was a rendering artefact of its own terminal — no `&amp;` exists anywhere in
the artefacts or the vault. Reproducing the audit directly is what showed the real cause.

## CLOSED — `instructions-diff.py`'s coverage audit doesn't reconcile spec 036's daily/tag-handler withdrawals

**Recorded 2026-09-17** during spec 036 T4.3 (withdrawal reporting), as the required
`instructions-diff.py` paired-consumer check for the new `tomo.delete_withdrawals` key. Not fixed
in T4.3 — out of that task's scope (its success criteria are the three report surfaces: stderr,
the `tomo` block, and markdown; none is the coverage audit) and not caused by it.

`derive_expected` builds `expected_deletions` for a daily-only origin (an accepted daily entry
naming no confirmed note) and for a tag-handler group's sources from the **suggestions document
alone** (Pass 1) — before the renderer ever runs a guard. Before spec 036, that was safe: a
daily-only delete whose daily note turned out missing was still **emitted** (the Problem
Statement's P2/Bug A), so the audit's expectation and the renderer's output agreed, if wrongly —
the bug was silent data loss, not a false audit FAIL. Spec 036 Phase 2/3 fixed the emission
(`withdraw_unjustified_deletes` now withdraws that delete), which is correct, but nothing
subtracts the newly-withdrawn delete from `expected_deletions`/`counts["delete_source"]` the way
`_subtract_withheld_moves` already does for `destination_clashes`/`attachment_suppressions`
(reading the pre-existing nested `withdrawn_deletes` path list). The same gap applies to F3
(a tag-handler group with an unresolvable `target_path` now emits zero deletes, per T3.1/ADR-5,
but `derive_expected`'s tag-handler block still expects one per source unconditionally).

**Net effect**: a live `/inbox` run that hits a daily-note-missing or unresolvable-tag-handler-group
case can show `RESULT: FAIL — count or coverage mismatch` on an instruction set that is actually
correct — the same failure class `_subtract_withheld_moves`'s own docstring describes for the
guard it does cover ("the conductor's STRICT stop halts the run with a message that misdiagnoses
the guard as drift").

**What closing this needs**: a subtraction reading `tomo.delete_withdrawals` (spec 036 T4.3) —
generically, by `source_path`, across every cause — to prune `expected_deletions` the same way
`_subtract_withheld_moves` does today for the two guards it already covers; likely one function
replacing (or added beside) `_subtract_withheld_moves`, since `delete_withdrawals` already
generalises across all five drop-causing guards where the nested `withdrawn_deletes` only ever
covered two. See `docs/tomo/scripts/instruction-render.md`'s "T4.3 —
`tomo.delete_withdrawals`" entry for the full shape of the new key.

**Closed 2026-09-18** by `3c8170c`, which added `_subtract_withdrawn_deletes` to
`instructions-diff.py` — the generic, `source_path`-keyed subtraction across every cause that the
paragraph above asks for, guarded against double-subtracting the clash/suppression withdrawals
`_subtract_withheld_moves` already removed. Found still marked OPEN during spec 036 T4.6
traceability; the fix shipped, the entry was never re-marked.

## CLOSED — an `after-<action>` hook fires on a FAILED action and mutates an innocent note

**Found 2026-09-21** during the spec 036 live validation, run `tomo-hashi-run-log_2026-09-21T1150`.

`I01 move_note` failed against an occupied destination (Hashi's collision guard, correctly refusing
to clobber). The run log nonetheless records on that same failed row:

```
hook note: after-info: alias -> "Zettelkasten-Nummerierung kodiert Verzweigung, nicht Chronologie (HASHI)"
```

The occupant — a note that merely happened to sit at the destination, with no relationship to the
run — came out of it with an `aliases:` entry naming a note that was never moved there. Its body was
untouched, so Hashi's F5-AC6 guarantee ("the squatter's content ... unchanged") holds as written;
the frontmatter is outside that wording.

**Originally recorded as "two separable causes, one ours" — that apportionment was wrong, and the
consumer corrected it in our favour.** Their `docs/hooks.md` has stated since v0.1 that
`after-<action>.cjs` *"runs after the action's handler **succeeds**"*. Our hook was written to that
published contract; the contract was right and their executor did not honour it. Nor was there a
field we ignored — `HookContext` is `{action, app, logger}`, with no outcome, documented or
otherwise, so no author could have guarded on it even suspecting the truth.

Their own account of how it survived review is worth keeping: a handler that **threw** hit a
`continue` and never reached the after-hook, while one that **returned** `{kind: "failed"}` fell
through and fired it — two failure modes, two behaviours, neither pinned by a test, under a comment
reading "runs regardless of handler outcome" that looked like intent.

**Closed 2026-09-21 by the consumer** (`7f0f079`, PR #137). After-hooks are now gated on the same
condition that graduates an action to `applied: true`: they run for `applied` and `skipped-already`,
are skipped for `failed`, and never dispatch for `skipped-dependency` or `skipped-cancelled`. The
invariant is now **"if a hook ran, the change is on disk"**, so a hook never needs an outcome guard.

**Do NOT add an outcome guard** to `tomo/dot_claude/skills/hashi-hook-author/` or to the vault's
`.tomo-hashi/hooks/*.cjs`. The consumer asked for this explicitly: such guidance would document
their bug as a rule for our authors, and the guard would be dead code against a contract that once
again holds. They declined to add an `outcome` field to the hook context for the same reason — it
would leave every hook already in a vault a footgun. If a hook that deliberately observes failures
is ever wanted, it is an explicit request to them, not a side effect to rely on.

## OPEN — run logs are kept out of Pass 1 by a prompt line, not by the triage

**Found 2026-09-21** while checking whether a known trap was still live. It is.

Hashi's run logs carry `tomo_skip_inbox_analysis: true`, and `tomo/dot_claude/agents/
inbox-analyst.md:97` honours it. But `inbox-triage.py` has no knowledge of the flag — a repo-wide
grep finds it only in `garden-audit-render.py`, `suggestions-reducer.py` and that one agent line.
Triage selects Tomo documents with `search_by_frontmatter("tomo.doc_type=...")`, and a run log
carries no `tomo.doc_type` at all, so it is not recognised as a Tomo document and lands in
`fresh_sources` like any ordinary note.

**Net effect**: the only thing standing between a run log and being analysed as a source note is an
LLM following one line of its agent definition. It has failed before — two Pass 1 runs were
previously polluted with `unreadable_result` from exactly this. Two run logs are sitting in the test
vault's inbox as of this entry.

**Second symptom, observed 2026-10-13** (spec 039 T6.3, run `2026-10-13T13-03-47Z-070715`,
`/inbox --recover`). The prompt line held: the analyst skipped
`tomo-hashi-run-log_2026-10-13T1501.md`. But its skip branch writes `--status done` to the state
file, and `mark-captured.py` stamps every `done` item. The run log came out of the run carrying
`tomo: {doc_type: source, state: captured, …}` beside its own `tomo_skip_inbox_analysis: true`.
From then on it sits in the `captured` bucket: every `--recover` re-intakes it, and it counts as a
captured source with no downstream document. The same triage-level exclusion closes both symptoms.

**What closing this needs**: teach `inbox-triage.py` the flag so the exclusion is deterministic,
rather than leaving a data-quality guard to prompt adherence. Directly relevant to
[#174](https://github.com/MMoMM-org/miyo-tomo/issues/174) — this is the untestable layer that issue
is about, caught doing real work.

## OPEN — `suggestions-reducer.py` is 2514 LOC, and spec 037 T1.1 made its extraction seam visible

**Recorded 2026-09-22** by the code-quality review of `a082b7c`, as an advisory finding on a task
that otherwise passed clean.

The file is well past the Constitution L2 guidance (~300–500 LOC of dense logic). That on its own
has been true for a while and is not news. What changed is that T1.1 hoisted the old `main()`-nested
`_vault_folder_notes` closure into a module-level class `_VaultFolderLookup`
(`suggestions-reducer.py:310-389`) which has **zero remaining coupling to `main()`'s locals** — it is
constructed with nothing but a `kado_client`, and the new test already loads it standalone via
`importlib`.

So the seam the size guidance points at is now an actual, named, dependency-free unit rather than a
general wish that the file were smaller. `tomo/scripts/lib/` is where it would go, beside
`render_actions.py`'s own join helpers that it calls.

**Not done here deliberately**: T1.1's mandate was to generalise the helper, and T1.2/T1.3 wire the
new `.assets()` method into a real collision check. Moving the class mid-phase would put a file move
in the middle of three tasks that all touch it. Revisit after spec 037 closes.

Sibling entry: `garden-audit-render.py` is 1387 LOC, same guideline, different file.

**Second seam, added 2026-09-22** by the code-quality review of T1.4: `detect_attachment_conflicts`
now takes five parameters, two of them optional callables (`asset_listing`, `folder_listing`) that
**come from the same `_VaultFolderLookup` instance at every call site** — `main()` and all tests
pass `lookup.assets` and `lookup.occupied_by_folder` together, never independently. A single
`folder_lookup: _VaultFolderLookup | None` parameter would drop the count to four and remove one
`is None` branch without losing the "no Kado client means no capability" semantics, which are real
production states rather than test scaffolding. `content_reader` stays separate — it genuinely comes
from a different object (`kado_client`).

**Not done mid-phase deliberately**: the signature is consumed by T1.2's, T1.3's and T1.4's test
files. Changing it while Phase 2 renders from the same structure would put a signature churn between
the tasks that produce the data and the tasks that display it. Revisit with the extraction above.


## RESOLVED — a folder occupying an attachment destination (spec 037)

**Recorded 2026-09-22, resolved the same day by spec 037 T1.4.** Kept rather than deleted because
the shape of the mistake is worth having on record.

`requirements.md` Edge Case Scenario 7 asked that a destination held by a **folder** become a
conflict. It did not, and the cause was one line of a sibling task: T1.1's `_VaultFolderLookup._map`
drops every listing entry whose `type` is not `"file"`, so the name never read as occupied. T1.3
shipped with the row unmet, and its spec-compliance review is what surfaced it.

**How it was closed**: additively. `_map`, `notes()` and `assets()` are untouched — widening them
would have leaked folder-admission into the note path and broken spec 034 T5.2. Instead
`_VaultFolderLookup.occupied_by_folder()` reads the same cached raw listing and returns only what
that filter drops, and `detect_attachment_conflicts` takes it as a fifth injected callable. The
folder verdict is `same_file: false` decided from `entry.get("type")`, with **no content read** —
pinned by a test, because a `false` derived from a caught read error is indistinguishable in the
output from a correct one.

**The lesson worth keeping**: the gap was invisible to Phase 1's own tests because the filter that
caused it lived in a task that had already passed review. A requirement can be unmet by code nobody
in the current task is looking at. Mechanism written up at
`docs/tomo/scripts/suggestions-reducer.md:1183`.

## OPEN — the suggestions renderer and parser still agree by duplicated English literal

**Recorded 2026-09-23** while fixing one instance of it in spec 037 T2.4.

`suggestions-reducer.py` writes the decision section's English text; `suggestion-parser.py`
recognises it by matching substrings of that same text. Neither shares a constant with the other,
so the agreement is a convention nothing enforces.

**One instance is fixed**: the rename-impossible marker now lives in
`tomo/scripts/lib/attachment_conflict_states.py` and is imported by both. That one was fixed
because it was live-dangerous — the phase had already reworded that exact line twice, and a third
reword would have resolved a ticked rename to `remedy: rename` with no destination, breaking PRD
Rule 6 with every test still green.

**Two more of the identical shape remain**, deliberately not fixed in that task to keep a fix from
becoming a refactor:
- The three remedy labels. The parser matches `label.startswith("rename" / "keep in inbox" /
  "ignore")` (`suggestion-parser.py:~2328-2334`) against the reducer's own bare literals
  `"Rename to"` / `"Rename — …"` / `"Keep in inbox"` / `"Ignore ("`
  (`suggestions-reducer.py:~1517-1524`).
- The section heading. `"## Attachment Conflicts"` is built at `suggestions-reducer.py:~1480` and
  matched by exact string equality at `suggestion-parser.py:~2304`.

**Why it is not urgent**: these labels have no reason to change, and a reword would break loudly —
the parser would find no checkbox at all and the entry would resolve to `ignore` by Rule 3, which
is the safe direction. The fixed instance was different precisely because its failure was silent
and produced an action with no destination.

**What closing it needs**: move the three labels and the heading into
`attachment_conflict_states.py` beside the marker, and decide whether a round-trip test per label
is worth more than the constants alone. The round-trip test added for the marker
(`tests/test_037_fix_render_parse_round_trip.py`) is the pattern.

## OPEN — an embed rewrite cannot tell two attachments apart when they share a basename

Spec 037 T3.3 rewrites `![[...]]` embed targets when the owner renames an
attachment. `rewrite_renamed_embeds` (`tomo/scripts/lib/embed_rewrite.py`)
matches the literal body text to a renamed attachment **by basename**, and that
is the finest matching the data allows.

**Where it breaks.** Two attachments in different inbox folders sharing one
basename — `100 Inbox/Scans/karte.png` and `100 Inbox/Fotos/karte.png` — both on
one note's `attachments[]`, both embedded as a bare `![[karte.png]]`. If only
the first is renamed, the rename map is keyed `"karte.png" → "karte (2).png"`, so
**both** occurrences are rewritten. The second now names a file the run never
filed, which is the defect class spec 037 exists to close, reached by a different
route.

**Why basename is the only handle.** `item["attachments"]` carries resolved paths
only. `inbox-triage.py` keeps the as-typed `embed_target` for **unresolved**
references (`:325,340`) and discards it for resolved ones (`:321`), so by the time
the rewrite runs there is no per-occurrence text left to disambiguate against. A
bare `![[karte.png]]` in the body has no path component to compare either.

**What a real fix needs.** Per-occurrence link metadata threaded from Kado
(`list_notes(fields=["links"])`, the source `attachment_index.md` records the
read path as having moved to) through triage to render time, replacing the flat
`attachments[]` list — or triage preserving `embed_target` for resolved refs too.
Both are wire changes across a pass boundary, well outside T3.3's scope.

**Why it was accepted rather than fixed.** The shape is narrow: the same basename
must exist in two different inbox folders, both be embedded in one note, and be
embedded identically. Obsidian cannot distinguish them typographically either —
it resolves by its own shortest-path rule — so the note as written is already
ambiguous about which file it means. `_build_move_asset_actions`'s own
`claimed`/`collision` machinery already treats this shape as a naming problem on
the filing side and reports it, just not in a form the rewrite can consume.

Documented at three sites so a future reader meeting it in a real vault can
recognise it: `rewrite_renamed_embeds`'s docstring,
`docs/tomo/scripts/lib/embed_rewrite.md` ("Basename Matching, Not Full-Path
Matching"), and `docs/tomo/scripts/instruction-render.md`'s T3.3 section.

**Narrowed 2026-10-12 by spec 039 T4.4** (`186bfa5b`), still OPEN. The rewrite now matches by
the resolver's own rule over the note's attachments: a bare `![[karte.png]]` shared by two of
them resolves to neither and is no longer rewritten for either, and a path-qualified embed
reaches only its own source. What remains is the bare embed left unrewritten for a renamed
attachment in this shape — unchanged text, not a wrong rewrite.

**Status at spec 039 close-out (2026-10-13): still OPEN, deliberately.** The wrong-rewrite half is
closed and pinned by `test_a_bare_name_shared_by_two_of_the_notes_attachments_is_left_alone`
(`tests/test_039_t4_4_embed_rewrite_reads_plan.py`, `186bfa5b`) plus the path-qualified cases
beside it (F4-AC1..AC3). The unrewritten half is not closable without the per-occurrence link
metadata described above, and spec 039 did not take it.

## OPEN — Force Atomic Note bypasses attachment conflict detection entirely

**Recorded 2026-09-28**, found while diagnosing why spec 037's first live T4.3
run produced no conflict. **Traced in code; not yet measured against a live
run.**

`detect_attachment_conflicts` (`suggestions-reducer.py:582`) contributes only
`create_atomic_note` actions that are **not suppressed** — documented and
deliberate: a sub-worthy atomic stays in the inbox, Pass 2 moves nothing for it,
so its attachments claim no destination. The same filter the note clash-claims
loop applies.

The gap is that suppression is not final. **Force Atomic Note** is a supported
Pass-1 owner action that un-suppresses the item, and by the time it is ticked
the conflict scan has already run and skipped that item. Nothing re-checks.
`_build_move_asset_actions`'s docstring is explicit that a source absent from
`attachment_conflict_remedies` is "treated as a plain attachment — same as
`ignore`", and there was, as of this entry, no occupancy check anywhere in Pass 2:
`path_exists` did not appear in `instruction-render.py` or `render_actions.py`.
**That sentence is no longer true — see the update below.**

So a sub-worthy note whose attachment collides with an occupied vault
destination can still be filed with a bare `move_asset`, no remedy offered, no
warning rendered — the exact 2026-09-15 failure spec 037 exists to close,
reached through a path the spec does not cover.

**Why it was not fixed in flight.** Spec 037's PRD scopes conflict detection to
Pass 1's reducer, and the force-atomic tick arrives after that. Closing it means
either re-running detection after parsing the ticks (a second Kado folder
listing, against the SDD's cost budget) or carrying occupancy into Pass 2 (a
wire field, which ADR-5 deliberately rejected). Both are design decisions, not
fixes.

**How to measure it.** Take a sub-worthy inbox note embedding an attachment
whose basename already exists in the asset folder, tick Force Atomic Note in the
suggestions document, and apply Pass 2. Expect one `move_asset` into the
occupied destination and a Hashi refusal, with no Attachment Conflicts section
anywhere in either document.

**Updated 2026-10-13 by spec 039 (F3, `354afb9a` plan, `651ed308` projection): narrowed, still
OPEN.** Pass 2 now checks the `move_asset` target against the vault when the attachment has no
remedy or a Rename/Keep remedy. It skips the check for an explicit Ignore (F3-AC4) or a folder
Kado could not answer for (row 9). (Decision-table row 8, `lib/attachment_plan.py`; PRD F3-AC1/AC2, pinned by
`test_row8_non_conflict_attachment_onto_now_occupied_target_f3_ac2` in
`tests/test_039_t4_2_attachment_plan.py`). The force-atomic note's attachment onto an occupied
destination is therefore withheld in Pass 2 with a named reason, its embeds untouched and the
origin kept (F6) — no bare `move_asset` into the occupied path, no Hashi refusal. What remains
is Pass 1: the reducer's conflict scan still skips the un-suppressed item, so no Attachment
Conflicts section and no rename remedy is offered for it, and the owner learns of the clash
only from the Pass 2 report. The "How to measure it" expectation above is therefore obsolete;
the live measurement was never taken.


## OPEN — spec 037's remedy does not survive Pass 2's JSON-only path, and silently becomes `ignore`

**Reported by Hashi 2026-09-29**, the day spec 037 merged, and **reproduced
against our own code** rather than accepted on their analysis:
`tests/test_037_remedy_lost_on_the_wire_path.py` (4 passing, 1 strict xfail).

The chain, every link in this repo:

1. `tomo/schemas/suggestions-wire.schema.json` carries no attachment-conflict
   field. Its own top-level description states the invariant this violates:
   *"every editable decision the markdown offers is carried here."*
2. `suggestion-parser.py:492` hardcodes `"attachment_conflict_remedies": []` in
   `build_from_wire`. The comment beside it states the premise correctly and
   stops there — the consequence was never traced.
3. ADR-026: an `emit_digest` mismatch makes Pass 2 rebuild from the wire alone
   and never re-read the markdown.
4. `_build_move_asset_actions` treats an absent source as a plain attachment —
   its docstring says "same as `ignore`".

So a user ticks **Rename**, anything edits the wire, and Pass 2 emits the
**Ignore** outcome: the move goes out against the occupied destination, Hashi
refuses it, and the owning note is filed and its source deleted regardless. The
user chose the safe remedy and got the unsafe one, and nothing reports a
problem — the failed move is now an expected class, and Pass 2 sees a
well-formed document.

**Why spec 037's suite could not see it.** The wire path was tested only for
conflict-FREE runs, on byte-identical golden parity. A conflict run through the
wire is not expressible, because the field does not exist — so the one case
that loses data is the one no fixture could build. The hardcoded `[]` was even
deliberately proven load-bearing for that parity, which is true and was the
wrong question.

**Also a gap before it is a defect:** Hashi's editor reads the JSON, so a user
reviewing there never sees the collision and cannot choose a remedy at all.

**What closing this needs** — a consumer-coordinated wire change, so a spec of
its own. Hashi named what their editor must read (their shape, explicitly not a
spec): the owning suggestion, the attachment path, the occupied destination,
the remedy as an editable enum defaulted the way the markdown pre-ticks it, and
the rename target. They would rather join on `item_key` than on a stem, after
the namesake collision. They have offered to demonstrate the loss by
hand-crafting a collision document if it should be shown rather than argued.

**Owner decision 2026-09-29, and it widens this** — *"Hashi soll das Ziel
umbenennen können und wir auch."* The rename target must be **editable on both
surfaces**, not merely displayed. So the wire field carries a name the owner may
have written, not only one Tomo computed, and Hashi's control is a text field
rather than a label.

Today **neither** surface can do it, and ours fails worse: the markdown renders
the computed name inside a checkbox label, so it looks editable, and
`_join_attachment_conflict_remedies` reads `proposed_name` from the structured
doc and never from the rendered text. An owner who overtypes the name gets the
computed one, silently. Measured and pinned in
`tests/test_037_typed_rename_target_is_ignored.py` (2 passing, 1 strict xfail).

That is the same class as the four owner-facing sentences corrected on
2026-09-28/29 and as the wire loss above: a surface offering something it does
not honour. Three instances in one spec is the pattern worth carrying forward,
not the individual fixes.

**What honouring a typed name additionally needs** — this is why it is a spec
and not a parse tweak:

- **Sanitisation** to an Obsidian-safe filename (`lib/obsidian_filename.py`), or
  the owner can write a name that cannot exist.
- **A freeness check** against the same vault listing `_propose_asset_name`
  already consults, since a typed name can collide exactly like the original.
- **A defined answer when the typed name is also taken.** Falling back to the
  computed name silently would re-create the defect being fixed; the likeliest
  answer is that Pass 2 reports it and files nothing, but it is a decision.
- **Agreement on where validation happens.** If Hashi's editor validates and
  Tomo's markdown does not, the two surfaces diverge again — which is the shape
  this whole entry is about.

**Owner decision 2026-09-29 on validation — deliberately minimal.** Pass 2
checks the typed name, surfaces a problem if there is one, and records it in the
instruction document. **Nothing more** — no repair, no silent substitution, no
blocking. Hashi validates too, directly in the editor, for immediate feedback.

Two checks, two jobs, and that is the point rather than duplication: Hashi's is
UX and may be skipped or bypassed; Tomo's is the one that must be *recorded*,
because the instruction document is the artefact the owner reads afterwards.
Same shape as the standing ruling on Hashi's own destination check — defence in
depth, not a replacement.

Note what this rules out: Pass 2 must **not** fall back to the computed name
when the typed one is unusable. That would be the defect this entry exists to
close, wearing a different hat.

### The parity question this raised, and its answer

Asked by the owner 2026-09-29: does Hashi know everything the markdown now
offers, so they can mirror it? Audited by reading their source (read-only;
`src/ui/suggestions-view/`):

| Decision the markdown offers | Wire field | Control in their editor |
|---|---|---|
| Approve / Skip | `decision` | ✅ |
| **Delete source** (the tri-state's third leg) | `delete_source` | ❌ **`setDeleteSource` exists in `src/suggestions/transforms/suggestion.ts:170` and is called from nowhere** |
| Keep source files | `keep_source` | ✅ `SuggestionsTab.ts` |
| Force Atomic Note | `force_atomic` | ✅ `SuggestionsTab.ts`, `DailyTab.ts` |
| MOC choice | `candidate_mocs` | ✅ |
| Daily: Accept | `accepted` | ✅ |
| Tag-handler group | `approved`, `keep_source` | ✅ |
| **Attachment-conflict remedy** | **none** | ❌ (this entry) |

So there are **two** gaps, not one — and our first classification of the second
one was **wrong**. Corrected 2026-09-29 by Hashi, with evidence:

- The **remedy** has no wire field, so a value set in the markdown is
  *destroyed* on write-back. Data loss.
- **Delete source** has a wire field — and it is **the same data loss**, not a
  milder capability gap. We reasoned that presence on the wire meant a markdown
  tick rides through their model. Presence is necessary and not sufficient:
  what rides through is the **JSON's** value. `ObsidianSuggestionsDoc.load()`
  reads the `.json` only and never opens the `.md`, and `composeCourtesyMarkdown`
  regenerates a body carrying no per-item checkboxes at all — so the tick never
  reaches their model, and `build_from_wire` then reads `delete_source: false`.
  Same five-step chain as the remedy, same silence: the owner chose delete and
  both channels say keep.

We had flagged "it round-trips" as inference rather than a claim, correctly —
the inference was the wrong half. What *is* verified: `save()` writes
`JSON.stringify(model.doc)` whole, so fields the editor never touches are
preserved byte-for-byte **when a save happens at all**.

The difference that matters is sequencing, and it is better news than our
framing: `delete_source` already has its field, so closing it needs **no wire
change**. It is a control, and it is theirs — their issue
[#140](https://github.com/MMoMM-org/miyo-tomo-hashi/issues/140), which was
blocked only on our flag-semantics answer (below).

**The larger answer is no, and structurally so.** Nothing tells Hashi what the
suggestions markdown offers. Every feature has reached them through a handoff
somebody remembered to write, and 037 is what happens when one does not — the
remedy reached their editor through no channel at all. There is no inventory
either side can check a new feature against. Proposing one as part of spec 038:
a single table of the markdown's editable decisions with their wire field and
their status, owned here and sent on change. It is the artefact that would have
made 037's gap visible at design time rather than on merge day.

**Interim truth for users** — corrected 2026-09-29, because both sides first
stated it more alarmingly than it is. Hashi's `save()` is dirty-gated
(`if (!model.dirty) return;`), so an editor **opened, read and closed writes
nothing** and both files stay byte-identical. The trigger is one *saved edit*,
anywhere in the document. Accurate sentence: *tick the remedy in the markdown,
then do not save an edit in Hashi before Pass 2 — reading in Hashi is safe.*

Still not documented for users — it is an unpleasant instruction and the fix is
cheap enough that it should not outlive one spec. But if it is ever said out
loud, it should be the accurate version.

### The flag semantics their control was blocked on — measured, not read

Hashi asked which `(decision, keep_source, delete_source)` combinations Pass 2
honours, and declined to infer it from the field names: *"we have coupled two
wire fields on a plausible reading before and got it wrong twice in a row."*
Answered by execution — `tests/test_delete_source_flag_triple.py`, 8 passing,
driving `build_from_wire` into the real `_build_delete_source_actions`:

| `decision` | `keep_source` | `delete_source` | origin note |
|---|---|---|---|
| approve | false | false | **deleted** — paired with the `move_note` (site 3) |
| approve | false | **true** | **deleted** — identical; the flag changes nothing |
| approve | true | false | kept |
| approve | true | **true** | **kept** — `keep_source` wins |
| skip | false | false | kept (no action at all) |
| skip | false | **true** | **deleted** — site 1, the explicit user delete |
| skip | **true** | **true** | **deleted** — `keep_source` is never consulted |

Their inference was right: `delete_source` is the **skip** leg, inert under
`approve`. Two things fall out that they did not ask about:

- **`(skip, keep_source=true, delete_source=true)` is contradictory and the
  delete wins** — not by precedence, but because `build_from_wire` never copies
  `keep_source` into a skipped entry, so the builder cannot see it. A control
  offering both would let the owner tick "keep" and lose the file.
- **The two Pass-2 paths normalise `delete_source` differently.** The markdown
  parser forces it to `False` on an approved item
  (`suggestion-parser.py:932` — *"If Accept is checked, Delete is irrelevant"*);
  `build_from_wire` copies it through unchanged. Inert only because no consumer
  reads a confirmed item's copy of the flag. The wire can hold a state the
  markdown cannot express, and the invariant holds on one path only — the same
  shape as everything else in this entry, caught before it cost anything.

Both mutations that the table's load-bearing rows depend on were run and did
turn the right tests red (site 1 disabled, site 3's `keep_source` check
removed), so "these tests measure the table" is measured rather than asserted.

### The inventory: Hashi wants it as a vendored file, not prose

Answering our proposal, they asked for it in a shape they can **execute**: one
JSON file in this repo, one row per editable decision (`markdown_control`,
`wire_field`, `editable`, optional `note`), vendored on their side exactly as
they vendor `hashi-instructions.schema.json`. They keep a coverage map (wire
field → the control that edits it, or an explicit "deliberately not covered"),
and a test joins the two — **a vendored row their map does not mention fails
their build.** The field that earns its keep is `wire_field: null`: the 037
state, stated at design time by whoever adds the markdown control.

Excluded by their request: anything read-only (drift is harmless if they never
write it) and per-field docs (the description already lives in our schema).

**Owner decision 2026-09-29: adopt the vendored-file shape, exactly as they
asked, as part of spec 038.** So 038 owes three artefacts, not one: the wire
field, the editable rename target, and this file. The remedy's row is written
against the field 038 defines rather than added as `wire_field: null` and
edited again a week later — with the standing offer that if the ordering blocks
their #140 or their coverage map, we ship the file first and the row starts as
`null`, which is the state the format exists to express.

Handoff: `_inbox/from-hashi/2026-09-29_hashi-to-tomo_037-remedy-cannot-survive-the-editor.md`
Reply and correction: `_inbox/from-hashi/2026-09-29_hashi-to-tomo_delete-source-loses-a-tick-and-yes-to-the-inventory.md`

## OPEN — a renamed attachment breaks the embed in any note that was filed earlier

**Found 2026-09-30** while answering a question from Hashi about whether Tomo's
conflict entry ever names an owning note outside the run. It does not, and the
reason is the finding: **we never look.**

Traced:

- `detect_attachment_conflicts` builds `owner_source_items` only from the run's
  own prepared items (`suggestions-reducer.py:711-743`), so it is a subset of
  what `suggestions[]` carries.
- `rewrite_renamed_embeds(body, attachments, remedies_by_source)`
  (`lib/embed_rewrite.py:91`) rewrites a note's **own** body using that note's
  **own** attachment paths. Only notes in the run are ever touched.

So if a note already filed in the vault embeds an attachment that is still in the
inbox, and the owner picks **Rename**, that note keeps pointing at the old
basename and its embed stops resolving. Nothing detects it and nothing reports
it.

**It is reachable, and it is the exact state spec 037's own motivating incident
left behind:** the 2026-09-15 run filed a note to `Atlas/202 Notes/` while its
attachment stayed in the inbox, so the Atlas note embeds `![[Scans/karte.png]]`
today. Rename that attachment in a later run and the Atlas note's embed breaks.

**Severity is degradation, not data loss.** The embed already pointed into the
inbox; afterwards it points at nothing. No content is destroyed, and the
attachment itself is filed correctly.

**Why closing it is not cheap.** It needs a reverse index — which vault notes
embed a given inbox path — and we have no such thing. Kado can search, so it is
feasible, but it is a vault query per conflicted attachment on the Pass-1 path,
which is the cost `detect_attachment_conflicts` was carefully designed to avoid
(one folder listing per run, not one call per attachment).

**Consequence for spec 038, recorded rather than fixed:** Hashi asked whether to
derive the owning-note list or receive it. Derive is correct — our list is
complete *for the run*. But neither side can show the owner a previously-filed
note whose embed a rename will break, and the owner-facing text must not imply
otherwise. Spec 037 shipped four sentences that asserted more than the renderer
knew; this is the same trap with a new mechanism behind it.

## OPEN — `build_from_wire` reads every required wire array with a tolerant default

**Found 2026-10-01** during spec 038 Phase 2, T2.3 review. Predates the task; T2.3
followed the existing convention correctly and is not the defect.

`build_from_wire` (`suggestion-parser.py:325`) is Pass 2's JSON-only rebuild path.
It reads three top-level arrays that the wire schema marks **required**, and reads
all three with a tolerant default:

- `wire.get("tag_handler_groups", [])`
- `wire.get("daily_updates", [])`
- `wire.get("attachment_conflicts", [])` (added by 038 T2.3)

Nothing validates the wire against its schema on the read path. `load_changed_wire`
(`:243`) checks `schema_version` and nothing else — a version match is not a shape
check. So a version-current wire that is missing a required array is accepted, and
each missing array degrades to "the owner decided nothing" rather than to an error.

For `attachment_conflicts` that degradation is exactly the data-loss path spec 038
exists to close, arriving by a different route: the remedy is not lost because the
producer failed to emit it, but because the consumer's edit dropped the key and the
reader silently supplied `[]`. The same shape applies to the other two.

The counter-argument for tolerance is real and should be weighed rather than
dismissed: Hashi edits these documents, and a hard failure turns a consumer-side
bug into a Pass-2 crash. But `load_changed_wire` already has a documented tolerance
story for a mismatched version — it warns and falls back to the markdown — and that
story does not extend to a malformed document, which currently gets neither a
warning nor a fallback.

Options: validate the wire against the vendored schema once at read time and fall
back to the markdown on failure, reusing `load_changed_wire`'s existing fallback
rather than inventing a second behaviour; or subscript the three required arrays so
a malformed wire raises; or keep the tolerance and record why, with a test that
pins the degradation as intended rather than accidental. The first is the only one
that treats "malformed" the way the file already treats "wrong version".

Worth settling while 038 is still open, because 038 is what made the third field
load-bearing.

## OPEN — two different `_count_editable_marked_descriptions` with the same name and different contracts

**Found 2026-10-01** during spec 038 Phase 2 review. Predates the phase; latent,
not currently wrong.

`tests/test_038_decision_inventory_join.py` and
`tests/test_038_inventory_schema_validation.py` each define a function named
`_count_editable_marked_descriptions`. They take different things: the join
file's takes a **parsed document** (so its injections can walk an in-memory
deepcopy), the validation file's takes a **`Path`** (so its guard reads the
committed file and its deletion injection reads a `tmp_path` copy). Both
contracts are the right one for their file — this is not a case of one being
wrong.

The trap is navigational. Go-to-definition and a grep both land ambiguously, and
a reader who has the wrong one in mind will mis-read the call sites: passing a
`Path` to the doc-taking version counts nothing and raises nothing obvious,
because a `Path` is not a dict or a list, so the walker simply returns `0`. A
future guard written against the wrong import would therefore pass vacuously —
the same failure shape spec 037 shipped nine times.

Phase 1 already collapsed a duplicated tree-walk *within* one of these files
(`58c8280`), so the within-file duplication is fixed and only the cross-file
name collision remains. Spec 038 keeps touching both files through Phase 5, so
this is worth settling while that is still true.

Options, cheapest first: rename one (`..._in_doc` / `..._at_path`); or give the
doc-taking one a thin path-taking wrapper and share a single walker; or move the
walker into a small shared test helper module. The middle option is the one that
removes the duplication as well as the ambiguity, but it couples two test files
that are currently independent — which is a trade worth stating rather than
assuming.

## OPEN — the inventory join could now catch a *wrong* `wire_field`, not just a missing row

**Found 2026-10-01** during spec 038 Phase 2, T2.1b. Not a defect — an obstacle
that this spec removed, leaving a known limitation newly closeable.

`[ref: 038/SDD/ADR-7]` accepted a limitation deliberately: the two-sided join
catches a **missing** row, not a **wrong** one. A row whose `wire_field` names a
field that does not exist, or names the wrong field, passes everything.

The stated reason the schema side counts correspondence instead of matching path
strings was that one row had no path to match: D24, the attachment-conflict
remedy, carried `wire_field: null` because the wire did not yet carry the remedy.
A path-string join "has no answer for the one row that has no path".

That obstacle is gone. T2.1 added `attachment_conflicts[].remedy` and
`.proposed_name` to the wire, T2.1b pointed D24 at the first and added D25 for
the second, and **no inventory row now carries a null `wire_field`** (measured:
zero). So a path-string join became possible at the moment the spec that relied
on its impossibility finished its own schema move.

What it would buy, concretely: resolve each row's `wire_field` as a path into the
wire schema and assert the target exists and is `Editable`-marked. That catches
three faults the count correspondence cannot — a typo'd path, a row pointing at a
read-only field, and a row pointing at a field that was renamed. The count check
stays useful alongside it: a reword can still drop the marked count without any
row's path changing, which is why the counting exists and should not be replaced.

Not done in 038. It is a change to ADR-7's accepted scope, not a task inside it,
and the join's current shape is reviewed and green. The honest sequencing is a
decision first — does the limitation stay accepted now that it is cheap to close?
— and only then an implementation.

Note that `wire_field` values are array-aware (`attachment_conflicts[].remedy`,
`suggestions[].decision`), so a resolver has to understand the `[]` segment
rather than splitting on dots. That is the only non-trivial part.

## OPEN — the inventory's identifier guard scans `note` but never `markdown_control`

**Found 2026-10-01** during spec 038 Phase 2, T2.1b review. Predates the task
(introduced with the guard itself in T1.1b); flagged rather than fixed in-phase
because it is not in any 038 task's success criteria.

`tests/test_038_inventory_schema_validation.py`'s
`test_inventory_notes_carry_no_task_phase_feature_or_spec_identifier` iterates
rows and tests `row["note"]` against `_IDENTIFIER_RE`. It never tests
`row["markdown_control"]`.

Both fields are consumer-facing prose in a file **vendored by Hashi**, and
`markdown_control` is the larger and more frequently edited of the two — it is
the field that describes the control to the consumer. It is also the field that
already went wrong once: all 24 rows originally baked
`suggestion-parser.py:NNN` line references into it, stripped by hand in `77c05c1`
during Phase 1. The guard that exists to stop that recurring was then pointed at
the other field.

Nothing has leaked today — D24's and D25's `markdown_control` text was read and
is clean. The gap is that a future leak would not be caught, and the hand-strip
that fixed it last time is exactly the "rule someone has to remember" that
ADR-7 names as the mechanism which failed in 037.

Fix is small: extend the existing test to scan both fields, then plant an
identifier in a `markdown_control` on a copy and confirm it bites — the file's
`test_identifier_regex_bites_on_a_planted_identifier` ablation already models
how. Worth checking one thing first: whether any legitimate `markdown_control`
value would trip `_IDENTIFIER_RE`'s bare `\b\d{3,4}\b` branch, since that
branch is broad and consumer prose may legitimately contain a three-digit number.

## CLOSED — `classification` is parsed but unreachable from the review surface

**Found 2026-09-30** while building the suggestions decision inventory: a field-line
handler exists (`key == "classification"` in `suggestion-parser.py`'s `parse_section`)
that no renderer ever gives it anything to match.

Traced:

- `suggestion-parser.py`'s `parse_section` recognises a `**Classification:**` field
  line and stores it on `result["classification"]`.
- The renderer never emits that field line. Each field on a suggestion is written by
  its own literal `lines.append(f"**Name:** …")`-style call rather than a generic
  per-field emitter, and no such call exists for classification. The one place the
  word "Classification" appears in the renderer folds a category and confidence
  number into the free-text `**Why:**` bullet — prose, not a `**Field:** value` line
  the parser's field-line regex would ever match.

So the field is permanently `None`: nothing writes the line the parser looks for.

**Not an editable decision** — it owes no row in the suggestions decision inventory
(spec 038) and no wire field. Recorded so the next reader does not re-derive this
trace from scratch.

**Closed 2026-09-30** — investigated and found not actionable: dead code with no
owner-facing effect, not a bug.

## CLOSED — the `type` field line is dead, its producer retired in April

**Found 2026-09-30** alongside the `classification` finding, left OPEN because it
had not been run to ground. **Traced and closed 2026-10-01** before Phase 2 of
spec 038 opened — an untraced field line would otherwise have been a scope
question carried into the phase rather than settled before it.

`parse_section` recognises a `**Type:**` field line (`key == "type"`,
`suggestion-parser.py:876`) and stores a cleaned value on `result["type"]`. The
trace:

- **No renderer emits the line.** The only `**Type:**` in `tomo/scripts/` is the
  parser's own docstring at `:711`, which labels the shape *"Flat format (LLM
  output from suggestion-builder v0.6.0+)"*.
- **That producer no longer exists.** `suggestion-builder` was retired on
  2026-04-15 (spec 004's decision log: *"suggestion-builder retired"*), and
  `suggestions-reducer.py:19` says so in its own header — *"Rendering rules
  (replicated from the retired suggestion-builder format)"*.
- **No runtime file asks an LLM to write it.** Nothing under `tomo/dot_claude/`
  or `tomo/skills/` mentions a `Type:` line, so the LLM-direct path the original
  entry suspected does not exist either.
- **`type` is not a declared field in any schema**, and the parsed value is
  defaulted to `None` and carried downstream unused. The other `"type"` keys in
  `render_actions.py` and `suggestions-render.py` are unrelated — anchor types,
  file-entry types, and the `tomo-suggestions` doc-type marker.

So the parser branch is **unreachable from the review surface**, exactly as
`classification` turned out to be, and for a firmer reason: its producer was
deliberately retired six months earlier. It is not an editable decision and owes
no wire field. **Spec 038's Phase 2 scope is confirmed unchanged by it.**

The parser keeps accepting the format defensively. That is not a defect, and the
docstring is accurate as history rather than as a description of current output.

## OPEN — the upstream-parity check skips silently, on the one wire 038 changes

**Found 2026-10-01** during spec 038 Phase 3, while checking an implementer's
claim that a skip count moving 5 to 4 between two suite runs was "a pre-existing
non-deterministic skip elsewhere". They were right that it was not theirs. It is
not non-deterministic in any mysterious sense — it is network-dependent, and on
the suggestions wire it is **reproducible**.

`tests/test_wire_snapshot_parity.py` fetches Hashi's live schema from
`raw.githubusercontent.com/MMoMM-org/miyo-tomo-hashi/main/src/schema/` (`:119-123`)
and `_fetch_or_skip` (`:149-180`) turns any transport failure — including a
partial read — into `pytest.skip`. Two tests depend on it:
`test_snapshot_matches_upstream_hashi` (`:257`) and
`test_suggestions_snapshot_matches_upstream_hashi` (`:262`).

Measured, two consecutive direct fetches each:

| URL | attempt 1 | attempt 2 |
|---|---|---|
| `suggestions-wire.schema.json` | `IncompleteRead(8268 read, 4306 more expected)` | **identical** |
| `instructions.schema.json` | `IncompleteRead(23707 read, 1798 more expected)` | OK, 25505 bytes |

The suggestions fetch truncates at **exactly the same offset twice**, so for that
wire the test does not flake — it does not run. The instructions fetch is
intermittent, which is what moved the count 5 to 4.

**Why this matters beyond a flaky test.** That skipped test is the only thing in
the suite that compares our committed vendored snapshot against what Hashi
actually publishes. Spec 038 Phase 2 decided the vendored copy stays at `"2"`
until Phase 5 refreshes it once Hashi confirms, and Phase 5's handoff rests on
the snapshot being an accurate record of what the consumer vendors. The hermetic
offline comparison still runs and still pins its six-entry delta
(`test_suggestions_comparison_a_reports_measured_delta_offline`), so drift
*between our two local files* is caught. Drift between our snapshot and Hashi's
live copy is not — and the suite reports green either way.

**Not necessarily a Tomo defect.** A deterministic truncation at a fixed offset
looks far more like the local egress proxy than like GitHub, and this session's
Bash tool runs behind a filtering proxy. The skip-rather-than-fail design is also
deliberate and well-argued in the test's own docstring (`:160-170`): a truncated
body is "network gave us garbage", not evidence of drift, and failing on it would
manufacture a false obligation. That reasoning still holds.

What is wrong is only that the result is **invisible**. A check that cannot run
reports the same green as a check that ran and passed. Options, none yet chosen:
have the test emit a loud warning rather than a plain skip; retry a partial read
before giving up; or record a `last verified upstream` date beside the snapshot
so staleness is legible without the network. Left OPEN because it is in no 038
task's success criteria, and because the environment may be the whole cause.

**Spec 038 consequence, recorded in `plan/phase-5.md` T5.4**: Phase 5 must verify
the vendored snapshot against Hashi's copy by some means that does not depend on
this fetch succeeding — the handoff itself carries the schema, so comparing
against the artefact the consumer confirms is the obvious route.

## RESOLVED — two reason-builders fall back silently on an unrecognised code

**Resolved by spec 039.** Both halves now raise instead of falling back: the typed-name sibling
via `lib/refusal_sentences.py` `typed_name_sentence` (T1.5, `8eff968e`), the original
`_attachment_suppression_reason` path via `withheld_attachment_remedy`, which raises `ValueError`
on an unknown kind (T5.4, `587a0348`; `tests/test_039_t5_1_reporting.py`,
`tests/test_039_t5_4_owner_wording.py`).

**Two sites, one shape.** Counted 2026-10-02 over every function in
`tomo/scripts/` that maps a code or kind to owner-facing text:
`_attachment_suppression_reason` (the original finding, below) and
`_typed_name_refusal_reason` (added at T3.5, below it). A third,
`_destination_clash_reason`, was checked and is **not** an instance — its
`else` is a genuine third case over a closed numeric/equality partition, not
an open set of codes. `render_md.py`'s skipped-assets chain is the
counter-example to copy: it has an explicit `else` that renders
`(No remedy defined for skip kind {kind!r} — check render_md.py)`, so an
unmapped kind is visible instead of inheriting a neighbour's text.

**Found 2026-10-01** by the T3.2 implementer, who correctly declined to fix it
unilaterally because it changes behaviour beyond what the task asked.

`_attachment_suppression_reason` (`tomo/scripts/lib/render_actions.py`) dispatches
on `kind` with named branches for `collision` and, as of spec 038 T3.2,
`typed_name_refused` — and an `else` that is now implicitly `no_basename`-only,
since `vault_collision_held` is filtered out upstream by
`suppress_moves_for_unfiled_attachments`'s exclusion list.

So a fifth `skipped_assets` kind added without its own branch here silently
inherits `no_basename`'s text: **"To fix: correct that inbox path, then re-run
Pass 2."** That is exactly the defect spec 038's T3.2 spec-compliance review
found live — a remedy naming the wrong thing to fix — and the `else` is a
standing invitation for it to recur. Measured at the time: the refused typed name
rendered `cannot be filed — forbidden_character — … To fix: correct that inbox
path`, leaking an enum literal and misdirecting the owner in one sentence.

The structural fix is already written down in this repo, for this exact failure,
and implemented for a different report. `docs/tomo/scripts/instruction-render.md`
(:383-387) states the convention for the dropped-sources report: "`kind` is what
renderers branch on; the `reason` is for a human and must never be parsed. **An
unrecognised `kind` gets no remedy at all rather than inheriting another one's** —
misdiagnosing the cause is the exact failure this section was rewritten to stop, so
a third drop kind added later fails loudly instead of quietly reading as one of
these two."

So the answer is not novel design: give `_attachment_suppression_reason` the same
discipline the drop report already has — no remedy for an unmapped kind, rather
than the `no_basename` remedy by default. `lib/wire_gate.py`'s `_render_action`,
which refuses an action it has no instruction for, is a second precedent.

Worth noting the same doc passage also shows T3.2's first attempt violated a
**written** convention, not merely an implicit one: putting a bare enum code in
`reason` contradicted "the `reason` is for a human and must never be parsed"
directly. The spec-compliance review that caught it was righter than it knew.

Not fixed in 038: no task's success criteria cover it, and it is a change to how
an unknown kind behaves rather than to anything 038 introduces. The risk is
strictly future — every kind that exists today has correct text.


---

### Sibling, found 2026-10-02 by T3.5's mutation audit: `_typed_name_refusal_reason`

`_typed_name_refusal_reason` (`tomo/scripts/lib/render_withhold.py:20`) has the same
shape one layer down, and is slightly worse because **its own docstring denies it**:

> `refusal_reason` is one of `lib.typed_name_check.REFUSAL_REASONS` — a closed set of
> exactly three members — so the final branch is reached only by `blank`, not as a
> silent fallback for an unrecognised code.

Structurally that is not what the code does. Two `if` statements test
`separator_present` and `forbidden_character`; **`blank` is not tested at all** — it is
the unguarded `return` at the end. Measured:

```
_typed_name_refusal_reason('separator_present', 'a/b.png')
  -> "typed name refused: `a/b.png` contains a path separator, …"
_typed_name_refusal_reason('nonsense', 'a/b.png')
  -> "typed name refused: the typed name is blank"
```

An unrecognised code is announced to the owner as a **blank name**. Found the honest
way: T3.5's audit needed a mutation for the test covering these sentences, deleted the
`separator_present` branch, and the owner-facing text did not become "forbidden
character" — it became "the typed name is blank", a false statement about the name the
owner actually typed.

The docstring's claim is true *today* only because `REFUSAL_REASONS` is closed and a
test pins it closed (`test_038_t3_1_typed_name_check.py::test_refusal_reasons_is_a_closed_set_of_three`).
So this is a latent trap, not a live defect: it fires the moment a fourth reason is
added, which F3's fourth criterion already contemplates — the PRD records a vault-side
reading of "already taken" that Pass 2 cannot decide today but a later pass could.

Two things to fix together, whenever this is picked up, and **neither was done at T3.5
because both change behaviour beyond a validation task's scope**:

1. Test `blank` explicitly and make the final branch raise or return a visibly-unmapped
   sentence, following `render_md.py`'s placeholder pattern rather than inventing one.
2. Correct the docstring. As written it would persuade a reader that the structural
   guarantee exists, which is the more expensive half of the bug — a future author
   adding a fourth reason reads that sentence and believes the function already handles
   the case safely.

**RESOLVED by spec 039 T1.5 (`8eff968`):** `blank` has an explicit branch, an unrecognised code raises
`ValueError`, and the docstring no longer claims a structural guarantee the code lacked. Verified
2026-10-13 in code: the function now lives in `lib/refusal_sentences.py` (`typed_name_sentence`,
final `raise ValueError`), pinned by `tests/test_039_t1_5_*::test_unknown_code_raises_instead_of_reporting_blank`
and `::test_every_member_of_refusal_reasons_is_handled` (F5-AC5).

## CLOSED (2026-10-02) — spec 038's C1 asked for a count the renderer is twice argued against

**Resolved by owner ruling 2026-10-02: C1 closes as SATISFIED BY F3**, not dropped and not built. F3's bullet in the instruction document carries the at-a-glance signal C1 wanted, so no count was added and neither ruling below was re-opened. Recorded beside the criterion in `requirements.md`. The findings are kept here because the reasoning is reusable: the next request for a count in this region meets the same two rulings.

**Found 2026-10-02** while priming spec 038's T3.4, before briefing an implementer.

C1 reads: *"Given a run with at least one refused typed name, When the summary is
rendered, Then the count appears alongside the existing skip counts."* Both halves
fail on measurement.

**There are no existing skip counts.** Nothing in Pass 2 renders a count of skips.
The only count anywhere in the instruction document is `action_count` in the
frontmatter (`render_md.py:841`); Pass 2's stderr carries per-item warnings
(`instruction-render.py:449,467`, `render_withhold.py:143,265`), not a run summary.
So a new count has nothing to appear alongside.

**Counting here is already ruled against, twice, in the file C1 would touch.**

| site | ruling |
|---|---|
| `render_md.py:1031-1034` | skipped assets are "named individually, never counted" — a count above bullets that already name every source is "redundant when right and misleading the moment the two drift", and a bare `f"{n} conflicts remain"` "gives no test any way to catch" the drift |
| `render_md.py:871-874` | for destination clashes, "a heading or intro that counted them would contradict the bullets underneath it in whichever case it did not describe" — under CON-2, "the user approves on what this document says, so it must not miscount what it withheld" |

The WHY is persisted at `docs/tomo/scripts/lib/render_md.md:493`, citing spec 037's
PRD/C2 ("names each one rather than counting them").

**Why this is recorded rather than decided.** C1 is a Could-Have, so nothing in
F3 depends on it, and T3.4 proceeds without it. But its *intent* — "so that I see
at a glance that something needs me" — is plausibly already satisfied by the
bullet T3.4 adds, under the heading "**Attachments still in the inbox** — none of
these were filed:". If so, C1 closes as **satisfied by F3** rather than dropped,
which is a materially different close-out line. Three dispositions are open:
close as satisfied-by-F3; build a count anyway and accept the conflict, which
means re-opening a convention argued in two places and documented in a third; or
withdraw C1. Left to the owner.

Recorded in `requirements.md` beside the criterion itself, and in
`plan/phase-3.md`'s T3.4 step 3, so neither an implementer nor a reviewer treats
the absence of a count as an omission.

## OPEN — an EMPTY typed name escapes the refusal contract on both surfaces

> **Out of scope of spec 039** (PRD out-of-scope list; decisions log 2026-10-11) and unchanged
> by it, with one narrowing: an empty name **beside an owner-typed folder** is now refused
> `blank` (F1-AC11, decision-table row 4, `test_row4_empty_name_with_typed_folder_is_refused_blank`).
> An empty name with no typed folder still takes the `vault_collision_held` degrade (row 5), so
> the entry below stays open for that case.

Found 2026-10-02 by T4.2's implementer, measured through
`_build_move_asset_actions`, and **not** introduced by spec 038 — the wire path has
carried `name_is_owner_supplied: True` unconditionally since T2.3, so this is live
behaviour.

The contract spec 038 ships to Hashi is *"an unusable typed name is refused, with a
reason from `REFUSAL_REASONS` carried in `refusal_reason`."* The empty string is the
one input where that does not hold:

```
proposed_name=''              flag=True -> skipped vault_collision_held   (no refusal_reason)
proposed_name=None            flag=True -> skipped vault_collision_held   (no refusal_reason)
proposed_name='   '           flag=True -> skipped typed_name_refused  blank
proposed_name='Archive/x.png' flag=True -> skipped typed_name_refused  separator_present
```

`_build_move_asset_actions` tests `remedy == "rename" and not
remedy_entry.get("proposed_name")` (`render_withhold.py:176-177` as of 2026-10-02) —
a **falsy** test — and that branch precedes the `name_is_owner_supplied` gate at
`:902` by fifty-three lines. So the guard never sees `""`.

**Why it matters more than the wording suggests.**

- The owner (or the consumer) reads *"it was to be filed under a new name beside the
  occupied destination `…`, and that name is no longer available to this run"* — which
  reports that **this run lost the name** when in fact **an empty one was supplied**.
  The sentence misattributes the cause to Tomo.
- `""` and `null` are indistinguishable in the result, and neither carries a
  `refusal_reason`, so a consumer branching on that field to explain the failure finds
  nothing to branch on.
- **`"   "` and `""` diverge**, which is the part most likely to cost a consumer time.
  A whitespace-only name is truthy, clears the degrade, reaches the guard, and comes
  back `typed_name_refused` / `blank`. An empty name does not. Two inputs any UI treats
  as the same mistake, two different outcomes — and an editor that trims before sending
  converts the refusal into the misattributed degrade.
- It is **one defect with two entrances**, not a wire quirk: the markdown reaches the
  same state from an emptied pair of backticks (T4.1's line, or a deleted filename),
  the wire from the consumer's own editor. That is the argument for fixing it in
  `render_actions.py` rather than documenting it twice.

**The fix is two edits that must land together.** Gate the degrade with `and not
remedy_entry.get("name_is_owner_supplied")`, **and** change the guard call to
`check_typed_name(proposed_name or "")`. Verified 2026-10-02: `check_typed_name(None)`
raises `AttributeError: 'NoneType' object has no attribute 'strip'`, and today the
degrade branch is the only thing making that unreachable. Gating the degrade without
the second edit turns a misattributed message into a crashed render.

**Not taken inside spec 038.** `render_actions.py` belongs to no Phase 4 task, and the
behaviour predates the spec on the wire side. Phase 5's handoff must **tell** Hashi
rather than let them find it; T4.2 pins today's answer (`vault_collision_held`) in a
test with the mechanism named in its docstring, so the pin reads as a measurement
rather than an endorsement.

## RESOLVED — `_walk_attachment_conflicts` carries six per-entry fields declared in three places

**Resolved 2026-10-12 by spec 039 T3.3**, in the same change that added the seventh field
(`folder_text`, the Folder line). The per-entry state is now one `_ConflictEntry` dataclass:
declared once, no `nonlocal` list, and the reset is the single assignment that starts the next
entry. Kept rather than deleted because the prediction below came true.

Flagged in T4.2's code quality review (2026-10-02), not a blocker, not taken.

`_walk_attachment_conflicts` in `tomo/scripts/suggestion-parser.py` tracks six pieces
of per-entry state — `current_source`, `rename_ticked`, `rename_impossible`,
`rename_target`, `keep_ticked`, `ignore_ticked` — and each is touched in **three**
places: the initial declaration, the `nonlocal` list in `_flush`, and the reset at the
end of `_flush`. T4.2 had to edit all three to add one field.

Three tasks in a row have added to this function (T4.1 read it, T4.2 added
`rename_target`, T4.3 is next), so a fourth field is likely rather than hypothetical.
A small container for the current entry's state — a dataclass or a dict — collapses
the declaration and the reset to one line each and removes the class of bug where a
new field is added to two of the three sites.

**Why it is recorded rather than done.** The change is a refactor of code T4.2 did not
otherwise touch, and the reviewer was explicitly told not to make a surrounding
refactor a condition of passing. The file is also already past the constitution's
300–500 LOC guidance for reasons that predate this spec, so this is one seam in a file
that has several; taking it in isolation buys the next field's safety and nothing more.
Worth doing **before** a fourth field lands, not after.

## RESOLVED — the typed-name refusal is decided twice, by two consumers, with nothing enforcing agreement

**Resolved 2026-10-12 by spec 039 Phase 4**, without the wire field proposed below. The
attachment plan (`lib/attachment_plan.py`) decides the refusal once, decision-table row 6,
and both consumers read its verdict: the move builder since T4.3 (`651ed308`, a projection
of the plan) and the embed rewrite since T4.4 (`186bfa5b`, `rewrite_attachment_embeds`, which
no longer imports `check_typed_name`). The decision is carried as data inside Pass 2 rather
than on the wire, so no Hashi handoff was needed. The agreement test in
`test_038_t4_3_refused_name_rewrites_no_embed.py` stays; both halves now read one plan.
Kept for the history below.

Recorded 2026-10-03 while priming spec 038 T4.3. Not taken in Phase 4 — it changes the
wire contract and would need a Hashi handoff.

After T4.3, two places independently decide whether a typed `proposed_name` is usable:

- `_build_move_asset_actions` (`render_actions.py`) — withholds the move and emits
  `typed_name_refused`.
- `rewrite_renamed_embeds` (`lib/embed_rewrite.py`) — skips the body rewrite.

Both gate on `name_is_owner_supplied` and then call `check_typed_name`. Nothing in the
types makes them agree, and they run at different points in the pipeline: the rewrite
during `instruction-render.py`'s per-item loop, the move builder only after every
rendered file is already on disk. **If they ever disagree, the failure is a body that
points at a file no move created** — which is precisely the defect T4.3 exists to
close, reintroduced by drift rather than by omission.

That divergence is exactly what happened once already: T3.2 added the refusal to the
move builder and did not touch the rewrite, and the gap went unnoticed because no test
exercised a typed name against the rewrite at all.

**The fix.** Decide once, carry the verdict as data. The producing side — the parser
for the markdown path, the consumer for the wire path — sets a refusal field on the
`attachment_conflicts[]` record, and both consumers read it instead of re-deriving it.
Then an inconsistency is impossible rather than merely tested for.

**Why it is not done now.** It adds a field to the wire that Hashi must populate, so it
needs a contract change and a handoff, and Phase 5 is already introducing
`attachment_conflicts[]` remedy fields to them for the first time. Doing both at once
means shipping a field whose producer does not exist yet. Revisit after Phase 5 lands,
when the consumer is on the current schema.

**Until then**, the agreement is pinned by one test that feeds a refused name to both
halves and asserts the move is withheld AND the body is byte-identical (spec 038 T4.3).
That test is the only thing standing between the two conditions and silent drift — do
not delete it as redundant with the per-half tests, because neither of those can see a
disagreement.

## RESOLVED — a move withheld for a RUN-level reason still rewrites the staged note's embed

**Resolved 2026-10-12 by spec 039 T4.4** (`186bfa5b`). The attachment plan is built before the
render loop and sees the whole run, so a `collision` or `no_basename` source has no target and
no embed, and `rewrite_attachment_embeds` writes nothing for it (PRD F4-AC8). Pinned by
`test_a_run_level_collision_rewrites_nothing` in `tests/test_039_t4_4_embed_rewrite_reads_plan.py`,
built on the reproduction below. Kept for the history below.

Found 2026-10-03 by spec 038 T4.3's implementer, answering whether its gate agrees
with `_build_move_asset_actions` on every input. It does — on the typed-name verdict.
But the builder withholds a move for **three** reasons and the gate covers one.

| withheld because | `kind` | embed rewritten anyway |
|---|---|---|
| typed name unusable | `typed_name_refused` | no — closed by T4.3 |
| destination already claimed this run | `collision` | **yes** |
| attachment path has no basename | `no_basename` | **yes** |

Both remaining cases are **run-level**: the `claimed` map is global to the run and
`no_basename` is decided inside the builder's own `try`. `rewrite_renamed_embeds` runs
per-note, inside `instruction-render.py`'s item loop, **before** either exists. So it
has nothing to consult — this is not closable the way T4.3 was.

**Reproduced** (2026-10-03, independently of the implementer): two attachments, one
renamed onto the other's destination. The first claims it, the second is skipped
`collision`, and the second's staged body is rewritten to the first's filename.
Measured with the flag `True`, `False`, and absent — the gate's condition is not what
makes it fire.

**Scope, and it is narrower than it first looks** (established by the owner's question,
2026-10-03):

- `rewrite_renamed_embeds` is reached only for items **with a template** — notes Pass 2
  **creates**. Instruction-only items (`update_daily`, `link_to_moc`) are skipped at the
  top of the loop. **No existing vault note is modified by this path.**
- The result is written to `out_dir` and stamped `rendered-note` / `pending-move` — the
  inbox staging area, reviewable before Hashi applies anything.
- The withheld move **is reported** to the owner, under "**Attachments still in the
  inbox** — none of these were filed:", naming the shared destination and the remedy
  ("Rename one of the two files so they no longer share `…`, then re-run `/inbox`").
- The attachment itself stays in the inbox. **Nothing is lost.**

**So the residual defect is an inconsistency, not data loss**: the document tells the
owner the attachment was not filed, while the staged note's body has already been
rewritten to the new name. Catching it requires reading the body, not just the report.
An earlier draft of this entry called it "silently points at a different attachment's
file" — wrong on *silently*, since the non-filing is reported.

**Reachability.** Measured: an owner can produce it by typing a name another inbox
attachment in the same run already holds — which spec 038's T4.1/T4.2 made possible, so
this is not purely a 037 inheritance. Whether the **reducer** can emit such a record on
its own, with a computed name, is **unverified**: `_propose_asset_name` avoids
vault-occupied destinations and names already handed out this run, but not destinations
that a free, non-conflicted attachment will claim at move time. An attempt to construct
that fixture produced no conflict at all, so there is no evidence either way. Do not
repeat the claim that it fires on computed names without building the fixture first.

**The fix** is the single-verdict record in the entry above — decide once, carry it as
data, both consumers read a field. That also closes the duplicated-`check_typed_name`
drift risk. It needs a wire field Hashi must populate, so it waits until after Phase 5
has introduced those remedy fields to them.

`no_basename` is the same class with far lower reachability: it needs a malformed
attachment path **and** an embed whose target rsplits to empty. `![[]]` cannot reach it
— `_EMBED_RE` requires one or more characters.

## CLOSED (2026-10-11) — a withheld attachment never reaches the shell, only the document

Owner direction 2026-10-03: *"solche Dinge sollten wir nicht nur im Document surfacen
sondern auch in der Shell — dann kann der User direkt zurück zu Instructions, dort die
Änderung machen und `/inbox --pass2 --force` ausführen."*

Measured the same day. A withheld attachment move is reported in **three** places and
none of them is the shell:

- `skipped_assets` in the wire, rendered as the document's "**Attachments still in the
  inbox** — none of these were filed:" block, with a per-`kind` remedy sentence;
- a `[warn] destination collision: …` line on **stderr** from
  `_build_move_asset_actions`;
- nowhere in the Pass 2 run summary the owner actually reads.

A skip is not an error, so `instruction-render.py` still exits 0, and
`synthesis-conductor.md`'s Step 3b treats exit 0 as plain success. Its Step 4 report
lists the doc count, the coverage audit, drift warnings and withheld deletes —
**skipped assets are absent**. So the shell says the run succeeded and the owner learns
about the withheld attachment only by reading the document.

**There is already a shipped pattern for exactly this**, built by spec 036 for withheld
deletes and worth copying rather than redesigning: a writer emits
`tomo-tmp/withheld-deletes.md`, one pre-sanitized user-facing line per withheld delete,
containing nothing else — no run id, no header, no internals. Step 4 `cat`s it and
appends its lines **verbatim** to the report, only when the file exists. The agent is
explicitly forbidden from substituting the raw stderr block or the JSON for it.

The same shape applies: a `tomo-tmp/withheld-assets.md` relay written beside the
instruction document, appended verbatim by Step 4. That keeps the sanitisation in a
script (where it is testable) rather than asking the LLM to summarise internals, which
is the reason the delete relay is built that way.

**Why it matters more than a convenience.** The owner's stated loop is: see it in the
shell, go back to the instructions document, change the decision there, re-run
`/inbox --pass2 --force`. Today the first step is missing, so the loop only starts if
they happen to read the document. It also matters for the inconsistency recorded above
— a `collision`-withheld attachment leaves a *staged note whose body was already
rewritten*, so the owner has a reason to look that the document does not give them.

**CLOSED by spec 038 T4.5.** The relay was built exactly as proposed above, down to
copying spec 036's line-per-item shape: a writer emits one pre-sanitized user-facing
line per withheld attachment and `synthesis-conductor.md` Step 4 `cat`s it verbatim.
The only divergence is the filename — this entry proposed `withheld-assets.md`; the
built file is **`tomo-tmp/withheld-attachments.md`**.

Verified on two live runs (2026-10-10), both **byte-identical** to a prediction
produced by executing `_render_skipped_asset_notice`, on two different notice kinds,
with Run C's `run_id` sidecar proving the second was its own line rather than Run A's.
Pinned by `tests/test_038_t4_5_withheld_attachment_relay.py` — five tests including
`TestAgentWiringGuard::test_conductor_cats_the_path_the_writer_writes`, which joins the
path the writer writes to the path the agent reads, and
`TestSharedCodePathUnderMutation::test_mutating_the_notice_function_moves_both_surfaces`,
which proves the document and the shell share one function rather than two.

Left marked OPEN for eight days after it was closed. Recorded in
`docs/XDD/specs/038-every-editable-decision-reaches-the-wire/close-out.md` as an open
item of its own kind — the inverse of a quietly-closed entry.

## OPEN — a run-local destination collision offers no name to type

**Attribution corrected 2026-10-03: this entry is MY finding, not the owner's
request.** I read their *"ODER Tomo anweisen die Datei auf XYZ umzubenennen"* as a
request for a rename box on this case. They meant something else — instructing Tomo
in prose to fix the **already-generated** files — which is the entry below. The gap
described here is real and measured, but nobody asked for it; weigh it accordingly.

Measured while answering that question. Spec 038's T4.1/T4.2 built a typable rename
line. This case cannot reach it.

Measured 2026-10-03: two inbox attachments sharing a basename, destination **free** in
the vault.

```
conflicts the reducer found:            0
'## Attachment Conflicts' block:        not rendered
a 'Rename to' line to type into:        none
move builder:                           1 move, 1 skipped kind=collision
```

`detect_attachment_conflicts` creates an entry only when the computed destination is
occupied **in the vault** (`vault_assets` / `occupied_folders`). A run-local collision
is not discovered there at all — it surfaces later, in `_build_move_asset_actions`'s
`claimed` map, long after the suggestions document has been written. So the owner gets
the remedy sentence *"Rename one of the two files so they no longer share `…`, then
re-run `/inbox`"* — an instruction to rename a file **on disk themselves**, which is
the one thing the 2-pass model otherwise never asks of them.

**The asymmetry is new and this spec created it.** Before T4.1/T4.2 there was no way to
type a name anywhere, so a filesystem rename was the only answer. Now there is a typable
`Rename to \`\`` line, a validation guard (T3.1), a refusal path (T3.2/T3.4) and a
parser that reads the typed name (T4.2) — and the case that most obviously calls for a
name the owner chooses is the one case that cannot offer the box.

**The plumbing already exists.** `detect_attachment_conflicts` walks every
`(item_key, path)` pair in one loop and already maintains a `proposed_names` set
precisely so two conflicts cannot walk to the same first-free name. Detecting "two
sources, one destination" in that same loop and emitting a conflict entry with a
`proposed_name` would put the collision into the existing block, and every downstream
piece — render, parse, guard, refuse, move — already handles it.

**Open design questions**, not decided here:

- Which of the two colliding sources gets the rename offer, or both? Offering both lets
  the owner resolve it either way; offering one is less document noise.
- The entry needs a `destination`-occupied reason distinct from the vault case, because
  the document's existing wording ("already occupied") would be wrong — nothing occupies
  it yet; two things want it.
- Whether a computed `proposed_name` should be offered pre-ticked here as it is for a
  vault conflict, which would resolve the collision with no owner action at all. That may
  make the whole class disappear for the common case and leave the box for when the
  owner dislikes the computed name.

The third question is the interesting one: if the reducer proposes a free name for the
second claimant, the collision stops being a withheld move and becomes an ordinary
rename the owner can accept or overtype.

## NICE TO HAVE — tell Tomo in prose to fix the already-generated files

Owner, 2026-10-03, stated with its own priority: *"mit 'Tomo sagen er soll die Datei
umbenennen' meinte ich die Anweisung das Problem in den erstellten Dateien zu fixen …
also so etwas wie 'Bitte nenne die Zieldatei für den Anhang der Notiz test in
Karte2.jpg um' und Tomo geht dann hin und ändert entsprechend die bereits erzeugten
Dateien."*

**Explicitly NOT a must-have, in the owner's own words**, and for a reason that is
already true today: *"immerhin kann der user ja die instructions.md Datei editieren und
pass2 mit force neu ausführen."* The edit-and-re-run loop covers the same ground, and
T4.5 is making the shell tell the owner when to start it.

What this would add on top is a conversational entry point to the **same** correction:
instead of opening the document, finding the entry and editing the backtick content,
the owner says what they want changed and Tomo performs the edit on the artifacts Pass 2
has already produced — the instruction document and, where affected, the staged rendered
notes.

**Why it is not obviously cheap**, and worth noting before anyone scopes it as a small
skill addition:

- The correction has to land in the **document**, not in the staged notes alone, or the
  next `--pass2 --force` re-derives the old value and silently undoes it. That makes it
  an edit to the artifact the owner reviews, which is the one place this project is
  deliberately conservative about writing.
- A staged rendered note's embed was computed from the old name, so a rename after the
  fact means re-running the embed rewrite for that note — the function T4.3 just gated.
  Doing it piecemeal re-creates the report-versus-body inconsistency recorded above.
- Resolving *"the attachment of note test"* to one `source` path is a lookup the owner
  will expect to be forgiving (note title, partial filename) and the artifacts are keyed
  by resolved inbox path.

So the honest shape is probably **not** a direct-edit skill but a prose front end to the
existing loop: parse the request, apply it to the document, re-run `--pass2 --force`,
and report what changed. That reuses every guard already built instead of adding a
second write path into reviewed artifacts.

---

## A saved editor run is discarded when its sibling fan document was not also saved

**Found 2026-10-03 while writing spec 038's T5.1 documentation, not by a failing test.**
Recorded rather than fixed: it is a pre-existing ADR-026 property, older than spec 038,
and nothing in 038's scope created or worsened it.

**The shape.** `suggestion-parser.py`'s companion branch grants JSON authority only when
**both** wires are edited:

```
if _p is not None and _f is not None:   → JSON-only merge from the two wires
if _p is not None or _f is not None:    → warning, then the MARKDOWN merge
```

The `or` branch emits `warning: companion has only ONE edited wire — falling back to the
markdown merge (mixed markdown/JSON authority is not supported)` and then falls through
to the markdown parse. **The edited wire is discarded in full.** The comment is honest
about the choice — mixed authority really is not supported, and merging one edited wire
against a stale sibling would be worse — but the owner-visible outcome is that a run they
saved in the editor is silently overridden by the markdown.

**Why it is owner-reachable rather than theoretical.** The companion flow is force-atomic
resolution, and `synthesis-conductor.md` threads `--fan-resolve-json` only "when BOTH the
suggestions entry AND the `approved_fan[0]` entry carry `wire_cache_path`". `approved_fan[0]`
is a document the owner **approved**, like any other suggestions document. So the reachable
sequence is ordinary: a run fans out, the owner approves both documents, opens the primary
in the editor, saves, and does not open the fan one.

**Why the suite cannot see it.** The fallback is correct behaviour by its own contract, so
there is nothing for a test to call wrong. The loss is in what the owner expected, not in
what the code promised, and no assertion in the repo encodes the expectation.

**Why it is not obviously cheap to fix.** The three candidate fixes each cost something:

- **Refuse the run** rather than silently falling back. Loud and safe, but it blocks a run
  on a condition the owner cannot see from inside the editor, and the editor has no way to
  tell them which sibling is missing.
- **Merge the one edited wire against the other's markdown.** This is exactly the mixed
  authority ADR-026 rules out, and the ruling is sound: a stale sibling's values would be
  applied as if current.
- **Have the editor save both.** The right answer and the only one that removes the
  condition — but it is Hashi's change, not Tomo's, and it depends on the editor knowing a
  run has a fan sibling at all.

**What was done instead**, and why it is enough for now: spec 038's T5.1 documents the
condition in `docs/workflows/inbox.md` in one owner-facing sentence, so the sequence above is
recognisable before it costs anyone work. The warning is already on stderr, which Pass 2's
shell report surfaces.

### The companion dispatch has no test at all — only the function it dispatches to

**Measured 2026-10-03, independently of the code-quality report that raised it**, because
this entry and two other artifacts now assert the fallback as settled fact and an
unverified assertion is the thing this spec exists to remove.

| What | Measured |
|---|---|
| `fan_resolve_json` / `fan-resolve-json` anywhere in `tests/` | **0 files** |
| the warning string `only ONE edited wire` in `tests/` | **0 files** |
| `build_from_wire_companion` in `tests/` | 1 file, `tests/test_companion_merge_json.py` |
| how those 3 tests call it | `build_from_wire_companion(_primary(), _fan(), "t_moc")` — **directly**, never `main()`, never the CLI |

So the gap is not "the fallback branch is untested". It is **the whole companion dispatch
is untested**: the merge function has coverage, and the decision of whether to reach it has
none — neither the both-edited route into it nor the one-edited route away from it.

That is the same defect family as spec 038's T4.4 finding, where a convergence test that
publishes a wire without staling its digest runs the markdown path twice and passes. A test
that proves a mechanism works proves nothing about whether the mechanism is reached.

**The falsification a test here must perform**, stated so nobody has to re-derive it:
invoke the parser's CLI with an **edited** `--suggestions-json` and an unedited or absent
`--fan-resolve-json`, then assert both halves — (a) stderr carries
`warning: companion has only ONE edited wire`, and (b) the output equals the markdown-parse
result, **not** `build_from_wire_companion`'s. Half (b) is the load-bearing half: without it
the test passes under a regression that silently switches to JSON-only on one edited wire,
which is exactly the failure this entry describes. Build both wires through
`build_wire_payload` so the accepted `schema_version` comes from the schema itself — a
hardcoded version drifts the moment the schema moves and takes the markdown path for the
wrong reason, which would make half (b) pass vacuously.

**Pre-dates spec 038.** The branch was introduced well before this spec's first commit;
038 neither created nor worsened it. Recorded here rather than fixed because it is outside
Phase 5's scope, and flagged to the owner as a candidate to pull in.

---

## Separate the end-user operation scripts from the dev/test tooling in `scripts/`

**Owner request, 2026-10-03**, in their words: *"ich würde gerne die user invocable scripts..
also eigentlich install und update in einem eigenen verzeichnis haben und nicht mit den
scripts vermischt die wir für das testing etc brauchen."* They added that moving the
user-invocable ones is also acceptable — **this entry recommends against that half**, for
a reason measured after they said it and which they did not have in view.

### What is actually in `scripts/` — counted, not estimated

21 scripts plus `lib/`. **All 21 are user-invoked**, so the criterion `scripts/CLAUDE.md`
names does not separate them; the axis the owner wants is *who* invokes them.

**End-user operation (8)** — a Tomo user runs these to install, update, and maintain an
instance: `install-tomo.sh`, `update-tomo.sh`, `backup-tomo.sh`, `restore-tomo.sh`,
`cleanup-tomo.sh`, `download-whisper-model.sh`, `notify-bridge.js`, plus everything in
`scripts/lib/` (sourced by install/update, moves with them).

**Maintainer / dev tooling (15)** — nobody but a maintainer runs these:
`analyze-placement-confidence.py`, `audit-test-mutations.py`,
`gen-garden-audit-hashi-example.py`, `measure-f47-token-cost.py`,
`measure-inbox-pass-2-token-cost.py`, `measure-inbox-phase-b-token-cost.py`,
`spec037-fixture.sh`, `spec038-wire-edit.py`, `strip-tomo-frontmatter.py`,
`tomo-session-inspect.py`, `tomo-session-stats.py`, `tomo-token-usage.py`,
`verify-line-refs.py`, `wire-shape.py`, `reset-tomo-tmp.sh`.

A note against a tempting shortcut: **the files that look most like disposable per-spec
helpers are not.** `analyze-placement-confidence.py` has its own test
(`tests/test_analyze_placement_confidence.py`) and is cited from runtime code
(`structural_headings.py:6`); `gen-garden-audit-hashi-example.py` is cited from
`render_actions.py:2697`; `wire-shape.py` is cited from `wire_shape.py` and two tests.
Sorting by filename would have moved exactly the wrong three.

### Why the direction matters — and why moving install/update is the dangerous half

**`scripts/lib/begin-tomo.sh.template` bakes the path into every generated launcher.**
It writes `${TOMO_REPO_ROOT}/scripts/install-tomo.sh` and
`${TOMO_REPO_ROOT}/scripts/update-tomo.sh` at six sites (`:152`, `:207`, `:213`, `:278`,
`:283`, `:312`), and `update-tomo.sh.launcher.template:14` sets
`REAL_UPDATER="$TOMO_REPO_ROOT/scripts/update-tomo.sh"`. The repo-root `begin-tomo.sh`
in this working tree carries **5** such hardcoded references right now.

Consequences, measured:

- **Every already-generated launcher breaks**, and they live *outside* the repo. Three
  instances are registered in `~/.tomo/instances.json`, one of them **`tomo-privat`** —
  the LIVE user environment.
- **It has a bootstrap problem.** The launcher's own recovery advice is "re-run
  `install-tomo.sh`", printed with the path that just stopped existing.
- **No test can see it.** The breakage is in generated files in other directories. The
  suite would stay green.
- A standing lesson already applies here: install **and** update must both deliver
  launcher changes, or a fix ships in one path and not the other.

**The inverse direction is the bigger sweep and the safer one.** Moving the 15 dev tools
touches **55 distinct files** by literal path, and 3 runtime libs plus 3 tests reference
them — but every one of those failures is inside the repo and is caught by the suite or a
repo-wide `rg`. Nothing a user has on disk changes.

### Recommended shape

Move the **dev/test tooling** out — `tools/` at the repo root, or `scripts/dev/` if the
top level should stay tidy — and leave the eight end-user scripts and `lib/` where they
are. That reaches the owner's stated end state exactly: `scripts/` then contains *only*
the user-invocable operation scripts, unmixed with testing tooling. The directory simply
keeps its name instead of the distributed path being rewritten.

If the owner prefers the other direction anyway, it is a **migration, not a refactor**,
and needs: a regenerate step for every registered instance, a transitional shim at the old
path so existing launchers keep working, and `tomo-privat` handled deliberately rather than
incidentally.

### Also fix, independent of which direction wins

- **`scripts/CLAUDE.md` says *"Only user-invoked shell scripts live here"*.** False today:
  14 Python files and one JavaScript file live there. The doc has been narrower than the
  directory for a long time, and it is what made this question look like a placement
  mistake rather than a missing category.
- **The `# version:` header convention there is inconsistent**: 18 of 21 carry one; the
  exceptions are `spec037-fixture.sh`, `spec038-wire-edit.py` and `tomo-token-usage.py`.
  Worth either stating that per-spec helpers are exempt, or giving them headers. (Recorded
  because an earlier claim in this session that the absence was conventional was
  generalised from a single neighbour and was wrong.)
- **`~/.tomo/instances.json` holds a stale pytest entry** — `testinst`, pointing into a
  `pytest-of-marcus` tmpdir that no longer exists. Known registry pollution, harmless, but
  it will show up in any inventory this work produces.

**Not scheduled.** Raised and parked by the owner on 2026-10-03 while spec 038 Phase 5 was
in flight; moving `spec038-wire-edit.py` now would invalidate `038`'s live runbook before
its run.

---

## The routing plan records what triage decided, never what it was asked

**Found 2026-10-10 while running spec 038's T5.3 live validation.** Cost roughly an hour
of diagnosis for a question that one field would have answered instantly, and sent two of
my hypotheses in the wrong direction first.

**The incident.** `/inbox --pass1 --force` reported 0 sources to dispatch while six captured
items sat in the inbox with no suggestion docs. The code is unambiguous — the fold at
`inbox-triage.py`'s `if force_all and not force_pass2 and captured_hits:` is unconditional —
so either `force_all` was false or `captured_hits` was empty, and the `orphaned_state` drift
indicator proved the latter wrong. Nothing in any Tomo artefact could distinguish them.

**What the artefacts carry, measured:**

| Artefact | Records | Flags? |
|---|---|---|
| `routing-plan.json` | 16 fields: `action`, `fresh_sources`, `pending_approval`, `drift_indicators`, `metrics`, … | **no** |
| `state/inbox-cost-history.jsonl` | `run_id`, `action`, `item_count`, `base_kado_calls`, … | **no** |
| `inbox-state.jsonl` | per-item dispatch status | **no** |

So Tomo records its **decision** and never its **question**. The evidence existed only in
the container's Claude transcript under `tomo-home/.claude/projects/…/*.jsonl`, among 347
files, where `grep -o 'python3 scripts/inbox-triage\.py[^"]*'` showed it immediately:

```
16:43  python3 scripts/inbox-triage.py --force-pass1            <- the failing retry
15:04  python3 scripts/inbox-triage.py --force-pass1 --force     <- an hour earlier, worked
```

**Same typed command, two invocations.** `inbox.md` specifies the mapping correctly
(`--pass1` → `--force-pass1`, `--force` → `--force`); the model threaded both at 15:04 and
dropped one at 16:43. An agent definition is not what the model does — and that is a known
lesson here, which is exactly why the *invocation* is the thing worth recording.

**The proposal.** The routing plan gains the resolved flags as its own field — a string
array, no enum, written where the plan is assembled. One line at the write site, one schema
property. It makes this entire failure class self-diagnosing from the artefact a reader
already opens, including the inverse case: a flag the model *added* that the owner never
typed. The cost-history entry is the second candidate, and cheaper to justify there since
it already carries `action` for the same run.

**Why it is worth more than it looks.** This is not only about flags. A plan that records
only outcomes cannot distinguish "asked and refused" from "never asked", and that
distinction is the whole subject of spec 038 one layer up: a decision that does not reach
the thing acting on it. The same shape, in the observability layer.

**Not scheduled.** Raised during T5.3 and parked: building it mid-run would have needed
another instance sync before the owner's next attempt. The runbook's instruction was
changed to `--recover` instead, which reaches the same fold through a single flag and is
robust against the deviation.

---

## `spec037-fixture.sh`'s restore cannot clean an owner-typed asset name, and broadening its glob is unsafe without re-baselining

**Found 2026-10-10 during spec 038's T5.3 cleanup.** Recorded rather than fixed, because the
obvious fix was measured to be destructive.

**The defect.** `CREATED_GLOBS` contains `Atlas/290 Assets/295 Attachments/karte (*).png` —
the *computed* free-name pattern. Spec 038 made the attachment name **owner-typed**, so the
filed asset can be called anything. T5.3's Run B typed `karte-1938.png`, and that file
survived the restore before Run C. The script's own comment four lines above
`CREATED_GLOBS` already argues this case for notes: *"Atomic titles come from the
classifier, so no name pattern can predict them; only the destination folder is knowable in
advance"* — which is why the note glob is the whole folder. The same reasoning now applies
to attachments and has not been carried over.

**Why the obvious fix is unsafe, measured rather than assumed.** Broadening the glob to
`Atlas/290 Assets/295 Attachments/*` and running `restore` would have deleted **67 real
vault files**, including the fixture's own occupier `karte.png`. Dry-run output, per file:
`KEEP` where the path is in `preexisting.txt`, `DELETE` otherwise — and the folder has
**zero** entries in `preexisting.txt`.

The reason is a coupling that is easy to miss: `cmd_snapshot` builds `preexisting.txt` **by
iterating `CREATED_GLOBS`**. The narrow glob matched nothing in that folder at snapshot
time, so nothing there was ever recorded as pre-existing. The safety net does not cover the
folder — it covers *what the globs matched when the baseline was taken*. Broadening a glob
against an old baseline therefore removes the protection instead of extending it.

**The coupled fix.** Two changes that must land together, in this order:

1. `cmd_snapshot` records the **full inventory of each destination folder** a run can write
   into, independent of `CREATED_GLOBS` — so `preexisting.txt` protects the folder rather
   than a name pattern.
2. `CREATED_GLOBS` broadens to the destination folders.

Then a **re-baseline is mandatory**, and it must happen on a clean vault: re-baselining
while a leftover is present would record that leftover as pre-existing and make it
permanently un-cleanable. `cmd_snapshot` already refuses to overwrite an existing baseline
("delete it deliberately if you really mean to re-baseline"), which is the right guard and
makes this a deliberate operation rather than a side effect.

**What was done on 2026-10-10 instead**: the one leftover was removed by hand after verifying
its hash (`fa86a6e447ff`, the inbox original Run B moved — not the occupier's
`0fb588dae23c`), then a normal `restore`, which reported "Vault matches the baseline."
Correct for one file; it does not scale to the next spec that types a name.

**Worth noting about the dry run.** The script has no `--dry-run`, so the KEEP/DELETE
listing had to be computed by hand before changing a deletion path. A `--dry-run` on
`restore` is a small, obvious addition and would have made the 67-file consequence visible
in one command rather than requiring someone to think of checking.

---

## RESOLVED — No test joins `_propose_asset_name`'s output to `check_typed_name`'s verdict

**RESOLVED by spec 039 T1.6 (`689ead8`, `72b3381`; PRD F5-AC6):** `tests/test_039_t1_6_computed_names_pass_typed_rules.py` joins every computed name for a vault-legal source to `check_typed_name`, with a permanent negative control. Sources carrying a forbidden character stay the divergence pinned by spec 038.

**Found 2026-10-11 while answering Hashi's forbidden-character question** (handoff
`2026-10-11_tomo-to-hashi_ten-characters-one-separator-…`). Promised to them as backlogged,
so it is recorded here rather than left as a remark in a handoff.

**The gap.** Hashi's editor will sanitise a typed attachment name visibly rather than
refuse it, which makes their reasoning: every name they write back is either Tomo's own
untouched default or a name the owner saw and approved, so ADR-5's refusal should only ever
fire on an unusable *computed default* — "that is your side to avoid emitting."

They are right, and we cannot point at a test that says so. What exists:

- `tests/test_038_t3_1_typed_name_check.py:56` pins the canonical computed shape
  `karte (2).png` as accepted — one literal, not the property.
- `tests/test_037_t2_1_proposed_name.py` pins `_propose_asset_name`'s computation.

Nothing feeds the first function's **output** into the second function's **verdict**. The
argument that it always passes is structural: the basename comes from a file that already
exists in the vault, so it is vault-legal by construction, and ` (n)` inserted before the
final extension adds only a space, parentheses and digits — none of them in
`FORBIDDEN_CHARS`. Sound, and unmeasured.

**Why it is worth a test rather than a comment.** The two functions live in different
modules with different owners (`suggestions-reducer.py` proposes, `lib/typed_name_check.py`
verdicts) and `typed_name_check.py`'s docstring states it deliberately takes no dependency
on its callers. That independence is the right design and it is exactly what lets the two
drift: a future change to the naming scheme — a different separator, a prefix, a counter
that lands after the extension — would be reviewed against the proposal tests alone, and
nothing would fail if it started emitting a name our own guard refuses.

The failure mode if it does drift is not a crash. Pass 2 refuses the name, holds the note
in the inbox, and reports a `typed_name_refused` the owner never typed — a refusal
attributed to an owner decision that was Tomo's own default. That is spec 038's subject
wearing the opposite hat.

**The fix.** One property test: generate a basename from the vault-legal alphabet, run it
through `_propose_asset_name` across a range of occupied counters, and assert
`check_typed_name(result).ok` for every output. Cheap, and it fails loudly the day the
naming scheme moves.

---

## RESOLVED — two refusal-class rulings for owner-typed attachment names: whitespace padding, and the link-breaking four

**Resolved 2026-10-12 by spec 039 T2.1 (`887e1284`, `5bd7343a`, `50af0d6c`; PRD F5-AC1..AC4, issue #185).**
The rulings came out as one fourth class, `breaks_link`: `check_typed_name` refuses edge whitespace
(never trims) and any of `#`, `^`, `[`, `]`; `{{`, `<%` and control characters are a fifth class,
`unsafe_sequence` (F5-AC7). Verified 2026-10-13 by executing the real function: `"  a.png  "`,
`karte#1938.png`, `a^b.png`, `a[1].png` all return `ok=False, reason='breaks_link'`;
`karte (2).png` stays accepted; `sanitize_stem("C# Notizen")` is unchanged because the set is local
to `typed_name_check.py` (F5-AC4). The sentence says the name would break the link, not that the
vault forbids the filename (F5-AC3). The markdown-typed route is closed; the editor route was
already closed from Hashi's side. Kept for the history below.

**Both measured 2026-10-11** while answering Hashi's `#141` questions. ADR-5 makes the typed
name accept-verbatim-or-refuse, never correct, and `check_typed_name`'s three reasons are a
closed set — so each of these is either a fourth refusal class or a fact we record. Both need
the owner's ruling; neither is a code change we can take unilaterally.

### A. Whitespace padding — flagged 2026-10-01, still open

`check_typed_name("  a.png  ")` returns `ok=True`. `.strip()` decides blankness only and never
trims the returned name, so a padded name is filed with its padding. Legal in Obsidian, almost
certainly not what anyone meant.

Hashi has since closed their half: their editor will trim padding **visibly** as part of
sanitising (their 2026-10-11 reply, shipping with #141). So the editor-typed route is covered
from their side, and **only the markdown-typed route stays open** — which is entirely ours.

### B. `#`, `^`, `[`, `]` — raised by Hashi, measured here, and worse than raised

None of the four is in `FORBIDDEN_CHARS`, all four are legal filenames, and all four pass
`check_typed_name`. Three measurements, by executing the real functions:

1. **The typed path breaks the embed.** `rewrite_renamed_embeds` substitutes the typed name
   verbatim, so a typed `karte#1938.png` yields `![[karte#1938.png]]` — which Obsidian parses
   as file `karte` plus heading `1938.png`. Control in the same harness: `karte (2).png`
   rewrites correctly and a typed `a/b.png` is refused with the body untouched.
2. **A computed default cannot reach it**, which refutes Hashi's own closing worry.
   `extract_attachment_embeds` does not match these embeds at all — five ordinary forms are
   found (including `karte (2).png` and `karte münchen.png`), all four of these return `[]`. A
   source file carrying one is never recognised as an attachment, so no conflict entry and no
   computed default exist to carry it forward.
3. **The finding neither side had: we go blind to the link we wrote.** Combining 1 and 2, the
   typed path files the asset and rewrites the embed into a form *our own extractor cannot
   read*. A later run over that note sees no attachment: it cannot report it unresolved, offer
   a remedy, or count it. The note looks attachment-free and the broken embed is invisible to
   the only tool that would notice.

Point 3 is what makes this more than cosmetic. Hashi's sanitiser will treat the four as
forbidden, so — as with A — the editor route closes from their side and the markdown route is
ours alone.

### The cost, measured — smaller than first written

An earlier draft of this entry said a fourth `REFUSAL_REASONS` member "widens a set three
renderers branch on". **Measured 2026-10-11, that is wrong.** Exactly one site branches on the
reason code:

| Site | Reads | Branches on the code? |
|---|---|---|
| `render_withhold.py:38,43` `_typed_name_refusal_reason` | `refusal_reason` | **yes** — the only one |
| `render_md.py:838,1179` | `entry.get("reason")` — the prose | no |
| `render_moc_actions.py:200` `_attachment_suppression_reason` | `entry.get("kind")` | no — `kind`, not the reason |

So a fourth class costs: one frozenset member, one check in `check_typed_name`, one branch in
`_typed_name_refusal_reason`, and tests. That is a small, contained change.

**What is NOT cheap is the other shape.** Folding these into `forbidden_character` by widening
`FORBIDDEN_CHARS` looks shorter but is not: that set is also `sanitize_stem`'s input, so
widening it changes how every *derived* stem is sanitised — a note titled `C# Notizen` would
file as `C- Notizen`. A typed-name rule must not reach into title sanitisation. Keep any new
set local to `typed_name_check.py`.

One wording constraint either way: `forbidden_character`'s prose says the character is one
"Obsidian does not allow in a filename", which is **false** for `# ^ [ ]` — Obsidian allows all
four. They break the *link*, not the filename. Reusing that reason would ship a wrong sentence,
which is why this is a fourth class rather than an extension of the third.

**Tracked as issue #185** (`needs-decision`, `bug`, `area:inbox`, `P1-should`), which carries
the full measurements. Deliberately not taken during spec 038's Phase 5: none of 038's 38
acceptance criteria covers either class, so shipping new behaviour inside its close-out would
document a feature with no criterion. Hashi needs neither ruling to ship #141, and their
sanitising closes the editor route for both — the markdown-typed route is the only one left
open, and it is entirely ours.

## `embed_rewrite` fence handling: indented lines starting with three backticks count as fences, indented code blocks do not count as code

**OPEN.** Found in the spec 039 T4.4 code review (2026-10-12). `_fence_spans` in
`tomo/scripts/lib/embed_rewrite.py` opens a fence on `^[ \t]*(`{3,}|~{3,})`, so a line
indented four or more spaces that starts with three backticks is treated as a fence
opener. CommonMark treats that as an indented code block line, not a fence. The inverse
also holds: a real indented code block (four-space indent, no fence) is not recognised as
code, so a `![[...]]` inside it is rewritten. Both directions mis-classify only unusual
notes; no measured occurrence in the test vault. Fix when it matters: cap the leading
indent at three spaces for fence openers and add indented-code-block spans, each with a
pinning test.

## OPEN — `make_folder_listing`'s `VaultFolderLookup` branch is test-only since spec 039 T4.5

**Found 2026-10-12** during spec 039 T4.5 review. Not a defect.

Pass 2 now hands `validate_destinations` its shared lookup's `notes` view
directly, so production no longer calls `make_folder_listing` with a lookup
(`lib/render_actions.py`). The `isinstance(..., VaultFolderLookup)` branch is
exercised only by the spec 037 / 034 / 036 tests. Drop the branch (and the
function's client form, if nothing else uses it) when those tests migrate to
passing `lookup.notes` directly.

## RECORD — spec 039 net line counts of the three big scripts; `suggestion-parser.py` is the one that grew

**Measured 2026-10-13** at the spec 039 close-out, `git diff --numstat d583cd31 HEAD` and `wc -l`
at both refs (merge-base `d583cd31`, branch head `26ef5eb8`):

| File | Lines at `d583cd31` | Lines now | Net | Added / deleted |
|---|---|---|---|---|
| `tomo/scripts/lib/render_actions.py` | 2877 | 2582 | **-295** | +127 / -422 |
| `tomo/scripts/suggestion-parser.py` | 3174 | 3246 | **+72** | +116 / -44 |
| `tomo/scripts/suggestions-reducer.py` | 2934 | 2835 | **-99** | +24 / -123 |
| `tomo/scripts/lib/render_md.py` (for reference) | 1307 | 1280 | -27 | +137 / -164 |

The spec's own decision log (2026-10-13, Phase 5 drift check) promised a size-debt item for
`render_actions.py` "if it grew". **It did not grow**: the attachment decision moved out into the
plan, so the file lost 295 lines. The weight went into five new modules, 775 lines in all
(`attachment_plan.py` 267, `refusal_sentences.py` 218, `vault_folder_lookup.py` 126,
`basename_census.py` 103, `vault_paths.py` 61), each well inside the Constitution L2 guideline
("~300–500 LOC of dense logic"). So no split item is filed for `render_actions.py`.

What is still true, and not caused by 039: all three files remain 5-10x over that guideline
(`suggestions-reducer.py` already has its own entry above, "is 2514 LOC"). **`suggestion-parser.py`
is the only one spec 039 made larger** (+72, the folder line and the `proposed_dir` wire field,
T3.3) and it is the largest of the three at 3246 lines; the older `D-08` row in the Active table
('suggestion-parser.py 1397 LOC refactor') is long out of date. The natural seam is the markdown
walkers (`_walk_attachment_conflicts` and its siblings) against the wire builders
(`build_from_wire*`); not examined for shared state, so check that before cutting.

## OPEN — `tomo/schemas/instructions.schema.json` has drifted from the consumer's `src/schema/instructions.schema.json`

**Found 2026-10-13** while building spec 039's T6.2 handoff. The two files describe the same wire
and disagree in **29 JSON pointers unrelated to spec 039** — for example `replace_section`, the
placement enum and `skipped_daily`. Because Tomo could not hand over its own file without shipping
those 29 unreviewed differences, the handoff carried a **one-string `depends_on` patch** against the
consumer's file instead (applied by Hashi as is; Tomo's `hashi-instructions.schema.json` is Hashi
`c217f66` plus that one string, sha256 pinned in `tests/test_039_t6_2_vendored_v4.py`).

**Why it matters.** The producer schema in this repo and the schema the executor validates against
now differ in ways nobody has reviewed; a field Tomo emits may be rejected, and a value the
consumer accepts may not be producible. Spec 038 closed this for the suggestions wire
(byte-identical, `cmp`-checked); the instructions wire has no such check.

**What closing it needs.** Produce the 29-pointer diff, classify each pointer (ours is stale / theirs
is stale / intended asymmetry), and take it to Hashi as a handoff with the classification. Then add
the instructions-wire equivalent of the suggestions parity test. Not a spec 039 item.

## OPEN — fan wire's `attachment_conflicts` are dropped when two edited wires are combined

**Out of scope of spec 039** (PRD out-of-scope list; decisions log 2026-10-11), pre-existing.
`build_from_wire_companion` (`tomo/scripts/suggestion-parser.py:533`) combines a primary and a fan
wire for the JSON-only companion merge but keeps only the primary's `attachment_conflicts[]`
(inherited through the deepcopy; only `suggestions` and `proposed_mocs` are merged), so an
attachment conflict recorded on the fan wire is dropped and never reaches Pass 2 with its remedy. Fix
alongside the other fan-wire hygiene when companion mode is next touched; it needs a test that puts
a conflict on the fan wire and asserts it survives the merge.

## OPEN — an edited wire is not schema-validated as a whole in Pass 2

**Out of scope of spec 039** (PRD out-of-scope list), pre-existing. Pass 2 checks the fields it
reads one by one (spec 038's per-field refusals, spec 039's folder and name checks); the edited
wire document is never run through `jsonschema` against `suggestions-doc.schema.json` first. A
malformed field that no per-field check looks at passes through. Fix: validate
the edited wire against its schema at load, refusing with the schema's own message, before any
per-field check runs.

## IMPLEMENTED (2026-10-24) — relevant MOCs per item → [#173](https://github.com/MMoMM-org/miyo-tomo/issues/173)

Spec [`040-relevant-mocs-per-item`](specs/040-relevant-mocs-per-item/README.md), PR #198. Every analyst reads MOC names and fetches detail only for the MOCs it nominates; budget shedding is gone; the reducer converts exact-name duplicate proposals; `MiYo/Tomo/exclude/moc` removes a MOC from inbox candidates. Kado-graph navigation stays with #82. Close-out: [`close-out.md`](specs/040-relevant-mocs-per-item/close-out.md); the candidate-agreement KPI was missed and follows up in #200.

## RESOLVED (#199, 2026-10-24) — analyst branches on `daily_log.enabled`, which no context ever carries

**Out of scope of spec 040**, pre-existing; found by spec 040 T2.2 (2026-10-24) once the
reader's contract fixture was built by `shared-ctx-builder.py` instead of written by hand.
`inbox-analyst.md` Step 8 Evaluation 2 says "If `shared_ctx.daily_notes.daily_log.enabled` is
`false` → no log at all". The builder's `_DAILY_LOG_DEFAULTS` has no `enabled` key, and
`shared-ctx.schema.json` forbids one (`daily_log.additionalProperties: false`). The branch can
never fire: the daily log is effectively always on, and a user has no switch to turn it off.
The hand-written fixture modelled the field, so `TestAgainstTheRealContract` passed for months.
Decide whether the switch should exist (then: vault-config key, builder, schema, wizard) or the
prose line should go; until then `tests/test_read_shared_ctx.py` lists it in
`KNOWN_DEAD_REFERENCES` so the gap stays visible.

**Resolution:** the switch already existed for users (`vault-example.yaml`, the daily-log wizard); only the builder dropped it. `shared-ctx-builder.py` 1.15.0 carries `enabled` (default `true`), the schema requires it, and `KNOWN_DEAD_REFERENCES` is empty.

## OPEN — restored non-ASCII process-file names come back NFD on macOS (spec 044)

`restore-tomo.sh` extracts with macOS bsdtar, which writes non-ASCII file names in NFD. A process file
`config/note-processes/t_réunion.md` (NFC) is restored byte-identical but with an NFD name.
`note-process.py read` still finds it because APFS ignores normalization on lookup, and
`tests/test_backup_restore_instance.py` compares names after NFC normalization. Anything that lists the
folder and compares names as strings (or a case/normalization-sensitive filesystem) would miss the file.
Decide whether restore should normalize names to NFC, or document the behaviour. Found by spec 044 T2.7.

## OPEN — a session where no skill fires can write a filed note directly through Kado (spec 051 ADR-8)

`tomo/dot_claude/settings.json` allows `mcp__kado__*`, and nothing limits the Kado key's write scope to
the inbox. Spec 051 gives `/amend` a skill without `kado-write` and sends every change through Hashi,
but when no skill fires, "change note X" can still end in a direct `kado-write` on the filed note, held
back only by the model's restraint. A PreToolUse hook that denies `kado-write` outside `concepts.inbox`
would close it, but hooks live in the eval-gated `settings.json` (full suite GREEN before merge). Until
then the setup docs recommend a Kado key whose write scope is the inbox. Found by the spec 051 research.

## OPEN — `/review`'s Hashi mirror still counts frontmatter `#` lines as headings (after Hashi's 2026-12-21 patch)

Hashi's heading parser (0.34.4) skips the frontmatter block, so a YAML `# comment` is no longer an H1
for any handler, and it now resolves CRLF heading lines. `review_hashi_text` still has both old rules. `tomo/scripts/lib/review_hashi_text.hashi_headings` still counts it,
as Hashi did before. `/amend` uses `lib/hashi_anchor.py`, which follows the patched rule. `/review` now
diverges from Hashi only on notes whose frontmatter holds a `#` comment line: Tomo could resolve or
refuse an anchor differently from Hashi there. Align `review_hashi_text` once the Hashi patch is
released, with `/review`'s mirror tests (`tests/test_review_section_plan.py`) updated in the same change.

Update 2026-12-23 (spec 051 T3.3): the frontmatter half is now guarded — `/review` refuses `place-missing`
when the heading above the marker exists only in the frontmatter. The CRLF half is still open. Case:
`## Tomo Review\n## Hidden\r\n%% tomo-review … %%\n…` — Tomo sees no `## Hidden` heading, Hashi does, so
the replace hits Tomo Review's empty span (fingerprint correct, no user text lost) and the old marker and
body stay under `## Hidden`: two markers. Fix: require `above` to be the last `hashi_anchor` heading
before the marker, or align `review_hashi_text` (the same change as above).

Update 2026-12-23 (spec 051 T3.5): the "Tomo Review" replace takes `above` from `hashi_anchor.headings` and
refuses `place-missing` unless `review_hashi_text` sees the same heading at the same line — the off-limits
gate still reads `review_hashi_text`, so a replace under a CRLF heading would pass it unjudged. The case
above is therefore `place-missing` (no replace, no second marker; also an all-CRLF re-run); the frontmatter
guard is subsumed. An insert's
anchor is picked among the headings Hashi sees, and every ambiguity check (`place-ambiguous`,
`user-heading-collision`, `section-ambiguous`, the tag-handler `marker_ambiguous` guard) counts through
`hashi_anchor.occurrences`. Still open: `review_section_plan` places mapped sections by `review_hashi_text`
positions (a CRLF heading line is no heading there, so a CRLF-only mapped heading stops `section-missing` and
a mixed-ending section's range can run past a heading Hashi sees; without off-limits rows a frontmatter `#`
line can still be keyed as the mapped heading, and a new note's "Tomo Review" anchor can still be found in the
template's frontmatter), an insert into an all-CRLF note and a re-run under a CRLF heading are `place-missing`
though Hashi would resolve them, and the off-limits gate (`review_off_limits`, `place_off_limits`,
`_Note.review_range`) judges by `review_hashi_text` positions. T3.5 guards that gate with one whole-note check
while off-limits rows exist: the gate keys `review_hashi_text`'s headings after the frontmatter
(`hashi_anchor.body_headings`), and `hashi_anchor.mirrors_agree` requires that list to be Hashi's (line,
level, text). Where it is not, the "Tomo Review" insert (an existing note or a new note's template) and the
mapped inserts and re-run replaces stop `landing-off-limits`, and the "Tomo Review" replace is
`place-missing`. So any CRLF heading in the body refuses every landing while off-limits rows exist, covered or
not, even one below the landing that cannot move it. The earlier T3.5 guard compared only the heading directly
above the landing line: it missed a CRLF ancestor and refused a frontmatter `# comment` line. Keying the gate
on the whole list also let a frontmatter `##` line shift an off-limits heading's occurrence or parent (older
than T3.5). Close by moving the off-limits gate and the section positions to `hashi_anchor` together, then
lifting the T3.5 agreement check.

## RESOLVED (spec 051 T4.6, 2026-12-24) — A `kado_config` failure unfreezes a draft whose upload may have landed (`/note` and `/amend`, spec 051 T4.2 review)

Resolved: `lib/note_meta.mark_step_failed` keeps a recorded step of the caller's step set when the new stop is
`kado_config`, so the draft stays frozen and the run still answers `kado_config`. Tests: `test_note_meta.py`,
`test_amend_meta.py`, `test_note_instructions.py`, `test_amend_instructions.py` (`kado_config` tests under T4.6),
and the `/note` stub contract (`test_stub_contract.py`).


`lib/note_meta.mark_step_failed` overwrites `failed_step`. A draft frozen only by an upload in flight
(`failed_step = instructions_json`, `steps_done` empty) becomes unfrozen when a later `deliver` fails at
`kado_config` (`amend-instructions.py` `_kado_or_stop`; `/note` shares the helper). After that `drafts` reports
`frozen: false`, `stage` and `--restem` are allowed again, and the drop report says "nothing landed" though an
instruction file may be in the inbox. Rare: the Kado configuration has to vanish between runs. Repro:
spec-051 T4.2 round-3 review (`frozen_repro.py`). Fix: never replace an upload step in `failed_step` with
`kado_config`, or record "an upload may have landed" separately from `failed_step`; test both scripts.

## OPEN — `/review` template analysis and Hashi parse disagree on fences and odd line ends (spec 051 T3.5 review)

The T3.5 guard (`hashi_anchor.mirrors_agree`) compares Tomo's two heading mirrors; both agree with Hashi. The
template analysis (`review_mapping.heading_tree`), which keys the off-limits rows, reads the note as Obsidian
shows it, and three cases differ from Hashi's parse (all predate T3.5, reproduced on 33639f3e):

- **Mixed fences:** `~~~` block holding a lone ```` ``` ```` line, then `## Private`, `secret`, ```` ``` ````.
  Hashi toggles a fence on every ```` ``` ````/`~~~` line, so `## Private` is fenced for Hashi and invisible to
  the gate; the template analysis keys it as a heading the user can mark off limits. An `inside` insert under
  the heading above lands below `secret`, inside what the user sees as Private.
- A heading containing U+2028.
- A heading line ending in `\r\r`.

Fix options: with off-limits rows, also require the template analysis heading list to equal
`hashi_anchor.headings` (refuse otherwise), or hand Hashi a CommonMark fence-matching request. Probe:
spec-051 T3.5 round-3 review (`probe7.py`).

## OPEN — Stage helpers duplicated between `note-instructions.py` and `amend-instructions.py` (spec 051 T2.1)

`amend_meta.create_stage` repeats the stem-draw loop of `note-instructions.py::_create_stage`; `_fill_stage` and `_utc_now` are copied in `amend-instructions.py`. Move the loop next to `draw_stem` in `lib/note_meta.py` and have both CLIs call it. Left out of T2.1 so `/note` stays untouched mid-spec (code-quality review nit, 2026-12-23).

## OPEN — Privacy-walk helpers copied three times (spec 051 T2.3)

`_load`, `_kinds`, `_take` and the `Walk`/`_audit` shape exist in `tests/test_note_privacy.py`, `tests/test_review_privacy.py` and `tests/test_amend_privacy.py`. Extract once into `tests/privacy_walk.py` and have all three import it (code-quality review nit, 2026-12-23).

## OPEN — a daily log entry can point to a note that was not moved (spec 052)

`update_log_link` writes `[[<target_stem>]]` into the daily log and does not depend on the `move_note` that files that
note. When Hashi cannot move the note, for example because another note took its place, the link is written anyway: it
then leads to the other note of that name, or to none. Spec 052 closed this for `link_to_moc`, `add_relationship`,
`insert_under_marker` and `edit_frontmatter` through `depends_on`. `update_log_link` and `update_log_entry` (a wikilink
in its text) have no such field on the wire. Closing the gap needs the optional field in Hashi's schema first, then the
two kinds in `lib/action_dependencies.py`. Known since the design of spec 052 (solution.md, Known Technical Issues); its
requirements cover MOC entries only.
