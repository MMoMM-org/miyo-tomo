#!/usr/bin/env python3
# version: 0.73.0
"""instruction-render.py — Deterministic Pass-2 rendering.

Reads parsed suggestions (from suggestion-parser.py) and produces three outputs
in --output-dir:

  1. Rendered note files (one markdown file per note that has a template).
  2. `instructions.json` — the canonical, machine-readable instruction set
     consumed by Tomo Hashi. Contains every action derived from the suggestions.
  3. `instructions.md` — human-readable view, rendered deterministically from
     the JSON. No LLM assembly is involved.

`manifest.json` is also written (the list of rendered files) for backwards
compatibility with callers that expect it.

Usage:
  python3 scripts/instruction-render.py \\
    --suggestions tomo-tmp/parsed-suggestions.json \\
    --output-dir tomo-tmp/rendered \\
    --config config/vault-config.yaml

Exit codes:
  0 — all items rendered successfully
  1 — one or more items failed (partial output, both JSON+MD still written)
  2 — fatal error (no output)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

# ADR-2: caller-supplied profiles dir — mirrors moc-discovery.py so the flattened
# instance layout resolves correctly (never derived inside profile_conventions).
DEFAULT_PROFILES_DIR = SCRIPT_DIR.parent / "profiles"

from lib.doc_frontmatter import (  # noqa: E402
    FrontmatterMergeError,
    build_tomo_block,
    merge_tomo_block_into_markdown,
)
from lib.embed_rewrite import rewrite_attachment_embeds  # noqa: E402
from lib.attachment_plan import build_attachment_plan  # noqa: E402
from lib.basename_census import make_basename_census  # noqa: E402
from lib.vault_folder_lookup import VaultFolderLookup  # noqa: E402
from lib.profile_conventions import resolve_conventions  # noqa: E402
from lib.certain_deletions import SourceStates, withhold_uncertain_deletes  # noqa: E402
from lib import left_out  # noqa: E402
from lib.left_out_notices import dropped_source_notices, guard_notices, left_out_notices  # noqa: E402
from lib.new_moc_parents import made_parents, mocs_not_created  # noqa: E402
from lib.render_member_lines import MemberLines  # noqa: E402
from lib.kado_client import KadoClient, KadoError, observed_call_count  # noqa: E402,F401
from lib.cost_history import append_entry, build_entry  # noqa: E402
from lib.render_actions import (  # noqa: E402,F401
    _build_create_moc_actions,
    _build_delete_source_actions,
    _build_insert_under_marker_actions,
    _build_link_to_moc_actions,
    _build_move_note_actions,
    DEFAULT_ASSET_FOLDER,
    _dest_join,
    _disambiguate_filename,
    _load_tag_handler_groups,
    _marker_to_anchor_value,
    _validate_action_paths,
    _wikilink,
    assert_no_dangling_dependencies,
    build_actions,
    build_garden_audit_actions,
    contested_note_names,
    emit_up_preservation_actions,
    extract_first_up_marker,
    group_id,
    insert_links,
    claimed_rendered_files,
    make_folder_listing,
    manifest_without_withheld_staging,
    qualify_contested_moc_links,
    suppress_moves_for_unfiled_attachments,
    validate_destinations,
    withdraw_dependents,
    withdraw_linking_inserts,
)
from lib.render_helpers import (  # noqa: E402,F401
    WITHDRAWAL_GUARDS,
    _moc_stem,
    _stem,
    build_delete_withdrawal_reports,
    describe_withdrawal_cause,
    resolve_source_path,
)
from lib.render_io import note_body, read_source, read_template  # noqa: E402,F401
from lib.wire_version import wire_schema_version  # noqa: E402
from lib.render_md import (  # noqa: E402,F401
    SECTION_TITLES,
    _UPSTREAM_TYPES,
    _build_tomo_block_for_instructions,
    _compute_sha256,
    _md_section_for,
    _render_action_md,
    _render_skipped_asset_notice,
    _render_withdrawn_delete_notice,
    backfill_supporting_items_parents,
    render_instructions_md,
    unchecked_target_notices,
    withdrawn_delete_notices,
)
from lib.render_resolve import (  # noqa: E402,F401
    FOOTER_CALLOUTS,
    _emit_resolution_telemetry,
    _merge_new_section_links,
    _rewrite_existing_section_anchors,
    _serialize_new_sections,
    _strip_internal_link_fields,
    filter_missing_daily_notes,
    filter_missing_extension_targets,
    filter_missing_source_notes,
    filter_unappliable_relationships,
    filter_unresolvable_moc_links,
    resolve_section_names,
    resolve_target_moc_paths,
    unresolvable_link_reports,
)
from lib.supporting_items import (  # noqa: E402
    parse_supporting_items as _parse_supporting_items,
    union_supporting_items as _union_supporting_items,  # noqa: F401 — re-exported for tests
)


# ──────────────────────────────────────────────────────────────────────────────
# Config loading (T1.5 — one load, all fields resolved up front)
# ──────────────────────────────────────────────────────────────────────────────

CONFIG_DEFAULTS = {
    "concepts.inbox": "100 Inbox/",
    "concepts.asset": DEFAULT_ASSET_FOLDER,
    "concepts.calendar.granularities.daily.path": "Calendar/301 Daily/",
    "daily_log.heading": "Daily Log",
    "daily_log.heading_level": 2,
    "profile": None,
    # Fallback set of callout names Tomo treats as editable when the user
    # hasn't run /explore-vault yet. Config wins when present.
    "callouts.editable": ["connect", "blocks", "anchor"],
}


def load_tracker_fields(shared_ctx_path) -> dict[str, dict]:
    """Read {field_name: {syntax, section}} from shared-ctx.json.

    shared-ctx's `tracker_fields` is the vault config's `trackers:` already
    flattened by shared-ctx-builder, so this reads the derived artifact rather
    than duplicating that flattening (which also computes keywords and
    descriptions nothing here needs).

    Fail-open: a missing, unreadable, or shapeless file yields {}, which the
    emitter treats as "no configuration" and falls back to exactly the values
    it emitted before this existed. Pass 2 must not become unrunnable because
    a derived cache is absent.
    """
    path = Path(shared_ctx_path) if shared_ctx_path else None
    if not path or not path.exists():
        return {}
    try:
        ctx = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    if not isinstance(ctx, dict):
        return {}
    out: dict[str, dict] = {}
    for f in (ctx.get("daily_notes") or {}).get("tracker_fields", []) or []:
        if not isinstance(f, dict):
            continue
        name = (f.get("name") or "").strip()
        if not name:
            continue
        out[name] = {"syntax": f.get("syntax"), "section": f.get("section")}
    return out


def _get_dotted(data: dict, dotted: str):
    node = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def load_config(config_path: str) -> dict:
    """Load all config fields needed by instruction-render in a single read.

    Returns a flat dict with the fields listed in CONFIG_DEFAULTS. Missing
    fields fall back to defaults. Paths are trimmed of stray whitespace.
    """
    resolved = dict(CONFIG_DEFAULTS)
    path = Path(config_path)
    if not path.exists():
        return resolved
    try:
        import yaml
        with path.open(encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh) or {}
    except Exception as exc:  # noqa: BLE001
        print(f"  [warn] Could not parse {config_path}: {exc}", file=sys.stderr)
        return resolved

    for key in list(resolved):
        val = _get_dotted(cfg, key)
        if val is None:
            continue
        # strip stray trailing whitespace on path-like values
        if isinstance(val, str) and key.endswith(("path", "inbox")):
            val = val.strip()
        resolved[key] = val

    # vault-config.yaml names the daily-log heading `section` (the wizard and
    # vault-example.yaml write it); `heading` is an older spelling and only
    # applies when `section` is absent.
    section = _get_dotted(cfg, "daily_log.section")
    if isinstance(section, str) and section.strip():
        resolved["daily_log.heading"] = section.strip()

    # Coerce heading_level to int
    try:
        resolved["daily_log.heading_level"] = int(resolved["daily_log.heading_level"])
    except (TypeError, ValueError):
        resolved["daily_log.heading_level"] = 2

    # Normalise callouts.editable — tolerate both the list form (legacy
    # /explore-vault output) and the dict form (vault-config-writer output).
    editable = resolved.get("callouts.editable")
    if isinstance(editable, dict):
        resolved["callouts.editable"] = list(editable.keys())
    elif isinstance(editable, list):
        resolved["callouts.editable"] = [str(x) for x in editable if x]
    else:
        resolved["callouts.editable"] = list(CONFIG_DEFAULTS["callouts.editable"])
    return resolved


# Re-export for backwards compatibility — the canonical implementation now
# lives in `lib/slugify.py` so moc-discovery.py can reuse it cleanly without
# the hyphenated-module import dance. F-43 Phase 2 T2.5 (slugify extraction).
from lib.slugify import slugify  # noqa: E402,F401  — re-exported for callers


def render_via_script(template_path: str, tokens_path: str, config_path: str) -> str | None:
    """Call token-render.py and return stdout, or None on error."""
    cmd = [
        sys.executable, str(SCRIPT_DIR / "token-render.py"),
        "--template", template_path,
        "--tokens", tokens_path,
        "--config", config_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            print(f"  [error] token-render.py failed: {result.stderr.strip()}", file=sys.stderr)
            return None
        return result.stdout
    except subprocess.TimeoutExpired:
        print("  [error] token-render.py timed out", file=sys.stderr)
        return None


# Run-level relay files, written beside `--output-dir` and `cat`ed verbatim by
# `synthesis-conductor.md`'s Step 4. Named constants because the agent's
# runtime prompt must reference the same filenames, and a drift on either side
# is silent in a live run — a missing `cat` simply reports nothing withheld
# (`tests/test_038_t4_5_withheld_attachment_relay.py::TestAgentWiringGuard`).
WITHHELD_DELETES_RELAY = "withheld-deletes.md"
WITHHELD_ATTACHMENTS_RELAY = "withheld-attachments.md"


def sync_notice_relay_file(path: Path, run_id: str | None, notices: list[str]) -> None:
    """Relay this entry's already-sanitized notices into the run-level file at
    *path*, surviving the per-entry overwrite of `--output-dir` that made the
    prior (grep-and-remember) relay mechanism lose entries 1..N-1 of an
    N-entry run. *notices* come from the SAME renderer function that produced
    the corresponding bullets in `instructions.md`
    (`_render_withdrawn_delete_notice` for deletes,
    `_render_skipped_asset_notice` for withheld attachments) — identical to
    the document's text by construction, never re-derived here.

    One mechanism per relay file, with one set of staleness semantics: each
    caller owns a distinct *path*, and its sidecar derives from that path, so
    two relays never contend.

    *path*'s content is ONLY notice lines — never a run marker — so a
    consumer that `cat`s it relays exactly what a user should see. The run
    identity that used to live as *path*'s first line instead lives in a
    sidecar file next to it, `path.with_suffix(".run_id")` (e.g.
    `withheld-deletes.run_id`): read and written alongside *path*, but never
    itself relayed anywhere.

    Same-run (entry 2..N of the SAME Pass-2 run): *path* AND its sidecar both
    exist AND the sidecar's content equals *run_id* — *notices* are appended
    to *path*, sidecar untouched. Anything else — either file missing, both
    missing, or the sidecar naming a different run — is staleness, i.e. the
    first call of a NEW run: with notices to write, both files are rewritten
    from scratch together (old content gone); with none, both are removed
    together rather than left for a later entry in this run to misattribute.
    A half-present state (only one of the two files exists) is always
    staleness, never "same run, safe to append." `run_id is None` is a
    no-op — without a run identity there is no way to tell "same run" from
    "new run".

    See docs/tomo/scripts/instruction-render.md for the full rationale.
    """
    if not run_id:
        return
    sidecar = path.with_suffix(".run_id")
    same_run = (
        path.exists()
        and sidecar.exists()
        and sidecar.read_text(encoding="utf-8").strip() == run_id
    )
    if not notices:
        if not same_run:
            path.unlink(missing_ok=True)
            sidecar.unlink(missing_ok=True)
        return
    if same_run:
        with path.open("a", encoding="utf-8") as fh:
            for notice in notices:
                fh.write(notice + "\n")
    else:
        sidecar.write_text(run_id + "\n", encoding="utf-8")
        path.write_text("\n".join(notices) + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description="Render approved suggestions into note files.")
    p.add_argument("--suggestions", required=True, help="Path to parsed suggestions JSON")
    p.add_argument("--output-dir", required=True, help="Directory for rendered files")
    p.add_argument("--config", default="config/vault-config.yaml", help="vault-config.yaml path")
    p.add_argument("--shared-ctx", default="tomo-tmp/shared-ctx.json",
                   help="Path to shared-ctx.json — supplies each tracker field's "
                        "configured syntax and section (#162). Fail-open: absent "
                        "or unreadable falls back to the emitter's own defaults.")
    # F-47 T2.3: upstream doc identity for the tomo: block + source_* cross-ref.
    p.add_argument(
        "--upstream-type",
        choices=_UPSTREAM_TYPES,
        default=None,
        help="Upstream doc type: suggestions | moc-proposal | suggestions-fan | garden-audit",
    )
    p.add_argument(
        "--upstream-path",
        default=None,
        help="Vault-relative path to the upstream doc (populates tomo.source_* field)",
    )
    p.add_argument(
        "--run-id",
        default=None,
        help="Pass-2 run ID (NOT the upstream doc's run_id — SDD §Implementation Gotchas)",
    )
    p.add_argument(
        "--upstream-body",
        default=None,
        help="Local path to cached upstream doc body (for SHA-256 checksum computation)",
    )
    p.add_argument(
        "--tag-handler-groups-dir",
        default="tomo-tmp/tag-handler-groups",
        help="Directory of tag-handler group-result JSONs (spec 024 T4.1). Each "
             "group whose group_id is approved in the suggestions doc becomes one "
             "insert_under_marker action. Default: cwd-relative "
             "tomo-tmp/tag-handler-groups (instance runtime); absent/empty → no "
             "such actions. Host/tests override.",
    )
    p.add_argument(
        "--cost-history",
        default=None,
        help="Cost-history JSONL to append this render's entry to (spec 039 "
             "C1-AC1): Kado calls, folder listings and basename searches. "
             "Absent → no entry is written.",
    )
    args = p.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(args.suggestions, encoding="utf-8") as f:
        suggestions = json.load(f)

    confirmed = suggestions.get("confirmed_items", [])
    daily_updates = suggestions.get("daily_updates", [])
    skipped = suggestions.get("skipped", [])
    # spec 024 T4.1: approved tag-handler group ids (from suggestion-parser) +
    # the group-result JSONs they map to. Either being empty means no
    # insert_under_marker actions are emitted.
    approved_tag_handler_group_ids = suggestions.get(
        "approved_tag_handler_group_ids", []
    )
    # spec 034 T6.0c: the by-Name merge's own record, born in
    # suggestion-parser.py and carried across the JSON round trip. Unlike
    # destination_clashes and attachment_suppressions it is not computed here,
    # so reading it is only half the wiring — it must also reach the metadata
    # dict passed to render_instructions_md below, or it renders nothing and
    # raises nothing.
    merged_moc_proposals = suggestions.get("merged_moc_proposals", [])
    # Group ids the user opted out of source-deletion via "Keep source files".
    tag_handler_keep_source_group_ids = suggestions.get(
        "tag_handler_keep_source_group_ids", []
    )
    # Remedy records per Attachment-Conflicts entry the owner resolved
    # (suggestion-parser.py); the attachment plan reads them.
    attachment_conflict_remedies = suggestions.get(
        "attachment_conflict_remedies", []
    )
    tag_handler_groups = _load_tag_handler_groups(args.tag_handler_groups_dir)

    cfg = load_config(args.config)
    cfg["daily_notes.tracker_fields"] = load_tracker_fields(args.shared_ctx)
    # The Pass 1 runs behind this set, for source_baselines.lookup (spec 052).
    # Absent in an older parsed file: no run, so no source has a baseline.
    cfg["source_run_ids"] = suggestions.get("source_run_ids") or []
    inbox_path = cfg["concepts.inbox"]
    profile_name = cfg["profile"]
    conventions = resolve_conventions(
        profile_override=profile_name, profiles_dir=DEFAULT_PROFILES_DIR
    )

    # No confirmed items AND no daily updates AND no skipped items AND no
    # approved tag-handler groups → nothing to do.
    if (not confirmed and not daily_updates and not skipped
            and not approved_tag_handler_group_ids):
        print("instruction-render: no confirmed items, daily updates, skips, or tag-handler groups", file=sys.stderr)
        return 0

    client: KadoClient | None = None
    if confirmed:
        try:
            client = KadoClient()
        except KadoError as exc:
            print(f"FATAL: Cannot connect to Kado: {exc}", file=sys.stderr)
            return 2

    # #116: drop confirmed items whose source note is gone BEFORE anything
    # consumes the list — otherwise the renderer fabricates an empty stub and
    # build_actions emits a link_to_moc pointing at a note that never existed.
    confirmed, dropped_missing_source = filter_missing_source_notes(
        confirmed, client, inbox_path
    )
    if dropped_missing_source:
        print(
            f"  [skip] {len(dropped_missing_source)} confirmed item(s) not rendered — "
            "the source note could not be read at the path Tomo asked for, and a "
            "stub is never fabricated in its place:",
            file=sys.stderr,
        )
        for record in dropped_missing_source:
            addressed = "item_key" if record.get("item_key") else "display name only"
            print(
                f"    • {record.get('id', '?')} → probed {record.get('probed_path', '')} "
                f"({record.get('reason', '')}; addressed by {addressed})",
                file=sys.stderr,
            )

    # An extension whose MOC is not exactly one note is withheld before the
    # build, so no member gets an up:: to it (spec 042 T4.4).
    confirmed, withheld_extensions = filter_missing_extension_targets(confirmed, client)
    for record in withheld_extensions:
        print(
            f"  [skip] {record['id']} extension of [[{record['target_moc']}]] "
            f"withheld — {record['reason']} (see instructions.md)",
            file=sys.stderr,
        )

    # Back-fill parent_mocs on supporting items of create_moc items — BEFORE
    # the rendering loop reads parent_moc to compute {{up}}. Ensures atomic
    # notes that justify a new MOC actually get `up:: [[<new MOC>]]` written.
    backfill_supporting_items_parents(confirmed)

    now = datetime.now(timezone.utc)
    date_prefix = now.astimezone().strftime("%Y-%m-%d_%H%M")

    manifest: list[dict] = []
    used_filenames: set[str] = set()
    errors = 0

    attachment_remedies_by_source = {
        r["source"]: r for r in attachment_conflict_remedies
    }
    # One folder lookup and one census for the whole run: the plan reads
    # both, validate_destinations reads the lookup's notes view, and the
    # cost-history entry reads their counters.
    folder_lookup = VaultFolderLookup(client) if client is not None else None
    census = make_basename_census(client) if client is not None else None
    # The attachment plan, built before the loop because every owning note's
    # embed is written from it there, and the same object goes to
    # build_actions. Only items with a template render, so only their
    # attachments are planned — an instruction-only item must not claim a
    # target first. No client means no confirmed item, so nothing to plan.
    attachment_plan = None
    if client is not None and args.upstream_type != "garden-audit":
        attachment_plan = build_attachment_plan(
            [i for i in confirmed if i.get("template")],
            attachment_remedies_by_source,
            asset_folder=cfg.get("concepts.asset", DEFAULT_ASSET_FOLDER),
            inbox_path=inbox_path,
            folder_lookup=folder_lookup,
            census=census,
        )

    # The new MOCs no rendered note may name as its parent (spec 052).
    not_created = mocs_not_created(confirmed, folder_lookup.notes if folder_lookup is not None else None)

    # Which text each source's deletion rests on (spec 052).
    source_states = SourceStates(cfg["source_run_ids"])

    for item in confirmed:
        item_id = item.get("id", "?")
        if item.get("action") == "extend_moc":
            print(f"  [{item_id}] Extension of [[{item.get('target_moc')}]] "
                  "(actions built from confirmed)", file=sys.stderr)
            continue
        # Render any item that has a template — that means it needs a file.
        # Items without a template (e.g. update_daily, link_to_moc) are
        # instruction-only and don't need rendering.
        if not item.get("template"):
            print(f"  [{item_id}] SKIP: no template (instruction-only)", file=sys.stderr)
            continue
        title = item.get("title") or item.get("source_path", "untitled")
        source_path = item.get("source_path", "")
        item_key_value = item.get("item_key")
        audio_peer = item.get("audio_peer")
        template_ref = item.get("template", "")
        tags = item.get("tags", [])
        parent_moc, parent_mocs = made_parents(item, not_created)
        destination = item.get("destination", "")
        summary = item.get("summary", "")
        attachments = item.get("attachments", [])

        print(f"  [{item_id}] Rendering: {title}", file=sys.stderr)

        # 1. Read template from vault
        if not template_ref:
            print(f"  [{item_id}] SKIP: no template specified", file=sys.stderr)
            errors += 1
            continue

        template_content = read_template(client, template_ref)
        if template_content is None:
            errors += 1
            continue

        # 2. Read source note body — addressed by item_key (spec 034 ADR-1),
        #    falling back to the inbox-root reconstruction only when absent.
        source_text: str | None = None
        full_path = ""
        if source_path:
            full_path = resolve_source_path(item_key_value, source_path, inbox_path)
            if not full_path.endswith(".md"):
                full_path += ".md"
            source_text = read_source(client, full_path)
        body = note_body(source_text)

        # 3. Prepare tokens
        up_value = ""
        if parent_moc:
            # Use note name only (no path, no .md) — Obsidian resolves by name
            moc_stem = parent_moc.rsplit("/", 1)[-1]
            if moc_stem.endswith(".md"):
                moc_stem = moc_stem[:-3]
            up_value = f"[[{moc_stem}]]"

        # Tags as comma-separated string for inline YAML arrays:
        # tags: [existing, {{tags}}] → tags: [existing, topic/a, topic/b]
        # If passed as a list, format_list_token() would produce YAML block
        # syntax which breaks inline arrays in templates.
        tags_str = ", ".join(tags) if isinstance(tags, list) else (tags or "")

        # Build children token for MOC proposal items: callout-prefixed bullets.
        children_value = ""
        if "override_preserve_existing_up" in item:
            children_stems = _parse_supporting_items(item.get("supporting_items"))
            if children_stems:
                children_value = "\n".join(
                    f"> - [[{stem}]]" for stem in children_stems
                )

        tokens = {
            "title": title,
            "tags": tags_str,
            "up": up_value,
            "related": "",  # placeholder — populated by MOC creator post-MVP
            "body": body,
            "summary": summary or "",
            "children": children_value,
        }

        # Write template and tokens to temp files
        tmpl_file = out_dir / f"{item_id}_template.md"
        tokens_file = out_dir / f"{item_id}_tokens.json"

        tmpl_file.write_text(template_content, encoding="utf-8")
        tokens_file.write_text(json.dumps(tokens, ensure_ascii=False), encoding="utf-8")

        # 4. Render
        rendered = render_via_script(str(tmpl_file), str(tokens_file), args.config)
        if rendered is None:
            errors += 1
            continue

        # 4b. Stamp the tomo: lifecycle block so triage skips this staged note as
        # a fresh source until Hashi applies move_note/create_moc (which strips
        # the block). Fail-safe: a note whose frontmatter cannot take the block
        # is written unstamped — worst case is pre-fix re-ingestion, never a
        # corrupted note.
        try:
            rendered = merge_tomo_block_into_markdown(
                rendered,
                build_tomo_block("rendered-note", "pending-move", args.run_id),
            )
        except FrontmatterMergeError as exc:
            print(
                f"  [{item_id}] WARNING: tomo: block not stamped ({exc}); "
                "note may be re-ingested by triage before apply",
                file=sys.stderr,
            )

        # 4c. Write the plan's embed text for every attachment this note
        # embeds — before the write below, the last point the body changes.
        if attachment_plan is not None:
            rendered = rewrite_attachment_embeds(
                rendered, attachments, attachment_plan
            )

        # 5. Write rendered file — guard against same-slug collision (C5, ADR-7)
        slug = slugify(title)
        base_filename = f"{date_prefix}_{slug}.md"
        try:
            filename = _disambiguate_filename(base_filename, used_filenames)
        except ValueError as exc:
            print(f"  [{item_id}] ERROR: {exc}", file=sys.stderr)
            errors += 1
            continue
        used_filenames.add(filename)
        rendered_path = out_dir / filename
        rendered_path.write_text(rendered, encoding="utf-8")
        if full_path:
            source_states.add_read(full_path, source_text, rendered)

        entry: dict = {
            "id": item_id,
            "action": item.get("action", "create_note"),
            "title": title,
            "source_path": source_path,
            # Tomo-internal identity (ADR-1). The action builders address the
            # origin note by this; `source_path` stays display text (ADR-2).
            # Never emitted to Hashi — build_actions copies named fields only.
            "item_key": item_key_value,
            "audio_peer": audio_peer,
            "template": template_ref,
            "rendered_file": filename,
            "rendered_path": str(rendered_path),
            "destination": destination,
            "parent_moc": parent_moc,
            "parent_mocs": parent_mocs,
            "attachments": attachments,
            "tags": tags,
            # Carry supporting_items so the create_moc action surfaces it in
            # instructions.json (the link_to_moc expansion already consumes it
            # from confirmed_items directly, but the field is useful context
            # for humans reading the instruction set).
            "supporting_items": item.get("supporting_items"),
        }
        # Carry override_preserve_existing_up when present (ConfirmedMOCProposal
        # path only — inbox-flow create_moc items do not set this field).
        # _build_up_preservation_actions uses its presence as a gate.
        if "override_preserve_existing_up" in item:
            entry["override_preserve_existing_up"] = item["override_preserve_existing_up"]
        manifest.append(entry)

        # Clean up temp files
        tmpl_file.unlink(missing_ok=True)
        tokens_file.unlink(missing_ok=True)

        print(f"  [{item_id}] OK → {filename}", file=sys.stderr)

    # Write manifest (backwards compat — still the list of rendered files)
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ── Build the unified action list (T1.1) ─────────────────────────────
    # garden-audit confirmed_items are semantic fix items (garden_check /
    # garden_action), NOT the suggestions manifest shape — assemble them with
    # the isolated builder so the suggestions/moc-proposal hot path stays
    # untouched (spec 030 SDD: "no new apply path… mirror /moc-propose").
    skipped_assets: list[dict] = []
    extension_reports: list[dict] = []
    # Every approved change that gets no action, or an action of another kind
    # (spec 052): the builders and withdraw_dependents append records.
    left_out_changes: list[dict] = []
    member_lines = MemberLines()
    if args.upstream_type == "garden-audit":
        actions = build_garden_audit_actions(
            confirmed, parent_marker=conventions.parent_marker,
            left_out_changes=left_out_changes,
        )
    else:
        actions, skipped_assets = build_actions(
            manifest, confirmed, daily_updates, skipped, cfg, kado_client=client,
            tag_handler_groups=tag_handler_groups,
            approved_tag_handler_group_ids=approved_tag_handler_group_ids,
            tag_handler_keep_source_group_ids=tag_handler_keep_source_group_ids,
            parent_marker=conventions.parent_marker,
            peer_marker=conventions.peer_marker,
            attachment_plan=attachment_plan,
            extension_reports=extension_reports,
            left_out_changes=left_out_changes,
            member_lines=member_lines,
        )
    linked_by_insert = insert_links(actions)

    # ── Keep every source whose text is not certain (spec 052) ───────────
    # Before the guards below: they report the deletes a withheld move takes
    # with it, and a delete taken out here must not be counted there again.
    source_states.add_not_filed(suggestions.get("confirmed_items", []), manifest, inbox_path)
    actions, uncertain_deletes = withhold_uncertain_deletes(actions, source_states)

    # The staging notes the action list claims before any guard runs. Paired
    # with the post-guard set below to tell a withheld move apart from an
    # action that was never built (spec 034 T6.4c).
    claimed_staging = claimed_rendered_files(actions)

    # The filenames this run claims twice, captured BEFORE the two guards
    # withhold anything — a withheld claimant is exactly the note that comes
    # back after a rename, and is what makes a surviving namesake's MOC bullet
    # ambiguous later (spec 034 T5.5).
    contested_names = contested_note_names(actions)

    # ── Validate destinations (spec 034 T5.3, ADR-4) ─────────────────────
    # The binding half of PRD Feature 7. Pass 1 proposes a distinct name on a
    # clash and is advisory — the user edits the document afterwards — so this
    # is the last point at which two notes claiming one path can be stopped.
    # Both claimants are dropped; the report tells the user which two, and
    # renaming one and re-running Pass 2 recovers without restarting the run.
    # Runs for the garden-audit branch too: that branch emits no move_note, so
    # the pass is a proven no-op there rather than an untested exemption.
    actions, destination_clashes = validate_destinations(
        actions, folder_lookup.notes if folder_lookup is not None else None
    )
    if destination_clashes:
        withheld = sum(len(c["dropped"]) for c in destination_clashes)
        print(
            f"  [clash] {withheld} move(s) withheld — destination claimed "
            f"twice; see instructions.md",
            file=sys.stderr,
        )

    # ── Keep a note with its unfiled attachment (spec 034 T5.4, ADR-6) ────
    # A note filed away from a file it embeds depends on that file
    # indefinitely — nothing moves an attachment that was not instructed. So
    # a refused attachment keeps its own note in the inbox, and the note's
    # paired delete_source goes with the move. Runs after the destination
    # guard and over its output, so a move that guard already dropped is not
    # withheld or reported a second time.
    actions, attachment_suppressions = suppress_moves_for_unfiled_attachments(
        actions, skipped_assets
    )
    if attachment_suppressions:
        withheld = sum(len(s["dropped"]) for s in attachment_suppressions)
        print(
            f"  [attach] {withheld} move(s) withheld — attachment not filed; "
            f"see instructions.md",
            file=sys.stderr,
        )

    # ── Withhold the staging note of every withheld move (034 T6.4c) ─────
    # The staging notes are uploaded by a separate step reading manifest.json,
    # so a move the two guards above withheld leaves its rendered note in the
    # inbox with nothing left to move it. Rewritten here, after the last pass
    # that can drop a move_note or create_moc and before anything reads the
    # file. A run that withheld nothing does not rewrite it at all.
    staged_manifest, withheld_staging = manifest_without_withheld_staging(
        manifest, actions, claimed_staging
    )
    if withheld_staging:
        manifest_path.write_text(
            json.dumps(staged_manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(
            f"  [stage] {len(withheld_staging)} staging note(s) not uploaded — "
            "the move that would have filed them was withheld",
            file=sys.stderr,
        )

    # ── Name a contested note by path in its MOC bullet (spec 034 T5.5) ──
    # The bullet outlives the run inside a MOC, so it must not resolve by a
    # filename this run claims twice. Runs over the guards' output, so the path
    # it writes belongs to the move that survived; before the #70 merge, while
    # line_to_add is still one bare bullet.
    qualified_links = qualify_contested_moc_links(actions, contested_names)
    if qualified_links:
        print(
            f"  [render] {qualified_links} MOC bullet(s) named by path — the "
            "run claims that filename more than once",
            file=sys.stderr,
        )

    # ── Resolve target_moc_path on link_to_moc actions via Kado ─────────
    # Best-effort; actions stay with `target_moc_path: null` if Kado is
    # unavailable or no match is found.
    resolved_paths = resolve_target_moc_paths(actions, client)
    if resolved_paths:
        print(f"  [resolve] target_moc_path populated for {resolved_paths} link_to_moc action(s)",
              file=sys.stderr)

    # ── Withhold links into a MOC the run could not confirm (034 T6.0d) ──
    # A null target_moc_path is a legal schema value, so such an action passes
    # validation, the dryrun and the audit and reaches the user as an ordinary
    # `- [ ] Applied` checkbox telling them to open a MOC that will never
    # exist. Filtered HERE rather than beside the other two filters below: the
    # four passes in between (anchor resolution, same-section merge, heading
    # rewrite, new-section serialization) all read link_to_moc, and a
    # withheld action should not be merged into a surviving one or spend a
    # Kado read on a MOC nobody is going to open.
    actions, unresolvable_links = filter_unresolvable_moc_links(actions)
    unresolvable_links = unresolvable_link_reports(unresolvable_links)
    if unresolvable_links:
        print(
            f"  [skip] {len(unresolvable_links)} MOC link(s) withheld — the "
            "target MOC could not be resolved (see instructions.md):",
            file=sys.stderr,
        )
        for r in unresolvable_links:
            print(
                f"    • {r.get('id')} link_to_moc → {r.get('target_moc')} "
                f"[{r.get('cause')}]",
                file=sys.stderr,
            )

    # ── Resolve anchor.value by reading each target MOC ─────────────────
    # For each link_to_moc with a resolved target_moc_path, open the MOC via
    # Kado and capture the full first line of its first editable callout.
    # Actions targeting not-yet-existing MOCs (tier-1 in-set) stay null —
    # the create_moc template provides its own callout, which Tomo Hashi
    # can discover at execute time.
    resolved_sections = resolve_section_names(actions, client, cfg["callouts.editable"])
    if resolved_sections:
        print(f"  [resolve] anchor.value populated for {resolved_sections} link_to_moc action(s)",
              file=sys.stderr)

    # ── Merge same-section links (#70) ───────────────────────────────────
    # Collapse link_to_moc actions sharing (target_moc, new_section) into one
    # bullet list BEFORE serialization, so two notes in the same new section
    # yield one heading, not duplicate `## <section>` headings.
    merged_sections = _merge_new_section_links(actions)
    if merged_sections:
        print(f"  [render] {merged_sections} duplicate new-section link(s) merged",
              file=sys.stderr)

    # ── Rewrite new_section → existing-heading anchor (#73) ───────────────
    # Before serializing a fresh `## <name>`, check the live MOC: if a heading
    # with that name already exists (re-run, cross-run, or LLM proposing an
    # existing name), anchor under it instead of emitting a duplicate heading.
    rewritten_sections = _rewrite_existing_section_anchors(actions, client)
    if rewritten_sections:
        print(f"  [render] {rewritten_sections} new-section link(s) rewritten to existing heading",
              file=sys.stderr)

    # ── Serialize new-section headings (T5.2 / ADR-3) ────────────────────
    # Build line_to_add from anchor.new_section for ALL link_to_moc actions
    # (both honored Pass-1 anchors and heuristic-resolved ones). Runs here so
    # both paths are covered exactly once before the JSON/MD writes.
    serialized_sections = _serialize_new_sections(actions)
    if serialized_sections:
        print(f"  [render] new-section heading serialized for {serialized_sections} link_to_moc action(s)",
              file=sys.stderr)

    # ── T7.1: Metadata-only four-tier resolution telemetry ───────────────
    # Emits ONE tagged stderr line with per-tier counts and MOC paths.
    # Privacy (Constitution L2): no heading text or note content — metadata only.
    _emit_resolution_telemetry(actions)

    # ── Strip Tomo-internal link_to_moc fields before the wire (#68/#64) ──
    stripped_internal = _strip_internal_link_fields(actions)
    if stripped_internal:
        print(f"  [render] {stripped_internal} internal link_to_moc field(s) stripped before wire",
              file=sys.stderr)

    # ── Drop daily-note actions whose target daily note doesn't exist ────
    # Hashi modifies, never creates, a daily note (#37/I38). Skip unappliable
    # daily-note actions and surface them rather than emit a failing action.
    actions, skipped_daily = filter_missing_daily_notes(actions, client)
    if skipped_daily:
        print(
            f"  [skip] {len(skipped_daily)} daily-note action(s) skipped — "
            "target daily note does not exist (Hashi cannot create it):",
            file=sys.stderr,
        )
        for a in skipped_daily:
            print(f"    • {a.get('id')} {a.get('action')} → {a.get('daily_note_path')}",
                  file=sys.stderr)

    # ── Drop add_relationship sentinels with an error (child-missing / ──────
    # non-markdown-asset). Hashi's additionalProperties:false wire schema has
    # no `error` field — a single error-bearing action causes Hashi to reject
    # the ENTIRE instruction set. Filter here and surface to the user.
    actions, skipped_rel = filter_unappliable_relationships(actions)
    if skipped_rel:
        print(
            f"  [skip] {len(skipped_rel)} add_relationship action(s) skipped — "
            "child note missing or non-markdown (cannot add up-link):",
            file=sys.stderr,
        )
        for a in skipped_rel:
            print(
                f"    • {a.get('id')} {a.get('action')} → {a.get('target_moc_path')} "
                f"[{a.get('error')}]",
                file=sys.stderr,
            )

    # ── Withdraw what depends on an action that was left out ─────────────
    # (spec 036 T2.1/T2.3, spec 052 ADR-4). Runs ONCE, after every drop site
    # above, over every kind that declares `depends_on`. See
    # docs/tomo/scripts/lib/render_dependents.md.
    # First the reports of the guards, whose drops are what the pass follows.
    # Attribute each withdrawal to the guard that dropped its missing id
    # (spec 036 T4.3, PRD F2-AC4/F6-AC1): the five ids-dropping guards run
    # above this line — validate_destinations, suppress_moves_for_unfiled_
    # attachments, filter_unresolvable_moc_links, filter_missing_daily_notes,
    # filter_unappliable_relationships — so their reports are all in scope
    # here. Report shapes differ (a `dropped` list of dicts nested in a
    # clash/suppression record vs. a flat list of skipped action dicts); this
    # normalises all five to id lists before the join.
    drop_sources = {
        "validate_destinations": [
            d.get("id")
            for c in destination_clashes
            for d in (c.get("dropped") or [])
        ],
        "suppress_moves_for_unfiled_attachments": [
            d.get("id")
            for s in attachment_suppressions
            for d in (s.get("dropped") or [])
        ],
        "filter_unresolvable_moc_links": [r.get("id") for r in unresolvable_links],
        "filter_missing_daily_notes": [a.get("id") for a in skipped_daily],
        "filter_unappliable_relationships": [a.get("id") for a in skipped_rel],
    }
    # `drop_sources`' keys must cover WITHDRAWAL_GUARDS (render_helpers.py,
    # the documented SSoT for the five guard names) exactly — every guard's
    # drops must be attributable, unlike render_md.py's _INLINE_WITHDRAWAL_
    # GUARDS subset. Nothing previously validated the two against each other
    # (code-quality review advisory, 2026-09-17): a sixth guard added here
    # without updating WITHDRAWAL_GUARDS, or vice versa, was caught by
    # nothing.
    assert set(drop_sources) == set(WITHDRAWAL_GUARDS), (
        "drop_sources guard keys drifted from render_helpers.WITHDRAWAL_"
        "GUARDS — keep the two lists in sync"
    )
    left_out_changes += [left_out.from_action(a, a["error"]) for a in skipped_rel]
    actions = member_lines.withdraw(actions, left_out_changes)
    actions = withdraw_linking_inserts(actions, linked_by_insert, left_out_changes)
    actions, withdrawn_deletes, other_causes = withdraw_dependents(
        actions,
        [i for ids in drop_sources.values() for i in ids] + [d["id"] for d in uncertain_deletes],
        left_out_changes,
    )
    if left_out_changes:
        print(f"  [skip] {len(left_out_changes)} change(s) left out or made another way:",
              file=sys.stderr)
        for r in left_out_changes:
            print(f"    • {r['id'] or '?'} {r['kind']} [{r['cause']}]", file=sys.stderr)
    delete_withdrawals = build_delete_withdrawal_reports(
        uncertain_deletes + withdrawn_deletes, drop_sources, other_causes
    )
    if delete_withdrawals:
        print(
            f"  [skip] {len(delete_withdrawals)} delete_source action(s) withdrawn — "
            "the source is uncertain or a declared justification did not survive:",
            file=sys.stderr,
        )
        for w in delete_withdrawals:
            causes_text = "; ".join(
                describe_withdrawal_cause(c) for c in (w.get("causes") or [])
            ) or "no dependency was ever declared (depends_on missing)"
            print(
                f"    • {w.get('id')} delete_source → {w.get('source_path')} "
                f"[{causes_text}]",
                file=sys.stderr,
            )

    # ── Path Shape Contract guard (Hashi handoff 2026-04-26) ─────────────
    # Catch non-conforming paths before they reach the JSON. Hashi fails
    # closed on these with non-actionable error messages — catching upstream
    # surfaces the renderer-level cause directly.
    path_violations = _validate_action_paths(actions)
    if path_violations:
        print(
            "instruction-render: aborting — path-shape violations "
            f"({len(path_violations)}):",
            file=sys.stderr,
        )
        for v in path_violations:
            print(f"  • {v}", file=sys.stderr)
        return 2

    # ── Dangling-dependency audit (spec 036 T4.2, PRD F5-AC4) ────────────
    # Producer-side tripwire, not a live filter: withdraw_dependents (above)
    # already withdraws every action this would catch, so a
    # violation here means an unknown-shaped bug upstream (ADR-6). Runs after
    # every drop site (including _validate_action_paths, which only checks
    # path shape and removes nothing) and before any write, matching
    # _validate_action_paths' own abort shape.
    dangling_violations = assert_no_dangling_dependencies(actions)
    if dangling_violations:
        print(
            "instruction-render: aborting — dangling "
            f"dependencies ({len(dangling_violations)}):",
            file=sys.stderr,
        )
        for v in dangling_violations:
            print(f"  • {v}", file=sys.stderr)
        return 2

    # ── Relay withheld-delete notices to the run-level file (Step 4's ────
    # only source, replacing the v0.17.0 grep-and-remember relay — see
    # docs/tomo/scripts/instruction-render.md). Same strings
    # render_instructions_md below writes into "## Source Deletions" — this
    # calls the same function a second time rather than re-deriving them, so
    # the two surfaces cannot drift apart. Placed after both fatal-abort
    # guards above (return 2), matching every other artifact write in this
    # function: a run that aborts before this point writes nothing.
    sync_notice_relay_file(
        out_dir.parent / WITHHELD_DELETES_RELAY,
        args.run_id,
        withdrawn_delete_notices(delete_withdrawals) + left_out_notices(left_out_changes)
        + dropped_source_notices(dropped_missing_source)
        + guard_notices(
            destination_clashes=destination_clashes,
            attachment_suppressions=attachment_suppressions,
            skipped_daily=skipped_daily, unresolvable_links=unresolvable_links,
            withheld_extensions=withheld_extensions,
        ),
    )

    # ── Relay withheld-attachment notices the same way (spec 038 T4.5) ────
    # A withheld attachment was reported on the wire, in instructions.md and
    # on stderr, and in none of the three places the owner reads first: a skip
    # is not an error, so this script exits 0 and Step 4 reports plain success.
    # Same strings render_instructions_md writes under "**Attachments still in
    # the inbox**" — `_render_skipped_asset_notice` called a second time, never
    # re-derived, so the two surfaces cannot drift apart. One line per withheld
    # attachment, never a count. `skipped_assets` is final above
    # (suppress_moves_for_unfiled_attachments takes it read-only), and this sits
    # after both fatal-abort guards: a run that aborts before this point writes
    # nothing.
    # Spec 039 T5.1: the same file also carries one line per move whose target
    # the vault did not answer for — the line its move block carries in
    # instructions.md, read off the final `actions` so a move a guard withdrew
    # is never reported.
    attachment_reports = (
        attachment_plan.reports_by_source() if attachment_plan is not None else {}
    )
    sync_notice_relay_file(
        out_dir.parent / WITHHELD_ATTACHMENTS_RELAY,
        args.run_id,
        [_render_skipped_asset_notice(s) for s in skipped_assets]
        + unchecked_target_notices(actions, attachment_reports),
    )

    # ── Write instructions.json (T1.3) ───────────────────────────────────
    generated_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    source_suggestions = _stem(args.suggestions)
    tomo_version = os.environ.get("TOMO_VERSION")
    # md_peer: explicit link back to the human-review .md sibling. Kokoro
    # 2026-04-23 review requested this over the implicit "same folder +
    # matching stem" convention — deterministic linkage on the consumer
    # side, clearer failure mode if the user later renames the .md.
    md_peer_stem = f"{date_prefix}_instructions"
    # Build the tomo: block once and carry it in the machine doc too (#74):
    # Hashi ≥ v0.11.0 accepts an optional top-level `tomo` object (handoff
    # 2026-06-20) and ignores it for execution, so the .json is self-describing
    # (state + sources) — matching the .md frontmatter. Omitted entirely when no
    # run_id is available (never emitted as null — schema types it as object).
    instructions_tomo_block = _build_tomo_block_for_instructions({
        "upstream_type": args.upstream_type,
        "upstream_path": args.upstream_path,
        "upstream_body_path": args.upstream_body,
        "run_id": args.run_id,
    })
    instructions_doc = {
        "schema_version": wire_schema_version("instructions.schema.json"),
        "type": "tomo-instructions",
        "source_suggestions": source_suggestions,
        "generated": generated_iso,
        "profile": profile_name,
        "tomo_version": tomo_version,
        "action_count": len(actions),
        "md_peer": md_peer_stem,
        "actions": actions,
    }
    if instructions_tomo_block is not None:
        instructions_doc["tomo"] = instructions_tomo_block
    # Record daily-note actions dropped as unappliable (target daily note
    # missing) so instructions-diff can reconcile expected vs actual instead of
    # reading a legitimate drop as a coverage gap. Metadata only (Constitution
    # L2): action/date/path, never content. Nested under the permissive `tomo`
    # block — Tomo-owned, Hashi ignores it.
    if skipped_daily:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["skipped_daily"] = [
            {
                "action": a.get("action"),
                "date": a.get("date"),
                "daily_note_path": a.get("daily_note_path"),
            }
            for a in skipped_daily
        ]
    # Record attachments that could not be filed (no basename, a destination
    # collision, or a refused typed name) so instructions-diff can reconcile
    # expected vs actual instead of reading a deliberate skip as a coverage
    # gap. Metadata only: source/destination/kind/reason, never content.
    if skipped_assets:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        # spec 038 T3.2: "kind" IS now projected. It used to be considered
        # derivable and so omitted — "a no-basename skip never has a
        # destination, a collision always does" — but `typed_name_refused`
        # also carries `destination: None`, so that derivation no longer
        # distinguishes every pair and a JSON consumer needs the explicit
        # value instead.
        tomo_block["skipped_assets"] = [
            {
                "source": s.get("source"),
                "destination": s.get("destination"),
                "kind": s.get("kind"),
                "reason": s.get("reason"),
            }
            for s in skipped_assets
        ]
    # Record the destination clashes that withheld a move, so the drop reaches
    # the JSON as well as the markdown and instructions-diff can see which
    # moves were deliberately withheld rather than lost. Metadata only:
    # ids, titles, paths and the reason — never note content.
    if destination_clashes:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["destination_clashes"] = destination_clashes

    # Record the moves withheld because an attachment could not be filed, in
    # their own key: the remedy differs from a destination clash (rename a
    # file, not a note) and instructions-diff subtracts them separately.
    if attachment_suppressions:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["attachment_suppressions"] = attachment_suppressions

    # Record what the by-Name merge absorbed (spec 034 T6.0c), so the run's
    # provenance reaches the JSON as well as the markdown. Twin-written like
    # the two withholdings above and for the same reason: a reader driven from
    # instructions.json would otherwise never learn that one MOC was created
    # where two proposals were approved. NOT an audit input — instructions-diff
    # already reconciles correctly after the merge (one approved, one emitted).
    # Metadata only: the surviving Name, the absorbed spellings, and the reason.
    if merged_moc_proposals:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["merged_moc_proposals"] = merged_moc_proposals

    # Record the MOC links withheld because their target could not be
    # confirmed (spec 034 T6.0d). This is the site that makes the audit agree:
    # instructions-diff reads instructions.json, NOT the dict handed to the
    # renderer, so a fix that only reaches the markdown leaves the audit
    # counting a link the renderer deliberately did not emit. Metadata only:
    # id, MOC stem, source title and the cause discriminator.
    if unresolvable_links:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["unresolvable_moc_links"] = unresolvable_links

    # Record deletes withdrawn because their declared justification did not
    # survive (spec 036 T4.3, PRD F6-AC1/F6-AC2). NOT "withdrawn_deletes" —
    # that key already exists, NESTED inside a destination_clashes/
    # attachment_suppressions entry, holding PATHS (instructions-diff's
    # coverage join). This is a distinct, TOP-LEVEL key holding full
    # RECORDS (id, source_path, reason, attributed cause) for every guard,
    # not just those two — same name at a different level with a different
    # shape is exactly the drift spec 036 T2.2 already declined once (see
    # docs/tomo/scripts/lib/render_helpers.md). Emitted only when non-empty,
    # matching every other guard report above — never an empty list.
    if delete_withdrawals:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["delete_withdrawals"] = delete_withdrawals

    # Record confirmed items the #116 guard withheld, so the drop reaches an
    # artefact instead of scrolling past on stderr. Metadata only: id, the path
    # probed, and why — never note content. Nested under the permissive `tomo`
    # block, so Hashi ignores it and the wire schema is untouched (CON-4).
    if dropped_missing_source:
        tomo_block = instructions_doc.get("tomo")
        if tomo_block is None:
            tomo_block = {}
            instructions_doc["tomo"] = tomo_block
        tomo_block["dropped_sources"] = [
            {
                "id": d.get("id"),
                "source_path": d.get("source_path"),
                "item_key": d.get("item_key"),
                "probed_path": d.get("probed_path"),
                "kind": d.get("kind"),
                "reason": d.get("reason"),
            }
            for d in dropped_missing_source
        ]
    # Extension records and withheld extensions (spec 042 T4.4): what
    # instructions-diff needs to check each member. Names and flags only.
    # What was left out or made another way (spec 052): note, field and cause.
    for key, records in (("extensions", extension_reports),
                         ("left_out", left_out_changes),
                         ("withheld_extensions", withheld_extensions)):
        if records:
            instructions_doc.setdefault("tomo", {})[key] = records
    instructions_json_path = out_dir / "instructions.json"
    instructions_json_path.write_text(
        json.dumps(instructions_doc, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ── Render instructions.md (T1.4) ────────────────────────────────────
    md = render_instructions_md(
        actions,
        {
            # F-47 T2.3: new fields drive the tomo: block + source_* cross-ref.
            "upstream_type": args.upstream_type,
            "upstream_path": args.upstream_path,
            "upstream_body_path": args.upstream_body,
            "run_id": args.run_id,
            "generated": generated_iso,
            "profile": profile_name,
            "tomo_version": tomo_version,
            "skipped_daily": skipped_daily,
            "skipped_rel": skipped_rel,
            "skipped_assets": skipped_assets,
            "dropped_sources": dropped_missing_source,
            "destination_clashes": destination_clashes,
            "attachment_suppressions": attachment_suppressions,
            "merged_moc_proposals": merged_moc_proposals,
            "unresolvable_moc_links": unresolvable_links,
            "delete_withdrawals": delete_withdrawals,
            # spec 037 T4.2: reaches `main()` at line ~374 already, but was
            # used only for the embed rewrite (render_actions.py:232-234) and
            # never forwarded to the renderer — the same missing-transport gap
            # T3.0 fixed for suggestion-parser -> instruction-render.
            "attachment_conflict_remedies": attachment_conflict_remedies,
            # spec 039 T5.1: per moved source, what the attachment plan
            # learned — folder to be created, target not checked, embed
            # written with path.
            "attachment_reports": attachment_reports,
            "extension_reports": extension_reports,
            "withheld_extensions": withheld_extensions,
            "left_out": left_out_changes,
        },
        cfg,
    )
    instructions_md_path = out_dir / "instructions.md"
    instructions_md_path.write_text(md, encoding="utf-8")

    if args.cost_history:
        append_entry(
            build_entry(
                run_id=args.run_id or "",
                action="render",
                item_count=len(confirmed),
                base_kado_calls=0,
                total_kado_calls=observed_call_count(client) or 0,
                folder_listing_calls=(
                    folder_lookup.folder_listing_calls if folder_lookup else 0
                ),
                distinct_destination_folders=(
                    len(folder_lookup.folders) if folder_lookup else 0
                ),
                basename_searches=census.searches if census else 0,
                basename_pages=census.pages if census else 0,
            ),
            args.cost_history,
        )

    print(
        f"instruction-render: rendered={len(manifest)} actions={len(actions)} "
        f"errors={errors} out={out_dir}",
        file=sys.stderr,
    )
    print(
        f"  manifest={manifest_path}\n"
        f"  instructions.json={instructions_json_path}\n"
        f"  instructions.md={instructions_md_path}",
        file=sys.stderr,
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
