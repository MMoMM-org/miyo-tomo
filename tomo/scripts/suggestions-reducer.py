#!/usr/bin/env python3
# suggestions-reducer.py — Phase C: aggregate per-item results into a
# suggestions-doc JSON which the orchestrator renders to markdown.
# version: 1.76.0
"""
Inputs (CLI):
  --state      tomo-tmp/inbox-state.jsonl
  --items-dir  tomo-tmp/items/
  --run-id     Run identifier
  --profile    Active profile name (e.g. "miyo")
  --output     tomo-tmp/suggestions-doc.json
  --threshold  Minimum cluster size for Proposed MOC (default 1)

Outputs:
  JSON file matching schemas/suggestions-doc.schema.json. Each section carries
  a list of `actions`, each with a pre-rendered markdown block the orchestrator
  concatenates under the section's SNN heading.

Rendering rules (replicated from the retired suggestion-builder format):
  - `### SNN — <suggested title>` heading (in orchestrator render step)
  - `**Source:** [[<stem>]]`, or `[[<path>|<stem>]]` when two items in the
    run share a filename (spec 034 T5.1 — display only, ADR-2)
  - `**Name clash:** <reason>` under a name Pass 1 moved off a destination
    something else already claims (spec 034 T5.2 — informational; the name
    above it stays an ordinary editable field)
  - `**New tags to add:** <csv>` (omitted when empty)
  - `**Link to MOC:**` with pre-checked boxes
  - `**Why:**` 1-2 sentences (from classification signals)
  - `**Decision:**` two-box Approve | Keep source files (per atomic action)
  - Multi-action items emit each action's block under the same section
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path

import yaml

# F-43 T1.5: clustering algorithm extracted into `lib/topic_clusters.py` so
# `moc-discovery.py` (Phase 2) can reuse it without copy-paste.
sys.path.insert(0, str(Path(__file__).resolve().parent))  # noqa: E402
from lib.doc_frontmatter import TOMO_DOC_CSSCLASS, build_tomo_block, body_after_frontmatter  # noqa: E402 — F-47 T2.4 / spec 024 T4.2
from lib.topic_clusters import (  # noqa: E402, F401
    ClusterCandidate,
    build_topic_clusters,
    clean_display_topic,
    normalise_topic,
    strip_moc_marker,
)
from lib.tracker_proposals import (  # noqa: E402 — I38 existence + spec 052 T4.1 current values
    already_there_lines,
    annotate_daily_notes,
    current_suffix,
    load_tracker_fields,
    proposal_text,
)
from lib.section_ids import heading_of  # noqa: E402 — spec 052 T5.5
from lib import approved_groups  # noqa: E402 — spec 052 T5.5
from lib.one_line import on_one_line  # noqa: E402 — spec 052 T5.5
from lib.day_entries import WEAK_KEPT, WEAK_STAYS, tell_deletion  # noqa: E402 — spec 052 T5.6
from lib.link_members import LINK_MEMBER_MARKER  # noqa: E402 — spec 042 T2.2 link member suffix
from lib.slugify import slugify  # noqa: E402 — F-43 T3.1 MOC proposal filename
from lib.cost_history import (  # noqa: E402 — spec 034 T6.1
    DEFAULT_HISTORY_PATH,
    record_run,
)
from lib.kado_client import (  # noqa: E402 — I38 Pass-1 existence check
    KadoClient,
    KadoNotFoundError,
)
from lib.vault_folder_lookup import VaultFolderLookup  # noqa: E402 — spec 039 T1.4
from lib.profile_conventions import resolve_conventions  # noqa: E402 — spec 028 T2.3
from lib.structural_headings import structural_set  # noqa: E402 — #71 gate backstop
from lib.duplicate_proposals import convert_duplicate_proposal, load_eligible_mocs  # noqa: E402 — spec 040 ADR-6
from lib.classification_candidates import (  # noqa: E402 — #200
    drop_classification_candidates,
    load_classification_paths,
)
from lib.render_actions import (  # noqa: E402 — spec 031 attachments preamble; spec 034 T5.2 destination clash; spec 037 T1.1
    DEFAULT_ASSET_FOLDER,
    _asset_dest_join,
    _dest_join,
    _marker_to_anchor_value,
)
from lib import hashi_anchor  # noqa: E402 — spec 051 T3.5 the marker counted as Hashi counts it
from lib.vault_paths import path_key, same_spelling  # noqa: E402 — spec 039 W7
from lib.inbox_state import last_state_per_item_key, display_stem  # noqa: E402 — spec 034 T2.3
from lib.item_key import to_filename as item_key_to_filename  # noqa: E402 — spec 034 T2.3
# spec 034 T5.1, moved to lib at T5.5 when the instruction document needed
# the same collision rule and the same link form at three more sites.
from lib.source_link import resolve_source_link, source_link_targets  # noqa: E402
from lib.attachment_conflict_states import RENAME_IMPOSSIBLE_MARKER  # noqa: E402 — spec 037 fix/037

# tag-handler-group.py is a hyphenated top-level script (not a lib module), so
# it loads via importlib. sys.path already includes the script directory
# (inserted above).
import importlib.util as _ilu  # noqa: E402

_thg_spec = _ilu.spec_from_file_location(
    "tag_handler_group", str(Path(__file__).resolve().parent / "tag-handler-group.py")
)
_thg_mod = _ilu.module_from_spec(_thg_spec)
sys.modules["tag_handler_group"] = _thg_mod
_thg_spec.loader.exec_module(_thg_mod)
group_id = _thg_mod.group_id  # noqa: E305 — spec 024 T4.1: stable group identity


# ── Helpers ──────────────────────────────────────────────────────────────────

def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# `normalise_topic` and `_compute_moc_tags` previously lived inline here.
# Both moved to `lib/topic_clusters.py` for F-43 T1.5 (shared with
# `moc-discovery.py`).


# ── Rendering ────────────────────────────────────────────────────────────────

_LINE_TIER = (
    "**Placement:** under the note title (no matching section or callout found)"
    "    ← add a `## Heading` to target a section"
)


def _placement_line(anchor: dict) -> str:
    """Return the UX-locked **Placement:** line for a resolved anchor (spec 022 AC-12).

    Five formats keyed on anchor.type + new_section (verbatim wording is UX-locked):
      heading              → under `## <value>` [(confidence: N%)]
      callout + new_section → new section `## <new_section>` (before the footer)
      callout (no new_section) → inside the `> [!<name>]` callout
      line + new_section   → new section `## <new_section>` (at the end of the MOC)
      line / unresolved    → under the note title (no matching section or callout found)

    null-value guard: the schema allows value:null (unresolved LLM output). When
    value is falsy and the branch needs it (heading, or callout-without-new_section),
    fall back to the line-tier format — semantically correct (nothing was matched).
    """
    anchor_type = anchor.get("type", "")
    value = anchor.get("value") or ""
    new_section = anchor.get("new_section")

    if anchor_type == "heading":
        if not value:
            return _LINE_TIER
        conf = anchor.get("fit_confidence")
        suffix = (
            f" (confidence: {int(conf * 100)}%)"
            if isinstance(conf, (int, float)) and not isinstance(conf, bool)
            else ""
        )
        return (
            f"**Placement:** under `## {value}`{suffix}"
            "    ← edit the heading to move the link"
        )
    if anchor_type == "callout":
        if new_section:
            return (
                f"**Placement:** new section `## {new_section}` (before the footer)"
                "    ← rename or change"
            )
        # null value without new_section → nothing was resolved; fall to line-tier.
        if not value:
            return _LINE_TIER
        # Extract `> [!name]` from value like "[!blocks] Key Concepts".
        # Guard: truncated LLM output like "[!blocks" (no closing "]") would
        # produce a garbled name via split("]")[0]. Fall to line-tier instead.
        if value.startswith("[!"):
            rest = value[2:]
            if "]" not in rest:
                return _LINE_TIER
            name = rest.split("]")[0]
            title = rest[len(name) + 1:]  # everything after "]", e.g. " Key Concepts"
            callout_ref = f"[!{name}]{title}"
        else:
            callout_ref = value
        return (
            f"**Placement:** inside the `{callout_ref}` callout"
            "    ← change to a `## Heading` to place under a section"
        )
    # type:line with a new_section → no footer, section goes at the end
    if anchor_type == "line" and new_section:
        return (
            f"**Placement:** new section `## {new_section}` (at the end of the MOC)"
            "    ← rename or change"
        )
    # type:line, unknown type, or unresolved — last-resort tier
    return _LINE_TIER


def moc_link_line(moc: dict) -> str:
    """Render a candidate-MOC checkbox line plus optional Placement hint (spec 022 T6.1).

    Returns a single checkbox line when no anchor is present (back-compat).
    Returns checkbox + **Placement:** line (newline-joined) when anchor is present.
    """
    path = moc.get("path", "")
    link = path[:-3] if path.endswith(".md") else path
    # pre_check is explicit per schema. If omitted, infer from score ≥ 0.5.
    if "pre_check" in moc:
        is_checked = bool(moc.get("pre_check"))
    else:
        is_checked = (moc.get("score") or 0) >= 0.5
    marker = "[x]" if is_checked else "[ ]"
    checkbox = f"- {marker} [[{link}]]"
    anchor = moc.get("anchor")
    if not anchor:
        return checkbox
    parts = [checkbox, _placement_line(anchor)]
    alt_headings = [h for h in (anchor.get("alt_headings") or []) if h]
    if alt_headings:
        rendered = ", ".join(f"`## {h}`" for h in alt_headings)
        parts.append(
            f"**Other sections in this MOC:** {rendered}"
            "    ← edit the Placement above to retarget"
        )
    return "\n".join(parts)


def persist_candidate_anchors(action: dict) -> list[dict]:
    """Return ``[{path, anchor, pre_check?, score?}]`` for EVERY candidate MOC.

    Threads the Pass-1 LLM-resolved placement anchor (spec 022/023) into the
    suggestions-doc JSON so suggestion-parser.py can use it as the apply-time
    default. ADR-026 (Hashi flag 1): persist every candidate, not just the
    anchored ones — the markdown renders all candidates as a "Link to MOC" list,
    so the wire must surface them too (with ``anchor: null`` until a spot is
    resolved) or the editor can't offer Tomo's MOC suggestions under JSON-only.
    load_doc_anchor_map still filters to anchored entries, so the Pass-2 markdown
    anchor default is unchanged; ``selected`` is derived from pre_check/score.
    """
    out: list[dict] = []
    for moc in action.get("candidate_mocs") or []:
        path = moc.get("path")
        if not path:
            continue
        anchor = moc.get("anchor")
        entry: dict = {
            "path": path,
            "anchor": copy.deepcopy(anchor) if anchor else None,
        }
        if "pre_check" in moc:
            entry["pre_check"] = bool(moc.get("pre_check"))
        if moc.get("score") is not None:
            entry["score"] = moc.get("score")
        out.append(entry)
    return out


# #71 (spec 023 backstop, ADR-6): the 023 confidence gate is LLM self-assessed
# and uncalibrated — a live run let the structural heading "Content" pass at
# fit_confidence >= 0.6, the exact anti-pattern 023 targets. This deterministic
# backstop demotes any tier-1 heading anchor whose heading is a KNOWN structural
# scaffolding heading to a tier-2 new-section anchor, regardless of the score.
# The confidence gate stays the primary tier-1/tier-2 decision; this only catches
# the known-structural slip. The demoted anchor is shape-identical to a genuine
# analyst tier-2 (callout/before + new_section), so every downstream stage (the
# suggestions-doc **Placement:** render and BOTH Pass-2 reverse-parse paths)
# treats it identically — no Pass-2 change is needed.
_STRUCTURAL_HEADINGS = structural_set()


def demote_structural_anchors(action: dict, stem: str) -> int:
    """Demote structural-heading tier-1 anchors on an action's candidate_mocs.

    Mutates ``action["candidate_mocs"][*]["anchor"]`` in place. For each anchor
    that is a tier-1 heading (type=="heading", non-empty value) whose value
    matches a known structural heading, rewrites it to the analyst's tier-2
    "new section before the footer" shape, naming the section after the note's
    own topic (``suggested_title``, else ``stem``). The rejected heading is
    preserved at the front of ``alt_headings`` so the user still sees it as a
    one-click override (ADR-3). Returns the count demoted (for telemetry).
    """
    section_topic = (action.get("suggested_title") or "").strip() or stem
    demoted = 0
    for moc in action.get("candidate_mocs") or []:
        anchor = moc.get("anchor")
        if not isinstance(anchor, dict) or anchor.get("type") != "heading":
            continue
        heading = (anchor.get("value") or "").strip()
        if not heading or heading.casefold() not in _STRUCTURAL_HEADINGS:
            continue
        # Prepend the rejected structural heading to alt_headings (deduped,
        # order-stable) so it stays available as an override.
        alt = [heading] + [
            h for h in (anchor.get("alt_headings") or []) if h and h != heading
        ]
        moc["anchor"] = {
            "type": "callout",
            "value": None,
            "placement": "before",
            "new_section": section_topic,
            "alt_headings": alt,
        }
        demoted += 1
    return demoted


def _clash_reason(claimed_dest: str, holder: str, in_run: bool) -> str:
    """The sentence under a renamed proposal, in the four shapes it takes.

    `holder` is the destination already spoken for, spelled the way it is
    actually written — the run's earlier claim, or the vault's own filename.
    When it differs from `claimed_dest` only in case the reason SAYS so: on a
    case-sensitive filesystem the two are visibly different names, and a bare
    "already exists" would read as a bug in Tomo rather than a warning.
    """
    where = (
        "another item in this run already proposes"
        if in_run
        else "a note already exists at"
    )
    if same_spelling(holder, claimed_dest):
        return f"{where} `{holder}`"
    return (
        f"{where} `{holder}`, which differs from `{claimed_dest}` only in case "
        "— the filesystem may treat the two as one file"
    )


# The spec 037 tests drive the lookup by its pre-039 name; nothing in this
# module reads the alias.
_VaultFolderLookup = VaultFolderLookup


def resolve_destination_clashes(
    claims: list[tuple[str, str, str]],
    folder_listing=None,
) -> dict[str, tuple[str, str]]:
    """claim_id -> (adjusted title, reason) for each claim whose destination
    was already spoken for.

    `claims` is (claim_id, location, title) in render order. The destination is
    composed with `_dest_join` — the same helper Pass 2 uses — so the proposal
    and the guard cannot disagree about what "the same place" means. The first
    claim on a destination keeps its name; later ones are renamed, which makes
    the outcome stable across re-runs of one document.

    Destinations are compared case-folded (CON-6). Folding is the fail-safe
    direction, not a claim about the filesystem: not folding on a folding
    filesystem loses a note silently, folding on a case-sensitive one costs a
    rename the user can undo. Only the comparison folds — every destination the
    caller displays keeps the casing it was written with.

    `folder_listing(location) -> dict[str, str]` returns the notes already in
    that folder as {case-folded destination: the path as the vault spells it}.
    `None` skips the vault half entirely and leaves the run-internal half
    working: ADR-4 makes Pass 1 advisory and T5.3 the binding guard, so a check
    that cannot run costs a convenience, not a safety property. A claim with no
    location is not looked up — its destination folder is not decided yet, so
    there is nothing to look up.

    Claims that keep their name are absent from the result: the caller renames
    exactly what this returns and leaves everything else byte-identical.
    """
    adjustments: dict[str, tuple[str, str]] = {}
    # case-folded destination -> the destination as its claimant wrote it
    claimed: dict[str, str] = {}

    for claim_id, location, title in claims:
        existing: dict[str, str] = {}
        if folder_listing and (location or "").strip():
            existing = folder_listing(location)

        base = _dest_join(location, title)
        key = path_key(base)
        holder = claimed.get(key) or existing.get(key)
        if holder is None:
            claimed[key] = base
            continue

        reason = _clash_reason(base, holder, key in claimed)
        for n in range(2, 101):
            candidate = f"{title} ({n})"
            dest = _dest_join(location, candidate)
            dest_key = path_key(dest)
            if dest_key not in claimed and dest_key not in existing:
                adjustments[claim_id] = (candidate, reason)
                claimed[dest_key] = dest
                break
        else:
            # 99 taken names is not a situation a rename can rescue; leave the
            # proposal untouched and let T5.3's Pass-2 guard refuse the move.
            claimed.setdefault(key, base)

    return adjustments


def _same_file(
    source: str,
    destination: str,
    content_reader: Callable[[str], bytes] | None,
) -> bool | None:
    """Whether `source` and `destination` hold byte-identical content
    (spec 037 T1.3, PRD S1).

    Compares CONTENT, never size — two files of equal size are not
    necessarily the same file (the 2026-09-15 live pair: two different
    69-byte PNGs). Reading both fully and comparing bytes is the only
    comparison this function performs; nothing shorter (size, a digest) ever
    substitutes for it `[ref: SDD/Complex Logic]`.

    `content_reader` is normally `KadoClient.read_file_bytes`. `None` (no
    reader — no Kado client, or a caller that does not offer one) returns
    `None` without attempting a read: a missing comparison CAPABILITY is not
    evidence either way, just like a comparison that was attempted and
    failed. A read that raises, on EITHER side, also returns `None` — the
    source is read first, so a raising source read never even reaches the
    destination read, and either failure carries the same meaning: this
    particular comparison did not happen `[ref: SDD/Error Handling]`.

    Nothing derived from the content is returned or retained beyond this
    `True`/`False`/`None` verdict — not the bytes, not a digest, not a size
    `[ref: SDD/Security and privacy]`.
    """
    if content_reader is None:
        return None
    try:
        source_bytes = content_reader(source)
        destination_bytes = content_reader(destination)
    except Exception:  # noqa: BLE001 — a failed read is not evidence either way
        return None
    return source_bytes == destination_bytes


def _propose_asset_name(
    asset_folder: str,
    basename: str,
    vault_assets: dict[str, str],
    occupied_folders: set[str],
    proposed: set[str],
) -> str | None:
    """The first free rename this attachment's `destination` basename could
    take, mirroring `resolve_destination_clashes`' `{title} ({n})` scheme
    (spec 037 T2.1, PRD C1; owner decision 2026-09-23).

    The counter goes BEFORE the extension, not after: `_asset_dest_join`
    preserves an attachment's basename verbatim, so `resolve_destination_clashes`'
    own trick — appending `(n)` then letting `_dest_join` append `.md` — has
    no equivalent here. `karte.png` proposes `karte (2).png`, never
    `karte.png (2)`, which is no longer a PNG and whose embed cannot resolve.

    The stem is everything before the LAST dot (`str.rpartition(".")`), so
    a multi-suffix name keeps its real type as the final suffix:
    `karte.tar.gz` proposes `karte.tar (2).gz`. A name with no dot at all
    takes the counter at the very end: `README` proposes `README (2)`.

    A candidate is free only when its case-folded destination — built with
    `_asset_dest_join`, the same join every occupancy test in this module
    uses — is absent from ALL THREE of: `vault_assets` (the asset folder's
    file listing), `occupied_folders` (T1.4's folder-occupancy set, so a
    candidate cannot be rejected as free just because no FILE holds it),
    and `proposed` (the destinations this run has already handed to other
    conflicts — two conflicts in one run must not both walk to the same
    first-free name and collide with each other, the way T1.5 already keeps
    their ownership from doing the same). This function only reads
    `proposed`; it does not add to it. Recording the accepted candidate is
    the caller's job, mirroring how `resolve_destination_clashes` does its
    own claiming inline in its caller loop (`claimed[dest_key] = dest`)
    rather than inside a callee (owner decision 2026-09-23).

    Gives up after 99 taken variants (`range(2, 101)`), mirroring
    `resolve_destination_clashes`: 99 taken names is not a situation a
    rename can rescue. Returns `None` in that case; the conflict itself is
    still real and still emitted by the caller.

    A basename whose only dot is the LEADING one (`.hidden`) is not split
    there: that dot is not an extension separator, it is part of the name.
    `rpartition(".")` still finds it and would otherwise leave an empty
    stem, producing `" (2).hidden"` — a leading space, and no longer a
    dotfile. Treating an empty stem the same as "no dot at all" makes
    `.hidden` propose `.hidden (2)`, keeping the leading dot as part of the
    name and the counter at the very end (owner decision 2026-09-23).
    """
    stem, sep, ext = basename.rpartition(".")
    if not sep or not stem:
        stem, sep, ext = basename, "", ""
    for n in range(2, 101):
        candidate = f"{stem} ({n}).{ext}" if sep else f"{stem} ({n})"
        key = path_key(_asset_dest_join(asset_folder, candidate))
        if key in vault_assets or key in occupied_folders or key in proposed:
            continue
        return candidate
    return None


def detect_attachment_conflicts(
    items: list[tuple[str, list[dict]]],
    asset_folder: str,
    asset_listing: Callable[[str], dict[str, str]] | None,
    content_reader: Callable[[str], bytes] | None = None,
    folder_listing: Callable[[str], set[str]] | None = None,
) -> list[dict]:
    """Attachments whose computed vault destination is already occupied
    (spec 037 T1.2, PRD F1; `same_file` added T1.3, PRD S1; a destination
    held by a FOLDER added T1.4, PRD Edge Case Scenario 7; `proposed_name`
    added T2.1, PRD C1, via `_propose_asset_name`, above).

    `items` is (item_key, actions) pairs. Only `create_atomic_note` actions
    that are not `suppressed` contribute — a sub-worthy atomic stays in the
    inbox (#88) and Pass 2 moves nothing for it, so its attachments claim no
    destination either; same filter the clash-claims loop above applies to
    notes.

    The destination is computed through `_asset_dest_join` — the SAME helper
    Pass 2's `_build_move_asset_actions` uses `[ref: render_withhold.py:19-110]`,
    so the two cannot disagree about what "the same place" means.

    Dedup key is the EXACT SOURCE PATH, not the case-folded destination
    (spec 037 T1.5). A destination-keyed dedup was the original design and is
    wrong: `_asset_dest_join`, above, builds the destination from the asset
    folder plus the source's basename, and spec 034 shipped recursive inbox
    discovery, so two DIFFERENT attachments — `100 Inbox/A/karte.png` and
    `100 Inbox/B/karte.png` — genuinely share one destination without being
    the same file. Keying on destination folded them into one entry: `source`
    kept whichever path was seen first, and `owner_source_items` accumulated
    the owners of both — so the second file's owning note would be told, at
    apply time, that its embed was retargeted to a file it never owned.
    Keying on the source path instead means one attachment embedded by
    several notes still yields one entry (they share the same source path),
    while two different attachments that merely collide on the same
    destination now yield two — each naming only its own owners. The
    occupancy test stays on the case-folded DESTINATION (`dest_key`, below)
    since that is what the vault actually has stored; only the accumulator
    moved. Keying on the exact string is safe because of an upstream
    invariant, not a coincidence: every `path` reaching `owners` is the
    literal `resolved_path` `build_inbox_index` placed in the one shared
    index `resolve_inbox_attachments` builds once per run
    (`inbox-triage.py`'s `resolve_inbox_attachments`, via
    `lib/attachment_index.py`'s `build_inbox_index`/`narrow_candidates`) —
    so the same physical file always yields the identical string here, and
    two differently-cased strings can only name two different files. This
    is still not the in-run collision (two incoming files fighting
    over one name before either reaches the vault) — that stays Pass 2's
    `claimed` dict and is out of scope here.

    `asset_listing(asset_folder)` — normally `VaultFolderLookup.assets` —
    is called at most once, and only when there is at least one attachment to
    check: a run with none must not pay for a folder listing it has no use
    for `[ref: SDD/Cost]`. `None` (no Kado client) short-circuits to `[]`
    before any call is made — the `is None` guard is load-bearing, not
    defensive: `asset_listing` really is `None` on every run without a Kado
    client, and calling it unconditionally would raise `TypeError` there.

    `content_reader(path) -> bytes` — normally `KadoClient.read_file_bytes` —
    decides `same_file` for a destination occupied by a FILE, via
    `_same_file`, above. It is consulted ONLY for a destination this
    function has just determined is occupied by a file, and only ONCE per
    distinct SOURCE PATH (spec 037 T1.5): `same_file` is computed when a
    source's entry is first created, before a later owner is folded into
    `owner_source_items`, so a source several notes embed is still one
    comparison, not one per owner. Reads are therefore bounded by the
    number of distinct colliding SOURCE PATHS, not by the number of
    attachments checked `[ref: SDD/Cost]`. The exact bound: for N distinct
    source paths that all collide on the SAME destination, each gets its
    own entry and its own `_same_file` call, and `_same_file` reads BOTH
    sides — so the group costs 2N reads total (N source reads plus N
    destination reads), against 2 total for the pre-T1.5 destination-keyed
    code, which read one source and the destination once, regardless of N.
    Nothing in this function caps N but the run's
    attachment count, and N > 2 is a realistic shape, not a hypothetical
    one: spec 034 shipped recursive inbox discovery, and camera/scanner
    default filenames repeat across folders. A shared destination-side
    cache is not a smaller-N-only shortcut skipped here for simplicity — it
    would be WRONG at any N, because `same_file` answers a question about
    the (SOURCE, destination) PAIR, not about the destination alone: source
    A can be byte-identical to the destination while source B is not, so
    caching one verdict and handing it to every source sharing that
    destination would silently mis-report every source after the first.
    The 2N reads are the honest price of a genuinely per-source comparison,
    not an unoptimised two-element special case.

    `folder_listing(asset_folder)` — normally `VaultFolderLookup
    .occupied_by_folder` — answers the other way a destination can be taken
    (spec 037 T1.4, PRD Edge Case Scenario 7): `VaultFolderLookup._map`'s
    `type != "file"` filter keeps a folder entry OUT of `vault_assets`, so
    `asset_listing` alone still cannot see it. `folder_listing` is what
    makes it visible, called at most once under the same `not owners` cost
    guard as `asset_listing`. When a destination is occupied by a folder,
    `same_file` is set to `False` from `entry.get("type")` alone —
    `content_reader` is never consulted for it, because a folder cannot be
    byte-identical to a file and reading one to find that out would spend a
    call this spec exists to avoid. A destination present in BOTH maps (a
    file and a folder differing only by case, on a case-sensitive vault
    filesystem — vanishingly rare, and not a shape `_map`'s single-listing
    construction can itself produce) is decided as a file: `vault_assets`
    membership is checked first and, when true, always drives the verdict
    through `_same_file`, never downgraded to `False` for the folder sharing
    the same casefolded key.
    """
    owners: list[tuple[str, str]] = []
    for item_key, actions in items:
        for action in actions:
            if action.get("kind") != "create_atomic_note" or action.get("suppressed"):
                continue
            for path in action.get("attachments") or []:
                if path:
                    owners.append((item_key, path))

    if not owners or asset_listing is None:
        return []

    vault_assets = asset_listing(asset_folder)
    occupied_folders = folder_listing(asset_folder) if folder_listing is not None else set()
    conflicts: list[dict] = []
    by_source: dict[str, dict] = {}
    # Case-folded destinations this run has already handed out as a
    # `proposed_name` for an earlier conflict (spec 037 T2.1) — shared
    # across every entry below so two conflicts in one run cannot both walk
    # to the same first-free name. This loop is the sole writer: it records
    # each accepted candidate right after `_propose_asset_name` returns it,
    # the same ownership split `resolve_destination_clashes` uses for
    # `claimed` above (owner decision 2026-09-23).
    proposed_names: set[str] = set()
    for item_key, path in owners:
        try:
            destination = _asset_dest_join(asset_folder, path)
        except ValueError:
            continue
        dest_key = path_key(destination)
        occupied_by_file = dest_key in vault_assets
        occupied_by_folder = dest_key in occupied_folders
        if not occupied_by_file and not occupied_by_folder:
            continue
        entry = by_source.get(path)
        if entry is None:
            same_file = (
                _same_file(path, destination, content_reader)
                if occupied_by_file
                else False
            )
            basename = destination.rsplit("/", 1)[-1]
            proposed_name = _propose_asset_name(
                asset_folder, basename, vault_assets, occupied_folders, proposed_names
            )
            if proposed_name is not None:
                proposed_names.add(path_key(_asset_dest_join(asset_folder, proposed_name)))
            entry = {
                "source": path,
                "destination": destination,
                "same_file": same_file,
                "owner_source_items": [],
                "proposed_name": proposed_name,
                "proposed_dir": None,
            }
            by_source[path] = entry
            conflicts.append(entry)
        if item_key not in entry["owner_source_items"]:
            entry["owner_source_items"].append(item_key)
    return conflicts


def _template_link(template: str) -> str:
    """Render a template reference as a wikilink (bare name, no .md).

    Accepts either a full filename ('Atomic Note.md'), a bare name
    ('Atomic Note'), or a concept key ('atomic_note'). Emits `[[Atomic Note]]`
    or `[[atomic_note]]` respectively — the user edits if they want.
    """
    name = (template or "").strip()
    if name.endswith(".md"):
        name = name[:-3]
    return f"[[{name}]]" if name else ""


def _location_link(location: str) -> str:
    """Render a folder location. Strip trailing slashes; keep as wikilink
    target so Obsidian opens the folder on click (where supported)."""
    loc = (location or "").strip().rstrip("/")
    return f"[[{loc}/]]" if loc else ""


def _unresolved_embeds_text(entries: list[dict]) -> str:
    """Render unresolved/ambiguous embed entries as one comma-separated segment.

    Each entry carries embed_target, status ('unresolved' | 'ambiguous'), and
    candidate_count (meaningful for 'ambiguous' only).
    """
    parts = []
    for entry in entries:
        target = entry.get("embed_target", "")
        if entry.get("status") == "ambiguous":
            count = entry.get("candidate_count", 0)
            parts.append(f"`{target}` (ambiguous — {count} candidates)")
        else:
            parts.append(f"`{target}` (unresolved)")
    return ", ".join(parts)


def _atomic_survives(action: dict) -> bool:
    """An atomic survives coexistence if it is worthy (>=0.5) or force_atomic.

    `force_atomic` is the action-level flag the analyst sets when the user
    ticked **Force Atomic Note**; it overrides a sub-threshold worthiness.
    """
    if action.get("force_atomic"):
        return True
    return action.get("atomic_note_worthiness", 0) >= 0.5


def _enforce_coexistence(actions: list[dict]) -> list[dict]:
    """Deterministic coexistence enforcement (analyst Step 9 table).

    F-41: an item may carry N create_atomic_note actions (one per topic) plus
    an update_daily with a log_entry. Resolve per-atomic instead of inspecting
    only the first:
      - Survivors = atomics with worthiness >= 0.5 OR force_atomic truthy.
      - Sub-worthy atomics are flagged `suppressed` (kept in the list for a
        light "kept in inbox" render, NOT promoted into the atomic pipeline) —
        #88. Runs regardless of whether a daily log_entry coexists.
      - If >=1 survivor remains, convert every log_entry → log_link targeting
        the FIRST survivor's title/stem; otherwise keep the log_entry as-is.
    """
    atomics = [a for a in actions if a.get("kind") == "create_atomic_note"]
    if not atomics:
        return actions

    survivors = [a for a in atomics if _atomic_survives(a)]
    sub_worthy = [a for a in atomics if not _atomic_survives(a)]

    # #88: flag each sub-worthy atomic `suppressed` and KEEP it in the action
    # list — the item still renders (a light "kept in inbox" block) but is not
    # promoted into the atomic pipeline. This runs regardless of daily
    # coexistence; the old `if not has_log_entry: return actions` early-out let
    # sub-worthy atomics survive UNflagged when paired with a log_link or with
    # no daily at all (the run-log case). Dropping them outright would make a
    # daily-less item vanish (a section only renders for non-empty actions).
    for a in sub_worthy:
        a["suppressed"] = True

    if survivors:
        first = survivors[0]
        target = first.get("suggested_title") or first.get("stem", "")
        for a in actions:
            if a.get("kind") != "update_daily":
                continue
            new_updates = []
            for u in a.get("updates") or []:
                if u.get("kind") == "log_entry":
                    new_updates.append({
                        "kind": "log_link",
                        "target_stem": target,
                        "time": u.get("time"),
                        "time_source": u.get("time_source"),
                        "position": u.get("position"),
                        "reason": u.get("reason", ""),
                    })
                else:
                    new_updates.append(u)
            a["updates"] = new_updates

    return actions


def render_create_atomic_note(
    action: dict, stem: str, moc_suffix: str, source_link: str | None = None
) -> str:
    lines: list[str] = []
    # `title` stays the bare stem on fallback even when `link` is qualified —
    # the suggested NAME of a subfolder note is `Dresden`, never a path.
    title = (action.get("suggested_title") or "").strip() or stem
    link = source_link or stem
    audio_peer = action.get("audio_peer")
    if audio_peer:
        # Basename only; preserve extension (.m4a etc) — never coerce to .md (ADR-1).
        peer_name = audio_peer.rsplit("/", 1)[-1]
        lines.append(f"**Source:** [[{link}]] + [[{peer_name}]]")
    else:
        lines.append(f"**Source:** [[{link}]]")
    lines.append(f"**Suggested name:** {title}")
    # spec 034 T5.2: the name above was moved off a destination something else
    # already claims. It stays an ordinary editable field — the reason is a
    # separate line so nothing downstream has to parse it back out of the name.
    clash_reason = (action.get("clash_reason") or "").strip()
    if clash_reason:
        lines.append(
            f"**Name clash:** {clash_reason}. The suggested name above was "
            "adjusted — edit it if you prefer another."
        )
    summary = (action.get("summary") or "").strip()
    if summary:
        lines.append(f"**Summary:** {summary}")
    template = action.get("template")
    if template:
        lines.append(f"**Template:** {_template_link(template)}    ← change if you want a different template")
    location = action.get("location")
    if location:
        lines.append(f"**Location:** {_location_link(location)}    ← change if you want a different folder")

    attachments = [a for a in (action.get("attachments") or []) if a]
    if attachments:
        paths = ", ".join(f"`{a}`" for a in attachments)
        lines.append(f"**Attachments:** {paths}")

    unresolved_embeds = action.get("unresolved_embeds") or []
    if unresolved_embeds:
        lines.append(f"**Unresolved embeds:** {_unresolved_embeds_text(unresolved_embeds)}")

    mocs = action.get("candidate_mocs") or []
    if mocs:
        lines.append("")
        lines.append("**Link to MOC:**")
        for moc in mocs:
            lines.append(moc_link_line(moc))

    if action.get("needs_new_moc"):
        topic = clean_display_topic(
            strip_moc_marker(action.get("proposed_moc_topic") or "", moc_suffix)
        )
        if topic:
            lines.append("")
            lines.append(
                f"**Note:** No good thematic MOC matched. A proposed new MOC for this item is "
                f"shown in the **Proposed MOCs** section below (topic: *{topic}*) where you can "
                f"approve creation or edit the name."
            )

    tags = [t for t in (action.get("tags_to_add") or []) if t]
    if tags:
        lines.append("")
        lines.append(f"**New tags to add:** {', '.join(tags)}")

    cls = action.get("classification") or {}
    why_bits = []
    if cls.get("category"):
        why_bits.append(
            f"Classification {cls['category']} ({int((cls.get('confidence') or 0) * 100)}%)"
        )
    top = mocs[0] if mocs else None
    if top and (top.get("pre_check") or (top.get("score") or 0) >= 0.5):
        why_bits.append(
            f"best MOC match {top.get('path','')} ({int((top.get('score') or 0) * 100)}%)"
        )
    if action.get("atomic_note_worthiness") is not None:
        why_bits.append(
            f"atomic-worthiness {int(action['atomic_note_worthiness'] * 100)}%"
        )
    if why_bits:
        lines.append("")
        lines.append("**Why:** " + "; ".join(why_bits) + ".")

    alternatives = action.get("alternatives") or []
    if alternatives:
        lines.append("")
        lines.append("**Alternatives:**")
        for alt in alternatives:
            lines.append(f"- [ ] {alt.get('kind', 'alternative')} — {alt.get('reason', '')}")

    lines.append("")
    lines.append("**Decision (atomic note):**")
    worthiness = action.get("atomic_note_worthiness")
    approve_mark = "[x]" if (worthiness is not None and worthiness >= 0.5) else "[ ]"
    lines.append(f"- {approve_mark} Approve")
    lines.append("- [ ] Keep source files")
    lines.append("      (don't delete the original(s) after the note is created — you may still need them)")
    return "\n".join(lines)


def render_suppressed_atomic(
    action: dict, stem: str, source_link: str | None = None
) -> str:
    """Light block for a sub-0.5-worthiness atomic the reducer suppressed (#88).

    Deliberately omits the template / location / MOC / Approve / Skip /
    Delete-source framing — the item is NOT promoted into the atomic pipeline.
    It reports the worthiness (so the user sees Tomo's judgement) and offers
    Force Atomic Note as the opt-in escape hatch; otherwise the item stays in
    the inbox untouched.

    Carries the `**Unresolved embeds:**` warning but NOT `**Attachments:**` —
    see the comment at the emission site for why the two are treated
    differently here.
    """
    title = (action.get("suggested_title") or "").strip() or stem
    worthiness = action.get("atomic_note_worthiness")
    pct = f"{int(worthiness * 100)}%" if worthiness is not None else "below 50%"
    summary = (action.get("summary") or "").strip()
    lines = [
        f"**Source:** [[{source_link or stem}]]",
        f"**Suggested name:** {title}",
    ]
    if summary:
        lines.append(f"**Summary:** {summary}")
    lines.append(
        f"**Atomic-worthiness:** {pct} — {WEAK_KEPT}"
    )
    # A resolved attachment is deliberately NOT listed here — the item stays in
    # the inbox, so no move_asset is emitted and naming it would promise an
    # action that never happens. An unresolved or ambiguous embed is different:
    # it is a defect in the vault the user must resolve by hand, true whether
    # or not Tomo files the note.
    unresolved_embeds = action.get("unresolved_embeds") or []
    if unresolved_embeds:
        lines.append(
            f"**Unresolved embeds:** {_unresolved_embeds_text(unresolved_embeds)}"
        )
    lines += [
        "",
        WEAK_STAYS,
        "",
        "- [ ] Force Atomic Note (create a standalone note for this item)",
    ]
    return "\n".join(lines)


def _daily_note_stem(path: str) -> str:
    """Extract the bare date-stem from a daily-note path.

    `Calendar/301 Daily/2026-04-15.md` → `2026-04-15`
    `Calendar/301 Daily/ /2026-04-15`  → `2026-04-15`  (defensive)
    `2026-04-15`                       → `2026-04-15`
    """
    if not path:
        return ""
    p = path.strip()
    if p.endswith(".md"):
        p = p[:-3]
    # Use the last non-empty path segment (tolerates stray whitespace and
    # double slashes from mis-joined prefixes).
    segments = [s.strip() for s in p.split("/") if s.strip()]
    return segments[-1] if segments else p


def render_link_to_moc(
    action: dict, stem: str, source_link: str | None = None
) -> str:
    # AC-11: never emit a bare [[Target#section]] wikilink.
    # section_name was a dead field (section_name was never reliably populated
    # by the analyst — spec 022 uses the anchor field on candidate_mocs instead).
    target = action.get("target_moc", "")
    return (
        f"**Source:** [[{source_link or stem}]]\n"
        f"**Link to existing MOC:** [[{target}]]\n"
        "\n**Decision (link to MOC):**\n- [x] Approve"
    )


def _ensure_moc_suffix(title: str, suffix: str) -> str:
    """Ensure title ends with the profile's MOC suffix (apply-once).

    Converts a trailing ' MOC' word form to the suffix; empty suffix (lyt) is a
    no-op. F-55 / spec 028 T2.3 — the suffix is resolved from the active profile.
    """
    if not suffix:
        return title
    if not title or title.strip() == "MOC":
        return title
    if title.endswith(suffix):
        return title
    if title.endswith(" MOC"):
        return title[: -len(" MOC")] + suffix
    return title + suffix


def _atomic_id(section_id: str, atomic_idx: int) -> str:
    """Per-atomic cluster/title key within a source section (F-41).

    A source may now emit N atomics. The 0th keeps the bare section_id so the
    single-thread case is byte-identical to the pre-F-41 keying (CON-2); later
    atomics get an `#idx` suffix so their titles do not overwrite each other in
    `section_titles` and resolve to their own atomic in `_enrich_proposed_mocs`.
    """
    return section_id if atomic_idx == 0 else f"{section_id}#{atomic_idx}"


def _enrich_proposed_mocs(
    proposed_mocs: list[dict],
    section_titles: dict[str, str],
    moc_suffix: str,
) -> None:
    """Mutate each proposed_moc in-place: add name, note_titles, reason fields."""
    for pm in proposed_mocs:
        pm["name"] = _ensure_moc_suffix(pm["topic"], moc_suffix)
        items: list[str] = pm.get("items") or []
        pm["note_titles"] = [
            section_titles.get(sid, sid) for sid in items
        ]
        n = len(items)
        topic = pm["topic"]
        pm["reason"] = (
            f"{n} note{'s' if n != 1 else ''} share topic {topic} "
            f"and have no dedicated MOC."
        )


def render_create_moc(
    action: dict, stem: str, moc_suffix: str, source_link: str | None = None
) -> str:
    moc_title = _ensure_moc_suffix(action.get("moc_title", ""), moc_suffix)
    parent = action.get("parent_moc", "")
    return (
        f"**Source:** [[{source_link or stem}]]\n"
        f"**Create new MOC:** {moc_title}\n"
        f"**Parent MOC:** [[{parent}]]\n"
        "\n**Decision (create MOC):**\n- [x] Approve"
    )


def render_modify_note(
    action: dict, stem: str, source_link: str | None = None
) -> str:
    target = action.get("target_path", "")
    desc = action.get("diff_description", "")
    link = target[:-3] if target.endswith(".md") else target
    return (
        f"**Source:** [[{source_link or stem}]]\n"
        f"**Modify note:** [[{link}]]\n"
        f"**Change:** {desc}\n"
        "\n**Decision (modify note):**\n- [x] Approve"
    )


def render_daily_notes_updates_block(
    daily_notes_updates: list[dict],
    daily_only_keys: set[str] | None = None,
    source_links: dict[str, str] | None = None,
    already_there: list[dict] | None = None,
    intro: list[str] | None = None,
) -> str:
    """Render the ## Daily Notes Updates section from daily_notes_updates[].

    `daily_only_keys` holds item_keys, not stems: two namesakes both fully
    captured in a daily note are two separate deletions, and a stem-keyed set
    offers only one of them (and, on a partial overlap, offers it for the
    wrong note). `source_links` maps item_key -> wikilink target so each
    rendered source and delete offer names the note it actually means.
    `already_there` holds the tracker proposals the daily note already fulfils
    (spec 052): told, never offered, and no reason to offer the source's deletion.
    `intro` stands above the first day (`lib/day_entries.py`).
    """
    if not daily_notes_updates and not already_there:
        return ""
    daily_only_keys = daily_only_keys or set()
    lines: list[str] = ["## Daily Notes Updates", "", *(intro or [])]
    # Item keys of the notes that only feed the daily note — one delete offer each.
    deletable_sources: set[str] = set()

    def _entry_key(e: dict) -> str:
        """An entry's identity, falling back to its display stem.

        The fallback keeps a hand-built or pre-spec-034 entry rendering the
        way it always did rather than silently losing its delete offer.
        """
        return e.get("source_item_key") or e.get("source_stem") or ""

    def _entry_link(e: dict) -> str:
        return resolve_source_link(
            source_links, e.get("source_item_key"), e.get("source_stem") or ""
        )

    def _key_link(key: str) -> str:
        """Link target for a key held only in `deletable_sources`."""
        if source_links and key in source_links:
            return source_links[key]
        basename = key.rsplit("/", 1)[-1]
        return basename[:-3] if basename.endswith(".md") else basename

    lines.extend(already_there_lines(already_there or [], _entry_link))

    for entry in daily_notes_updates:
        stem = entry["daily_note_stem"]
        if entry.get("exists", True):
            lines.append(f"### [[{stem}]]")
        else:
            # I38: warn in the Pass-1 doc (where the user accepts) that this
            # date's daily note is absent. Hashi modifies daily notes, it does
            # not create them — see domain_hashi_modifies_never_creates. The
            # #58 Pass-2 backstop drops the action; this heading lets the user
            # create the note (or skip) before they ever accept the entry.
            lines.append(
                f"### [[{stem}]] ⚠️ daily note doesn't exist — "
                "create it first or the entry is skipped"
            )
        lines.append("")

        trackers = entry.get("trackers") or []
        if trackers:
            lines.append("**Possible Trackers:**")
            for t in trackers:
                lines.append(f"- **{t['field']}** → `{proposal_text(t['value'])}`{current_suffix(t)}")
                lines.append(f"  - Reason: {t['reason']}")
                heading = f" ({t['source_section']})" if t["source_section"] else ""
                lines.append(f"  - Source: [[{_entry_link(t)}]]{heading}")
                lines.append("  - [ ] Accept")
                if _entry_key(t) in daily_only_keys:
                    deletable_sources.add(_entry_key(t))
            lines.append("")

        log_entries = entry.get("log_entries") or []
        if log_entries:
            lines.append("**Possible Log Entries (inline text):**")
            for le in log_entries:
                position = le.get("position", "after_last_line")
                time_str = le.get("time") or position
                lines.append(f"- {time_str} — {le['content']}")
                lines.append(f"  - Reason: {le['reason']}")
                lines.append(f"  - Source: [[{_entry_link(le)}]]")
                lines.append("  - [ ] Accept")
                # Force Atomic Note: always available under every log_entry.
                # Even when the source already has an atomic-note suggestion
                # below (possibly with a [ ] default because worthiness < 0.5),
                # exposing the checkbox here keeps the decision local — the
                # user doesn't have to scroll down and hunt for the per-item
                # section to promote a daily-log item into its own note.
                lines.append(
                    "  - [ ] Force Atomic Note "
                    "(create/keep a standalone note for this item)"
                )
                if _entry_key(le) in daily_only_keys:
                    deletable_sources.add(_entry_key(le))
            lines.append("")

        log_links = entry.get("log_links") or []
        if log_links:
            lines.append("**Possible Log Links (reference substantive notes):**")
            for ll in log_links:
                position = ll.get("position", "after_last_line")
                time_str = ll.get("time") or position
                lines.append(f"- [[{ll['target_stem']}]]")
                lines.append(f"  - Position: {time_str}")
                lines.append(f"  - Reason: {ll['reason']}")
                lines.append("  - [ ] Accept")
            lines.append("")

    # An accepted entry deletes its note without this box (lib/delete_box.py reads it).
    if deletable_sources:
        lines.append("**Delete an outdated note without using its entries (an accepted entry deletes its note anyway):**")
        for src in sorted(deletable_sources, key=lambda k: (_key_link(k), k)):
            lines.append(f"- [ ] Delete [[{_key_link(src)}]]")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_log_link_mirror(log_links_for_stem: list[dict]) -> str:
    """Render per-item Material für block for items that produced log_links."""
    if not log_links_for_stem:
        return ""
    lines: list[str] = []
    for ll in log_links_for_stem:
        daily_stem = ll["daily_note_stem"]
        position = ll.get("position", "after_last_line")
        time_str = ll.get("time") or position
        lines.append(f"**Material für [[{daily_stem}]]:**")
        lines.append(f"- Reason: {ll['reason']}")
        lines.append(f"- Position: {time_str}")
        lines.append("- [ ] Accept (add link from daily log)")
    return "\n".join(lines)


# Renderers with a uniform (action, stem, source_link) contract, dispatched by
# kind in the main loop. `create_atomic_note` and `create_moc` are NOT in this
# map: both need the profile-resolved `moc_suffix`, so they are dispatched
# explicitly (W1/W2, F-55) rather than special-casing a 4-arg callable here.
RENDERERS = {
    "link_to_moc": render_link_to_moc,
    "modify_note": render_modify_note,
}


# ── Tag-handler group rendering (spec 024 T3.3) ───────────────────────────────


_OUTPUT_FORMAT_STRUCTURE_LABELS: dict[str, str] = {
    "table_row": "table row",
    "list_item": "list item",
}
_OUTPUT_FORMAT_ORDER_LABELS: dict[str, str] = {
    "newest_first": "newest first",
    "append": "append",
}
_OUTPUT_FORMAT_GRANULARITY_LABELS: dict[str, str] = {
    "per_item": "per item",
    "merged": "merged",
}

_FALLBACK_REASON_LABELS: dict[str, str] = {
    "cell_count_mismatch": (
        "the section's columns don't match the configured cells"
        " — falling back to a text note"
    ),
    "no_structure_under_marker": (
        "no matching table or list under the marker — falling back to a text note"
    ),
    "marker_missing": (
        "the marker heading wasn't found in the note — falling back to a text note"
    ),
}
_FALLBACK_REASON_DEFAULT = "the target structure didn't match — falling back to a text note"


def render_tag_handler_group(group: dict) -> str:
    """Render one tag-handler group-result as a suggestion item block.

    Each group is the output of the tag-handler-interpreter skill: N source inbox
    items sharing the same (handler, target_path) pair, already composed upstream
    into a single `composed_block`. This function renders it ONCE (AC-3 cardinality).

    Mirrors the tri-state Approve-checkbox style used by existing render functions.

    spec 024 T4.2 guards: when group["guard"] is "target_missing" (FR-11),
    "marker_missing" (FR-12) or "marker_ambiguous" (spec 051 T3.5), the block renders WITHOUT an Approve box — the
    absence of an Approve checkbox is the gate that stops suggestion-parser from
    extracting the group id, so Pass-2 emits no instruction until the user fixes
    the vault. "ok" or an absent guard renders the normal approvable block.

    spec 036 T3.2 guard: when group["guard"] is "target_unresolved" (F4), the
    block also renders WITHOUT an Approve box — a null target_path means the
    handler config itself never resolved a target, so there is nothing to
    delete-and-insert against. This branch returns before the fallback block
    (below), so a fallback dict set alongside an unresolved target never leaks
    a ⚠️ Fallback line or an Approve box underneath the unresolved notice.

    spec 025 T6.1: when group["output_format"] is present a one-line mode descriptor
    is added (structure · order · granularity) using human-readable labels — no
    executor internals in the rendered text (ADR-11, no-executor-internals rule).

    spec 025 T6.2: when group["fallback"] is set a ⚠️ line is appended with a
    plain-language reason and the Approve box is kept — the user approves the prose
    fallback knowingly (ADR-8 / FR-19). Hard guards take priority over fallback.
    """
    target = group.get("target_path") or ""
    marker = group.get("marker") or ""
    composed_block = group.get("composed_block") or ""
    handler = group.get("handler") or ""
    source_paths = group.get("source_paths") or []
    guard = group.get("guard") or "ok"
    output_format = group.get("output_format")
    fallback = group.get("fallback")

    lines: list[str] = []
    # Group id — the stable (handler, target_path) slug Pass-2 reads back to map
    # an approved group to its group-result JSON (spec 024 T4.1). Mirrors the
    # suggestion_id convention; emitted as a field line so suggestion-parser can
    # extract it without changing the `### [[link]] — marker` heading shape.
    lines.append(f"**Group:** `{group_id(group)}`")
    # Target note reference — strip .md suffix for wikilink style
    link = target[:-3] if target.endswith(".md") else target
    if link:
        lines.append(f"**Target:** [[{link}]]")
    else:
        lines.append("**Target:** *(unresolved — check handler config)*")

    lines.append(f"**Marker:** `{marker}`")
    lines.append(f"**Handler:** `{handler}`")

    if source_paths:
        source_links = ", ".join(
            f"[[{(p[:-3] if p.endswith('.md') else p)}]]" for p in source_paths
        )
        lines.append(f"**Sources ({len(source_paths)}):** {source_links}")

    # ── Mode descriptor (spec 025 T6.1 / ADR-11) — human-readable, no internals ──
    if output_format:
        structure_label = _OUTPUT_FORMAT_STRUCTURE_LABELS.get(
            output_format.get("structure", ""), output_format.get("structure", "")
        )
        order_label = _OUTPUT_FORMAT_ORDER_LABELS.get(
            output_format.get("order", ""), output_format.get("order", "")
        )
        granularity_label = _OUTPUT_FORMAT_GRANULARITY_LABELS.get(
            output_format.get("granularity", ""), output_format.get("granularity", "")
        )
        lines.append(f"**Format:** {structure_label} · {order_label} · {granularity_label}")

    lines.append("")
    lines.append(composed_block)
    lines.append("")

    # ── Hard guards (FR-11 / FR-12 / spec 036 F4) — no Approve box; take
    # priority over fallback ──
    if guard == "target_missing":
        lines.append(
            f"⚠️ **Target note doesn't exist** — [[{link}]] is not in the vault. "
            "The target note must exist before this update can be applied."
        )
        lines.append("- [ ] Create it first (then re-run `/inbox` to apply this update)")
        return "\n".join(lines)

    if guard == "marker_missing":
        lines.append(
            f"⚠️ **Marker not found** — the heading `{marker}` is missing from "
            f"[[{link}]]. Add the heading to the note (no content was inserted) "
            "and re-run `/inbox`."
        )
        return "\n".join(lines)

    if guard == "marker_ambiguous":
        lines.append(
            f"⚠️ **Marker appears more than once** — a heading with the text "
            f"`{_marker_to_anchor_value(marker)}` occurs more than once in [[{link}]]. "
            "Keep one heading with that text (no content was inserted) and re-run `/inbox`."
        )
        return "\n".join(lines)

    if guard == "target_unresolved":
        lines.append(
            "⚠️ **Target unresolved** — check handler config; the handler could "
            "not resolve a target note for this group. Fix the handler "
            "configuration and re-run `/inbox`."
        )
        return "\n".join(lines)

    # ── Fallback warning (spec 025 T6.2 / ADR-8 / FR-19) — Approve box retained ──
    if fallback:
        reason_key = fallback.get("reason", "")
        reason_label = _FALLBACK_REASON_LABELS.get(reason_key, _FALLBACK_REASON_DEFAULT)
        link_ref = f"[[{link}]]" if link else handler
        lines.append(
            f"⚠️ **Fallback** — `{handler}` → {link_ref}: {reason_label}."
        )

    lines.append("**Decision (tag-handler update):**")
    lines.append("- [x] Approve")
    lines.append("- [ ] Keep source files (leave the captured inbox notes in place after consolidating)")
    return "\n".join(lines)


def collect_tag_handler_groups(groups_dir: "Path | None", plan_path: "Path | None" = None) -> list[dict]:
    """Load and return this run's tag-handler group-result JSONs from `groups_dir`.

    Returns [] when the dir argument is None, missing, or empty — additive
    safety: an absent registry leaves the suggestions doc unchanged. Which
    files are of this run is decided against the routing plan at `plan_path`
    (`approved_groups.of_this_run`); without one, all of them.
    """
    if groups_dir is None:
        return []
    p = Path(groups_dir)
    if not p.exists() or not p.is_dir():
        return []
    files: list[tuple[int, dict]] = []
    for f in sorted(p.glob("*.json")):
        try:
            files.append((f.stat().st_mtime_ns, json.loads(f.read_text(encoding="utf-8"))))
        except (json.JSONDecodeError, OSError):
            continue
    groups = approved_groups.of_this_run(files, plan_path)
    if len(groups) < len(files):
        print(f"[reducer] {len(files) - len(groups)} tag-handler group file(s) of an earlier run left out", file=sys.stderr)
    return groups


def render_tag_handler_updates_block(groups: list[dict]) -> str:
    """Render the ## Tag-Handler Updates section from a list of group-results.

    Mirrors `render_daily_notes_updates_block` in structure: returns "" when
    empty so callers can omit the section cleanly.
    """
    if not groups:
        return ""
    lines: list[str] = ["## Tag-Handler Updates", ""]
    for group in groups:
        target = group.get("target_path") or ""
        link = target[:-3] if target.endswith(".md") else target
        heading = f"[[{link}]]" if link else "*(unresolved)*"
        marker = group.get("marker") or ""
        lines.append(f"### {heading} — `{marker}`")
        lines.append("")
        lines.append(render_tag_handler_group(group))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_attachment_conflicts_block(
    conflicts: list[dict],
    asset_folder: str,
    source_links: dict[str, str] | None = None,
) -> str:
    """Render the ## Attachment Conflicts section from attachment_conflicts[]
    (spec 037 T2.2, PRD F2). Each block carries a non-checkbox
    `  - Folder: ...` sub-line under the Rename line (spec 039 T3.2).

    Mirrors render_tag_handler_updates_block / render_daily_notes_updates_block:
    returns "" when empty so the caller omits the section cleanly — a
    conflict-free run must render byte-identically to a pre-spec-037 document
    (PRD F2-AC4).

    One block per CONFLICT (one array element), never per owner: Phase 1
    (T1.2, re-keyed T1.5) already dedups by exact source path, so an entry
    whose `owner_source_items` names several notes still renders as ONE
    decision that settles it for all of them (PRD F2-AC3).

    Rename ships ticked (SDD ADR-4) unless `proposed_name` is null, in which
    case *keep in inbox* is pre-ticked instead and the rename line still
    renders, unticked, stating that no free name was found (ADR-4 exception,
    owner decision 2026-09-23 — T2.4 parses this state explicitly).

    The rename target is the FULLY COMPOSED destination: the asset folder
    plus `proposed_name`, joined with `_asset_dest_join` — the same helper
    every other attachment destination in this module is built with — not a
    bare basename, which would show the owner a name with no folder (PRD C1).

    `owner_source_items` are raw `item_key`s (full vault-relative paths), not
    display stems — routed through `resolve_source_link` (fix/037) so an
    owner's link here matches the SAME note's own per-item section exactly,
    rather than a parallel inline `.md`-strip disagreeing with it. Falls back
    to a clean basename (mirroring `_key_link` above), never the full path.

    `same_file` (spec 037 T2.3, PRD S1) adds one sentence — same file /
    different file / could not be compared — independent of `proposed_name`
    and the tick logic above: it informs, it never changes a remedy or a
    default (SDD Complex Logic). The two are separate conditionals so both
    can fire together (e.g. an identical file AND no free name available).
    """
    if not conflicts:
        return ""
    lines: list[str] = ["## Attachment Conflicts", ""]

    def _owner_link(owner: str) -> str:
        basename = owner.rsplit("/", 1)[-1]
        stem = basename[:-3] if basename.endswith(".md") else basename
        return resolve_source_link(source_links, owner, stem)

    for entry in conflicts:
        source = entry["source"]
        destination = entry["destination"]
        proposed_name = entry.get("proposed_name")
        owners = entry.get("owner_source_items") or []

        lines.append(f"### `{source}`")
        lines.append("")
        lines.append(f"- **Destination:** `{destination}` (already occupied)")
        lines.append("- **Embedded by:**")
        for owner in owners:
            lines.append(f"  - [[{_owner_link(owner)}]]")
        same_file = entry.get("same_file")
        if same_file is True:
            lines.append(
                "- **File comparison:** This is the same file already in the "
                "vault — renaming would create a second copy of it."
            )
        elif same_file is False:
            lines.append(
                "- **File comparison:** A different file already holds this name."
            )
        else:
            lines.append(
                "- **File comparison:** The files could not be compared — "
                "check manually before accepting the rename."
            )
        lines.append("")
        lines.append("**Remedy — choose one:**")
        folder_line = f"  - Folder: `{destination.rpartition('/')[0]}`"
        if proposed_name is not None:
            rename_target = _asset_dest_join(asset_folder, proposed_name)
            lines.append(f"- [x] Rename to `{rename_target}`")
            lines.append(folder_line)
            lines.append("- [ ] Keep in inbox")
        else:
            lines.append(f"- [ ] Rename to `` — {RENAME_IMPOSSIBLE_MARKER}")
            lines.append(folder_line)
            lines.append("- [x] Keep in inbox")
        lines.append(
            # NOT "will fail": occupancy was observed in Pass 1 and nothing
            # re-checks it before Hashi applies (`path_exists` appears nowhere
            # in instruction-render.py or render_actions.py). Freeing the name
            # yourself is a plausible REASON to pick this remedy, and then the
            # move succeeds and the attachment does not stay in the inbox —
            # so both halves of the old sentence were wrong in that case.
            # Owner catch, 2026-09-28.
            "- [ ] Ignore (send the move unchanged — if the name is still taken "
            "when you apply, the move fails and the attachment stays in the inbox)"
        )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ── MOC Proposal rendering (F-43 T3.1) ───────────────────────────────────────


def _child_annotation(stem: str, existing_up_rows: list[dict]) -> str:
    """Return the parenthetical annotation for a child stem.

    Every existing up:: is kept at render, so the label states that outcome:
      - state="absent"                       → `(no up:: yet)`
      - state="valid", or "broken" with reason "not-a-moc" or no reason
                                             → `(existing up:: [[X]] → becomes related::)`
      - state="broken", reason="unresolved"  → `(existing up:: [[X]] — note not found → becomes related::)`

    Falls back to absent if the stem has no row or the row has no target.
    """
    for row in existing_up_rows:
        if row.get("stem") == stem:
            state = row.get("state", "absent")
            target = row.get("target")
            if state not in ("valid", "broken") or not target:
                return "(no up:: yet)"
            if state == "broken" and row.get("reason") == "unresolved":
                return f"(existing up:: [[{target}]] — note not found → becomes `related::`)"
            return f"(existing up:: [[{target}]] → becomes `related::`)"
    return "(no up:: yet)"


def _link_member_lines(link_members: list[dict]) -> list[str]:
    """One `- [ ] [[stem]] (<up annotation>)` + LINK_MEMBER_MARKER + linked-with wikilinks line per member (ADR-7)."""
    link_up_rows = [
        {
            "stem": m.get("stem"),
            "state": m.get("up_state", "absent"),
            "target": m.get("up_target"),
            "reason": m.get("up_broken_reason"),
        }
        for m in link_members
    ]
    lines: list[str] = []
    for member in link_members:
        stem = member.get("stem", "")
        annotation = _child_annotation(stem, link_up_rows)
        reason = ", ".join(f"[[{w}]]" for w in member.get("linked_with") or [])
        lines.append(f"- [ ] [[{stem}]] {annotation}{LINK_MEMBER_MARKER}{reason}")
    return lines


def _render_extension_section(moc_id: str, extension: dict, trigger_arg: str) -> str:
    """Render the `### MOCxx — Extend [[X]]` section of an around:<MOC> report (ADR-5)."""
    moc_stem = extension.get("moc_stem", "")
    members: list[dict] = extension.get("members") or []
    n = len(members)
    why = (
        f"1 note links with [[{moc_stem}]] but has no up:: to it."
        if n == 1
        else f"{n} notes link with [[{moc_stem}]] but have no up:: to it."
    )
    lines: list[str] = [
        f"### {moc_id} — Extend [[{moc_stem}]]",
        "",
        "- [ ] Accept",
        "",
        f"**Extends:** [[{moc_stem}]]",
        f"**Trigger:** {trigger_arg}",
        "",
        f"#### Missing members ({n})",
        "",
        *_link_member_lines(members),
        "",
        "#### up::-Handling Override",
        "",
        f"- [ ] **Keep existing up::, add [[{moc_stem}]] as `related::`**"
        " (applies to all ticked members)",
        "",
        "#### Why this proposal",
        "",
        why,
    ]
    return "\n".join(lines)


def _render_cluster_section(
    moc_id: str,
    cluster: dict,
    parent_opts: list[dict],
    trigger_arg: str,
    around_seed: str | None = None,
) -> str:
    """Render one `### MOCxx — <Title>` section for the proposal-doc body.

    Args:
        moc_id:       Heading ID, e.g. "MOC01".
        cluster:      Enriched topic_cluster dict from DiscoveryReport.
        parent_opts:  parent_options_per_cluster[cluster_id] list.
        trigger_arg:  The original discovery trigger (for **Trigger:** field).
        around_seed:  Seed stem of an `around:` report; None for every other mode.
    """
    title = (cluster.get("title") or "").strip()
    confidence = cluster.get("confidence", 0.0)
    location = (cluster.get("location") or "Atlas/200 Maps/").rstrip("/") + "/"
    template = (cluster.get("template") or "t_moc_tomo").strip()
    if template.endswith(".md"):
        template = template[:-3]
    topic_keywords = cluster.get("topic_keywords") or []
    candidate_stems = cluster.get("candidate_stems") or []
    existing_up_rows: list[dict] = cluster.get("existing_up") or []

    link_members: list[dict] = cluster.get("link_members") or []
    n_topic = len(candidate_stems)
    n_children = n_topic + len(link_members)
    topics_csv = ", ".join(str(t) for t in topic_keywords) if topic_keywords else title.lower()

    lines: list[str] = [
        f"### {moc_id} — {title}",
        "",
        "- [ ] Accept",
        "",
        f"**Title:** `{title}`",
        f"**Location:** `{location}`",
        f"**Template:** [[{template}]]",
        "",
        f"**Trigger:** {trigger_arg}",
        *([] if around_seed is not None else [f"**Confidence:** {int(round(confidence * 100))}%"]),
        (
            f"**Cluster:** {n_children} Notes — linked around [[{around_seed}]]"
            if around_seed is not None
            else f"**Cluster:** {n_topic} Notes — {topics_csv}"
        ),
        "",
        "#### Parent",
        "",
    ]

    if parent_opts:
        for i, opt in enumerate(parent_opts):
            moc_stem = opt.get("moc_stem", "")
            opt_conf = opt.get("confidence", 0.0)
            marker = "[x]" if i == 0 else "[ ]"
            lines.append(f"- {marker} up:: [[{moc_stem}]] (confidence {opt_conf:.2f})")
        lines.append("- [ ] no parent (top-level MOC)")
    else:
        lines.append("- [x] no parent (top-level MOC)")
    lines.append("")

    lines.append(f"#### Children ({n_children})")
    lines.append("")
    for stem in candidate_stems:
        annotation = _child_annotation(stem, existing_up_rows)
        lines.append(f"- [x] [[{stem}]] {annotation}")
    lines.extend(_link_member_lines(link_members))
    lines.append("")

    lines.append("#### up::-Handling Override")
    lines.append("")
    lines.append(
        f"- [ ] **Keep existing up::, add new MOC as `related::`**"
        f" (applies to all {n_children} children)"
    )
    lines.append("")

    # Why-narrative (ADR-9): template-rendered, no LLM
    lines.append("#### Why this proposal")
    lines.append("")
    # Count children with a valid classification parent (state="valid")
    k_classified = sum(
        1 for r in existing_up_rows if r.get("state") == "valid"
    )
    # Determine parent label from parent_opts (top option)
    parent_label: str | None = None
    if parent_opts:
        top_opt = parent_opts[0]
        label = (top_opt.get("label") or "").strip()
        parent_label = label if label else None

    if around_seed is not None:
        n_links = len(link_members)
        if n_links == 1:
            first = f"1 note links with [[{around_seed}]] and has no dedicated MOC."
        else:
            first = f"{n_links} notes link with [[{around_seed}]] and have no dedicated MOC."
        why = f"{first}\nThis MOC would fill the gap."
    else:
        first = f"{n_topic} notes with topic overlap {topics_csv} have no dedicated MOC."
        if link_members:
            noun = "member" if len(link_members) == 1 else "members"
            first += f" {len(link_members)} more {noun} came through links."
        last = "This MOC would fill the gap."
        if parent_label and k_classified > 0:
            middle = f"{k_classified} of them have up:: to classification {parent_label}."
            why = f"{first}\n{middle} {last}"
        else:
            why = f"{first}\n{last}"
    lines.append(why)

    return "\n".join(lines)


_MOC_PROPOSAL_HOWTO = "\n".join(
    [
        "> **How to use this proposal**",
        "> 1. Review each section below. Untick members that do not",
        f">    belong; tick link members (`{LINK_MEMBER_MARKER.strip()} …`) that do.",
        "> 2. Check the parent, and tick the up::-Handling Override if",
        ">    existing `up::` links should stay.",
        "> 3. Tick **Accept** on every section you want. Sections",
        ">    without Accept are ignored.",
        "> 4. Run `/inbox`. Tomo turns the accepted sections into an",
        ">    instruction set; apply it with Hashi to create or extend",
        ">    the MOC, add the `up::` links and list the members.",
    ]
)


def render_moc_proposal_doc(
    report: dict,
    config,
) -> tuple[str, str]:
    """Render a DiscoveryReport into a MOC proposal-doc (filename, body) pair.

    Implements the `--moc-proposal-mode` producer path (F-43 T3.1, ADR-2/4/9).
    Pure render function — does NOT write to disk. File-write is the caller's
    responsibility (CLI wrapper calls this, then writes the file itself).

    Args:
        report:  DiscoveryReport dict from moc-discovery.py.
        config:  Any object exposing `max_results: int` (duck-typed).

    Returns:
        (filename, body) — `filename` is the deterministic filename string
        (e.g. ``2026-05-07_1430_moc-proposal-shell-and-terminal.md``);
        `body` is the full markdown text.

    Behaviour:
      - Clusters are sorted by `confidence` DESC before rendering.
      - At most `config.max_results` cluster sections are emitted.
      - When more clusters exist, a footer line is appended.
      - The filename slug uses the top-confidence cluster's slug (ADR-2).
      - Frontmatter fields: type, proposal_kind, created, trigger, status,
        tomo_skip_inbox_analysis — all required by AC-3.1.
    """
    max_results: int = getattr(config, "max_results", 5)
    trigger_arg: str = report.get("trigger_arg") or ""
    mode: str = report.get("mode") or "tag"

    around_seed: str | None = (
        (report.get("around") or {}).get("stem") if mode == "around" else None
    )

    clusters: list[dict] = list(report.get("topic_clusters") or [])
    parent_options: dict[str, list[dict]] = report.get("parent_options_per_cluster") or {}

    # Sort clusters by confidence DESC (stable)
    clusters.sort(key=lambda c: c.get("confidence", 0.0), reverse=True)

    # Top-confidence cluster → filename slug (ADR-2)
    top_cluster = clusters[0] if clusters else {}
    top_slug = (
        top_cluster.get("slug")
        or slugify(top_cluster.get("title") or "moc")
        or "moc"
    )

    # Timestamp — matches the canonical Tomo artifact pattern used by
    # suggestions, instructions, suggestions-fan: <YYYY-MM-DD>_<HHMM>_<role>.md
    now_str = time.strftime("%Y-%m-%d %H:%M", time.localtime())
    date_str = time.strftime("%Y-%m-%d", time.localtime())
    hhmm_str = time.strftime("%H%M", time.localtime())
    extension: dict | None = report.get("extension") if mode == "around" else None
    if extension:
        top_slug = slugify(f"extend {extension.get('moc_stem', '')}") or "moc"
    filename = f"{date_str}_{hhmm_str}_moc-proposal-{top_slug}.md"

    # Frontmatter
    trigger_field = f"{mode}:{trigger_arg}" if trigger_arg else mode
    # F-47 T2.4: build tomo: block (doc_type=moc-proposal, state=pending-accept)
    run_id: str = report.get("run_id") or ""
    tomo_block = build_tomo_block(
        doc_type="moc-proposal",
        state="pending-accept",
        run_id=run_id,
    )
    tomo_yaml = yaml.dump(
        {"tomo": tomo_block},
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).rstrip("\n")
    frontmatter_lines = [
        "---",
        "type: tomo-proposal",
        f"cssclasses: [{TOMO_DOC_CSSCLASS}]",
        "proposal_kind: moc-extension" if extension else "proposal_kind: moc",
        f"created: {now_str}",
        f"trigger: {trigger_field}",
        "status: pending",
        "tomo_skip_inbox_analysis: true",
    ] + tomo_yaml.splitlines() + ["---"]

    # ADR-12: check-moc-uplinks reports carry no clusters — just the MOC orphan
    # audit. Title + orphan-section heading adapt so the doc reads as an audit.
    check_mode: bool = mode == "check-moc-uplinks"

    # Body
    body_lines: list[str] = [
        "",
        "# MOC Uplink Check" if check_mode else "# MOC Proposal",
        "",
    ]
    if not check_mode:
        body_lines.extend([_MOC_PROPOSAL_HOWTO, ""])

    if extension:
        body_lines.append(_render_extension_section("MOC01", extension, trigger_field))
        body_lines.append("")

    rendered = clusters[:max_results]
    overflow = len(clusters) - len(rendered)

    for i, cluster in enumerate(rendered, start=1):
        moc_id = f"MOC{i:02d}"
        cluster_id = cluster.get("cluster_id") or moc_id
        opts = parent_options.get(cluster_id) or parent_options.get(moc_id) or []
        section = _render_cluster_section(
            moc_id, cluster, opts, trigger_field, around_seed=around_seed
        )
        body_lines.append(section)
        body_lines.append("")

    if overflow > 0:
        body_lines.append("---")
        body_lines.append(f"*{overflow} additional cluster(s) found*")
        body_lines.append("")

    # Case-(a) orphan link-or-create section (spec 021 T2.4). Rendered AFTER the
    # cluster sections; absent entirely when there are no orphan suggestions.
    # ADR-12: orphan_overflow drives a footer when the list was capped; check_mode
    # relabels the section as a MOC-uplink audit.
    orphan_suggestions: list[dict] = report.get("orphan_suggestions") or []
    orphan_overflow: int = report.get("orphan_overflow") or 0
    if orphan_suggestions:
        body_lines.append(
            _render_orphan_section(
                orphan_suggestions, overflow=orphan_overflow, check_mode=check_mode
            )
        )
        body_lines.append("")

    full_body = "\n".join(frontmatter_lines) + "\n" + "\n".join(body_lines)

    return filename, full_body


def _render_orphan_section(
    orphan_suggestions: list[dict], *, overflow: int = 0, check_mode: bool = False
) -> str:
    """Render the case-(a) orphan link-or-create section (spec 021 T2.4, OQ-6).

    Per orphan (a cache entry with no parent — note OR moc), emit either:
      - link_existing → up to top-N selectable `up:: [[MOC]] (score …)` options;
      - create_new    → the reason line + a note that `/inbox` turns the accepted
        proposal into an instruction that stamps the reason into the note(s).

    `overflow` (ADR-12): when > 0, the orphan list was capped at
    orphan_display_cap; a footer states how many more were omitted and to re-run
    scoped. `check_mode` (ADR-12) relabels the heading as a MOC-uplink audit.

    `/moc-propose` writes NO vault note (CON-3) — this is proposal-doc markup
    only; the `up:`/note write happens later via the instruction set `/inbox`
    renders from the accepted proposal (then applied via Hashi/manually).
    """
    if check_mode:
        heading = "## MOC Uplink Check"
        intro = "*MOCs with no parent `up::`. Pick a link target or accept a new MOC.*"
    else:
        heading = "## Orphan Notes & MOCs"
        intro = "*Notes and MOCs with no parent. Pick a link target or accept a new MOC.*"
    lines: list[str] = [heading, "", intro, ""]

    for i, orphan in enumerate(orphan_suggestions, start=1):
        orphan_id = f"O{i:02d}"
        stem = (orphan.get("stem") or "").strip()
        kind = (orphan.get("kind") or "note").strip()
        mode = orphan.get("mode") or "create_new"

        lines.append(f"### {orphan_id} — [[{stem}]] ({kind})")
        lines.append("")

        if mode == "link_existing":
            lines.append("- [ ] Link to an existing MOC")
            lines.append("")
            candidates = orphan.get("candidates") or []
            for j, cand in enumerate(candidates):
                target = (cand.get("target_moc") or "").strip()
                # `or 0.0` (not get's default) so an explicitly-None score — the
                # key present but null — collapses to 0.0 before f-string format,
                # which would otherwise raise TypeError on None.{:.2f}.
                score = cand.get("score") or 0.0
                marker = "[x]" if j == 0 else "[ ]"
                lines.append(f"- {marker} up:: [[{target}]] (score {score:.2f})")
            lines.append("- [ ] no parent (leave as-is)")
        else:  # create_new
            lines.append("- [ ] Create a new MOC for this orphan")
            lines.append("")
            reason = (orphan.get("reason") or "").strip()
            lines.append(f"**Reason:** {reason}")
            lines.append("")
            lines.append(
                "*On accept, running `/inbox` turns this into an instruction that "
                f"stamps the reason into the {kind} and creates the new MOC. "
                "`/moc-propose` writes nothing.*"
            )
        lines.append("")

    if overflow > 0:
        lines.append("---")
        lines.append(
            f"*{overflow} more orphan(s) not shown — re-run with a scoped query "
            "(`folder:`/`tag:`/`class:`) to narrow the set.*"
        )
        lines.append("")

    return "\n".join(lines).rstrip("\n")


def load_asset_folder(shared_ctx_path: Path) -> str:
    """Read the configured attachment-filing destination from shared-ctx.json.

    Fail-open: a missing/unreadable file or an
    absent/blank key falls back to the canonical default rather than raising.
    """
    if not shared_ctx_path or not shared_ctx_path.exists():
        return DEFAULT_ASSET_FOLDER
    try:
        ctx = json.loads(shared_ctx_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return DEFAULT_ASSET_FOLDER
    folder = ctx.get("asset_folder")
    return folder.strip() if isinstance(folder, str) and folder.strip() else DEFAULT_ASSET_FOLDER


def load_resolved_attachments(path: "Path | None") -> dict:
    """Read the deterministic attachment-resolution map, keyed by source path.

    Fail-open: a missing file, an unreadable/malformed file, or a file whose
    top level isn't a JSON object all yield {} rather than raising, so every
    item is merged against an empty map and gets attachments: [] and
    unresolved_embeds: [] — the run continues either way (matches
    load_asset_folder).

    But the two failure shapes are NOT equally silent. A missing file is the
    normal state (no producer has run yet, or this run has no attachments)
    and prints nothing. A file that EXISTS but is unreadable or malformed is
    a real problem masquerading as "no attachments" — indistinguishable
    downstream without a loud stderr WARNING naming the path, since a
    silent fallback here means the feature does nothing and looks fine.
    """
    if not path or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(
            f"[suggestions-reducer] WARNING: {path} exists but could not be "
            f"read as JSON ({exc}) — every item's attachments/unresolved_embeds "
            f"will be empty this run, not because there are none",
            file=sys.stderr,
        )
        return {}
    if not isinstance(data, dict):
        print(
            f"[suggestions-reducer] WARNING: {path} is not a JSON object "
            f"(got {type(data).__name__}) — every item's attachments/"
            f"unresolved_embeds will be empty this run, not because there are none",
            file=sys.stderr,
        )
        return {}
    return data


def merge_resolved_attachments(result: dict, resolved: "dict | None") -> dict:
    """Merge the deterministic attachment-resolution map onto one item-result.

    Looked up by the item's own `path` (vault-relative, e.g.
    "100 Inbox/note.md"). The analyst never produces `attachments` or
    `unresolved_embeds` (ADR-2 keeps embed extraction out of the analyst) —
    if either is somehow already present on an action, the resolved map's
    value overrides it rather than merging, since the map is the
    deterministic source and the analyst was never supposed to emit these.
    An item absent from the map, or an empty/None map, yields [] for both.

    Applies to every create_atomic_note action on the result: N atomics from
    one source (F-41) share the same source-level attachment list, since the
    embeds live in the one shared source body. Mutates and returns `result`.
    """
    entry = (resolved or {}).get(result.get("path")) or {}
    attachments = entry.get("attachments") or []
    unresolved_embeds = entry.get("unresolved_embeds") or []
    for action in result.get("actions", []):
        if action.get("kind") != "create_atomic_note":
            continue
        if action.get("attachments") or action.get("unresolved_embeds"):
            print(
                f"[suggestions-reducer] WARNING: {result.get('stem')} action "
                f"already carried attachments/unresolved_embeds from the "
                f"analyst — overriding with the resolved map (deterministic "
                f"source wins)",
                file=sys.stderr,
            )
        action["attachments"] = attachments
        action["unresolved_embeds"] = unresolved_embeds
    return result


def render_attachments_preamble(sections: list[dict], asset_folder: str) -> str:
    """One run-level note on where resolved attachments will be filed.

    Rendered once for the whole document, never per item, and only when at
    least one create_atomic_note item carries attachments — a run with none
    produces an empty string so the document looks exactly as it did before
    this field existed.
    """
    has_attachments = any(
        (action.get("item") or {}).get("attachments")
        for section in sections
        for action in section.get("actions", [])
        if action.get("kind") == "create_atomic_note"
    )
    if not has_attachments:
        return ""
    return f"Attachments will be filed to `{asset_folder}`."


# ── Main ─────────────────────────────────────────────────────────────────────

# ── spec 024 T4.2: tag-handler group guards (FR-11 target, FR-12 marker) ──────
# Mirrors tracker_proposals.annotate_daily_notes: one Kado read per unique target_path,
# fail-open. The guard is the gate — a non-"ok" group renders WITHOUT an Approve
# box, so suggestion-parser never extracts its id and Pass-2 emits no instruction.


def _marker_present(body: str, marker: str) -> bool:
    """True when `marker` appears as a heading line in the note body.

    Matches the marker against each body line after normalising both to a
    leading `#`-run + single space + text form, so "## Captures" in config
    matches a "##  Captures" or "## Captures " heading in the note. A non-
    heading marker (no leading `#`) falls back to an exact stripped-line match.
    """
    target = (marker or "").strip()
    if not target:
        return False

    def _norm_heading(line: str) -> str:
        s = line.strip()
        hashes = len(s) - len(s.lstrip("#"))
        if hashes == 0:
            return s  # not a heading — compare verbatim
        return "#" * hashes + " " + s[hashes:].strip()

    norm_target = _norm_heading(target)
    for line in body.splitlines():
        if _norm_heading(line) == norm_target:
            return True
    return False


def annotate_tag_handler_group_guards(
    groups: list[dict],
    client,
) -> dict[str, int]:
    """Set group["guard"] to "ok" | "target_missing" | "marker_missing" |
    "marker_ambiguous" | "target_unresolved" per FR-11 / FR-12 / spec 036 F4 / spec 051 T3.5.

    For each group with a non-null target_path, one deduplicated Kado read of the
    target note:
      - note not found              → guard="target_missing"  (FR-11)
      - note found, marker absent    → guard="marker_missing"  (FR-12)
      - marker heading Hashi does not see (fenced, frontmatter only)
                                     → guard="marker_missing"
      - marker heading twice         → guard="marker_ambiguous" (Hashi fails the anchor)
      - note found, marker present   → guard="ok"
    Fail-open: a None client (offline/test), any non-not-found error, OR an
    empty/anomalous read response (e.g. read_note returns {} without raising)
    keeps guard="ok" — never block a group when marker presence can't actually
    be determined.

    A group whose target_path is already null gets guard="target_unresolved"
    (spec 036 F4) — set in a pass BEFORE the `client is None` early return
    below, and unconditionally of whether `client` exists. This is deliberately
    NOT part of the fail-open behaviour above: a null target_path is local data
    already present on the group, not something a Kado read would determine, so
    there is nothing indeterminate to fail open about. Leaving this inside the
    Kado-dependent loop (guarded by the `client is None` return) would mean an
    offline / `--no-kado` run never sets the guard at all, and the group would
    render pre-approved exactly like the defect this fix closes — see
    docs/tomo/scripts/suggestions-reducer.md for the full rationale.

    Returns a {guard_value: count} tally for logging.
    """
    tally = {"ok": 0, "target_missing": 0, "marker_missing": 0, "marker_ambiguous": 0,
             "target_unresolved": 0}

    # Null-target annotation runs independently of `client` — see docstring above.
    for group in groups:
        if not group.get("target_path"):
            group["guard"] = "target_unresolved"
            tally["target_unresolved"] += 1

    if client is None:
        return tally
    # Cache the guard outcome per (target_path, marker) so two groups sharing a
    # target are read once. marker is part of the key because two handlers can
    # target the same note under different markers.
    cache: dict[tuple[str, str], str] = {}
    for group in groups:
        target_path = group.get("target_path")
        if not target_path:
            continue  # null target — already annotated target_unresolved above
        marker = group.get("marker") or ""
        key = (target_path, marker)
        if key not in cache:
            # Kado note read is .md-only; an extensionless path returns
            # VALIDATION_ERROR (not NOT_FOUND) which the fail-open branch would
            # swallow. Normalise to .md first (mirrors annotate_daily_notes).
            read_path = target_path if target_path.endswith(".md") else f"{target_path}.md"
            guard = "ok"  # fail-open default
            try:
                note = client.read_note(read_path)
                content = note.get("content", "") if isinstance(note, dict) else ""
                # Fail-open on an empty/anomalous response ({} or no content):
                # read_note can return {} without raising on a transport glitch.
                # With no body we cannot determine marker presence, so do NOT run
                # the marker check (it would false-negative to marker_missing and
                # block the group). Leave guard="ok" — Hashi handles a genuinely
                # unresolvable anchor gracefully downstream.
                if content:
                    body = body_after_frontmatter(content)
                    count = hashi_anchor.occurrences(content, _marker_to_anchor_value(marker))
                    if not _marker_present(body, marker) or count == 0:
                        guard = "marker_missing"
                    elif count > 1:
                        guard = "marker_ambiguous"
            except KadoNotFoundError:
                guard = "target_missing"
            except Exception:  # noqa: BLE001 — transient/other error: stay "ok"
                guard = "ok"
            cache[key] = guard
        result = cache[key]
        group["guard"] = result
        tally[result] = tally.get(result, 0) + 1
    return tally


def filter_stale_tag_handler_groups(groups: list[dict], client) -> tuple[list[dict], int]:
    """Drop groups whose `source_paths` are ALL missing — unappliable stale groups.

    A tag-handler group consolidates inbox source notes into a target. Groups are
    per-run staging that carries no run_id, so a group whose sources were consumed
    by an earlier run (and whose staging was never cleared) leaks into the next
    suggestions doc even though there is nothing left to consolidate. If EVERY
    source is gone, the group is stale — drop it so it never renders.

    Fail-open: a None client (offline/`--no-kado`/test) keeps every group; a source
    is treated as missing ONLY on a definitive NOT_FOUND (`path_exists` → False).
    Any other error (transient/anomalous) counts the source as present, so a Kado
    hiccup never drops a live group. A group that declares no sources is kept.
    Returns (kept_groups, dropped_count); dropped groups are logged to stderr.
    """
    if client is None:
        return groups, 0
    kept: list[dict] = []
    dropped = 0
    exist_cache: dict[str, bool] = {}
    for group in groups:
        sources = group.get("source_paths") or []
        if not sources:
            kept.append(group)
            continue
        any_present = False
        for sp in sources:
            if sp not in exist_cache:
                read_path = sp if sp.endswith(".md") else f"{sp}.md"
                try:
                    exist_cache[sp] = client.path_exists(read_path)
                except Exception:  # noqa: BLE001 — transient/other: count as present
                    exist_cache[sp] = True
            if exist_cache[sp]:
                any_present = True
                break
        if any_present:
            kept.append(group)
        else:
            dropped += 1
            print(
                f"[reducer] dropped stale tag-handler group — all sources missing: "
                f"{sources}",
                file=sys.stderr,
            )
    return kept, dropped


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Reduce per-item result JSONs into a single suggestions-doc JSON."
    )
    # ── MOC-proposal mode (F-43 T3.1) — mutually exclusive with inbox mode ──
    p.add_argument(
        "--moc-proposal-mode",
        action="store_true",
        help="Render a DiscoveryReport (from moc-discovery.py) into a proposal-doc. "
             "Requires --input; ignores --state/--items-dir/--run-id/--profile/--output.",
    )
    p.add_argument(
        "--input",
        default=None,
        help="Path to DiscoveryReport JSON (required when --moc-proposal-mode is set).",
    )
    p.add_argument(
        "--output-dir",
        default=None,
        # T3.1 extension: required for T3.2 agent integration — agent tells the
        # script where the inbox is; not part of the core spec flags but
        # operationally unavoidable.
        help="Directory to write the proposal-doc (required when --moc-proposal-mode is set).",
    )
    p.add_argument(
        "--config",
        default="config/vault-config.yaml",
        help="vault-config.yaml supplying tomo.moc_proposal.max_results "
             "(--moc-proposal-mode only; default: config/vault-config.yaml).",
    )
    # ── Inbox mode (existing) ─────────────────────────────────────────────────
    # Instance-correct cwd-relative defaults (instance runtime cwd = instance root).
    # Host/test runs override. --output is dual-use (moc-proposal-mode wants a dir)
    # so it stays explicit.
    p.add_argument("--state", default="tomo-tmp/inbox-state.jsonl")
    p.add_argument("--items-dir", default="tomo-tmp/items")
    p.add_argument("--run-id")
    p.add_argument("--profile")
    p.add_argument("--output")
    p.add_argument("--shared-ctx", default="tomo-tmp/shared-ctx.json",
                   help="Path to shared-ctx.json (asset folder and tracker syntax/section)")
    p.add_argument("--resolved-attachments", default="tomo-tmp/resolved-attachments.json",
                   help="Path to resolved-attachments.json (inbox-triage's per-item "
                        "attachment/unresolved-embed resolution, keyed by source path)")
    p.add_argument("--routing-plan", default=None,
                   help="routing-plan.json carrying inbox-triage's metrics for this "
                        "run (spec 034 T6.1). Default: routing-plan.json beside "
                        "--output, which is where both skills put the two artefacts.")
    p.add_argument("--cost-history", default=DEFAULT_HISTORY_PATH,
                   help=f"Cost-history JSONL to append this run's entry to "
                        f"(default: {DEFAULT_HISTORY_PATH}; cwd-relative, correct "
                        f"for the instance runtime).")
    p.add_argument("--threshold", type=int, default=1,
                   help="Minimum cluster size to emit a Proposed MOC section (default 1 — "
                        "every needs_new_moc surfaces; cluster size shown in heading)")
    p.add_argument("--fan-resolve", action="store_true",
                   help="XDD 012 fan-resolve mode: include ONLY items whose result.json has "
                        "force_atomic=true; skip daily_notes_updates, proposed_mocs, and "
                        "needs_attention; emit doc_variant='fan-resolve' for the renderer.")
    p.add_argument("--no-kado", action="store_true",
                   help="Skip the live Kado read of the daily notes (I38, spec 052). "
                        "Offline/test mode: all daily notes are assumed to exist, "
                        "and current tracker values are shown as unknown.")
    p.add_argument(
        "--tag-handler-groups-dir",
        default="tomo-tmp/tag-handler-groups",
        help="Directory containing tag-handler group-result JSONs (spec 024 T3.3). "
             "Default: cwd-relative tomo-tmp/tag-handler-groups (instance runtime). "
             "When absent or empty the suggestions doc is unchanged — additive safety.",
    )
    return p


def _load_moc_proposal_config(config_path: Path):
    """MocProposalConfig from vault-config via shared-ctx-builder's loader."""
    _name = "shared_ctx_builder"
    if _name not in sys.modules:
        _spec = _ilu.spec_from_file_location(
            _name, str(Path(__file__).resolve().parent / "shared-ctx-builder.py")
        )
        _mod = _ilu.module_from_spec(_spec)
        sys.modules[_name] = _mod
        _spec.loader.exec_module(_mod)
    return sys.modules[_name].load_moc_proposal_config(config_path)


def _main_moc_proposal(args: argparse.Namespace) -> int:
    """Handle --moc-proposal-mode: read DiscoveryReport, render proposal-doc, write to disk."""
    if not args.input:
        print(
            "suggestions-reducer: --moc-proposal-mode requires --input <discovery-report.json>",
            file=sys.stderr,
        )
        return 1
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"suggestions-reducer: input not found: {input_path}", file=sys.stderr)
        return 1

    try:
        report = json.loads(input_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"suggestions-reducer: failed to read input: {exc}", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir) if args.output_dir else Path(".")

    cfg = _load_moc_proposal_config(Path(args.config))

    filename, body = render_moc_proposal_doc(report, cfg)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / filename
    out_path.write_text(body, encoding="utf-8")
    print(f"suggestions-reducer: moc-proposal written to {out_path}", file=sys.stderr)
    # Print just the resolved path to stdout so the agent can capture it
    print(str(out_path))
    return 0


def main() -> int:
    args = build_arg_parser().parse_args()

    # F-43 T3.1: --moc-proposal-mode is mutually exclusive with the inbox flow.
    if args.moc_proposal_mode:
        return _main_moc_proposal(args)

    # Validate required inbox-mode args
    for flag in ("state", "items_dir", "run_id", "profile", "output"):
        if getattr(args, flag, None) is None:
            print(
                f"suggestions-reducer: --{flag.replace('_', '-')} is required in inbox mode",
                file=sys.stderr,
            )
            return 1
    state_path = Path(args.state)
    items_dir = Path(args.items_dir)
    out_path = Path(args.output)
    asset_folder = load_asset_folder(Path(args.shared_ctx))
    resolved_attachments = load_resolved_attachments(Path(args.resolved_attachments))

    # spec 028 T2.3: resolve the active profile's vault conventions once. The
    # MOC suffix drives title enrichment; the full block is written into the
    # output doc so suggestion-parser can read markers from it.
    _profiles_dir = Path(__file__).resolve().parent.parent / "profiles"
    conventions = resolve_conventions(
        profile_override=args.profile, profiles_dir=_profiles_dir
    )
    moc_suffix = conventions.moc_suffix

    # spec 034 T2.3: the replay joins on item_key (the vault-relative path), so
    # two inbox items sharing a filename keep their own status. `stem` rides
    # along purely as the display text for each (ADR-2).
    # Hardening: last_state_per_item_key() fails open on a corrupt line (bad
    # JSON, or no item_key) — it used to drop the line with no trace at all.
    # skip_report makes that audible without turning the skip into an abort.
    state_skip_report: dict[str, int] = {}
    state = last_state_per_item_key(state_path, skip_report=state_skip_report)
    state_lines_skipped = sum(state_skip_report.values())
    if state_lines_skipped:
        print(
            f"suggestions-reducer: {state_lines_skipped} line(s) of {state_path} "
            f"skipped during replay (malformed_json="
            f"{state_skip_report.get('malformed_json', 0)}, missing_item_key="
            f"{state_skip_report.get('missing_item_key', 0)}) — run continued "
            f"past the corrupt line(s)",
            file=sys.stderr,
        )
    # #116: inbox-state.jsonl is append-only and never truncated between runs,
    # so scope the work-list to THIS run's entries. Without the run_id filter a
    # new run re-reads every done/failed item the file ever accumulated and
    # re-emits stale proposals for source notes that no longer exist.
    def _work_list(status: str) -> list[tuple[str, str, dict]]:
        """(stem, item_key, entry) triples for this run, in stem display order."""
        return sorted(
            (
                (display_stem(e, k), k, e)
                for k, e in state.items()
                if e.get("status") == status and e.get("run_id") == args.run_id
            ),
            key=lambda t: (t[0], t[1]),
        )

    done_items = _work_list("done")
    failed_entries = _work_list("failed")

    # XDD 012 fan-resolve mode: filter the work list to items whose result file
    # carries force_atomic=true. This keeps the resolve doc focused on the
    # FAN-triggered atomic proposals only, regardless of what else the
    # state-file contains.
    if args.fan_resolve:
        def _has_force_atomic(item_key: str) -> bool:
            rp = items_dir / item_key_to_filename(item_key)
            if not rp.exists():
                # Distinguish "not force-atomic" (the ordinary filter outcome)
                # from "the analyst's result is gone" (an item vanishing).
                print(
                    f"suggestions-reducer: result file missing for "
                    f"item_key={item_key} at {rp} — item dropped from the "
                    f"fan-resolve work list",
                    file=sys.stderr,
                )
                return False
            try:
                return bool(json.loads(rp.read_text(encoding="utf-8")).get("force_atomic"))
            except (json.JSONDecodeError, OSError):
                return False
        done_items = [t for t in done_items if _has_force_atomic(t[1])]
        failed_entries = []  # resolve doc does not surface other failures

    # spec 034 T5.1: computed AFTER the fan-resolve filter, so the collision set
    # is the items this document sets out to render. `source_links` is display
    # text (ADR-2) — `stem` and `item_key` below are untouched by it.
    # Caveat, cosmetic and untested: the per-item unreadable-result filter runs
    # later, so an item dropped there still counts toward the tally. Its
    # surviving namesake then gets a qualified link with no visible collision
    # beside it. The link still resolves to exactly one note, so this is noise,
    # not a wrong target — but do not read the line above as a guarantee that
    # the set equals what finally renders.
    source_links = source_link_targets(done_items)

    sections: list[dict] = []
    # F-43 T1.5: clustering moved to `lib.topic_clusters.build_topic_clusters`.
    # We now collect a flat list of candidates while looping over actions and
    # let the helper handle normalisation + threshold + parent-vote + tag-fold.
    cluster_candidates: list[ClusterCandidate] = []
    # section_id -> suggested_title (for note_titles in proposed_mocs)
    section_titles: dict[str, str] = {}
    # daily_note_stem -> {trackers, log_entries, log_links}
    daily_groups: dict[str, dict] = {}
    # daily_note_stem -> daily_note_path (I38: for the Kado existence check;
    # kept off the entry dict because the output schema is additionalProperties:false)
    daily_path_by_stem: dict[str, str] = {}
    # stem -> [(daily_note_stem, time, reason)] for Material für mirror
    stem_log_links: dict[str, list[dict]] = {}
    # item_keys whose content is fully captured in daily note(s) — source can
    # be deleted. Keyed on item_key, not stem: two namesakes are two deletions.
    daily_only_keys: set[str] = set()
    # F-41 T1: global flat counter for suggestion_ids (S01, S02, …); increments
    # for every rendered create_atomic_note across all sources.  Daily-only items
    # (0 atomics) do NOT increment this counter.
    suggestion_counter: int = 0
    # title -> flat suggestion_id; populated as atomics are rendered so that
    # log_link.source_section can reference the correct suggestion_id.
    title_to_suggestion_id: dict[str, str] = {}
    # #71: count structural-heading tier-1 anchors demoted to tier-2 this run
    # (metadata-only telemetry — a count, never note content).
    structural_demotions: int = 0
    # spec 040 ADR-6: proposals for a MOC that already exists, turned into
    # unticked candidates (metadata-only telemetry — a count).
    eligible_mocs = load_eligible_mocs(args.shared_ctx, moc_suffix)
    duplicate_conversions: int = 0
    # #200: classification MOCs are MOC-only, never a note candidate.
    classification_paths = load_classification_paths(args.shared_ctx)
    classification_drops: int = 0

    # spec 034 T2.3: items whose analyst result cannot be read. The loop used to
    # `continue` in silence, so a `done` item simply vanished from the run with
    # nothing to show for it. These are surfaced on stderr AND in the document's
    # needs-attention block.
    unreadable_results: list[tuple[str, str, str]] = []

    # spec 034 T5.2: loading is its own pass so the destination-clash check
    # below sees every item's surviving actions before any of them renders. The
    # section index still counts over `done_items`, so an unreadable item leaves
    # the same gap in the SNN sequence it always did.
    prepared: list[tuple[int, str, str, list[dict]]] = []
    for idx, (stem, item_key, _entry) in enumerate(done_items, start=1):
        result_path = items_dir / item_key_to_filename(item_key)
        if not result_path.exists():
            reason = f"result file missing at {result_path.name}"
            print(
                f"suggestions-reducer: {reason} for item_key={item_key} "
                f"(stem={stem}) — item reported, not skipped",
                file=sys.stderr,
            )
            unreadable_results.append((stem, item_key, reason))
            continue
        try:
            result = json.loads(result_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            reason = f"result file is not valid JSON ({exc.msg} at line {exc.lineno})"
            print(
                f"suggestions-reducer: {reason} for item_key={item_key} "
                f"(stem={stem}) — item reported, not skipped",
                file=sys.stderr,
            )
            unreadable_results.append((stem, item_key, reason))
            continue
        result["actions"] = on_one_line(result.get("actions") or [])
        result = merge_resolved_attachments(result, resolved_attachments)

        item_actions = result.get("actions", [])
        # #88: the item-level force_atomic flag (set by the FAN / force-atomic
        # flow, e.g. fan-resolve) authoritatively overrides sub-worthiness.
        # Propagate it onto each create_atomic_note action so _enforce_coexistence
        # treats it as a survivor — the flag can live on the item, not the action.
        if result.get("force_atomic"):
            for _a in item_actions:
                if _a.get("kind") == "create_atomic_note":
                    _a["force_atomic"] = True
        prepared.append((idx, stem, item_key, _enforce_coexistence(item_actions)))

    # I38: the Kado client, opened once for every Pass-1 vault check below —
    # the daily-note existence probe, the tag-handler guards, and the T5.2
    # destination clash. On by default; --no-kado disables. Fail-open — no
    # Kado config / unreachable → the checks degrade, the run does not.
    kado_client = None
    if not args.no_kado and not args.fan_resolve:
        try:
            kado_client = KadoClient()
        except Exception:  # noqa: BLE001 — no Kado config → fail-open
            kado_client = None

    # spec 034 T5.2: the destination folder is flat, so two notes named Dresden
    # cannot both live in it. Rename the later claimant before the user reads
    # the document; T5.3 is the binding guard (ADR-4), this is the proposal
    # that keeps the common case from ever reaching it.
    # One listing per distinct destination folder, not one probe per
    # destination: a folded comparison needs the folder's real filenames, and
    # an existence probe would only answer the question Kado's own case
    # semantics decide — which CON-7 forbids this spec from measuring.
    # spec 037 T1.1: the same cache also answers an attachment lookup — see
    # lib/vault_folder_lookup.py, and docs/tomo/scripts/lib/vault_folder_lookup.md
    # for why it caches the raw listing rather than a caller-derived map.
    _vault_folder_lookup = VaultFolderLookup(kado_client) if kado_client else None

    clash_claims: list[tuple[str, str, str]] = []
    claim_actions: dict[str, dict] = {}
    for _idx, stem, item_key, actions in prepared:
        for pos, action in enumerate(actions):
            # A suppressed atomic stays in the inbox and Pass 2 emits no move
            # for it, so it claims no destination.
            if action.get("kind") != "create_atomic_note" or action.get("suppressed"):
                continue
            claim_id = f"{item_key}#{pos}"
            claim_actions[claim_id] = action
            clash_claims.append((
                claim_id,
                action.get("location") or "",
                (action.get("suggested_title") or "").strip() or stem,
            ))
    for claim_id, (adjusted_title, reason) in resolve_destination_clashes(
        clash_claims, _vault_folder_lookup.notes if _vault_folder_lookup else None
    ).items():
        claim_actions[claim_id]["suggested_title"] = adjusted_title
        claim_actions[claim_id]["clash_reason"] = reason

    # spec 037 T1.2: the same "is the destination already occupied" question,
    # asked of attachments instead of notes, through the same folder cache.
    # T1.3: `getattr(..., None)` rather than a bare attribute access — a test
    # double (or any future kado_client shape) that does not implement
    # `read_file_bytes` must degrade to "no reader" (same_file: null), not
    # crash the run; the real KadoClient always has this method.
    # T1.4: a destination held by a FOLDER is a conflict too — Scenario 7.
    attachment_conflicts = detect_attachment_conflicts(
        [(item_key, actions) for _idx, _stem, item_key, actions in prepared],
        asset_folder,
        _vault_folder_lookup.assets if _vault_folder_lookup else None,
        getattr(kado_client, "read_file_bytes", None) if kado_client else None,
        _vault_folder_lookup.occupied_by_folder if _vault_folder_lookup else None,
    )
    # spec 037 T2.2: pre-rendered here, alongside detection, so the doc-build
    # block below only has to gate its inclusion — same split as
    # rendered_tag_handler_updates_md/rendered_daily_updates_md.
    rendered_attachment_conflicts_md = render_attachment_conflicts_block(
        attachment_conflicts, asset_folder, source_links
    )

    for idx, stem, item_key, actions in prepared:
        section_id = f"S{idx:02d}"
        source_link = resolve_source_link(source_links, item_key, stem)
        rendered_actions: list[dict] = []
        had_update_daily = False
        # F-41: index atomics within this source so each gets a distinct
        # cluster/title key (see _atomic_id). 0th keeps the bare section_id.
        atomic_idx = 0
        # F-41 T1 W1: pre-pass — assign flat suggestion_ids to all
        # create_atomic_note actions before the main loop processes
        # update_daily.  This makes log_link.source_section resolution
        # order-independent: title_to_suggestion_id is fully populated
        # regardless of whether update_daily appears before or after the
        # atomics in actions[].
        source_heading = heading_of(suggestion_counter + 1, actions)
        _pre_counter = suggestion_counter
        for _pre_action in actions:
            if _pre_action.get("kind") == "create_atomic_note":
                _pre_counter += 1
                _pre_title = (
                    (_pre_action.get("suggested_title") or "").strip()
                    or stem
                )
                title_to_suggestion_id[_pre_title] = f"S{_pre_counter:02d}"
        for action in actions:
            kind = action.get("kind")
            # W1/W2 (F-55): create_atomic_note and create_moc need the
            # profile-resolved moc_suffix, so they are dispatched explicitly.
            # Every other kind flows through the uniform
            # (action, stem, source_link) RENDERERS map; unknown kinds are
            # skipped.
            if kind == "create_atomic_note":
                if action.get("suppressed"):
                    # #88: sub-0.5 atomic — render a light "kept in inbox" block
                    # instead of the full atomic-note proposal.
                    rendered = render_suppressed_atomic(action, stem, source_link)
                else:
                    # #200: drop classification candidates first, so the
                    # mutator, the demotion, render and persist see one list.
                    classification_drops += drop_classification_candidates(
                        action, classification_paths
                    )
                    # spec 040 ADR-6: a proposed MOC that already exists becomes
                    # an unticked candidate BEFORE render, persist and cluster
                    # collection, so all three see the same action.
                    duplicate_conversions += convert_duplicate_proposal(
                        action, eligible_mocs, moc_suffix
                    )
                    # #71 gate backstop: demote structural-heading tier-1 anchors
                    # in place BEFORE render + persist (both read candidate_mocs).
                    structural_demotions += demote_structural_anchors(action, stem)
                    rendered = render_create_atomic_note(
                        action, stem, moc_suffix, source_link
                    )
            elif kind == "create_moc":
                rendered = render_create_moc(action, stem, moc_suffix, source_link)
            elif kind == "update_daily":
                # Do NOT render the per-item `**Daily update:**` /
                # `**Decision (daily update):**` block — the aggregated
                # ## Daily Notes Updates block at the top already captures
                # every tracker / log_entry / log_link for the user to
                # accept in one place. Per-item duplication was the
                # 2026-04-22 UX ask ("unten sollte nicht nochmal alles
                # bzgl. der daily note auftauchen").
                had_update_daily = True
                rendered = None
                # Collect daily_notes_updates entries
                daily_stem = _daily_note_stem(action.get("daily_note_path", "") or action.get("date", ""))
                if daily_stem:
                    if daily_stem not in daily_groups:
                        # One entry per daily_stem (a date is unique per run), and
                        # every tracker/log_entry/log_link below is APPENDED, never
                        # reordered or dropped. suggestions-render.py's
                        # _join_daily_source_item_keys (spec 035 F9) depends on both
                        # of those: it joins this list POSITIONALLY against
                        # render_daily_notes_updates_block's rendering of it — a
                        # reorder, a dedup, or a suppression skip here would
                        # silently mis-pair an entry with the wrong source_item_key.
                        # annotate_daily_notes may take a tracker out afterwards: it
                        # does so in this list, before the block is rendered from it.
                        daily_groups[daily_stem] = {
                            "daily_note_stem": daily_stem,
                            "exists": True,
                            "trackers": [],
                            "log_entries": [],
                            "log_links": [],
                        }
                    dpath = action.get("daily_note_path")
                    if dpath and daily_stem not in daily_path_by_stem:
                        daily_path_by_stem[daily_stem] = dpath
                    for u in action.get("updates") or []:
                        ukind = u.get("kind")
                        if ukind == "tracker":
                            daily_groups[daily_stem]["trackers"].append({
                                "field": u.get("field", ""),
                                "value": u.get("value"),
                                "reason": u.get("reason", ""),
                                "source_stem": stem,
                                "source_item_key": item_key,
                                "source_section": source_heading,
                            })
                        elif ukind == "log_entry":
                            daily_groups[daily_stem]["log_entries"].append({
                                "time": u.get("time"),
                                "time_source": u.get("time_source"),
                                "position": u.get("position"),
                                "content": u.get("content", ""),
                                "reason": u.get("reason", ""),
                                "source_stem": stem,
                                "source_item_key": item_key,
                                "source_section": source_heading,
                            })
                        elif ukind == "log_link":
                            target = u.get("target_stem", stem)
                            # F-41 T1: source_section for atomic-derived log_links
                            # must reference the flat suggestion_id of the atomic,
                            # not that of the source's first one.  title_to_suggestion_id
                            # is pre-populated before this loop so the lookup is
                            # order-independent (W1).
                            log_link_source_section = title_to_suggestion_id.get(
                                target, source_heading
                            )
                            daily_groups[daily_stem]["log_links"].append({
                                "target_stem": target,
                                "time": u.get("time"),
                                "time_source": u.get("time_source"),
                                "position": u.get("position"),
                                "reason": u.get("reason", ""),
                                "source_stem": stem,
                                "source_item_key": item_key,
                                "source_section": log_link_source_section,
                            })
                            # Record for per-item Material für mirror
                            stem_log_links.setdefault(stem, []).append({
                                "daily_note_stem": daily_stem,
                                "time": u.get("time"),
                                "reason": u.get("reason", ""),
                            })
            else:
                renderer = RENDERERS.get(kind)
                if not renderer:
                    continue
                rendered = renderer(action, stem, source_link)
            if rendered is not None:
                rendered_action: dict = {"kind": kind, "rendered_md": rendered}
                # F-41 T1: assign a flat global suggestion_id to each rendered
                # atomic so the renderer (T2) can display SNN headers.
                if kind == "create_atomic_note":
                    suggestion_counter += 1
                    suggestion_id_flat = f"S{suggestion_counter:02d}"
                    rendered_action["suggestion_id"] = suggestion_id_flat
                    # spec 022/023: persist the structured Pass-1 placement
                    # anchor per candidate MOC so Pass-2 (suggestion-parser)
                    # can use the LLM-resolved anchor as the apply-time default
                    # instead of falling back to the old _pick_anchor heuristic.
                    # #88: suppressed atomics carry no MOC framing — skip.
                    if not action.get("suppressed"):
                        cand_anchors = persist_candidate_anchors(action)
                        if cand_anchors:
                            rendered_action["candidate_mocs"] = cand_anchors
                    # ADR-026: persist the full structured per-note item so the
                    # suggestions-wire is a complete mirror of the review surface
                    # (the JSON-only Pass-2 path rebuilds confirmed_items from it,
                    # never re-reading the markdown). rendered_md stays the
                    # markdown projection; `item` is the structured projection.
                    rendered_action["item"] = {
                        "title": (action.get("suggested_title") or "").strip() or stem,
                        "summary": (action.get("summary") or "").strip() or None,
                        "template": action.get("template") or "",
                        "location": action.get("location") or "",
                        "tags": [t for t in (action.get("tags_to_add") or []) if t],
                        "audio_peer": action.get("audio_peer"),
                        "attachments": [a for a in (action.get("attachments") or []) if a],
                        "worthiness": action.get("atomic_note_worthiness"),
                        "suppressed": bool(action.get("suppressed")),
                        "force_atomic": bool(action.get("force_atomic")),
                    }
                rendered_actions.append(rendered_action)

            # Collect Proposed-MOC candidates from atomic-note actions; the
            # actual normalisation + threshold + parent-vote + shared-tag fold
            # happens in `build_topic_clusters` after the action loop completes.
            if kind == "create_atomic_note":
                atomic_key = _atomic_id(section_id, atomic_idx)
                # #88: a suppressed (sub-0.5) atomic must not seed a Proposed MOC.
                if action.get("needs_new_moc") and not action.get("suppressed"):
                    topic_raw = (action.get("proposed_moc_topic") or "").strip()
                    if topic_raw:
                        cls = action.get("classification") or {}
                        parent = cls.get("category") or ""
                        item_tags = [t for t in (action.get("tags_to_add") or []) if t]
                        cluster_candidates.append(
                            ClusterCandidate(
                                section_id=atomic_key,
                                topic=topic_raw,  # strip_moc_marker is applied in build_topic_clusters
                                parent=parent,
                                tags=item_tags,
                            )
                        )
                # Record per-atomic key → title for note_titles post-processing.
                title = (action.get("suggested_title") or "").strip() or stem
                section_titles[atomic_key] = title
                # F-41 T1: keep title_to_suggestion_id current for any callers
                # that read it after the main loop.  The pre-pass already wrote
                # this entry; the update here uses suggestion_id_flat (already
                # computed above) rather than reconstructing from the counter.
                if rendered is not None:
                    title_to_suggestion_id[title] = suggestion_id_flat
                atomic_idx += 1

        # The per-item `Material für [[daily]]` mirror block is gone as of
        # 2026-04-22 — the top Daily Notes Updates block owns the log_link
        # decision. stem_log_links is still populated above because the
        # DELETE-SOURCE bookkeeping in the daily-notes renderer needs to
        # know which stems fed log_links; the rendering itself no longer
        # happens here.

        # After the filter above, rendered_actions contains no update_daily
        # entries — update_daily-only items produce an empty list. Items
        # that ONLY produce update_daily are "daily-only" → fully captured
        # by the top block → mark the source for deletion and skip the
        # per-item section. Items that also produce a non-daily action
        # (create_atomic_note, etc.) still get a per-item section; the
        # atomic decision lives there, the daily decision stays at the top.
        if had_update_daily and not rendered_actions:
            daily_only_keys.add(item_key)
        if rendered_actions:
            sections.append({
                "id": section_id,
                "stem": stem,
                "item_key": item_key,
                "actions": rendered_actions,
            })

    # #71: report how many structural-heading tier-1 anchors the backstop demoted
    # (metadata-only — a count, no note content or heading text).
    if structural_demotions:
        print(
            f"[suggestions-reducer] structural-heading gate backstop — "
            f"demoted {structural_demotions} tier-1 anchor(s) to new-section (#71)",
            file=sys.stderr,
        )

    # F-43 T1.5: clustering algorithm extracted; same input, same output.
    # The helper is also called by `moc-discovery.py` (Phase 2) so the two
    # call sites cannot drift in normalisation or tag-fold semantics.
    proposed_mocs: list[dict] = list(
        build_topic_clusters(cluster_candidates, args.threshold, suffix=moc_suffix)
    )

    # Post-process: add name, note_titles, reason fields.
    _enrich_proposed_mocs(proposed_mocs, section_titles, moc_suffix)

    needs_attention: list[dict] = []
    for stem, item_key, entry in failed_entries:
        err = entry.get("error") or {}
        needs_attention.append({
            "stem": stem,
            "item_key": item_key,
            "error": on_one_line(f"{err.get('kind', 'unknown')}: {err.get('message', '')}".strip(": ")),
        })
    for stem, item_key, reason in unreadable_results:
        needs_attention.append({
            "stem": stem,
            "item_key": item_key,
            "error": f"unreadable_result: {reason}",
        })

    # I38: flag groups whose daily note doesn't exist so Pass 1 surfaces it
    # (not just the #58 Pass-2 backstop). `kado_client` is opened above, before
    # the render loop, because the T5.2 destination-clash check needs it there.
    # The same read gives each tracker's current value (spec 052 ADR-5).
    # Fail-open — no Kado config / unreachable → all exists=True, values unknown.
    missing_daily, already_there = annotate_daily_notes(
        daily_groups, daily_path_by_stem, kado_client, load_tracker_fields(args.shared_ctx)
    )

    daily_notes_updates = sorted(daily_groups.values(), key=lambda d: d["daily_note_stem"])
    daily_notes_updates_sorted = daily_notes_updates
    rendered_daily_updates_md = render_daily_notes_updates_block(
        daily_notes_updates_sorted,
        daily_only_keys=daily_only_keys,
        source_links=source_links,
        already_there=already_there,
        intro=[] if args.fan_resolve else tell_deletion(sections, daily_notes_updates),
    )

    # spec 024 T3.3: load tag-handler group-results (additive — missing dir = [])
    tag_handler_groups_dir = (
        Path(args.tag_handler_groups_dir) if args.tag_handler_groups_dir else None
    )
    routing_plan_path = (
        Path(args.routing_plan) if args.routing_plan
        else Path(args.output).parent / "routing-plan.json"
    )
    tag_handler_updates = collect_tag_handler_groups(tag_handler_groups_dir, routing_plan_path)
    # Defense-in-depth against stale staging: drop any group whose sources are
    # all gone (unappliable leftover from a prior run — groups carry no run_id).
    tag_handler_updates, stale_dropped = filter_stale_tag_handler_groups(
        tag_handler_updates, kado_client
    )
    # spec 024 T4.2: guard each group — target_missing (FR-11) / marker_missing
    # (FR-12) / marker_ambiguous (spec 051 T3.5) / target_unresolved (spec 036 F4)
    # render without an Approve box, so Pass-2 emits no instruction.
    # Fail-open via the shared kado_client; --no-kado / fan-resolve → all "ok".
    guard_tally = annotate_tag_handler_group_guards(tag_handler_updates, kado_client)
    rendered_tag_handler_updates_md = render_tag_handler_updates_block(tag_handler_updates)

    # fan-resolve: drop the aggregated blocks that belong to the primary
    # doc (daily-note updates, needs-attention). Proposed MOCs are KEPT —
    # a standalone-fan force-atomic item can have no thematic MOC match and
    # propose a new MOC; without the section the per-item "see Proposed MOCs
    # section below" note is a dead end. Pass-2 merges these by-name with the
    # primary doc's proposed MOCs (#67). Keep sections (atomic proposals) and
    # override the precedence note so the user sees what this doc is for.
    if args.fan_resolve:
        daily_notes_updates = []
        rendered_daily_updates_md = ""
        needs_attention = []
        # Tag-handler consolidation groups belong to the PRIMARY doc. The
        # tag-handler-groups/ dir persists across the primary Pass-1 and this
        # fan-resolve run, so collect_tag_handler_groups re-reads the same
        # groups here — leaving them in the fan doc double-applies each group
        # (the source note appears in both the suggestions doc and the fan doc).
        # The fan-resolve doc is force-atomic-only, so drop them (mirrors the
        # daily/needs_attention clears above).
        tag_handler_updates = []
        rendered_tag_handler_updates_md = ""
        precedence_note = (
            "This is a **Force-Atomic Resolve** doc. Tomo noticed you ticked "
            "**Force Atomic Note** on log entries whose inbox items had no "
            "atomic-note proposal in the primary suggestions doc. Each section "
            "below is a freshly-proposed atomic for one of those items. Review, "
            "approve (or skip) the proposals, then tick **[x] Approved** at the "
            "top and re-run `/inbox` — Pass 2 will merge these approvals back "
            "into the primary doc and render instructions for both together."
        )
        doc_variant = "fan-resolve"
    else:
        precedence_note = (
            "Daily-note decisions (trackers, log entries, log links) live in the "
            "Daily Notes Updates block above. Per-item Suggestion sections only "
            "cover the atomic-note decision. Use **Force Atomic Note** on a log "
            "entry to create a standalone note even when the item was only "
            "proposed for the daily log."
        )
        doc_variant = "primary"

    attachments_preamble = render_attachments_preamble(sections, asset_folder)

    doc = {
        "schema_version": "1",
        "generated": now_iso(),
        "run_id": args.run_id,
        "profile": args.profile,
        # spec 028 T2.3: additive — the parser reads markers from here, falling
        # back to defaults when the block is absent (older artifacts).
        "conventions": {
            "parent_marker": conventions.parent_marker,
            "peer_marker": conventions.peer_marker,
            "moc_suffix": conventions.moc_suffix,
        },
        "doc_variant": doc_variant,  # XDD 012 — primary | fan-resolve
        "source_items": len(done_items) + len(failed_entries),
        "sections": sections,
        "daily_notes_updates": daily_notes_updates,
        "rendered_daily_updates_md": rendered_daily_updates_md,
        "decision_precedence_note": precedence_note,
        "attachments_preamble": attachments_preamble,
        "proposed_mocs": proposed_mocs,
        "needs_attention": needs_attention,
        # spec 034 T6.1: the destination-folder listings are a real per-run cost
        # that scales with content, reported as its own line rather than folded
        # into the base — a single number mixing a fixed pipeline cost with a
        # content-scaling one tells a later reader nothing about either.
        "folder_listing_calls": (
            _vault_folder_lookup.folder_listing_calls if _vault_folder_lookup else 0
        ),
        "distinct_destination_folders": (
            len(_vault_folder_lookup.folders) if _vault_folder_lookup else 0
        ),
    }
    # spec 024 T3.3: omit-when-empty — a no-groups run is byte-identical to pre-T3.3.
    # render.py reads rendered_tag_handler_updates_md via .get() so absent is fine.
    if tag_handler_updates:
        doc["tag_handler_updates"] = tag_handler_updates
        doc["rendered_tag_handler_updates_md"] = rendered_tag_handler_updates_md
    # spec 037 T1.2: omit-when-empty, same reasoning as tag_handler_updates
    # above — a run with no conflicts must render byte-identically to a
    # pre-T1.2 run, which an unconditional [] would break by construction.
    if attachment_conflicts:
        doc["attachment_conflicts"] = attachment_conflicts
        doc["rendered_attachment_conflicts_md"] = rendered_attachment_conflicts_md

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # The next run writes its own over the files of the groups; Pass 2 can be later (spec 052).
    approved_groups.remember(out_path.parent, args.run_id, tag_handler_updates)

    # spec 034 T6.1: this process is the terminal deterministic step of the two
    # actions that reach it (suggest, fan-resolve), so the run's cost-history
    # entry is written HERE. It was briefly a step in each skill's markdown; no
    # test can see whether an LLM ran a line of markdown, and the criterion is
    # "a history accumulates without anyone remembering to record it".
    # inbox-triage.py deliberately writes no entry for these two actions — the
    # folder counts below do not exist when it finishes.
    record_run(
        run_id=args.run_id,
        routing_plan_path=routing_plan_path,
        folder_listing_calls=(
            _vault_folder_lookup.folder_listing_calls if _vault_folder_lookup else 0
        ),
        distinct_destination_folders=(
            len(_vault_folder_lookup.folders) if _vault_folder_lookup else 0
        ),
        history_path=args.cost_history,
    )

    print(
        f"suggestions-reducer: done={len(done_items)} failed={len(failed_entries)} "
        f"unreadable_results={len(unreadable_results)} "
        f"sections={len(sections)} daily_notes_updates={len(daily_notes_updates)} "
        f"daily_notes_missing={missing_daily} "
        f"tag_handler_updates={len(tag_handler_updates)} "
        f"tag_handler_stale_dropped={stale_dropped} "
        f"tag_handler_guards=ok:{guard_tally['ok']}/"
        f"target_missing:{guard_tally['target_missing']}/"
        f"marker_missing:{guard_tally['marker_missing']}/"
        f"marker_ambiguous:{guard_tally['marker_ambiguous']}/"
        f"target_unresolved:{guard_tally['target_unresolved']} "
        f"classification_candidates_dropped={classification_drops} "
        f"duplicate_proposals_converted={duplicate_conversions} "
        f"proposed_mocs={len(proposed_mocs)} out={out_path}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
