# version: 0.42.0
"""render_md.py — deterministic markdown rendering for the instruction set.

Extracted from instruction-render.py (#42, D-07 Constitution L2 split). Turns the
machine-readable action list into the human-readable `instructions.md` view, in
the same format the LLM used (T1.4). Pure rendering — no Kado calls; the only
inputs are the already-built actions, run metadata, and config.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path

import yaml

from lib.doc_frontmatter import TOMO_DOC_CSSCLASS, body_after_frontmatter, build_tomo_block
from lib.refusal_sentences import (
    folder_created_sentence,
    qualified_embed_sentence,
    unchecked_target_sentence,
    withheld_attachment_remedy,
)
from lib.left_out_notices import left_out_notices
from lib.render_helpers import (
    WITHDRAWAL_GUARDS,
    _moc_stem,
    _stem,
    code_span,
    describe_withdrawal_cause_for_user,
    fence_for,
)
from lib.render_new_sections import entry_at_lines, section_entry_md, supporting_items_lines, with_section_headings
from lib.source_link import colliding_names, qualified_target
from lib.supporting_items import parse_supporting_items as _parse_supporting_items
from lib.tracker_proposals import proposal_text

SECTION_TITLES = [
    ("new_files", "New Files"),
    ("attachments", "Attachments"),
    ("moc_links", "MOC Links"),
    ("daily_updates", "Daily Updates"),
    ("tag_handler_updates", "Tag-Handler Updates"),
    ("deletions", "Source Deletions"),
    ("skips", "Skips"),
]


def _md_section_for(action: dict) -> str:
    kind = action["action"]
    if kind in ("move_note", "create_moc"):
        return "new_files"
    if kind == "move_asset":
        return "attachments"
    if kind in ("link_to_moc", "add_relationship", "edit_note_text",
                "remove_up_link", "resolve_dead_link", "edit_frontmatter"):
        return "moc_links"
    if kind in ("update_tracker", "update_log_entry", "update_log_link"):
        return "daily_updates"
    if kind in ("insert_under_marker", "replace_section", "replace_between_markers"):
        return "tag_handler_updates"
    if kind == "delete_source":
        return "deletions"
    if kind == "skip":
        return "skips"
    return "new_files"


def _fenced_content(content: str) -> list[str]:
    """`content` as the lines of one copy-ready fenced block (spec 045 T1.5).

    Split on "\\n" only — never `str.splitlines()`, which also breaks on and
    drops \\x0b, \\x0c, \\x1c-\\x1e, \\x85, \\u2028 and \\u2029; the body must
    stay byte-faithful. One trailing newline terminates the last line.
    """
    fence = fence_for(content)
    body = content[:-1] if content.endswith("\n") else content
    lines = body.split("\n") if content else []
    return [f"{fence}markdown", *lines, fence]


def _fenced_lines(content: str) -> list[str]:
    """`replace_between_markers.content` (lines joined by "\\n", no trailing
    newline, "" = zero lines) as one copy-ready fenced block; "\\n"-only split."""
    fence = fence_for(content)
    return [f"{fence}markdown", *content.split("\n"), fence]


def _source_wikilink(path: str, ambiguous: set[str] | None) -> str:
    """The `[[…]]` for one inbox source note, path-qualified only on collision.

    T5.1's form and T5.1's rule, at the instruction document's source-display
    sites (spec 034 T5.5). `ambiguous` is the run's colliding filenames; a
    caller that does not compute it renders exactly as it did before.
    """
    stem = _stem(path)
    if ambiguous and stem in ambiguous:
        return f"[[{qualified_target(path, stem)}]]"
    return f"[[{stem}]]"


def _render_action_md(
    action: dict, cfg: dict, ambiguous_sources: set[str] | None = None,
    ignored_conflict_sources: set[str] | None = None,
    attachment_reports: dict[str, dict] | None = None,
    moc_links: Sequence[dict] = (),
) -> str:
    """Render a single action as an H3 block with a checkbox + structured fields.

    `attachment_reports` maps a moved attachment's source to what the
    attachment plan learned about it (`AttachmentPlan.reports_by_source`): a
    folder that will be created, a target the vault did not answer for, an
    embed written with the full path. Each is reported in the move's own block.

    `moc_links` are the MOC entries of the set; a new MOC names its own among them.

    `ignored_conflict_sources` names the attachments whose Pass-1 destination
    conflict the owner resolved with `ignore` (owner request 2026-09-28). Such
    a move is emitted against a destination Pass 1 saw occupied, and until now
    the only sign of that was a bullet at the far end of the document — the
    owner had to correlate it back to an action by hand. The note now sits in
    the block it is about.

    Only `ignore` reaches here: `keep_in_inbox` and a degraded rename withhold
    the move entirely, so they have no action to annotate, which is why the
    end-of-document block stays the place that lists all three.
    """
    aid = action["id"]
    kind = action["action"]
    heading_prefix = f"### {aid} — "

    if kind == "move_note":
        title = action.get("title") or "(untitled)"
        rendered = action.get("rendered_file", "")
        lines = [f"{heading_prefix}Move note: {title}", "- [ ] Applied"]
        if rendered:
            lines.append(f"- **Rendered file:** [[{_stem(rendered)}]]")
        if action.get("source"):
            lines.append(f"- **From:** {code_span(action['source'])}")
        if action.get("destination"):
            lines.append(f"- **To:** {code_span(action['destination'])}")
        if action.get("source_inbox_item"):
            link = _source_wikilink(action["source_inbox_item"], ambiguous_sources)
            lines.append(f"- **Source (reference):** {link}")
        if cfg.get("templater_hint", True):
            lines.append("- **After moving:** run `Templater: Replace Templates in Active File` via Cmd+P")
        return "\n".join(lines)

    if kind == "move_asset":
        name = (action.get("source") or "").rsplit("/", 1)[-1] or "(unnamed)"
        lines = [f"{heading_prefix}Move attachment: {name}", "- [ ] Applied"]
        if action.get("source"):
            lines.append(f"- **From:** {code_span(action['source'])}")
        if action.get("destination"):
            lines.append(f"- **To:** {code_span(action['destination'])}")
        report = (attachment_reports or {}).get(action.get("source"))
        if report:
            lines.extend(_attachment_report_lines(action["source"], report))
        if ignored_conflict_sources and action.get("source") in ignored_conflict_sources:
            # States the DECISION and how to revisit it — never an outcome.
            # The end-of-document bullet is the one that says what applying
            # will do, so the two carry different sentences (owner ruling
            # 2026-09-27, extended here); and an outcome claim would repeat
            # the mistake corrected the day before, since nothing re-checks
            # the destination between Pass 1 and the apply.
            # The remedy is picked in the SUGGESTIONS document and only then
            # re-synthesized — stating it the other way round ("re-run /inbox
            # and pick ...") named the steps in an order that cannot be
            # followed. `--pass2 --force` because it short-circuits the
            # coverage check outright; a bare `/inbox` relies on drift
            # detection noticing the edited checkbox, which is a weaker
            # guarantee to hand someone. No reason is given for the flags:
            # a rationale that depends on run state is the defect class this
            # section has already been corrected for twice (owner, 2026-09-29).
            # The middle sentence is the disclosure T4.4's live ignore run
            # showed to be missing: the owner was told what happens to the
            # ATTACHMENT and not what happens to the NOTE. Measured that day —
            # the move was refused, the note was filed anyway and its source
            # note deleted, leaving the attachment in the inbox with nothing
            # referencing it. That is the 2026-09-15 end state, reached this
            # time by a choice the document did not fully describe.
            #
            # Spec 039 F6-AC8 replaced "filed either way": the origin's delete
            # now waits for this move (ADR-10), so a refused move keeps the
            # source note in the inbox. That holds with or without "Keep
            # source files" — without a delete, nothing removes it either.
            lines.append(
                "- ⚠️ **Destination was occupied:** Pass 1 found this name "
                "already taken and you chose Ignore, so the move is sent "
                "unchanged. If the move fails, the source note that embeds it "
                "is kept in the inbox rather than deleted. To resolve it "
                "instead, tick Rename or Keep in inbox in the suggestions "
                "document, then run `/inbox --pass2 --force`."
            )
        return "\n".join(lines)

    if kind == "create_moc":
        title = action.get("title") or "(untitled)"
        lines = [f"{heading_prefix}Create MOC: {title}", "- [ ] Applied"]
        rendered = action.get("rendered_file")
        if rendered:
            lines.append(f"- **Rendered file:** [[{_stem(rendered)}]]")
        if action.get("source"):
            lines.append(f"- **From:** {code_span(action['source'])}")
        if action.get("destination"):
            lines.append(f"- **To:** {code_span(action['destination'])}")
        if action.get("parent_moc"):
            lines.append(f"- **Parent MOC:** [[{action['parent_moc']}]]")
        lines.extend(supporting_items_lines(action, moc_links))
        return "\n".join(lines)

    if kind == "link_to_moc" and action.get("new_section"):
        return section_entry_md(action, heading_prefix)

    if kind == "link_to_moc":
        moc = action.get("target_moc", "")
        src = action.get("source_note_title", "")
        lines = [f"{heading_prefix}Add link to [[{moc}]] — {src}", "- [ ] Applied"]
        lines.append(f"- **Target:** [[{moc}]]")
        if action.get("target_moc_path"):
            lines.append(f"- **Path:** {code_span(action['target_moc_path'])}")
        anchor = action.get("anchor") or {}
        anchor_type = anchor.get("type") or "callout"
        anchor_value = anchor.get("value")
        placement = action.get("placement", "after")
        if anchor_value and anchor_type in ("block", "line"):
            lines.extend(entry_at_lines(anchor, placement))
        elif anchor_value:
            lines.append(f"- **Anchor:** {code_span(anchor_value)} ({anchor_type}, placement: {placement})")
            if anchor_type == "callout" and placement == "inside":
                lines.append("- **Open the MOC and find that callout**, then add the line below as the last line of its body.")
            elif placement == "after":
                lines.append(f"- **Open the MOC and find that {anchor_type}**, then add the line below immediately after it.")
        else:
            lines.append(f"- **Anchor:** (unresolved {anchor_type}, placement: {placement})")
            lines.append("- **Open the MOC**, find the first editable callout (e.g. `> [!blocks]`) or the matching section.")
        lines.append(f"- **Add this line:** {code_span(action.get('line_to_add', ''))}")
        return "\n".join(lines)

    if kind == "add_relationship":
        moc = action.get("target_moc") or _stem(action.get("target_moc_path", ""))
        marker = action.get("marker", "")
        line = action.get("line", "")
        lines = [f"{heading_prefix}Update {marker} on [[{moc}]]", "- [ ] Applied"]
        if action.get("target_moc_path"):
            lines.append(f"- **Path:** {code_span(action['target_moc_path'])}")
        lines.append(f"- **Marker:** {code_span(marker)}")
        lines.append(f"- **Replace marker line with:** {code_span(line)}")
        return "\n".join(lines)

    if kind == "update_tracker":
        date = action.get("date", "")
        daily_stem = date or _stem(action.get("daily_note_path"))
        lines = [f"{heading_prefix}Daily update: [[{daily_stem}]]", "- [ ] Applied"]
        lines.append(f"- **Open:** [[{daily_stem}]]")
        field, value = action.get("field", ""), proposal_text(action.get("value", ""))
        if action.get("expected_value"):
            lines.append(f"- **Replace in tracker section:** the value {code_span(action['expected_value'])} is there now. "
                         "Change the line to:")
        else:
            lines.append("- **Add to tracker section:**")
        lines.append(f"  {code_span(f'{field}:: {value}')}")
        return "\n".join(lines)

    if kind == "update_log_entry":
        date = action.get("date", "")
        daily_stem = date or _stem(action.get("daily_note_path"))
        section = action.get("section") or cfg.get("daily_log.heading", "Daily Log")
        level = action.get("heading_level") or cfg.get("daily_log.heading_level", 2)
        hashes = "#" * int(level)
        pos = action.get("position", "after_last_line")
        if pos == "at_time" and action.get("time"):
            pos_desc = f"Add at {action['time']} in section {hashes} {section} (chronological order)"
        elif pos == "before_first_line":
            pos_desc = f"Add before the first line in section {hashes} {section}"
        else:
            pos_desc = f"Add after the last line in section {hashes} {section}"
        lines = [f"{heading_prefix}Add log entry to [[{daily_stem}]]", "- [ ] Applied"]
        lines.append(f"- **Daily note:** [[{daily_stem}]]")
        lines.append(f"- **Section:** {code_span(f'{hashes} {section}')}")
        lines.append(f"- **Position:** {pos_desc}")
        lines.append("- **Content to add:**")
        lines.append(f"  > {action.get('content', '')}")
        return "\n".join(lines)

    if kind == "update_log_link":
        date = action.get("date", "")
        daily_stem = date or _stem(action.get("daily_note_path"))
        section = action.get("section") or cfg.get("daily_log.heading", "Daily Log")
        level = action.get("heading_level") or cfg.get("daily_log.heading_level", 2)
        hashes = "#" * int(level)
        pos = action.get("position", "after_last_line")
        if pos == "at_time" and action.get("time"):
            pos_desc = f"Add at {action['time']} in section {hashes} {section} (chronological order)"
        elif pos == "before_first_line":
            pos_desc = f"Add before the first line in section {hashes} {section}"
        else:
            pos_desc = f"Add after the last line in section {hashes} {section}"
        target = action.get("target_stem", "")
        lines = [f"{heading_prefix}Add log link to [[{daily_stem}]] → [[{target}]]", "- [ ] Applied"]
        lines.append(f"- **Daily note:** [[{daily_stem}]]")
        lines.append(f"- **Section:** {code_span(f'{hashes} {section}')}")
        lines.append(f"- **Position:** {pos_desc}")
        lines.append(f"- **Link to add:** {code_span(f'- [[{target}]]')}")
        return "\n".join(lines)

    if kind == "delete_source":
        src = action.get("source_path", "")
        # The heading names the note, not the cause. Five emission sites give
        # `reason` five different causes, and a heading that states one of them
        # contradicts the Action line beneath it for the other four — which is
        # what the hardcoded "(content captured in daily note)" did. `reason`
        # is the single statement of the cause; the heading is the index entry,
        # in the same shape as `Move note: …` and `Move attachment: …`.
        # The heading keeps the bare stem: it is an index entry, not a link, and
        # a path in it would make the section unscannable. The `**Source:**`
        # line below is the one the user clicks, so that is the one qualified.
        subject = f": {_stem(src)}" if src else ""
        lines = [f"{heading_prefix}Delete source note{subject}", "- [ ] Applied"]
        if src:
            lines.append(f"- **Source:** {_source_wikilink(src, ambiguous_sources)}")
        lines.append(f"- **Action:** Delete the note from the inbox — {action.get('reason', '')}")
        return "\n".join(lines)

    if kind == "skip":
        src = action.get("source_path")
        lines = [f"{heading_prefix}Skip — {_stem(src) if src else 'unknown source'}", "- [ ] Applied"]
        if src:
            lines.append(f"- **Source:** {_source_wikilink(src, ambiguous_sources)}")
        lines.append(f"- **Reason:** {action.get('reason', 'Skipped by user.')}")
        return "\n".join(lines)

    if kind == "insert_under_marker":
        target = action.get("target_path", "")
        anchor = action.get("anchor") or {}
        anchor_ref = code_span(anchor.get("value") or "")
        placement = action.get("placement", "inside")
        # Worded as Hashi applies each placement to a heading anchor; `after`
        # lands between the heading line and its body.
        if placement == "before":
            where = f"immediately above the heading line {anchor_ref}"
        elif placement == "after":
            where = (f"immediately below the heading line {anchor_ref}, above "
                     "the section's own body")
        else:
            where = (f"as the last lines of the section under {anchor_ref}, above "
                     "the next heading of the same or higher level")
        lines = [f"{heading_prefix}Insert {placement} {anchor_ref} in [[{_stem(target)}]]",
                 "- [ ] Applied"]
        lines.append(f"- **Target:** [[{_stem(target)}]]")
        lines.append(f"- **Anchor:** {anchor_ref} (heading, placement: {placement})")
        lines.append(f"- **Where:** {where}")
        lines.append("- **Insert this block:**")
        lines.extend(_fenced_content(action.get("content") or ""))
        return "\n".join(lines)

    if kind == "replace_section":
        target = action.get("target_path", "")
        anchor = action.get("anchor") or {}
        anchor_ref = code_span(anchor.get("value") or "")
        lines = [f"{heading_prefix}Replace the body of {anchor_ref} in [[{_stem(target)}]]",
                 "- [ ] Applied"]
        lines.append(f"- **Target:** [[{_stem(target)}]]")
        lines.append(f"- **Anchor:** {anchor_ref} (heading)")
        lines.append(
            "- **Where:** everything between that heading line and the next "
            "heading of the same or higher level is discarded; the heading "
            "line itself stays"
        )
        lines.append("- **Replace it with this block:**")
        lines.extend(_fenced_content(action.get("content") or ""))
        return "\n".join(lines)

    if kind == "replace_between_markers":
        target = action.get("target_path", "")
        start = code_span(action.get("start_marker") or "")
        scope = action.get("scope")
        if scope:
            heading = code_span(scope.get("heading") or "")
            level = scope.get("level")
            title = f"Replace Tomo's block under {heading}"
            where_scope = (f"the section under the level-{level} heading {heading}, down to the next "
                           f"heading of level {level} or above ({level} or fewer `#`)")
        else:
            title = f"Replace Tomo's block {start}"
            where_scope = "the whole note"
        lines = [f"{heading_prefix}{title} in [[{_stem(target)}]]", "- [ ] Applied"]
        lines.append(f"- **Target:** [[{_stem(target)}]]")
        lines.append(f"- **Scope:** {where_scope}")
        lines.append(f"- **Start marker line:** {start}")
        lines.append(f"- **End marker line:** {code_span(action.get('end_marker') or '')}")
        lines.append("- **Where:** every line between these two marker lines is replaced; both "
                     "marker lines and all other text stay as they are")
        content = action.get("content") or ""
        if content:
            lines.append("- **Put these lines between them:**")
            lines.extend(_fenced_lines(content))
        else:
            lines.append("- **Put these lines between them:** none — remove every line between "
                         "the two marker lines")
        return "\n".join(lines)

    if kind == "edit_note_text":
        target = action.get("path", "")
        occurrence = action.get("occurrence", "first")
        replace = action.get("replace", "")
        verb = "Replace" if replace else "Remove"
        lines = [f"{heading_prefix}{verb} text in [[{_stem(target)}]]", "- [ ] Applied"]
        lines.append(f"- **Note:** [[{_stem(target)}]]")
        lines.append(f"- **Match:** {code_span(action.get('match', ''))} ({occurrence} occurrence)")
        if replace:
            lines.append(f"- **Replace with:** {code_span(replace)}")
        else:
            lines.append("- **Replace with:** (removed)")
        return "\n".join(lines)

    if kind == "remove_up_link":
        target = action.get("path", "")
        link = action.get("link", "")
        lines = [
            f"{heading_prefix}Remove broken up:: link [[{link}]] from [[{_stem(target)}]]",
            "- [ ] Applied",
        ]
        lines.append(f"- **Note:** [[{_stem(target)}]]")
        lines.append(f"- **Link to remove:** {code_span(f'[[{link}]]')} (from the up:: line; the up:: field is kept — emptied if this was the last link)")
        return "\n".join(lines)

    if kind == "resolve_dead_link":
        note = action.get("path", "")
        tgt = action.get("target", "")
        replace = action.get("replace", "")
        verb = "Repoint" if replace else "Unlink"
        lines = [f"{heading_prefix}{verb} dead link [[{tgt}]] in [[{_stem(note)}]]", "- [ ] Applied"]
        lines.append(f"- **Note:** [[{_stem(note)}]]")
        if replace:
            lines.append(f"- **Repoint to:** {code_span(replace)} (display preserved; all forms incl. aliased/embed)")
        else:
            lines.append(f"- **Unlink:** drop the `[[ ]]` from {code_span(f'[[{tgt}]]')}, keep the display text (all forms incl. aliased/embed)")
        return "\n".join(lines)

    if kind == "edit_frontmatter":
        target = action.get("path", "")
        prop = action.get("property", "")
        op = action.get("operation")
        # value/expected may be a scalar, a list, or null — json.dumps renders
        # whatever is actually there in the artefact's own vocabulary
        # (null/[]/"" not None/[]/''), never normalises/unwraps/str()s it.
        verb = "Remove" if op == "remove" else "Set"
        lines = [f"{heading_prefix}{verb} {code_span(prop)} in [[{_stem(target)}]]", "- [ ] Applied"]
        lines.append(f"- **Note:** [[{_stem(target)}]]")
        lines.append(f"- **Property:** {code_span(prop)}")
        if op == "remove":
            lines.append("- **Change:** remove this property")
        else:
            lines.append(f"- **Change:** set to {code_span(json.dumps(action.get('value')))}")
        if "expected_absent" in action:
            lines.append("- **Guard:** property must currently be absent")
        else:
            lines.append(f"- **Guard:** current value must equal {code_span(json.dumps(action.get('expected')))}")
        return "\n".join(lines)

    # Fallback — unknown action type
    return f"{heading_prefix}(unknown action: {kind})\n- [ ] Applied"


# Known upstream doc types for the --upstream-type CLI flag.
# T1.3 (XDD-018): source_* kwargs replaced by sources list in build_tomo_block.
_UPSTREAM_TYPES: list[str] = ["suggestions", "moc-proposal", "suggestions-fan", "garden-audit"]


def _compute_sha256(file_path: str) -> str | None:
    """Compute the SHA-256 checksum of a doc's BODY (frontmatter stripped).

    Returns 'sha256:<hex>' or None on read error. Hashes the body only — Tomo
    mutates the `tomo:` frontmatter (state/updated_at) after rendering, so a
    frontmatter-inclusive hash would make every covered doc read as drifted on
    the next /inbox run (#78). The consumer side (inbox-triage._compute_checksum)
    strips identically, so recorded and current checksums stay comparable.
    """
    import hashlib

    try:
        content = Path(file_path).read_text(encoding="utf-8")
    except (FileNotFoundError, OSError):
        return None
    body = body_after_frontmatter(content)
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def compute_payload_digest(payload: dict) -> str:
    """Return 'sha256:<hex>' over the canonical serialization of an editable payload.

    Change signal for the suggestions wire (ADR-026). The digest excludes the
    'emit_digest' key and uses a canonical form (sorted keys, no incidental
    whitespace) so it is invariant to re-serialization order — only semantic
    content changes move it. A consumer recomputes the digest and compares it
    against the stored value: a mismatch means the payload was edited.
    """
    import hashlib
    import json

    editable = {k: v for k, v in payload.items() if k != "emit_digest"}
    canonical = json.dumps(
        editable, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# garden-audit: the apply-decision fields a USER edits (spec 030 Tomo-Editor).
# The change-detection digest is computed over ONLY these per-finding decision
# keys, so Tomo-generated fields (candidates, the suggested ran-marker), the
# editor's request flag (suggest_requested), the top-level approve gate
# (approved) and read-only structure (detail) never make the wire look
# "user-edited".
_GARDEN_APPLY_DECISION_KEYS = ("selected", "repoint", "replace", "file_under")


def compute_garden_audit_digest(payload: dict) -> str:
    """Return 'sha256:<hex>' over the garden-audit APPLY-decision fields only.

    Distinct from compute_payload_digest (which hashes the whole editable payload):
    the garden-audit wire carries Tomo-generated data (decision.candidates,
    decision.suggested) and editor-signal fields (decision.suggest_requested,
    top-level approved) that must
    NOT flip the change signal — only a user changing an apply decision
    (selected / repoint / replace / file_under) counts as "edited". This projects
    each finding to (id, apply-decision-keys-that-are-present) and hashes that
    canonical form. The suggestions wire is unaffected — it uses its own function.
    """
    import hashlib
    import json

    projection: list[dict] = []
    for finding in payload.get("findings") or []:
        decision = finding.get("decision")
        entry: dict = {"id": finding.get("id")}
        if isinstance(decision, dict):
            entry["decision"] = {
                k: decision[k]
                for k in _GARDEN_APPLY_DECISION_KEYS
                if k in decision
            }
        projection.append(entry)
    canonical = json.dumps(
        projection, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def unwrap_list_repr(value):
    """Unwrap a stringified list-repr `"['a', 'b']"` → the Python list `['a','b']`.

    DEFENSIVE against dirty caches: some moc-structure caches persist a
    frontmatter `up:` list as its Python str repr (e.g. "['020 Active MOC']").
    Rendered naively this leaks `[[['020 Active MOC']]]`. The real fix is upstream
    in up_parse (so freshly-explored caches are clean), but existing caches stay
    dirty until re-explored — so the renderers unwrap here too. Non-list-repr
    strings (bare stems, `[[wikilinks]]`) pass through unchanged.
    """
    if isinstance(value, str):
        s = value.strip()
        # A [[wikilink]] also starts with "[" — never treat it as a list-repr.
        if s.startswith("[") and not s.startswith("[["):
            try:
                parsed = yaml.safe_load(s)
            except yaml.YAMLError:
                parsed = None
            if isinstance(parsed, list):
                return parsed
    return value


def bare_stem(ref) -> str:
    """Bare stem of a note/MOC ref: strip [[ ]], a folder prefix, and .md.

    Shared by garden-audit-render (structural comment) and garden-audit-parser
    (confirmed_item reconstruction). Load-bearing round-trip contract: both sides
    must derive the same stem from a given ref, so it lives here (single home).
    Defensively unwraps a stringified list-repr (dirty cache) to its first element.
    """
    ref = unwrap_list_repr(ref)
    if isinstance(ref, (list, tuple)):
        ref = next((r for r in ref if r is not None and str(r).strip()), "")
    s = str(ref or "").strip()
    if s.startswith("[[") and s.endswith("]]"):
        s = s[2:-2].strip()
    s = s.rsplit("/", 1)[-1]
    if s.endswith(".md"):
        s = s[:-3]
    return s.strip()


def up_line(up_target) -> str:
    """Render an up:: value (str | list of stems) as `up:: [[a]], [[b]]`.

    The graph cache stores up:: as a multi-value list, so up_target may arrive as
    e.g. ['020 Active MOC']. Reduces to clean stems (strip [[ ]], whitespace,
    empties) so the reconstructed frontmatter line is exact — never a list repr.
    Also defensively unwraps a stringified list-repr (dirty cache) before formatting.

    Consumers: garden-audit-parser's add_relationship paths (broken_up repoint +
    filing) — it reconstructs the full replacement up:: line for Hashi's
    marker-located line replace. (The former renderer structural-comment parity
    ended with the spec-030 two-artifact split; broken_up empty=remove no longer
    uses up_line either — it emits a link-only remove_up_link action.)
    """
    up_target = unwrap_list_repr(up_target)
    raw = up_target if isinstance(up_target, (list, tuple)) else [up_target]
    stems = []
    for t in raw:
        s = str(t or "").strip()
        if s.startswith("[[") and s.endswith("]]"):
            s = s[2:-2].strip()
        if s:
            stems.append(s)
    return "up:: " + ", ".join(f"[[{s}]]" for s in stems)


def _build_tomo_block_for_instructions(metadata: dict) -> dict | None:
    """Build the tomo: block for an instructions doc from renderer metadata.

    Returns the inner block dict (without the 'tomo' wrapper key) or None
    if the metadata lacks the fields required to build a valid block.

    T1.3 (XDD-018): upstream cross-ref now stored as sources=[{path}] list.
    T1.4 (XDD-018): when upstream_body_path is present, sources[0] also
    carries a sha256 checksum computed from the cached body file.
    SDD §Implementation Gotchas: uses metadata['run_id'] (Pass-2 run),
    NOT any upstream run_id.
    """
    upstream_type = metadata.get("upstream_type")
    upstream_path = metadata.get("upstream_path")
    upstream_body_path = metadata.get("upstream_body_path")
    run_id = metadata.get("run_id")
    if not run_id:
        return None
    if upstream_type and upstream_type not in _UPSTREAM_TYPES:
        print(
            f"  [warn] Unknown upstream_type {upstream_type!r} — "
            "omitting source from tomo: block",
            file=sys.stderr,
        )
    sources_list = []
    if upstream_path and upstream_type in _UPSTREAM_TYPES:
        source: dict[str, str] = {"path": upstream_path}
        if upstream_body_path:
            checksum = _compute_sha256(upstream_body_path)
            if checksum:
                source["checksum"] = checksum
        sources_list.append(source)
    return build_tomo_block(
        doc_type="instructions",
        state="pending-apply",
        run_id=run_id,
        sources=sources_list if sources_list else None,
    )


_SOURCE_DISPLAY_FIELDS = {
    "move_note": "source_inbox_item",
    "delete_source": "source_path",
    "skip": "source_path",
}


def _source_display_paths(
    actions: list[dict], metadata: dict | None = None
) -> list[tuple[str, str]]:
    """Every `(filename, path)` this document shows for an inbox source note.

    One per display site, not per note: `colliding_names` counts distinct
    paths, so a note named twice — a `move_note`'s source reference and its own
    `delete_source` — is correctly not a collision.

    The withheld moves count too. They are gone from `actions` by the time
    this runs, but the "Not filed" sections above still name them, and they are
    exactly the notes that make a surviving namesake ambiguous: the reader sees
    three Dresden notes in one document whether or not the run files all three.
    """
    out: list[tuple[str, str]] = []
    for action in actions:
        field = _SOURCE_DISPLAY_FIELDS.get(action.get("action") or "")
        path = action.get(field) if field else None
        if path:
            out.append((_stem(path), path))
    for key in ("destination_clashes", "attachment_suppressions"):
        for withholding in (metadata or {}).get(key) or []:
            for dropped in withholding.get("dropped") or []:
                path = dropped.get("source_inbox_item")
                if path:
                    out.append((_stem(path), path))
    return out


def _withdrawn_links_note(withholdings: list[dict]) -> str:
    """The sentence that accounts for MOC bullets withdrawn with a held move.

    The user approved those bullets in Pass 1, so their absence from the
    action list is a change to what was agreed and has to be stated. Count-
    neutral, like the intro it appends to: a sentence that counted them would
    contradict the bullets underneath it in whichever case it did not
    describe. Empty when nothing was withdrawn — the reader is not told about
    a consequence that did not happen.
    """
    if any(w.get("withdrawn_moc_links") for w in withholdings):
        return (
            " Any MOC link that would have pointed at one of them was "
            "withdrawn with it."
        )
    return ""


# Guards whose own report already renders a bullet inside the "## Skipped —
# un-appliable actions" heading (spec 036 T4.3, PRD F2-AC4). A withdrawal
# whose causes name one of these nests directly under that guard's own
# bullet(s) instead of repeating in a separate list — the adjacency the
# criterion asks for; a withdrawal may nest under more than one bullet when
# its causes span more than one missing id (see `_group_delete_withdrawals`).
# `validate_destinations` and `suppress_moves_for_unfiled_attachments` render
# under their OWN "## Not filed" headings, not this one (see the two blocks
# above `render_instructions_md`'s section loop), so a withdrawal attributed
# entirely to either of those, or one that is unattributed or never declared
# a dependency, is reported only under "## Source Deletions" — as every
# withdrawal is (spec 039 T5.4: one report per item).
#
# A proper SUBSET of `WITHDRAWAL_GUARDS` (render_helpers.py, the documented
# SSoT for the five guard names) — not all five render inline, only the
# three whose own report already lives under THIS heading. Asserted, not
# just commented, so a sixth guard added to `WITHDRAWAL_GUARDS` without a
# decision about inline placement is caught here rather than silently
# defaulting to no inline placement (code-quality review advisory, 2026-09-17:
# nothing previously validated the four independent copies of this list
# against each other).
_INLINE_WITHDRAWAL_GUARDS = frozenset({
    "filter_missing_daily_notes",
    "filter_unappliable_relationships",
    "filter_unresolvable_moc_links",
})
assert _INLINE_WITHDRAWAL_GUARDS <= set(WITHDRAWAL_GUARDS), (
    "_INLINE_WITHDRAWAL_GUARDS names a guard absent from "
    "render_helpers.WITHDRAWAL_GUARDS — keep the two lists in sync"
)


def _group_delete_withdrawals(
    delete_withdrawals: list[dict],
) -> dict[str, list[dict]]:
    """Bucket withdrawals by EVERY missing id their causes name.

    A withdrawal's `causes` are NOT guaranteed to share one guard-and-id:
    `_build_daily_update_actions`'s `ids_by_origin`
    (`tomo/scripts/lib/render_actions.py`) accumulates one origin's
    daily-action ids across every day that origin touches, so one
    `delete_source`'s `depends_on` can legitimately name two different
    `update_tracker`/`update_log_entry` ids for two different missing daily
    notes — the SAME guard (`filter_missing_daily_notes`), two different
    `missing_id`s. That case is reachable today, not a future-only
    possibility (code-quality review, code-review 2026-09-17): reading only
    `causes[0]` would nest the withdrawal under one daily bullet and leave
    the second bullet silent about it, exactly the F2-AC4 adjacency failure
    this function exists to prevent. So every cause is joined, not just the
    first — a withdrawal whose causes name ids at two inline-guard bullets
    nests under both. A missing id repeated across two causes (unreachable
    today per the "structurally disjoint" note on `WITHDRAWAL_GUARDS`, but
    guarded regardless) contributes the withdrawal to that bucket once, not
    twice.

    Returns `by_missing_id`, mapping a missing id to the withdrawals that name
    it in any cause, for a guard rendered inside "## Skipped"
    (`_INLINE_WITHDRAWAL_GUARDS`). A withdrawal with no inline-guard cause is
    not returned: it is reported once under "## Source Deletions".
    """
    by_missing_id: dict[str, list[dict]] = {}
    for withdrawal in delete_withdrawals:
        causes = withdrawal.get("causes") or []
        inline_missing_ids: list[str] = []
        for cause in causes:
            guard = cause.get("guard")
            missing_id = cause.get("missing_id")
            if guard in _INLINE_WITHDRAWAL_GUARDS and missing_id:
                if missing_id not in inline_missing_ids:
                    inline_missing_ids.append(missing_id)
        if inline_missing_ids:
            for missing_id in inline_missing_ids:
                by_missing_id.setdefault(missing_id, []).append(withdrawal)
    return by_missing_id


def _withdrawal_note_ref(withdrawal: dict) -> str:
    """The `[[…]]` for a withdrawal's source note, or a plain fallback."""
    stem = _stem(withdrawal.get("source_path") or "")
    return f"[[{stem}]]" if stem else "this note"


