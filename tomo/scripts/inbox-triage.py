#!/usr/bin/env python3
# version: 0.43.1
"""inbox-triage.py — Deterministic inbox triage for /inbox routing.

Replaces inbox-discovery.py. Scans inbox state via Kado, reads approval
checkboxes from full doc bodies, caches doc bodies locally, computes
coverage and drift, determines action, and emits routing-plan.json.

CLI: python3 tomo/scripts/inbox-triage.py [OPTIONS]
  --inbox-path PATH     Vault-relative inbox folder (default: from vault-config.yaml)
  --pass1, --force-pass1   Run Pass 1 (suggest)
  --pass2, --force-pass2   Run Pass 2 (synthesize), coverage/drift-respecting
  --force                  Modifier: ignore coverage/drift, redo everything
  --recover             Treat captured as fresh
  --output-dir DIR      Output directory (default: tomo-tmp)

Exit codes: 0 success, 1 Kado error or no usable inbox folder, 2 schema validation failure.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.attachment_index import (  # noqa: E402
    _is_attachment_target,
    _strip_alias_and_anchor,
    build_inbox_index,
    is_file_entry,
    narrow_candidates,
    resolve_attachments,
)
from lib.audio_constants import AUDIO_EXTS  # noqa: E402
from lib.cost_history import (  # noqa: E402
    DEFAULT_HISTORY_PATH,
    append_entry,
    build_entry,
)
from lib.doc_frontmatter import body_after_frontmatter  # noqa: E402
from lib.item_key import derive as derive_item_key  # noqa: E402
from lib.kado_client import (  # noqa: E402
    KadoClient,
    KadoError,
    KadoNotFoundError,
    error_text,
    observed_call_count,
)
from lib.obsidian_filename import sanitize_stem  # noqa: E402
from lib.run_id import generate as generate_run_id  # noqa: E402
from lib.suggestion_md import decided, is_approved  # noqa: E402
from lib.tag_handler_doc import without_section  # noqa: E402
from lib.vault_paths import nfc_lower  # noqa: E402
from lib.hashi_page import rendered_by_hashi  # noqa: E402
from lib.inbox_setting import (  # noqa: E402
    CONFIG_PATH,
    InboxSettingError,
    checked_inbox,
    read_inbox_path,
)
from lib.render_md import compute_payload_digest  # noqa: E402 — ADR-026 wire-edit check
from lib.wire_version import wire_schema_version  # noqa: E402

# tag-handler-resolve.py is hyphenated — load it as a module via importlib so its
# load_registry/resolve_item are importable (house pattern for hyphenated scripts).
import importlib.util as _importlib_util  # noqa: E402

_resolver_spec = _importlib_util.spec_from_file_location(
    "tag_handler_resolve", SCRIPT_DIR / "tag-handler-resolve.py"
)
if _resolver_spec is None or _resolver_spec.loader is None:
    raise ImportError(f"Cannot load tag-handler-resolve.py from {SCRIPT_DIR}")
_resolver_mod = _importlib_util.module_from_spec(_resolver_spec)
sys.modules.setdefault("tag_handler_resolve", _resolver_mod)
_resolver_spec.loader.exec_module(_resolver_mod)
load_registry = _resolver_mod.load_registry
resolve_item = _resolver_mod.resolve_item

# Default registry directory: repo-root config/tag-handlers (SCRIPT_DIR is
# tomo/scripts; parent.parent is the repo root). Reachable from inside the
# instance because the resolver script references the same path.
# Instance-correct default: cwd-relative, matching the instance runtime layout
# (commands run with cwd = instance root, where config/tag-handlers lives). Host
# runs and tests pass --registry-dir to override (their cwd has no config/ here).
_DEFAULT_REGISTRY_DIR = Path("config/tag-handlers")

_RE_ACCEPT = re.compile(r"^\s*-\s+\[x\]\s+Accept", re.MULTILINE | re.IGNORECASE)
_RE_SECTION_HEADING = re.compile(r"^### S\d+ — (.+)$", re.MULTILINE)
# Matches both **Source:** [[stem]] (SNN sections) and
# "  - Source: [[stem]]" (daily-notes-updates log entries)
_RE_SOURCE_LINK = re.compile(r"(?:\*\*)?Source:(?:\*\*)?\s+\[\[([^\]]+)\]\]")


# ---------------------------------------------------------------------------
# TriageState dataclass
# ---------------------------------------------------------------------------

@dataclass
class TriageState:
    """Holds the result of steps 1-6 of the triage algorithm."""

    inbox_path: str = ""
    all_files: list[dict] = field(default_factory=list)
    audio_files: list[dict] = field(default_factory=list)
    md_files: list[dict] = field(default_factory=list)
    pending_approval_hits: list[dict] = field(default_factory=list)
    pending_accept_hits: list[dict] = field(default_factory=list)
    captured_hits: list[dict] = field(default_factory=list)
    # ADR-1 (spec 031): basename -> [vault-relative paths], from one recursive
    # listDir of the inbox subtree. Empty when the recursive call fails
    # (fail-open) or hasn't been requested. Written to
    # <output_dir>/attachment-index.json for the downstream resolution step.
    attachment_index: dict = field(default_factory=dict)
    instructions_hits: list[dict] = field(default_factory=list)
    new_sources: list[dict] = field(default_factory=list)
    has_audio: bool = False
    approved_suggestions: list[dict] = field(default_factory=list)
    approved_fan: list[dict] = field(default_factory=list)
    approved_moc_proposals: list[dict] = field(default_factory=list)
    # ADR-1 (spec 030, revised): garden-audit is the 4th upstream type; a
    # pending-accept garden-audit doc is accepted only when its top-level
    # "- [x] Approved" box is ticked (mirrors suggestions). Untick → left pending.
    approved_garden_audits: list[dict] = field(default_factory=list)
    force_atomic_items: list[dict] = field(default_factory=list)
    pending_approval: list[dict] = field(default_factory=list)
    drift_indicators: list[dict] = field(default_factory=list)
    manifest: dict = field(default_factory=dict)

    # Terminal-state approved docs from byFrontmatter (tomo.state=approved).
    # Populated by discover() so detect_orphaned_state() can count them as
    # surviving downstream, and so --force-pass2 can re-synthesize them.
    terminal_approved_hits: list[dict] = field(default_factory=list)

    # Tag-handler resolution (XDD 024 T2.1). handled[] holds one routing-plan
    # entry per new source claimed by a handler; handled_paths is the set of
    # their paths (excluded from fresh_sources). Both stay empty when the
    # registry is empty or nothing matched — AC-5 byte-identity.
    handled: list[dict] = field(default_factory=list)
    handled_paths: set[str] = field(default_factory=set)

    # ADR-4 (spec 031): per-item Kado call counts that TriageState's other
    # aggregate fields cannot reconstruct after the fact — see the call sites
    # in discover() and read_approval_state() where each is set.
    tag_handler_reads: int = 0
    wire_sibling_reads: int = 0

    # spec 034 T6.1: the run's own Kado cost, read off the client's round-trip
    # counter at the boundaries bracketing the two fixed stages inside
    # discover(). The counter is one lifetime total, and a total cannot be
    # decomposed after the fact — reading it once at the end yields one number
    # where the cost history needs the base cost and the run total separately.
    base_kado_calls: int = 0
    frontmatter_kado_calls: int = 0

    # Flags passed through for T2.2
    force_pass1: bool = False
    force_pass2: bool = False
    force_all: bool = False
    recover: bool = False


# ---------------------------------------------------------------------------
# Step 1: resolve inbox path
# ---------------------------------------------------------------------------

def resolve_inbox_path(cli_inbox_path: str | None) -> str:
    """Resolve inbox path from CLI arg or vault-config.yaml; InboxSettingError without one (#340)."""
    if not cli_inbox_path:
        return read_inbox_path(CONFIG_PATH)
    inbox = checked_inbox(cli_inbox_path)
    if inbox is None:
        raise InboxSettingError("--inbox-path must name a folder inside the vault, not the whole vault.")
    return inbox


# ---------------------------------------------------------------------------
# Step 2: discover all files, partition audio vs md
# ---------------------------------------------------------------------------

def discover_files(client, inbox_path: str) -> tuple[list[dict], list[dict], list[dict]]:
    """Recursively listDir the inbox subtree, partition into audio_files and md_files.

    The listing recurses without a depth limit, so a note at any depth below
    the inbox root is an item. It is also the run's ONLY inbox listing: the
    returned all_files is handed to build_attachment_index unchanged (ADR-3),
    which is why it stays raw — folder entries and every suffix included.

    Returns (all_files, audio_files, md_files).
    """
    all_files = client.list_dir(inbox_path)
    audio_files = []
    md_files = []

    for item in all_files:
        if not is_file_entry(item):
            continue
        path = item.get("path", "")
        suffix = Path(path).suffix.lower()
        if suffix in AUDIO_EXTS:
            audio_files.append(item)
        elif suffix == ".md":
            md_files.append(item)
        # Any other suffix (.base, .canvas, .json, images, PDFs, ...) is
        # DELIBERATELY not partitioned — a terminal artifact left in the inbox
        # for direct use, outside the frontmatter-driven lifecycle. Design
        # decision, not an oversight (#93, won't-do-yet 2026-07-18): these files
        # carry no `tomo.state` frontmatter, so they cannot enter the 2-pass
        # state machine. Revisit only if `.base`/`.canvas` land in inboxes at
        # scale. See docs/tomo/scripts/inbox-triage.md.

    return all_files, audio_files, md_files


# ---------------------------------------------------------------------------
# Step 2b: recursive attachment index (ADR-1, spec 031)
# ---------------------------------------------------------------------------

def build_attachment_index(listing: list[dict] | None) -> dict[str, list[str]]:
    """Index the run's inbox listing by basename.

    Takes the listing discover_files already fetched rather than making a
    call of its own (ADR-3, spec 034): both consumers read the same recursive
    subtree, so the index costs zero Kado calls. A listing failure is now
    fatal upstream in discover_files — as it always was for the partition
    half — instead of degrading to an empty index; there is no run left to
    continue when the inbox cannot be listed at all.
    """
    return build_inbox_index(listing)


def _candidate_count(target: str, index: dict[str, list[str]]) -> int:
    """How many candidates an ambiguous embed target narrowed to.

    resolve_attachments collapses this to None on the AttachmentRef it
    returns, but item-result.schema.json's unresolved_embeds[].candidate_count
    wants the number. Same narrowing, called again for its length — not a
    second copy of the rule."""
    return len(narrow_candidates(target, index))


def resolve_inbox_attachments(
    client, inbox_path: str, index: dict[str, list[str]]
) -> dict[str, dict]:
    """One listNotes(fields=["links"]) call per run (ADR-2, corrected).

    Kado's own metadataCache is authoritative on what an embed is — a
    fenced-code-block `![[x.jpg]]` is not folded into `links` there, unlike a
    hand-rolled regex. Per note, `kind == 'embed'` targets are filtered to
    file targets (attachment_index._is_attachment_target, dropping note
    embeds) and resolved against `index` (attachment_index.resolve_attachments).
    Fail-open: a KadoError yields {} — every source's attachments/
    unresolved_embeds default to empty, the run continues without attachment
    resolution.

    Every unresolved or ambiguous embed is also reported to stderr with the
    `[triage]` prefix (T5.3) — naming the source note and the target (plus
    the candidate count when ambiguous) — so a silent skip is impossible. A
    fully-resolving run emits no such lines. Neither ever produces an action.

    Per-note targets are deduplicated on the resolved (post-alias/anchor-
    strip) target string, preserving document order — mirroring
    attachment_index.extract_attachment_embeds' own `seen` set (PRD F1-AC4:
    a note embedding the same attachment twice records it once). Two
    DIFFERENT raw forms that strip to the same target (e.g. `karte.jpg|A`
    and `karte.jpg#top`) collapse to one entry here for that reason; two
    different targets that happen to RESOLVE to the same path (e.g.
    `karte.jpg` and `Images/karte.jpg`) do not — that cross-target,
    cross-note collapse is `_build_move_asset_actions`' global `seen` set,
    a different contract.

    Returns {note_path: {"attachments": [str, ...], "unresolved_embeds":
    [dict, ...]}} — only for notes carrying at least one file-embed target;
    a note with none is simply absent (callers default to empty lists).
    """
    try:
        notes = client.list_notes(inbox_path, fields=["links"])
    except KadoError as exc:
        print(
            f"[inbox-triage] WARNING: list_notes failed for {inbox_path!r}: "
            f"{error_text(exc)} — attachment resolution skipped, run continues",
            file=sys.stderr,
        )
        return {}

    result: dict[str, dict] = {}
    for note in notes or []:
        note_path = note.get("path")
        if not note_path:
            continue
        targets: list[str] = []
        seen: set[str] = set()
        for link in note.get("links") or []:
            if link.get("kind") != "embed":
                continue  # a plain [[...]] link is a reference, not a dependency
            raw = link.get("target") or ""
            if not raw:
                continue
            target = _strip_alias_and_anchor(raw)
            if not _is_attachment_target(target):
                continue  # a note embed, e.g. ![[Some Note]]
            if target in seen:
                continue  # PRD F1-AC4: same attachment embedded twice -> once
            seen.add(target)
            targets.append(target)
        if not targets:
            continue

        attachments: list[str] = []
        unresolved_embeds: list[dict] = []
        for ref in resolve_attachments(targets, index):
            if ref.status == "resolved":
                attachments.append(ref.resolved_path)
            elif ref.status == "ambiguous":
                count = _candidate_count(ref.embed_target, index)
                unresolved_embeds.append({
                    "embed_target": ref.embed_target,
                    "status": "ambiguous",
                    "candidate_count": count,
                })
                print(
                    f"[triage] {note_path}: ambiguous embed target "
                    f"{ref.embed_target!r} — {count} candidates",
                    file=sys.stderr,
                )
            else:  # unresolved
                print(
                    f"[triage] {note_path}: unresolved embed target {ref.embed_target!r}",
                    file=sys.stderr,
                )
                unresolved_embeds.append({
                    "embed_target": ref.embed_target,
                    "status": "unresolved",
                })
        result[note_path] = {
            "attachments": attachments,
            "unresolved_embeds": unresolved_embeds,
        }
    return result


# ---------------------------------------------------------------------------
# Step 3: query frontmatter (4 Kado calls)
# ---------------------------------------------------------------------------

def query_frontmatter(
    client, inbox_path: str,
) -> tuple[
    list[dict], list[dict], list[dict], list[dict], list[dict], list[dict], list[dict]
]:
    """Seven byFrontmatter calls for all known tomo states.

    Returns (pending_approval, pending_accept, captured, instructions,
             approved, accepted, rendered).

    ``rendered`` (tomo.state=pending-move) are the Pass-2 staging notes/MOCs
    awaiting Hashi apply. They must be excluded from fresh-source discovery so a
    re-run of /inbox before apply does not re-ingest them (#108).
    """
    pending_approval = client.search_by_frontmatter(
        "tomo.state=pending-approval", path_prefix=inbox_path,
    )
    pending_accept = client.search_by_frontmatter(
        "tomo.state=pending-accept", path_prefix=inbox_path,
    )
    captured = client.search_by_frontmatter(
        "tomo.state=captured", path_prefix=inbox_path,
    )
    instructions = client.search_by_frontmatter(
        "tomo.doc_type=instructions", path_prefix=inbox_path,
    )
    approved = client.search_by_frontmatter(
        "tomo.state=approved", path_prefix=inbox_path,
    )
    accepted = client.search_by_frontmatter(
        "tomo.state=accepted", path_prefix=inbox_path,
    )
    rendered = client.search_by_frontmatter(
        "tomo.state=pending-move", path_prefix=inbox_path,
    )
    return (
        pending_approval, pending_accept, captured, instructions,
        approved, accepted, rendered,
    )


def enrich_instructions_frontmatter(
    client: KadoClient, instructions_hits: list[dict]
) -> None:
    """Populate each instructions hit's ``frontmatter`` from a real read (#74).

    Kado byFrontmatter returns ``frontmatter={}`` (see _get_doc_type), so the
    hits from query_frontmatter carry no ``tomo.sources``. compute_coverage and
    detect_drift both read ``instr_doc['frontmatter']['tomo']['sources']`` — so
    without this enrichment ``covered_paths`` is always empty: every approved doc
    reads as uncovered and ``--force-pass2`` re-synthesizes already-applied sets.
    Reads frontmatter once per instructions doc; a failed read leaves the hit's
    frontmatter empty (the doc reads as uncovered — safe-by-default).
    """
    for hit in instructions_hits:
        path = hit.get("path")
        if not path:
            continue
        try:
            fm = client.read_frontmatter(path)
        except KadoError as exc:
            print(
                f"[inbox-triage] WARNING: read_frontmatter failed for {path}: {error_text(exc)}",
                file=sys.stderr,
            )
            continue
        content = fm.get("content")
        # Only overwrite when the read yields a real frontmatter dict — an empty
        # result must not clobber anything already on the hit (non-destructive).
        if isinstance(content, dict) and content:
            hit["frontmatter"] = content


# ---------------------------------------------------------------------------
# Step 4: compute new sources
# ---------------------------------------------------------------------------

def compute_new_sources(
    md_files: list[dict],
    pending_approval: list[dict],
    pending_accept: list[dict],
    captured: list[dict],
    instructions: list[dict],
    approved: list[dict] | None = None,
    accepted: list[dict] | None = None,
    rendered: list[dict] | None = None,
) -> list[dict]:
    """Files not in any frontmatter bucket are new sources.

    ``rendered`` (tomo.state=pending-move) are Pass-2 staging notes/MOCs awaiting
    Hashi apply; excluding them stops a pre-apply /inbox re-run from re-ingesting
    Tomo's own rendered output as fresh sources (#108).
    """
    known_paths = set()
    for bucket in (pending_approval, pending_accept, captured, instructions,
                   approved or [], accepted or [], rendered or []):
        for hit in bucket:
            known_paths.add(hit["path"])

    return [f for f in md_files if f["path"] not in known_paths]


# ---------------------------------------------------------------------------
# Step 4b: resolve new sources against the tag-handler registry (XDD 024 T2.1)
# ---------------------------------------------------------------------------

def resolve_handlers(
    client, new_sources: list[dict], registry: list[dict],
) -> tuple[list[dict], set[str]]:
    """Match each new source's tags against *registry*; partition the matches.

    Returns ``(handled, handled_paths)``. A matched source contributes one
    routing-plan ``handled[]`` entry (shape per routing-plan.schema.json) and
    its path is added to ``handled_paths`` so build_routing_plan can drop it
    from the suggest lane.

    The caller MUST short-circuit on an empty registry BEFORE calling this —
    when registry is empty there are no per-source reads (AC-5 zero-extra-calls).
    A source's tags + frontmatter come from one read_frontmatter() per source.
    A failed read leaves the source unhandled (falls through to the suggest
    lane — safe by default). A handler whose action is deferred/unknown raises
    ValueError inside resolve_item; we surface it as a warning and leave the
    source unhandled rather than aborting the whole triage run.
    """
    handled: list[dict] = []
    handled_paths: set[str] = set()

    for source in new_sources:
        path = source.get("path")
        if not path:
            continue
        try:
            fm_result = client.read_frontmatter(path)
        except KadoError as exc:
            print(
                f"[inbox-triage] WARNING: read_frontmatter failed for {path}: {error_text(exc)}",
                file=sys.stderr,
            )
            continue

        frontmatter = fm_result.get("content")
        if not isinstance(frontmatter, dict):
            frontmatter = {}
        tags = frontmatter.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]

        item = {"path": path, "tags": tags, "frontmatter": frontmatter}
        try:
            match = resolve_item(item, registry)
        except ValueError as exc:
            print(
                f"[inbox-triage] WARNING: handler resolution skipped for {path}: {exc}",
                file=sys.stderr,
            )
            continue

        if match is None:
            continue

        # Required keys always emitted; target_path may legitimately be null.
        # The optional keys (marker/placement/compose/output_format) are
        # typed+constrained in the schema, so omit them entirely when the handler
        # left them unset rather than emitting null (which the schema rejects).
        # output_format (spec 025) MUST be carried — without it the group stub
        # gets null and the interpreter silently takes the prose compose path.
        # 'fields' from resolve_item is NOT carried — the compose step reads each
        # {field} cell from the source note's own frontmatter (per item).
        entry: dict = {
            "path": path,
            "handler": match["handler"],
            "vars": match["vars"],
            "target_path": match["target_path"],
            "action": match["action"],
        }
        for key in ("marker", "placement", "compose", "output_format"):
            value = match.get(key)
            if value is not None:
                entry[key] = value
        handled.append(entry)
        handled_paths.add(path)

    return handled, handled_paths


