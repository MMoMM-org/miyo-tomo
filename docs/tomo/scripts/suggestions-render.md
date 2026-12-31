# WHY: scripts/suggestions-render.py

> Rationale for decisions in `tomo/scripts/suggestions-render.py`.
> This renderer is a pure consumer: it turns `suggestions-doc.json` (produced by
> `suggestions-reducer.py`) into the human-facing review markdown the user reads.

## MOC-suffix in the Proposed-MOCs fallback comes from the doc's `conventions` block (spec 028, F-55)

WHY: `render_proposed_mocs` prints a MOC's display name as `pm["name"]` when the
reducer set one, and falls back to constructing a name from the topic when it
didn't. That fallback used to hardcode `f"{topic} (MOC)"` — the miyo suffix —
which would print `" (MOC)"` even for a profile (e.g. lyt) whose convention is a
plain title. This was a seam the original spec-028 seam-map missed; caught by the
Phase-4 seam grep.

Fix: the fallback now reads `moc_suffix` from the top-level `conventions` block
that `suggestions-reducer.py` writes into `suggestions-doc.json` (spec 028 Phase 2),
and applies it via `lib.profile_conventions.ensure_suffix(topic, moc_suffix)`.

WHY read the suffix from the input doc, not re-resolve the profile here: this
script is a pure renderer with no `--config`/`--profile` channel. The reducer
already resolved the active profile's conventions upstream and stamped them into
the doc; the renderer must consume that same resolved value, not independently
re-derive it (single source of truth — the doc is the contract).

WHY the default is `""` when the `conventions` block is absent (older artifact):
an empty suffix is the safe no-op — it never invents a `" (MOC)"` a vault does not
use. `ensure_suffix` additionally guards apply-once, so a topic that already ends
in the suffix is not double-suffixed. Under miyo (`moc_suffix == " (MOC)"`) the
output is byte-identical to the previous hardcoded literal.

## WHY `build_wire_payload` remaps `member_ids` from section-space to flat-space (ADR-026)

WHY: the reducer runs TWO independent S-id counters. `section_id = S{source_idx}`
(`suggestions-reducer.py:1576`) counts every SOURCE — including daily-only ones,
which consume an index but emit no atomic. `suggestion_id_flat = S{counter}`
(`:1702`) counts only ATOMIC notes. proposed_mocs `items` are built in the
section-space (`:1735/1745`, via `_atomic_id`), while each wire suggestion is
keyed by its flat `suggestion_id` (`_wire_note`, `sid = action["suggestion_id"]`).
When a daily-only source sits between atomics the two spaces diverge, so copying
`items` verbatim into `member_ids` made a member point at the WRONG suggestion
(the Cooking-MOC off-by-one: item `S14` = *Japanische Gerichte* in section-space,
but `S14` = *Knowledge Management* in the wire's flat space; the note's real flat
id was `S13`). The tag `topic/japan` — computed from the true member — contradicted
the member id, which is the tell.