def _withdrawal_detail(withdrawal: dict) -> str:
    """The plain-language reason clause shared by both withdrawal renderings
    below — `describe_withdrawal_cause_for_user`'s join across every cause.

    Deduplicates identical phrases, preserving first-appearance order. The
    user-facing form (ADR-11) deliberately drops the `missing_id` that the
    technical sibling `describe_withdrawal_cause` embeds, so two causes from
    the SAME guard (e.g. two missing daily notes, both
    `filter_missing_daily_notes`) collapse to the identical sentence — joining
    them unconditionally doubled the sentence instead of stating it once
    (live Pass-2 run, 2026-09-18). Two causes from DIFFERENT guards still
    produce two distinct phrases and both survive the dedup.
    """
    causes = withdrawal.get("causes") or []
    phrases: list[str] = []
    for c in causes:
        phrase = describe_withdrawal_cause_for_user(c)
        if phrase not in phrases:
            phrases.append(phrase)
    return "; ".join(phrases) or "no reason was ever recorded for this delete"


def _render_withdrawal_bullet(withdrawal: dict, indent: str) -> str:
    """One withdrawal, in plain language, under "## Skipped": which note it
    kept and why.

    User-facing (ADR-11, "no executor internals in the rendered text") — no
    action id, no wire action name (`delete_source`), no guard function name.
    `describe_withdrawal_cause` (render_helpers.py) stays technical for
    stderr; this reads `describe_withdrawal_cause_for_user`, its markdown
    sibling, so the two surfaces now legitimately differ — see
    docs/tomo/scripts/lib/render_helpers.md. Metadata only (Constitution L2):
    the note's own stem and the cause phrase — never note content.

    Leads with `⚠️ **Delete withheld:**` — the owner's own request, matching
    the `⚠️ **<label>:**` convention `suggestions-reducer.py` already uses for
    a hard-guard notice (Pass 1). This bullet states the same class of fact —
    an approved action was NOT performed — so it earns the same visual
    weight, not a plain unmarked bullet indistinguishable from the applied
    actions around it.
    """
    return (
        f"{indent}- ⚠️ **Delete withheld:** {_withdrawal_note_ref(withdrawal)} "
        f"— {_withdrawal_detail(withdrawal)}"
    )