# ---------------------------------------------------------------------------
# Step 5: check audio
# ---------------------------------------------------------------------------

def check_audio(audio_files: list[dict], md_files: list[dict]) -> bool:
    """True if uncached audio files exist (audio without sibling .md).

    Pairing keys on containing folder plus stem, not stem alone — recursive
    discovery (spec 034 T3.2) means a namesake note elsewhere in the tree
    must never satisfy an audio file it does not actually sit beside.
    """
    if not audio_files:
        return False

    md_keys = set()
    for f in md_files:
        p = Path(f["path"])
        md_keys.add((nfc_lower(str(p.parent)), nfc_lower(p.stem)))

    for af in audio_files:
        p = Path(af["path"])
        safe_stem = nfc_lower(sanitize_stem(p.stem))
        if (nfc_lower(str(p.parent)), safe_stem) not in md_keys:
            return True

    return False


# ---------------------------------------------------------------------------
# Step 6: read approval state, cache bodies
# ---------------------------------------------------------------------------

def _get_doc_type(hit: dict) -> str:
    """Extract tomo.doc_type from a frontmatter hit.

    Kado byFrontmatter returns empty frontmatter:{}, so we fall back to
    filename-based inference using the canonical naming convention:
      *_suggestions-fan.md  → suggestions-fan
      *_suggestions.md      → suggestions
      *_moc-proposal-*.md   → moc-proposal
      *_instructions.md     → instructions
      "* Review.md"         → review (spec 045 ADR-10; the /review document)

    Only hits from the Tomo-stamped frontmatter buckets reach this function,
    so the " Review" rule never touches a user's own note of that name.
    """
    tomo = (hit.get("frontmatter") or {}).get("tomo") or {}
    doc_type = tomo.get("doc_type", "")
    if doc_type:
        return doc_type
    stem = Path(hit.get("path", "")).stem
    if stem.endswith(" Review"):
        return "review"
    if stem.endswith("_suggestions-fan"):
        return "suggestions-fan"
    if stem.endswith("_suggestions"):
        return "suggestions"
    if "_moc-proposal" in stem:
        return "moc-proposal"
    if stem.endswith("_garden-audit"):
        return "garden-audit"
    if stem.endswith("_instructions"):
        return "instructions"
    return ""


