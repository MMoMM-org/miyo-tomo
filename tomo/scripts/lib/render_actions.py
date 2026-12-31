# version: 0.39.0
"""render_actions.py — instruction-set action builders (public facade).

Extracted from instruction-render.py (#42, D-07 Constitution L2 split). Turns the
rendered manifest + confirmed items + daily/skip inputs into the ordered list of
machine-readable actions (create_moc, move_note, link_to_moc, add_relationship,
update_*, delete_source, skip). build_actions() is the entry point and stays
here with the emit-time path and dependency audits; each action kind's builder
lives in a sibling module (#216) and every name is re-exported from here, so
`from lib.render_actions import X` keeps working for every caller. The
skip builder stays here: it resolves an item by item_key in one line.
Pure assembly plus a few Kado reads (passed the client as an argument) for
up:: preservation and trackers — no rendering, no post-build resolution (that lives in
render_resolve).
"""
from __future__ import annotations

import re

from lib.kado_client import KadoError  # noqa: F401 — re-exported (#216)
from lib.obsidian_filename import sanitize_stem  # noqa: F401 — re-exported (#216)
from lib.profile_conventions import marker_word  # noqa: F401 — re-exported (#216)
from lib.render_helpers import (  # noqa: F401 — re-exported (spec 039 T4.3, #216)
    _ensure_md_extension,
    _moc_stem,
    _stem,
    exact_stem_paths,
    resolve_sibling_path,
    resolve_source_path,
)
from lib.render_md import bare_stem  # noqa: F401 — re-exported (#216)
from lib.refusal_sentences import withheld_attachment_remedy  # noqa: F401 — re-exported (#216)
from lib.attachment_plan import AttachmentPlan, build_attachment_plan  # noqa: F401 — re-exported (#216)
from lib.vault_folder_lookup import VaultFolderLookup  # noqa: F401 — re-exported (#216)
from lib.vault_paths import _asset_dest_join, _dest_join, path_key, same_spelling  # noqa: F401 — _asset_dest_join/_dest_join re-exported (spec 039 T1.4)
from lib.source_link import colliding_names, qualified_target  # noqa: F401 — re-exported (#216)
from lib.up_parse import up_marker_re as _up_marker_re  # noqa: F401 — re-exported (#216)
from lib.supporting_items import (  # noqa: F401 — re-exported (#216)
    parse_supporting_items as _parse_supporting_items,
    union_supporting_items as _union_supporting_items,
)
from lib.render_emit import (  # noqa: F401 — re-exported (#216)
    _disambiguate_filename,
    _inbox_join,
    _next_id,
    _origin_key,
    _wikilink,
)
from lib.render_up_preservation import (  # noqa: F401 — re-exported (#216)
    _build_up_preservation_actions,
    emit_up_preservation_actions,
)
from lib.relationship_producers import relationships_of
from lib.render_member_lines import MemberLines
from lib.render_moc_actions import (  # noqa: F401 — re-exported (#216)
    _build_create_moc_actions,
    _build_link_to_moc_actions,
    _build_moc_extension_actions,
    _link_key,
    _link_to_moc_action,
    _moc_linked_members,
    authors_by_item,
)
from lib.render_garden_actions import (  # noqa: F401 — re-exported (#216)
    UnsupportedShapeError,
    _build_edit_frontmatter_actions,
    _build_edit_note_text_actions,
    _construct_edit_frontmatter_fields,
    build_garden_audit_actions,
)
from lib.render_inbox_actions import (  # noqa: F401 — re-exported (#216)
    _build_daily_update_actions,
    _build_move_asset_actions,
    _build_move_note_actions,
    _resolve_daily_path,
)
from lib.render_source_actions import (  # noqa: F401 — re-exported (#216)
    _build_delete_source_actions,
    _build_insert_under_marker_actions,
    _load_tag_handler_groups,
    _marker_to_anchor_value,
    _tag_handler_group_has_resolvable_target,
    group_id,
)
from lib.render_withhold import (  # noqa: F401 — re-exported (#216)
    _CASE_NOTE,
    _COUNT_WORDS,
    _destination_clash_reason,
    _drop_moves_with_paired_deletes,
    _links_for,
    _orphaned_link_targets,
    _orphaned_link_titles,
    _paired_delete_candidates,
    _unique_in_order,
    make_folder_listing,
    validate_destinations,
    withdraw_unjustified_deletes,
)
from lib.render_dependents import (  # noqa: F401 — re-exported (052)
    declare_dependencies,
    withdraw_dependents,
)
from lib.render_attachment_withhold import (  # noqa: F401 — re-exported (#216)
    _attachment_suppression_reason,
    claimed_rendered_files,
    manifest_without_withheld_staging,
    suppress_moves_for_unfiled_attachments,
)
from lib.render_contested_links import (  # noqa: F401 — re-exported (#216)
    _BULLET_LINK_RE,
    _drop_md,
    contested_note_names,
    qualify_contested_moc_links,
)