def _render_unchecked_target_notice(source: str, target: str) -> str:
    """One move whose target the vault did not answer for (spec 039 F3-AC6).

    Two surfaces, like `_render_skipped_asset_notice`: the move's own block in
    the instruction document and the run-level shell relay. Both call this.
    """
    return (
        f"- ⚠️ **Target not checked:** {code_span(source)} — "
        f"{unchecked_target_sentence(target)}."
    )


def _attachment_report_lines(source: str, report: dict) -> list[str]:
    """The lines a move's block carries for what the plan learned about it."""
    lines: list[str] = []
    target = report.get("target") or ""
    if report.get("folder_created"):
        lines.append(
            f"- **New folder:** {folder_created_sentence(target.rpartition('/')[0])}"
        )
    if report.get("unchecked"):
        lines.append(_render_unchecked_target_notice(source, target))
    if report.get("qualified_reason"):
        lines.append(
            "- **Embed written with path:** "
            f"{qualified_embed_sentence(target, report['qualified_reason'])}"
        )
    return lines


def unchecked_target_notices(
    actions: list[dict], attachment_reports: dict[str, dict] | None
) -> list[str]:
    """The unchecked-target notice for every move still in `actions`, in
    action order — the same lines the document's move blocks carry."""
    reports = attachment_reports or {}
    notices = []
    for a in actions:
        if a.get("action") != "move_asset":
            continue
        report = reports.get(a.get("source"))
        if report and report.get("unchecked"):
            notices.append(_render_unchecked_target_notice(a["source"], report["target"]))
    return notices