def _compute_checksum(content: str) -> str:
    """Compute the sha256 checksum of a doc's BODY (frontmatter stripped).

    Hashes the body only so Tomo's own post-render frontmatter mutation
    (tomo.state → approved, updated_at) does not register as content drift on
    the next run (#78). Mirrors instruction-render._compute_sha256 exactly so
    recorded (tomo.sources[].checksum) and current checksums are comparable.
    """
    body = body_after_frontmatter(content)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _resolve_fan_note(
    reference: str, inbox_index: dict[str, list[str]] | None
) -> tuple[str | None, int]:
    """Resolve a FAN checkbox's source reference to the note's own vault path.

    `reference` is whatever the checkbox names: the bare stem a `Source: [[x]]`
    wikilink carries today, or the path-qualified form with an alias the
    renderer emits once two items share a filename. Narrowing is
    `narrow_candidates`, shared with attachment resolution; the only thing
    this site adds is the `.md` a note link omits and a file embed carries.

    Returns (path, candidate_count). `path` is None unless exactly one inbox
    note matches: zero means the note is gone, more than one means the
    reference cannot say which is meant, and both decline (PRD Business Rule 7).
    """
    candidates = narrow_candidates(reference, inbox_index, default_extension=".md")
    if len(candidates) == 1:
        return candidates[0], 1
    return None, len(candidates)


def _report_fan_decline(reference: str, source_path: str, candidates: int) -> None:
    """Announce a declined Force Atomic item — a silent drop is its own defect."""
    if candidates:
        detail = (
            f"{candidates} inbox notes share that filename; the reference does "
            "not say which. Rename one, or path-qualify the Source link."
        )
    else:
        detail = "no inbox note of that name — moved, renamed or already consumed."
    print(
        f"[triage] {source_path}: Force Atomic on [[{reference}]] declined — {detail}",
        file=sys.stderr,
    )


def _extract_fan_items(
    body: str, source_path: str, inbox_index: dict[str, list[str]] | None = None,
) -> list[dict]:
    """Scan for [x] Force Atomic Note in body. Resolve each item's own note.

    FAN checkboxes appear in two locations:
      1. Under ### SNN — <title> sections (per-item suggestion blocks)
      2. Under ### [[date]] daily-notes-updates (log entry sub-bullets)

    For each FAN checkbox, we find the nearest preceding Source: [[...]] line
    and resolve that reference against the run's inbox listing. An item whose
    note cannot be named unambiguously is declined, not guessed at.
    """
    items = []
    lines = without_section(body).splitlines()      # the text of a tag-handler group can hold any line
    last_reference = None

    for line in lines:
        # Track the most recent Source: [[...]]
        source_match = _RE_SOURCE_LINK.search(line)
        if source_match:
            last_reference = source_match.group(1)

        # Detect FAN checkbox, by the rule of the parser
        if last_reference and decided([line]).get("force atomic"):
            note_path, candidates = _resolve_fan_note(last_reference, inbox_index)
            if note_path is None:
                _report_fan_decline(last_reference, source_path, candidates)
                continue
            items.append({
                "stem": Path(note_path).stem,
                "item_key": derive_item_key(note_path),
                "source_path": source_path,
            })

    return items