# Path-shape contract (Hashi-driven, 2026-04-26 handoff): every path field
# emitted into instructions.json must be vault-relative, absolute within the
# vault, forward-slash separated, control-char free, and free of plugin
# aliases. Hashi's executor refuses non-conforming paths with cryptic
# `Path escapes vault root` / `path-symlink-escape` errors; catching them at
# emit time produces actionable Tomo-side diagnostics instead.
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


# Optional path fields per action kind. Required path fields are derived from
# the JSON Schema (see tomo/schemas/instructions.schema.json) — this map only
# names additionally permitted nullable path fields so the validator skips
# them when null/missing but still validates non-null values.
_OPTIONAL_PATH_FIELDS = {
    "move_note": ("source_inbox_item",),
    "link_to_moc": ("target_moc_path",),
    "skip": ("source_path",),
}

_REQUIRED_PATH_FIELDS = {
    "create_moc": ("source", "destination"),
    "move_note": ("source", "destination"),
    "move_asset": ("source", "destination"),
    "update_tracker": ("daily_note_path",),
    "update_log_entry": ("daily_note_path",),
    "update_log_link": ("daily_note_path",),
    "delete_source": ("source_path",),
    "add_relationship": ("target_moc_path",),
    "insert_under_marker": ("target_path",),
    "edit_frontmatter": ("path",),
}


def _check_path_shape(value: str) -> str | None:
    """Return None if `value` conforms to the Path Shape Contract, else the
    first violation message."""
    if value.startswith("/"):
        return "leading-slash absolute path (must be vault-relative)"
    if value.startswith("~"):
        return "home-tilde prefix (must be vault-relative)"
    if "\\" in value:
        return "backslash separator (must be forward-slash only)"
    if value.startswith("./"):
        return "relative './' prefix (must be absolute within vault)"
    parts = value.split("/")
    if any(p == ".." for p in parts):
        return "'..' segment (must be absolute within vault)"
    if "{{" in value or "<%" in value:
        return "plugin alias / template syntax (must be a resolved path)"
    # Drive letter (e.g. 'C:/...') — covers Windows-style absolute paths.
    if len(value) >= 2 and value[1] == ":" and value[0].isalpha():
        return "drive-letter absolute path (must be vault-relative)"
    if _CONTROL_CHARS_RE.search(value):
        return "control character (\\n, \\r, \\x00, etc.)"
    return None


def _validate_action_paths(actions: list[dict]) -> list[str]:
    """Validate every path field on every action against the Path Shape Contract.

    Returns a list of violation messages (one per offending field). Empty list
    means all paths conform. Caller is expected to abort on non-empty result.
    """
    violations: list[str] = []
    for action in actions:
        kind = action.get("action", "<unknown>")
        action_id = action.get("id", "<no-id>")
        for field in _REQUIRED_PATH_FIELDS.get(kind, ()):
            value = action.get(field)
            if not isinstance(value, str) or not value:
                violations.append(
                    f"{action_id} ({kind}): required path field '{field}' "
                    f"is missing or empty"
                )
                continue
            err = _check_path_shape(value)
            if err:
                violations.append(
                    f"{action_id} ({kind}): '{field}'={value!r} — {err}"
                )
        for field in _OPTIONAL_PATH_FIELDS.get(kind, ()):
            value = action.get(field)
            if value in (None, ""):
                continue
            if not isinstance(value, str):
                violations.append(
                    f"{action_id} ({kind}): optional path field '{field}' "
                    f"is not a string ({type(value).__name__})"
                )
                continue
            err = _check_path_shape(value)
            if err:
                violations.append(
                    f"{action_id} ({kind}): '{field}'={value!r} — {err}"
                )
    return violations


