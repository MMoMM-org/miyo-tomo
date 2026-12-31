# version: 0.1.1
"""attachment_conflicts_doc.py — read the Attachment Conflicts section of a suggestions document.

Resolves the owner's remedy per conflicting attachment (rename, keep in inbox,
ignore) and joins it onto the conflicts the structured doc recorded.

Rationale: docs/tomo/scripts/lib/attachment_conflicts_doc.md
"""
import re
from dataclasses import dataclass

from lib.attachment_conflict_states import RENAME_IMPOSSIBLE_MARKER
from lib.suggestion_md import (
    RE_CHECKED,
    RE_UNCHECKED,
    begins_part,
)


# ── Attachment Conflicts (spec 037 T2.4) ─────────────────────────────────────

# Entry delimiter rendered by `render_attachment_conflicts_block`: `### `<source>` `.
RE_ATTACHMENT_CONFLICT_SOURCE = re.compile(r"^###\s+`([^`]+)`")

# The rename line's backtick content (spec 038 T4.2): `` - [x] Rename to
# `<target>` `` and `` - [ ] Rename to `` — no free name available ``. `*` not
# `+`, because the second shape's empty pair is the slot T4.1 gave the owner to
# type into — matching it as "no backticks at all" would make an emptied line
# and a reworded line indistinguishable. Searched, not anchored: the label
# arrives with the `- [x] ` marker already stripped, and only the FIRST pair is
# taken, so the marker prose that follows cannot be read as a name.
RE_RENAME_TARGET = re.compile(r"`([^`]*)`")

REMEDY_RENAME = "rename"
REMEDY_KEEP_IN_INBOX = "keep_in_inbox"
REMEDY_IGNORE = "ignore"


def _resolve_attachment_remedy(
    rename_ticked: bool,
    rename_impossible: bool,
    keep_ticked: bool,
    ignore_ticked: bool,
) -> str:
    """Apply PRD Business Rules 2-4 and the ADR-4 null-proposal exception to
    one conflict entry's three ticks. Exhaustive — always returns one of the
    three remedy strings, never None (SDD/Interface Specifications).

    Exactly one tick settles the entry to that remedy (Rule 2), unless the
    rename line names NO usable name (`rename_impossible`): passing `rename`
    through with no `proposed_name` would hand Pass 2
    `_asset_dest_join(asset_folder, None)`, a move with no destination,
    breaking Rule 6. Owner decision 2026-09-23 resolves that state to
    `ignore` instead — ADR-4's own reasoning, an override of the pre-selected
    answer gets the loudest outcome, not the quietest, and `keep_in_inbox`
    would discard the tick with no signal that it was discarded.

    spec 038 T4.2, owner ruling 2026-10-02: the override turns on the
    ABSENCE OF A NAME, not on the presence of the marker. The line the
    renderer ships for that state is ``- [ ] Rename to `` — no free name
    available`` — empty backticks the owner can type into (T4.1). Ticking it
    with a name typed between those backticks resolves to `rename` carrying
    that name: the Rule 6 reason above cannot arise once a name exists.
    Ticking it with the backticks still empty resolves to `ignore`, exactly
    as before. `rename_impossible` is therefore computed as marker present
    AND nothing usable read from the backticks (`_walk_attachment_conflicts`).

    Zero ticks (Rule 3) or two-or-more ticks in ANY combination — including
    one where the pre-ticked rename box is still ticked alongside another
    (Rule 4) — resolve to `ignore`. The pre-tick carries no special weight
    once a second box is also ticked; it is not sticky.
    """
    ticks = (rename_ticked, keep_ticked, ignore_ticked)
    if sum(ticks) == 1:
        if rename_ticked:
            return REMEDY_IGNORE if rename_impossible else REMEDY_RENAME
        if keep_ticked:
            return REMEDY_KEEP_IN_INBOX
        return REMEDY_IGNORE
    return REMEDY_IGNORE


@dataclass
class _ConflictEntry:
    """Per-entry walker state for one `### `<source>`` block."""

    source: str
    rename_ticked: bool = False
    rename_impossible: bool = False
    rename_target: str | None = None
    keep_ticked: bool = False
    ignore_ticked: bool = False
    folder_text: str | None = None