def _load_wire(wire_cache_path: "str | None") -> "dict | None":
    """The cached _suggestions.json wire; None when absent, unparseable or not of the current version."""
    try:
        wire = json.loads(Path(wire_cache_path or "").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    current = wire_schema_version("suggestions-wire.schema.json")
    return wire if isinstance(wire, dict) and wire.get("schema_version") == current else None


def _load_edited_wire(wire_cache_path: str, page: str = "") -> "dict | None":
    """Return the cached _suggestions.json wire iff it was EDITED (ADR-026 D1)
    or belongs to a ``page`` that Hashi rendered.

    Edited = present, the CURRENT schema version, and the recomputed digest no
    longer matches the embedded emit_digest. Returns None when absent /
    unparseable / unedited — in which case the markdown stays authoritative.
    Mirrors suggestion-parser.load_changed_wire so triage and Pass-2 agree on
    whether the JSON drives this doc — including reading the accepted version
    from the schema (`wire_schema_version`, ADR-5) rather than a literal, so
    the two acceptors cannot drift apart on a future schema_version bump the
    way this one did (spec 035 F9).
    """
    wire = _load_wire(wire_cache_path)
    if wire is None or rendered_by_hashi(page):
        return wire
    stored = wire.get("emit_digest")
    if not stored or compute_payload_digest(wire) == stored:
        return None
    return wire


_RE_GARDEN_FINDING = re.compile(r"^###\s+F\d+\b", re.MULTILINE)
_RE_SUGGEST_TICKED = re.compile(
    r"^\s*-\s+\[x\]\s+Suggest targets\b", re.MULTILINE | re.IGNORECASE
)


def _garden_suggest_pending(body: str, wire_cache_path: str | None) -> bool:
    """True iff a garden-audit doc still has UN-RUN suggest requests.

    Two channels (either → pending):
      - Wire (editor path): top-level ``suggest_pending: true`` — the Tomo-Editor
        sets it when the user requests candidates, Tomo clears it after --suggest.
      - Markdown (.md-only path, the main reason this gate exists): a
        ``- [x] Suggest targets`` block that carries NO pick list (``Pick one``)
        and NO ``No suggestions found`` note — i.e. --suggest has not enriched it.
    Applying while pending would skip the candidates the user explicitly asked
    for, so triage treats such a doc as not-yet-ready even when approved.
    """
    # Wire channel.
    if wire_cache_path:
        try:
            wire = json.loads(Path(wire_cache_path).read_text(encoding="utf-8"))
            if isinstance(wire, dict) and wire.get("suggest_pending"):
                return True
        except (OSError, ValueError):
            pass
    # Markdown channel: split into `### F` blocks, flag a ticked-Suggest block
    # that has not been enriched yet.
    blocks = _RE_GARDEN_FINDING.split(body)
    for block in blocks:
        if _RE_SUGGEST_TICKED.search(block) and (
            "Pick one" not in block and "No suggestions found" not in block
        ):
            return True
    return False


def _wire_approved(wire_cache_path: str | None) -> bool:
    """True iff a cached garden-audit wire carries top-level ``approved: true`` (Q1).

    The Tomo-Editor works from the JSON, so it flips a JSON-side approve gate
    instead of (or in addition to) the markdown ``- [x] Approved`` box. Triage
    reads it here so garden-audit docs approved only via the editor are still
    picked up. Absent / unreadable / not a v1 wire → False (markdown gate stands).
    """
    if not wire_cache_path:
        return False
    try:
        wire = json.loads(Path(wire_cache_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(wire, dict) and bool(wire.get("approved"))


def _extract_fan_items_from_wire(
    wire: dict, source_path: str, inbox_index: dict[str, list[str]] | None = None,
) -> list[dict]:
    """Force-atomic items from an EDITED wire (ADR-026 JSON-only authority).

    The JSON mirror of `_extract_fan_items`: when the wire was edited the markdown body
    is Hashi's minimal envelope (no Force-Atomic checkboxes), so the force-atomic
    decisions live only in the JSON — a suppressed suggestion with `force_atomic: true`,
    or a daily `log_entries[]` with `force_atomic_note: true`.

    A suggestion already carries its own `item_key` (the note's path), so it needs
    no resolution and stays exact even when two suggestions share a stem. A daily
    log entry names only `source_stem`; it joins to a suggestion of that stem when
    exactly one exists, and falls back to the inbox listing otherwise.

    Deduplicated by resolved path, not by stem — a source can be both a suppressed
    suggestion and a daily entry (e.g. a travel note), while two same-stem notes in
    different subfolders are two items and must both survive.
    """
    items: list[dict] = []
    seen: set[str] = set()

    stem_to_keys: dict[str, list[str]] = {}
    for s in wire.get("suggestions") or []:
        if s.get("stem") and s.get("item_key"):
            stem_to_keys.setdefault(s["stem"], []).append(s["item_key"])

    def _add(note_path: "str | None") -> None:
        if note_path and note_path not in seen:
            seen.add(note_path)
            items.append({
                "stem": Path(note_path).stem,
                "item_key": derive_item_key(note_path),
                "source_path": source_path,
            })

    def _add_by_stem(stem: "str | None") -> None:
        if not stem:
            return
        keys = stem_to_keys.get(stem, [])
        if len(keys) == 1:
            _add(keys[0])
            return
        note_path, candidates = _resolve_fan_note(stem, inbox_index)
        if note_path is None:
            _report_fan_decline(stem, source_path, candidates or len(keys))
            return
        _add(note_path)

    for s in wire.get("suggestions") or []:
        if s.get("suppressed") and s.get("force_atomic"):
            if s.get("item_key"):
                _add(s["item_key"])
            else:
                _add_by_stem(s.get("stem"))
    for d in wire.get("daily_updates") or []:
        for le in d.get("log_entries") or []:
            if le.get("force_atomic_note"):
                _add_by_stem(le.get("source_stem"))
    return items


def _filename_from_path(vault_path: str) -> str:
    """Extract filename from vault path."""
    return Path(vault_path).name


def _cache_wire_sibling(client, vault_path: str, cache_dir: Path) -> str | None:
    """Fetch + cache the _suggestions.json sibling of an approved doc (ADR-026).

    The sibling is a non-markdown file → read via the Kado file op (base64), not
    read_note. Returns the local cache path, or None when the sibling is
    genuinely absent (KadoNotFoundError — older doc, or the user has no Hashi
    editor) — the parser then falls back to the markdown path. Any OTHER
    KadoError (permission, validation, connection, server) propagates to the
    caller instead of collapsing to the same None: see
    docs/tomo/scripts/inbox-triage.md for why, and lib/kado_client.py's
    path_exists for the precedent this follows.
    """
    if not vault_path.endswith(".md"):
        return None
    wire_vault_path = vault_path[:-3] + ".json"
    try:
        data = client.read_file_bytes(wire_vault_path)
    except KadoNotFoundError:
        return None
    wire_path = cache_dir / _filename_from_path(wire_vault_path)
    wire_path.write_bytes(data)
    return str(wire_path)


def read_approval_state(
    client,
    pending_approval_hits: list[dict],
    pending_accept_hits: list[dict],
    output_dir: str,
    *,
    terminal_approved_hits: list[dict] | None = None,
    force_pass2: bool = False,
    call_counter: list[int] | None = None,
    inbox_index: dict[str, list[str]] | None = None,
) -> tuple[
    list[dict], list[dict], list[dict], list[dict],
    list[dict], list[dict], list[dict], dict,
]:
    """Read full bodies for pending docs, scan approvals, cache bodies.

    When force_pass2=True, also reads and caches terminal-approved docs
    (tomo.state=approved) so they can be included in the synthesize work-list.

    call_counter (ADR-4, spec 031), when given, has its [0] element
    incremented once per _cache_wire_sibling call (four call sites below) so
    the caller can recover an exact read_file_bytes count — those calls are
    gated by doc_type/approval-state combinations the return values alone
    don't preserve (an unapproved garden-audit doc still triggers its wire
    pre-check but never appears in approved_garden_audits).

    inbox_index is the run's inbox listing keyed by basename (ADR-3, the same
    index attachment resolution uses). Force-Atomic extraction resolves each
    ticked item's Source reference through it to the note's own path; without
    it no FAN item can be addressed and every one is declined.

    Returns (approved_suggestions, approved_fan, approved_moc_proposals,
             approved_garden_audits,
             force_atomic_items, pending_approval, drift_indicators, manifest).
    """
    approved_suggestions = []
    approved_fan = []
    approved_moc_proposals = []
    approved_garden_audits = []
    force_atomic_items = []
    pending_approval = []
    drift_indicators = []
    manifest = {}

    cache_dir = Path(output_dir) / "inbox-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_wire_sibling_counted(vault_path: str) -> str | None:
        """Wraps _cache_wire_sibling, incrementing call_counter[0] once per
        call (ADR-4) — one read_file_bytes attempt regardless of outcome."""
        if call_counter is not None:
            call_counter[0] += 1
        return _cache_wire_sibling(client, vault_path, cache_dir)

    def _cache_page_wire(vault_path: str, page: str) -> "str | None":
        """The cached wire sibling of a suggestions ``page``. Raises when Hashi rendered the page and the wire is no
        use: the page is a summary then, and reading it would drop every decision without a word."""
        cached = _cache_wire_sibling_counted(vault_path)
        if rendered_by_hashi(page) and _load_wire(cached) is None:
            raise KadoError("Hashi saved this page, but the .json beside it is missing or cannot be read")
        return cached

    def _warn_and_drift(vault_path: str, exc: KadoError) -> None:
        """Warn on stderr and record a `wire_sibling_unreadable` drift
        indicator for a non-NOT_FOUND KadoError on a wire-sibling read.

        Shared by all four _cache_wire_sibling call sites below: three
        `continue` out of the per-doc loop iteration, the garden-audit site
        instead sets `approved = False` and falls through to its own
        approval check (see that site for why `continue` would be wrong
        there). A caller that drops this call at one site silently stops
        warning/recording drift for that site while the other three keep
        working — see docs/tomo/scripts/inbox-triage.md for the WHY and
        tests/test_inbox_triage_wire_cache.py / tests/test_inbox_triage.py
        for the per-site tests this guards.
        """
        print(
            f"[inbox-triage] WARNING: wire sibling read failed for "
            f"{vault_path}: {error_text(exc)}",
            file=sys.stderr,
        )
        drift_indicators.append({
            "path": vault_path,
            "type": "wire_sibling_unreadable",
            "detail": error_text(exc),
        })

    tagged_pending: list[tuple[dict, str]] = []
    for doc in pending_approval_hits:
        doc_type = _get_doc_type(doc)
        if not doc_type:
            print(
                f"[inbox-triage] WARNING: unknown doc_type for {doc.get('path', '?')}",
                file=sys.stderr,
            )
            continue
        if doc_type == "review":
            # spec 045 ADR-10: the /review document is the user's editing
            # surface, not a Pass-2 input — skipped before any read, silently.
            continue
        tagged_pending.append((doc, doc_type))
    for doc in pending_accept_hits:
        doc_type = _get_doc_type(doc) or "moc-proposal"
        tagged_pending.append((doc, doc_type))

    for doc, doc_type in tagged_pending:
        vault_path = doc["path"]
        filename = _filename_from_path(vault_path)

        try:
            result = client.read_note(vault_path)
        except KadoError as exc:
            print(
                f"[inbox-triage] WARNING: kado-read failed for {vault_path}: {error_text(exc)}",
                file=sys.stderr,
            )
            drift_indicators.append({
                "path": vault_path,
                "type": "missing_source",
                "detail": error_text(exc),
            })
            continue

        body = result.get("content", "")

        # Cache the body
        cache_path = cache_dir / filename
        cache_path.write_text(body, encoding="utf-8")

        checksum = _compute_checksum(body)
        manifest[filename] = {
            "vault_path": vault_path,
            "checksum": checksum,
            "cached_at": datetime.datetime.now(
                datetime.timezone.utc
            ).isoformat(),
        }

        cache_path_str = str(cache_path)

        # Check approval
        approved = False
        garden_wire_cache: str | None = None
        if doc_type in ("suggestions", "suggestions-fan"):
            approved = is_approved(body)
        elif doc_type == "moc-proposal":
            approved = bool(_RE_ACCEPT.search(body))
        elif doc_type == "garden-audit":
            # ADR-1 (spec 030, revised) + Q1 (Tomo-Editor): garden-audit is picked
            # up when EITHER the markdown "- [x] Approved" box is ticked (human
            # channel, .md-only users) OR the wire carries top-level
            # "approved: true" (the Tomo-Editor's JSON-side gate). Cache the wire
            # sibling first so we can read its approve flag, then reuse the cached
            # path in the approved branch. Per-finding Apply ticks + the wire
            # digest still drive WHICH fixes apply (garden-audit-parser, Pass-2).
            try:
                garden_wire_cache = _cache_wire_sibling_counted(vault_path)
            except KadoError as exc:
                _warn_and_drift(vault_path, exc)
                approved = False
            else:
                approved = is_approved(body) or _wire_approved(
                    garden_wire_cache
                )
                # Suggest-before-approve gate (2026-07-24): even when approved, do NOT
                # apply while suggestions the user requested have not been generated —
                # applying would silently skip those candidates. Mainly protects the
                # .md-only path (no editor to block the approve). Once --suggest runs,
                # the pending signal clears and the doc applies on the next /inbox.
                if approved and _garden_suggest_pending(body, garden_wire_cache):
                    print(
                        f"[triage] garden-audit {vault_path!r}: approved but "
                        "suggestions still pending — run `/garden-audit --suggest` "
                        "first; skipping apply.",
                        file=sys.stderr,
                    )
                    approved = False

        if approved:
            entry = {
                "path": vault_path,
                "modified": str(doc.get("modified", "")),
                "cache_path": cache_path_str,
            }
            if doc_type == "suggestions":
                try:
                    wire_cache = _cache_page_wire(vault_path, body)
                except KadoError as exc:
                    _warn_and_drift(vault_path, exc)
                    continue
                edited_wire = None
                if wire_cache:
                    entry["wire_cache_path"] = wire_cache
                    edited_wire = _load_edited_wire(wire_cache, body)
                # ADR-026 D1: an edited wire is authoritative — extract force-atomic
                # items from the JSON and IGNORE the markdown body (Hashi's minimal
                # envelope has no Force-Atomic checkboxes). Unedited/absent → markdown.
                if edited_wire is not None:
                    force_atomic_items.extend(
                        _extract_fan_items_from_wire(
                            edited_wire, vault_path, inbox_index
                        )
                    )
                else:
                    force_atomic_items.extend(
                        _extract_fan_items(body, vault_path, inbox_index)
                    )
                approved_suggestions.append(entry)
            elif doc_type == "suggestions-fan":
                # ADR-026: cache the fan wire sibling too, so a Hashi-edited fan doc
                # resolves JSON-only in Pass-2 (standalone-fan path). Fan docs carry
                # no force-atomic re-opt-in, so extraction stays markdown here.
                try:
                    wire_cache = _cache_page_wire(vault_path, body)
                except KadoError as exc:
                    _warn_and_drift(vault_path, exc)
                    continue
                if wire_cache:
                    entry["wire_cache_path"] = wire_cache
                force_atomic_items.extend(
                    _extract_fan_items(body, vault_path, inbox_index)
                )
                approved_fan.append(entry)
            elif doc_type == "moc-proposal":
                approved_moc_proposals.append(entry)
            elif doc_type == "garden-audit":
                # The wire is the STRUCTURE source (spec 030 two-artifact split) —
                # garden-audit-parser ALWAYS reads it, joined to the markdown
                # decisions by F-id. The sibling was cached above (for the wire
                # approve-gate); reuse that path and set wire_cache_path
                # UNCONDITIONALLY so the conductor always passes --wire; the render
                # always writes the sibling, so this resolves in normal operation.
                if not garden_wire_cache:
                    print(
                        f"warning: garden-audit doc {vault_path!r} has no wire "
                        "sibling — parser will emit empty confirmed_items",
                        file=sys.stderr,
                    )
                entry["wire_cache_path"] = garden_wire_cache
                approved_garden_audits.append(entry)
        else:
            pending_approval.append({
                "path": vault_path,
                "doc_type": doc_type,
                "message": f"Awaiting user approval ({doc_type})",
            })

    # When --force-pass2: read + cache terminal-approved docs so the conductor
    # can re-synthesize instructions for any that have no covering instructions doc.
    if force_pass2 and terminal_approved_hits:
        # Build set of paths already in approved buckets (from pending-approval flow)
        already_approved = {d["path"] for d in approved_suggestions + approved_fan}
        for doc in terminal_approved_hits:
            vault_path = doc["path"]
            if vault_path in already_approved:
                continue
            doc_type = _get_doc_type(doc)
            if doc_type not in ("suggestions", "suggestions-fan"):
                continue
            filename = _filename_from_path(vault_path)
            try:
                result = client.read_note(vault_path)
            except KadoError as exc:
                print(
                    f"[inbox-triage] WARNING: kado-read failed for {vault_path}: {error_text(exc)}",
                    file=sys.stderr,
                )
                drift_indicators.append({
                    "path": vault_path,
                    "type": "missing_source",
                    "detail": error_text(exc),
                })
                continue
            body = result.get("content", "")
            cache_path = cache_dir / filename
            cache_path.write_text(body, encoding="utf-8")
            checksum = _compute_checksum(body)
            manifest[filename] = {
                "vault_path": vault_path,
                "checksum": checksum,
                "cached_at": datetime.datetime.now(
                    datetime.timezone.utc
                ).isoformat(),
            }
            entry = {
                "path": vault_path,
                "modified": str(doc.get("modified", "")),
                "cache_path": str(cache_path),
            }
            try:
                wire_cache = _cache_page_wire(vault_path, body)
            except KadoError as exc:
                _warn_and_drift(vault_path, exc)
                continue
            if wire_cache:
                entry["wire_cache_path"] = wire_cache
            (approved_suggestions if doc_type == "suggestions" else approved_fan).append(entry)

    # Write manifest
    manifest_path = cache_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return (
        approved_suggestions,
        approved_fan,
        approved_moc_proposals,
        approved_garden_audits,
        force_atomic_items,
        pending_approval,
        drift_indicators,
        manifest,
    )


# ---------------------------------------------------------------------------
# discover — main entry point for steps 1-6
# ---------------------------------------------------------------------------

def _calls_between(before: int | None, after: int | None) -> int:
    """Round trips a client made between two snapshots of its own counter.

    Returns 0 when either snapshot is missing — a client that keeps no count
    leaves the stage unmeasured rather than aborting the run.
    """
    if before is None or after is None:
        return 0
    return max(0, after - before)


def discover(
    client,
    inbox_path: str,
    *,
    output_dir: str = "tomo-tmp",
    force_pass1: bool = False,
    force_pass2: bool = False,
    force_all: bool = False,
    recover: bool = False,
    registry_dir: Path | str | None = None,
) -> TriageState:
    """Execute steps 1-6 of the triage algorithm.

    Parameters
    ----------
    client:      Initialised KadoClient (or compatible fake).
    inbox_path:  Vault-relative inbox path (e.g. "100 Inbox/").
    output_dir:  Local directory for cache files.
    force_pass1: Flag passed through to T2.2.
    force_pass2: Flag passed through to T2.2 (coverage/drift-respecting Pass 2).
    force_all:   --force sledgehammer: ignore coverage/drift; also re-suggest
                 already-captured items (folds captured_hits into new_sources).
    recover:     Flag passed through to T2.2.

    Returns
    -------
    TriageState with all fields populated.
    """
    inbox_path = inbox_path.rstrip("/") + "/"

    # spec 034 T6.1: the run's cost is observed, never declared. Three
    # snapshots of the client's own round-trip counter bracket the two fixed
    # stages, so the recorded figures move when the call sites move. A client
    # that keeps no count leaves both checkpoints at 0 — an unmeasured run,
    # never a failed one.
    calls_at_start = observed_call_count(client)

    # Step 2: discover files — ONE recursive listDir, the run's only inbox
    # listing (ADR-3, spec 034).
    all_files, audio_files, md_files = discover_files(client, inbox_path)

    # Step 2b: attachment index (ADR-1) over that same listing — no call of
    # its own. Purely internal: resolution (step 2c) consumes it within this
    # same call, so nothing is persisted.
    attachment_index = build_attachment_index(all_files)

    # Step 2c: extraction + resolution (ADR-2, corrected). listNotes' own
    # metadataCache — not attachment_index.extract_attachment_embeds' regex —
    # supplies embed targets: inbox-triage never has a note body to run a
    # regex against (only the analyst subagent reads bodies, invisible to
    # this script), and the metadataCache has no fenced-code-block blind
    # spot. One call, independent of note/embed count (CON-4). Persisted to
    # <output_dir>/resolved-attachments.json, keyed by source path — the
    # reducer runs as a separate, later process (after the analyst) and has
    # no other way to receive this; routing-plan.json's fresh_sources[] is
    # the wrong join point (the reducer never reads it, and fresh_sources'
    # membership tracks newness, not attachment presence).
    attachment_resolutions = resolve_inbox_attachments(client, inbox_path, attachment_index)
    calls_after_base = observed_call_count(client)
    try:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        (Path(output_dir) / "resolved-attachments.json").write_text(
            json.dumps(attachment_resolutions), encoding="utf-8"
        )
    except OSError as exc:
        print(
            f"[inbox-triage] WARNING: could not write resolved-attachments.json: {exc}",
            file=sys.stderr,
        )

    # Step 3: query frontmatter
    (pending_approval_hits, pending_accept_hits, captured_hits,
     instructions_hits, approved_hits, accepted_hits, rendered_hits) = (
        query_frontmatter(client, inbox_path)
    )
    calls_after_frontmatter = observed_call_count(client)
    base_kado_calls = _calls_between(calls_at_start, calls_after_base)
    frontmatter_kado_calls = _calls_between(calls_after_base, calls_after_frontmatter)

    # Step 3b: enrich instructions hits with real frontmatter — byFrontmatter
    # returns {} so tomo.sources is invisible to coverage/drift otherwise (#74).
    enrich_instructions_frontmatter(client, instructions_hits)

    # Step 4: compute new sources
    new_sources = compute_new_sources(
        md_files, pending_approval_hits, pending_accept_hits,
        captured_hits, instructions_hits, approved_hits, accepted_hits,
        rendered=rendered_hits,
    )
    # --force re-suggests already-captured items too (Pass 1 redo): fold them
    # into new_sources so determine_action routes to "suggest" (#78). Skip when
    # --force is combined with --pass2 — that's a synthesize-only redo and must
    # not re-intake captured sources.
    if force_all and not force_pass2 and captured_hits:
        seen = {s["path"] for s in new_sources}
        new_sources = new_sources + [
            h for h in captured_hits if h.get("path") and h["path"] not in seen
        ]

    # Step 4b: resolve new sources against the tag-handler registry (T2.1).
    # AC-5: load_registry returns [] for a missing/empty dir → short-circuit
    # BEFORE any per-source frontmatter read, so an empty registry makes ZERO
    # extra Kado calls and emits no handled[].
    resolved_registry_dir = (
        registry_dir if registry_dir is not None else _DEFAULT_REGISTRY_DIR
    )
    # Defensive: a MISSING registry dir silently disables ALL tag-handler routing
    # (captures fall through to fresh_sources and get treated as normal notes).
    # That silence cost a full debugging round once — warn loudly instead. An
    # existing-but-empty dir is a legitimate no-handlers state and stays quiet.
    if new_sources and not Path(resolved_registry_dir).is_dir():
        print(
            f"[inbox-triage] WARNING: tag-handler registry dir not found "
            f"({resolved_registry_dir}) — tag-handler routing is DISABLED; "
            f"{len(new_sources)} new source(s) will be treated as normal notes. "
            f"Pass --registry-dir <instance>/config/tag-handlers.",
            file=sys.stderr,
        )
    registry = load_registry(resolved_registry_dir)
    handled: list[dict] = []
    handled_paths: set[str] = set()
    # ADR-4 (spec 031): resolve_handlers reads one read_frontmatter per
    # new_source, unconditionally, when the registry is non-empty (AC-5: zero
    # reads when it's empty). handled/handled_paths staying empty cannot
    # distinguish "registry empty, no reads" from "registry non-empty, no
    # matches" — so this count is tracked explicitly here, at the only point
    # that knows which case applies, rather than reconstructed from state.
    tag_handler_reads = 0
    if registry:
        handled, handled_paths = resolve_handlers(client, new_sources, registry)
        tag_handler_reads = len(new_sources)

    # Step 5: check audio
    has_audio = check_audio(audio_files, md_files)

    # Step 6: read approval state and cache
    # ADR-4: _cache_wire_sibling (read_file_bytes) has four call sites inside
    # read_approval_state, gated by doc_type/approval-state combinations that
    # state's aggregate buckets cannot reconstruct after the fact (e.g. an
    # UNAPPROVED garden-audit doc still triggers its wire pre-check, but never
    # lands in approved_garden_audits). Counted at the true call sites via
    # this mutable counter instead.
    wire_sibling_counter = [0]
    (
        approved_suggestions,
        approved_fan,
        approved_moc_proposals,
        approved_garden_audits,
        force_atomic_items,
        pending_approval,
        drift_indicators,
        manifest,
    ) = read_approval_state(
        client, pending_approval_hits, pending_accept_hits, output_dir,
        terminal_approved_hits=approved_hits,
        force_pass2=force_pass2 or force_all,
        call_counter=wire_sibling_counter,
        inbox_index=attachment_index,
    )
    wire_sibling_reads = wire_sibling_counter[0]

    return TriageState(
        inbox_path=inbox_path,
        all_files=all_files,
        audio_files=audio_files,
        md_files=md_files,
        pending_approval_hits=pending_approval_hits,
        pending_accept_hits=pending_accept_hits,
        captured_hits=captured_hits,
        instructions_hits=instructions_hits,
        attachment_index=attachment_index,
        new_sources=new_sources,
        has_audio=has_audio,
        approved_suggestions=approved_suggestions,
        approved_fan=approved_fan,
        approved_moc_proposals=approved_moc_proposals,
        approved_garden_audits=approved_garden_audits,
        force_atomic_items=force_atomic_items,
        pending_approval=pending_approval,
        drift_indicators=drift_indicators,
        manifest=manifest,
        terminal_approved_hits=approved_hits,
        handled=handled,
        handled_paths=handled_paths,
        tag_handler_reads=tag_handler_reads,
        wire_sibling_reads=wire_sibling_reads,
        base_kado_calls=base_kado_calls,
        frontmatter_kado_calls=frontmatter_kado_calls,
        force_pass1=force_pass1,
        force_pass2=force_pass2,
        force_all=force_all,
        recover=recover,
    )


# ---------------------------------------------------------------------------
# Step 7: compute coverage
# ---------------------------------------------------------------------------

def compute_coverage(
    state: TriageState, drifted_paths: set[str] | None = None,
) -> tuple[set[str], set[str]]:
    """Determine which approved docs are already covered by instructions.

    Returns (covered_paths, to_process) where to_process = approved - covered.

    A source whose path is in ``drifted_paths`` (its content changed since the
    covering instructions were generated) is NOT counted as covered — it must be
    re-synthesized. So to_process = uncovered ∪ drifted (#78-A).
    """
    drifted_paths = drifted_paths or set()
    covered_paths: set[str] = set()
    for instr_doc in state.instructions_hits:
        tomo = (instr_doc.get("frontmatter") or {}).get("tomo") or {}
        for source in tomo.get("sources") or []:
            path = source.get("path")
            if path and path not in drifted_paths:
                covered_paths.add(path)

    approved_paths = set()
    for bucket in (
        state.approved_suggestions,
        state.approved_fan,
        state.approved_moc_proposals,
        state.approved_garden_audits,
    ):
        for doc in bucket:
            approved_paths.add(doc["path"])

    to_process = approved_paths - covered_paths
    return covered_paths, to_process


def _filter_approved_to_work(state: TriageState, to_process: set[str]) -> None:
    """Trim the approved buckets to docs that still need synthesis (#78-A).

    After a coverage+drift pass, ``to_process`` holds exactly the approved docs
    that are uncovered or content-drifted. Keep only those in the synthesize
    work-list so a coverage-respecting ``--pass2`` doesn't re-render an
    already-applied set. Mutates state in place; ``--force`` callers skip this.
    """
    state.approved_suggestions = [
        d for d in state.approved_suggestions if d.get("path") in to_process
    ]
    state.approved_fan = [
        d for d in state.approved_fan if d.get("path") in to_process
    ]
    state.approved_moc_proposals = [
        d for d in state.approved_moc_proposals if d.get("path") in to_process
    ]
    state.approved_garden_audits = [
        d for d in state.approved_garden_audits if d.get("path") in to_process
    ]


# ---------------------------------------------------------------------------
# Step 8: detect drift
# ---------------------------------------------------------------------------

def detect_drift(
    state: TriageState,
    manifest: dict,
    cache_dir: Path,
) -> list[dict]:
    """Compare cached body checksums against instructions sources[].checksum.

    Returns list of drift indicator dicts for checksum mismatches.
    """
    # Build reverse lookup: vault_path → manifest filename
    vault_to_filename: dict[str, str] = {}
    for filename, entry in manifest.items():
        vault_to_filename[entry["vault_path"]] = filename

    drift_indicators: list[dict] = []

    for instr_doc in state.instructions_hits:
        tomo = (instr_doc.get("frontmatter") or {}).get("tomo") or {}
        for source in tomo.get("sources") or []:
            source_path = source.get("path", "")
            recorded_checksum = source.get("checksum")
            if not source_path or not recorded_checksum:
                continue

            filename = vault_to_filename.get(source_path)
            if not filename:
                continue

            cached_file = cache_dir / filename
            if not cached_file.exists():
                continue

            body = cached_file.read_text(encoding="utf-8")
            current_checksum = _compute_checksum(body)

            if current_checksum != recorded_checksum:
                drift_indicators.append({
                    "path": source_path,
                    "type": "checksum_mismatch",
                    "detail": (
                        f"recorded={recorded_checksum} "
                        f"current={current_checksum}"
                    ),
                })

    return drift_indicators


# ---------------------------------------------------------------------------
# Step 8b: detect orphaned state
# ---------------------------------------------------------------------------

def detect_orphaned_state(state: TriageState) -> list[dict]:
    """Flag captured source items whose downstream docs have all vanished.

    mark-captured writes tomo.state=captured only after a suggestions doc was
    written, so captured items normally have a surviving downstream doc
    (pending-approval suggestion → approved → instructions). When captured
    items exist but every downstream bucket is empty, the suggestions/
    instructions docs were lost (e.g. deleted before approval) and the Pass-1
    analysis is stranded — triage would otherwise route to idle and the loss
    would be silent.

    Advisory only: this reuses the buckets already fetched (no extra Kado
    calls) and emits a single aggregate indicator. It cannot distinguish a
    genuinely orphaned run from a fully-applied batch that was archived while
    its captured source items still linger in the inbox (source items have a
    single terminal state and Tomo never moves them out), so the detail wording
    leaves that to the user and the indicator never changes the routed action.
    """
    downstream = (
        state.pending_approval
        + state.approved_suggestions
        + state.approved_fan
        + state.approved_moc_proposals
        + state.approved_garden_audits
        + state.instructions_hits
        + state.terminal_approved_hits
    )
    if not state.captured_hits or downstream:
        return []

    n = len(state.captured_hits)
    plural = "s" if n != 1 else ""
    return [{
        "path": state.inbox_path,
        "type": "orphaned_state",
        "detail": (
            f"{n} captured source item{plural} but no surviving "
            f"suggestion/instruction docs — run /inbox --recover to reprocess "
            f"if you did not already apply and archive them"
        ),
    }]


# ---------------------------------------------------------------------------
# Step 9: determine action
# ---------------------------------------------------------------------------

def determine_action(
    state: TriageState,
    to_process: set[str],
) -> tuple[str, list[str]]:
    """Priority-ordered action determination. First match wins.

    Returns (action, idle_reasons). idle_reasons is non-empty only
    when action == 'idle'.
    """
    # --force is a MODIFIER (#78): combine it with a phase, or use it alone.
    #   --pass1          → suggest phase, new sources only
    #   --pass1 --force  → suggest phase, captured folded into new_sources (redo all)
    #   --pass2          → synthesize phase, coverage/drift-respecting (only changed)
    #   --pass2 --force  → synthesize phase, ALL approved (ignore coverage)
    #   --force          → full rebuild: re-suggest (incl captured) then synthesize

    # 1. --pass1 (suggest phase). The captured-fold under --force happens upstream
    #    in discover(), so this branch is identical for --pass1 and --pass1 --force.
    if state.force_pass1:
        return "suggest", []

    # 2. --pass2 (synthesize phase; skips transcribe/suggest). Coverage/drift-
    #    respecting by default → synthesize only uncovered/drifted, else idle.
    #    With --force, synthesize ALL approved (the work-list is left untrimmed
    #    upstream), so it fires even when everything is covered.
    if state.force_pass2:
        if state.force_all or to_process:
            return "synthesize", []
        return "idle", _build_idle_reasons(state, to_process)

    # 3. --force with no explicit phase: full rebuild. Re-suggest first when there
    #    are sources (captured folded in), otherwise re-synthesize all approved.
    if state.force_all:
        if state.new_sources:
            return "suggest", []
        if (
            state.approved_suggestions
            or state.approved_fan
            or state.approved_moc_proposals
            or state.approved_garden_audits
        ):
            return "synthesize", []

    # 4. has_audio
    if state.has_audio:
        return "transcribe", []

    # 5. force_atomic_items AND NOT fan_doc_exists
    fan_doc_exists = (
        len(state.approved_fan) > 0
        or any(
            d.get("doc_type") == "suggestions-fan"
            for d in state.pending_approval
        )
    )
    if state.force_atomic_items and not fan_doc_exists:
        return "fan-resolve", []

    # 6. to_process non-empty
    if to_process:
        return "synthesize", []

    # 7. --recover with captured items
    if state.recover and state.captured_hits:
        return "suggest", []

    # 8. new_sources present
    if state.new_sources:
        return "suggest", []

    # 9. idle
    idle_reasons = _build_idle_reasons(state, to_process)
    return "idle", idle_reasons


def _build_idle_reasons(
    state: TriageState, to_process: set[str],
) -> list[str]:
    """Produce human-readable reasons for why action is idle."""
    reasons: list[str] = []
    if not state.new_sources:
        reasons.append("No new source files in inbox")
    if not state.pending_approval:
        reasons.append("No pending approvals")
    if not to_process:
        reasons.append(
            "All approved items already covered by existing instructions"
        )
    return reasons


# ---------------------------------------------------------------------------
# Step 10: build routing plan
# ---------------------------------------------------------------------------

def build_routing_plan(
    state: TriageState,
    action: str,
    to_process: set[str],
    drift_indicators: list[dict],
    idle_reasons: list[str],
    metrics: dict,
) -> dict:
    """Assemble routing-plan dict matching routing-plan.schema.json."""
    # --recover treats captured items as fresh (T2.2). The decision tree flips
    # the action to "suggest" on `recover and captured_hits`, but the conductor
    # dispatches `fresh_sources[]` only — so captured items must be folded in
    # here too, or recover fires with an empty dispatch list (bug: 2026-06-09).
    # new_sources and captured_hits are disjoint by construction
    # (compute_new_sources excludes every frontmatter bucket), but dedupe by path
    # defensively so a future overlap can't double-dispatch an item.
    dispatch_sources = list(state.new_sources)
    if state.recover:
        seen = {s["path"] for s in dispatch_sources}
        dispatch_sources += [h for h in state.captured_hits if h["path"] not in seen]
    # Tag-handler claimed items (T2.1) leave the generic suggest lane.
    if state.handled_paths:
        dispatch_sources = [
            s for s in dispatch_sources if s["path"] not in state.handled_paths
        ]
    plan = {
        "action": action,
        "timestamp": datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat().replace("+00:00", "Z"),
        "inbox_path": state.inbox_path,
        "fresh_sources": [
            {"path": s["path"], "modified": str(s.get("modified", ""))}
            for s in dispatch_sources
        ],
        "has_audio": state.has_audio,
        "approved_suggestions": state.approved_suggestions,
        "approved_fan": state.approved_fan,
        "approved_moc_proposals": state.approved_moc_proposals,
        "approved_garden_audits": state.approved_garden_audits,
        "force_atomic_items": state.force_atomic_items,
        "pending_approval": state.pending_approval,
        "idle_reasons": idle_reasons,
        "drift_indicators": drift_indicators,
        "skip_stems": [],
        "metrics": metrics,
    }
    # AC-5: omit the handled key entirely when nothing matched — an empty
    # handled:[] would validate but breaks byte-identity with a pre-024 run.
    if state.handled:
        plan["handled"] = state.handled
    return plan


# ---------------------------------------------------------------------------
# Discovery-cache staleness (#36 / F-21)
# ---------------------------------------------------------------------------

# The discovery cache (config/discovery-cache.yaml) is rebuilt by /explore-vault,
# never by /inbox — so an /inbox run can silently rely on a months-old vault map.
DISCOVERY_CACHE_STALE_DAYS = 7

# spec 034 T6.1: actions whose cost-history entry is appended DOWNSTREAM, by
# the step that runs after the reducer. Their entries carry the reducer's
# destination-folder counts, which do not exist yet when triage finishes.
# Appending here as well would write an incomplete entry beside the real one —
# the one trap in this task that fails loudly instead of silently.
DOWNSTREAM_COST_ENTRY_ACTIONS = frozenset({"suggest", "fan-resolve"})


def discovery_cache_staleness_drift(
    cache_path: Path,
    stale_days: int = DISCOVERY_CACHE_STALE_DAYS,
    now: "datetime.datetime | None" = None,
) -> "dict | None":
    """Return a `stale_cache` drift indicator when the discovery cache's
    `last_scan` is older than `stale_days`, else None.

    Fail-open: a missing, unreadable, malformed, timestamp-less, or future-dated
    cache yields NO warning. A fresh install mid-setup (no cache yet) must not be
    nagged; only a genuinely old scan is surfaced. The conductors already surface
    drift_indicators to the user ("surface each warning but continue").
    """
    try:
        raw = cache_path.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        import yaml
        data = yaml.safe_load(raw)
    except Exception:  # noqa: BLE001 — malformed cache: no warning, never crash
        return None
    ts = data.get("last_scan") if isinstance(data, dict) else None
    if not isinstance(ts, str):
        return None
    try:
        scanned = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if scanned.tzinfo is None:
        scanned = scanned.replace(tzinfo=datetime.timezone.utc)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    age_days = (now - scanned).total_seconds() / 86400
    if age_days <= stale_days:  # fresh, or future-dated (clock skew) → no warning
        return None
    return {
        "path": str(cache_path),
        "type": "stale_cache",
        "detail": (
            f"Vault discovery map is {int(age_days)} days old "
            f"(last scan {ts}); run /explore-vault to refresh it."
        ),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Deterministic inbox triage for /inbox routing."
    )
    p.add_argument(
        "--inbox-path", default=None,
        help="Vault-relative inbox folder (default: from vault-config.yaml)",
    )
    p.add_argument(
        "--pass1", "--force-pass1", dest="force_pass1",
        action="store_true", default=False,
        help="Run Pass 1 (suggest), coverage/drift-respecting",
    )
    p.add_argument(
        "--pass2", "--force-pass2", dest="force_pass2",
        action="store_true", default=False,
        help="Run Pass 2 (synthesize), coverage/drift-respecting — only "
             "re-synthesizes uncovered or content-changed approved docs",
    )
    p.add_argument(
        "--force", action="store_true", default=False,
        help="Sledgehammer: ignore coverage/drift and redo everything, "
             "including re-suggesting already-captured items (Pass 1)",
    )
    p.add_argument(
        "--recover", action="store_true", default=False,
        help="Treat captured as fresh",
    )
    p.add_argument(
        "--output-dir", default="tomo-tmp",
        help="Output directory (default: tomo-tmp)",
    )
    p.add_argument(
        "--registry-dir", default=None,
        help="Tag-handler registry directory (default: cwd-relative "
             "config/tag-handlers, correct for the instance runtime; override "
             "for host/test runs)",
    )
    p.add_argument(
        "--discovery-cache", default="config/discovery-cache.yaml",
        help="Discovery-cache path for the staleness warning (#36; cwd-relative "
             "default, correct for the instance runtime).",
    )
    p.add_argument(
        "--cost-history", default=DEFAULT_HISTORY_PATH,
        help=f"Cost-history JSONL to append to (default: {DEFAULT_HISTORY_PATH}; "
             f"cwd-relative, correct for the instance runtime).",
    )
    p.add_argument(
        "--stale-cache-days", type=int, default=DISCOVERY_CACHE_STALE_DAYS,
        help=f"Warn when the discovery cache is older than N days "
             f"(default {DISCOVERY_CACHE_STALE_DAYS}).",
    )
    return p


def _validate_routing_plan(plan: dict) -> None:
    """Validate routing plan against schema. Raises SystemExit(2) on failure."""
    import jsonschema

    schema_path = SCRIPT_DIR.parent / "schemas" / "routing-plan.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    try:
        jsonschema.validate(instance=plan, schema=schema)
    except jsonschema.ValidationError as exc:
        print(
            f"ERROR: routing-plan schema validation failed: {exc.message}",
            file=sys.stderr,
        )
        raise SystemExit(2)


def main(
    argv: list[str] | None = None,
    client_factory=None,
) -> int:
    """CLI entry point. Returns exit code.

    Parameters
    ----------
    argv:           Command-line args (default: sys.argv[1:]).
    client_factory: Callable returning a KadoClient (for testing).
    """
    args = _build_arg_parser().parse_args(argv)

    try:
        inbox_path = resolve_inbox_path(args.inbox_path)
    except InboxSettingError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

    factory = client_factory or KadoClient
    try:
        client = factory()
    except KadoError as exc:
        print(f"ERROR: Kado client init failed: {error_text(exc)}", file=sys.stderr)
        raise SystemExit(1)

    output_dir = Path(args.output_dir)

    t_start = time.perf_counter()

    try:
        state = discover(
            client,
            inbox_path,
            output_dir=args.output_dir,
            force_pass1=args.force_pass1,
            force_pass2=args.force_pass2,
            force_all=args.force,
            recover=args.recover,
            registry_dir=args.registry_dir,
        )
    except KadoError as exc:
        print(f"ERROR: Triage of {inbox_path!r} failed: {error_text(exc)}", file=sys.stderr)
        raise SystemExit(1)

    t_discover = time.perf_counter()

    # Step 8: drift (computed BEFORE coverage — a drifted source is not covered)
    cache_dir = output_dir / "inbox-cache"
    new_drift = detect_drift(state, state.manifest, cache_dir)
    # Step 8b: orphaned-state consistency check (reuses already-fetched buckets)
    all_drift = state.drift_indicators + new_drift + detect_orphaned_state(state)
    # Step 8c: discovery-cache staleness (#36) — warn once per run when the vault
    # map is old. Fail-open (no cache / malformed → no warning).
    stale_drift = discovery_cache_staleness_drift(
        Path(args.discovery_cache), args.stale_cache_days
    )
    if stale_drift is not None:
        all_drift = all_drift + [stale_drift]
    drifted_paths = {
        d["path"] for d in all_drift if d.get("type") == "checksum_mismatch"
    }

    # Step 7: coverage (drift-aware) + trim the synthesize work-list so the
    # conductor only re-processes docs that need it. --force keeps everything.
    covered_paths, to_process = compute_coverage(state, drifted_paths)
    if not state.force_all:
        _filter_approved_to_work(state, to_process)

    # Step 9: action
    action, idle_reasons = determine_action(state, to_process)

    t_end = time.perf_counter()
    total_ms = round((t_end - t_start) * 1000, 1)
    discover_ms = round((t_discover - t_start) * 1000, 1)

    metrics = {
        "total_ms": total_ms,
        "discover_ms": discover_ms,
        "kado_calls": _count_kado_calls(state),
        "docs_cached": len(state.manifest),
        # spec 034 T6.1: carried so the downstream cost-history step reads one
        # definition of each figure rather than re-deriving its own.
        "item_count": len(state.md_files),
        "base_kado_calls": state.base_kado_calls,
    }

    # Step 10: build routing plan
    plan = build_routing_plan(
        state=state,
        action=action,
        to_process=to_process,
        drift_indicators=all_drift,
        idle_reasons=idle_reasons,
        metrics=metrics,
    )

    # Validate against schema
    _validate_routing_plan(plan)

    # Write routing-plan.json
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_path = output_dir / "routing-plan.json"
    plan_path.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Step 11: record what this run cost (spec 034 T6.1, F9).
    # suggest/fan-resolve defer to the downstream step so their entry can carry
    # the reducer's destination-folder counts; the three actions that terminate
    # here still spend base and byFrontmatter calls, and a history that omits
    # them cannot show what idling costs. The folder fields stay ABSENT on these
    # paths — zero would assert a measurement nobody took.
    if action not in DOWNSTREAM_COST_ENTRY_ACTIONS:
        append_entry(
            build_entry(
                run_id=generate_run_id(),
                action=action,
                item_count=metrics["item_count"],
                base_kado_calls=metrics["base_kado_calls"],
                total_kado_calls=metrics["kado_calls"],
            ),
            args.cost_history,
        )

    # Step 12: metrics on stderr
    print(
        f"[inbox-triage] {action} in {total_ms}ms — "
        f"md={len(state.md_files)} audio={len(state.audio_files)} "
        f"new={len(state.new_sources)} "
        f"to_process={len(to_process)} "
        f"approved_sugg={len(state.approved_suggestions)} "
        f"approved_fan={len(state.approved_fan)} "
        f"approved_moc={len(state.approved_moc_proposals)} "
        f"fan_items={len(state.force_atomic_items)} "
        f"pending={len(state.pending_approval)} "
        f"drift={len(all_drift)} "
        f"kado_calls={metrics['kado_calls']} "
        f"docs_cached={metrics['docs_cached']}",
        file=sys.stderr,
    )

    return 0


def _count_kado_calls(state: TriageState) -> int:
    """Estimate Kado call count from state (ADR-4, spec 031, corrected).

    The two fixed stages are OBSERVED, not declared (spec 034 T6.1): the base
    (the one recursive listDir that feeds both the partition and the attachment
    index — ADR-3, spec 034 — and the listNotes(fields=["links"]) embed
    extraction, ADR-2 corrected) and the byFrontmatter query set, each read off
    the client's own round-trip counter at a boundary inside discover(). A
    literal for either would keep reporting the same number through a change
    that reintroduced a listing or a query. On top of those, N per-item reads:

      - instructions_frontmatter_reads: one read_frontmatter per instructions
        hit (enrich_instructions_frontmatter) — an unconditional loop, so
        len(instructions_hits) counts call ATTEMPTS correctly even when one
        fails.
      - tag_handler_reads: one read_frontmatter per new source, made only
        when the tag-handler registry is non-empty (resolve_handlers) — set
        explicitly in discover(), since handled/handled_paths staying empty
        cannot distinguish "registry empty" from "registry non-empty, no
        matches".
      - wire_sibling_reads: one read_file_bytes per _cache_wire_sibling call
        (four call sites in read_approval_state — an unapproved garden-audit
        doc still triggers its wire pre-check) — set explicitly via the
        call_counter threaded through read_approval_state.
      - body_reads: one read_note per pending/accepted doc that lands in one
        of the five buckets below. Known approximation, unchanged by this
        fix: a read_note that raises KadoError makes a real call but lands
        in none of these buckets, so a mid-run read failure still
        under-counts by one per failure.
    """
    body_reads = (
        len(state.approved_suggestions)
        + len(state.approved_fan)
        + len(state.approved_moc_proposals)
        + len(state.approved_garden_audits)
        + len(state.pending_approval)
    )
    return (
        state.base_kado_calls
        + state.frontmatter_kado_calls
        + len(state.instructions_hits)
        + state.tag_handler_reads
        + state.wire_sibling_reads
        + body_reads
    )


if __name__ == "__main__":
    sys.exit(main())