Fix: build an `atomic_key → suggestion_id` map that mirrors the reducer's
`_atomic_id` keying (bare `section_id` for the 0th atomic, `section_id#idx` for
F-41 multi-atomic sources) and remap `member_ids` through it. The wire is then
self-consistent — every `member_id` references one of its own `suggestions[].id`.
The fan-resolve doc never drifted (its sources are all atomics, so
section-space == flat-space), which is why only the primary wire showed the bug.
Scope: this fixes the ADR-026 JSON wire (Hashi's active flow); the markdown Pass-2
path maps the same keys in `section_ids.by_cluster_key` (spec 052).

## Attachment filing — wire projection + the preamble splat (spec 031)

WHY `_wire_note` projects `attachments` as `list(item.get("attachments") or [])`
(defaulting to `[]`, never `None`): this mirrors the existing `tags` projection
line immediately above it — the wire schema declares `attachments` as
`{"type": "array", ...}`, and a `null` value would fail that schema even though
`additionalProperties:false` alone would not catch it. `emit_digest` hashes the
whole canonical payload, so a changed attachments list changes the digest
automatically; no special-casing was needed there, only documented as a guarantee.

WHY the run-level "Attachments will be filed to `<folder>`" preamble (see
`suggestions-reducer.md` for why it exists and why it is run-level, not per-item)
is spliced into `render_header` as a THIRD optional blockquote line, rather than
a new render function with its own call site in `main()`'s assembly: `render_header`
already renders exactly one other optional advisory blockquote —
`decision_precedence_note` — with the identical shape (`d.get(field, "").strip()`,
append `> {text}` + a blank line only when non-empty). Reusing that established
pattern for a second, unrelated advisory line is a three-line addition inside an
existing function; a parallel `render_attachments_preamble(d)` plus a new line in
`main()`'s `parts.extend(...)` chain would have been a second, near-identical
implementation of the same "optional single-string advisory" idiom for no
behavioural difference. The reducer decides WHETHER to include the line at all
(scanning every item's attachments before setting `attachments_preamble` on the
doc); this renderer's job is only the generic "if present, blockquote it" splat —
same division of responsibility `rendered_daily_updates_md` /
`render_daily_updates` already establish elsewhere in this file.

## `render_attachment_conflicts` reads `rendered_attachment_conflicts_md` verbatim (spec 037 T2.2)

WHY this consumer is a copy of `render_tag_handler_updates`'s shape rather than a
new pattern: the reducer, not this file, owns every decision about what a
conflict entry says and how its checkboxes tick (see `suggestions-reducer.md`'s
T2.2 entry) — this function's only job is "if the field is present and
non-empty, splat it in and add a trailing blank line", the same
divide-responsibility rule `render_daily_updates` and `render_tag_handler_updates`
already establish. Placed in `main()`'s `parts.extend(...)` chain right after
`render_tag_handler_updates` and before `render_suggestions`: it is a run-level
decision block like daily-notes and tag-handler updates, so it belongs beside
them, ahead of the per-item Suggestions sections — not interleaved with them.

## `build_wire_payload` projects `attachment_conflicts[]` onto the wire (spec 038 T2.2)

WHY this field exists on the wire at all: until spec 038, the ADR-026 wire
(`_suggestions.json`) carried no Attachment-Conflicts data, so Pass 2's
JSON-only rebuild (`build_from_wire` in `suggestion-parser.py`) could not see
a remedy the owner chose — a measured data-loss path
(`tests/test_037_remedy_lost_on_the_wire_path.py`). T2.2 closes the gap on the
producer side by adding a top-level `attachment_conflicts[]` array to the
payload; T2.3 closes it on the consumer side (see `suggestion-parser.md`'s
entry on `build_from_wire`).

`_wire_attachment_conflict` projects one `detect_attachment_conflicts` record
(`suggestions-reducer.py:582`) to `{source, destination, same_file, remedy,
proposed_name}`. `remedy` is not a field of that record — it is derived here
the same way `render_attachment_conflicts_block` derives the markdown's
pre-tick: `rename` when a free name was found, otherwise `keep_in_inbox`.
`owner_source_items` is read by the reducer but not projected (SDD/ADR-3): the
consumer derives the owning notes by scanning `suggestions[].attachments` for
this `source` path, so carrying them here would duplicate data the wire
already carries elsewhere.

WHY `d.get("attachment_conflicts") or []`, not a bare `.get(...)`: the reducer
omits the doc's `attachment_conflicts` key entirely on a conflict-free run
(`suggestions-reducer.py:2884`, `if attachment_conflicts:`) so that run
renders byte-identically to a pre-037 run. `d.get(...)` alone projects that
absence as `None`, which fails the wire's own schema — T2.1 made the wire
field required. The asymmetry is deliberate: the **doc** omits the key when
empty, the **wire** always carries the array, so a conflict-free run still
emits `[]` rather than `null`.

## `proposed_dir` reaches the wire, always null from Pass 1; the wire moves to v4 (spec 039 T3.1)

WHY the field: the owner can now choose the folder a renamed attachment moves
to (spec 039 ADR-4). The markdown carries it as its own `  - Folder:` sub-line;
the wire carries it as `attachment_conflicts[].proposed_dir`, so Pass 2's
JSON-only rebuild sees the same decision the markdown offers (PRD/F1-AC1).

WHY always present and null: Pass 1 never chooses a folder. `null` means
"Pass 2's configured asset folder", resolved at Pass 2 time, so a run whose
owner never touched the folder behaves exactly as before even if the config
changed between passes. Required rather than optional so a dropped key is a
schema failure, not a silent "use the default".

WHY subscripted (`entry["proposed_dir"]`), not `.get()`: same reason as its
siblings — `detect_attachment_conflicts` always sets the key, and a `None`
VALUE is meaningful. `.get()` would let a producer regression that drops the
key project a plausible null instead of raising.

WHY the version moves to `"4"`: `attachment_conflicts[].items` is a closed
node, so an added property is consumer-affecting under `wire_gate.classify()`;
the version move is what makes the consumer notice (spec 038 ADR-1 precedent).
The emitter reads the version from the schema const (`wire_schema_version`,
spec 035 ADR-5) — no literal changed here. The vendored consumer copy
(`hashi-suggestions-wire.schema.json`) stays at `"3"` until the consumer
confirms it vendored v4; until then the snapshot-parity delta is non-empty on
purpose.

WHY a v3 wire is not accepted after the move: both acceptors
(`suggestion-parser.load_changed_wire`, `inbox-triage`'s wire loader) compare
against the same schema const and, on mismatch, ignore the wire and fall back
to the markdown with a stderr warning — the spec 038 CON-2 behaviour. No
dual-version window: the 2026-09-09 "one strict wire, no compatibility window"
decision. A run published as v3 before the update is therefore re-read from
its markdown; an edit made only on that v3 wire (in the consumer's editor) is
not read — the CON-2 risk, accepted as in spec 038.

## `current_value` on the Wire (spec 052 T3.3, v0.27.0)

WHY it needs no code here: `daily_updates` is what the parser reads from our own Markdown, and the parser reads a
tracker's current value. Until Hashi 0.36.0 was released the field was taken out, because Hashi's schema refuses a
field it does not name. The emit digest covers it like every other field, so an untouched wire still counts as
unchanged.

## Two Tag-Handler Groups With One Id (spec 052 T5.5, v0.27.1)

WHY each block takes the next group of its id: the text and the note of a group are joined to its block by `group_id`, and
two notes whose paths differ only in punctuation give one id. A plain dictionary kept the last group, so the wire
described that one twice and Hashi never showed the first. The reducer writes one block per group, in their order, also
for a group without an Approve box.

Hashi still has one switch for both, because it looks for the id. A wire written before this version inserts what it
showed, once. The notes of the other group stay in the inbox, and the next Pass 1 offers them again.

WHY `linked_notes` goes to the reader of the day (v0.27.2): every entry it wrote has to be read again, or the join by
position gives an entry the source of another. See `docs/tomo/scripts/lib/daily_updates_doc.md`.