def _read_folder_line(stripped: str) -> str:
    """Return the folder text of a `` - Folder: `<dir>` `` line, verbatim.

    The body after the label must be ONE backtick pair spanning all of it;
    the text between the outer pair is returned unchanged, inner backticks
    and edge whitespace included. Anything else — no backticks, a lone
    backtick, text after the closing backtick — returns `""`.
    """
    body = stripped.partition(":")[2].strip()
    if len(body) >= 2 and body[0] == "`" and body[-1] == "`":
        return body[1:-1]
    return ""


def _walk_attachment_conflicts(
    text: str,
) -> list[tuple[str, str, str | None, str | None]]:
    """Walk the ## Attachment Conflicts section, one record per `### `source`` block.

    Mirrors `_walk_tag_handler_decisions`: a new entry starts at each
    ``### `<source>` `` heading and the checkbox state seen before the next
    entry (or the section's end) resolves it via `_resolve_attachment_remedy`.
    A checkbox line absent from the text is simply never seen, so it
    contributes an unticked (False) state like any other unticked line — no
    line is required for an entry to resolve.

    Returns ``[(source, remedy, rename_target, folder_text), ...]`` in
    document order;
    empty when the section is absent (mirrors T1.2's absent-not-empty
    decision — no invented entry).

    `rename_target` (spec 038 T4.2) is the rename line's backtick content
    VERBATIM — what `render_attachment_conflicts_block` calls `rename_target`
    and writes as `_asset_dest_join(asset_folder, proposed_name)`, read back
    unparsed and unsanitised (ADR-4: the parser trusts the backtick text;
    ADR-5: it is never rewritten here). `""` when the line is present but
    names nothing — empty backticks, or a half edit that left no closing
    backtick, both of which `_join_attachment_conflict_remedies` turns into a
    refusal rather than a fallback. `None` when the markdown named nothing at
    all: no rename line was seen, or the `rename_impossible` override fired —
    a line whose override fired carries no owner keystrokes, so the record
    must not claim an owner-supplied name. The override is therefore settled
    HERE, before the join decides provenance: the empty backtick pair on the
    no-free-name line is Tomo's own rendering, and reporting it as something
    the owner supplied would be false whatever Pass 2 then does with it —
    `check_typed_name` verdicts an empty string `blank`, so the owner could be
    told their name was rejected when they typed none.

    Reads exactly ONE `## Attachment Conflicts` section — the first. A
    second such section later in the document is not merged in; the walk
    stops at the heading of the next part (`begins_part`). Deliberate:
    the renderer emits at most one, so a second can only come from a hand
    edit or a bad merge, and which one reflects the owner's intent is
    genuinely ambiguous — silently combining them risks merging two
    sections that contradict each other.

    `folder_text` is the non-checkbox `` - Folder: `<dir>` `` sub-line's
    text, read by `_read_folder_line`. `None` when the entry has no such
    line. A second folder line in the same entry that disagrees with the
    first collapses the value to `""`.
    """
    lines = text.splitlines()
    in_section = False
    records: list[tuple[str, str, str | None, str | None]] = []
    entry: _ConflictEntry | None = None

    def _flush() -> None:
        if entry is not None:
            records.append((
                entry.source,
                _resolve_attachment_remedy(
                    entry.rename_ticked,
                    entry.rename_impossible,
                    entry.keep_ticked,
                    entry.ignore_ticked,
                ),
                None if entry.rename_impossible else entry.rename_target,
                entry.folder_text,
            ))

    for line in lines:
        stripped = line.strip()

        if in_section and begins_part(stripped):
            _flush()
            entry = None
            break
        if stripped == "## Attachment Conflicts":
            in_section = True
            continue
        if not in_section:
            continue

        sm = RE_ATTACHMENT_CONFLICT_SOURCE.match(stripped)
        if sm:
            _flush()
            entry = _ConflictEntry(source=sm.group(1).strip())
            continue

        if entry is None:
            continue

        # Literal kept at the comparison site: the decision-inventory join
        # harvests it from here and matches it to D26's parser_label.
        if stripped.startswith("- Folder:"):
            folder_text = _read_folder_line(stripped)
            entry.folder_text = (
                folder_text if entry.folder_text in (None, folder_text) else ""
            )
            continue

        cb_checked = RE_CHECKED.match(stripped)
        cb_unchecked = RE_UNCHECKED.match(stripped)
        if not (cb_checked or cb_unchecked):
            continue
        checked = bool(cb_checked)
        # The raw label, not the case-folded one, is what carries the name: a
        # typed filename is case-sensitive and `.lower()` would file `Karte.png`
        # as `karte.png`. `label` stays folded for the prefix matching below.
        raw_label = (cb_checked or cb_unchecked).group(1).strip()
        label = raw_label.lower()

        if label.startswith("rename"):
            entry.rename_ticked = checked
            target_match = RE_RENAME_TARGET.search(raw_label)
            entry.rename_target = target_match.group(1) if target_match else ""
            # Narrowed from `RENAME_IMPOSSIBLE_MARKER in label` (owner ruling
            # 2026-10-02): the marker alone no longer overrides, or T4.1's
            # empty backticks would accept the owner's keystrokes and discard
            # them. `.strip()` mirrors `check_typed_name`'s own blankness test,
            # so a whitespace-only edit counts as nothing typed here too.
            entry.rename_impossible = (
                RENAME_IMPOSSIBLE_MARKER in label
                and not entry.rename_target.strip()
            )
        elif label.startswith("keep in inbox"):
            entry.keep_ticked = checked
        elif label.startswith("ignore"):
            entry.ignore_ticked = checked

    _flush()
    return records