def assert_no_dangling_dependencies(actions: list[dict]) -> list[str]:
    """Audit that every id an action names in `depends_on` exists in this same
    action set (spec 036 Feature 5, PRD F5-AC4; every kind since spec 052).

    Producer-side tripwire, not a live filter: under ADR-1,
    `withdraw_dependents` already withdraws any `delete_source` whose
    `depends_on` is missing/``None`` or names an id absent from the surviving
    set (SDD Error Handling Criteria), so this audit is expected to be vacuous
    on every real run — a violation here means an unknown-shaped bug upstream
    (ADR-6), and the caller is expected to abort rather than ship.

    On any other kind `depends_on` is optional, so only an unknown id counts:
    a pass took an action out without reporting it. On a `delete_source` a
    missing `depends_on` key (or an explicit ``None``) is a violation of equal
    severity to, but distinguishable wording from, a dangling id — mirroring
    `withdraw_unjustified_deletes`' own missing-vs-empty-list distinction.
    ``depends_on: []`` is a positive assertion ("nothing conditions this
    delete") and is never a violation.

    Existence only — not well-formedness. A `depends_on` naming its own
    delete's id, or forming a cycle, is not checked (deliberate non-goal).

    Returns a list of violation messages (one per offending action;
    empty means the invariant holds), each self-contained like
    `_validate_action_paths`'s: it names both the offending action's id and
    the fault. Caller is expected to abort on a non-empty result.
    """
    existing_ids = {a.get("id") for a in actions if a.get("id")}
    violations: list[str] = []
    for action in actions:
        kind = action.get("action")
        action_id = action.get("id", "<no-id>")
        if action.get("depends_on") is None:
            if kind != "delete_source":
                continue
            violations.append(
                f"{action_id} (delete_source): missing required 'depends_on' "
                f"field — a delete_source must declare the id(s) that justify it"
            )
            continue
        missing = sorted({d for d in action["depends_on"] if d not in existing_ids})
        if missing:
            violations.append(
                f"{action_id} ({kind}): depends_on names unknown id(s) "
                f"{missing!r} — not present in this action set"
            )
    return violations


# Default asset folder — single source of truth for both the fallback used
# when a caller's cfg dict lacks "concepts.asset" (build_actions, below) and
# instruction-render.py's CONFIG_DEFAULTS entry for the same key.
DEFAULT_ASSET_FOLDER = "Atlas/290 Assets/295 Attachments/"


SKIPPED_AND_KEPT = "Skipped by user (kept in inbox)."
SKIPPED_BUT_DELETED = ("Suggestion declined. The inbox note is deleted all the same, because something else you approved or ticked "
                       "deletes it.")


def _build_skip_actions(skipped: list[dict], inbox_path: str, counter: list[int]) -> list[dict]:
    out: list[dict] = []
    for sk in skipped:
        if sk.get("disposition") != "skip":
            continue
        sp = resolve_source_path(
            sk.get("item_key"), sk.get("source_path"), inbox_path
        ) or None
        sp = _ensure_md_extension(sp)
        out.append({
            "id": _next_id(counter),
            "action": "skip",
            "source_path": sp,
            "reason": SKIPPED_AND_KEPT,
        })
    return out


def correct_skip_reasons(actions: list[dict]) -> None:
    """Let no skip say that a note is kept which another action deletes. Call it on the final list: a guard can take the
    deletion out."""
    deleted = {_origin_key(action["source_path"]) for action in actions if action.get("action") == "delete_source"}
    for action in actions:
        if action.get("action") == "skip" and action.get("source_path") and _origin_key(action["source_path"]) in deleted:
            action["reason"] = SKIPPED_BUT_DELETED