def _render_unresolved_conflict_bullet(entry: dict) -> str:
    """One attachment conflict the owner did NOT resolve by rename (spec 037
    T4.2, PRD C2/S2): named individually under "## Skipped", same `⚠️
    **<label>:**` register as `_render_withdrawal_bullet` — an approved item
    is not fully settled, the same class of fact.

    Only `skipped_assets` entries of kind `vault_collision_held` reach here.
    An `ignore` used to as well; it is reported once, at its own move, since
    spec 039 T5.4 (see `unresolved_conflicts` in `render_instructions_md`).

    Owner ruling 2026-09-27: a `vault_collision_held` source is deliberately
    named in BOTH this block and "Attachment not filed" (see the module
    docstring and docs/tomo/scripts/lib/render_md.md:384-402) — but the two
    bullets must not state the same SENTENCE. "Attachment not filed" reused
    `reason` (`_build_move_asset_actions`'s own words) plus a remedy clause;
    this block used to reuse that exact `reason` string too, so the second
    bullet read as the first minus the remedy. This block instead states the
    decision and its consequence in its own words — "Attachment not filed"
    is left to answer where the file is and what to do about it, and stays
    the only place a `reason` clause or the remedy clause appears.
    """
    source = entry.get("source") or "?"
    # Both `keep_in_inbox` and a degraded rename land here under one `kind`
    # (spec 037 T3.1), and this sentence must be true of BOTH.
    #
    # It is therefore PASSIVE, deliberately. An earlier version read "the
    # owner declined to file it" — true of a held attachment, false of a
    # degraded rename, where the owner asked for a rename and this run could
    # not recover the name. `render_actions.py`'s own comment at the site that
    # creates this kind says so in as many words: "Reporting the second as a
    # choice would tell them they decided something they did not." Corrected
    # 2026-09-27 after a code-quality review caught the regression.
    #
    # The distinction is not lost, only relocated: `reason` states which of
    # the two happened, and "Attachment not filed" is the block that carries
    # `reason`. This block says only that the conflict remains.
    destination = entry.get("destination") or "?"
    detail = (
        f"it was not filed over the occupied destination "
        f"{code_span(destination)}, so it stays unmoved"
    )
    return f"- ⚠️ **Conflict remains:** {code_span(source)} — {detail}"