def parse_attachment_conflict_remedies(text: str) -> list[dict]:
    """Return `[{"source": ..., "remedy": ..., "rename_target": ...,
    "folder_text": ...}, ...]` for every `## Attachment Conflicts` entry, in
    document order.

    `remedy` is always `rename` / `keep_in_inbox` / `ignore` — never None —
    because `_resolve_attachment_remedy` is exhaustive over the tick states
    (PRD Business Rules 2-4; SDD `remedy is never null after parsing`).
    Empty when the section is absent — not a fabricated entry.

    `rename_target` (spec 038 T4.2) is the rename line's backtick text, as
    documented on `_walk_attachment_conflicts`. It rides on this record
    because `_join_attachment_conflict_remedies` is where the name is decided
    and these records are its only input — the join reads no markdown of its
    own. It is consumed there and does NOT reach the parser's JSON output,
    whose remedy records keep the `{source, remedy, proposed_name,
    name_is_owner_supplied, proposed_dir, dir_is_owner_supplied}` shape the
    wire path also yields. `folder_text` (spec 039 T3.3) rides along for the
    same reason and is likewise consumed by the join.
    """
    return [
        {
            "source": source,
            "remedy": remedy,
            "rename_target": rename_target,
            "folder_text": folder_text,
        }
        for source, remedy, rename_target, folder_text
        in _walk_attachment_conflicts(text)
    ]


