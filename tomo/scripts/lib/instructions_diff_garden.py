# version: 0.3.0
"""instructions_diff_garden.py — garden-audit mode of the coverage audit.

Extracted from instructions-diff.py (#216). Garden-audit envelopes carry
`garden_action` items with their own count math, so they get a separate
report path (spec 030) that `run_diff` routes to by shape.
"""
from __future__ import annotations

from lib.instructions_diff_left_out import (
    LeftOutRecords,
    markers_of,
    same_name,
    same_path,
)
from lib.instructions_diff_reconcile import _unresolvable_link_notes
from lib.profile_conventions import Conventions, marker_word

# ── Garden-audit mode (spec 030) ──────────────────────────────────────────────
# Garden confirmed_items are semantic fix items keyed by garden_action, not the
# suggestions manifest shape — without this mode every garden item was
# miscounted as an expected move_note and the coverage audit hard-failed on
# ANY garden-audit doc (pre-existing gap, fixed 2026-07-23).

GARDEN_ACTION_ORDER = [
    "resolve_dead_link", "remove_up_link", "link_to_moc", "add_relationship",
    "edit_frontmatter",
]

# garden_action → instruction kinds it must produce (mirrors
# render_actions.build_garden_audit_actions).
_GARDEN_EXPECTED_KINDS: dict[str, tuple[str, ...]] = {
    "resolve_dead_link": ("resolve_dead_link",),
    "remove_up_link": ("remove_up_link",),
    "add_relationship": ("add_relationship",),
    "file_note": ("link_to_moc", "add_relationship"),
    "edit_frontmatter": ("edit_frontmatter",),
}


def _is_garden_parsed(parsed: dict) -> bool:
    """True when the parsed envelope is garden-audit-shaped (garden_action items)."""
    items = parsed.get("confirmed_items") or []
    return bool(items) and all("garden_action" in i for i in items)


def _garden_action_matches(kind: str, item: dict, action: dict) -> bool:
    """True when `action` is the `kind` this garden item owes, by its path
    anchor (mirrors build_garden_audit_actions field wiring)."""
    if action["action"] != kind:
        return False
    if kind == "link_to_moc":  # file_note bullet on the MOC
        return action.get("source_note_title") == item.get("stem", "")
    if kind == "add_relationship":
        return action.get("target_moc_path") == item.get("path", "")
    if action.get("path") != item.get("path", ""):
        return False
    if kind == "resolve_dead_link":
        return action.get("target") == item.get("target")
    return kind != "remove_up_link" or action.get("link") == item.get("link")


def _garden_item_covered(
    item: dict, actions: list[dict], withheld_link_titles: set[str] | None = None,
) -> bool:
    """True when every instruction kind this garden item owes exists.

    `withheld_link_titles` names the source notes whose `link_to_moc` the
    renderer deliberately withheld (spec 034 T6.0d): a garden `file_note` whose
    File-under value names a MOC Kado cannot confirm reaches the same guard the
    suggestions path does, and an absent instruction there is the guard
    working, not a coverage gap.
    """
    return all(
        any(_garden_action_matches(kind, item, a) for a in actions)
        for kind in _GARDEN_EXPECTED_KINDS.get(item.get("garden_action"), ())
        if not (kind == "link_to_moc" and item.get("stem", "") in (withheld_link_titles or set()))
    )


def _take_record(kind: str, item: dict, records: LeftOutRecords, markers: Conventions) -> bool:
    """Whether the change `kind` this item owes was left out on purpose."""
    if kind == "link_to_moc":
        return records.take(kind, same_name(item.get("target_moc")), item.get("stem")) is not None
    field = {
        "resolve_dead_link": item.get("target"),
        "remove_up_link": item.get("link"),
        "add_relationship": markers.parent_marker,
        "edit_frontmatter": marker_word(markers.parent_marker),
    }[kind]
    return records.take(kind, same_path(item.get("path")), field) is not None