def _render_withdrawn_delete_notice(withdrawal: dict) -> str:
    """One withdrawn delete, stated where its absence would otherwise be
    silent: under "## Source Deletions" itself, not only cross-referenced
    from "## Skipped" (spec 035 T-delete-reaches-user). A user who ticked a
    delete and sees no entry for its note under this heading has no way to
    tell "withheld on purpose" from "the run forgot it" — this bullet is the
    difference. Same plain-language register as `_render_withdrawal_bullet`
    (ADR-11) — no action id, no guard function name; metadata only
    (Constitution L2).

    Leads with `⚠️ **Not deleted:**` — see `_render_withdrawal_bullet`'s
    docstring for why this notice carries the same marker.
    """
    return (
        f"- ⚠️ **Not deleted:** {_withdrawal_note_ref(withdrawal)} "
        f"— {_withdrawal_detail(withdrawal)}"
    )


def withdrawn_delete_notices(withdrawals: list[dict]) -> list[str]:
    """One notice per note and reason: a source can have two deletes, one the
    user ticked and one from its daily entry (spec 052)."""
    notices = {
        (w.get("source_path"), _withdrawal_detail(w)): _render_withdrawn_delete_notice(w)
        for w in withdrawals
    }
    return list(notices.values())


def _render_skipped_asset_notice(entry: dict) -> str:
    """One withheld attachment, as a single owner-facing sentence: what was
    withheld, which attachment, and what the owner can do about it.

    A function rather than an inline `body_parts.append` because this sentence
    has two surfaces — the instruction document's "**Attachments still in the
    inbox**" block and the run-level relay `instruction-render.py` writes for
    the Pass-2 shell report. Both call this, so they cannot drift apart; the
    withheld-delete notice beside it works the same way, and the comment at
    its relay call site states the reason outright.

    `remedy` is joined on after a full stop, so every remedy starts with a
    capital: T4.4's live run rendered "...karte.png'. no action needed", a
    sentence opening in lower case. The remedy itself comes from
    `lib.refusal_sentences.withheld_attachment_remedy` — the one remedy per
    kind the "Not filed" section uses too (owner ruling 2026-10-12).

    ADR-11: no executor internals in rendered text — `move_asset` is a wire
    action name, not a word the owner should ever need to know.
    """
    source = entry.get("source") or "?"
    reason = entry.get("reason") or "?"
    kind = entry.get("kind")
    try:
        # One remedy per kind, shared with the "Not filed" section
        # (render_actions._attachment_suppression_reason) — spec 039 T5.4.
        remedy = withheld_attachment_remedy(kind, entry.get("destination"))
    except ValueError:
        # A missing or unrecognized kind must never silently fall
        # back to another kind's remedy — that is how a new skip
        # reason would quietly inherit the wrong instruction. Loud
        # on purpose, in the document and in the shell report.
        remedy = f"(No remedy defined for skip kind {kind!r} — check render_md.py)"
    return f"- ⚠️ **Attachment not filed:** {code_span(source)} — {reason}. {remedy}."