def _join_attachment_conflict_remedies(
    remedies: list[dict], doc: dict
) -> list[dict]:
    """Join each `{source, remedy, rename_target}` record from
    `parse_attachment_conflict_remedies` to the `proposed_name` Pass 2 acts
    on. The join is on `source` — T1.5's grouping key, so it agrees with what
    rendered the entry in the first place.

    **spec 038 T4.2: the NAME now comes from the markdown, not from the doc.**
    The doc's `attachment_conflicts[]` record is still read, but for its
    `destination` and for the comparison below — never as the answer. A stale
    doc must not win over the owner's keystrokes (SDD/Implementation Gotchas),
    which is why the former `{source: proposed_name}` lookup is gone rather
    than kept as a fallback.

    The markdown shows a PATH where the doc carries a BARE NAME:
    `render_attachment_conflicts_block` writes
    `_asset_dest_join(asset_folder, proposed_name)` into the backticks, so the
    natural owner edit (change the filename, leave the folder) arrives here
    with a separator in it, and T3.1 refuses separators. So the renderer's own
    join is UN-RENDERED first: the folder is recovered from the record's
    `destination` — itself `_asset_dest_join(asset_folder, source)`, so it
    carries the same normalised prefix — and stripped from the extracted text
    on an EXACT prefix match only. Owner ruling 2026-10-02. This is not
    sanitising and leaves ADR-5 intact: what is removed is the join this
    program printed, not owner input, so a folder the owner typed themselves
    does not match the prefix and is still refused (`separator_present`), and
    F3-AC1 keeps its teeth — the only separator that stops being refused is
    one Tomo wrote.

    `name_is_owner_supplied` compares the remainder against the doc's bare
    `proposed_name`, which is comparing like with like: on an untouched
    default they are equal, the flag is False, and the name is byte-identical
    to the pre-T4.2 answer. Comparing the extracted PATH against the bare name
    instead would make every untouched default look owner-supplied and
    `check_typed_name` would refuse it `separator_present` — the outcome the
    flag exists to prevent (measured 2026-10-02). The wire path keeps the flag
    True unconditionally because it deliberately loads no doc (T2.5); each
    side uses what it has.

    Two cases keep the pre-T4.2 answer — `proposed_name` from the doc, flag
    False:
      - the markdown named nothing (`rename_target is None`): no rename line,
        or the `rename_impossible` override fired. Nothing was typed, so there
        is nothing to honour and nothing to check.
      - a `source` present in the markdown but absent from the doc's
        `attachment_conflicts[]` (a hand-edited or stale doc) joins to
        `proposed_name: None` rather than raising, exactly as in 037. Without
        the record there is no folder to un-render with, so the extracted text
        cannot be told apart from a typed one; degrading to the documented
        "rename that lost its name" route is honest where guessing is not.

    Everything else is the owner's: the remainder is carried verbatim, blank
    included. An emptied set of backticks on an ordinary conflict yields `""`
    with the flag True — NOT `rename` with a null name, which is the
    destination-less move Rule 6 forbids. `check_typed_name` verdicts that
    `""` `blank`. Measured 2026-10-02, and NOT what Pass 2 reports today:
    K1 (`attachment_plan._decide`, decision-table row 5) degrades `rename`
    with any falsy `proposed_name` and no typed folder to keep-in-inbox before
    `name_is_owner_supplied` is consulted, so the owner reads the
    `vault_collision_held` sentence rather than a refusal. Both withhold the
    move; only the wording differs, and that ordering belongs to K1, not here.

    **spec 039 T3.3: the folder.** `proposed_dir` is the Folder line's text
    verbatim; `dir_is_owner_supplied` is True iff it differs EXACTLY from the
    folder Pass 1 rendered, `dirname(destination)` of the doc record — the
    provenance rule the name uses, with no normalisation (a trailing `/` on
    the default folder is owner-supplied). No Folder line, or no doc record
    to compare against, yields `None` / False, as the name degrades.
    """
    doc_records = {
        c.get("source"): c
        for c in (doc.get("attachment_conflicts") or [])
        if c.get("source")
    }
    joined: list[dict] = []
    for r in remedies:
        doc_record = doc_records.get(r["source"]) or {}
        doc_name = doc_record.get("proposed_name")
        rename_target = r.get("rename_target")
        proposed_name = doc_name
        name_is_owner_supplied = False
        if rename_target is not None and doc_record:
            destination = doc_record.get("destination") or ""
            folder_prefix = (
                destination.rsplit("/", 1)[0] + "/" if "/" in destination else ""
            )
            if folder_prefix and rename_target.startswith(folder_prefix):
                proposed_name = rename_target[len(folder_prefix):]
            else:
                proposed_name = rename_target
            name_is_owner_supplied = proposed_name != doc_name
        folder_text = r.get("folder_text")
        proposed_dir = None
        dir_is_owner_supplied = False
        if folder_text is not None and doc_record:
            rendered_dir = (doc_record.get("destination") or "").rpartition("/")[0]
            proposed_dir = folder_text
            dir_is_owner_supplied = folder_text != rendered_dir
        joined.append({
            "source": r["source"],
            "remedy": r["remedy"],
            "proposed_name": proposed_name,
            "name_is_owner_supplied": name_is_owner_supplied,
            "proposed_dir": proposed_dir,
            "dir_is_owner_supplied": dir_is_owner_supplied,
        })
    return joined
