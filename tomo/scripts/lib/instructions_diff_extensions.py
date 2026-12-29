# version: 0.3.3
"""instructions_diff_extensions.py — per-member check of extend_moc items.

Extracted from instructions-diff.py (#216). An extend_moc item has no file
action, so the per-item move/create check does not apply; each member is
checked instead against the renderer's tomo.extensions record (spec 042 T4.4).
"""
from __future__ import annotations

from lib.instructions_diff_keys import _bullet_titles, _moc_stem
from lib.instructions_diff_left_out import LeftOutRecords, _explains_gap, _stands_in, markers_of, same_name


def _reconcile_extensions(
    expected: dict, instrs: dict, unresolvable: list[dict],
    records: LeftOutRecords | None = None,
) -> tuple[list[str], list[str], bool]:
    """Check each extend_moc member against the renderer's tomo.extensions record.

    Per member: an add_relationship with the MOC on the line it was approved
    for, unless the record lists the member in no_relationship; exactly one
    link_to_moc into the MOC unless already linked (or withheld as
    unresolvable), else none. Subtracts the links not owed from expected
    link_to_moc. A `tomo.left_out` record settles the link it names, or the
    relationship when it explains why that line lacks the MOC. Returns
    (lines, notes, hard_fail).
    """
    tomo_block = instrs.get("tomo") or {}
    left_out = records or LeftOutRecords(instrs)
    markers = markers_of(instrs)
    reports = {r.get("id"): r for r in tomo_block.get("extensions") or []}
    withheld = {w.get("id"): w for w in tomo_block.get("withheld_extensions") or []}
    actions = instrs.get("actions") or []
    lines: list[str] = []
    notes: list[str] = []
    hard_fail = False
    for ext in expected.get("extensions") or []:
        moc, members = ext["target_moc"], ext["members"]
        approved_line = markers.peer_marker if ext["beside"] else markers.parent_marker
        if ext["id"] in withheld:
            expected["counts"]["link_to_moc"] -= len(members)
            w = withheld[ext["id"]]
            notes.append(
                f"extension of [[{moc}]] ({ext['id']}) withheld — "
                f"{w.get('reason', '?')}; {len(members)} member(s) not applied, "
                "see \"MOC extension not applied\" in instructions.md"
            )
            lines.append(f"    {ext['id']:<6s} extend_moc  [[{moc}]] withheld")
            continue
        record = reports.get(ext["id"])
        if record is None:
            hard_fail = True
            lines.append(f"    {ext['id']:<6s} extend_moc  [[{moc}]] [MISSING — not rendered]")
            continue
        already = {m.casefold() for m in record.get("already_linked") or []}
        no_rel = {(n.get("member") or "").casefold()
                  for n in record.get("no_relationship") or []}
        withheld_links = {
            r.get("source_note_title") for r in unresolvable
            if _moc_stem(r.get("target_moc")) == moc
        }
        for member in members:
            owes_link = (member.casefold() not in already
                         and member not in withheld_links
                         and not left_out.take("link_to_moc", same_name(moc), member))
            if not owes_link:
                expected["counts"]["link_to_moc"] -= 1
            on_member = [a for a in actions if a["action"] == "add_relationship"
                         and same_name(member)(a.get("target_moc_path") or "")]
            has_rel = _stands_in(on_member, moc, approved_line)
            n_links = sum(
                1 for a in actions
                if a["action"] == "link_to_moc" and _moc_stem(a.get("target_moc")) == moc
                and (a.get("source_note_title") == member
                     or member in _bullet_titles(a.get("line_to_add")))
            )
            # A member the MOC is a parent of already can still stand in a line
            # that another MOC of the run changes.
            rel_ok = has_rel or member.casefold() in no_rel
            if member.casefold() in no_rel:
                # Its own record is about the parent line. Left over, it would excuse another MOC.
                left_out.take("add_relationship", same_name(member), markers.parent_marker)
            while not rel_ok and (entry := left_out.take("add_relationship", same_name(member), approved_line)):
                rel_ok = _explains_gap(entry)
            link_ok = n_links == (1 if owes_link else 0)
            if not (rel_ok and link_ok):
                hard_fail = True
            lines.append(
                f"    {ext['id']:<6s} extend_moc  {member[:40]:<40s} "
                f"rel={'[OK]' if rel_ok else '[DIFF]'} "
                f"link={'[OK]' if link_ok else f'[DIFF want={int(owes_link)} got={n_links}]'}"
            )
        if not record.get("outgoing_checked", True):
            notes.append(
                f"extension of [[{moc}]] ({ext['id']}): already-linked check "
                "unavailable at render — a line was emitted for every member"
            )
    return lines, notes, hard_fail