def build_actions(
    manifest: list[dict],
    confirmed: list[dict],
    daily_updates: list[dict],
    skipped: list[dict],
    cfg: dict,
    kado_client=None,
    tag_handler_groups: list[dict] | None = None,
    approved_tag_handler_group_ids: list[str] | None = None,
    tag_handler_keep_source_group_ids: list[str] | None = None,
    parent_marker: str = "up::",
    peer_marker: str = "related::",
    attachment_plan: AttachmentPlan | None = None,
    extension_reports: list[dict] | None = None,
    left_out_changes: list[dict] | None = None,
    member_lines: MemberLines | None = None,
) -> tuple[list[dict], list[dict]]:
    """Assemble the full ordered action list.

    Returns (actions, skipped_assets) — skipped_assets are attachments that
    could not be filed (no basename, or a destination collision); see
    _build_move_asset_actions.

    Execution order matters: create_moc comes first because subsequent
    link_to_moc actions may target the newly-created MOCs (via supporting_items
    expansion). move_note follows, then attachments, then all links (parent_mocs
    + supporting items), then daily updates, deletions, and skips.

    Emitted order:
      1. create_moc         — new MOCs must exist before anything links into them
      2. up_preservation    — per-child up:: / related:: on ConfirmedMOCProposal children
         moc extension      — per extend_moc: add_relationship
      3. move_note          — atomic notes
      4. move_asset         — attachments named on the manifest, deduplicated globally
      5. link_to_moc        — the entries of new sections first, then the members of extended
                              MOCs, then parent_mocs up-links + supporting_items down-links
      6. update_tracker / update_log_entry / update_log_link
      7. insert_under_marker — approved tag-handler group blocks (spec 024 T4.1)
      8. delete_source      — incl. approved tag-handler group sources (after their insert)
      9. skip

    `attachment_plan` (spec 039 K1) decides every attachment; the move
    builder projects it and this function stores the projection's
    `move_ids_by_origin` back on the plan. A manifest that carries attachments
    requires one (ValueError otherwise); one without attachments needs none.

    `extension_reports`, when given, receives one record per extend_moc item.

    `left_out_changes`, when given, receives a `left_out.record` for every
    approved change that gets no action, or one of another kind.

    `member_lines` builds the relationship lines of the notes that MOCs list,
    with the vault's configuration; the caller keeps it for the case that a
    guard leaves a new MOC out. Without one, the two markers are used.
    """
    counter = [0]
    if member_lines is None:
        member_lines = MemberLines(kado_client, relationships_of(None, parent_marker, peer_marker))
    inbox_path = cfg["concepts.inbox"]
    # cfg.get, not cfg[...]: concepts.asset is resolved with the same default
    # here as instruction-render.py's CONFIG_DEFAULTS, so a caller passing a
    # bare cfg dict without the key (as most existing tests do) still works.
    asset_folder = cfg.get("concepts.asset", DEFAULT_ASSET_FOLDER)
    out: list[dict] = []
    create_mocs = _build_create_moc_actions(manifest, inbox_path, counter)
    out.extend(create_mocs)
    out.extend(_build_up_preservation_actions(
        manifest, kado_client, counter, member_lines,
    ))
    extension_links: list[dict] = []
    out.extend(_build_moc_extension_actions(
        confirmed, kado_client, counter,
        extension_reports if extension_reports is not None else [],
        member_lines, extension_links,
    ))
    move_notes = _build_move_note_actions(manifest, inbox_path, counter)
    out.extend(move_notes)
    if attachment_plan is None:
        if any(item.get("attachments") for item in manifest):
            raise ValueError(
                "attachment_plan is required when the manifest carries attachments"
            )
        attachment_plan = build_attachment_plan(
            manifest, None, asset_folder=asset_folder, inbox_path=inbox_path,
            folder_lookup=None, census=None,
        )
    move_assets, skipped_assets, move_ids_by_origin = _build_move_asset_actions(
        manifest, attachment_plan, counter, inbox_path,
    )
    attachment_plan.move_ids_by_origin = move_ids_by_origin
    out.extend(move_assets)
    out.extend(_build_link_to_moc_actions(
        confirmed, counter, authors_by_item(manifest, create_mocs, move_notes), extension_links,
    ))
    daily_actions, daily_action_ids_by_origin = _build_daily_update_actions(
        daily_updates, cfg, counter, inbox_path, kado_client, left_out_changes,
    )
    out.extend(daily_actions)
    insert_actions, insert_action_ids_by_group = _build_insert_under_marker_actions(
        tag_handler_groups or [], approved_tag_handler_group_ids or [], counter, left_out_changes,
    )
    out.extend(insert_actions)
    out.extend(_build_delete_source_actions(
        confirmed, move_notes, daily_updates, skipped, inbox_path, counter,
        tag_handler_groups=tag_handler_groups or [],
        approved_tag_handler_group_ids=approved_tag_handler_group_ids or [],
        keep_source_group_ids=tag_handler_keep_source_group_ids or [],
        daily_action_ids_by_origin=daily_action_ids_by_origin,
        insert_action_ids_by_group=insert_action_ids_by_group,
        move_ids_by_origin=move_ids_by_origin,
    ))
    out.extend(_build_skip_actions(skipped, inbox_path, counter))
    # Every MOC of the run has asked now: one action per note and marker, each
    # with the line it was built from. Before anything reads the lines' text.
    out = member_lines.settle(out, left_out_changes if left_out_changes is not None else [])

    # Stamp the per-action applied flag. Tomo Hashi (the consumer) flips this
    # to true on successful execution; Tomo only ever emits false. See
    # docs/instructions-json.md.
    for a in out:
        a["applied"] = False
    return out, skipped_assets