_WITHHELD_EXTENSION_REMEDIES = {
    "absent": (
        "Check whether the MOC was renamed or deleted; to extend it, run "
        "`/moc-propose around:` with its current name"
    ),
    "unverifiable": "Re-run `/inbox` once Kado answers",
    "ambiguous": (
        "Give one of these notes a different name, then run `/moc-propose "
        "around:` again"
    ),
}


def _render_withheld_extension(w: dict) -> str:
    """One bullet for an extension withheld by filter_missing_extension_targets."""
    reason = w.get("reason") or "?"
    paths = w.get("paths") or []
    if paths:
        reason += " (" + ", ".join(code_span(p) for p in paths) + ")"
    remedy = _WITHHELD_EXTENSION_REMEDIES.get(
        w.get("kind"), f"(no remedy defined for kind {w.get('kind')!r} — check render_md.py)"
    )
    return (
        f"- [[{w.get('target_moc') or '?'}]] — {reason}; nothing was written for "
        f"its {w.get('member_count', 0)} member(s). {remedy}."
    )


def render_instructions_md(actions: list[dict], metadata: dict, cfg: dict) -> str:
    """Produce the full human-readable instruction set markdown."""
    import yaml

    fm_lines = ["---"]
    fm_lines.append("type: tomo-instructions")
    fm_lines.append(f"cssclasses: [{TOMO_DOC_CSSCLASS}]")
    # Emit the tomo: block (F-47 AC-1.3) when run_id is present in metadata.
    tomo_block = _build_tomo_block_for_instructions(metadata)
    if tomo_block is not None:
        # Serialize the nested block as indented YAML (strip trailing newline).
        tomo_yaml = yaml.dump(
            {"tomo": tomo_block},
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        ).rstrip()
        fm_lines.append(tomo_yaml)
    fm_lines.append(f"generated: {metadata['generated']}")
    if metadata.get("profile"):
        fm_lines.append(f"profile: {metadata['profile']}")
    if metadata.get("tomo_version"):
        fm_lines.append(f"tomo_version: \"{metadata['tomo_version']}\"")
    fm_lines.append(f"action_count: {len(actions)}")
    fm_lines.append("---")
    fm = "\n".join(fm_lines)

    # Group actions by section (preserving order within each section)
    by_section: dict[str, list[dict]] = {key: [] for key, _ in SECTION_TITLES}
    for a in actions:
        by_section.setdefault(_md_section_for(a), []).append(a)

    body_parts: list[str] = [fm, "", "# Instructions", ""]

    # Which inbox filenames this document names more than one note by. Taken
    # over every source-display site at once, because a name is ambiguous to
    # the reader of the whole document, not of one section.
    ambiguous_sources = colliding_names(_source_display_paths(actions, metadata))

    # Every delete_source the run withdrew (spec 036 T4.3 join). Read once,
    # here, because it drives two things below: whether "## Source Deletions"
    # carries a withdrawn-delete notice (spec 035 T-delete-reaches-user), and
    # the "## Skipped" adjacency grouping further down.
    delete_withdrawals = metadata.get("delete_withdrawals") or []

    # Destination clashes (spec 034 F7 / ADR-4) lead the document. Every other
    # report in this file is a skip the user can act on later; this one is the
    # only place where an item the user APPROVED was deliberately not filed, so
    # it must be read before the action list rather than after it.
    destination_clashes = metadata.get("destination_clashes") or []
    if destination_clashes:
        # Kind-neutral wording, deliberately. A run collision names two
        # claimants and a vault collision names one, so a heading or intro
        # that counted them would contradict the bullets underneath it in
        # whichever case it did not describe. Each bullet's own reason says
        # which kind it is. Under CON-2 the user approves on what this
        # document says, so it must not miscount what it withheld.
        body_parts.append("## Not filed — a destination is claimed twice")
        body_parts.append("")
        body_parts.append(
            "**No move was emitted for the items below, deliberately.** Two "
            "notes cannot share one path, and choosing between them would be "
            "a guess. Give one of them a different name and re-run Pass 2 — "
            "the run does not need restarting. Every source note below is "
            "untouched in the inbox."
            + _withdrawn_links_note(destination_clashes)
        )
        body_parts.append("")
        for clash in destination_clashes:
            body_parts.append(f"- {code_span(str(clash.get('destination')))} — {clash.get('reason')}")
            for d in clash.get("dropped") or []:
                # The kind-scoped mapping (source_inbox_item for a move_note,
                # source for a create_moc — spec 036 T2.2) is resolved once,
                # in validate_destinations, where each claimant's own fields
                # are built; this renderer just reads the result.
                origin = d.get("origin") or "?"
                body_parts.append(
                    f"    - `{d.get('id')}` **{d.get('title')}** "
                    f"— source note {code_span(origin)}"
                )
        body_parts.append("")

    # Spec 034 T6.0c. Its own section, deliberately NOT under either "Not
    # filed" heading: nothing was withheld here. The MOC IS created — once
    # instead of twice, with every approved proposal's tags and supporting
    # items combined. Describing a merge as a withholding is the exact class of
    # defect T5.5 was written to remove. Placed before the action list for the
    # same reason the clash section is: it changes what that list contains, and
    # under CON-2 the user approves on what this document says.
    merged_moc_proposals = metadata.get("merged_moc_proposals") or []
    if merged_moc_proposals:
        body_parts.append("## Merged — proposals resolving to one Name")
        body_parts.append("")
        body_parts.append(
            "**One MOC was created for each group below, not one per approved "
            "proposal.** Every proposal in a group resolved to the same Name, "
            "so they were combined rather than emitted twice — each one's tags "
            "and supporting items are in the MOC that was created. Nothing was "
            "withheld and nothing needs re-running. If a group was meant to be "
            "separate MOCs, give one of them a different Name and re-run Pass 2."
        )
        body_parts.append("")
        for record in merged_moc_proposals:
            body_parts.append(f"- {code_span(str(record.get('name')))} — {record.get('reason')}")
            for absorbed in record.get("absorbed") or []:
                body_parts.append(f"    - also approved as **{absorbed}**")
        body_parts.append("")

    # Spec 034 T5.4 / ADR-6. Its own section, not a second bullet kind under
    # the clash heading: the two withholdings have different remedies — rename
    # a NOTE for a destination clash, rename a FILE here — and a reader who
    # cannot tell them apart cannot act on either.
    attachment_suppressions = metadata.get("attachment_suppressions") or []
    if attachment_suppressions:
        body_parts.append("## Not filed — an attachment could not be filed with it")
        body_parts.append("")
        body_parts.append(
            # Kind-neutral, like the clash intro above and for the same
            # reason: a collision is fixed by renaming a file, a malformed
            # inbox path is not. Each bullet carries its own remedy.
            "**No move was emitted for the notes below, deliberately.** Their "
            "attachments stay in the inbox, and a note filed away from a file "
            "it embeds would depend on that file indefinitely — nothing moves "
            "it later. Each line below says what to fix and which command to "
            "run. Every source note below is untouched in the inbox."
            + _withdrawn_links_note(attachment_suppressions)
        )
        body_parts.append("")
        for s in attachment_suppressions:
            body_parts.append(f"- {s.get('reason')}")
            for d in s.get("dropped") or []:
                origin = d.get("source_inbox_item") or "?"
                body_parts.append(
                    f"    - `{d.get('id')}` **{d.get('title')}** "
                    f"— source note {code_span(origin)}"
                )
        body_parts.append("")

    # Computed before the action loop, not beside the "Skipped" block that
    # also reads these remedies further down: the move_asset block is rendered
    # here, and an `ignore`d conflict is annotated in the block it belongs to
    # rather than only at the end of the document (owner request 2026-09-28).
    ignored_conflict_sources = {
        r.get("source")
        for r in (metadata.get("attachment_conflict_remedies") or [])
        if r.get("remedy") == "ignore" and r.get("source")
    }
    attachment_reports = metadata.get("attachment_reports") or {}

    for key, title in SECTION_TITLES:
        bucket = by_section.get(key) or []
        # "Source Deletions" carries a notice for every withdrawn delete
        # (spec 035 T-delete-reaches-user) even when no delete_source action
        # survived — the heading is then created SOLELY to carry it, so a
        # ticked delete's absence never reads as silent. Every other section
        # is unaffected: withdrawn_here is empty for them.
        withdrawn_here = delete_withdrawals if key == "deletions" else []
        if not bucket and not withdrawn_here:
            continue
        body_parts.append(f"## {title}")
        body_parts.append("")
        for part in with_section_headings(bucket):
            body_parts.append(
                part if isinstance(part, str)
                else _render_action_md(part, cfg, ambiguous_sources, ignored_conflict_sources,
                                       attachment_reports, by_section.get("moc_links") or [])
            )
            body_parts.append("")
        body_parts.extend(withdrawn_delete_notices(withdrawn_here))
        if withdrawn_here:
            body_parts.append("")

    # Skipped daily-note actions (#37/I38): surfaced so the user knows a log
    # entry / tracker was dropped because its daily note does not exist (Hashi
    # cannot create one). Create the daily note and re-run to apply these.
    skipped_daily = metadata.get("skipped_daily") or []
    skipped_rel = metadata.get("skipped_rel") or []
    skipped_assets = metadata.get("skipped_assets") or []
    dropped_sources = metadata.get("dropped_sources") or []
    unresolvable_links = metadata.get("unresolvable_moc_links") or []
    # spec 037 T4.2 (PRD C2/S2): every attachment conflict Pass 2 did NOT
    # resolve by rename and that no other line already reports. `skipped_
    # assets` unifies `keep_in_inbox` and a degraded rename under one
    # `vault_collision_held` kind (spec 037 T3.1); it is sourced from there,
    # never by filtering `attachment_conflict_remedies` on `remedy !=
    # "rename"` — a degraded rename's own remedy field still reads "rename".
    # An `ignore` is NOT listed here (spec 039 T5.4, owner ruling 2026-10-12:
    # one report per item): its move is emitted and its own block carries the
    # "Destination was occupied" disclosure; an ignored move the plan withheld
    # instead is already an "Attachment not filed" bullet.
    unresolved_conflicts = [
        s for s in skipped_assets if s.get("kind") == "vault_collision_held"
    ]
    # spec 036 T4.3 (PRD F2-AC4): a withdrawal whose cause is one of THIS
    # section's own guards is nested under the matching bullet below, so the
    # withheld action and the delete it withdrew read together. Every
    # withdrawal — nested or not — is already stated once under "## Source
    # Deletions" (`withdrawn_here` above), with its cause; the old catch-all
    # "Delete withdrawn" block repeated that statement for the rest and was
    # removed (spec 039 T5.4, owner ruling 2026-10-12: one report per item).
    # A withdrawal alone therefore no longer opens "## Skipped".
    withdrawals_by_id = _group_delete_withdrawals(delete_withdrawals)
    unchecked_extensions = [
        r for r in metadata.get("extension_reports") or []
        if not r.get("outgoing_checked")
    ]
    if unchecked_extensions:
        body_parts.append("## MOC extensions")
        body_parts.append("")
        for r in unchecked_extensions:
            body_parts.append(
                f"**Already-linked check unavailable** — [[{r.get('target_moc')}]]: "
                "Kado could not list the MOC's links, so a line was added for "
                "every ticked member. Remove any duplicate line from the MOC "
                "after applying.")
            body_parts.append("")
    withheld_extensions = metadata.get("withheld_extensions") or []
    # skipped_rel has its own block below; a change is reported once here.
    own_block = {a.get("id") for a in skipped_rel}
    left_out_lines = left_out_notices(
        [r for r in metadata.get("left_out") or [] if r.get("id") not in own_block])
    if (left_out_lines or skipped_daily or skipped_rel or skipped_assets or dropped_sources
            or unresolvable_links or unresolved_conflicts or withheld_extensions):
        body_parts.append("## Skipped — un-appliable actions")
        body_parts.append("")
        if withheld_extensions:
            body_parts.append(
                "**MOC extension not applied** — no `up::` and no MOC line was "
                "written for these extensions:")
            body_parts.append("")
            for w in withheld_extensions:
                body_parts.append(_render_withheld_extension(w))
            body_parts.append("")
        if unresolved_conflicts:
            # Named individually, never counted (PRD/C2 — "names each one
            # rather than counting them"): a count above bullets that already
            # name every source is redundant when right and misleading the
            # moment the two drift, which a bare `f"{n} conflicts remain"`
            # gives no test any way to catch.
            # The heading states the OUTCOME, never the reason — for the same
            # reason `_render_unresolved_conflict_bullet` is passive. An
            # earlier version read "the owner chose otherwise", which is false
            # for a degraded rename: `skipped_assets` unifies keep-in-inbox and
            # a degraded rename under one `vault_collision_held` kind (see
            # below), so both render here, and in the second case the owner
            # chose `rename` and this run lost the name. Found in T4.4's live
            # keep-in-inbox run, where the claim happened to be true — the
            # bullet had been made passive in T4.2 and the heading above it
            # was never revisited.
            body_parts.append(
                "**Conflicts not resolved by rename** — Pass 2 did not file "
                "these over their occupied destinations:")
            body_parts.append("")
            for entry in unresolved_conflicts:
                body_parts.append(_render_unresolved_conflict_bullet(entry))
            body_parts.append("")
        if left_out_lines:
            body_parts.append(
                "**Changes left out** — you approved them, but they are not in "
                "these instructions:")
            body_parts.append("")
            body_parts.extend(left_out_lines)
            body_parts.append("")
        if skipped_daily:
            body_parts.append(
                "**Daily note missing** — Create the daily note in Obsidian "
                "and re-run `/inbox` to apply:")
            body_parts.append("")
            for a in skipped_daily:
                stem = _stem(a.get("daily_note_path")) or a.get("date", "?")
                detail = a.get("content") or a.get("field") or a.get("target_stem") or ""
                body_parts.append(f"- `{a.get('action')}` → [[{stem}]] — {detail}".rstrip(" —"))
                for w in withdrawals_by_id.get(a.get("id")) or []:
                    body_parts.append(_render_withdrawal_bullet(w, indent="    "))
            body_parts.append("")
        if skipped_rel:
            body_parts.append(
                "**Up-link child not found** — The child note was missing or "
                "non-markdown at render time. Create the note and re-run `/inbox` "
                "to add the up-link:")
            body_parts.append("")
            for a in skipped_rel:
                target = a.get("target_moc_path") or "?"
                error = a.get("error") or "?"
                line = a.get("line") or ""
                body_parts.append(f"- `add_relationship` → {code_span(target)} [{error}] — {line}".rstrip(" —"))
                for w in withdrawals_by_id.get(a.get("id")) or []:
                    body_parts.append(_render_withdrawal_bullet(w, indent="    "))
            body_parts.append("")
        if skipped_assets:
            # Deliberately NOT the bullet's own label: the bullets below each
            # begin "**Attachment not filed:**", and repeating that verbatim as
            # the heading made the block read as an echo of itself. The
            # "Conflicts not resolved by rename" block above never did this.
            body_parts.append(
                "**Attachments still in the inbox** — none of these were filed:")
            body_parts.append("")
            for s in skipped_assets:
                # Same sentence the run-level relay writes for the shell
                # report — one function, two surfaces.
                body_parts.append(_render_skipped_asset_notice(s))
            body_parts.append("")
        if dropped_sources:
            body_parts.append(
                "**Source note not read** — no note was created for these items, "
                "and no stub was fabricated. Their source notes are untouched in "
                "the inbox and will be proposed again on the next `/inbox`:")
            body_parts.append("")
            for d in dropped_sources:
                name = d.get("title") or d.get("source_path") or d.get("id") or "?"
                probed = d.get("probed_path") or "?"
                reason = d.get("reason") or "?"
                kind = d.get("kind")
                if kind == "unverifiable":
                    remedy = (
                        "Kado did not answer for this path — a connection or "
                        "permission problem, not a missing note; re-run `/inbox` "
                        "once Kado is reachable"
                    )
                elif kind == "not-found" and d.get("item_key"):
                    remedy = "the note has moved or been deleted since Pass 1"
                elif kind == "not-found":
                    remedy = (
                        "this document carries no path for the item, so only the "
                        "inbox root was tried — a note in a subfolder is not found "
                        "this way"
                    )
                else:
                    # A missing or unrecognised kind must never inherit one of
                    # the remedies above — misdiagnosing the cause is the whole
                    # failure this section was rewritten to stop.
                    remedy = f"(no remedy defined for drop kind {kind!r} — check render_md.py)"
                body_parts.append(f"- {name} → probed {code_span(probed)} — {reason}; {remedy}.")
            body_parts.append("")
        if unresolvable_links:
            body_parts.append(
                # Cause-neutral by construction: two of the three bullets
                # below say the MOC's existence is UNKNOWN, so an intro that
                # asserts absence — or that the instruction is impossible —
                # contradicts a sibling two lines down. Each bullet carries
                # its own claim; this sentence carries none.
                "**MOC link not offered** — no instruction was emitted for the "
                "links below: the run could not confirm the target MOC exists, "
                "and a bullet is only ever written into a MOC the run has "
                "located. Each line says what the run learned and what to do "
                "about it — the reasons differ, and so do the remedies. The "
                "source notes are filed as usual; only the bullet on the MOC "
                "was not written:")
            body_parts.append("")
            for r in unresolvable_links:
                moc = r.get("target_moc") or "?"
                src = r.get("source_note_title") or "?"
                cause = r.get("cause")
                if cause == "absent":
                    remedy = (
                        "MOC not found — create it (or correct the name in the "
                        "suggestions document) and re-run Pass 2"
                    )
                elif cause == "unchecked":
                    remedy = (
                        "MOC could not be checked: Kado was not available for "
                        "this run, so nothing was asked about it — re-run "
                        "`/inbox` with Kado running"
                    )
                elif cause == "probe-failed":
                    remedy = (
                        "MOC could not be checked: the Kado lookup failed — a "
                        "connection or permission problem, not a missing MOC; "
                        "re-run `/inbox` once Kado answers"
                    )
                else:
                    # A missing or unrecognised cause must never inherit one of
                    # the sentences above: telling the user a MOC is gone when
                    # nothing was checked is the conflation this section exists
                    # to prevent.
                    remedy = (
                        f"(no remedy defined for cause {cause!r} — check "
                        "render_md.py)"
                    )
                body_parts.append(f"- [[{moc}]] ← [[{src}]] — {remedy}.")
                for w in withdrawals_by_id.get(r.get("id")) or []:
                    body_parts.append(_render_withdrawal_bullet(w, indent="    "))
            body_parts.append("")
    return "\n".join(body_parts).rstrip() + "\n"