def run_diff_garden(parsed: dict, instrs: dict) -> tuple[int, list[str]]:
    """Garden-audit coverage: expected instruction counts per garden_action vs
    actual, plus per-item path-anchored coverage. Same envelope as run_diff."""
    confirmed = parsed.get("confirmed_items") or []
    actions = instrs.get("actions") or []

    # The MOC links this run withheld because their target could not be
    # confirmed. Garden `file_note` items flow through the same renderer and
    # the same guard, so the same subtraction applies — see
    # _subtract_unresolvable_links for why a raw [DIFF] is the wrong answer.
    unresolvable_links = (instrs.get("tomo") or {}).get(
        "unresolvable_moc_links") or []
    withheld_link_titles = {
        r.get("source_note_title") for r in unresolvable_links
        if r.get("source_note_title")
    }

    expected_counts: dict[str, int] = {k: 0 for k in GARDEN_ACTION_ORDER}
    for item in confirmed:
        for kind in _GARDEN_EXPECTED_KINDS.get(item.get("garden_action"), ()):
            if kind == "link_to_moc" and item.get("stem") in withheld_link_titles:
                continue
            expected_counts[kind] = expected_counts.get(kind, 0) + 1

    # One action answers for one item. An item without one needs a record of
    # its own (spec 052), so two fixes on one line cannot hide behind each other.
    records = LeftOutRecords(instrs)
    markers = markers_of(instrs)
    unclaimed = list(actions)
    owed = [(item, kind) for item in confirmed
            for kind in _GARDEN_EXPECTED_KINDS.get(item.get("garden_action"), ())
            if not (kind == "link_to_moc" and item.get("stem") in withheld_link_titles)]
    uncovered: set[int] = set()
    for item, kind in owed:
        found = next((a for a in unclaimed if _garden_action_matches(kind, item, a)), None)
        if found is not None:
            unclaimed = [a for a in unclaimed if a is not found]
            records.claim(found)
        elif _take_record(kind, item, records, markers):
            expected_counts[kind] -= 1
        else:
            uncovered.add(id(item))
    records.expect_replacements(expected_counts)
    disagreements = records.close()

    actual_counts: dict[str, int] = {}
    for a in actions:
        actual_counts[a["action"]] = actual_counts.get(a["action"], 0) + 1

    lines: list[str] = []
    observations: list[str] = []
    hard_fail = bool(disagreements)

    acked = parsed.get("acked_advisories") or []
    lines.append("=" * 72)
    lines.append("instructions-diff — garden-audit fixes vs instructions coverage")
    lines.append("=" * 72)
    lines.append(
        f"  garden-audit: confirmed={len(confirmed)} acked_advisories={len(acked)}"
    )
    lines.append(
        f"  instructions: action_count="
        f"{instrs.get('action_count', len(actions))}"
    )
    lines.append("")
    lines.append(f"  {'kind':<20s} {'expected':>9s} {'actual':>9s}  status")
    lines.append(f"  {'-'*20} {'-'*9} {'-'*9}  {'-'*7}")
    total_expected = total_actual = 0
    all_kinds = GARDEN_ACTION_ORDER + [
        k for k in sorted(actual_counts) if k not in GARDEN_ACTION_ORDER
    ]
    for kind in all_kinds:
        exp = expected_counts.get(kind, 0)
        act = actual_counts.get(kind, 0)
        total_expected += exp
        total_actual += act
        status = "[OK]" if exp == act else "[DIFF]"
        if exp != act:
            hard_fail = True
        lines.append(f"  {kind:<20s} {exp:>9d} {act:>9d}  {status}")
    lines.append(f"  {'-'*20} {'-'*9} {'-'*9}  {'-'*7}")
    total_status = "[OK]" if total_expected == total_actual else "[DIFF]"
    if total_expected != total_actual:
        hard_fail = True
    lines.append(
        f"  {'TOTAL':<20s} {total_expected:>9d} {total_actual:>9d}  {total_status}"
    )

    lines.append("")
    lines.append("  per-item coverage (garden_action → instruction kinds):")
    for item in confirmed:
        covered = id(item) not in uncovered
        if not covered:
            hard_fail = True
        mark = "[OK]" if covered else "[MISSING]"
        lines.append(
            f"    {item.get('id', '?'):<6s} {item.get('garden_action', '?'):<17s} "
            f"{(item.get('stem') or '')[:44]:<46s} {mark}"
        )

    if disagreements:
        lines.append("")
        lines.append("  records that do not match:")
        lines.extend(f"    {line}" for line in disagreements)

    if records.total:
        lines.append("")
        lines.append(f"  note: {records.note()}")
        observations.append(records.note())

    for note in _unresolvable_link_notes(unresolvable_links):
        lines.append("")
        lines.append(f"  note: {note}")
        observations.append(note)

    lines.append("")
    lines.append("-" * 72)
    if hard_fail:
        lines.append("RESULT: FAIL — count or coverage mismatch above.")
    else:
        lines.append(
            f"RESULT: OK — {total_actual}/{total_expected} actions reconciled."
        )
    print("\n".join(lines))
    return (1 if hard_fail else 0), observations