def backfill_supporting_items_parents(confirmed: list[dict]) -> None:
    """Prepend each create_moc's title into its supporting items' parent_mocs.

    The suggestions doc cannot offer a not-yet-existing MOC as a parent option
    at review time, so supporting_items on the Proposed MOC block is the only
    way atomic notes get linked under a new MOC. This back-fill makes the
    relationship explicit BEFORE the rendering loop runs, so:

      - Rendered atomic notes pick up `up:: [[<new MOC>]]` via the {{up}} token
        (which reads parent_moc — the primary/first parent).
      - `build_actions` emits the link_to_moc down-links naturally via parent_mocs;
        the supporting_items expansion path deduplicates against it.

    Mutates `confirmed` in place. Safe to call multiple times (idempotent).
    """
    id_index = {it.get("id"): it for it in confirmed if it.get("id")}
    for item in confirmed:
        if item.get("action") != "create_moc":
            continue
        new_moc_title = item.get("title", "")
        if not new_moc_title:
            continue
        for sid in _parse_supporting_items(item.get("supporting_items")):
            sup = id_index.get(sid)
            if not sup or sup.get("action") == "create_moc":
                continue
            parents = sup.get("parent_mocs") or []
            # Normalise: strip to bare stems for comparison; prepend the new MOC
            # only if not already present under any naming convention.
            already = any(_moc_stem(p) == _moc_stem(new_moc_title) for p in parents)
            if not already:
                sup["parent_mocs"] = [new_moc_title] + list(parents)
            # Set primary parent_moc if empty — this is the field the rendering
            # loop reads to populate {{up}}.
            if not sup.get("parent_moc"):
                sup["parent_moc"] = new_moc_title

